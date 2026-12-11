"""设备与电量数据模型。"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Kind(str, Enum):
    MOUSE = "mouse"
    KEYBOARD = "keyboard"
    HEADSET = "headset"
    GAMEPAD = "gamepad"
    SPEAKER = "speaker"
    PHONE = "phone"
    PEN = "pen"
    LAPTOP = "laptop"
    WATCH = "watch"
    UNKNOWN = "unknown"


KIND_LABEL = {
    Kind.MOUSE: "鼠标",
    Kind.KEYBOARD: "键盘",
    Kind.HEADSET: "耳机",
    Kind.GAMEPAD: "手柄",
    Kind.SPEAKER: "音箱",
    Kind.PHONE: "手机",
    Kind.PEN: "触控笔",
    Kind.LAPTOP: "本机电池",
    Kind.WATCH: "手表",
    Kind.UNKNOWN: "外设",
}

# 分类筛选：键鼠 / 音频 / 游戏 / 其它
KIND_GROUP = {
    Kind.MOUSE: "input",
    Kind.KEYBOARD: "input",
    Kind.PEN: "input",
    Kind.HEADSET: "audio",
    Kind.SPEAKER: "audio",
    Kind.GAMEPAD: "play",
    Kind.PHONE: "other",
    Kind.WATCH: "other",
    Kind.LAPTOP: "other",
    Kind.UNKNOWN: "other",
}

SOURCE_LABEL = {
    "bluetooth": "蓝牙",
    "ble": "蓝牙 LE",
    "classic": "蓝牙经典",
    "hidpp": "无线接收器",
    "vendor": "品牌协议",
    "hid": "HID 设备",
    "usb": "USB",
    "system": "系统",
    "demo": "演示",
}


@dataclass
class DeviceReading:
    id: str
    name: str
    kind: Kind = Kind.UNKNOWN
    battery: Optional[int] = None
    charging: Optional[bool] = None
    source: str = "bluetooth"
    address: str = ""
    vendor: str = ""
    connected: Optional[bool] = None
    extra: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    # ---------- 展示辅助 ----------
    @property
    def kind_label(self) -> str:
        return KIND_LABEL.get(self.kind, "外设")

    @property
    def source_label(self) -> str:
        return SOURCE_LABEL.get(self.source, self.source)

    @property
    def group(self) -> str:
        return KIND_GROUP.get(self.kind, "other")

    @property
    def level_text(self) -> str:
        return "—" if self.battery is None else f"{int(self.battery)}%"

    @property
    def subtitle(self) -> str:
        bits = [] if self.kind_label in (self.name or "") else [self.kind_label]
        bits.append(self.source_label)
        if self.charging:
            bits.append("充电中")
        if self.connected is False:
            bits.append("未连接")
        return " · ".join(bits)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind.value,
            "battery": self.battery,
            "charging": self.charging,
            "source": self.source,
            "address": self.address,
            "vendor": self.vendor,
            "connected": self.connected,
            "extra": self.extra,
            "ts": self.ts,
        }


_WORD_CACHE: dict[str, "re.Pattern[str]"] = {}


def _word(word: str) -> "re.Pattern[str]":
    """ascii 词匹配：长纯字母词允许词尾接字母（airpod → airpods），
    含数字的型号（g502、vt9）要求两端都是边界，避免误命中。"""
    pat = _WORD_CACHE.get(word)
    if pat is None:
        if len(word) >= 5 and word.isalpha():
            expr = rf"(?<![0-9a-z]){re.escape(word)}"
        else:
            expr = rf"(?<![0-9a-z]){re.escape(word)}(?![0-9a-z])"
        pat = re.compile(expr)
        _WORD_CACHE[word] = pat
    return pat


def _hit(text: str, words: tuple) -> bool:
    """ASCII 词按词边界匹配（避免 f1 命中 "nf1"），中文按包含匹配。"""
    for w in words:
        if w.isascii():
            if _word(w).search(text):
                return True
        elif w in text:
            return True
    return False


# 品牌识别：只影响展示，不参与电量协议判断
_VENDORS = (
    ("罗技", ("logitech", "logi ", "mx master", "mx anywhere", "g502", "g304", "g pro x", "罗技")),
    ("雷蛇", ("razer", "deathadder", "viper", "basilisk", "naga", "orochi", "雷蛇")),
    ("雷柏", ("rapoo", "雷柏")),
    ("VGN", ("vgn", "vxe", "atk", "dragonfly")),
    ("达尔优", ("dareu", "达尔优")),
    ("黑爵", ("ajazz", "黑爵")),
    ("机械师", ("machenike", "机械师")),
    ("英菲克", ("inphic", "英菲克")),
    ("双飞燕", ("a4tech", "双飞燕", "bloody", "血手")),
    ("富勒", ("fuhlen", "富勒")),
    ("雷神", ("thunderobot", "雷神")),
    ("赛睿", ("steelseries", "rival", "sensei", "aerox", "赛睿")),
    ("海盗船", ("corsair", "dark core", "scimitar", "海盗船")),
    ("HyperX", ("hyperx", "pulsefire")),
    ("冰豹", ("roccat", "kone", "冰豹")),
    ("ZOWIE", ("zowie", "卓威")),
    ("VAXEE", ("vaxee",)),
    ("Glorious", ("glorious", "model o", "model d")),
    ("Pulsar", ("pulsar", "xlite")),
    ("LAMZU", ("lamzu", "atlantis")),
    ("微软", ("microsoft", "surface", "sculpt", "designer mouse", "微软")),
    ("苹果", ("apple", "magic mouse", "magic keyboard", "苹果")),
    ("联想", ("lenovo", "thinkpad", "thinkplus", "联想")),
    ("戴尔", ("dell", "戴尔")),
    ("惠普", ("hp ", "hewlett", "惠普")),
    ("华硕", ("asus", "rog ", "玩家国度", "华硕")),
    ("小米", ("xiaomi", "mi mouse", "小米")),
    ("华为", ("huawei", "华为")),
    ("荣耀", ("honor", "荣耀")),
    ("Keychron", ("keychron",)),
    ("NuPhy", ("nuphy",)),
    ("IQUNIX", ("iqunix",)),
    ("Akko", ("akko",)),
    ("Ducky", ("ducky",)),
    ("Anker", ("anker", "soundcore")),
    ("漫步者", ("edifier", "漫步者")),
    ("罗技 G", ("logitech g",)),
)


def brand_of(name: str) -> str:
    text = (name or "").lower()
    if not text:
        return ""
    for brand, words in _VENDORS:
        if any(w in text for w in words):
            return brand
    return ""


def guess_kind(name: str) -> Kind:
    n = (name or "").lower()
    table = (
        (
            Kind.MOUSE,
            (
                "mouse", "mice", "鼠标", "trackball", "trackpad",
                # 罗技
                "mx master", "mx anywhere", "mx vertical", "lift", "superlight", "gpw",
                "g102", "g304", "g305", "g403", "g502", "g603", "g604", "g703", "g903",
                "g pro", "m170", "m185", "m220", "m330", "m590", "m650", "m720", "m750",
                # 雷蛇
                "razer", "deathadder", "viper", "basilisk", "naga", "orochi", "mamba",
                "lancehead", "abyssus", "atheris", "krait", "cobra", "pro click",
                # 赛睿 / 海盗船 / 冰豹 / HyperX
                "rival", "sensei", "aerox", "prime wireless", "kinzu",
                "scimitar", "harpoon", "katar", "m65", "sabre", "nightsword", "ironclaw",
                "dark core", "glaive", "kone", "kain", "burst", "kova", "pulsefire", "haste",
                # 其他
                "model o", "model d", "model i", "xlite", "x2h", "atlantis", "thorn",
                "outset", "ec2", "fk2", "za13", "xm1", "xm2", "op1", "starlight",
                "ultralight", "skoll", "hsk", "magic mouse", "arc mouse", "precision mouse",
                "sculpt", "vertical", "anywhere", "vt3", "vt9", "vt1", "mt760",
                "a950", "a900", "em901", "aj139", "m618", "g304x", "dragonfly",
                "vk m5", "vk m3",
            ),
        ),
        (Kind.KEYBOARD, (
            "keyboard", "keys", "键盘", "keychron", "anne pro", "k380", "k580", "k850",
            "craft", "mx keys", "nuphy", "iqunix", "akko", "ducky", "hhkb", "wooting",
            "g915", "blackwidow", "huntsman", "k70", "k65", "apex pro", "magic keyboard",
            "n87", "s99", "v98", "neon75", "neon68", "闪75",
            "vk 87", "vk 99",
        )),
        (Kind.HEADSET, ("headset", "headphone", "earbud", "airpod", "buds", "耳机", "耳麦",
                        "wh-1000", "qc", "freebuds", "soundcore", "maxwell", "siren")),
        (Kind.GAMEPAD, ("controller", "gamepad", "手柄", "xbox wireless", "dualsense",
                        "dualshock", "joy-con", "8bitdo", "cyclone pro", "sapjoy")),
        (Kind.SPEAKER, ("speaker", "soundlink", "音箱", "bose", "jbl", "marshall", "flip")),
        (Kind.PHONE, ("phone", "iphone", "pixel", "手机", "galaxy")),
        (Kind.PEN, ("stylus", "pen", "触控笔", "apple pencil", "surface pen")),
        (Kind.WATCH, ("watch", "手表", "band", "手环")),
    )
    for kind, words in table:
        if _hit(n, words):
            return kind
    return Kind.UNKNOWN
