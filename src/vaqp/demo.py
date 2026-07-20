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
            DROP TABLE IF EXISTS evaluations;
            CREATE TABLE evaluations (
                run_id TEXT NOT NULL, model_family TEXT NOT NULL, benchmark TEXT NOT NULL,
                faithfulness_score REAL NOT NULL, groundedness_score REAL NOT NULL,
                token_cost_usd REAL NOT NULL, evaluated_at TEXT NOT NULL
            );
            INSERT INTO evaluations VALUES
                ('eval-101', 'router-small', 'faq-rag', 0.91, 0.88, 0.014, '2026-07-18T10:00:00Z'),
                ('eval-102', 'router-small', 'policy-rag', 0.86, 0.83, 0.012, '2026-07-18T10:01:00Z'),
                ('eval-201', 'router-medium', 'faq-rag', 0.95, 0.93, 0.027, '2026-07-18T10:00:00Z'),
                ('eval-202', 'router-medium', 'policy-rag', 0.92, 0.90, 0.025, '2026-07-18T10:01:00Z');
        """)
        connection.commit()
    finally:
        connection.close()


def default_root() -> Path:
    configured = os.environ.get("VAQP_DATA_DIR")
    return Path(configured) if configured else Path.home() / ".vaqp" / "demo"
