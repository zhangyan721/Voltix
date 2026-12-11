"""生成安装向导左侧的品牌图（164x314 BMP，NSIS MUI 要求）。

用法：python installer/make_wizard_bmp.py
产物：assets/wizard.bmp
"""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPen

W, H = 164, 314
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "wizard.bmp")


def draw(path: str) -> None:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841
    img = QImage(W, H, QImage.Format.Format_RGB32)
    img.fill(QColor("#0B0E1F"))

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    # 背景：深紫蓝渐变
    grad = QLinearGradient(0, 0, 0, H)
    grad.setColorAt(0.0, QColor("#171C3E"))
    grad.setColorAt(0.55, QColor("#101433"))
    grad.setColorAt(1.0, QColor("#0A0C1B"))
    p.fillRect(QRectF(0, 0, W, H), grad)

    # 顶部柔光
    glow = QLinearGradient(0, 0, 0, 150)
    glow.setColorAt(0.0, QColor(124, 92, 255, 70))
    glow.setColorAt(1.0, QColor(124, 92, 255, 0))
    p.fillRect(QRectF(0, 0, W, 150), glow)

    # 电量环
    cx, cy, r = W / 2, 104, 40
    ring_bg = QPen(QColor(255, 255, 255, 26), 7)
    ring_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(ring_bg)
    p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), 0, 360 * 16)

    ring = QPen(QColor("#7C5CFF"), 7)
    ring.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(ring)
    p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), 90 * 16, -282 * 16)  # 78%

    # 环内闪电
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#E9E6FF"))
    from PySide6.QtGui import QPolygonF

    bolt = QPolygonF(
        [
            QPointF(cx + 3, cy - 19),
            QPointF(cx - 10, cy + 3),
            QPointF(cx - 1, cy + 3),
            QPointF(cx - 4, cy + 19),
            QPointF(cx + 10, cy - 4),
            QPointF(cx + 1, cy - 4),
        ]
    )
    p.drawPolygon(bolt)

    # 字标
    p.setPen(QColor("#F5F3FF"))
    f = QFont("Segoe UI", 15)
    f.setBold(True)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
    p.setFont(f)
    p.drawText(QRectF(0, 168, W, 26), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, "VOLTIX")

    p.setPen(QColor(196, 192, 224, 200))
    f2 = QFont("Microsoft YaHei UI", 8)
    p.setFont(f2)
    p.drawText(QRectF(0, 194, W, 20), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, "外设电量管家")

    # 分隔线 + 说明
    p.setPen(QPen(QColor(255, 255, 255, 26), 1))
    p.drawLine(QPointF(36, 232), QPointF(W - 36, 232))

    p.setPen(QColor(150, 148, 178, 190))
    f3 = QFont("Microsoft YaHei UI", 7)
    p.setFont(f3)
    p.drawText(QRectF(0, 240, W, 16), Qt.AlignmentFlag.AlignHCenter, "只读电量数据")
    p.drawText(QRectF(0, 256, W, 16), Qt.AlignmentFlag.AlignHCenter, "不联网 · 不上传")

    p.end()
    img.save(path, "BMP")
    print("saved:", path, img.width(), img.height())


if __name__ == "__main__":
    draw(OUT)
    sys.exit(0)
