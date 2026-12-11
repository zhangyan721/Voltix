"""本机电池（笔记本）：GetSystemPowerStatus，零依赖。"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import List

from ..models import DeviceReading, Kind
from .base import Provider


class _PowerStatus(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("SystemStatusFlag", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


class SystemBatteryProvider(Provider):
    key = "system"
    title = "本机电池"

    def poll(self) -> List[DeviceReading]:
        if not hasattr(ctypes, "windll"):
            return []
        status = _PowerStatus()
        try:
            ok = ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status))
        except Exception:  # noqa: BLE001
            return []
        if not ok:
            return []
        if status.BatteryFlag == 128 or status.BatteryLifePercent == 255:
            return []  # 无电池（台式机）
        level = int(status.BatteryLifePercent)
        charging = status.ACLineStatus == 1
        mins = None
        if status.BatteryLifeTime not in (0xFFFFFFFF, 0):
            mins = int(status.BatteryLifeTime // 60)
        return [
            DeviceReading(
                id="sys:battery",
                name="本机电池",
                kind=Kind.LAPTOP,
                battery=level,
                charging=charging,
                source="system",
                connected=True,
                extra={"remaining_min": mins, "ac": charging},
            )
        ]
