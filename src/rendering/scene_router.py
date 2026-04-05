"""Scene router — dispatches scene commands to the appropriate renderer.

Scene commands arrive as dicts produced by ``ContentGenerator.extract_scene_commands()``:

    {"command": "show_mascot", "args": "happy"}
    {"command": "display_number", "args": "3"}
    {"command": "play_game", "args": "counting_stars"}

The router maps command names to handler callables registered at startup.
"""
from __future__ import annotations

import logging
from typing import Callable

logger = logging.getLogger(__name__)

# Type alias for a command handler
Handler = Callable[[str], None]


class SceneRouter:
    """Route scene commands to renderer-specific handlers.

    Usage
    -----
        router = SceneRouter()
        router.register("show_mascot", mascot_controller.show)
        router.route({"command": "show_mascot", "args": "happy"})
    """

    def __init__(self) -> None:
        self._handlers: dict[str, Handler] = {}

    def register(self, command: str, handler: Handler) -> None:
        """Register *handler* for *command*.  Overwrites any prior registration."""
        self._handlers[command.lower()] = handler

    def route(self, cmd: dict) -> None:
        """Dispatch *cmd* to its handler.

        If no handler is registered the command is logged and ignored.
        """
        command = cmd.get("command", "").lower()
        args = cmd.get("args", "")
        handler = self._handlers.get(command)
        if handler:
            try:
                handler(args)
            except Exception:
                logger.exception("[SceneRouter] Handler for '%s' raised an error.", command)
        else:
            logger.debug("[SceneRouter] No handler for command '%s' — ignored.", command)
