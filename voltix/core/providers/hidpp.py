"""罗技 HID++ 2.0 电量（USB 接收器 / 蓝牙直连 / 有线）。

要点（Lightspeed 接收器的坑）：
  · 接收器把 HID++ 的短报告（7 字节，0x10）和长报告（20 字节，0x11）
    拆成两个 HID 集合（usage 0xFF00/0001 与 0xFF00/0002），
    鼠标只在长报告集合上应答，只发短报告会永远读不到电量。
  · 无线设备从休眠唤醒的第一条应答可能要 1.5~2 秒，超时给太短会被判成“不存在”。
  · 一个接收器可同时挂多个设备（索引 1~6），需要逐个探测。

依赖 hidapi（pip install hidapi）。没有安装或没有设备时静默跳过。
"""

from __future__ import annotations

import json
import time
from typing import Dict, List, Optional, Tuple

from ..models import DeviceReading, Kind, guess_kind
from .base import Provider

try:
    import hid  # type: ignore
except Exception:  # noqa: BLE001
    hid = None

try:
    from ...config import app_dir

    CACHE_PATH = app_dir() / "hidpp_cache.json"
except Exception:  # noqa: BLE001
    CACHE_PATH = None

CACHE_VERSION = 3
CACHE_TTL = 6 * 3600.0      # 发现结果有效期
LOGITECH = 0x046D

FEAT_ROOT = 0x0000
FEAT_FEATURE_SET = 0x0001
FEAT_FW_VERSION = 0x0003
FEAT_DEVICE_NAME = 0x0005
FEAT_BATTERY_VOLTAGE = 0x1000
FEAT_BATTERY_UNITARY = 0x1001
FEAT_UNIFIED_BATTERY = 0x1004

BATT_ORDER = (FEAT_UNIFIED_BATTERY, FEAT_BATTERY_UNITARY, FEAT_BATTERY_VOLTAGE)
_PROBE_FEATURES = (FEAT_UNIFIED_BATTERY, FEAT_BATTERY_UNITARY, FEAT_BATTERY_VOLTAGE, FEAT_DEVICE_NAME)

_SWID = 0x0A
_SHORT_ID = 0x10
_LONG_ID = 0x11
_SHORT_LEN = 7
_LONG_LEN = 20
_DEV_INDICES = (1, 2, 3, 4, 5, 6, 0xFF)   # 1~6 接收器通道，0xFF 直连设备


def _clamp(v: int, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, v))


def _voltage_to_percent(mv: int) -> Optional[int]:
    """单节锂电池 3.45V~4.18V 粗略映射（仅估算）。"""
    if not (3000 <= mv <= 4400):
        return None
    lo, hi = 3450.0, 4180.0
    return _clamp(int(round((mv - lo) / (hi - lo) * 100.0)))


