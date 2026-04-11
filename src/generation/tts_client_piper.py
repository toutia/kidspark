"""Piper TTS client — thin ZMQ text-push, model lives in tts_service.py.

Architecture:
    TTSClient.speak(text)
        │
        │ ZMQ PUSH  tcp://localhost:5558
        ▼
    tts_service.py  (permanent — Piper loaded once)
        │ PiperVoice.synthesize() → FP32 chunks
        │ ZMQ PUSH  tcp://localhost:5559
        ▼
    gstreamer_player.py  (permanent — GStreamer pipeline)

TTSClient contains no model weights and no synthesis logic.
Piper is loaded once in tts_service.py and stays in memory indefinitely.

Start order:
    1. python src/generation/gstreamer_player.py   # audio sink
    2. python src/generation/tts_service.py        # TTS engine
    3. python -m src.core.orchestrator ...         # main app  (or any caller)

Usage:
    from generation.tts_client_piper import TTSClient

    tts = TTSClient()
    tts.speak("Bonjour !")
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import zmq

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))

logger = logging.getLogger(__name__)

TTS_SERVICE_URL  = "tcp://localhost:5558"


class TTSClient:
    """Thin ZMQ client — sends text to the permanent tts_service.py process.

    No model weights are loaded here.  Piper lives in tts_service.py.

    Parameters
    ----------
    service_url :
        ZMQ PUSH connect address for the TTS service.
        Default: ``tcp://localhost:5558``.
    """

    def __init__(self, service_url: str = TTS_SERVICE_URL) -> None:
        self._zmq_ctx = zmq.Context.instance()
        self._sock = self._zmq_ctx.socket(zmq.PUSH)
        self._sock.connect(service_url)
        logger.info("[TTS] client ready  service=%s", service_url)

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(self, text: str, **_) -> None:
        """Send *text* to the TTS service for synthesis and playback.

        Returns immediately — synthesis and playback happen in separate processes.
        Extra keyword arguments are silently ignored for drop-in compatibility.
        """
        if not text.strip():
            return
        self._sock.send_string(text)
        logger.debug("[TTS] sent %.60s…", text)


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    import logging as _logging
    _logging.basicConfig(level=logging.DEBUG,
                         format="%(asctime)s %(levelname)-7s %(message)s",
                         datefmt="%H:%M:%S")

    p = argparse.ArgumentParser(description="Send text to the KidSpark TTS service")
    p.add_argument("text", nargs="?",
                   default="Bonjour ! Je suis KidSpark, ton compagnon d'apprentissage.")
    p.add_argument("--service-url", default=TTS_SERVICE_URL,
                   help=f"ZMQ TTS service address (default {TTS_SERVICE_URL})")
    args = p.parse_args()

    TTSClient(service_url=args.service_url).speak(args.text)
    # Audio plays in gstreamer_player.py — exit immediately.
    sys.exit(0)
