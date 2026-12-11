"""主面板：无边框圆角浮层 + 设备卡片列表。"""

from __future__ import annotations

import time
from typing import Dict, List

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QCursor,
    QColor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.models import DeviceReading
from . import theme
from .icons import logo_pixmap
from .settings import SettingsPage
from .widgets.card import DeviceCard, EmptyCard
from .widgets.common import Chip, IconButton

WIDTH = 456
HEIGHT = 668


class _Root(QWidget):
    """负责画出面板本体的圆角背景与极光光晕。"""

    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = 20.0

        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)

        p.setClipPath(path)
        p.fillPath(path, QColor(self.p["surface"]))

        # 左上 / 右下 极光
        c1 = QColor(self.p["accent"])
        c1.setAlpha(46 if self.p.get("mode") == "dark" else 30)
        g1 = QRadialGradient(r.width() * 0.92, -r.height() * 0.06, r.width() * 0.78)
        g1.setColorAt(0, c1)
        c1b = QColor(self.p["accent"])
        c1b.setAlpha(0)
        g1.setColorAt(1, c1b)
        p.fillRect(r, g1)

        c2 = QColor(self.p["accent2"])
        c2.setAlpha(30 if self.p.get("mode") == "dark" else 18)
        g2 = QRadialGradient(r.width() * 0.02, r.height() * 1.02, r.width() * 0.62)
        g2.setColorAt(0, c2)
        c2b = QColor(self.p["accent2"])
        c2b.setAlpha(0)
        g2.setColorAt(1, c2b)
        p.fillRect(r, g2)
        p.setClipping(False)

        border = QColor(255, 255, 255, 26) if self.p.get("mode") == "dark" else QColor(15, 18, 34, 16)
        p.setPen(QPen(border, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, radius, radius)
        p.end()


class _Fade(QWidget):
    """滚动区上下边缘的渐隐遮罩。"""

    def __init__(self, palette: dict, top: bool, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self.top = top
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        r = QRectF(self.rect())
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        solid = QColor(self.p["surface"])
        clear = QColor(solid)
        clear.setAlpha(0)
        g.setColorAt(0.0, solid if self.top else clear)
        g.setColorAt(1.0, clear if self.top else solid)
        p.fillRect(r, g)
        p.end()


class _ScrollArea(QScrollArea):
    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self._fade_top = _Fade(palette, True, self.viewport())
        self._fade_bottom = _Fade(palette, False, self.viewport())
        self.verticalScrollBar().valueChanged.connect(self._sync_fades)
        self.verticalScrollBar().rangeChanged.connect(lambda *_: self._sync_fades())

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._sync_fades()

    def refresh_fades(self) -> None:
        self._sync_fades()

    def _sync_fades(self) -> None:
        vp = self.viewport()
        h = 26
        self._fade_top.setGeometry(0, 0, vp.width(), h)
        self._fade_bottom.setGeometry(0, vp.height() - h, vp.width(), h)
        bar = self.verticalScrollBar()
        self._fade_top.setVisible(bar.value() > 0)
        self._fade_bottom.setVisible(bar.value() < bar.maximum())
        self._fade_top.raise_()
        self._fade_bottom.raise_()


class HeroCard(QWidget):
    """顶部渐变概览卡。"""

    def __init__(self, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.p = palette
        self._avg: int | None = None
        self._count = 0
        self._low: int | None = None
        self._charging = 0
        self.setFixedHeight(104)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 13, 18, 14)
        lay.setSpacing(0)

        top = QHBoxLayout()
        top.setSpacing(0)
        left = QVBoxLayout()
        left.setSpacing(1)
        self.caption = QLabel("整体电量")
        self.caption.setFont(theme.font(8.5))
        self.caption.setStyleSheet("color: rgba(255,255,255,0.84);")

        num_row = QHBoxLayout()
        num_row.setSpacing(3)
        self.big = QLabel("—")
        f = theme.font(26)
        f.setWeight(QFont.Weight.Bold)
        self.big.setFont(f)
        self.big.setStyleSheet("color: #FFFFFF;")
        self.pct = QLabel("%")
        pf = theme.font(10)
        pf.setWeight(QFont.Weight.DemiBold)
        self.pct.setFont(pf)
        self.pct.setStyleSheet("color: rgba(255,255,255,0.72);")
        num_row.addWidget(self.big, 0, Qt.AlignmentFlag.AlignBottom)
        num_row.addWidget(self.pct, 0, Qt.AlignmentFlag.AlignBottom)
        num_row.addStretch(1)
        left.addWidget(self.caption)
        left.addLayout(num_row)
        top.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(4)
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.l_count = self._mini("在线 0 台", 0.92)
        self.l_low = self._mini("最低 —", 0.78)
        self.l_charge = self._mini("充电中 0 台", 0.78)
        right.addWidget(self.l_count, 0, Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.l_low, 0, Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.l_charge, 0, Qt.AlignmentFlag.AlignRight)
        top.addLayout(right, 0)
        lay.addLayout(top)
        lay.addStretch(1)

    def _mini(self, text: str, alpha: float) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(theme.font(8.5))
        lbl.setStyleSheet(f"color: rgba(255,255,255,{alpha});")
        return lbl

    def set_stats(self, count: int, avg: int | None, low: int | None, charging: int) -> None:
        self._count, self._avg, self._low, self._charging = count, avg, low, charging
        self.big.setText("—" if avg is None else str(avg))
        self.caption.setText("整体电量")
        self.l_count.setText(f"在线 {count} 台")
        self.l_low.setText("最低 —" if low is None else f"最低 {low}%")
        self.l_charge.setText(f"充电中 {charging} 台" if charging else "暂无设备充电")
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)

        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        c_from = QColor(self.p["hero_from"]).darker(112)
        c_to = QColor(self.p["hero_to"]).darker(104)
        grad.setColorAt(0.0, c_from)
        grad.setColorAt(0.55, QColor(self.p["hero_from"]).darker(106))
        grad.setColorAt(1.0, c_to)
        p.fillPath(path, grad)

        p.setClipPath(path)
        # 装饰光斑（左侧柔和高光 + 右下暗角）
        glow = QRadialGradient(r.width() * 0.12, -r.height() * 0.15, r.width() * 0.62)
        glow.setColorAt(0, QColor(255, 255, 255, 40))
        glow.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(r, glow)

        shade = QRadialGradient(r.width() * 0.95, r.height() * 1.1, r.width() * 0.62)
        shade.setColorAt(0, QColor(0, 0, 0, 46))
        shade.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(r, shade)
        p.setClipping(False)

        # 底部进度
        bar = QRectF(18, r.height() - 9, r.width() - 36, 3.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 46))
        p.drawRoundedRect(bar, 1.6, 1.6)
        if self._avg is not None:
            fill = QRectF(bar.left(), bar.top(), max(3.0, bar.width() * self._avg / 100.0), bar.height())
            p.setBrush(QColor(255, 255, 255, 220))
            p.drawRoundedRect(fill, 1.6, 1.6)
        p.end()


