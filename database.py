"""SQLite database layer for HealthWise – Smart Community Health Analyzer."""

from __future__ import annotations

import os
import random
import sqlite3
from datetime import datetime, timedelta
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "healthwise.db")

AGE_GROUPS = [
    "Prefer not to say",
    "13-17",
    "18-24",
    "25-34",
    "35-44",
    "45-54",
    "55+",
]

AWARENESS_LEVELS = ["Low", "Moderate", "High"]

WELLNESS_GOALS = [
    "Better Sleep",
    "More Physical Activity",
    "Daily Hydration",
    "Balanced Nutrition",
    "Stress & Routine Balance",
    "General Awareness",
]


def get_connection() -> sqlite3.Connection:
    """Create and return a SQLite connection with Row factory enabled."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(seed_demo: bool = True) -> None:
    """Initialize database schema and optionally seed clearly labelled sample demo data."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS survey_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                submitted_at TEXT NOT NULL,
                age_group TEXT NOT NULL,
                sleep_hours REAL NOT NULL,
                exercise_days INTEGER NOT NULL,
                exercise_minutes INTEGER NOT NULL,
                water_liters REAL NOT NULL,
                fruit_veg_servings INTEGER NOT NULL,
                health_awareness TEXT NOT NULL,
                wellness_goal TEXT NOT NULL DEFAULT 'General Awareness',
                is_sample INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.commit()

        if seed_demo:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM survey_responses").fetchone()
            if row and row["cnt"] == 0:
                _insert_demo_records(conn)


def _generate_demo_dataset() -> list[dict[str, Any]]:
    """Generate 42 realistic, clearly labelled sample survey records for demonstration."""
    rng = random.Random(2026)
    age_choices = ["13-17", "18-24", "25-34", "35-44", "45-54", "55+", "Prefer not to say"]
    age_weights = [6, 12, 10, 6, 4, 2, 2]

    records: list[dict[str, Any]] = []
    base_time = datetime(2026, 12, 1, 9, 0, 0)

    for idx in range(42):
        age_group = rng.choices(age_choices, weights=age_weights, k=1)[0]

        # Correlate awareness moderately with lifestyle habits for realistic educational analysis
        awareness = rng.choices(AWARENESS_LEVELS, weights=[22, 43, 35], k=1)[0]

        if awareness == "High":
            sleep = round(min(9.5, max(5.5, rng.gauss(7.6, 0.75))), 1)
            ex_days = min(7, max(1, int(round(rng.gauss(4.4, 1.3)))))
            water = round(min(4.5, max(1.2, rng.gauss(2.6, 0.55))), 1)
            fv = min(9, max(2, int(round(rng.gauss(4.8, 1.4)))))
        elif awareness == "Moderate":
            sleep = round(min(9.5, max(4.8, rng.gauss(6.9, 0.95))), 1)
            ex_days = min(7, max(0, int(round(rng.gauss(2.8, 1.4)))))
            water = round(min(4.0, max(0.8, rng.gauss(2.0, 0.55))), 1)
            fv = min(8, max(1, int(round(rng.gauss(3.2, 1.3)))))
        else:
            sleep = round(min(9.0, max(4.2, rng.gauss(6.1, 1.0))), 1)
            ex_days = min(6, max(0, int(round(rng.gauss(1.3, 1.1)))))
            water = round(min(3.5, max(0.5, rng.gauss(1.4, 0.5))), 1)
            fv = min(6, max(0, int(round(rng.gauss(1.8, 1.0)))))

        # Slight realistic age adjustments
        if age_group == "18-24":
            sleep = round(max(4.5, sleep - 0.3), 1)
        elif age_group == "55+":
            ex_days = max(0, ex_days - 1) if ex_days > 2 else ex_days

        if ex_days == 0:
            ex_minutes = 0
        else:
            per_day = rng.randint(25, 60)
            ex_minutes = min(600, ex_days * per_day)

        goal = rng.choice(WELLNESS_GOALS)
        ts = (base_time + timedelta(hours=idx * 5, minutes=rng.randint(0, 50))).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        records.append(
            {
                "submitted_at": ts,
                "age_group": age_group,
                "sleep_hours": sleep,
                "exercise_days": ex_days,
                "exercise_minutes": ex_minutes,
                "water_liters": water,
                "fruit_veg_servings": fv,
                "health_awareness": awareness,
                "wellness_goal": goal,
                "is_sample": 1,
            }
        )
    return records


