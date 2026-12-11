"""蓝牙设备电量：通过 WinRT GATT 电池服务 (0x180F/0x2A19) 读取。

需要 winrt-* 运行时（pip install winrt-Windows.Devices.Bluetooth ...）。
没有装也能正常启动，只是这一类设备读不到。
"""

from __future__ import annotations

import os
import re
import threading
import time
import uuid
from typing import List, Optional, Tuple

from ..models import DeviceReading, Kind, guess_kind
from .base import Provider

BATTERY_SERVICE = uuid.UUID("0000180f-0000-1000-8000-00805f9b34fb")
BATTERY_LEVEL = uuid.UUID("00002a19-0000-1000-8000-00805f9b34fb")
BATTERY_POWER_STATE = uuid.UUID("00002a1a-0000-1000-8000-00805f9b34fb")
BATTERY_LEVEL_STATUS = uuid.UUID("00002bed-0000-1000-8000-00805f9b34fb")

_CACHE_MODE_UNCACHED = 1

# 排查蓝牙读不到时设 VOLTIX_BT_LOG=<文件路径>，会把每次建链/查服务的结果追加进去
_DEBUG_PATH = os.environ.get("VOLTIX_BT_LOG", "")


def _dbg(msg: str) -> None:
    if not _DEBUG_PATH:
        return
    try:
        with open(_DEBUG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except OSError:
        pass


_MTA_THREADS: set[int] = set()


def ensure_mta() -> None:
    """把当前线程切成 MTA。

    PySide6 启动时会初始化 OLE，进程里新建的线程默认落在单线程套间（STA），
    而 STA 的 WinRT 异步完成是靠消息泵投递的；托盘程序里没人泵消息，GATT
    查询就会一直停在 Started 直到超时。显式声明 MTA 后完成回调走 RPC 线程，
    不依赖消息泵。每个线程只需成功设置一次。
    """
    tid = threading.get_ident()
    if tid in _MTA_THREADS:
        return
    try:
        from winrt.runtime import ApartmentType, init_apartment

        init_apartment(ApartmentType.MULTI_THREADED)
    except Exception as exc:  # noqa: BLE001
        _dbg(f"init_apartment 失败：{exc!r}")
    _MTA_THREADS.add(tid)

_EXTRA_PROPS = [
    "System.Devices.Aep.DeviceAddress",
    "System.Devices.Aep.IsPaired",
    "System.Devices.Aep.IsConnected",
    "System.Devices.Aep.ProtocolId",
    "System.Devices.Aep.ContainerId",
    "System.Devices.Aep.Bluetooth.IssueInquiry",
    "System.Devices.Aep.Bluetooth.Cod.Major",
]

_BT_OK = False
_BT_ERR = ""
try:  # pywinrt 新包名
    from winrt.windows.devices.bluetooth import BluetoothDevice, BluetoothLEDevice
    from winrt.windows.devices.enumeration import DeviceInformation
    from winrt.windows.storage.streams import DataReader

    _BT_OK = True
except Exception as exc:  # noqa: BLE001
    _BT_ERR = str(exc)
    try:  # 旧包名 winsdk
        from winsdk.windows.devices.bluetooth import BluetoothDevice, BluetoothLEDevice  # type: ignore
        from winsdk.windows.devices.enumeration import DeviceInformation  # type: ignore
        from winsdk.windows.storage.streams import DataReader  # type: ignore

        _BT_OK = True
        _BT_ERR = ""
    except Exception as exc2:  # noqa: BLE001
        _BT_ERR = f"{_BT_ERR} / {exc2}"


def _await(op, timeout: float = 3.0):
    """同步等待 IAsyncOperation（在工作线程里跑，不阻塞界面）。"""
    if op is None:
        return None
    deadline = time.time() + timeout
    status = -1
    while time.time() < deadline:
        try:
            status = int(op.status)
        except Exception:  # noqa: BLE001
            return None
        if status == 1:  # Completed
            try:
                return op.get_results()
            except Exception:  # noqa: BLE001
                return None
        if status in (2, 3, 4):  # Canceled / Error / Closed
            _dbg(f"await 中止 status={status}")
            return None
        time.sleep(0.02)
    _dbg(f"await 超时 status={status}")
    return None


def _fmt_addr(value) -> str:
    try:
        n = int(str(value).replace(":", "").replace("-", ""), 16)
    except (TypeError, ValueError):
        return ""
    return f"{n:012X}"


_MAC_TAIL = re.compile(r"([0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5})\s*$")


def addr_of(info) -> str:
    """从 AEP 设备 ID 里取蓝牙地址。

    pywinrt 里 `System.Devices.Aep.DeviceAddress` 拿到的是 `winrt.system.Object`，
    既不能直接转字符串也没有 `.value`，靠它取地址会全军覆没；而设备 ID 末段
    固定是 `BluetoothLE<本机地址>-<设备地址>`（经典蓝牙为 `Bluetooth<本机>-<设备>`），
    直接解析 ID 既稳定又不依赖属性拆箱。
    """
    try:
        dev_id = str(getattr(info, "id", "") or "")
    except Exception:  # noqa: BLE001
        dev_id = ""
    tail = dev_id.rsplit("-", 1)[-1] if "-" in dev_id else ""
    m = _MAC_TAIL.search(tail)
    if m:
        return m.group(1).replace(":", "").replace("-", "").upper()
    # 兜底：属性确实是纯字符串时（旧版 winsdk）沿用原逻辑
    try:
        props = info.properties
        raw = props.get("System.Devices.Aep.DeviceAddress", "") if props else ""
    except Exception:  # noqa: BLE001
        raw = ""
    return _fmt_addr(raw) if isinstance(raw, str) else ""


class BluetoothProvider(Provider):
    key = "bluetooth"
    title = "蓝牙设备"

    def __init__(self) -> None:
        self._devices: dict[str, object] = {}
        self._last: dict[str, Tuple[Optional[int], Optional[bool]]] = {}
        self._retry_at: dict[str, float] = {}
        self._fails: dict[str, int] = {}
        self._last_ok: dict[str, float] = {}
        self._names: dict[str, str] = {}
        self._kind_cache: dict[str, Kind] = {}
        self._kind_miss: dict[str, float] = {}
        self._last_full_scan = 0.0
        self._catalog: list[tuple[str, str, str]] = []  # (name, addr, kind_hint)

    # ------------------------------------------------------------------
    def available(self) -> bool:
        return _BT_OK

    @property
    def error(self) -> str:
        return _BT_ERR

    # ------------------------------------------------------------------
    def _scan(self) -> list[tuple[str, str, str]]:
        """返回 [(name, addr, dev_id)]，同时缓存设备名。"""
        found: dict[str, tuple[str, str]] = {}
        selectors = []
        try:
            selectors.append(BluetoothLEDevice.get_device_selector_from_pairing_state(True))
        except Exception:  # noqa: BLE001
            pass
        try:
            selectors.append(BluetoothDevice.get_device_selector_from_pairing_state(True))
        except Exception:  # noqa: BLE001
            pass

        for sel in selectors:
            try:
                infos = _await(DeviceInformation.find_all_async(sel, _EXTRA_PROPS), 8.0)
            except Exception:  # noqa: BLE001
                continue
            if not infos:
                continue
            for info in infos:
                try:
                    name = (info.name or "").strip()
                    addr = addr_of(info)
                    dev_id = str(getattr(info, "id", "") or "")
                except Exception:  # noqa: BLE001
                    continue
                if not addr:
                    continue
                prev = found.get(addr)
                if prev is None or (name and len(name) > len(prev[0])):
                    found[addr] = (name, dev_id)
        self._names.update({a: n for a, (n, _i) in found.items()})
        self._last_full_scan = time.time()
        return [(n, a, i) for a, (n, i) in found.items()]

    # ------------------------------------------------------------------
    def _device_for(self, addr: str, dev_id: str = "", timeout: float = 3.0):
        dev = self._devices.get(addr)
        if dev is not None:
            return dev
        # 优先用 AEP 设备 ID 打开：这一路会顺带建立 GATT 会话，
        # 比按地址构造后再查服务稳定（后者常拿到 connection_status=0 的空服务表）。
        if dev_id:
            try:
                dev = _await(BluetoothLEDevice.from_id_async(dev_id), timeout)
            except Exception:  # noqa: BLE001
                dev = None
        if dev is None:
            try:
                dev = _await(BluetoothLEDevice.from_bluetooth_address_async(int(addr, 16)), timeout)
            except Exception:  # noqa: BLE001
                dev = None
        if dev is not None:
            self._devices[addr] = dev
            _dbg(f"{addr} 打开成功 via={'id' if dev_id else 'addr'}")
        else:
            _dbg(f"{addr} 打开失败")
        return dev

    def _read_char_byte(self, service, char_uuid, timeout: float) -> Optional[int]:
        """读某个特征值的第一个字节（电量、状态位都是一字节）。"""
        try:
            result = _await(service.get_characteristics_for_uuid_async(char_uuid, _CACHE_MODE_UNCACHED), timeout)
        except Exception:  # noqa: BLE001
            return None
        chars = list(getattr(result, "characteristics", []) or []) if result else []
        if not chars:
            return None
        try:
            read = _await(chars[0].read_value_async(_CACHE_MODE_UNCACHED), timeout)
        except Exception:  # noqa: BLE001
            return None
        if read is None or getattr(read, "value", None) is None:
            return None
        try:
            reader = DataReader.from_buffer(read.value)
            return int(reader.read_byte())
        except Exception:  # noqa: BLE001
            return None

    def _read_status(self, addr: str, dev_id: str = "") -> Optional[Tuple[int, Optional[bool], Optional[bool]]]:
        """返回 (电量, 是否充电, 是否已连接)；读不到返回 None。"""
        dev = self._device_for(addr, dev_id)
        _dbg(f"{addr} open={dev is not None}")
        if dev is None:
            _dbg(f"{addr} 打不开设备")
            return None
        connected: Optional[bool] = None
        try:
            connected = int(dev.connection_status) == 1
            _dbg(f"{addr} connection_status={connected}")
        except Exception:  # noqa: BLE001
            pass
        services = []
        for attempt in range(3):
            err = ""
            try:
                services_result = _await(dev.get_gatt_services_for_uuid_async(BATTERY_SERVICE, _CACHE_MODE_UNCACHED), 3.5)
            except Exception as exc:  # noqa: BLE001
                services_result = None
                err = repr(exc)
            services = list(getattr(services_result, "services", []) or []) if services_result else []
            _dbg(f"{addr} 第{attempt + 1}次查服务：结果={'有' if services_result else '空'} 服务数={len(services)} 异常={err}")
            if services:
                break
            # 蓝牙鼠标空闲时会断链，刚唤醒时查服务会拿到空表；重开一次再试
            if attempt < 2:
                self._devices.pop(addr, None)
                time.sleep(0.6)
                dev = self._device_for(addr, dev_id)
                if dev is None:
                    _dbg(f"{addr} 重开失败")
                    return None
        if not services:
            return None

        level = self._read_char_byte(services[0], BATTERY_LEVEL, 2.5)
        _dbg(f"{addr} 电量={level}")
        if level is None or not (0 <= level <= 100):
            return None

        # 0x2BED Battery Level Status：最低两位 1=充电中，2/3=未充电
        charging: Optional[bool] = None
        flags = self._read_char_byte(services[0], BATTERY_LEVEL_STATUS, 1.2)
        if flags is not None:
            state = flags & 0x03
            if state == 1:
                charging = True
            elif state in (2, 3):
                charging = False
        # 刚打开时 connection_status 往往还是 0（GATT 会话是读取时才建立的），
        # 既然电量已经读到手，就按已连接处理
        return level, charging, True

    # ------------------------------------------------------------------
    def _kind_from_hid(self, addr: str) -> Optional[Kind]:
        r"""按 MAC 匹配系统里的 HID 集合，用 usage 判断设备类型。

        蓝牙 HID 设备的路径形如
        `\\?\HID#{00001812-...}_Dev_VID&02374a_PID&a330_REV&0803_dc045c8ce995&Col05...`，
        末段带 MAC，逐条比对就能拿到 usage；比读报告描述符可靠（HID 服务的
        特征值在 Windows 的 GATT 缓存里通常是空的）。
        """
        try:
            from . import hidio

            key = addr.lower()
            usages: dict[tuple[int, int], int] = {}
            for item in hidio.enumerate_devices():
                raw = item.get("path") or b""
                path = bytes(raw).decode("ascii", "ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
                if key in path.lower():
                    k = (hidio.usage_page(item), hidio.usage(item))
                    usages[k] = usages.get(k, 0) + 1
        except Exception:  # noqa: BLE001
            return None
        n_kb = usages.get((1, 6), 0)
        n_mouse = usages.get((1, 2), 0)
        # 游戏鼠标常为侧键挂一两个键盘集合（如 M5 PRO 有两个 1:6），
        # 带旋钮的键盘又会挂一个鼠标集合；用集合数量区分这两类复合设备
        if n_mouse and n_kb >= 2:
            return Kind.MOUSE
        if n_kb:
            return Kind.KEYBOARD
        if n_mouse:
            return Kind.MOUSE
        if usages.get((1, 5)):
            return Kind.GAMEPAD
        return None


    # ------------------------------------------------------------------
    def poll(self) -> List[DeviceReading]:
        if not _BT_OK:
            return []
        ensure_mta()
        now = time.time()
        # 设备列表变化不频繁，60 秒扫一次即可
        if not self._catalog or now - self._last_full_scan > 60:
            try:
                pairs = self._scan()
                if pairs:
                    self._catalog = [(name, addr, dev_id) for name, addr, dev_id in pairs]
                else:
                    self._catalog = [(n, a, "") for a, n in self._names.items()]
            except Exception:  # noqa: BLE001
                if not self._catalog:
                    return []

        out: List[DeviceReading] = []
        budget = 8
        for name, addr, dev_id in self._catalog:
            if self._stopping():          # 退出时别再把剩下的设备读完
                break
            if not addr:
                continue
            level, charging = self._last.get(addr, (None, None))
            connected = True
            retry_at = self._retry_at.get(addr, 0)
            if now >= retry_at and budget > 0:
                budget -= 1
                try:
                    result = self._read_status(addr, dev_id)
                except Exception:  # noqa: BLE001
                    result = None
                if result is None:
                    # 蓝牙外设空闲会断链，读不到不等于没连：短间隔重试，安静设备再退避
                    fails = self._fails.get(addr, 0) + 1
                    self._fails[addr] = fails
                    if fails >= 3:
                        wait = 180
                    elif fails >= 2:
                        wait = 60
                    else:
                        wait = 20
                    self._retry_at[addr] = now + wait
                    connected = bool(level is not None and now - self._last_ok.get(addr, 0) < 300)
                else:
                    level, charging, conn = result
                    if conn is not None:
                        connected = conn
                    self._last[addr] = (level, charging)
                    self._last_ok[addr] = now
                    self._fails[addr] = 0
                    self._retry_at[addr] = now
            elif now < retry_at:
                # 退避期间沿用上次读数；5 分钟内读到过就仍算在线，只是暂时读不到
                connected = bool(level is not None and now - self._last_ok.get(addr, 0) < 300)

            # 离线超过宽限期后，旧读数不再冒充实时电量；保留在 extra 里供详情查看
            extra = {"raw_name": name}
            if not connected and level is not None:
                extra["last_battery"] = level
                extra["last_ts"] = self._last_ok.get(addr, 0)
                level = None
                charging = None

            shown = name or self._names.get(addr, "")
            if not shown:
                shown = f"蓝牙设备 {addr[-4:]}"
            kind = self._kind_cache.get(addr)
            if kind is None:
                kind = guess_kind(shown)
                if kind is Kind.UNKNOWN:
                    # 名字里看不出类型时，按 HID 集合的 usage 判一次；
                    # 设备休眠时它的 HID 集合可能不在，所以判定失败 10 分钟后再试
                    miss_at = self._kind_miss.get(addr, 0)
                    if now - miss_at > 120:
                        found = self._kind_from_hid(addr)
                        if found is not None:
                            kind = found
                            self._kind_cache[addr] = found
                        else:
                            self._kind_miss[addr] = now
            out.append(
                DeviceReading(
                    id=f"bt:{addr}",
                    name=shown,
                    kind=kind,
                    battery=level,
                    charging=charging,
                    source="bluetooth",
                    address=addr,
                    connected=connected,
                    extra=extra,
                )
            )
        return out

    def close(self) -> None:
        for dev in self._devices.values():
            try:
                dev.close()
            except Exception:  # noqa: BLE001
                pass
        self._devices.clear()