class PanelWindow(QWidget):
    config_changed = Signal(str)
    refresh_requested = Signal()
    quit_requested = Signal()

    def __init__(self, cfg, history=None, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.history = history
        self.p = theme.palette(self._resolve_mode(), cfg.accent)
        self._devices: List[DeviceReading] = []
        self._cards: Dict[str, DeviceCard] = {}
        self._group = "all"
        self._empty: EmptyCard | None = None
        self._last_update = 0.0
        self._scan_secs = 0.0
        self._anim: QParallelAnimationGroup | None = None
        self._last_hide = 0.0
        self._order: List[str] = []
        self._shadow_pm: QPixmap | None = None
        self._shadow_key: tuple | None = None
        self.tray = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(WIDTH + 28, HEIGHT + 28)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        self.root = _Root(self.p)
        outer.addWidget(self.root)

        rv = QVBoxLayout(self.root)
        rv.setContentsMargins(16, 14, 16, 12)
        rv.setSpacing(10)

        # ---------------- 顶栏 ----------------
        header = QHBoxLayout()
        header.setSpacing(9)

        self.logo = QLabel()
        self.logo.setPixmap(logo_pixmap(34, self.p["hero_from"], self.p["hero_to"]))
        self.logo.setFixedSize(34, 34)
        header.addWidget(self.logo)

        self.back_btn = IconButton("back", self.p, 30)
        self.back_btn.setVisible(False)
        self.back_btn.clicked.connect(lambda: self._show_settings(False))
        header.addWidget(self.back_btn)

        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        self.title = QLabel("Voltix")
        tf = theme.font(12)
        tf.setWeight(QFont.Weight.DemiBold)
        self.title.setFont(tf)
        self.title.setStyleSheet(f"color: {self.p['text']};")
        self.subtitle = QLabel("正在读取外设…")
        self.subtitle.setFont(theme.font(8))
        self.subtitle.setStyleSheet(f"color: {self.p['text3']};")
        tcol.addWidget(self.title)
        tcol.addWidget(self.subtitle)
        header.addLayout(tcol, 1)

        self.btn_refresh = IconButton("refresh", self.p, 30)
        self.btn_refresh.setToolTip("立即刷新  (F5)")
        self.btn_refresh.clicked.connect(self._manual_refresh)
        header.addWidget(self.btn_refresh)

        self.btn_settings = IconButton("sliders", self.p, 30)
        self.btn_settings.setToolTip("设置")
        self.btn_settings.clicked.connect(lambda: self._show_settings(True))
        header.addWidget(self.btn_settings)

        self.btn_close = IconButton("close", self.p, 30)
        self.btn_close.setToolTip("收起面板 (Esc)")
        self.btn_close.clicked.connect(self.hide_animated)
        header.addWidget(self.btn_close)
        rv.addLayout(header)

        # ---------------- 页面堆栈 ----------------
        self.stack = QStackedWidget()
        self.stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        rv.addWidget(self.stack, 1)

        # 主页面
        page = QWidget()
        page.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(10)

        self.hero = HeroCard(self.p)
        pv.addWidget(self.hero)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self._chips: dict[str, Chip] = {}
        for key, label in (("all", "全部"), ("input", "键鼠"), ("audio", "音频"), ("play", "游戏"), ("other", "其它")):
            c = Chip(label, self.p)
            c.setChecked(key == "all")
            c.clicked.connect(lambda _=False, k=key: self._select_group(k))
            chips.addWidget(c)
            self._chips[key] = c
        chips.addStretch(1)
        pv.addLayout(chips)

        self.scroll = _ScrollArea(self.p)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.viewport().setAutoFillBackground(False)
        self.list_host = QWidget()
        self.list_host.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.list_host)
        pv.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.footer_label = QLabel("等待首次扫描…")
        self.footer_label.setFont(theme.font(7.8))
        self.footer_label.setStyleSheet(f"color: {self.p['text3']};")
        footer.addWidget(self.footer_label, 1)
        self.footer_hint = QLabel("点击卡片查看详情")
        self.footer_hint.setFont(theme.font(7.8))
        self.footer_hint.setStyleSheet(f"color: {self.p['text3']};")
        footer.addWidget(self.footer_hint)
        pv.addLayout(footer)
        self.stack.addWidget(page)

        # 设置页有 40+ 控件，首次进设置时才建，避免拖慢启动
        self.settings_page = None
        self._settings_host = QWidget()
        self._settings_host.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        host_layout = QVBoxLayout(self._settings_host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self._settings_host)

        self._show_empty("正在扫描外设…", "蓝牙设备首次读取电量需要几秒钟，请稍候。")
        self._chrome = 304

    # ------------------------------------------------------------------
    def _resolve_mode(self) -> str:
        if self.cfg.theme in ("light", "dark"):
            return self.cfg.theme
        try:
            scheme = QGuiApplication.styleHints().colorScheme()
            return "dark" if scheme == Qt.ColorScheme.Dark else "light"
        except Exception:  # noqa: BLE001
            return "light"

    # ------------------------------------------------------------------
    def _fit_height(self) -> None:
        """设备少时收起空白，设备多时保持固定高度并可滚动。"""
        if self.stack.currentIndex() != 0:
            self.setFixedSize(WIDTH + 28, HEIGHT + 28)
            return
        self.list_host.adjustSize()
        content = self.list_host.sizeHint().height()
        list_h = max(96, min(content + 6, 392))
        target = max(320, min(HEIGHT + 28, self._chrome + list_h))
        self.scroll.setFixedHeight(list_h)
        if self.height() != target or self.width() != WIDTH + 28:
            self.setFixedSize(WIDTH + 28, target)
            if self.isVisible():
                self.move(self._target_pos())

    def _ensure_settings(self) -> None:
        """首次打开设置页时才构建，启动时不做这活。"""
        if self.settings_page is not None:
            return
        self.settings_page = SettingsPage(self.cfg, self.p, self.history)
        self.settings_page.changed.connect(self._on_setting_changed)
        self._settings_host.layout().addWidget(self.settings_page)

    def _show_settings(self, on: bool) -> None:
        if on:
            self._ensure_settings()
        self.stack.setCurrentIndex(1 if on else 0)
        self.title.setText("设置" if on else "Voltix")
        self.subtitle.setText("按你的习惯调整" if on else self._subtitle_text())
        self.logo.setVisible(not on)
        self.back_btn.setVisible(on)
        self.btn_refresh.setVisible(not on)
        self.btn_settings.setVisible(not on)
        self._fit_height()
        if self.isVisible():
            self.move(self._target_pos())

    def _online(self) -> List[DeviceReading]:
        return [d for d in self._devices if d.connected is not False]

    def _subtitle_text(self) -> str:
        if not self._devices:
            return "未发现外设"
        online = self._online()
        if not online:
            return f"{len(self._devices)} 台设备 · 全部离线"
        avg = self._average()
        if avg is None:
            return f"{len(online)} 台设备在线 · 暂无电量数据"
        return f"{len(online)} 台设备在线 · 平均 {avg}%"

    def _average(self) -> int | None:
        levels = [int(d.battery) for d in self._online() if d.battery is not None]
        if not levels:
            return None
        return int(round(sum(levels) / len(levels)))

    # ------------------------------------------------------------------
    def _manual_refresh(self) -> None:
        self.refresh_requested.emit()
        self.footer_label.setText("正在刷新…")

    def resync(self) -> None:
        self._resync()

    def open_settings(self) -> None:
        self.show_panel()
        self._show_settings(True)

    def sync_settings(self) -> None:
        if self.settings_page is not None:
            self.settings_page.sync_from_config()

    def _select_group(self, key: str) -> None:
        self._group = key
        for k, c in self._chips.items():
            c.setChecked(k == key)
        self._resync()

    def _on_setting_changed(self, key: str) -> None:
        self.config_changed.emit(key)

    # ------------------------------------------------------------------
    def _filtered(self) -> List[DeviceReading]:
        items = list(self._devices)
        if getattr(self.cfg, "hide_offline", False):
            items = [d for d in items if d.connected is not False]
        if not self.cfg.show_unknown_battery:
            items = [d for d in items if d.battery is not None]
        if self._group != "all":
            items = [d for d in items if d.group == self._group]
        if self.cfg.sort_mode == "name":
            items.sort(key=lambda d: d.name.lower())
        elif self.cfg.sort_mode == "type":
            items.sort(key=lambda d: (d.kind.value, d.name.lower()))
        else:
            items.sort(key=lambda d: (d.battery is None, d.battery if d.battery is not None else 999))
        return items

    def _update_chip_counts(self) -> None:
        items = self._filtered()
        counts = {"all": len(items), "input": 0, "audio": 0, "play": 0, "other": 0}
        for d in items:
            counts[d.group] = counts.get(d.group, 0) + 1
        labels = {"all": "全部", "input": "键鼠", "audio": "音频", "play": "游戏", "other": "其它"}
        for k, c in self._chips.items():
            c.setText(f"{labels[k]} {counts.get(k, 0)}" if counts.get(k, 0) else labels[k])

    # ------------------------------------------------------------------
    def set_devices(self, devices: List[DeviceReading], scan_secs: float = 0.0) -> None:
        self._devices = devices
        self._last_update = time.time()
        self._scan_secs = scan_secs
        self._resync()
        self.subtitle.setText(self._subtitle_text())
        self._update_footer()

    def _resync(self) -> None:
        self._update_chip_counts()
        items = self._filtered()
        self._sync_cards(items)
        self._update_hero()

    def _update_hero(self) -> None:
        online = self._online()
        levels = [int(d.battery) for d in online if d.battery is not None]
        avg = int(round(sum(levels) / len(levels))) if levels else None
        low = min(levels) if levels else None
        charging = sum(1 for d in online if d.charging)
        self.hero.set_stats(len(online), avg, low, charging)

    def _sync_cards(self, items: List[DeviceReading]) -> None:
        if not items:
            total = len(self._devices)
            if total == 0:
                self._show_empty(
                    "还没有发现外设",
                    "配对蓝牙鼠标、键盘或耳机后，保持它们在附近并处于连接状态，电量会自动出现。",
                )
            else:
                self._show_empty("这个分类是空的", "切换到「全部」看看其它设备。")
            return

        self._clear_empty()

        new_cards: Dict[str, DeviceCard] = {}
        for d in items:
            card = self._cards.get(d.id)
            if card is None:
                card = DeviceCard(d, self.p, self.history)
                card.toggled.connect(self._on_card_toggled)
            else:
                card.set_reading(d, animate=True)
            new_cards[d.id] = card

        for did, card in self._cards.items():
            if did not in new_cards:
                self.list_layout.removeWidget(card)
                card.setParent(None)
                card.deleteLater()
        self._cards = new_cards

        # 顺序没变就不动布局：takeAt/addWidget 全套重排会让滚动位置抖动
        order = [d.id for d in items]
        if order == self._order:
            return
        self._order = order
        while self.list_layout.count():
            self.list_layout.takeAt(0)
        for did in order:
            self.list_layout.addWidget(new_cards[did])
        self.list_layout.addStretch(1)
        QTimer.singleShot(0, self.scroll.refresh_fades)
        QTimer.singleShot(0, self._fit_height)

    def _on_card_toggled(self) -> None:
        QTimer.singleShot(240, self._ensure_visible)

    def _ensure_visible(self) -> None:
        for card in self._cards.values():
            if card.detail.isVisible() and card.detail.height() > 0:
                self.scroll.ensureWidgetVisible(card, 0, 12)

    def _show_empty(self, text: str, sub: str) -> None:
        while self.list_layout.count():
            it = self.list_layout.takeAt(0)
            w = it.widget()
            if w is not None and w is not self._empty:
                w.setParent(None)
                w.deleteLater()
        self._cards.clear()
        self._order = []
        if self._empty is not None:
            self._empty.setParent(None)
            self._empty.deleteLater()
        self._empty = EmptyCard(self.p, text, sub)
        self.list_layout.addWidget(self._empty)
        self.list_layout.addStretch(1)
        QTimer.singleShot(0, self._fit_height)

    def _clear_empty(self) -> None:
        if self._empty is not None:
            self.list_layout.removeWidget(self._empty)
            self._empty.setParent(None)
            self._empty.deleteLater()
            self._empty = None

    def _update_footer(self) -> None:
        if not self._last_update:
            return
        stamp = time.strftime("%H:%M:%S", time.localtime(self._last_update))
        extra = f" · 耗时 {self._scan_secs:.1f}s" if self._scan_secs else ""
        self.footer_label.setText(f"更新于 {stamp} · 每 {self.cfg.refresh_seconds} 秒自动刷新{extra}")

    def refresh_relative_times(self) -> None:
        # set_reading 内部只在卡片展开时才重画趋势图，这里不必再补一次
        for card in self._cards.values():
            card.set_reading(card.reading, animate=False)

    # ------------------------------------------------------------------
    def _shadow_pixmap(self) -> QPixmap | None:
        """把 9 层描边投影缓存成一张位图，避免每帧重画。"""
        if self.root is None:
            return None
        dpr = self.devicePixelRatioF() or 1.0
        key = (self.width(), self.height(), round(dpr, 3), self.root.geometry())
        if key == self._shadow_key and self._shadow_pm is not None:
            return self._shadow_pm

        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRectF(self.root.geometry())
        base = QColor(10, 14, 30)
        for i in range(9, 0, -1):
            alpha = int(7 + (9 - i) * 1.4)
            base.setAlpha(min(60, alpha))
            p.setPen(QPen(base, 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(body.adjusted(-i, -i + 3, i, i + 3), 20 + i, 20 + i)
        p.end()
        self._shadow_pm = pm
        self._shadow_key = key
        return pm

    def paintEvent(self, _event) -> None:  # noqa: N802
        """在窗口四角留白处贴一层缓存好的柔和投影。"""
        pm = self._shadow_pixmap()
        if pm is None:
            return
        p = QPainter(self)
        p.drawPixmap(0, 0, pm)
        p.end()

    # ------------------------------------------------------------------
    def toggle(self) -> None:
        if self.isVisible():
            self.hide_animated()
        else:
            self.show_panel()

    def recently_hidden(self, ms: int = 400) -> bool:
        return (time.time() - self._last_hide) * 1000 < ms

    def _target_pos(self) -> QPoint:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = geo.right() - self.width() - 6
        y = geo.bottom() - self.height() - 6
        try:
            if self.tray is not None and self.tray.isVisible():
                tg = self.tray.geometry()
                if tg.width() > 0 and tg.height() > 0:
                    x = tg.center().x() - self.width() // 2
                    y = geo.bottom() - self.height() - 10
        except Exception:  # noqa: BLE001
            pass
        x = max(geo.left() + 6, min(x, geo.right() - self.width() - 6))
        y = max(geo.top() + 6, min(y, geo.bottom() - self.height() - 6))
        return QPoint(int(x), int(y))

    def show_panel(self) -> None:
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            return
        self.refresh_relative_times()
        self._fit_height()
        target = self._target_pos()
        start = QPoint(target.x(), target.y() + 10)
        self.setWindowOpacity(0.0)
        self.move(start)
        self.show()
        self.raise_()
        self.activateWindow()

        group = QParallelAnimationGroup(self)
        a1 = QPropertyAnimation(self, b"windowOpacity", self)
        a1.setDuration(150)
        a1.setStartValue(0.0)
        a1.setEndValue(1.0)
        a2 = QPropertyAnimation(self, b"pos", self)
        a2.setDuration(210)
        a2.setEasingCurve(QEasingCurve.Type.OutCubic)
        a2.setStartValue(start)
        a2.setEndValue(target)
        group.addAnimation(a1)
        group.addAnimation(a2)
        self._anim = group
        group.start()

    def hide_animated(self) -> None:
        if not self.isVisible():
            return
        self._last_hide = time.time()
        self._show_settings(False)
        group = QParallelAnimationGroup(self)
        a1 = QPropertyAnimation(self, b"windowOpacity", self)
        a1.setDuration(110)
        a1.setStartValue(self.windowOpacity())
        a1.setEndValue(0.0)
        a2 = QPropertyAnimation(self, b"pos", self)
        a2.setDuration(130)
        a2.setEasingCurve(QEasingCurve.Type.InCubic)
        a2.setStartValue(self.pos())
        a2.setEndValue(QPoint(self.x(), self.y() + 8))
        group.addAnimation(a1)
        group.addAnimation(a2)
        group.finished.connect(self.hide)
        self._anim = group
        group.start()

    # ------------------------------------------------------------------
    def event(self, e) -> bool:  # noqa: N802
        if e.type() == QEvent.Type.WindowDeactivate and self.isVisible() and self.cfg.hide_on_blur:
            QTimer.singleShot(110, self._maybe_autohide)
        return super().event(e)

    def _maybe_autohide(self) -> None:
        if not self.isVisible() or not self.cfg.hide_on_blur:
            return
        if self.isActiveWindow():
            return
        if self.stack.currentIndex() != 0:
            return
        self.hide_animated()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() == Qt.Key.Key_Escape:
            if self.stack.currentIndex() != 0:
                self._show_settings(False)
            else:
                self.hide_animated()
            return
        if e.key() in (Qt.Key.Key_F5,):
            self._manual_refresh()
            return
        super().keyPressEvent(e)
