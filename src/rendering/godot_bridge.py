"""IPC bridge to the Godot 4 subprocess.

Phase 2 — not yet implemented.

Godot handles 3D scene rendering and mini-game logic.  This bridge will
send JSON commands over a local Unix socket or named pipe and receive
event callbacks (e.g. game-over, object-clicked).

Planned API
-----------
    bridge = GodotBridge()
    bridge.start()
    bridge.send({"action": "load_scene", "scene": "scenes/solar_system.tscn"})
    bridge.send({"action": "play_animation", "node": "Sun", "anim": "pulse"})
    bridge.stop()
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class GodotBridge:
    """Start Godot as a subprocess and communicate via IPC.

    .. note::
        Not yet implemented — Phase 2 deliverable.
    """

    def start(self) -> None:  # noqa: D102
        logger.debug("[Godot] start() — TODO Phase 2")

    def send(self, command: dict) -> None:  # noqa: D102
        logger.debug("[Godot] send(%s) — TODO Phase 2", command)

    def stop(self) -> None:  # noqa: D102
        logger.debug("[Godot] stop() — TODO Phase 2")
