"""多品牌无线外设电量：声明式协议表 + 统一驱动。

为什么要按品牌写协议：2.4G 接收器没有标准电量接口，每家都在自己的
HID 厂商集合里用私有帧格式上报。这里把「怎么问、怎么解」拆成一个个
协议插件，新增品牌只需要再加一个类，不用改驱动逻辑。

已落地（均有公开实现可对照，且只发只读查询）：
  · 雷蛇   —— 90 字节 feature report，class 0x07 / cmd 0x80、0x84
  · 雷柏   —— Nordic 54L 被动上报，report 0x07，第 7 字节状态、第 8 字节电量
  · HyperX —— 64 字节输出报告 0x51 查询，第 4 字节电量、第 5 字节充电状态
  · VAXEE  —— 64 字节 feature report 0x0E，0x0B 问电量、0x10 问充电（5% 步进）
  · Kysona —— Compx 8K 接收器，report 0x08，先 0x03 唤醒再 0x04 取电量
  · 英菲克 —— Xenta 芯片被动上报，report 0x03，第 3 字节状态、第 4 字节电量
  · VK     —— 接收器 feature report 0xF7，回帧同时带鼠标/键盘电量与在线状态

这些帧格式来自 OpenRazer、Rapoo Hub、OpenMouse、VkM5BatteryTray 等公开
逆向资料，只发只读查询。没有命中具体协议的设备会走通用回退：声明了
标准电量 usage（0x06/0x20、0x85/0x65）的读百分比，其余照样显示为
一张「未知电量」卡片，不再整台设备消失。
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..models import DeviceReading, Kind, guess_kind
from . import hidio
from .base import Provider

log = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# 数据结构
# ----------------------------------------------------------------------
@dataclass
class Sample:
    """一次成功读取的结果。percent=None 表示设备已识别但没有电量数据。"""

    percent: Optional[int]
    charging: Optional[bool] = None
    name: str = ""
    extra: dict = field(default_factory=dict)
    kind: Optional[Kind] = None
    brand: str = ""


class Protocol:
    """一个品牌协议。match() 决定是否接管某个 HID 集合。"""

    key = "base"
    brand = ""
    #: 该协议只在这些 VID 上尝试
    vids: Tuple[int, ...] = ()
    #: 只有 usage_page >= 0xFF00 的厂商集合才考虑（部分品牌用标准集合，置 False）
    vendor_only = True

    def match(self, info: dict) -> bool:
        if hidio.usage_page(info) < 0xFF00 and self.vendor_only:
            return False
        return True

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        raise NotImplementedError

    # 便于子类复用
    @staticmethod
    def _product_name(info: dict, fallback: str) -> str:
        return (info.get("product_string") or "").strip() or fallback


# ----------------------------------------------------------------------
# 雷蛇：90 字节 feature report
# ----------------------------------------------------------------------
class RazerProtocol(Protocol):
    key = "razer"
    brand = "雷蛇"
    vids = (0x1532,)
    vendor_only = False        # 有的型号在 0001:0002 鼠标集合上应答

    _TXNS = (0x1F, 0x9F, 0x3F, 0xFF)     # 鼠标 / 键盘 / 耳机 / 老设备
    _REPORT_LEN = 91                     # 90 字节载荷 + report id
    _CLASS_POWER = 0x07
    _CMD_LEVEL = 0x80
    _CMD_CHARGING = 0x84

    def __init__(self) -> None:
        self._txn: Dict[str, int] = {}

    def match(self, info: dict) -> bool:
        return int(info.get("vendor_id") or 0) in self.vids

    # ------------------------------------------------------------------
    @staticmethod
    def _crc(payload: bytearray) -> int:
        crc = 0
        for b in payload[2:88]:
            crc ^= b
        return crc

    def _query(self, dev, txn: int, cmd: int) -> Optional[bytes]:
        payload = bytearray(90)
        payload[0] = 0x00          # status：请求
        payload[1] = txn
        payload[5] = 0x02          # data size
        payload[6] = self._CLASS_POWER
        payload[7] = cmd
        payload[88] = self._crc(payload)
        if not hidio.send_feature(dev, bytes([0x00]) + bytes(payload)):
            return None
        hidio.wait(62)             # 官方实现约 60 ms 后才可取响应
        resp = hidio.get_feature(dev, 0x00, self._REPORT_LEN)
        if not resp or len(resp) < 11:
            return None
        # resp[0] 是 report id，其后的字段与 90 字节载荷对齐
        if resp[1] != 0x02:        # 0x01 忙 / 0x04 超时 / 0x05 不支持
            return None
        if resp[2] != txn or resp[7] != self._CLASS_POWER or resp[8] != cmd:
            return None
        # 部分机型成功时 CRC 返回 0，只在非零时校验
        if len(resp) > 89 and resp[89] not in (0, self._crc(bytearray(resp[1:91]))):
            return None
        return resp

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        key = hidio.path_key(info)
        order = [self._txn[key]] if key in self._txn else list(self._TXNS)
        for txn in order:
            resp = self._query(dev, txn, self._CMD_LEVEL)
            if resp is None:
                continue
            self._txn[key] = txn
            # 电量原始值 0~255；不同固件把值放在 args[0] 或 args[1]
            raw = resp[10] or resp[9]
            if raw == 0:
                continue
            percent = int(round(raw * 100.0 / 255.0))
            charging: Optional[bool] = None
            ch = self._query(dev, txn, self._CMD_CHARGING)
            if ch is not None:
                flag = ch[10]
                if flag == 1:
                    charging = True
                elif flag in (0, 2):
                    charging = False
            return Sample(
                percent=max(0, min(100, percent)),
                charging=charging,
                name=self._product_name(info, "雷蛇无线鼠标"),
                extra={"protocol": self.key, "txn": f"{txn:02X}"},
            )
        return None


# ----------------------------------------------------------------------
# 雷柏：Nordic 54L 被动上报
# ----------------------------------------------------------------------
class RapooProtocol(Protocol):
    key = "rapoo"
    brand = "雷柏"
    vids = (0x24AE,)

    def match(self, info: dict) -> bool:
        if int(info.get("vendor_id") or 0) not in self.vids:
            return False
        # 电量只出现在厂商集合 FF00:0002
        return hidio.usage_page(info) >= 0xFF00 and hidio.usage(info) in (0x0002, 0x0001)

    @staticmethod
    def _parse(data: bytes) -> Optional[Sample]:
        if not data:
            return None
        # 新版 Nordic 54L：report 0x07，byte7 状态、byte8 百分比
        if data[0] == 0x07:
            if len(data) < 13:
                return None
            link = data[1] & 0x0F          # 0 接收器 / 1 蓝牙 / 2 有线
            if link > 2:
                return None
            state, pct = data[7], data[8]
            if state not in (1, 2) or not (0 <= pct <= 100):
                return None
            return Sample(pct, charging=(state == 2), extra={"link": link})
        # 老款 VT 固件：BB B0 … byte5 状态、byte6 百分比
        if data[0] == 0xBB and data[1] == 0xB0:
            if len(data) < 7:
                return None
            state, pct = data[5], data[6]
            if state not in (1, 2) or not (0 <= pct <= 100) or pct == 0x7F:
                return None
            return Sample(pct, charging=(state == 2), extra={"link": 0})
        return None

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        deadline = time.time() + (5.0 if first else 1.6)
        while time.time() < deadline:
            data = hidio.read_report(dev, 64, 220)
            if data is None:
                continue
            sample = self._parse(data)
            if sample is not None:
                sample.name = self._name(info, sample.extra.get("link"))
                sample.extra["protocol"] = self.key
                return sample
        return None

    def _name(self, info: dict, link) -> str:
        product = (info.get("product_string") or "").strip()
        if not product or "gaming device" in product.lower() or "receiver" in product.lower():
            base = "雷柏无线鼠标"
        else:
            base = product
        if link == 1:
            base += "（蓝牙）"
        elif link == 2:
            base += "（有线）"
        return base


# ----------------------------------------------------------------------
# HyperX：64 字节输出报告 0x51
# ----------------------------------------------------------------------
class HyperXProtocol(Protocol):
    key = "hyperx"
    brand = "HyperX"
    vids = (0x03F0,)
    _KNOWN_PIDS = (0x028E, 0x048E)
    _OP_QUERY = 0x51

    def match(self, info: dict) -> bool:
        if int(info.get("vendor_id") or 0) not in self.vids:
            return False
        if hidio.usage_page(info) < 0xFF00:
            return False
        product = (info.get("product_string") or "").lower()
        if "hyperx" in product:
            return True
        return int(info.get("product_id") or 0) in self._KNOWN_PIDS

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        hidio.drain(dev, 65, 6, 4)
        payload = bytes([0x00, self._OP_QUERY]) + bytes(63)
        if not hidio.write_output(dev, payload, pad_to=65):
            return None
        deadline = time.time() + (1.6 if first else 0.85)
        while time.time() < deadline:
            data = hidio.read_report(dev, 65, 120)
            if not data or len(data) < 6:
                continue
            if data[0] != 0x00 or data[1] != self._OP_QUERY:
                continue
            pct, flag = data[4], data[5]
            if not (1 <= pct <= 100):
                return None
            charging = True if flag in (1, 2) else (False if flag == 0 else None)
            return Sample(
                percent=pct,
                charging=charging,
                name=self._product_name(info, "HyperX 无线鼠标"),
                extra={"protocol": self.key},
            )
        return None


# ----------------------------------------------------------------------
# VAXEE / ZYGEN：64 字节 feature report 0x0E
# ----------------------------------------------------------------------
class VaxeeProtocol(Protocol):
    key = "vaxee"
    brand = "VAXEE"
    vids = (0x3057,)
    vendor_only = False
    _RID = 0x0E
    _HEAD = 0xA5
    _CMD_LEVEL = 0x0B
    _CMD_CHARGING = 0x10

    def match(self, info: dict) -> bool:
        if int(info.get("vendor_id") or 0) not in self.vids:
            return False
        return hidio.usage_page(info) == 0xFF05 and hidio.usage(info) == 0x0001

    def _query(self, dev, cmd: int) -> Optional[int]:
        payload = bytearray(64)
        payload[0] = self._RID
        payload[1] = self._HEAD
        payload[2] = cmd
        payload[3] = 0x01          # 读标志（0x02 是写，绝不使用）
        payload[4] = 0x01          # 数据长度
        if not hidio.send_feature(dev, bytes(payload)):
            return None
        hidio.wait(100)
        resp = hidio.get_feature(dev, self._RID, 64)
        if not resp or len(resp) < 6:
            return None
        if resp[0] != self._RID or resp[1] != self._HEAD or resp[2] != cmd or resp[4] != 0x01:
            return None
        return resp[5]

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        raw = None
        for _ in range(2):
            raw = self._query(dev, self._CMD_LEVEL)
            if raw is not None:
                break
        if raw is None or raw > 20:
            return None
        charging: Optional[bool] = None
        flag = self._query(dev, self._CMD_CHARGING)
        if flag is not None:
            charging = flag != 0
        return Sample(
            percent=min(100, raw * 5),
            charging=charging,
            name=self._product_name(info, "VAXEE 无线鼠标"),
            extra={"protocol": self.key},
        )


# ----------------------------------------------------------------------
# Kysona / Compx 8K 接收器：report 0x08
# ----------------------------------------------------------------------
class KysonaProtocol(Protocol):
    key = "kysona"
    brand = "Compx"
    vids = (0x3554, 0x260D)

    def match(self, info: dict) -> bool:
        if int(info.get("vendor_id") or 0) not in self.vids:
            return False
        return hidio.usage_page(info) == 0xFF02 and hidio.usage(info) == 0x0002

    @staticmethod
    def _frame(cmd: int) -> bytes:
        buf = bytearray(17)
        buf[0] = 0x08
        buf[1] = cmd
        buf[16] = (0x55 - sum(buf[0:16])) & 0xFF
        return bytes(buf)

    def _ask(self, dev, cmd: int) -> Optional[bytes]:
        if not hidio.write_output(dev, self._frame(cmd), pad_to=17):
            return None
        deadline = time.time() + 0.5
        while time.time() < deadline:
            data = hidio.read_report(dev, 17, 120)
            if not data or len(data) < 10:
                continue
            if data[0] == 0x08 and data[1] == cmd:
                return data
        return None

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        hidio.drain(dev, 17, 8, 4)
        # 休眠中的鼠标只认「先 0x03 唤醒、再 0x04 取电量」
        self._ask(dev, 0x03)
        resp = self._ask(dev, 0x04)
        if resp is None or len(resp) < 10:
            return None
        if resp[5] != 0x02:            # 02 = 已连接
            return None
        pct = resp[6]
        if not (1 <= pct <= 100):
            return None
        mv = (resp[8] << 8) | resp[9]
        return Sample(
            percent=pct,
            charging=resp[7] == 1,
            name=self._product_name(info, "无线鼠标"),
            extra={"protocol": self.key, "millivolt": mv},
        )


# ----------------------------------------------------------------------
# 英菲克 / Xenta 芯片：usage 000A:0000 被动上报
# ----------------------------------------------------------------------
class XentaProtocol(Protocol):
    key = "xenta"
    brand = "英菲克"
    vids = (0x1D57,)
    vendor_only = False

    def match(self, info: dict) -> bool:
        if int(info.get("vendor_id") or 0) not in self.vids:
            return False
        return hidio.usage_page(info) == 0x000A

    @staticmethod
    def _parse(data: bytes) -> Optional[Sample]:
        if len(data) < 5 or data[0] != 0x03:
            return None
        state, pct = data[3], data[4]
        if not (0 <= pct <= 100):
            return None
        # 1 = 放电中，2 = 已充满，3 = 充电中
        if state == 3:
            charging: Optional[bool] = True
        elif state == 1:
            charging = False
        elif state == 2:
            charging = None
        else:
            return None
        return Sample(pct, charging=charging, extra={"state": state})

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        deadline = time.time() + (6.0 if first else 1.8)
        while time.time() < deadline:
            data = hidio.read_report(dev, 8, 240)
            if data is None:
                continue
            sample = self._parse(data)
            if sample is not None:
                sample.name = self._product_name(info, "英菲克无线鼠标")
                sample.extra["protocol"] = self.key
                return sample
        return None


# ----------------------------------------------------------------------
# 瓦尔基里 VK：接收器 0xF7 状态查询
# ----------------------------------------------------------------------
class VkProtocol(Protocol):
    key = "vk"
    brand = "瓦尔基里"
    vids = (0x374A,)
    _REQ = bytes([0x00, 0xF7]) + bytes(63)
    _LEN = 65

    def match(self, info: dict) -> bool:
        return (int(info.get("vendor_id") or 0) in self.vids
                and hidio.usage_page(info) == 0xFFFF
                and hidio.usage(info) == 0x0002)

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        if not hidio.send_feature(dev, self._REQ):
            return None
        hidio.wait(15)
        resp = hidio.get_feature(dev, 0x00, self._LEN)
        if not resp or len(resp) < 10:
            return None
        kb, ms = resp[2], resp[3]
        kb_online, ms_online = resp[4] == 0, resp[5] == 0
        product = (info.get("product_string") or "").lower()
        want_kb = any(word in product for word in ("keyboard", "87", "99", "max"))
        candidates = []
        if want_kb:
            candidates.append((kb_online, kb, Kind.KEYBOARD, "VK 无线键盘"))
        candidates.append((ms_online, ms, Kind.MOUSE, "VK 无线鼠标"))
        if not want_kb:
            candidates.append((kb_online, kb, Kind.KEYBOARD, "VK 无线键盘"))

        chosen = next((c for c in candidates if c[0] and 0 < c[1] <= 100), None)
        if chosen is None:
            chosen = next((c for c in candidates if 0 < c[1] <= 100), None)
        if chosen is None:
            chosen = candidates[0]
        online, pct, kind, fallback = chosen
        return Sample(
            percent=pct if 0 < pct <= 100 else None,
            charging=None,
            name=self._product_name(info, fallback),
            kind=kind,
            brand=self.brand,
            extra={
                "protocol": self.key,
                "online": online,
                "target": resp[7],
                "rf_boot": bool(resp[9]),
            },
        )


# ----------------------------------------------------------------------
# 通用回退：任何 HID 输入设备都先显示出来；声明了标准电量 usage 的读百分比
# ----------------------------------------------------------------------
class GenericHidProtocol(Protocol):
    key = "hid"
    brand = ""

    def match(self, info: dict) -> bool:
        page, u = hidio.usage_page(info), hidio.usage(info)
        if page == 0x01:
            return u in (0x02, 0x04, 0x05, 0x06)
        return page in (0x0C, 0x80) or page >= 0xFF00

    def read(self, dev, info: dict, first: bool) -> Optional[Sample]:
        percent = hidio.read_standard_battery(dev)
        page, u = hidio.usage_page(info), hidio.usage(info)
        if page == 0x01 and u == 0x06:
            kind: Kind = Kind.KEYBOARD
        elif page == 0x01 and u == 0x02:
            kind = Kind.MOUSE
        elif page == 0x01 and u in (0x04, 0x05):
            kind = Kind.GAMEPAD
        else:
            kind = guess_kind((info.get("product_string") or ""))
        product = (info.get("product_string") or "").strip()
        name = product or f"HID 设备 {hidio.vid_pid(info)}"
        return Sample(
            percent=percent,
            name=name,
            kind=kind or Kind.UNKNOWN,
            brand=hidio.brand_name(info),
            extra={"protocol": "hid-standard" if percent is not None else "hid-info"},
        )


PROTOCOLS: Tuple[Protocol, ...] = (
    RazerProtocol(),
    RapooProtocol(),
    HyperXProtocol(),
    VaxeeProtocol(),
    KysonaProtocol(),
    XentaProtocol(),
    VkProtocol(),
)

GENERIC_PROTOCOL = GenericHidProtocol()

# ----------------------------------------------------------------------
# 驱动
# ----------------------------------------------------------------------
class _Claim:
    __slots__ = ("protocol", "info", "dev", "fails", "last", "first")

    def __init__(self, protocol: Protocol, info: dict) -> None:
        self.protocol = protocol
        self.info = info
        self.dev = None
        self.fails = 0
        self.last: Optional[Sample] = None
        self.first = True


class VendorHidProvider(Provider):
    key = "vendor"
    title = "品牌无线外设"

    RESCAN_IDLE = 120.0      # 没设备时的重扫间隔
    RETRY_AFTER = 180.0      # 掉线设备的冷却

    def __init__(self, enabled: bool = True, exclude_vids: tuple[int, ...] = ()) -> None:
        self.enabled = enabled
        self._exclude_vids = tuple(exclude_vids)
        self._claims: Dict[str, _Claim] = {}
        self._blocked: Dict[str, float] = {}
        self._scanned = 0.0
        self.last_error = ""

    def available(self) -> bool:
        return bool(hidio.available() and self.enabled)

    # ------------------------------------------------------------- 发现
    @staticmethod
    def _specific_protocol(info: dict) -> Optional[Protocol]:
        for proto in PROTOCOLS:
            try:
                if proto.match(info):
                    return proto
            except Exception:  # noqa: BLE001
                continue
        return None

    @classmethod
    def _protocol_for(cls, info: dict) -> Optional[Protocol]:
        proto = cls._specific_protocol(info)
        if proto is not None:
            return proto
        return GENERIC_PROTOCOL if GENERIC_PROTOCOL.match(info) else None

    @staticmethod
    def _vid_pid(info: dict) -> tuple[int, int]:
        return (int(info.get("vendor_id") or 0), int(info.get("product_id") or 0))

    def _claim_device(self, info: dict, key: str, proto: Protocol, now: float) -> bool:
        dev = hidio.open_path(info.get("path"))
        if dev is None:
            self._blocked[key] = now + self.RETRY_AFTER
            return False
        claim = _Claim(proto, info)
        claim.dev = dev
        try:
            sample = proto.read(dev, info, True)
        except Exception:  # noqa: BLE001
            sample = None
        if sample is None:
            hidio.close_device(dev)
            self._blocked[key] = now + self.RETRY_AFTER
            return False
        claim.last = sample
        claim.first = False
        self._claims[key] = claim
        return True

    def _discover(self) -> None:
        infos = hidio.enumerate_devices()
        alive = {hidio.path_key(i) for i in infos}
        # 拔掉的设备要释放句柄
        for key in list(self._claims):
            if key not in alive:
                hidio.close_device(self._claims.pop(key).dev)

        now = time.time()
        specific_vp = {self._vid_pid(c.info) for c in self._claims.values()
                       if c.protocol is not GENERIC_PROTOCOL}
        generic_vp = {self._vid_pid(c.info) for c in self._claims.values()
                      if c.protocol is GENERIC_PROTOCOL}

        # 先让具体协议认领，剩下的输入设备再走通用回退，避免同一台设备出两张卡片
        for info in infos:
            key = hidio.path_key(info)
            if key in self._claims or self._blocked.get(key, 0) > now:
                continue
            vp = self._vid_pid(info)
            if vp[0] in self._exclude_vids:
                continue
            proto = self._specific_protocol(info)
            if proto is None:
                continue
            if self._claim_device(info, key, proto, now):
                specific_vp.add(vp)

        def priority(info: dict) -> int:
            page, u = hidio.usage_page(info), hidio.usage(info)
            if page == 0x01 and u == 0x06:
                return 0
            if page == 0x01 and u == 0x02:
                return 1
            if page == 0x0C:
                return 2
            return 3

        for info in sorted(infos, key=priority):
            key = hidio.path_key(info)
            if key in self._claims or self._blocked.get(key, 0) > now:
                continue
            vp = self._vid_pid(info)
            if vp[0] in self._exclude_vids or vp in specific_vp or vp in generic_vp:
                continue
            if not GENERIC_PROTOCOL.match(info):
                continue
            if self._claim_device(info, key, GENERIC_PROTOCOL, now):
                generic_vp.add(vp)
        self._scanned = now

    # ------------------------------------------------------------- 轮询
    def poll(self) -> List[DeviceReading]:
        if not self.available():
            return []
        now = time.time()
        if not self._claims or now - self._scanned > self.RESCAN_IDLE:
            try:
                self._discover()
            except Exception as exc:  # noqa: BLE001
                self.last_error = str(exc)
                log.exception("vendor discover failed")

        out: List[DeviceReading] = []
        for key, claim in list(self._claims.items()):
            if self._stopping():
                break
            sample: Optional[Sample] = None
            try:
                sample = claim.protocol.read(claim.dev, claim.info, claim.first)
            except Exception:  # noqa: BLE001
                sample = None
            read_ok = sample is not None
            if not read_ok:
                claim.fails += 1
                if claim.fails >= 3:
                    hidio.close_device(claim.dev)
                    self._claims.pop(key, None)
                    self._blocked[key] = now + self.RETRY_AFTER
                    continue
                sample = claim.last
            else:
                claim.fails = 0
                claim.first = False
                claim.last = sample
            if sample is None:
                continue
            name = sample.name or hidio.brand_name(claim.info) or "无线设备"
            kind = sample.kind or guess_kind(name)
            if kind == Kind.UNKNOWN and claim.protocol is not GENERIC_PROTOCOL:
                kind = Kind.MOUSE
            vp = self._vid_pid(claim.info)
            generic = claim.protocol is GENERIC_PROTOCOL
            did = (f"hid:{vp[0]:04X}:{vp[1]:04X}" if generic
                   else self._device_id(claim.info))
            out.append(
                DeviceReading(
                    id=did,
                    name=name,
                    kind=kind,
                    battery=sample.percent,
                    charging=sample.charging,
                    source="hid" if generic else "vendor",
                    vendor=sample.brand or hidio.brand_name(claim.info) or claim.protocol.brand,
                    connected=read_ok and bool(sample.extra.get("online", True)),
                    extra={
                        **sample.extra,
                        "vid_pid": hidio.vid_pid(claim.info),
                        "product": (claim.info.get("product_string") or "").strip(),
                    },
                )
            )
        return out

    @staticmethod
    def _device_id(info: dict) -> str:
        iface = info.get("interface_number")
        iface = 0 if iface is None else iface
        return f"hid:{int(info.get('vendor_id') or 0):04X}:{int(info.get('product_id') or 0):04X}:{iface}"

    # ------------------------------------------------------------- 其它
    def close(self) -> None:
        for claim in self._claims.values():
            hidio.close_device(claim.dev)
        self._claims.clear()

    def diagnose(self) -> dict:
        """给 --hidscan 用：本机有哪些牌子、哪些被接管、哪些没认出来。"""
        inventory = hidio.dump_inventory()
        candidates = []
        for info in hidio.enumerate_devices():
            proto = self._protocol_for(info)
            if proto is None:
                continue
            candidates.append(
                {
                    "device": hidio.describe(info),
                    "protocol": proto.key,
                    "brand": proto.brand,
                    "generic": proto is GENERIC_PROTOCOL,
                }
            )
        claimed = [
            {
                "protocol": c.protocol.key,
                "device": hidio.describe(c.info),
                "last": None
                if c.last is None
                else {
                    "percent": c.last.percent,
                    "charging": c.last.charging,
                    "extra": c.last.extra,
                },
            }
            for c in self._claims.values()
        ]
        return {
            "available": hidio.available(),
            "protocols": [p.key for p in PROTOCOLS] + [GENERIC_PROTOCOL.key],
            "hid_devices": inventory,
            "candidates": candidates,
            "claimed": claimed,
            "blocked": len(self._blocked),
        }
