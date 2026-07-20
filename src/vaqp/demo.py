from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

ASSET_NAMES = ("documents.json", "graph.json", "inventory.xml")


def seed_root() -> Path:
    return Path(__file__).with_name("data")


def prepare(root: Path, *, reset: bool = False) -> Path:
    """Materialize an independent, writable demo dataset from packaged seeds."""
    root.mkdir(parents=True, exist_ok=True)
    for name in ASSET_NAMES:
        destination = root / name
        if reset or not destination.exists():
            shutil.copyfile(seed_root() / name, destination)
    initialize_database(root, reset=reset)
    return root


def initialize(root: Path) -> None:
    """Backward-compatible alias for preparing demo data."""
    prepare(root)


def initialize_database(root: Path, *, reset: bool = False) -> None:
    database = root / "demo.db"
    if database.exists() and not reset:
        return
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
    configured = os.environ.get("VAQP_DATA_DIR")
    return Path(configured) if configured else Path.home() / ".vaqp" / "demo"
