"""CEF / WebView controller for browser-based explainer content.

Phase 2 — not yet implemented.

Planned API
-----------
    wv = WebViewBridge()
    wv.navigate("http://localhost:8080/explainer?topic=photosynthesis")
    wv.execute_js("highlightElement('chlorophyll')")
    wv.close()
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class WebViewBridge:
    """Drive an embedded CEF/WebView panel.

    .. note::
        Not yet implemented — Phase 2 deliverable.
    """

    def navigate(self, url: str) -> None:  # noqa: D102
        logger.debug("[WebView] navigate(%s) — TODO Phase 2", url)

    def execute_js(self, script: str) -> None:  # noqa: D102
        logger.debug("[WebView] execute_js — TODO Phase 2")

    def close(self) -> None:  # noqa: D102
        logger.debug("[WebView] close() — TODO Phase 2")
