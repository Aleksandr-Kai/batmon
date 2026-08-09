"""Durable, on-disk battery history.

upowerd only keeps a small in-memory buffer that resets whenever the daemon
restarts (confirmed empirically: no ~/.cache/upower file on this machine, and
the buffer covered well under an hour). "Since last full charge" needs to
survive app restarts and hours/days of uptime, so we keep our own SQLite log
instead of relying on upowerd for anything but a best-effort seed.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .upower import Sample

DB_PATH = Path.home() / ".local" / "share" / "batmon" / "history.sqlite3"

FULL_CHARGE_THRESHOLD = 100.0


class History:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS samples (
                ts INTEGER PRIMARY KEY,
                percentage REAL NOT NULL,
                state INTEGER NOT NULL
            )
            """
        )
        self._conn.commit()

    def record(self, sample: Sample) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO samples (ts, percentage, state) VALUES (?, ?, ?)",
            (sample.ts, sample.percentage, sample.state),
        )
        self._conn.commit()

    def import_seed(self, samples: list[Sample]) -> None:
        self._conn.executemany(
            "INSERT OR IGNORE INTO samples (ts, percentage, state) VALUES (?, ?, ?)",
            [(s.ts, s.percentage, s.state) for s in samples],
        )
        self._conn.commit()

    def since_last_full_charge(self) -> list[Sample]:
        row = self._conn.execute(
            "SELECT ts FROM samples WHERE percentage >= ? ORDER BY ts DESC LIMIT 1",
            (FULL_CHARGE_THRESHOLD,),
        ).fetchone()
        start_ts = row[0] if row else 0

        rows = self._conn.execute(
            "SELECT ts, percentage, state FROM samples WHERE ts >= ? ORDER BY ts ASC",
            (start_ts,),
        ).fetchall()
        return [
            Sample(ts=ts, percentage=pct, state=state, time_to_empty=0, time_to_full=0)
            for ts, pct, state in rows
        ]

    def close(self) -> None:
        self._conn.close()
