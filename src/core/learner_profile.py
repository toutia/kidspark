"""SQLite-backed learner profile store.

Each child has a persistent record in ``data/profiles/kidspark.db`` that
tracks identity metadata and per-subject lesson progress.

Schema
------
profiles (child_id PK, name, age, language, created_at, updated_at)
progress (child_id, subject, lesson_id, score, attempts, last_seen)
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

_DB_PATH = Path("data/profiles/kidspark.db")

_CREATE_PROFILES = """
CREATE TABLE IF NOT EXISTS profiles (
    child_id   TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    age        INTEGER NOT NULL,
    language   TEXT NOT NULL DEFAULT 'fr-FR',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

_CREATE_PROGRESS = """
CREATE TABLE IF NOT EXISTS progress (
    child_id   TEXT NOT NULL,
    subject    TEXT NOT NULL,
    lesson_id  TEXT NOT NULL,
    score      REAL NOT NULL DEFAULT 0.0,
    attempts   INTEGER NOT NULL DEFAULT 0,
    last_seen  TEXT NOT NULL,
    PRIMARY KEY (child_id, subject, lesson_id),
    FOREIGN KEY (child_id) REFERENCES profiles(child_id)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LearnerProfile:
    """CRUD interface over the learner SQLite database.

    Parameters
    ----------
    db_path :
        Path to the SQLite database file (created on first use).
    """

    def __init__(self, db_path: str | Path = _DB_PATH) -> None:
        self._db = Path(db_path)
        self._db.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    # ── Profile CRUD ──────────────────────────────────────────────────────────

    def create(
        self,
        child_id: str,
        name: str,
        age: int,
        language: str = "fr-FR",
    ) -> None:
        """Create a new learner profile.  Raises if *child_id* already exists."""
        now = _now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO profiles (child_id, name, age, language, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (child_id, name, age, language, now, now),
            )
        logger.info("[Profile] Created profile for child '%s' (id=%s)", name, child_id)

    def get(self, child_id: str) -> dict | None:
        """Return the profile dict for *child_id*, or ``None`` if not found."""
        with self._conn() as con:
            row = con.execute(
                "SELECT child_id, name, age, language, created_at, updated_at "
                "FROM profiles WHERE child_id = ?",
                (child_id,),
            ).fetchone()
        if row is None:
            return None
        return dict(zip(("child_id", "name", "age", "language", "created_at", "updated_at"), row))

    def update(self, child_id: str, **fields) -> None:
        """Update one or more fields of an existing profile.

        Valid fields: ``name``, ``age``, ``language``.
        """
        allowed = {"name", "age", "language"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        updates["updated_at"] = _now()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [child_id]
        with self._conn() as con:
            con.execute(f"UPDATE profiles SET {set_clause} WHERE child_id = ?", values)

    def delete(self, child_id: str) -> None:
        """Delete a profile and all associated progress records."""
        with self._conn() as con:
            con.execute("DELETE FROM progress WHERE child_id = ?", (child_id,))
            con.execute("DELETE FROM profiles WHERE child_id = ?", (child_id,))

    def summary(self, child_id: str) -> dict:
        """Return a lightweight dict for prompt building.

        Includes name, age, language, and the currently active lesson.
        """
        profile = self.get(child_id) or {}
        # The most recently seen lesson across all subjects
        with self._conn() as con:
            row = con.execute(
                "SELECT subject, lesson_id FROM progress "
                "WHERE child_id = ? ORDER BY last_seen DESC LIMIT 1",
                (child_id,),
            ).fetchone()
        current_subject, current_lesson = (row[0], row[1]) if row else (None, None)
        return {
            "name": profile.get("name"),
            "age": profile.get("age"),
            "language": profile.get("language", "fr-FR"),
            "current_subject": current_subject,
            "current_lesson": current_lesson,
        }

    # ── Progress CRUD ─────────────────────────────────────────────────────────

    def update_progress(
        self,
        child_id: str,
        subject: str,
        lesson_id: str,
        score: float,
    ) -> None:
        """Insert or update lesson progress for a child.

        Score is stored as the running average:
            new_avg = (old_avg * attempts + score) / (attempts + 1)
        """
        now = _now()
        with self._conn() as con:
            row = con.execute(
                "SELECT score, attempts FROM progress "
                "WHERE child_id = ? AND subject = ? AND lesson_id = ?",
                (child_id, subject, lesson_id),
            ).fetchone()
            if row:
                old_score, attempts = row
                new_score = (old_score * attempts + score) / (attempts + 1)
                con.execute(
                    "UPDATE progress SET score = ?, attempts = ?, last_seen = ? "
                    "WHERE child_id = ? AND subject = ? AND lesson_id = ?",
                    (new_score, attempts + 1, now, child_id, subject, lesson_id),
                )
            else:
                con.execute(
                    "INSERT INTO progress (child_id, subject, lesson_id, score, attempts, last_seen) "
                    "VALUES (?, ?, ?, ?, 1, ?)",
                    (child_id, subject, lesson_id, score, now),
                )

    def get_progress(self, child_id: str, subject: str | None = None) -> list[dict]:
        """Return all progress records for *child_id*, optionally filtered by subject."""
        query = (
            "SELECT subject, lesson_id, score, attempts, last_seen "
            "FROM progress WHERE child_id = ?"
        )
        params: list = [child_id]
        if subject:
            query += " AND subject = ?"
            params.append(subject)
        query += " ORDER BY last_seen DESC"
        with self._conn() as con:
            rows = con.execute(query, params).fetchall()
        keys = ("subject", "lesson_id", "score", "attempts", "last_seen")
        return [dict(zip(keys, row)) for row in rows]

    # ── Private helpers ───────────────────────────────────────────────────────

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db)

    def _init_db(self) -> None:
        with self._conn() as con:
            con.execute(_CREATE_PROFILES)
            con.execute(_CREATE_PROGRESS)
