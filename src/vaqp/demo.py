from __future__ import annotations

import json
import sqlite3
from pathlib import Path


def initialize(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    database = root / "demo.db"
    connection = sqlite3.connect(database)
    try:
        connection.executescript("""
            DROP TABLE IF EXISTS telemetry;
            CREATE TABLE telemetry (
                device_id TEXT NOT NULL, region TEXT NOT NULL,
                signal_quality REAL NOT NULL, latency_ms REAL NOT NULL,
                recorded_at TEXT NOT NULL
            );
            INSERT INTO telemetry VALUES
                ('device-101', 'west', 61.0, 48.0, '2026-07-18T10:00:00Z'),
                ('device-102', 'west', 57.0, 54.0, '2026-07-18T10:01:00Z'),
                ('device-201', 'east', 88.0, 21.0, '2026-07-18T10:00:00Z'),
                ('device-202', 'east', 84.0, 24.0, '2026-07-18T10:01:00Z');
        """)
        connection.commit()
    finally:
        connection.close()


def default_root() -> Path:
    return Path(__file__).resolve().parents[2] / "examples"

