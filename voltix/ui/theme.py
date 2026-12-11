"""配色、字体与样式表。"""

from __future__ import annotations

from typing import Dict

from PySide6.QtGui import QColor, QFont

FONT_STACK = ["Segoe UI Variable Display", "Microsoft YaHei UI", "Segoe UI", "PingFang SC"]

ACCENTS: Dict[str, tuple[str, str]] = {
    "indigo": ("#5B5BF6", "#9B5CF6"),
    "violet": ("#8B5CF6", "#EC4899"),
    "ocean": ("#0EA5E9", "#22D3EE"),
    "sunset": ("#F97316", "#F43F5E"),
    "mint": ("#10B981", "#22D3EE"),
}

_BASE = {
    "light": {
        "mode": "light",
        "bg": "#EEF0F7",
        "surface": "#FFFFFF",
        "surface2": "#F5F6FB",
        "card": "#FFFFFF",
        "card_hover": "#FBFBFF",
        "text": "#0F1222",
        "text2": "#5A6076",
        "text3": "#98A0B5",
        "line": "#E9EBF3",
        "track": "#E6E9F2",
        "good": "#0FA968",
        "warn": "#E08A00",
        "bad": "#EF4444",
        "shadow": "#1B2140",
        "chip": "#F2F3FA",
        "chip_active": "#FFFFFF",
    },
    "dark": {
        "mode": "dark",
        "bg": "#080A10",
        "surface": "#12151D",
        "surface2": "#181C26",
        "card": "#171B24",
        "card_hover": "#1C212C",
        "text": "#F3F5FB",
        "text2": "#A6ADC2",
        "text3": "#6B7390",
        "line": "#242A38",
        "track": "#232939",
        "good": "#34D399",
        "warn": "#FBBF24",
        "bad": "#FB7185",
        "shadow": "#000000",
        "chip": "#1A1F2A",
        "chip_active": "#242B39",
    },
}


def palette(mode: str = "light", accent: str = "indigo") -> dict:
    mode = "dark" if mode == "dark" else "light"
    p = dict(_BASE[mode])
    a1, a2 = ACCENTS.get(accent, ACCENTS["indigo"])
    p["accent"] = a1
    p["accent2"] = a2
    p["accent_soft"] = _blend(a1, p["surface"], 0.13 if mode == "light" else 0.24)
    p["hero_from"] = a1
    p["hero_to"] = a2
    p["glass"] = _blend(p["surface"], p["bg"], 0.6)
    return p


def _blend(c1: str, c2: str, ratio: float) -> str:
    """把 c1 按比例混到 c2 上，返回不透明十六进制色（QSS / QColor 都认）。"""
    a = QColor(c1)
    b = QColor(c2)
    r = int(a.red() * ratio + b.red() * (1 - ratio))
    g = int(a.green() * ratio + b.green() * (1 - ratio))
    bl = int(a.blue() * ratio + b.blue() * (1 - ratio))
    return f"#{r:02X}{g:02X}{bl:02X}"


def font(size: int = 10, weight: int = QFont.Weight.Normal, spacing: float = 0.0) -> QFont:
    f = QFont()
    f.setFamilies(FONT_STACK)
    f.setPointSizeF(size)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def battery_color(level: int | None, p: dict) -> QColor:
    if level is None:
        return QColor(p["text3"])
    if level <= 20:
        return QColor(p["bad"])
    if level <= 45:
        return QColor(p["warn"])
    return QColor(p["good"])


def qss(p: dict) -> str:
    return f"""
    QWidget {{
        color: {p['text']};
    }}
    QToolTip {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['line']};
        border-radius: 8px;
        padding: 6px 10px;
    }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: 8px; margin: 2px 0 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {p['line']}; border-radius: 4px; min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {p['text3']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QMenu {{
        background: {p['surface']};
        border: 1px solid {p['line']};
        border-radius: 12px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 7px 26px 7px 14px;
        border-radius: 7px;
        color: {p['text']};
    }}
    QMenu::item:selected {{ background: {p['chip']}; }}
    QMenu::separator {{ height: 1px; background: {p['line']}; margin: 5px 8px; }}
    QAbstractSpinBox {{
        background: {p['surface2']};
        border: 1px solid {p['line']};
        border-radius: 9px;
        padding: 3px 6px;
        min-width: 58px;
        color: {p['text']};
    }}
    QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
        width: 14px; border: none; background: transparent;
    }}
    """
