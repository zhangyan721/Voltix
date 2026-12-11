"""电量趋势小图。"""

from __future__ import annotations

from typing import List, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class Sparkline(QWidget):
    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._points: List[Tuple[int, int]] = []
        self._color = QColor(palette["accent"])
        self.setMinimumHeight(46)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_data(self, points: List[Tuple[int, int]], color: QColor | None = None) -> None:
        self._points = list(points)
        if color is not None:
            self._color = color
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 5, -1, -5)

        # 参考格线
        grid = QPen(QColor(self.p["line"]))
        grid.setWidthF(1.0)
        p.setPen(grid)
        for frac in (0.0, 0.5, 1.0):
            y = r.top() + r.height() * frac
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))

        if len(self._points) < 2:
            p.setPen(QColor(self.p["text3"]))
            f = self.font()
            f.setPixelSize(11)
            p.setFont(f)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "正在积累数据…")
            p.end()
            return

        n = len(self._points)
        levels = [lv for _, lv in self._points]
        lo = float(min(levels))
        hi = float(max(levels))
        if hi - lo < 18:
            mid = (hi + lo) / 2.0
            lo = max(0.0, mid - 9.0)
            hi = min(100.0, mid + 9.0)
        else:
            pad = (hi - lo) * 0.18
            lo = max(0.0, lo - pad)
            hi = min(100.0, hi + pad)
        span = max(1.0, hi - lo)

        xs = [r.left() + r.width() * i / (n - 1) for i in range(n)]
        ys = [r.bottom() - r.height() * max(0.0, min(1.0, (lv - lo) / span)) for _, lv in self._points]

        path = QPainterPath(QPointF(xs[0], ys[0]))
        for i in range(1, n):
            x0, y0 = xs[i - 1], ys[i - 1]
            x1, y1 = xs[i], ys[i]
            cx = (x0 + x1) / 2
            path.cubicTo(QPointF(cx, y0), QPointF(cx, y1), QPointF(x1, y1))

        fill = QPainterPath(path)
        fill.lineTo(QPointF(xs[-1], r.bottom()))
        fill.lineTo(QPointF(xs[0], r.bottom()))
        fill.closeSubpath()
        grad = QLinearGradient(QPointF(0, r.top()), QPointF(0, r.bottom()))
        c = QColor(self._color)
        c.setAlpha(70)
        grad.setColorAt(0.0, c)
        c2 = QColor(self._color)
        c2.setAlpha(0)
        grad.setColorAt(1.0, c2)
        p.fillPath(fill, grad)

        pen = QPen(self._color)
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPath(path)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(xs[-1], ys[-1]), 3.0, 3.0)
        p.setBrush(QColor(self.p["surface"]))
        p.drawEllipse(QPointF(xs[-1], ys[-1]), 1.4, 1.4)

        p.end()
