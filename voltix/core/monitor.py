"""后台轮询线程：把慢速的 GATT / HID 读取放到 UI 线程之外。"""

from __future__ import annotations

import logging
import threading
import time
from typing import List

from PySide6.QtCore import QObject, QThread, Signal

from ..config import Config
from .history import History
from .providers import ProviderManager, build_manager

log = logging.getLogger(__name__)


class _Worker(QThread):
    ready = Signal(list, float)
    started_scan = Signal()
    failed = Signal(str)

    def __init__(self, cfg: Config, history: History) -> None:
        super().__init__()
        self._cfg = cfg
        self._history = history
        self._wake = threading.Event()
        self._stopping = False
        self._manager: ProviderManager | None = None

    def request_scan(self) -> None:
        self._wake.set()

    def stop(self, wait_ms: int = 1500) -> None:
        self._stopping = True
        self._wake.set()
        self.wait(wait_ms)

    def run(self) -> None:  # noqa: D102
        try:
            self._manager = build_manager(self._cfg)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"数据源初始化失败: {exc}")
            return

        last_prune = 0.0
        while not self._stopping:
            t0 = time.time()
            self.started_scan.emit()
            devices = []
            try:
                devices = self._manager.poll_all(lambda: self._stopping)
            except Exception as exc:  # noqa: BLE001
                log.exception("poll failed")
                self.failed.emit(str(exc))
            if self._stopping:
                break
            if self._cfg.keep_history:
                try:
                    self._history.record(devices)
                    if t0 - last_prune > 86400:
                        # 每天清一次过期历史，否则 readings 表会一直涨
                        self._history.prune(30)
                        last_prune = t0
                except Exception:  # noqa: BLE001
                    pass
            self.ready.emit(list(devices), time.time() - t0)

            # 按"开始时间"对齐节拍：扫描本身慢于间隔时立刻进入下一轮，
            # 而不是再等满一个间隔（否则实际周期 = 扫描耗时 + 间隔）
            interval = max(10, int(self._cfg.refresh_seconds))
            self._wake.wait(max(1.0, interval - (time.time() - t0)))
            self._wake.clear()

        if self._manager:
            for p in self._manager.providers:
                try:
                    p.close()
                except Exception:  # noqa: BLE001
                    pass


class Monitor(QObject):
    devices_changed = Signal(list)
    scan_started = Signal()
    scan_finished = Signal(float)
    error = Signal(str)

    def __init__(self, cfg: Config, history: History, parent=None) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._history = history
        self._worker: _Worker | None = None
        self._retired: list[_Worker] = []
        self.last_elapsed: float = 0.0

    def start(self) -> None:
        if self._worker is not None:
            return
        self._worker = _Worker(self._cfg, self._history)
        self._worker.ready.connect(self._on_ready)
        self._worker.started_scan.connect(self.scan_started)
        self._worker.failed.connect(self.error)
        self._worker.start()

    def _on_ready(self, devices: List, elapsed: float) -> None:
        # 先记耗时再通知界面，界面拿到的就是本轮真实的扫描时间
        self.last_elapsed = elapsed
        self.scan_finished.emit(elapsed)
        self.devices_changed.emit(devices)

    def refresh(self) -> None:
        if self._worker:
            self._worker.request_scan()

    def is_running(self) -> bool:
        """采集线程是否还有活着的（包括已退休、正在收尾的）。"""
        if self._worker is not None and self._worker.isRunning():
            return True
        return any(w.isRunning() for w in self._retired)

    def stop(self) -> None:
        if not self._worker:
            return
        worker = self._worker
        self._worker = None
        worker.stop()
        if worker.isRunning():
            # 还在等某个慢速设备读取结束，交给它自己收尾，避免阻塞界面
            self._retired.append(worker)
            worker.finished.connect(lambda w=worker: self._reap(w))

    def _reap(self, worker) -> None:
        if worker in self._retired:
            self._retired.remove(worker)
        worker.deleteLater()
