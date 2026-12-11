"""应用入口与生命周期管理。"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import time

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import __app_name__, __version__
from .config import DB_PATH, Config
from .core.autostart import set_enabled as set_autostart
from .core.history import History
from .core.monitor import Monitor
from .core.notifier import Notifier
from .ui import theme
from .ui.icons import app_icon
from .ui.panel import PanelWindow
from .ui.tray import Tray

SERVER_NAME = "Voltix.SingleInstance.v1"
MUTEX_NAME = "Voltix.SingleInstance.Mutex.v1"
_ERROR_ALREADY_EXISTS = 183
_MUTEX: list = []          # 持有句柄，进程活着就一直占着这个名字


def _resolve_mode(cfg: Config) -> str:
    if cfg.theme in ("light", "dark"):
        return cfg.theme
    try:
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            return "dark" if hints.colorScheme() == Qt.ColorScheme.Dark else "light"
    except Exception:  # noqa: BLE001
        pass
    return "light"


class VoltixApp(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.cfg = Config.load()
        self.history = History(DB_PATH, self.cfg.keep_history)
        self.notifier = Notifier(self.cfg)
        self.last_devices = []
        self.last_scan = 0.0
        self._last_error_toast = 0.0
        self._visible_before_rebuild = False

        self.palette = theme.palette(_resolve_mode(self.cfg), self.cfg.accent)
        self._apply_theme()

        self.tray = Tray(self.cfg, self.palette)
        self.tray.show_panel_requested.connect(self.toggle_panel)
        self.tray.refresh_requested.connect(self._refresh)
        self.tray.settings_requested.connect(self._open_settings)
        self.tray.autostart_toggled.connect(self._on_tray_autostart)
        self.tray.quit_requested.connect(self.quit)
        self.tray.show()

        self.panel = self._build_panel()
        self.monitor = Monitor(self.cfg, self.history)
        self._wire_monitor()
        self.monitor.start()
        self._sync_autostart()

        try:
            self.app.styleHints().colorSchemeChanged.connect(self._on_system_scheme)
        except Exception:  # noqa: BLE001
            pass

        if self.cfg.first_run:
            QTimer.singleShot(1200, self._welcome)

    # ------------------------------------------------------------------
    def _sync_autostart(self) -> None:
        """让配置与注册表 Run 项保持一致：安装器写过的启动项要能反映到界面。"""
        if not getattr(sys, "frozen", False):
            return
        from .core.autostart import command_for, current

        try:
            value = current()
        except Exception:  # noqa: BLE001
            return
        if bool(value) != bool(self.cfg.autostart):
            self.cfg.update(autostart=bool(value))
        elif value and value != command_for(self._script_path()):
            # 安装目录变了（升级 / 搬家），把启动项指向当前 exe
            set_autostart(True, self._script_path())

    def handle_command(self, command: bytes) -> None:
        """单实例 IPC：quit 用于安装/卸载前优雅退出，其余一律理解为“打开面板”。"""
        if command == b"quit":
            self.quit()
        else:
            self.reveal_panel()

    def _apply_theme(self) -> None:
        self.palette = theme.palette(_resolve_mode(self.cfg), self.cfg.accent)
        self.app.setFont(theme.font(9.5))
        self.app.setStyleSheet(theme.qss(self.palette))
        self.app.setWindowIcon(app_icon(self.palette["hero_from"], self.palette["hero_to"]))

    def _build_panel(self) -> PanelWindow:
        panel = PanelWindow(self.cfg, self.history)
        panel.tray = self.tray
        panel.config_changed.connect(self._on_config_changed)
        panel.refresh_requested.connect(self._refresh)
        panel.quit_requested.connect(self.quit)
        if self.last_devices:
            panel.set_devices(self.last_devices, 0.0)
        return panel

    def _wire_monitor(self) -> None:
        self.monitor.devices_changed.connect(self._on_devices)
        self.monitor.error.connect(self._on_error)

    def _restart_monitor(self) -> None:
        self.monitor.stop()
        self.monitor = Monitor(self.cfg, self.history)
        self._wire_monitor()
        self.monitor.start()

    # ------------------------------------------------------------------
    def _on_devices(self, devices) -> None:
        self.last_devices = devices
        self.last_scan = time.time()
        if self.history.enabled != self.cfg.keep_history:
            self.history.enabled = self.cfg.keep_history
        self.panel.set_devices(devices, getattr(self.monitor, "last_elapsed", 0.0))
        self.tray.update_state(devices, self.cfg)
        for title, body, kind in self.notifier.check(devices):
            icon = (
                self.tray.MessageIcon.Critical
                if kind == "critical"
                else self.tray.MessageIcon.Warning
            )
            self.tray.showMessage(title, body, icon, 6000)

    def _on_error(self, message: str) -> None:
        now = time.time()
        if now - self._last_error_toast < 120:
            return
        self._last_error_toast = now
        self.tray.showMessage("读取电量时出错", message[:180], self.tray.MessageIcon.Warning, 5000)

    def _on_config_changed(self, key: str) -> None:
        if key in ("theme", "accent"):
            visible = self.panel.isVisible()
            self._apply_theme()
            old = self.panel
            self.panel = self._build_panel()
            old.hide()
            old.deleteLater()
            self.tray.set_palette(self.palette)
            if visible:
                self.panel.show_panel()
            return
        if key == "autostart":
            ok = set_autostart(self.cfg.autostart, self._script_path())
            self.tray.act_autostart.blockSignals(True)
            self.tray.act_autostart.setChecked(bool(self.cfg.autostart))
            self.tray.act_autostart.blockSignals(False)
            if not ok:
                self.tray.showMessage("开机自启", "写入启动项失败，请检查权限。", self.tray.MessageIcon.Warning, 4000)
            return
        if key in ("demo_mode", "enable_hidpp", "enable_vendor_probe", "show_system_battery", "refresh_seconds"):
            self._restart_monitor()
            return
        if key in ("show_unknown_battery", "hide_offline", "sort_mode"):
            self.panel.resync()
            return
        if key == "notifications":
            self.notifier.reset()
            return
        if key == "tray_mode":
            self.tray.update_state(self.last_devices, self.cfg)
            return
        if key == "hide_on_blur":
            return
        self.tray.update_state(self.last_devices, self.cfg)

    def _on_tray_autostart(self, enabled: bool) -> None:
        self.cfg.update(autostart=bool(enabled))
        if set_autostart(self.cfg.autostart, self._script_path()):
            self.panel.sync_settings()
        else:
            self.tray.showMessage("开机自启", "写入启动项失败，请检查权限。", self.tray.MessageIcon.Warning, 4000)

    def _on_system_scheme(self, _scheme) -> None:
        if self.cfg.theme == "auto":
            self._on_config_changed("theme")

    # ------------------------------------------------------------------
    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide_animated()
            return
        self.panel.show_panel()
        if time.time() - self.last_scan > 20:
            self.monitor.refresh()

    def reveal_panel(self) -> None:
        """第二个实例启动时，把已有面板亮出来而不是切换掉。"""
        if self.panel.isVisible():
            self.panel.raise_()
            self.panel.activateWindow()
        else:
            self.panel.show_panel()

    def _open_settings(self) -> None:
        self.panel.open_settings()

    def _refresh(self) -> None:
        self.monitor.refresh()

    def _welcome(self) -> None:
        self.cfg.update(first_run=False)
        self.tray.showMessage(
            f"{__app_name__} 已就绪",
            "点击托盘图标查看外设电量，右键可刷新、设置或退出。"
            "若任务栏没看到图标，点右侧 ^ 展开折叠区，把它拖到任务栏即可常驻。",
            self.tray.MessageIcon.Information,
            7000,
        )
        self.panel.show_panel()

    def _script_path(self) -> str:
        if getattr(sys, "frozen", False):
            return sys.executable
        entry = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
        if entry.endswith(("run.pyw", "run.py")):
            return entry
        candidate = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run.pyw")
        return candidate if os.path.exists(candidate) else entry

    def quit(self) -> None:
        try:
            self.monitor.stop()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.panel.hide()
        except Exception:  # noqa: BLE001
            pass
        self.tray.hide()
        self.cfg.save()
        # 采集线程可能还卡在一次蓝牙读取里，而历史库是它在写。
        # 线程没停下来就先别关库，免得关到一半被写，交给进程退出回收。
        try:
            if not self.monitor.is_running():
                self.history.close()
        except Exception:  # noqa: BLE001
            pass
        self.app.quit()


# ---------------------------------------------------------------------- 启动
def _send_command(command: bytes) -> bool:
    """给已经在运行的实例发一条指令，返回是否送达。"""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(400):
        sock.abort()
        return False
    sock.write(command)
    sock.flush()
    ok = sock.waitForBytesWritten(400)
    try:
        sock.disconnectFromServer()
        if sock.state() != QLocalSocket.UnconnectedState:
            sock.waitForDisconnected(200)
    except Exception:  # noqa: BLE001
        pass
    sock.abort()
    return bool(ok)


def _acquire_mutex() -> bool:
    """用命名互斥量判定自己是不是首个实例。

    比"试着连本地套接字"可靠：对方还在导入模块、没来得及 listen 的那一两秒里，
    连不上会被误判成"没有实例"，于是各起一套。互斥量由内核原子创建，
    进程退出（含崩溃）时自动释放，没有残留问题。
    """
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        already = ctypes.get_last_error() == _ERROR_ALREADY_EXISTS
        if handle:
            _MUTEX.append(handle)      # 持有到进程结束
        return not already
    except Exception:  # noqa: BLE001
        return True                    # 判定失败时放行，宁可多开也别打不开


def _serve(app: QApplication, on_command) -> QLocalServer:
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer(app)
    server.listen(SERVER_NAME)

    def _new_conn() -> None:
        # 一次可能排了好几个连接，全部取出来
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            if conn is None:
                return

            def _read(c=conn) -> None:
                # 指令通常只有几个字节，连上时数据可能已经躺在缓冲里了：
                # 那种情况下 readyRead 不会再触发，必须主动读一次，
                # 否则 --quit / --show 会被静默丢掉（表现为偶发关不掉）。
                try:
                    raw = bytes(c.readAll())
                except Exception:  # noqa: BLE001
                    raw = b""
                if not raw and not c.bytesAvailable():
                    return
                on_command(raw.strip() or b"show")

            conn.readyRead.connect(_read)
            conn.disconnected.connect(conn.deleteLater)
            if conn.bytesAvailable():
                _read()

    server.newConnection.connect(_new_conn)
    return server


class _DemoHistory:
    """截图用的假历史，让趋势图有内容。"""

    enabled = False
    _base = {
        "demo:mouse": 82,
        "demo:keyboard": 64,
        "demo:headset": 47,
        "demo:pad": 23,
        "demo:speaker": 71,
        "demo:pen": 55,
    }

    def series(self, device_id: str, hours: int = 24, limit: int = 36):
        import math

        base = self._base.get(device_id)
        if base is None:
            return []
        now = int(time.time())
        pts = []
        n = limit
        for i in range(n):
            frac = i / max(1, n - 1)
            wobble = math.sin(i * 0.72) * 2.2 + math.sin(i * 0.21) * 1.6
            level = int(base + (1 - frac) * 13 - 4 + wobble)
            pts.append((now - int((1 - frac) * hours * 3600), max(1, min(100, level))))
        return pts

    def record(self, devices) -> None:  # noqa: D102
        pass

    def clear(self) -> None:  # noqa: D102
        pass

    def close(self) -> None:  # noqa: D102
        pass


def _screenshot(path: str, settings: bool = False, expand: bool = False, dark: bool = False) -> None:
    from .core.providers.demo import DemoProvider

    cfg = Config.load()
    cfg.demo_mode = True
    if dark:
        cfg.theme = "dark"
    app = QApplication.instance()
    pal = theme.palette(_resolve_mode(cfg), cfg.accent)
    app.setFont(theme.font(9.5))
    app.setStyleSheet(theme.qss(pal))
    panel = PanelWindow(cfg, _DemoHistory())
    panel.set_devices(DemoProvider().poll(), 1.2)
    if expand:
        first = list(panel._cards.values())[0]
        first.set_expanded(True)
    if settings:
        panel.show_panel()
        QTimer.singleShot(300, lambda: panel._show_settings(True))
    else:
        panel.show_panel()
    QTimer.singleShot(900, lambda: _grab(panel, path))


def diagnose(path: str) -> None:
    """把运行环境与各数据源的读取结果写成 JSON，方便排查问题。"""
    from pathlib import Path

    from .core.providers import build_manager
    from .core.providers.bluetooth import _BT_ERR as bt_err
    from .core.providers.bluetooth import _BT_OK as bt_ok

    info: dict = {
        "product": __app_name__,
        "version": __version__,
        "python": sys.version,
        "frozen": bool(getattr(sys, "frozen", False)),
        "config": str(Config.load()),
        "bluetooth_module": {"ok": bt_ok, "error": bt_err},
        "providers": [],
    }
    def _collect() -> None:
        # 诊断在主线程跑（Qt 已把主线程初始化成 STA），WinRT 异步操作在那里
        # 等不到完成回调，所以放到子线程并显式切 MTA 再调用。
        try:
            from .core.providers.bluetooth import ensure_mta

            ensure_mta()
        except Exception:  # noqa: BLE001
            pass
        try:
            manager = build_manager(Config.load())
            for prov in manager.providers:
                t0 = time.time()
                entry: dict = {"key": prov.key, "available": prov.available(), "devices": []}
                try:
                    for d in prov.poll():
                        item = d.as_dict()
                        item.pop("extra", None)
                        entry["devices"].append(item)
                except Exception as exc:  # noqa: BLE001
                    entry["error"] = repr(exc)
                entry["elapsed_s"] = round(time.time() - t0, 2)
                info["providers"].append(entry)
        except Exception as exc:  # noqa: BLE001
            info["error"] = repr(exc)

    worker = threading.Thread(target=_collect, daemon=True)
    worker.start()
    worker.join(90)
    try:
        from .core.providers.hidpp import LogitechProvider

        info["hidpp"] = LogitechProvider().diagnose()
    except Exception as exc:  # noqa: BLE001
        info["hidpp"] = {"error": repr(exc)}
    try:
        from .core.providers.vendors import VendorHidProvider

        info["vendor"] = VendorHidProvider().diagnose()
        info["vendor"].pop("hid_devices", None)
    except Exception as exc:  # noqa: BLE001
        info["vendor"] = {"error": repr(exc)}
    try:
        Path(path).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _grab(panel, path: str) -> None:
    pm = panel.grab()
    pm.save(path)
    QApplication.instance().quit()


def _say(text: str) -> None:
    """windowed 打包后没有 stdout，输出失败也不能影响主流程。"""
    try:
        print(text)
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--version" in argv or "-v" in argv:
        _say(f"{__app_name__} {__version__}")
        return 0
    if hasattr(QGuiApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Voltix.Tray.App")
    except Exception:  # noqa: BLE001
        pass

    app = QApplication(argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")

    if "--hidscan" in argv:
        idx = argv.index("--hidscan")
        scan_path = argv[idx + 1] if len(argv) > idx + 1 else "voltix-hid.json"
        from pathlib import Path

        from .core.providers.hidpp import LogitechProvider
        from .core.providers.hidio import available as hid_ok
        from .core.providers.vendors import VendorHidProvider

        scan = {
            "product": __app_name__,
            "version": __version__,
            "hidapi": hid_ok(),
            "logitech": LogitechProvider().diagnose(),
            "vendor": VendorHidProvider(enabled=True).diagnose(),
        }
        try:
            Path(scan_path).write_text(json.dumps(scan, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            _say(f"write failed: {exc}")
        else:
            _say(f"saved: {scan_path}")
        return 0

    if "--diag" in argv:
        idx = argv.index("--diag")
        diag_path = argv[idx + 1] if len(argv) > idx + 1 else "voltix-diag.json"
        diagnose(diag_path)
        return 0

    if "--shot" in argv:
        idx = argv.index("--shot")
        path = argv[idx + 1] if len(argv) > idx + 1 else "shot.png"
        _screenshot(
            path,
            settings="--settings" in argv,
            expand="--expand" in argv,
            dark="--dark" in argv,
        )
        return app.exec()

    if "--quit" in argv:
        # 安装/卸载前优雅关闭已运行实例；没有实例也直接返回成功
        # 发两次：管道偶发丢包时还能补一刀，重复收到 quit 也没副作用
        for _ in range(2):
            if _send_command(b"quit"):
                time.sleep(0.25)
            else:
                break
        return 0

    if not _acquire_mutex():
        # 已有实例。它可能刚好还在启动，所以重试几次把面板叫出来再走，
        # 而不是只看一次连接结果。
        deadline = time.time() + 5.0
        while time.time() < deadline:
            if _send_command(b"show"):
                break
            time.sleep(0.15)
        return 0

    # 先挂上本地服务，再做耗时的界面初始化。否则启动那几秒里第二次启动
    # 连不上服务端，会另起一个完整实例（双托盘、双采集线程），
    # 而且新实例 removeServer 还会把先启动那台的 socket 名字删掉。
    holder: dict = {}
    pending: list[bytes] = []

    def _dispatch(raw: bytes) -> None:
        core = holder.get("core")
        if core is None:
            pending.append(raw)     # 界面还没建好，先存着
        else:
            core.handle_command(raw)

    _serve(app, _dispatch)

    core = VoltixApp(app)
    holder["core"] = core
    if pending:
        queued = list(pending)
        pending.clear()
        for raw in queued:
            core.handle_command(raw)

    if "--selftest" in argv:
        idx = argv.index("--selftest")
        secs = 15
        if len(argv) > idx + 1:
            try:
                secs = int(argv[idx + 1])
            except ValueError:
                pass
        QTimer.singleShot(secs * 1000, core.quit)
        QTimer.singleShot(1500, core.panel.show_panel)

    code = app.exec()
    # 采集线程可能还卡在某次 WinRT GATT 读取里（单台设备最坏十几秒）。正常走
    # 解释器关闭时，卸载 winrt 投影 DLL 与仍在等待的异步操作撞车，会偶发
    # fail-fast（退出码 0xC0000409）。配置与历史库在 quit() 里已经落盘，
    # 这里直接结束进程，别把正常退出变成一次崩溃。
    os._exit(code)
