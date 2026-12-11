"""低电量提醒：按设备做去抖，避免反复弹窗。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple


class Notifier:
    def __init__(self, cfg) -> None:
        self.cfg = cfg
        # id -> {"armed": bool, "notified": int}
        self._state: Dict[str, dict] = {}

    def reset(self) -> None:
        self._state.clear()

    def check(self, devices) -> List[Tuple[str, str, str]]:
        """返回待弹出的提醒 [(title, body, level)]。"""
        if not self.cfg.notifications:
            return []
        out: List[Tuple[str, str, str]] = []
        low = int(self.cfg.low_threshold)
        crit = int(self.cfg.critical_threshold)

        for d in devices:
            if d.battery is None:
                continue
            if d.connected is False:
                continue
            st = self._state.setdefault(d.id, {"armed": True, "notified": 0})
            level = int(d.battery)

            if d.charging:
                st["armed"] = False
                st["notified"] = 0
                continue
            if level > low + 5:
                st["armed"] = True
                st["notified"] = 0
                continue
            if not st["armed"]:
                continue

            if level <= crit and st["notified"] != -1:
                st["notified"] = -1
                st["armed"] = False
                out.append(("电量告急", f"{d.name} 只剩 {level}%，建议马上充电。", "critical"))
            elif level <= low and st["notified"] <= 0:
                st["notified"] = 1
                st["armed"] = False
                out.append(("该充电了", f"{d.name} 电量 {level}%（低于 {low}%）。", "low"))
        return out

    def worst_level(self, devices) -> Optional[int]:
        levels = [
            int(d.battery)
            for d in devices
            if d.battery is not None and d.connected is not False
        ]
        return min(levels) if levels else None
