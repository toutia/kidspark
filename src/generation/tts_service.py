"""Piper TTS service — standalone process, model loaded once, serves forever.

Loads PiperVoice once at startup, then loops:
  1. Pull a text string from ZMQ PULL  (port 5558)
  2. Synthesize with Piper (ONNX, CPU — already in memory)
  3. Push raw FP32 audio chunks to ZMQ PUSH  (port 5559 → GStreamerPlayer)

Start manually (before any other component):
    python src/generation/tts_service.py
    python src/generation/tts_service.py --port 5558 --player-port 5559

Any caller sends text:
    import zmq
    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.PUSH)
    sock.connect("tcp://localhost:5558")
    sock.send_string("Bonjour !")

ZMQ port assignments
--------------------
5558 — text PUSH/PULL   (callers → TTS service)
5559 — audio PUSH/PULL  (TTS service → GStreamerPlayer)

Startup order:
    1. python src/generation/gstreamer_player.py   # audio sink
    2. python src/generation/tts_service.py        # TTS engine
    3. python -m src.core.orchestrator ...         # main app
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path
from typing import Iterator

import numpy as np
import zmq

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = os.environ.get(
    "PIPER_VOICE_PATH",
    str(Path.home() / "kidspark_models/tts/voices/fr_FR-siwis-medium.onnx"),
)
_FALLBACK_SAMPLE_RATE = 22050
TTS_TEXT_PORT   = 5558
AUDIO_OUT_PORT  = 5559


class TTSService:
    """Permanent Piper TTS process.  Load once, serve forever.

    Parameters
    ----------
    text_url :
        ZMQ PULL bind address for incoming text.  Default ``tcp://*:5558``.
    player_url :
        ZMQ PUSH connect address for the GStreamerPlayer.  Default ``tcp://localhost:5559``.
    model_path :
        Path to the ``.onnx`` voice model.
    length_scale / noise_scale / noise_w_scale / volume :
        Piper synthesis tuning (same semantics as TTSClient).
    sentence_silence :
        Seconds of silence appended between sentences.
    """

    def __init__(
        self,
        text_url: str = f"tcp://*:{TTS_TEXT_PORT}",
        player_url: str = f"tcp://localhost:{AUDIO_OUT_PORT}",
        model_path: str | Path | None = None,
        length_scale: float | None = None,
        noise_scale: float | None = None,
        noise_w_scale: float | None = None,
        volume: float = 1.0,
        sentence_silence: float = 0.2,
    ) -> None:
        self._text_url   = text_url
        self._player_url = player_url
        self._sentence_silence = sentence_silence

        model = Path(model_path or _DEFAULT_MODEL)
        logger.info("[TTS] loading voice: %s …", model.name)
        t0 = time.perf_counter()
        self._voice = self._load_voice(model)
        logger.info("[TTS] voice loaded in %.2f s", time.perf_counter() - t0)

        self._sample_rate: int = getattr(
            self._voice.config, "sample_rate", _FALLBACK_SAMPLE_RATE
        )
        self._syn_config = self._make_syn_config(
            length_scale, noise_scale, noise_w_scale, volume
        )

    def run(self) -> None:
        """Block forever — receive text, synthesize, push audio.

        Call from the main thread of the standalone process.
        Exits cleanly on KeyboardInterrupt.
        """
        ctx = zmq.Context.instance()

        pull = ctx.socket(zmq.PULL)
        pull.bind(self._text_url)

        push = ctx.socket(zmq.PUSH)
        push.connect(self._player_url)

        logger.info(
            "[TTS] ready — text_in=%s  audio_out=%s  rate=%d Hz",
            self._text_url, self._player_url, self._sample_rate,
        )

        requests = 0
        try:
            while True:
                text = pull.recv_string()
                if not text.strip():
                    continue
                requests += 1
                logger.info("[TTS] req %d: %.60s…", requests, text)
                for chunk in self._stream(text):
                    push.send(chunk.tobytes())
        except KeyboardInterrupt:
            logger.info("[TTS] interrupted — shutting down")
        finally:
            pull.close()
            push.close()
            logger.info("[TTS] stopped  total_requests=%d", requests)

    # ── Synthesis ─────────────────────────────────────────────────────────────

    def _stream(self, text: str) -> Iterator[np.ndarray]:
        for chunk in self._voice.synthesize(text, syn_config=self._syn_config):
            audio = chunk.audio_float_array
            if audio is None or audio.size == 0:
                continue
            yield audio.astype(np.float32)
            if self._sentence_silence > 0:
                yield np.zeros(
                    int(self._sample_rate * self._sentence_silence), dtype=np.float32
                )

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _load_voice(model_path: Path):
        try:
            from piper.voice import PiperVoice
        except ImportError as exc:
            raise ImportError(
                "piper-tts is not installed — run: pip install 'piper-tts>=1.2.0'"
            ) from exc
        if not model_path.exists():
            raise FileNotFoundError(
                f"Piper voice model not found: {model_path}\n"
                "Download it with: bash models/tts/setup_tts.sh"
            )
        return PiperVoice.load(str(model_path))

    @staticmethod
    def _make_syn_config(length_scale, noise_scale, noise_w_scale, volume):
        from piper.voice import SynthesisConfig
        kwargs = {k: v for k, v in {
            "length_scale": length_scale,
            "noise_scale": noise_scale,
            "noise_w_scale": noise_w_scale,
            "volume": volume,
        }.items() if v is not None}
        return SynthesisConfig(**kwargs)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    p = argparse.ArgumentParser(description="KidSpark Piper TTS service")
    p.add_argument("--port", type=int, default=TTS_TEXT_PORT,
                   help=f"ZMQ PULL port for text input (default {TTS_TEXT_PORT})")
    p.add_argument("--player-port", type=int, default=AUDIO_OUT_PORT,
                   help=f"ZMQ PUSH port for audio output (default {AUDIO_OUT_PORT})")
    p.add_argument("--model", default=None, help="Path to .onnx voice model")
    p.add_argument("--length-scale", type=float, default=None)
    p.add_argument("--noise-scale", type=float, default=None)
    p.add_argument("--noise-w-scale", type=float, default=None)
    p.add_argument("--volume", type=float, default=1.0)
    p.add_argument("--sentence-silence", type=float, default=0.2)
    args = p.parse_args()

    TTSService(
        text_url=f"tcp://*:{args.port}",
        player_url=f"tcp://localhost:{args.player_port}",
        model_path=args.model,
        length_scale=args.length_scale,
        noise_scale=args.noise_scale,
        noise_w_scale=args.noise_w_scale,
        volume=args.volume,
        sentence_silence=args.sentence_silence,
    ).run()
