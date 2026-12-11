"""通用小控件：开关、图标按钮、胶囊标签、设备图标底座。"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Property,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QAbstractButton, QPushButton, QWidget

from ...core.models import Kind
from .. import theme
from ..icons import paint_glyph


# ------------------------------------------------------------------ 开关
class Switch(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked: bool = False, palette: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.p = palette or theme.palette("light")
        self._checked = checked
        self._offset = 1.0 if checked else 0.0
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_offset(self) -> float:
        return self._offset

    def set_offset(self, v: float) -> None:
        self._offset = float(v)
        self.update()

    offset = Property(float, get_offset, set_offset)

    def isChecked(self) -> bool:  # noqa: N802
        return self._checked

    def setChecked(self, value: bool, animate: bool = True) -> None:  # noqa: N802
        value = bool(value)
        if value == self._checked:
            return
        self._checked = value
        target = 1.0 if value else 0.0
        self._anim.stop()
        if animate:
            self._anim.setStartValue(self._offset)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.set_offset(target)
        self.toggled.emit(value)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked)
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        h = self.height()
        w = self.width()
        track = QRectF(1, 1, w - 2, h - 2)
        off = QColor(self.p["track"])
        on = QColor(self.p["accent"])
        # 渐变过渡
        t = self._offset
        col = QColor(
            int(off.red() + (on.red() - off.red()) * t),
            int(off.green() + (on.green() - off.green()) * t),
            int(off.blue() + (on.blue() - off.blue()) * t),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(track, (h - 2) / 2, (h - 2) / 2)
        knob_d = h - 6
        x = 3 + t * (w - 6 - knob_d)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, 3, knob_d, knob_d))
        p.end()


# ------------------------------------------------------------------ 图标按钮
class IconButton(QAbstractButton):
    def __init__(self, name: str, palette: dict, size: int = 30, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._name = name
        self._hover = False
        self._down = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.size()

    def enterEvent(self, e) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:  # noqa: N802
        self._down = True
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        self._down = False
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._hover:
            bg = QColor(self.p["text"])
            bg.setAlpha(20 if not self._down else 32)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawEllipse(r)
        color = QColor(self.p["text2"] if not self._hover else self.p["text"])
        _glyph(p, self._name, r, color, 1.7)
        p.end()


def _glyph(p: QPainter, name: str, r: QRectF, color: QColor, width: float = 1.7) -> None:
    s = min(r.width(), r.height()) / 2.6  # 图标占按钮 60% 左右
    p.save()
    p.translate(r.center())
    pen = QPen(color)
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    k = s / 8.0  # 8 单位半径网格

    if name == "close":
        p.drawLine(QPointF(-4 * k, -4 * k), QPointF(4 * k, 4 * k))
        p.drawLine(QPointF(4 * k, -4 * k), QPointF(-4 * k, 4 * k))
    elif name == "back":
        p.drawLine(QPointF(3.6 * k, -5 * k), QPointF(-2.6 * k, 0))
        p.drawLine(QPointF(-2.6 * k, 0), QPointF(3.6 * k, 5 * k))
    elif name == "chevron":
        p.drawLine(QPointF(-3 * k, -4.6 * k), QPointF(2 * k, 0))
        p.drawLine(QPointF(2 * k, 0), QPointF(-3 * k, 4.6 * k))
    elif name == "refresh":
        path = QPainterPath()
        path.arcMoveTo(QRectF(-5 * k, -5 * k, 10 * k, 10 * k), 55)
        path.arcTo(QRectF(-5 * k, -5 * k, 10 * k, 10 * k), 55, 285)
        p.drawPath(path)
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(2.1 * k, -5.9 * k),
                    QPointF(6.3 * k, -3.4 * k),
                    QPointF(2.0 * k, -1.2 * k),
                ]
            )
        )
    elif name == "sliders":
        p.drawLine(QPointF(-5.0 * k, -3.6 * k), QPointF(5.0 * k, -3.6 * k))
        p.drawLine(QPointF(-5.0 * k, 3.6 * k), QPointF(5.0 * k, 3.6 * k))
        p.setBrush(color)
        p.setPen(QPen(color, 1.4))
        p.drawEllipse(QPointF(2.0 * k, -3.6 * k), 1.5 * k, 1.5 * k)
        p.drawEllipse(QPointF(-1.8 * k, 3.6 * k), 1.5 * k, 1.5 * k)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "bolt":
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(1.0 * k, -6.2 * k),
                    QPointF(-3.4 * k, 0.8 * k),
                    QPointF(-0.2 * k, 0.8 * k),
                    QPointF(-1.0 * k, 6.2 * k),
                    QPointF(3.6 * k, -0.9 * k),
                    QPointF(0.2 * k, -0.9 * k),
                ]
            )
        )
    elif name == "power":
        p.drawArc(QRectF(-4.6 * k, -4.2 * k, 9.2 * k, 9.2 * k), 110 * 16, 320 * 16)
        p.drawLine(QPointF(0, -6 * k), QPointF(0, -1 * k))
    p.restore()


# ------------------------------------------------------------------ 胶囊标签
class Chip(QPushButton):
    def __init__(self, text: str, palette: dict, checkable: bool = True, parent=None) -> None:
        super().__init__(text, parent)
        self.p = palette
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._hover = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        f = theme.font(9)
        f.setWeight(QFont.Weight.Medium)
        self.setFont(f)
        self.setFixedHeight(28)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(text) + 26)

    def sizeHint(self) -> QSize:  # noqa: N802
        w = self.fontMetrics().horizontalAdvance(self.text()) + 26
        return QSize(w, 28)

    def enterEvent(self, e) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect())
        active = self.isChecked()
        if active:
            p.setPen(QPen(QColor(self.p["accent"]), 1.2))
            p.setBrush(QColor(self.p["accent_soft"]))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self.p["chip"] if not self._hover else self.p["chip_active"]))
        p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), r.height() / 2 - 1, r.height() / 2 - 1)
        p.setPen(QColor(self.p["accent"] if active else self.p["text2"]))
        p.setFont(self.font())
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


# ------------------------------------------------------------------ 设备图标底座
class DeviceTile(QWidget):
    def __init__(self, palette: dict, kind: Kind = Kind.UNKNOWN, size: int = 42, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._kind = kind
        self._color = QColor(palette["accent"])
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_state(self, kind: Kind, color: QColor) -> None:
        self._kind = kind
        self._color = color
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect())
        bg = QColor(self._color)
        bg.setAlpha(30 if self.p.get("mode") == "light" else 38)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, r.width() * 0.32, r.width() * 0.32)
        inner = r.adjusted(r.width() * 0.24, r.width() * 0.24, -r.width() * 0.24, -r.width() * 0.24)
        paint_glyph(p, inner, self._kind, self._color)
        p.end()


class Divider(QWidget):
    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self.setFixedHeight(1)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setPen(QPen(QColor(self.p["line"]), 1))
        p.drawLine(0, 0, self.width(), 0)
        p.end()


class Stepper(QWidget):
    """自绘加减器：比原生 SpinBox 更贴合整体风格。"""

    valueChanged = Signal(int)
    _BTN = 27

    def __init__(
        self,
        palette: dict,
        value: int,
        minimum: int,
        maximum: int,
        step: int = 1,
        suffix: str = "",
        width: int = 116,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.p = palette
        self._value = int(value)
        self._min = int(minimum)
        self._max = int(maximum)
        self._step = int(step)
        self._suffix = suffix
        self._hover = 0  # -1 减, 1 加
        self._press = 0
        self.setFixedSize(width, 30)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value(self) -> int:
        return self._value

    def setValue(self, v: int, emit: bool = True) -> None:  # noqa: N802
        v = max(self._min, min(self._max, int(v)))
        changed = v != self._value
        self._value = v
        self.update()
        if changed and emit:
            self.valueChanged.emit(v)

    def _side(self, x: float) -> int:
        if x < self._BTN:
            return -1
        if x > self.width() - self._BTN:
            return 1
        return 0

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        side = self._side(e.position().x())
        if side != self._hover:
            self._hover = side
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802
        self._hover = 0
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:  # noqa: N802
        side = self._side(e.position().x())
        self._press = side
        if side:
            self.setValue(self._value + (self._step if side > 0 else -self._step))
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        self._press = 0
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(self.p["line"]), 1))
        p.setBrush(QColor(self.p["surface2"]))
        p.drawRoundedRect(r, 9, 9)

        for side in (-1, 1):
            if self._hover == side:
                hr = QRectF(2, 2, self._BTN - 4, r.height() - 3) if side < 0 else QRectF(r.width() - self._BTN + 2, 2, self._BTN - 4, r.height() - 3)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(self.p["chip_active"]))
                p.drawRoundedRect(hr, 7, 7)
            cx = self._BTN / 2 if side < 0 else r.width() - self._BTN / 2
            col = QColor(self.p["text"] if self._hover == side else self.p["text2"])
            ln = QPen(col, 1.6)
            ln.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ln)
            y = r.center().y() + 0.5
            p.drawLine(QPointF(cx - 4, y), QPointF(cx + 4, y))
            if side > 0:
                p.drawLine(QPointF(cx, y - 4), QPointF(cx, y + 4))

        f = QFont()
        f.setFamilies(["Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI"])
        f.setPixelSize(13)
        f.setWeight(QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QColor(self.p["text"]))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, f"{self._value}{self._suffix}")
        p.end()
