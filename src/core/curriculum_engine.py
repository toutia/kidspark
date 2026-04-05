"""YAML-based curriculum graph with mastery-driven lesson progression.

Each subject is a YAML file under ``data/curriculum/<subject>.yaml``.
The engine loads the graph on first access, then provides:

- :meth:`next_lesson` — returns the next unmastered lesson for a child.
- :meth:`current_lesson` — returns the child's most recent active lesson.
- :meth:`record_attempt` — updates the learner profile and checks mastery.

Mastery rule
------------
A lesson is considered *mastered* when:
    score >= mastery_threshold  AND  attempts >= min_attempts

Default values: threshold = 0.8, min_attempts = 3.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from core.learner_profile import LearnerProfile

logger = logging.getLogger(__name__)

_CURRICULUM_DIR = Path("data/curriculum")
_DEFAULT_MASTERY_THRESHOLD = 0.8
_DEFAULT_MIN_ATTEMPTS = 3


class Lesson:
    """Lightweight wrapper around a single lesson dict from a YAML file."""

    def __init__(self, data: dict[str, Any], subject: str) -> None:
        self.subject = subject
        self.id: str = data["id"]
        self.title: str = data["title"]
        self.difficulty: int = data.get("difficulty", 1)
        self.age_range: tuple[int, int] = tuple(data.get("age_range", [3, 10]))
        self.prerequisites: list[str] = data.get("prerequisites", [])
        self.objectives: list[str] = data.get("objectives", [])
        self.prompt_hint: str = data.get("prompt_hint", "")
        self.mastery_threshold: float = data.get("mastery_threshold", _DEFAULT_MASTERY_THRESHOLD)
        self.min_attempts: int = data.get("min_attempts", _DEFAULT_MIN_ATTEMPTS)

    def is_age_appropriate(self, age: int) -> bool:
        low, high = self.age_range
        return low <= age <= high

    def __repr__(self) -> str:
        return f"<Lesson {self.subject}/{self.id} difficulty={self.difficulty}>"


class CurriculumEngine:
    """Load and traverse lesson graphs for all configured subjects.

    Parameters
    ----------
    curriculum_dir :
        Directory containing ``<subject>.yaml`` curriculum files.
    profile :
        Open :class:`~core.learner_profile.LearnerProfile` instance used to
        check and record per-child progress.
    """

    def __init__(
        self,
        curriculum_dir: str | Path = _CURRICULUM_DIR,
        profile: LearnerProfile | None = None,
    ) -> None:
        self._dir = Path(curriculum_dir)
        self._profile = profile or LearnerProfile()
        self._graphs: dict[str, list[Lesson]] = {}

    # ── Public API ────────────────────────────────────────────────────────────

    def subjects(self) -> list[str]:
        """Return available subject names (based on YAML files present)."""
        return [p.stem for p in self._dir.glob("*.yaml")]

    def lessons(self, subject: str) -> list[Lesson]:
        """Return all lessons for *subject* in order."""
        return self._load(subject)

    def next_lesson(self, child_id: str, subject: str, age: int | None = None) -> Lesson | None:
        """Return the next unmastered lesson the child should work on.

        Selection logic (in order):
        1. Skip lessons whose prerequisites are not all mastered.
        2. Skip lessons already mastered by the child.
        3. Filter by age if *age* is provided.
        4. Return the lowest-difficulty eligible lesson.
        """
        graph = self._load(subject)
        progress_map = {
            p["lesson_id"]: p
            for p in self._profile.get_progress(child_id, subject)
        }
        mastered = self._mastered_set(subject, progress_map)

        for lesson in sorted(graph, key=lambda l: l.difficulty):
            if lesson.id in mastered:
                continue
            if age is not None and not lesson.is_age_appropriate(age):
                continue
            if not all(pre in mastered for pre in lesson.prerequisites):
                continue
            return lesson

        logger.info("[Curriculum] All lessons in '%s' mastered by child '%s'.", subject, child_id)
        return None

    def current_lesson(self, child_id: str, subject: str) -> Lesson | None:
        """Return the most recently accessed lesson for *child_id* in *subject*."""
        progress = self._profile.get_progress(child_id, subject)
        if not progress:
            return None
        lesson_id = progress[0]["lesson_id"]  # sorted by last_seen DESC
        graph = self._load(subject)
        return next((l for l in graph if l.id == lesson_id), None)

    def record_attempt(
        self,
        child_id: str,
        subject: str,
        lesson_id: str,
        score: float,
    ) -> bool:
        """Record an attempt and return ``True`` if the lesson is now mastered."""
        self._profile.update_progress(child_id, subject, lesson_id, score)
        progress = self._profile.get_progress(child_id, subject)
        record = next((p for p in progress if p["lesson_id"] == lesson_id), None)
        if record is None:
            return False

        graph = self._load(subject)
        lesson = next((l for l in graph if l.id == lesson_id), None)
        if lesson is None:
            return False

        mastered = (
            record["score"] >= lesson.mastery_threshold
            and record["attempts"] >= lesson.min_attempts
        )
        if mastered:
            logger.info("[Curriculum] Child '%s' mastered '%s/%s'.", child_id, subject, lesson_id)
        return mastered

    # ── Private helpers ───────────────────────────────────────────────────────

    def _load(self, subject: str) -> list[Lesson]:
        if subject not in self._graphs:
            path = self._dir / f"{subject}.yaml"
            if not path.exists():
                raise FileNotFoundError(f"Curriculum file not found: {path}")
            with path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
            self._graphs[subject] = [Lesson(l, subject) for l in data.get("lessons", [])]
        return self._graphs[subject]

    def _mastered_set(self, subject: str, progress_map: dict) -> set[str]:
        graph = self._graphs.get(subject, [])
        mastered: set[str] = set()
        for lesson in graph:
            rec = progress_map.get(lesson.id)
            if rec and rec["score"] >= lesson.mastery_threshold and rec["attempts"] >= lesson.min_attempts:
                mastered.add(lesson.id)
        return mastered
