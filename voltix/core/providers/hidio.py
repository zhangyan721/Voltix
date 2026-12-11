"""HID 公共层：设备枚举、品牌识别、报告读写。

各品牌协议（雷蛇 / 雷柏 / HyperX / …）只负责「怎么问、怎么解」，
枚举、开关设备、收发报告的细节统一放在这里，避免每个插件重复造轮子。

全部操作都是**只读**的：只发查询命令，不写配置、不改 DPI、不碰灯光。
没有 hidapi 时整体降级为空列表，不影响程序启动。
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional

log = logging.getLogger(__name__)

try:
    import hid  # type: ignore
except Exception:  # noqa: BLE001
    hid = None

# 常见外设厂商（VID → 品牌）。只用于展示，不参与协议判断。
# 只收录能确认归属的 VID；不确定的厂商靠产品字符串里的品牌词识别。
BRANDS: Dict[int, str] = {
    0x046D: "罗技",
    0x1532: "雷蛇",
    0x24AE: "雷柏",
    0x03F0: "HyperX",
    0x1038: "赛睿",
    0x1B1C: "海盗船",
    0x045E: "微软",
    0x05AC: "苹果",
    0x0B05: "华硕",
    0x1462: "微星",
    0x1044: "技嘉",
    0x04D9: "Holtek",
    0x258A: "SinoWealth",
    0x0C45: "Sonix",
    0x093A: "PixArt",
    0x0951: "金士顿",
    0x17EF: "联想",
    0x413C: "戴尔",
    0x04F2: "群光",
    0x09DA: "双飞燕",
    0x2717: "小米",
    0x0E8D: "联发科",
    0x04B4: "赛普拉斯",
    0x046E: "Behavior",
    0x05FE: "Kensington",
    0x3057: "VAXEE",
    0x3554: "Compx",
    0x260D: "Compx",
    0x1D57: "英菲克",
    0x374A: "瓦尔基里",
}

# 产品字符串里出现这些词时，直接用品牌名覆盖 VID 推断
_BRAND_WORDS = (
    ("logitech", "罗技"),
    ("razer", "雷蛇"),
    ("rapoo", "雷柏"),
    ("雷柏", "雷柏"),
    ("hyperx", "HyperX"),
    ("steelseries", "赛睿"),
    ("corsair", "海盗船"),
    ("roccat", "冰豹"),
    ("glorious", "Glorious"),
    ("keychron", "Keychron"),
    ("microsoft", "微软"),
    ("surface", "微软"),
    ("lenovo", "联想"),
    ("thinkpad", "联想"),
    ("dell", "戴尔"),
    ("hp ", "惠普"),
    ("vgn", "VGN"),
    ("vxe", "VXE"),
    ("atk", "ATK"),
    ("dareu", "达尔优"),
    ("达尔优", "达尔优"),
    ("ajazz", "黑爵"),
    ("machenike", "机械师"),
    ("机械师", "机械师"),
    ("inphic", "英菲克"),
    ("英菲克", "英菲克"),
    ("a4tech", "双飞燕"),
    ("双飞燕", "双飞燕"),
    ("fuhlen", "富勒"),
    ("rampow", "雷柏"),
    ("小米", "小米"),
    ("xiaomi", "小米"),
    ("huawei", "华为"),
    ("honor", "荣耀"),
    ("apple", "苹果"),
    ("magic mouse", "苹果"),
    ("nuphy", "NuPhy"),
    ("iqunix", "IQUNIX"),
    ("zowie", "ZOWIE"),
    ("vaxee", "VAXEE"),
    ("valkyrie", "瓦尔基里"),
    ("vk ", "瓦尔基里"),
    ("pulsar", "Pulsar"),
    ("lamzu", "LAMZU"),
    ("ninjutso", "Ninjutso"),
    ("finalmouse", "Finalmouse"),
    ("endgame", "Endgame"),
    ("pwnage", "Pwnage"),
    ("thunderobot", "雷神"),
    ("雷神", "雷神"),
)


def available() -> bool:
    return hid is not None


def enumerate_devices(vid: Optional[int] = None, pid: Optional[int] = None) -> List[dict]:
    """枚举 HID 设备。任何异常都吞掉，返回空列表。"""
    if hid is None:
        return []
    try:
        return list(hid.enumerate(vid or 0, pid or 0) or [])
    except Exception:  # noqa: BLE001
        log.debug("hid.enumerate failed", exc_info=True)
        return []


def path_key(info: dict) -> str:
    raw = info.get("path") or b""
    if isinstance(raw, (bytes, bytearray)):
        return raw.hex()
    return str(raw)


def vid_pid(info: dict) -> str:
    return f"{int(info.get('vendor_id') or 0):04X}:{int(info.get('product_id') or 0):04X}"


def brand_name(info: dict) -> str:
    product = f"{info.get('product_string') or ''} {info.get('manufacturer_string') or ''}".lower()
    for word, name in _BRAND_WORDS:
        if word in product:
            return name
    vid = int(info.get("vendor_id") or 0)
    return BRANDS.get(vid, "")


def usage_page(info: dict) -> int:
    return int(info.get("usage_page") or 0)


def usage(info: dict) -> int:
    return int(info.get("usage") or 0)


# ----------------------------------------------------------------------
# 设备开关
# ----------------------------------------------------------------------
def open_path(path, nonblocking: bool = False) -> Optional[object]:
    if hid is None or not path:
        return None
    try:
        dev = hid.device()
        dev.open_path(path)
    except Exception as exc:  # noqa: BLE001
        log.debug("open %r failed: %s", path, exc)
        return None
    try:
        dev.set_nonblocking(1 if nonblocking else 0)
    except Exception:  # noqa: BLE001
        pass
    return dev


def close_device(dev) -> None:
    if dev is None:
        return
    try:
        dev.close()
    except Exception:  # noqa: BLE001
        pass


def read_report(dev, size: int = 64, timeout_ms: int = 120) -> Optional[bytes]:
    """读一条输入报告；没有数据时返回 None。"""
    if dev is None:
        return None
    try:
        data = dev.read(max(8, size), max(0, timeout_ms))
    except Exception:  # noqa: BLE001
        return None
    if not data:
        return None
    return bytes(data)


def drain(dev, size: int = 64, limit: int = 24, timeout_ms: int = 8) -> None:
    """丢掉积压的输入报告（鼠标移动、按键事件等）。"""
    for _ in range(max(1, limit)):
        if read_report(dev, size, timeout_ms) is None:
            return


def write_output(dev, payload: bytes, pad_to: int = 0) -> bool:
    """发一条输出报告；pad_to>0 时补零到指定长度（Windows 要求长度严格匹配）。"""
    if dev is None:
        return False
    data = bytes(payload)
    if pad_to and len(data) < pad_to:
        data = data + bytes(pad_to - len(data))
    try:
        return dev.write(data) >= 0
    except Exception:  # noqa: BLE001
        return False


def get_feature(dev, report_id: int = 0, length: int = 64) -> Optional[bytes]:
    if dev is None:
        return None
    try:
        data = dev.get_feature_report(report_id, length)
    except Exception:  # noqa: BLE001
        return None
    return bytes(data) if data else None


def send_feature(dev, payload: bytes) -> bool:
    if dev is None:
        return False
    try:
        return dev.send_feature_report(bytes(payload)) >= 0
    except Exception:  # noqa: BLE001
        return False


# ----------------------------------------------------------------------
# 标准 HID 电量：0x06/0x20（Battery Strength）与 0x85/0x65（Absolute SOC）
# ----------------------------------------------------------------------
_BATTERY_USAGE_PAGES = (0x06, 0x85)
_BATTERY_USAGES = (0x20, 0x65)


def _signed(value: int, size: int) -> int:
    if 0 < size <= 4 and value & (1 << (size * 8 - 1)):
        return value - (1 << (size * 8))
    return value


def parse_battery_reports(data: bytes) -> List[dict]:
    """从 HID 报告描述符里找出标准电量字段所在的报告与位偏移。

    返回项的键：report_type（input/feature）、report_id、bit_offset、
    bit_size、logical_min、logical_max。解析失败时返回空列表，不影响调用方。
    """
    out: List[dict] = []
    if not data:
        return out
    page = report_id = bit_size = report_count = 0
    logical_min = logical_max = 0
    usages: List[tuple[int, int]] = []
    usage_range: Optional[tuple[int, int, int]] = None
    offsets: Dict[tuple[int, int], int] = {}
    i = 0
    while i < len(data):
        prefix = data[i]
        i += 1
        if prefix == 0xFE:                       # long item
            if i >= len(data):
                break
            size = data[i]
            i += 1 + size + 2
            continue
        size = prefix & 0x03
        size = 4 if size == 3 else size
        if i + size > len(data):
            break
        value = int.from_bytes(data[i:i + size], "little")
        i += size
        tag = (prefix >> 4) & 0x0F
        typ = (prefix >> 2) & 0x03          # 0 main / 1 global / 2 local
        if typ == 1:                             # Global（tag 为 4 位编号）
            if tag == 0x00:                      # Usage Page
                page = value
            elif tag == 0x08:                    # Report ID
                report_id = value
            elif tag == 0x07:                    # Report Size
                bit_size = value
            elif tag == 0x09:                    # Report Count
                report_count = value
            elif tag == 0x01:                    # Logical Minimum
                logical_min = _signed(value, size)
            elif tag == 0x02:                    # Logical Maximum
                logical_max = _signed(value, size)
        elif typ == 2:                           # Local
            if tag == 0x00:                      # Usage
                usages.append((page, value))
            elif tag == 0x01:                    # Usage Minimum
                usage_range = (page, value, value)
            elif tag == 0x02 and usage_range is not None:  # Usage Maximum
                usage_range = (usage_range[0], usage_range[1], value)
        elif typ == 0:                           # Main item
            if tag in (0x08, 0x09, 0x0B):        # Input / Output / Feature
                key = (tag, report_id)
                offset = offsets.get(key, 0)
                hit = any(p in _BATTERY_USAGE_PAGES and u in _BATTERY_USAGES
                          for p, u in usages)
                if usage_range is not None and usage_range[0] in _BATTERY_USAGE_PAGES:
                    wanted = 0x20 if usage_range[0] == 0x06 else 0x65
                    hit = hit or usage_range[1] <= wanted <= usage_range[2]
                if hit and tag in (0x08, 0x0B):
                    out.append({
                        "report_type": "feature" if tag == 0x0B else "input",
                        "report_id": report_id,
                        "bit_offset": offset,
                        "bit_size": bit_size,
                        "logical_min": logical_min,
                        "logical_max": logical_max,
                    })
                offsets[key] = offset + max(0, bit_size) * max(0, report_count)
            usages = []
            usage_range = None
    return out


def read_standard_battery(dev) -> Optional[int]:
    """读取标准电量 usage；设备没有声明或读数无效时返回 None。"""
    if dev is None:
        return None
    try:
        descriptor = bytes(dev.get_report_descriptor() or b"")
    except Exception:  # noqa: BLE001
        return None
    for cap in parse_battery_reports(descriptor):
        n = cap["bit_size"]
        off = cap["bit_offset"]
        if n <= 0 or n > 32:
            continue
        length = max(9, (off + n) // 8 + 1)
        try:
            if cap["report_type"] == "feature":
                report = get_feature(dev, cap["report_id"], length)
            elif hasattr(dev, "get_input_report"):
                data = dev.get_input_report(cap["report_id"], length)
                report = bytes(data) if data else None
            else:
                continue
        except Exception:  # noqa: BLE001
            continue
        if not report:
            continue
        start = 1 + off // 8          # hidapi 返回的第一个字节是 report id
        span = ((off % 8) + n + 7) // 8
        if len(report) < start + span:
            continue
        chunk = int.from_bytes(report[start:start + span], "little")
        raw = (chunk >> (off % 8)) & ((1 << n) - 1)
        low, high = cap["logical_min"], cap["logical_max"]
        if low == high:
            continue
        if low >= 0 and high <= 100:
            percent = raw
        else:
            percent = int(round((raw - low) * 100.0 / (high - low)))
        if 0 <= percent <= 100:
            return percent
    return None


# ----------------------------------------------------------------------
# 诊断
# ----------------------------------------------------------------------
def describe(info: dict) -> dict:
    return {
        "vid_pid": vid_pid(info),
        "brand": brand_name(info),
        "usage": f"{usage_page(info):04X}:{usage(info):04X}",
        "interface": info.get("interface_number"),
        "product": (info.get("product_string") or "").strip(),
        "manufacturer": (info.get("manufacturer_string") or "").strip(),
        "serial": (info.get("serial_number") or "").strip(),
        "path": path_key(info)[:48],
    }


def dump_inventory() -> List[dict]:
    """列出本机全部 HID 设备，供 --hidscan 排查用。"""
    out = []
    for info in enumerate_devices():
        try:
            out.append(describe(info))
        except Exception:  # noqa: BLE001
            continue
    return out


def wait(ms: int) -> None:
    time.sleep(max(0, ms) / 1000.0)
