"""Keyboard / mouse / touch input handler.

Phase 1 — not yet implemented.

Planned API
-----------
    handler = InputHandler(orchestrator=orch)
    handler.start()   # registers Qt event filters
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class InputHandler:
    """Route Qt6 input events to the Orchestrator.

    .. note::
        Not yet implemented — Phase 1 deliverable.
    """

    def start(self) -> None:  # noqa: D102
        logger.debug("[InputHandler] start() — TODO Phase 1")

    def stop(self) -> None:  # noqa: D102
        logger.debug("[InputHandler] stop() — TODO Phase 1")
