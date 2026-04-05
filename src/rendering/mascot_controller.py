"""Rive / Spine2D mascot animation driver.

Phase 2 — not yet implemented.

This module will send animation state commands to the rendering thread
(Qt6 widget or Godot via IPC) to control the KidSpark mascot character.

Planned API
-----------
    mascot = MascotController()
    mascot.show("happy")      # trigger idle-happy animation
    mascot.speak(True)        # switch to lip-sync animation
    mascot.react("correct")   # play one-shot celebration animation
    mascot.hide()             # fade the mascot out
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class MascotController:
    """Control the animated mascot character.

    .. note::
        Not yet implemented — Phase 2 deliverable.
    """

    def show(self, mood: str = "neutral") -> None:  # noqa: D102
        logger.debug("[Mascot] show(mood=%s) — TODO Phase 2", mood)

    def speak(self, active: bool) -> None:  # noqa: D102
        logger.debug("[Mascot] speak(active=%s) — TODO Phase 2", active)

    def react(self, reaction: str) -> None:  # noqa: D102
        logger.debug("[Mascot] react(%s) — TODO Phase 2", reaction)

    def hide(self) -> None:  # noqa: D102
        logger.debug("[Mascot] hide() — TODO Phase 2")
