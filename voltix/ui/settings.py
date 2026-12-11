"""设置页。"""

from __future__ import annotations

import os
import subprocess

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..config import app_dir
from ..core.install_info import install_dir, is_installed, uninstall_command
from ..core.providers.bluetooth import _BT_ERR as BT_ERR, _BT_OK as BT_OK
from . import theme
from .widgets.common import Chip, Stepper, Switch


class ColorDot(QAbstractButton):
    def __init__(self, color: str, name: str, palette: dict, parent=None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self._name = name
        self.p = palette
        self.setCheckable(True)
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(26, 26)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self.rect().adjusted(3, 3, -3, -3)
        if self.isChecked():
            pen = QPen(self._color, 1.6)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r.adjusted(-2, -2, 2, 2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(r)
        if self.isChecked():
            cp = QPen(QColor("#FFFFFF"), 2.0)
            cp.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(cp)
            p.drawLine(r.center().x() - 3, r.center().y(), r.center().x() - 1, r.center().y() + 2)
            p.drawLine(r.center().x() - 1, r.center().y() + 2, r.center().x() + 3, r.center().y() - 2)
        p.end()


class SettingRow(QWidget):
    def __init__(self, palette: dict, title: str, sub: str = "", control: QWidget | None = None) -> None:
        super().__init__()
        self.p = palette
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 7, 2, 7)
        lay.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        f = theme.font(9.5)
        f.setWeight(QFont.Weight.Medium)
        t.setFont(f)
        t.setStyleSheet(f"color: {palette['text']};")
        col.addWidget(t)
        if sub:
            s = QLabel(sub)
            s.setFont(theme.font(8))
            s.setStyleSheet(f"color: {palette['text3']};")
            s.setWordWrap(True)
            col.addWidget(s)
        lay.addLayout(col, 1)
        if control is not None:
            lay.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class SectionLabel(QLabel):
    def __init__(self, text: str, palette: dict) -> None:
        super().__init__(text)
        f = theme.font(8)
        f.setWeight(QFont.Weight.DemiBold)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        self.setFont(f)
        self.setStyleSheet(f"color: {palette['text3']}; padding: 4px 2px 0 2px;")


class SettingsPage(QWidget):
    changed = Signal(str)

    def __init__(self, cfg, palette: dict, history=None, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.p = palette
        self.history = history
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # 数值型设置攒一下再落盘：拖滑杆时每一格都会回调，
        # 立刻写文件并重启采集线程会把后台折腾十几次
        self._pending: dict = {}
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(350)
        self._save_timer.timeout.connect(self._flush)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        body = QVBoxLayout(inner)
        body.setContentsMargins(0, 2, 14, 12)
        body.setSpacing(4)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        # ---------------- 外观 ----------------
        body.addWidget(SectionLabel("外观", palette))
        theme_chips = QHBoxLayout()
        theme_chips.setSpacing(6)
        self._theme_group = []
        for key, label in (("auto", "跟随系统"), ("light", "浅色"), ("dark", "深色")):
            c = Chip(label, palette)
            c.setChecked(cfg.theme == key)
            c.clicked.connect(lambda _=False, k=key: self._set_theme(k))
            theme_chips.addWidget(c)
            self._theme_group.append((key, c))
        theme_chips.addStretch(1)
        body.addWidget(SettingRow(palette, "主题", "默认跟随 Windows 深浅色", self._wrap(theme_chips)))

        dots = QHBoxLayout()
        dots.setSpacing(7)
        self._accent_group = []
        for key, (c1, _c2) in theme.ACCENTS.items():
            d = ColorDot(c1, key, palette)
            d.setChecked(cfg.accent == key)
            d.clicked.connect(lambda _=False, k=key: self._set_accent(k))
            dots.addWidget(d)
            self._accent_group.append((key, d))
        dots.addStretch(1)
        body.addWidget(SettingRow(palette, "强调色", "影响按钮、图标与电量环配色", self._wrap(dots)))

        tray_chips = QHBoxLayout()
        tray_chips.setSpacing(6)
        self._tray_group = []
        for key, label in (("percent", "图标+数字"), ("battery", "电池"), ("ring", "圆环"), ("minimal", "极简")):
            c = Chip(label, palette)
            c.setChecked(cfg.tray_mode == key)
            c.clicked.connect(lambda _=False, k=key: self._set_tray_mode(k))
            tray_chips.addWidget(c)
            self._tray_group.append((key, c))
        tray_chips.addStretch(1)
        body.addWidget(SettingRow(palette, "托盘图标", "带百分比数字，取最低一档", self._wrap(tray_chips)))

        # ---------------- 数据 ----------------
        body.addSpacing(6)
        body.addWidget(SectionLabel("数据与刷新", palette))

        self.spin_refresh = Stepper(palette, cfg.refresh_seconds, 10, 3600, step=10, suffix=" 秒", width=124)
        self.spin_refresh.valueChanged.connect(self._set_refresh)
        body.addWidget(SettingRow(palette, "刷新间隔", "蓝牙设备读取较慢，建议 30~120 秒", self.spin_refresh))

        sw_sys = Switch(cfg.show_system_battery, palette)
        sw_sys.toggled.connect(lambda v: self._set("show_system_battery", v))
        self.sw_sys = sw_sys
        body.addWidget(SettingRow(palette, "显示本机电池", "笔记本内置电池也作为一张卡片", sw_sys))

        sw_hid = Switch(cfg.enable_hidpp, palette)
        sw_hid.toggled.connect(lambda v: self._set("enable_hidpp", v))
        self.sw_hid = sw_hid
        body.addWidget(SettingRow(palette, "罗技接收器支持", "接收器 / 蓝牙直连的罗技设备", sw_hid))

        sw_vendor = Switch(getattr(cfg, "enable_vendor_probe", True), palette)
        sw_vendor.toggled.connect(lambda v: self._set("enable_vendor_probe", v))
        self.sw_vendor = sw_vendor
        body.addWidget(
            SettingRow(
                palette,
                "其它品牌支持",
                "雷蛇 / 雷柏 / HyperX / VAXEE 等 2.4G 接收器，只发只读查询",
                sw_vendor,
            )
        )

        sort_chips = QHBoxLayout()
        sort_chips.setSpacing(6)
        self._sort_group = []
        for key, label in (("battery", "电量优先"), ("name", "名称"), ("type", "类型")):
            c = Chip(label, palette)
            c.setChecked(cfg.sort_mode == key)
            c.clicked.connect(lambda _=False, k=key: self._set_sort(k))
            sort_chips.addWidget(c)
            self._sort_group.append((key, c))
        sort_chips.addStretch(1)
        body.addWidget(SettingRow(palette, "排序方式", "默认把电量最低的排在最前", self._wrap(sort_chips)))

        sw_unknown = Switch(cfg.show_unknown_battery, palette)
        sw_unknown.toggled.connect(lambda v: self._set("show_unknown_battery", v))
        self.sw_unknown = sw_unknown
        body.addWidget(SettingRow(palette, "显示未上报电量的设备", "例如系统里已配对但读不到电池的蓝牙设备", sw_unknown))

        sw_offline = Switch(getattr(cfg, "hide_offline", False), palette)
        sw_offline.toggled.connect(lambda v: self._set("hide_offline", v))
        self.sw_offline = sw_offline
        body.addWidget(SettingRow(palette, "隐藏离线设备", "断开超过 5 分钟的设备不再显示在面板里", sw_offline))

        # ---------------- 提醒 ----------------
        body.addSpacing(6)
        body.addWidget(SectionLabel("提醒", palette))

        sw_notify = Switch(cfg.notifications, palette)
        sw_notify.toggled.connect(lambda v: self._set("notifications", v))
        self.sw_notify = sw_notify
        body.addWidget(SettingRow(palette, "低电量提醒", "电量低于阈值时弹出系统通知", sw_notify))

        spin_low = Stepper(palette, cfg.low_threshold, 5, 90, suffix=" %", width=104)
        spin_low.valueChanged.connect(self._set_low)
        self.spin_low = spin_low
        body.addWidget(SettingRow(palette, "低电量阈值", "低于该值时提醒一次", spin_low))

        spin_crit = Stepper(palette, cfg.critical_threshold, 1, 50, suffix=" %", width=104)
        spin_crit.valueChanged.connect(self._set_crit)
        self.spin_crit = spin_crit
        body.addWidget(SettingRow(palette, "告急阈值", "进入这一档会提示尽快充电", spin_crit))

        # ---------------- 系统 ----------------
        body.addSpacing(6)
        body.addWidget(SectionLabel("系统", palette))

        sw_start = Switch(cfg.autostart, palette)
        sw_start.toggled.connect(lambda v: self._set("autostart", v))
        self.sw_start = sw_start
        body.addWidget(SettingRow(palette, "开机自动启动", "写入当前用户的启动项，无需管理员权限", sw_start))

        sw_blur = Switch(cfg.hide_on_blur, palette)
        sw_blur.toggled.connect(lambda v: self._set("hide_on_blur", v))
        self.sw_blur = sw_blur
        body.addWidget(SettingRow(palette, "点击外部自动收起", "更接近 Windows 原生浮层的手感", sw_blur))

        sw_demo = Switch(cfg.demo_mode, palette)
        sw_demo.toggled.connect(lambda v: self._set("demo_mode", v))
        self.sw_demo = sw_demo
        body.addWidget(SettingRow(palette, "演示模式", "用模拟设备预览界面，不影响真实数据", sw_demo))

        # ---------------- 关于 ----------------
        body.addSpacing(6)
        body.addWidget(SectionLabel("关于", palette))

        bt_state = "蓝牙模块已就绪" if BT_OK else "蓝牙模块未安装，仅能显示本机电池"
        about = QLabel(
            f"Voltix v{__version__} · Windows 11 外设电量管家\n"
            f"{bt_state}\n"
            + ("" if BT_OK else f"（{BT_ERR[:90]}）\n")
            + "数据仅保存在本机，不联网、不上传。"
        )
        about.setWordWrap(True)
        about.setFont(theme.font(8))
        about.setStyleSheet(f"color: {palette['text3']}; padding: 2px;")
        body.addWidget(about)

        # ---------------- 隐私 ----------------
        body.addSpacing(6)
        body.addWidget(SectionLabel("数据与权限", palette))
        privacy = QLabel(
            "Voltix 只读取三类信息：外设的电池数据（蓝牙电池服务 0x180F、罗技接收器电量寄存器、"
            "第三方品牌接收器的只读电量查询）、本机电池的充放电状态，以及设备名称（用于区分不同外设）。\n"
            "品牌协议只发「读电量 / 读充电状态」命令，不写配置、不改 DPI、不碰灯效。\n"
            "不读取文件、键盘输入、摄像头、麦克风与位置，也不建立任何网络连接；"
            "设置与电量历史只写入 %APPDATA%\\Voltix，可随时清空。"
        )
        privacy.setWordWrap(True)
        privacy.setFont(theme.font(8))
        privacy.setStyleSheet(f"color: {palette['text3']}; padding: 2px;")
        body.addWidget(privacy)

        if is_installed():
            installed_note = QLabel(
                f"安装位置：{install_dir()}\n"
                "卸载：使用下方按钮，或 Windows 设置 → 应用 → 已安装的应用 → Voltix 外设电量管家。"
            )
            installed_note.setWordWrap(True)
            installed_note.setFont(theme.font(8))
            installed_note.setStyleSheet(f"color: {palette['text3']}; padding: 2px;")
            body.addWidget(installed_note)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        b_clear = self._flat_button("清空历史")
        b_clear.clicked.connect(self._clear_history)
        b_dir = self._flat_button("打开数据目录")
        b_dir.clicked.connect(self._open_dir)
        btns.addWidget(b_clear)
        btns.addWidget(b_dir)
        if is_installed():
            b_uninst = self._flat_button("卸载 Voltix", danger=True)
            b_uninst.clicked.connect(self._uninstall)
            btns.addWidget(b_uninst)
        btns.addStretch(1)
        body.addLayout(btns)
        body.addStretch(1)

    # ------------------------------------------------------------------
    @staticmethod
    def _wrap(layout) -> QWidget:
        w = QWidget()
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def _flat_button(self, text: str, danger: bool = False) -> QPushButton:
        b = QPushButton(text)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFont(theme.font(8.5))
        fg = "#e5484d" if danger else self.p["text2"]
        hover_fg = "#ff6b6f" if danger else self.p["text"]
        b.setStyleSheet(
            f"QPushButton {{ background: {self.p['surface2']}; color: {fg};"
            f" border: 1px solid {self.p['line']}; border-radius: 9px; padding: 6px 12px; }}"
            f"QPushButton:hover {{ background: {self.p['chip_active']}; color: {hover_fg}; }}"
        )
        return b

    def _uninstall(self) -> None:
        cmd = uninstall_command()
        if not cmd:
            return
        from PySide6.QtWidgets import QApplication, QMessageBox

        box = QMessageBox()
        box.setWindowTitle("卸载 Voltix")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText("要卸载 Voltix 吗？")
        box.setInformativeText(
            "卸载程序会先关闭正在运行的 Voltix，然后移除程序文件、开始菜单与桌面快捷方式。\n"
            "本机的设置与电量历史可以选择保留。"
        )
        yes = box.addButton("卸载", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        try:
            subprocess.Popen([cmd])
        except OSError:
            return
        # 让卸载程序先起来，再退出本体，避免文件被占用
        QTimer.singleShot(1200, QApplication.instance().quit)

    # ------------------------------------------------------------------
    def sync_from_config(self) -> None:
        c = self.cfg
        pairs = (
            (self.sw_sys, c.show_system_battery),
            (self.sw_hid, c.enable_hidpp),
            (self.sw_vendor, getattr(c, "enable_vendor_probe", True)),
            (self.sw_unknown, c.show_unknown_battery),
            (self.sw_offline, getattr(c, "hide_offline", False)),
            (self.sw_notify, c.notifications),
            (self.sw_start, c.autostart),
            (self.sw_blur, c.hide_on_blur),
            (self.sw_demo, c.demo_mode),
        )
        for w, v in pairs:
            w.blockSignals(True)
            w.setChecked(bool(v), animate=False)
            w.blockSignals(False)
        for spin, v in ((self.spin_refresh, c.refresh_seconds), (self.spin_low, c.low_threshold), (self.spin_crit, c.critical_threshold)):
            spin.blockSignals(True)
            spin.setValue(int(v), emit=False)
            spin.blockSignals(False)

    def _single(self, group, key: str) -> None:
        for k, w in group:
            w.setChecked(k == key)

    def _set_theme(self, key: str) -> None:
        self._single(self._theme_group, key)
        self._set("theme", key)

    def _set_accent(self, key: str) -> None:
        self._single(self._accent_group, key)
        self._set("accent", key)

    def _set_tray_mode(self, key: str) -> None:
        self._single(self._tray_group, key)
        self._set("tray_mode", key)

    def _set_sort(self, key: str) -> None:
        self._single(self._sort_group, key)
        self._set("sort_mode", key)

    def _set_refresh(self, value: int) -> None:
        self._set("refresh_seconds", int(value))

    def _set_low(self, value: int) -> None:
        if int(value) <= int(self.cfg.critical_threshold):
            self.cfg.critical_threshold = max(1, int(value) - 1)
        self._set("low_threshold", int(value))

    def _set_crit(self, value: int) -> None:
        self._set("critical_threshold", int(value))

    def _set(self, key: str, value) -> None:
        if key in ("refresh_seconds", "low_threshold", "critical_threshold"):
            self._pending[key] = value
            self._save_timer.start()
            return
        self.cfg.update(**{key: value})
        self.changed.emit(key)

    def _flush(self) -> None:
        """把攒下的数值设置一次性写下去，并只通知一次。"""
        if not self._pending:
            return
        pending, self._pending = self._pending, {}
        self.cfg.update(**pending)
        for key in pending:
            self.changed.emit(key)

    def _clear_history(self) -> None:
        if self.history:
            self.history.clear()
        self.changed.emit("history_cleared")

    def _open_dir(self) -> None:
        path = str(app_dir())
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            try:
                subprocess.Popen(["explorer", path])
            except Exception:  # noqa: BLE001
                pass
