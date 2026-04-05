"""Stars, progress bar, and mascot HUD overlay.

Phase 1 — not yet implemented.

Planned API
-----------
    hud = HUD(parent=window)
    hud.set_stars(3)
    hud.set_progress(subject="math", lesson="count_1_5", pct=0.6)
    hud.show_feedback("Bravo !", positive=True)
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class HUD:
    """On-screen display overlay.

    .. note::
        Not yet implemented — Phase 1 deliverable.
    """

    def set_stars(self, count: int) -> None:  # noqa: D102
        logger.debug("[HUD] set_stars(%d) — TODO Phase 1", count)

    def set_progress(self, subject: str, lesson: str, pct: float) -> None:  # noqa: D102
        logger.debug("[HUD] set_progress(%s/%s, %.0f%%) — TODO Phase 1", subject, lesson, pct * 100)

    def show_feedback(self, message: str, positive: bool = True) -> None:  # noqa: D102
        logger.debug("[HUD] show_feedback('%s', positive=%s) — TODO Phase 1", message, positive)
