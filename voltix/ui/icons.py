"""图标绘制：设备线描图标、Logo、托盘图标（全部矢量绘制，无外部资源）。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

from ..core.models import Kind


# ---------------------------------------------------------------- 设备图标
def paint_glyph(painter: QPainter, rect: QRectF, kind: Kind, color: QColor) -> None:
    """在 rect 内绘制一个 24x24 网格风格的线描图标。"""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # 以 24x24 为设计网格，等比映射到 rect
    s = min(rect.width(), rect.height()) / 24.0
    painter.translate(rect.center())
    painter.scale(s, s)
    painter.translate(-12, -12)

    pen = QPen(color)
    pen.setWidthF(1.9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == Kind.MOUSE:
        painter.drawRoundedRect(QRectF(8.2, 3.2, 7.6, 17.6), 3.8, 3.8)
        painter.drawLine(QPointF(12, 3.6), QPointF(12, 9.2))
        p2 = QPen(color)
        p2.setWidthF(1.6)
        painter.setPen(p2)
        painter.drawLine(QPointF(12, 6.6), QPointF(12, 8.2))
    elif kind == Kind.KEYBOARD:
        painter.drawRoundedRect(QRectF(2.6, 7.0, 18.8, 10.0), 2.6, 2.6)
        painter.setBrush(QBrush(color))
        for x in (5.8, 9.2, 12.0, 14.8, 18.2):
            painter.drawEllipse(QPointF(x, 10.6), 0.75, 0.75)
        painter.drawRoundedRect(QRectF(5.6, 13.6, 12.8, 1.5), 0.75, 0.75)
    elif kind == Kind.HEADSET:
        path = QPainterPath()
        path.moveTo(QPointF(4.4, 14.0))
        path.lineTo(QPointF(4.4, 12.2))
        path.cubicTo(QPointF(4.4, 6.4), QPointF(8.0, 3.6), QPointF(12, 3.6))
        path.cubicTo(QPointF(16.0, 3.6), QPointF(19.6, 6.4), QPointF(19.6, 12.2))
        path.lineTo(QPointF(19.6, 14.0))
        painter.drawPath(path)
        painter.drawRoundedRect(QRectF(3.0, 13.4, 4.2, 7.0), 2.1, 2.1)
        painter.drawRoundedRect(QRectF(16.8, 13.4, 4.2, 7.0), 2.1, 2.1)
    elif kind == Kind.GAMEPAD:
        body = QPainterPath()
        body.moveTo(QPointF(6.6, 8.4))
        body.lineTo(QPointF(17.4, 8.4))
        body.cubicTo(QPointF(20.4, 8.4), QPointF(21.6, 11.4), QPointF(20.6, 15.4))
        body.cubicTo(QPointF(19.8, 18.6), QPointF(17.0, 18.8), QPointF(15.6, 16.4))
        body.lineTo(QPointF(14.6, 14.8))
        body.lineTo(QPointF(9.4, 14.8))
        body.lineTo(QPointF(8.4, 16.4))
        body.cubicTo(QPointF(7.0, 18.8), QPointF(4.2, 18.6), QPointF(3.4, 15.4))
        body.cubicTo(QPointF(2.4, 11.4), QPointF(3.6, 8.4), QPointF(6.6, 8.4))
        painter.drawPath(body)
        painter.drawLine(QPointF(7.4, 11.6), QPointF(10.2, 11.6))
        painter.drawLine(QPointF(8.8, 10.2), QPointF(8.8, 13.0))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(16.2, 10.6), 0.9, 0.9)
        painter.drawEllipse(QPointF(18.0, 12.4), 0.9, 0.9)
    elif kind == Kind.SPEAKER:
        painter.drawRoundedRect(QRectF(7.0, 2.8, 10.0, 18.4), 3.0, 3.0)
        painter.drawEllipse(QPointF(12, 8.2), 2.0, 2.0)
        painter.drawEllipse(QPointF(12, 15.2), 3.0, 3.0)
    elif kind == Kind.PHONE:
        painter.drawRoundedRect(QRectF(7.2, 2.4, 9.6, 19.2), 2.6, 2.6)
        painter.drawLine(QPointF(10.4, 5.4), QPointF(13.6, 5.4))
        painter.drawEllipse(QPointF(12, 18.8), 0.9, 0.9)
    elif kind == Kind.PEN:
        painter.drawLine(QPointF(7.0, 17.4), QPointF(16.6, 7.8))
        painter.drawLine(QPointF(15.0, 5.6), QPointF(18.4, 9.0))
        painter.drawLine(QPointF(15.0, 5.6), QPointF(18.4, 9.0))
        painter.drawLine(QPointF(16.6, 7.8), QPointF(18.4, 9.0))
        painter.setBrush(QBrush(color))
        tip = QPolygonF([QPointF(7.0, 17.4), QPointF(4.6, 19.6), QPointF(6.2, 16.2)])
        painter.drawPolygon(tip)
    elif kind == Kind.LAPTOP:
        painter.drawRoundedRect(QRectF(4.4, 5.0, 15.2, 10.4), 1.8, 1.8)
        painter.drawLine(QPointF(2.4, 18.2), QPointF(21.6, 18.2))
        painter.drawLine(QPointF(4.4, 18.2), QPointF(3.6, 15.4))
        painter.drawLine(QPointF(19.6, 18.2), QPointF(20.4, 15.4))
    elif kind == Kind.WATCH:
        painter.drawRoundedRect(QRectF(8.0, 2.4, 8.0, 4.0), 1.4, 1.4)
        painter.drawRoundedRect(QRectF(8.0, 17.6, 8.0, 4.0), 1.4, 1.4)
        painter.drawRoundedRect(QRectF(6.4, 5.8, 11.2, 12.4), 3.4, 3.4)
        painter.drawLine(QPointF(12, 9.0), QPointF(12, 12.2))
        painter.drawLine(QPointF(12, 12.2), QPointF(14.0, 13.6))
    else:  # UNKNOWN / 电量符号
        painter.drawRoundedRect(QRectF(2.8, 7.4, 16.0, 9.2), 2.4, 2.4)
        painter.drawLine(QPointF(20.2, 10.2), QPointF(20.2, 13.8))
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(QRectF(5.0, 9.6, 6.4, 4.8), 1.2, 1.2)
    painter.restore()


# ---------------------------------------------------------------- Logo
def logo_pixmap(size: int, c1: str, c2: str, radius_ratio: float = 0.3) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    r = QRectF(0, 0, size, size)
    grad = QLinearGradient(r.topLeft(), r.bottomRight())
    grad.setColorAt(0, QColor(c1))
    grad.setColorAt(1, QColor(c2))
    path = QPainterPath()
    path.addRoundedRect(r, size * radius_ratio, size * radius_ratio)
    p.fillPath(path, QBrush(grad))
    # 高光
    hl = QLinearGradient(r.topLeft(), QPointF(r.center().x(), r.bottom()))
    hl.setColorAt(0, QColor(255, 255, 255, 60))
    hl.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, QBrush(hl))
    _bolt(p, r, QColor("#FFFFFF"))
    p.end()
    return pm


def _bolt(p: QPainter, r: QRectF, color: QColor, scale: float = 1.0) -> None:
    p.save()
    p.translate(r.center())
    p.scale(scale, scale)
    p.translate(-r.width() / 2, -r.height() / 2)
    w, h = r.width(), r.height()
    poly = QPolygonF(
        [
            QPointF(w * 0.56, h * 0.15),
            QPointF(w * 0.33, h * 0.54),
            QPointF(w * 0.48, h * 0.54),
            QPointF(w * 0.43, h * 0.85),
            QPointF(w * 0.68, h * 0.44),
            QPointF(w * 0.52, h * 0.44),
        ]
    )
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(color))
    p.drawPolygon(poly)
    p.restore()


# ---------------------------------------------------------------- 托盘图标
def tray_pixmap(level: int | None, color: QColor, mode: str = "battery", scale: int = 2) -> QPixmap:
    size = 16 * scale
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(scale, scale)

    if mode == "percent":
        _tray_percent(p, level, color)
    elif mode == "ring":
        pen = QPen(QColor(color.red(), color.green(), color.blue(), 70))
        pen.setWidthF(2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(QRectF(1.6, 1.6, 12.8, 12.8), 0, 360 * 16)
        if level is not None:
            pen.setColor(color)
            p.setPen(pen)
            p.drawArc(QRectF(1.6, 1.6, 12.8, 12.8), 90 * 16, -int(360 * 16 * max(0, min(100, level)) / 100))
        if level is not None and level <= 15:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(color))
            p.drawEllipse(QPointF(8, 8), 2.2, 2.2)
    elif mode == "minimal":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 45)))
        p.drawRoundedRect(QRectF(1.0, 4.2, 14.0, 7.6), 3.0, 3.0)
        if level is not None:
            w = 12.0 * max(0.0, min(1.0, level / 100.0))
            p.setBrush(QBrush(color))
            p.drawRoundedRect(QRectF(2.0, 5.2, max(2.0, w), 5.6), 2.2, 2.2)
    else:  # battery
        body = QRectF(1.2, 4.0, 12.0, 8.0)
        outline = QPen(QColor(color.red(), color.green(), color.blue(), 210), 1.6)
        outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(outline)
        p.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 34)))
        p.drawRoundedRect(body, 2.4, 2.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 210)))
        p.drawRoundedRect(QRectF(13.6, 6.4, 1.8, 3.2), 0.9, 0.9)
        if level is not None:
            frac = max(0.0, min(1.0, level / 100.0))
            inner_w = max(1.2, (body.width() - 2.6) * frac)
            p.setBrush(QBrush(color))
            p.drawRoundedRect(QRectF(body.x() + 1.3, body.y() + 1.3, inner_w, body.height() - 2.6), 1.4, 1.4)
        else:
            p.setPen(QPen(color, 1.3))
            p.drawLine(QPointF(4.0, 8.0), QPointF(10.4, 8.0))
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def _tray_percent(p: QPainter, level: int | None, color: QColor) -> None:
    """实心电池轮廓里塞一个白色百分数，16px 下也能看清。"""
    body = QRectF(0.7, 2.7, 12.7, 10.6)
    rid = QRectF(13.6, 5.9, 1.5, 4.2)
    c = QColor(color)
    if level is None:
        shell = QColor(150, 152, 165, 150)
    else:
        shell = QColor(c.red(), c.green(), c.blue(), 242)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(shell))
    p.drawRoundedRect(body, 2.6, 2.6)
    p.drawRoundedRect(rid, 0.7, 0.7)

    f = QFont("Segoe UI Variable Display")
    if not f.exactMatch():
        f = QFont("Segoe UI")
    f.setWeight(QFont.Weight.Bold)
    text = "—" if level is None else str(int(level))
    f.setPixelSize(7 if len(text) >= 3 else 9)
    p.setFont(f)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(body.adjusted(0, -0.4, 0, 0.6), Qt.AlignmentFlag.AlignCenter, text)


def app_icon(c1: str, c2: str) -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(logo_pixmap(s, c1, c2))
    return icon
