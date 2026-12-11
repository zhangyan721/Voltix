"""数据源装配。"""

from __future__ import annotations

from ...config import Config
from .base import Provider, ProviderManager
from .bluetooth import BluetoothProvider
from .demo import DemoProvider
from .hidpp import LogitechProvider
from .system import SystemBatteryProvider
from .vendors import VendorHidProvider

__all__ = [
    "Provider",
    "ProviderManager",
    "BluetoothProvider",
    "LogitechProvider",
    "VendorHidProvider",
    "SystemBatteryProvider",
    "DemoProvider",
    "build_manager",
]


def build_manager(cfg: Config) -> ProviderManager:
    if cfg.demo_mode:
        return ProviderManager([DemoProvider(), SystemBatteryProvider()])
    providers: list[Provider] = [BluetoothProvider()]
    if cfg.enable_hidpp:
        providers.append(LogitechProvider(enabled=True))
    if getattr(cfg, "enable_vendor_probe", True):
        # 罗技由 HID++ 负责；通用回退跳过它，避免接收器本身多出一张卡片
        exclude = (0x046D,) if cfg.enable_hidpp else ()
        providers.append(VendorHidProvider(enabled=True, exclude_vids=exclude))
    if cfg.show_system_battery:
        providers.append(SystemBatteryProvider())
    return ProviderManager(providers)
