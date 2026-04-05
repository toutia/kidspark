"""Pygame / Godot mini-game launcher.

Phase 2 — not yet implemented.

Planned API
-----------
    engine = GameEngine()
    engine.launch("counting_stars", difficulty=1)
    result = engine.wait_for_result()   # blocks until game ends
    print(result)  # {"score": 0.9, "stars": 3}
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class GameEngine:
    """Launch and manage mini-game sessions.

    .. note::
        Not yet implemented — Phase 2 deliverable.
    """

    def launch(self, game_id: str, difficulty: int = 1) -> None:  # noqa: D102
        logger.debug("[GameEngine] launch(%s, difficulty=%d) — TODO Phase 2", game_id, difficulty)

    def wait_for_result(self) -> dict:  # noqa: D102
        logger.debug("[GameEngine] wait_for_result() — TODO Phase 2")
        return {}

    def abort(self) -> None:  # noqa: D102
        logger.debug("[GameEngine] abort() — TODO Phase 2")
