"""系统托盘：动态电量图标、右键菜单、悬浮信息。"""

from __future__ import annotations

from typing import List

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import __app_name__
from ..core.models import DeviceReading
from . import theme
from .icons import tray_pixmap


class Tray(QSystemTrayIcon):
    show_panel_requested = Signal()
    refresh_requested = Signal()
    settings_requested = Signal()
    autostart_toggled = Signal(bool)
    quit_requested = Signal()

    def __init__(self, cfg, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.p = palette
        self._level: int | None = None
        self._devices: List[DeviceReading] = []
        self._icon_cache: dict = {}

        self.menu = QMenu()
        self.act_open = QAction("打开面板", self.menu)
        self.act_open.triggered.connect(self.show_panel_requested)
        self.act_refresh = QAction("立即刷新", self.menu)
        self.act_refresh.triggered.connect(self.refresh_requested)
        self.act_settings = QAction("设置…", self.menu)
        self.act_settings.triggered.connect(self.settings_requested)
        self.act_autostart = QAction("开机自启", self.menu)
        self.act_autostart.setCheckable(True)
        self.act_autostart.setChecked(bool(cfg.autostart))
        self.act_autostart.toggled.connect(self.autostart_toggled)
        self.act_quit = QAction("退出 Voltix", self.menu)
        self.act_quit.triggered.connect(self.quit_requested)

        self.menu.addAction(self.act_open)
        self.menu.addAction(self.act_refresh)
        self.menu.addSeparator()
        self.menu.addAction(self.act_settings)
        self.menu.addAction(self.act_autostart)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.setContextMenu(self.menu)

        self.activated.connect(self._on_activated)
        self.setToolTip(__app_name__)
        self.update_state([], cfg)

    # ------------------------------------------------------------------
    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_panel_requested.emit()

    def set_palette(self, p: dict) -> None:
        self.p = p
        self.update_state(self._devices, self.cfg)

    def update_state(self, devices: List[DeviceReading], cfg=None) -> None:
        if cfg is not None:
            self.cfg = cfg
        self._devices = devices
        online = [d for d in devices if d.connected is not False]
        levels = [int(d.battery) for d in online if d.battery is not None]
        level = min(levels) if levels else None
        self._level = level
        color = theme.battery_color(level, self.p)
        # 电量档位 × 样式 × 配色，命中就复用，不必每轮重画三个尺寸
        key = (level, self.cfg.tray_mode, color.name())
        icon = self._icon_cache.get(key)
        if icon is None:
            icon = QIcon()
            for scale in (1, 2, 3):
                icon.addPixmap(tray_pixmap(level, color, self.cfg.tray_mode, scale=scale))
            if len(self._icon_cache) > 64:
                self._icon_cache.clear()
            self._icon_cache[key] = icon
        self.setIcon(icon)

        if not devices:
            self.setToolTip(f"{__app_name__} · 未发现外设")
        else:
            lines = [f"{__app_name__} · {len(online)}/{len(devices)} 台设备在线"]
            ordered = sorted([d for d in online if d.battery is not None], key=lambda d: d.battery)
            for d in ordered[:5]:
                flag = " ⚡" if d.charging else ""
                lines.append(f"{d.name}  {d.battery}%{flag}")
            offline = [d for d in devices if d.connected is False]
            for d in offline[: max(0, 5 - len(ordered))]:
                lines.append(f"{d.name}  未连接")
            self.setToolTip("\n".join(lines))
        self.act_autostart.setChecked(bool(self.cfg.autostart))