class _Channel:
    """一个 HID++ 集合（短或长报告通道）。"""

    __slots__ = ("path", "key", "product", "usage", "long", "dev")

    def __init__(self, info: dict) -> None:
        self.path = info.get("path") or b""
        self.key = self.path.hex() if isinstance(self.path, (bytes, bytearray)) else str(self.path)
        self.product = (info.get("product_string") or "").strip()
        self.usage = int(info.get("usage") or 0)
        # usage 0x0002 基本就是长报告集合；其余先按长报告试，写失败自动退回短报告
        self.long = True
        self.dev = None

    @classmethod
    def from_cache(cls, entry: dict) -> "_Channel":
        ch = cls({"path": bytes.fromhex(entry["path"]), "product_string": entry.get("product", "")})
        ch.long = bool(entry.get("long", True))
        return ch

    # ------------------------------------------------------------------
    def open(self) -> None:
        if hid is None:
            raise RuntimeError("hidapi 不可用")
        d = hid.device()
        d.open_path(self.path)
        try:
            d.set_nonblocking(0)
        except Exception:  # noqa: BLE001
            pass
        self.dev = d

    def close(self) -> None:
        if self.dev is not None:
            try:
                self.dev.close()
            except Exception:  # noqa: BLE001
                pass
            self.dev = None

    @property
    def is_open(self) -> bool:
        return self.dev is not None

    # ------------------------------------------------------------------
    def drain(self, ms: int = 12) -> None:
        """丢掉残留的通知报文，避免和本次应答错配。"""
        if self.dev is None:
            return
        for _ in range(12):
            try:
                if not self.dev.read(64, ms):
                    return
            except Exception:  # noqa: BLE001
                return

    def _packet(self, idx: int, feat: int, func: int, params: bytes, long: bool) -> list:
        size = _LONG_LEN if long else _SHORT_LEN
        rid = _LONG_ID if long else _SHORT_ID
        pkt = [rid, idx, feat, (func << 4) | _SWID] + list(params or b"")
        return (pkt + [0] * size)[:size]

    def send(self, idx: int, feat: int, func: int, params: bytes = b"\x00\x00\x00") -> bool:
        """只发不收（用于批量唤醒）。"""
        if self.dev is None:
            return False
        try:
            if self.dev.write(self._packet(idx, feat, func, params, self.long)) >= 0:
                return True
        except Exception:  # noqa: BLE001
            pass
        if self.long:
            # 该集合其实只有短报告（out=7），退回 0x10 重发
            self.long = False
            try:
                return self.dev.write(self._packet(idx, feat, func, params, False)) >= 0
            except Exception:  # noqa: BLE001
                return False
        return False

    def wait(self, idx: int, feat: int, timeout: float) -> Tuple[str, Optional[list]]:
        """等一条属于 (idx, feat) 的应答。"""
        if self.dev is None:
            return "io", None
        deadline = time.time() + timeout
        seen: list = []
        while time.time() < deadline:
            try:
                data = self.dev.read(64, 40)
            except Exception:  # noqa: BLE001
                return "io", None
            if not data:
                continue
            data = list(data)
            seen.append(data)
            if len(data) < 7 or data[0] not in (_SHORT_ID, _LONG_ID):
                continue
            if data[1] != idx:
                continue
            if (data[3] >> 4) == 0x0F:      # HID++ 错误应答
                return "err", data
            if data[2] != feat:
                continue
            return "ok", data
        return "timeout", (seen[-1] if seen else None)

    def request(
        self,
        idx: int,
        feat: int,
        func: int,
        params: bytes = b"\x00\x00\x00",
        timeout: float = 0.6,
    ) -> Tuple[str, Optional[list]]:
        self.drain()
        if not self.send(idx, feat, func, params):
            return "io", None
        return self.wait(idx, feat, timeout)


