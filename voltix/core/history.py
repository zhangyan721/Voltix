"""电量历史（SQLite）：给详情页的小趋势图用。"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Iterable, List, Tuple


class History:
    def __init__(self, path: Path, enabled: bool = True) -> None:
        self.path = path
        self.enabled = enabled
        self._conn: sqlite3.Connection | None = None
        if self.enabled:
            self._open()

    def _open(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS readings ("
                " ts INTEGER NOT NULL, device_id TEXT NOT NULL, battery INTEGER)"
            )
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_dev_ts ON readings(device_id, ts)")
            self._conn.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
            self._conn.commit()
        except sqlite3.Error:
            self._conn = None

    # ------------------------------------------------------------------
    def record(self, devices: Iterable) -> None:
        if not self._conn:
            return
        now = int(time.time())
        try:
            for d in devices:
                if d.battery is None:
                    continue
                last = self._conn.execute(
                    "SELECT battery, ts FROM readings WHERE device_id=? ORDER BY ts DESC LIMIT 1",
                    (d.id,),
                ).fetchone()
                if last and last[0] == d.battery and now - last[1] < 600:
                    continue
                self._conn.execute(
                    "INSERT INTO readings (ts, device_id, battery) VALUES (?,?,?)",
                    (now, d.id, int(d.battery)),
                )
            self._conn.commit()
        except sqlite3.Error:
            pass

    def series(self, device_id: str, hours: int = 24, limit: int = 40) -> List[Tuple[int, int]]:
        if not self._conn:
            return []
        since = int(time.time()) - hours * 3600
        try:
            rows = self._conn.execute(
                "SELECT ts, battery FROM readings WHERE device_id=? AND ts>=? ORDER BY ts ASC",
                (device_id, since),
            ).fetchall()
        except sqlite3.Error:
            return []
        if len(rows) <= limit:
            return [(int(r[0]), int(r[1])) for r in rows]
        step = len(rows) / float(limit)
        picked = [rows[min(len(rows) - 1, int(i * step))] for i in range(limit)]
        if picked[-1] != rows[-1]:
            picked.append(rows[-1])
        return [(int(r[0]), int(r[1])) for r in picked]

    def prune(self, days: int = 30) -> None:
        if not self._conn:
            return
        try:
            self._conn.execute("DELETE FROM readings WHERE ts < ?", (int(time.time()) - days * 86400,))
            self._conn.commit()
        except sqlite3.Error:
            pass

    def clear(self) -> None:
        if not self._conn:
            return
        try:
            self._conn.execute("DELETE FROM readings")
            self._conn.commit()
        except sqlite3.Error:
            pass

    def close(self) -> None:
        if self._conn:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
            self._conn = None
