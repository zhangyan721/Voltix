"""演示模式：没有外设时也能看到完整效果。"""

from __future__ import annotations

import random
import time
from typing import Dict, List

from ..models import DeviceReading, Kind
from .base import Provider

_SEED = [
    ("demo:mouse", "MX Master 3S", Kind.MOUSE, 82, False, "bluetooth"),
    ("demo:keyboard", "MX Keys S", Kind.KEYBOARD, 64, False, "bluetooth"),
    ("demo:headset", "WH-1000XM5", Kind.HEADSET, 47, True, "bluetooth"),
    ("demo:pad", "Xbox 无线控制器", Kind.GAMEPAD, 23, False, "bluetooth"),
    ("demo:speaker", "Bose SoundLink Flex", Kind.SPEAKER, 71, False, "bluetooth"),
    ("demo:pen", "Surface 触控笔", Kind.PEN, 55, False, "bluetooth"),
]


class DemoProvider(Provider):
    key = "demo"
    title = "演示"

    def __init__(self) -> None:
        self._levels: Dict[str, int] = {d[0]: d[3] for d in _SEED}
        self._t0 = time.time()

    def poll(self) -> List[DeviceReading]:
        out: List[DeviceReading] = []
        for did, name, kind, level, charging, source in _SEED:
            cur = self._levels.get(did, level)
            if not charging and random.random() < 0.35:
                cur = max(1, cur - random.choice([0, 0, 0, 1]))
            if charging:
                cur = min(100, cur + random.choice([0, 1]))
            self._levels[did] = cur
            out.append(
                DeviceReading(
                    id=did,
                    name=name,
                    kind=kind,
                    battery=cur,
                    charging=charging,
                    source=source,
                    connected=True,
                    extra={"demo": True},
                )
            )
        return out
