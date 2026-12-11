"""设备卡片：折叠态一行，点击展开趋势与元信息。"""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core.models import DeviceReading, Kind
from .. import theme
from ..icons import paint_glyph
from .common import DeviceTile, IconButton
from .ring import BatteryRing
from .sparkline import Sparkline


def _rel_time(ts: float) -> str:
    if not ts:
        return "—"
    delta = max(0, int(time.time() - ts))
    if delta < 10:
        return "刚刚"
    if delta < 60:
        return f"{delta} 秒前"
    if delta < 3600:
        return f"{delta // 60} 分钟前"
    return f"{delta // 3600} 小时前"


class _Detail(QWidget):
    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 10.5, -0.5, -0.5)
        p.setPen(QPen(QColor(self.p["line"]), 1))
        p.setBrush(QColor(self.p["surface2"]))
        p.drawRoundedRect(r, 12, 12)
        p.end()


class DeviceCard(QWidget):
    toggled = Signal()

    def __init__(self, reading: DeviceReading, palette: dict, history=None, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self.reading = reading
        self.history = history
        self._expanded = False
        self._hover = False
        self._anim: Optional[QPropertyAnimation] = None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(13, 12, 13, 12)
        root.setSpacing(0)

        row = QHBoxLayout()
        row.setSpacing(11)
        self.tile = DeviceTile(palette, reading.kind, 40)
        row.addWidget(self.tile, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(3)
        self.name_label = QLabel(reading.name)
        f = theme.font(10)
        f.setWeight(QFont.Weight.DemiBold)
        self.name_label.setFont(f)
        self.name_label.setStyleSheet(f"color: {palette['text']};")
        self.sub_label = QLabel(reading.subtitle)
        fs = theme.font(8)
        self.sub_label.setFont(fs)
        self.sub_label.setStyleSheet(f"color: {palette['text3']};")
        col.addWidget(self.name_label)
        col.addWidget(self.sub_label)
        row.addLayout(col, 1)

        self.ring = BatteryRing(palette, 46, 4.6)
        row.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)

        self.chevron = IconButton("chevron", palette, 24)
        self.chevron.setEnabled(False)
        row.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)
        self.chevron.setVisible(False)

        root.addLayout(row)

        # ---------------- 展开区 ----------------
        self.detail = _Detail(palette)
        dl = QVBoxLayout(self.detail)
        dl.setContentsMargins(13, 20, 13, 13)
        dl.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(6)
        cap = QLabel("24 小时趋势")
        fc = theme.font(8)
        fc.setWeight(QFont.Weight.Medium)
        cap.setFont(fc)
        cap.setStyleSheet(f"color: {palette['text3']};")
        head.addWidget(cap)
        head.addStretch(1)
        self.update_label = QLabel("")
        self.update_label.setFont(fc)
        self.update_label.setStyleSheet(f"color: {palette['text3']};")
        head.addWidget(self.update_label)
        dl.addLayout(head)

        self.spark = Sparkline(palette)
        dl.addWidget(self.spark)

        self.meta_box = QVBoxLayout()
        self.meta_box.setSpacing(5)
        dl.addLayout(self.meta_box)
        self._meta_labels: dict[str, QLabel] = {}

        for key in ("电量", "连接方式", "品牌型号", "设备类型", "最近更新", "地址", "数据源"):
            line = QHBoxLayout()
            line.setSpacing(8)
            k = QLabel(key)
            k.setFont(theme.font(8))
            k.setStyleSheet(f"color: {palette['text3']};")
            k.setFixedWidth(52)
            v = QLabel("—")
            v.setFont(theme.font(8))
            v.setStyleSheet(f"color: {palette['text2']};")
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            line.addWidget(k)
            line.addWidget(v, 1)
            self.meta_box.addLayout(line)
            self._meta_labels[key] = v

        self.detail.setVisible(False)
        self.detail.setMaximumHeight(0)
        root.addWidget(self.detail)

        self.set_reading(reading, animate=False)

    # ------------------------------------------------------------------
    def _rebuild_meta(self, d: DeviceReading) -> None:
        level_text = d.level_text
        if d.battery is None and d.extra.get("last_battery") is not None:
            level_text += f"（上次 {d.extra['last_battery']}%）"
        last_ts = d.extra.get("last_ts") or d.ts
        rows = {
            "电量": level_text + ("（估算）" if d.extra.get("estimated") else ""),
            "连接方式": d.source_label + ("（未连接）" if d.connected is False else ""),
            "品牌型号": self._brand_text(d),
            "设备类型": d.kind_label,
            "最近更新": time.strftime("%m-%d %H:%M", time.localtime(last_ts)) if last_ts else "—",
            "地址": d.address or (d.extra.get("vid_pid") or "—"),
            "数据源": {
                "bluetooth": "WinRT GATT 电池服务",
                "hidpp": "Logitech HID++ 2.0" + ("（接收器）" if d.extra.get("receiver") else ""),
                "vendor": "厂商 HID 协议" + (f"（{d.extra.get('protocol')}）" if d.extra.get("protocol") else ""),
                "hid": "HID 输入设备" + (f"（{d.extra.get('protocol')}）" if d.extra.get("protocol") else ""),
                "system": "Windows 电源状态",
                "demo": "演示数据",
            }.get(d.source, d.source),
        }
        for k, v in rows.items():
            lbl = self._meta_labels.get(k)
            if lbl is not None:
                lbl.setText(str(v))

    @staticmethod
    def _brand_text(d: DeviceReading) -> str:
        brand = (d.vendor or "").strip()
        model = (d.extra.get("product") or "").strip() or d.name
        if brand and model and brand.lower() not in model.lower():
            return f"{brand} · {model}"
        return brand or model or "—"

    def set_reading(self, d: DeviceReading, animate: bool = True) -> None:
        self.reading = d
        self.name_label.setText(d.name)
        self.sub_label.setText(d.subtitle)
        color = theme.battery_color(d.battery, self.p)
        self.ring.set_value(d.battery, d.charging, animate=animate)
        self.tile.set_state(d.kind, color)
        # 折叠时趋势图不可见，不必为它查库、重绘
        if self._expanded:
            self._update_series()
        self._rebuild_meta(d)
        self.update()

    def _update_series(self) -> None:
        color = theme.battery_color(self.reading.battery, self.p)
        series = self._series()
        self.spark.set_data(series, color)
        if series:
            hi = max(lv for _, lv in series)
            lo = min(lv for _, lv in series)
            self.update_label.setText(f"峰 {hi}% · 谷 {lo}%")
        else:
            self.update_label.setText("暂无历史")

    def _series(self):
        if self.history is None or not self.reading:
            return []
        return self.history.series(self.reading.id, hours=24, limit=36)

    def refresh_series(self) -> None:
        if self._expanded:
            self._update_series()

    # ------------------------------------------------------------------
    def toggle(self) -> None:
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool) -> None:
        if expanded == self._expanded:
            return
        self._expanded = expanded
        target = 0
        if expanded:
            self.detail.setVisible(True)
            self._update_series()          # 展开时才拉历史
            self.detail.setMaximumHeight(16777215)
            target = self.detail.sizeHint().height()
        start = self.detail.maximumHeight()
        if start > 100000:
            start = target
        self.detail.setMaximumHeight(start)
        anim = QPropertyAnimation(self.detail, b"maximumHeight", self)
        anim.setDuration(230)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(start)
        anim.setEndValue(target)
        anim.finished.connect(lambda: self._after_anim(expanded))
        self._anim = anim
        anim.start()
        self.toggled.emit()

    def _after_anim(self, expanded: bool) -> None:
        if not expanded:
            self.detail.setVisible(False)

    # ------------------------------------------------------------------
    def enterEvent(self, e) -> None:  # noqa: N802
        self._hover = True
        self.chevron.setVisible(True)
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802
        self._hover = False
        if not self._expanded:
            self.chevron.setVisible(False)
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.toggle()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = QColor(self.p["card_hover"] if self._hover else self.p["card"])
        p.setBrush(bg)
        border = QColor(self.p["line"])
        if self._hover:
            accent = QColor(self.p["accent"])
            accent.setAlpha(90)
            border = accent
        p.setPen(QPen(border, 1))
        p.drawRoundedRect(r, 16, 16)
        p.end()


class EmptyCard(QWidget):
    def __init__(self, palette: dict, text: str, sub: str, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._text = text
        self._sub = sub
        self.setMinimumHeight(178)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(self.p["surface2"]))
        pen = QPen(QColor(self.p["line"]), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRoundedRect(r, 16, 16)

        cx = r.center().x()
        circle = QRectF(cx - 22, r.top() + 34, 44, 44)
        p.setPen(Qt.PenStyle.NoPen)
        bg = QColor(self.p["accent"])
        bg.setAlpha(26)
        p.setBrush(bg)
        p.drawEllipse(circle)
        paint_glyph(p, circle.adjusted(12, 12, -12, -12), Kind.UNKNOWN, QColor(self.p["accent"]))

        p.setPen(QColor(self.p["text2"]))
        f = theme.font(9.5)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(QRectF(r.left(), circle.bottom() + 12, r.width(), 22), Qt.AlignmentFlag.AlignHCenter, self._text)
        p.setPen(QColor(self.p["text3"]))
        p.setFont(theme.font(8.5))
        p.drawText(
            QRectF(r.left() + 18, circle.bottom() + 34, r.width() - 36, 44),
            Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
            self._sub,
        )
        p.end()