def _insert_demo_records(conn: sqlite3.Connection) -> int:
    """Insert demo records using an existing connection."""
    records = _generate_demo_dataset()
    conn.executemany(
        """
        INSERT INTO survey_responses (
            submitted_at, age_group, sleep_hours, exercise_days,
            exercise_minutes, water_liters, fruit_veg_servings,
            health_awareness, wellness_goal, is_sample
        ) VALUES (
            :submitted_at, :age_group, :sleep_hours, :exercise_days,
            :exercise_minutes, :water_liters, :fruit_veg_servings,
            :health_awareness, :wellness_goal, :is_sample
        )
        """,
        records,
    )
    conn.commit()
    return len(records)


def insert_response(data: dict[str, Any], is_sample: int = 0) -> int:
    """Insert a single validated anonymous survey response and return its row ID."""
    submitted_at = data.get("submitted_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO survey_responses (
                submitted_at, age_group, sleep_hours, exercise_days,
                exercise_minutes, water_liters, fruit_veg_servings,
                health_awareness, wellness_goal, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                submitted_at,
                data["age_group"],
                float(data["sleep_hours"]),
                int(data["exercise_days"]),
                int(data["exercise_minutes"]),
                float(data["water_liters"]),
                int(data["fruit_veg_servings"]),
                data["health_awareness"],
                data.get("wellness_goal", "General Awareness"),
                int(is_sample),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_responses(
    scope: str = "all",
    age_group: str = "all",
    awareness: str = "all",
    search: str = "",
) -> list[dict[str, Any]]:
    """Query survey responses with safe parameterized filters."""
    query = "SELECT * FROM survey_responses WHERE 1=1"
    params: list[Any] = []

    if scope == "live":
        query += " AND is_sample = 0"
    elif scope == "sample":
        query += " AND is_sample = 1"

    if age_group and age_group != "all":
        query += " AND age_group = ?"
        params.append(age_group)

    if awareness and awareness != "all":
        query += " AND health_awareness = ?"
        params.append(awareness)

    search_clean = (search or "").strip()
    if search_clean:
        like_term = f"%{search_clean}%"
        query += (
            " AND (CAST(id AS TEXT) LIKE ? OR age_group LIKE ? "
            "OR health_awareness LIKE ? OR wellness_goal LIKE ? OR submitted_at LIKE ?)"
        )
        params.extend([like_term, like_term, like_term, like_term, like_term])

    query += " ORDER BY is_sample ASC, id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_counts() -> dict[str, int]:
    """Return total, live, and sample response counts."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN is_sample = 0 THEN 1 ELSE 0 END), 0) AS live_count,
                COALESCE(SUM(CASE WHEN is_sample = 1 THEN 1 ELSE 0 END), 0) AS sample_count
            FROM survey_responses
            """
        ).fetchone()
    if not row:
        return {"total": 0, "live_count": 0, "sample_count": 0}
    return {
        "total": int(row["total"]),
        "live_count": int(row["live_count"]),
        "sample_count": int(row["sample_count"]),
    }


def delete_response(response_id: int) -> bool:
    """Delete a specific response by ID."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM survey_responses WHERE id = ?", (response_id,))
        conn.commit()
        return cur.rowcount > 0


def clear_live_responses() -> int:
    """Delete all live user submissions (keeps sample demo data intact)."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM survey_responses WHERE is_sample = 0")
        conn.commit()
        return int(cur.rowcount)


def reset_sample_data() -> int:
    """Replace sample demo records with the fresh deterministic demo dataset."""
    with get_connection() as conn:
        conn.execute("DELETE FROM survey_responses WHERE is_sample = 1")
        inserted = _insert_demo_records(conn)
        return inserted


def clear_sample_data() -> int:
    """Remove all sample demo records so only live data remains."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM survey_responses WHERE is_sample = 1")
        conn.commit()
        return int(cur.rowcount)
