"""Durable, on-disk battery history.

upowerd does persist its own history (/var/lib/upower/history-charge-*.dat,
root-owned) -- an earlier investigation here wrongly concluded it was
RAM-only, from checking the wrong path (~/.cache/upower, which doesn't
exist) and a too-short test window. upower.seed_history() reads that store
correctly (via the real battery device, not DisplayDevice) and backfills it
here on startup, so "since last full charge" survives gaps like an overnight
suspend even though this app's own polling was frozen for the duration. We
still keep our own SQLite log rather than depending on upowerd directly:
it's a good backfill source at startup, but this app's own continuous
polling is finer-grained and doesn't depend on upowerd's own
retention/decimation policy.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .upower import STATE_FULLY_CHARGED, Sample

DB_PATH = Path.home() / ".local" / "share" / "batmon" / "history.sqlite3"

# Percentage alone isn't a reliable "full" signal: hardware with a charge
# threshold set (e.g. ThinkPads capped at 80-99% to reduce wear) reports
# UPower's STATE_FULLY_CHARGED well below 100%, so that state is treated as
# authoritative and the percentage check only catches devices that don't
# report the state at all.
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

    def last_full_charge_ts(self) -> int:
        row = self._conn.execute(
            "SELECT ts FROM samples WHERE percentage >= ? OR state = ? "
            "ORDER BY ts DESC LIMIT 1",
            (FULL_CHARGE_THRESHOLD, STATE_FULLY_CHARGED),
        ).fetchone()
        return row[0] if row else 0

    def since_last_full_charge(self) -> list[Sample]:
        start_ts = self.last_full_charge_ts()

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
