"""动画电量环。"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget


class BatteryRing(QWidget):
    def __init__(self, palette: dict, diameter: int = 54, thickness: float = 5.4, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._d = diameter
        self._t = thickness
        self._value: float | None = None
        self._charging = False
        self._anim: QVariantAnimation | None = None
        self.setFixedSize(diameter, diameter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    # ------------------------------------------------------------
    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update()

    def set_value(self, value: int | None, charging: bool | None = None, animate: bool = True) -> None:
        if charging is not None:
            self._charging = bool(charging)
        if value is None:
            self._value = None
            self.update()
            return
        value = max(0, min(100, int(value)))
        if not animate or self._value is None:
            self._value = float(value)
            self.update()
            return
        if abs(self._value - value) < 0.5:
            self._value = float(value)
            self.update()
            return
        anim = QVariantAnimation(self)
        anim.setStartValue(float(self._value))
        anim.setEndValue(float(value))
        anim.setDuration(520)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self._on_anim)
        anim.finished.connect(self._cleanup_anim)
        self._anim = anim
        anim.start()

    def _on_anim(self, v) -> None:
        self._value = float(v)
        self.update()

    def _cleanup_anim(self) -> None:
        if self._anim:
            self._anim.deleteLater()
            self._anim = None

    # ------------------------------------------------------------
    def level_color(self) -> QColor:
        if self._value is None:
            return QColor(self.p["text3"])
        if self._value <= 20:
            return QColor(self.p["bad"])
        if self._value <= 45:
            return QColor(self.p["warn"])
        return QColor(self.p["good"])

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self._t / 2 + 0.6, self._t / 2 + 0.6, self._d - self._t - 1.2, self._d - self._t - 1.2)

        track = QPen(QColor(self.p["track"]))
        track.setWidthF(self._t)
        track.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(track)
        p.drawArc(rect, 0, 360 * 16)

        color = self.level_color()
        if self._value is not None:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            c2 = QColor(color)
            c2 = c2.lighter(118) if self.p.get("mode") == "light" else c2.lighter(112)
            grad.setColorAt(0.0, c2)
            grad.setColorAt(1.0, color)
            arc = QPen(color)
            arc.setBrush(grad)
            arc.setWidthF(self._t)
            arc.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(arc)
            span = -int(360 * 16 * self._value / 100.0)
            if abs(span) < 12:
                span = -12
            p.drawArc(rect, 90 * 16, span)

        # 中央文字
        if self._value is None:
            p.setPen(QColor(self.p["text3"]))
            p.setFont(self._font(self._d * 0.26, QFont.Weight.DemiBold))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "—")
        else:
            text = str(int(round(self._value)))
            txt_color = color if self._value <= 45 else QColor(self.p["text"])
            p.setPen(txt_color)
            size = self._d * 0.30 if not self._charging else self._d * 0.26
            p.setFont(self._font(size, QFont.Weight.DemiBold))
            shift = self._d * 0.05 if self._charging else 0
            p.drawText(self.rect().adjusted(0, int(shift), 0, int(shift)), Qt.AlignmentFlag.AlignCenter, text)
            if self._charging:
                self._paint_bolt(p, color, self._d * 0.17)
        p.end()

    def _font(self, px: float, weight) -> QFont:
        f = QFont()
        f.setFamilies(["Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI"])
        f.setPixelSize(max(9, int(px)))
        f.setWeight(weight)
        return f

    def _paint_bolt(self, p: QPainter, color: QColor, size: float) -> None:
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPolygonF

        cx = self._d / 2
        top = self._d * 0.16
        w = size
        h = size * 1.45
        pts = [
            QPointF(cx + w * 0.16, top),
            QPointF(cx - w * 0.36, top + h * 0.56),
            QPointF(cx - w * 0.02, top + h * 0.56),
            QPointF(cx - w * 0.18, top + h),
            QPointF(cx + w * 0.38, top + h * 0.40),
            QPointF(cx + w * 0.04, top + h * 0.40),
        ]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygonF(pts))