class LogitechProvider(Provider):
    key = "hidpp"
    title = "罗技无线外设"

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._cache: List[dict] = []
        self._scanned_at = 0.0
        self._misses = 0
        self._last: Dict[str, Tuple[Optional[int], Optional[bool], bool]] = {}
        self.last_error = ""

    def available(self) -> bool:
        return bool(hid is not None and self.enabled)

    # ---------------------------------------------------------------- 发现
    @staticmethod
    def _candidates() -> List[dict]:
        try:
            infos = hid.enumerate(LOGITECH, 0) if hid else []
        except Exception:  # noqa: BLE001
            return []
        vendor = [i for i in infos if (i.get("usage_page") or 0) >= 0xFF00]
        if not vendor:            # 兜底：有些固件把 HID++ 放在普通集合里
            vendor = [i for i in infos if (i.get("usage_page") or 0) in (0x0001,)]
        # 同一个 interface 上长报告集合优先（Lightspeed 接收器）
        grouped: Dict[object, List[dict]] = {}
        for i in vendor:
            grouped.setdefault(i.get("interface_number"), []).append(i)
        picked: List[dict] = []
        for _iface, group in grouped.items():
            group.sort(key=lambda i: 0 if (i.get("usage") or 0) == 2 else 1)
            picked.append(group[0])
        picked.sort(key=lambda i: 0 if (i.get("usage") or 0) == 2 else 1)
        return picked

    def _features(self, ch: _Channel, idx: int) -> Dict[int, int]:
        found: Dict[int, int] = {}
        for fid in _PROBE_FEATURES:
            st, data = ch.request(idx, FEAT_ROOT, 0x00, bytes([fid >> 8, fid & 0xFF, 0x00]), timeout=0.8)
            if st == "ok" and data and len(data) > 6:
                fi = int(data[4])
                if 0 < fi < 0xFF:
                    found[fid] = fi
        return found

    def _device_name(self, ch: _Channel, idx: int, feat: int) -> str:
        if not feat:
            return ""
        st, data = ch.request(idx, feat, 0x00, b"\x00\x00\x00", timeout=0.8)
        if st != "ok" or not data or len(data) < 5:
            return ""
        total = int(data[4])
        if total <= 0 or total > 96:
            return ""
        raw = b""
        chunk = 0
        while len(raw) < total and chunk < 8:
            st, data = ch.request(idx, feat, 0x01, bytes([chunk]), timeout=0.8)
            if st != "ok" or not data or len(data) < 5:
                break
            part = bytes(data[4:])
            if not part:
                break
            raw += part
            chunk += 1
        text = raw[:total].decode("utf-8", "ignore").strip("\x00").strip()
        return "".join(ch for ch in text if ch.isprintable()).strip()

    def _probe(self, ch: _Channel) -> List[dict]:
        """探测该通道上所有应答的设备索引。"""
        answers: Dict[int, Tuple[int, int]] = {}
        ch.open()
        try:
            for attempt in range(2):
                for idx in _DEV_INDICES:
                    ch.send(idx, FEAT_ROOT, 0x01, b"\x00\x00\x00")
                deadline = time.time() + (2.8 if attempt == 0 else 1.8)
                while time.time() < deadline:
                    try:
                        data = ch.dev.read(64, 60)
                    except Exception:  # noqa: BLE001
                        break
                    if not data:
                        continue
                    data = list(data)
                    if len(data) < 7 or data[0] not in (_SHORT_ID, _LONG_ID):
                        continue
                    if (data[3] >> 4) == 0x0F or data[2] != FEAT_ROOT:
                        continue
                    answers[int(data[1])] = (int(data[4]), int(data[5]))
                if answers:
                    break

            devices: List[dict] = []
            for idx in sorted(answers):
                proto = answers[idx]
                feats = self._features(ch, idx)
                batt = next((f for f in BATT_ORDER if f in feats), None)
                if batt is None:
                    continue                      # 接收器自身 / 没有电池的设备
                name = self._device_name(ch, idx, feats.get(FEAT_DEVICE_NAME, 0))
                devices.append(
                    {
                        "idx": idx,
                        "name": name,
                        "kind": guess_kind(name).value if name else Kind.UNKNOWN.value,
                        "batt_id": batt,
                        "batt_feat": feats[batt],
                        "proto": f"{proto[0]}.{proto[1]}",
                    }
                )
            return devices
        finally:
            ch.close()

    def _discover(self) -> None:
        entries: List[dict] = []
        try:
            for info in self._candidates():
                ch = _Channel(info)
                try:
                    devices = self._probe(ch)
                except Exception as exc:  # noqa: BLE001
                    self.last_error = f"{type(exc).__name__}: {exc}"
                    devices = []
                if devices:
                    entries.append(
                        {
                            "path": ch.key,
                            "product": ch.product,
                            "long": ch.long,
                            "devices": devices,
                        }
                    )
        finally:
            self._cache = entries
            self._scanned_at = time.time()
            self._misses = 0
            self._save_cache()

    # ---------------------------------------------------------------- 缓存
    def _load_cache(self) -> List[dict]:
        if CACHE_PATH is None:
            return []
        try:
            raw = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(raw, dict) or raw.get("version") != CACHE_VERSION:
            return []
        if time.time() - float(raw.get("ts", 0)) > CACHE_TTL:
            return []
        out = []
        for entry in raw.get("entries", []):
            try:
                bytes.fromhex(entry["path"])
                if entry.get("devices"):
                    out.append(entry)
            except (KeyError, TypeError, ValueError):
                continue
        return out

    def _save_cache(self) -> None:
        if CACHE_PATH is None:
            return
        try:
            CACHE_PATH.write_text(
                json.dumps(
                    {"version": CACHE_VERSION, "ts": time.time(), "entries": self._cache},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    # ---------------------------------------------------------------- 读取
    def _read_battery(self, ch: _Channel, dev: dict) -> Tuple[Optional[int], Optional[bool], bool]:
        """返回 (电量, 充电中, 是否估算值)。"""
        idx = int(dev["idx"])
        feat = int(dev["batt_feat"])
        fid = int(dev["batt_id"])

        if fid == FEAT_UNIFIED_BATTERY:
            st, data = ch.request(idx, feat, 0x01, b"\x00\x00\x00", timeout=2.6)
            if st == "timeout":      # 休眠唤醒偶尔丢包，再试一次
                st, data = ch.request(idx, feat, 0x01, b"\x00\x00\x00", timeout=1.4)
            if st != "ok" or not data or len(data) < 6:
                return None, None, False
            level = int(data[4])
            ctype = int(data[6]) if len(data) > 6 else 0
            ext = int(data[7]) if len(data) > 7 else 0
            if level == 0 and ctype == 0 and ext == 0:
                return None, None, False
            if level > 100:                      # 少数设备用 0~255
                level = int(round(level * 100 / 255))
            charging = ctype >= 1 or ext in (1, 2, 3)
            return _clamp(level), charging, False

        if fid == FEAT_BATTERY_UNITARY:
            st, data = ch.request(idx, feat, 0x00, b"\x00\x00\x00", timeout=2.0)
            if st != "ok" or not data or len(data) < 5:
                return None, None, False
            level = int(data[4])
            if level > 100:
                return None, None, False
            return _clamp(level), None, False

        if fid == FEAT_BATTERY_VOLTAGE:
            st, data = ch.request(idx, feat, 0x00, b"\x00\x00\x00", timeout=2.0)
            if st != "ok" or not data or len(data) < 7:
                return None, None, False
            mv = (int(data[4]) << 8) | int(data[5])
            status = int(data[6]) & 0x07
            pct = _voltage_to_percent(mv)
            if pct is None:
                return None, None, False
            return pct, status in (1, 2), True

        return None, None, False

    # ---------------------------------------------------------------- 轮询
    def poll(self) -> List[DeviceReading]:
        if not self.available():
            return []
        now = time.time()
        if not self._cache:
            self._cache = self._load_cache()
        ttl = CACHE_TTL if self._cache else 180.0
        stale = (not self._scanned_at) or (now - self._scanned_at) > ttl
        if stale or self._misses >= 4:
            try:
                self._discover()
            except Exception as exc:  # noqa: BLE001
                self.last_error = f"{type(exc).__name__}: {exc}"
                if not self._cache:
                    return []

        out: List[DeviceReading] = []
        got_any = False
        for entry in self._cache:
            if self._stopping():
                break
            ch = _Channel.from_cache(entry)
            try:
                ch.open()
            except Exception:  # noqa: BLE001
                continue
            try:
                for dev in entry["devices"]:
                    did = f"hidpp:{entry['path']}:{dev['idx']}"
                    try:
                        level, charging, estimated = self._read_battery(ch, dev)
                    except Exception:  # noqa: BLE001
                        level, charging, estimated = None, None, False
                    if level is None:
                        cached = self._last.get(did)
                        if cached is None:
                            continue
                        level, charging, estimated = cached
                    else:
                        got_any = True
                        self._last[did] = (level, charging, estimated)

                    name = dev.get("name") or entry.get("product") or "罗技无线设备"
                    kind = Kind(dev.get("kind") or "unknown")
                    if kind == Kind.UNKNOWN:
                        kind = guess_kind(name)
                    out.append(
                        DeviceReading(
                            id=did,
                            name=name,
                            kind=kind,
                            battery=level,
                            charging=charging,
                            source="hidpp",
                            vendor="Logitech",
                            connected=True,
                            extra={
                                "receiver": int(dev["idx"]) != 0xFF,
                                "estimated": estimated,
                                "protocol": dev.get("proto", ""),
                            },
                        )
                    )
            finally:
                ch.close()

        self._misses = 0 if got_any else self._misses + 1
        return out

    def close(self) -> None:
        self._last.clear()

    # ---------------------------------------------------------------- 诊断
    def diagnose(self) -> dict:
        """枚举所有罗技 HID 集合，并把探测结果整理成可读 JSON。"""
        info: dict = {"hidapi": hid is not None, "candidates": [], "devices": []}
        if hid is None:
            return info
        try:
            infos = hid.enumerate(LOGITECH, 0)
        except Exception as exc:  # noqa: BLE001
            info["error"] = f"{type(exc).__name__}: {exc}"
            return info
        info["logitech_hid_count"] = len(infos)
        for i in infos:
            info["candidates"].append(
                {
                    "product": (i.get("product_string") or "").strip(),
                    "pid": f"0x{(i.get('product_id') or 0):04X}",
                    "usage_page": f"0x{(i.get('usage_page') or 0):04X}",
                    "usage": f"0x{(i.get('usage') or 0):04X}",
                    "interface": i.get("interface_number"),
                    "path": (i.get("path") or b"").decode("utf-8", "ignore"),
                }
            )
        for cand in self._candidates():
            ch = _Channel(cand)
            entry: dict = {
                "product": ch.product,
                "usage": f"0x{ch.usage:04X}",
                "path": ch.key[:64],
                "opened": False,
                "replies": [],
                "devices": [],
            }
            try:
                ch.open()
                entry["opened"] = True
                for idx in _DEV_INDICES:
                    st, data = ch.request(idx, FEAT_ROOT, 0x01, b"\x00\x00\x00", timeout=1.6)
                    if st == "ok" and data:
                        entry["replies"].append(
                            {"idx": idx, "status": st, "protocol": f"{data[4]}.{data[5]}"}
                        )
                    elif st == "err" and data:
                        entry["replies"].append({"idx": idx, "status": "err", "code": data[4]})
                for dev in self._probe_entries(ch):
                    entry["devices"].append(dev)
            except Exception as exc:  # noqa: BLE001
                entry["error"] = f"{type(exc).__name__}: {exc}"
            finally:
                ch.close()
            info["devices"].append(entry)
        return info

    def _probe_entries(self, ch: _Channel) -> List[dict]:
        """对已打开的通道做一次功能探测（供诊断使用）。"""
        out = []
        for idx in _DEV_INDICES:
            st, data = ch.request(idx, FEAT_ROOT, 0x01, b"\x00\x00\x00", timeout=1.2)
            if st != "ok" or not data:
                continue
            feats = self._features(ch, idx)
            batt = next((f for f in BATT_ORDER if f in feats), None)
            if batt is None:
                continue
            name = self._device_name(ch, idx, feats.get(FEAT_DEVICE_NAME, 0))
            level, charging, est = self._read_battery(
                ch,
                {"idx": idx, "batt_id": batt, "batt_feat": feats[batt]},
            )
            out.append(
                {
                    "idx": idx,
                    "name": name,
                    "battery_feature": f"0x{batt:04X}",
                    "battery": level,
                    "charging": charging,
                    "estimated": est,
                }
            )
        return out
