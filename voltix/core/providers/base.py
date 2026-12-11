"""数据源基类与聚合管理器。"""

from __future__ import annotations

import logging
import re
from typing import Iterable, List

from ..models import DeviceReading

log = logging.getLogger(__name__)

# 归一化时抹掉的品牌/品类冗余词，避免「Rapoo Gaming Device」和
# 「雷柏无线鼠标」被当成两个设备
_NOISE = re.compile(
    r"(wireless|gaming|device|mouse|receiver|wireless mouse|无线|鼠标|接收器|"
    r"蓝牙|bluetooth|hid|usb|2\.4g|dongle|雷柏|罗技|雷蛇|hyperx|razer|logitech|rapoo)",
    re.IGNORECASE,
)


def _norm_name(name: str) -> str:
    """去掉品牌与品类词后的型号串，用于跨数据源比对。"""
    text = _NOISE.sub(" ", name or "")
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text.lower())


class Provider:
    """一个电量数据源。poll() 必须自行吞掉异常。"""

    key = "base"
    title = "数据源"
    enabled = True
    # 由 ProviderManager 在每轮开始时注入；长循环里查一下就能提前收工，
    # 退出程序时不必等一整轮蓝牙读取跑完
    should_stop = None

    def _stopping(self) -> bool:
        fn = self.should_stop
        try:
            return bool(fn and fn())
        except Exception:  # noqa: BLE001
            return False

    def available(self) -> bool:
        return True

    def poll(self) -> Iterable[DeviceReading]:
        raise NotImplementedError

    def close(self) -> None:
        pass


class ProviderManager:
    def __init__(self, providers: List[Provider]):
        self.providers = providers

    def poll_all(self, should_stop=None) -> List[DeviceReading]:
        out: List[DeviceReading] = []
        seen = {}
        for p in self.providers:
            try:
                if not p.available():
                    continue
                if should_stop is not None and should_stop():
                    break
                p.should_stop = should_stop
                for d in p.poll():
                    if should_stop is not None and should_stop():
                        break
                    if d is None or not d.id:
                        continue
                    if d.id in seen:
                        # 同一设备多源命中时，优先保留有电量的
                        if seen[d.id].battery is None and d.battery is not None:
                            seen[d.id] = d
                        continue
                    seen[d.id] = d
            except Exception:  # noqa: BLE001 - 单个数据源失败不影响整体
                log.exception("provider %s failed", getattr(p, "key", "?"))
        out = self._merge_duplicates(list(seen.values()))
        out.sort(key=lambda d: (d.battery is None, d.battery if d.battery is not None else 101))
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def _merge_duplicates(items: List[DeviceReading]) -> List[DeviceReading]:
        """同一只鼠标同时走蓝牙和接收器时，只保留一条。

        只在「型号归一化后完全相同、且两组里各只有一条」时合并，
        避免把两只同型号的鼠标误并成一只。
        """
        groups: dict[str, List[DeviceReading]] = {}
        for d in items:
            key = _norm_name(d.name)
            if len(key) < 3:
                continue
            groups.setdefault(key, []).append(d)

        drop: set[str] = set()
        for key, group in groups.items():
            if len(group) != 2:
                continue
            a, b = group
            sources = {a.source, b.source}
            # 只合并「蓝牙 + 接收器/HID」这种跨通道的重复
            if not (("bluetooth" in sources) and (sources & {"vendor", "hidpp", "usb", "ble"})):
                continue
            has = [x for x in group if x.battery is not None]
            if not has:
                continue
            keep = has[0]
            for other in group:
                if other is keep:
                    continue
                keep.extra.setdefault("also", other.source)
                drop.add(other.id)
        return [d for d in items if d.id not in drop]

