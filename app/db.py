"""SQLite connection management and schema initialization for Muscle Memory."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nickname TEXT NOT NULL DEFAULT '',
    age INTEGER NOT NULL DEFAULT 25,
    height_cm REAL NOT NULL DEFAULT 175.0,
    weight_kg REAL NOT NULL DEFAULT 75.0,
    sex TEXT NOT NULL DEFAULT 'male',
    unit TEXT NOT NULL DEFAULT 'kg',
    goal TEXT NOT NULL DEFAULT 'maintain',
    equipment TEXT NOT NULL DEFAULT 'dumbbells',
    workouts_per_week INTEGER NOT NULL DEFAULT 4,
    calorie_target INTEGER NOT NULL DEFAULT 2200,
    protein_target INTEGER NOT NULL DEFAULT 150,
    carbs_target INTEGER NOT NULL DEFAULT 230,
    fat_target INTEGER NOT NULL DEFAULT 70,
    step_target INTEGER NOT NULL DEFAULT 8000,
    water_target_ml INTEGER NOT NULL DEFAULT 2500,
    coach_persona TEXT NOT NULL DEFAULT 'supportive',
    ollama_url TEXT NOT NULL DEFAULT 'http://127.0.0.1:11434',
    ollama_model TEXT NOT NULL DEFAULT '',
    port INTEGER NOT NULL DEFAULT 8765,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_logs (
    date TEXT PRIMARY KEY,
    steps INTEGER NOT NULL DEFAULT 0,
    water_ml INTEGER NOT NULL DEFAULT 0,
    is_rest_day INTEGER NOT NULL DEFAULT 0,
    active_split_day_id INTEGER,
    workout_completed INTEGER NOT NULL DEFAULT 0,
    rotation_advanced INTEGER NOT NULL DEFAULT 0,
    streak_qualified INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weight_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    weight_kg REAL NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    name TEXT NOT NULL,
    calories INTEGER NOT NULL,
    protein_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'manual',
    raw_input TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS split_days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day_index INTEGER NOT NULL UNIQUE,
    name TEXT NOT NULL,
    target_muscles_json TEXT NOT NULL,
    exercises_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session_exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    split_day_id INTEGER,
    name TEXT NOT NULL,
    muscle TEXT NOT NULL,
    target_sets INTEGER NOT NULL DEFAULT 3,
    target_reps TEXT NOT NULL DEFAULT '10',
    sets_completed_json TEXT NOT NULL,
    set_weights_json TEXT NOT NULL,
    set_reps_json TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_bonus INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS muscle_xp (
    muscle TEXT PRIMARY KEY,
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    last_worked_date TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS athlete_progress (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    current_streak INTEGER NOT NULL DEFAULT 0,
    longest_streak INTEGER NOT NULL DEFAULT 0,
    last_streak_date TEXT NOT NULL DEFAULT '',
    rotation_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daily_quests (
    date TEXT NOT NULL,
    quest_key TEXT NOT NULL,
    title TEXT NOT NULL,
    target_value INTEGER NOT NULL,
    current_value INTEGER NOT NULL,
    xp_reward INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    xp_awarded INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (date, quest_key)
);

CREATE TABLE IF NOT EXISTS reco_cache (
    date TEXT PRIMARY KEY,
    persona TEXT NOT NULL,
    summary TEXT NOT NULL,
    tip_type TEXT NOT NULL DEFAULT 'general',
    payload_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);
"""


def init_db(db_path: str | Path) -> None:
    """Create parent directory and initialize all Muscle Memory tables."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15.0)
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)
        cols = {
            row[1]
            for row in conn.execute("PRAGMA table_info(daily_logs)").fetchall()
        }
        if "rotation_advanced" not in cols:
            conn.execute(
                "ALTER TABLE daily_logs ADD COLUMN rotation_advanced INTEGER NOT NULL DEFAULT 0"
            )
        conn.execute(
            "INSERT OR IGNORE INTO athlete_progress (id) VALUES (1)"
        )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_connection(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Yield a sqlite3 connection with Row factory and automatic commit/close."""
    conn = sqlite3.connect(Path(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
