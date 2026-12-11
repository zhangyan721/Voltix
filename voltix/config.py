"""配置读写：保存在 %APPDATA%\\Voltix\\config.json。"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

APP_NAME = "Voltix"


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    p = Path(base) / APP_NAME
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        p = Path.home() / f".{APP_NAME.lower()}"
        p.mkdir(parents=True, exist_ok=True)
    return p


CONFIG_PATH = app_dir() / "config.json"
DB_PATH = app_dir() / "history.db"


@dataclass
class Config:
    # 轮询
    refresh_seconds: int = 60
    # 提醒
    notifications: bool = True
    low_threshold: int = 20
    critical_threshold: int = 10
    # 外观
    theme: str = "auto"          # auto | light | dark
    tray_mode: str = "percent"   # percent | battery | ring | minimal
    accent: str = "indigo"       # indigo | violet | ocean | sunset | mint
    compact: bool = False
    # 行为
    autostart: bool = False
    hide_on_blur: bool = True
    start_minimized: bool = True
    # 数据源
    show_system_battery: bool = True
    enable_hidpp: bool = True
    enable_vendor_probe: bool = True
    show_unknown_battery: bool = True
    hide_offline: bool = False
    # 其它
    sort_mode: str = "battery"   # battery | name | type
    keep_history: bool = True
    demo_mode: bool = False
    first_run: bool = True
    config_version: int = 2

    # ---------- 持久化 ----------
    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        migrated = False
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            valid = {f.name for f in fields(cls)}
            for k, v in raw.items():
                if k in valid and v is not None:
                    setattr(cfg, k, v)
            if int(raw.get("config_version", 1) or 1) < 2:
                # v2：托盘默认改为「图标+电量数字」
                cfg.tray_mode = "percent"
                cfg.config_version = 2
                migrated = True
        except (OSError, ValueError, TypeError):
            pass
        cfg.clamp()
        if migrated:
            cfg.save()
        return cfg

    def save(self) -> None:
        self.clamp()
        try:
            tmp = CONFIG_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(CONFIG_PATH)
        except OSError:
            pass

    def clamp(self) -> None:
        self.refresh_seconds = max(10, min(3600, int(self.refresh_seconds or 60)))
        self.low_threshold = max(5, min(90, int(self.low_threshold or 20)))
        self.critical_threshold = max(1, min(self.low_threshold - 1, int(self.critical_threshold or 10)))
        if self.theme not in ("auto", "light", "dark"):
            self.theme = "auto"
        if self.tray_mode not in ("percent", "battery", "ring", "minimal"):
            self.tray_mode = "percent"
        if self.sort_mode not in ("battery", "name", "type"):
            self.sort_mode = "battery"

    def update(self, **kw) -> None:
        for k, v in kw.items():
            if hasattr(self, k):
                setattr(self, k, v)
        self.clamp()
        self.save()
