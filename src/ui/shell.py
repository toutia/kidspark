"""Qt6 main window and compositor.

Phase 1 — not yet implemented.

The shell owns the top-level QApplication and QMainWindow.
It composes the mascot overlay, WebView pane, and HUD widget,
and bridges Qt input events to the Orchestrator via asyncio.

Planned API
-----------
    app = KidSparkShell()
    app.run()   # calls QApplication.exec() and asyncio.run() together
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class KidSparkShell:
    """Qt6 main window.

    .. note::
        Not yet implemented — Phase 1 deliverable.
    """

    def run(self) -> None:  # noqa: D102
        logger.debug("[Shell] run() — TODO Phase 1")
