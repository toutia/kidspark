"""Main async event loop — connects ASR → Brain → TTS → Rendering.

ZeroMQ port assignments
-----------------------
5555 — GStreamer → speech_recognizer (audio chunks, managed by perception layer)
5556 — speech_recognizer → orchestrator (FINAL transcript strings)
5557 — orchestrator → rendering layer (scene commands, future use)
5558 — callers → TTS service (text input, standalone process)
5559 — TTS service → GStreamerPlayer (audio output, standalone process)

Usage
-----
    python src/core/orchestrator.py --child-id alice --model models/llm/mistral.gguf
    # or
    cd src && python -m core.orchestrator --child-id alice --model ../models/llm/mistral.gguf
"""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Ensure src/ is on sys.path so package imports resolve regardless of how this
# module is invoked (python -m src.core.orchestrator, python -m core.orchestrator,
# or direct import from tests).
_src_dir = str(Path(__file__).parent.parent)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

import re

import zmq
import zmq.asyncio

from core.dialogue_manager import DialogueManager, State
from core.learner_profile import LearnerProfile
from core.curriculum_engine import CurriculumEngine
from generation.llm_client import LLMClient
from generation.content_generator import ContentGenerator
from generation.tts_client_piper import TTSClient
from rendering.scene_router import SceneRouter

logger = logging.getLogger(__name__)

# ── ZeroMQ port constants ─────────────────────────────────────────────────────
ASR_FINALS_PORT  = 5556  # transcripts arrive here
SCENE_OUT_PORT   = 5557  # scene commands leave here

# Estimated TTS speaking rate for Piper fr-FR (chars per second).
# Used to sleep the right duration before accepting new input.
# Piper siwis-medium at default length_scale ≈ 13 chars/s with pauses.
_TTS_CHARS_PER_SEC = 13.0
_TTS_MARGIN_S      = 0.6   # extra buffer after estimated playback

# Matches one complete sentence ending in . ! or ?
_SENT_RE = re.compile(r'[^.!?]+[.!?]+')


class Orchestrator:
    """Async pipeline: ASR transcript → LLM → TTS → Rendering.

    Parameters
    ----------
    child_id :
        Active child session identifier.
    model_path :
        Path to the quantized GGUF model file.
    n_gpu_layers :
        GPU layers to offload (-1 = all).
    """

    def __init__(
        self,
        child_id: str,
        model_path: str | Path,
        n_gpu_layers: int = -1,
    ) -> None:
        self.child_id = child_id

        # Core components
        self._profile = LearnerProfile()
        self._curriculum = CurriculumEngine(profile=self._profile)
        self._dialogue = DialogueManager(child_id=child_id, profile=self._profile)
        self._llm = LLMClient(model_path=model_path, n_gpu_layers=n_gpu_layers)
        self._content_gen = ContentGenerator(dialogue=self._dialogue)
        self._tts = TTSClient()
        self._scene_router = SceneRouter()

        # ZMQ (async context, allocated in run())
        self._zmq_ctx: zmq.asyncio.Context | None = None
        self._asr_pull: zmq.asyncio.Socket | None = None
        self._scene_push: zmq.asyncio.Socket | None = None
        self._tasks: set[asyncio.Task] = set()

    # ── Public API ────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """Start the async event loop.  Blocks until cancelled."""
        self._zmq_ctx = zmq.asyncio.Context()

        self._asr_pull = self._zmq_ctx.socket(zmq.PULL)
        self._asr_pull.bind(f"tcp://*:{ASR_FINALS_PORT}")

        self._scene_push = self._zmq_ctx.socket(zmq.PUSH)
        self._scene_push.bind(f"tcp://*:{SCENE_OUT_PORT}")

        logger.info(
            "[Orchestrator] Running — child=%s, ASR port=%d",
            self.child_id, ASR_FINALS_PORT,
        )
        try:
            while True:
                transcript: str = await self._asr_pull.recv_string()
                print(f"[Orchestrator] Received transcript: {transcript!r}")
                # Each transcript is handled as an independent async task so
                # we can immediately start listening for the next one.
                task = asyncio.create_task(self._handle(transcript))
                self._tasks.add(task)
                task.add_done_callback(self._on_task_done)
        except asyncio.CancelledError:
            logger.info("[Orchestrator] Shutting down.")
        finally:
            self._cleanup()

    # ── Pipeline steps ────────────────────────────────────────────────────────

    async def _handle(self, transcript: str) -> None:
        """Full pipeline for one user utterance."""
        should_respond = self._dialogue.process(transcript)
        print(f"[Orchestrator] should_respond={should_respond}, state={self._dialogue.state}")
        if not should_respond:
            return

        try:
            # 1. Build prompt
            prompt = self._content_gen.build_prompt(transcript)

            # 2. Stream LLM tokens via a thread-safe queue so TTS starts on
            #    the very first complete sentence — no waiting for full response.
            token_queue: asyncio.Queue[str | None] = asyncio.Queue()
            loop = asyncio.get_running_loop()

            def _produce(p: str) -> None:
                try:
                    for token in self._llm.stream_generate(p, max_tokens=128, temperature=0.7):
                        loop.call_soon_threadsafe(token_queue.put_nowait, token)
                finally:
                    loop.call_soon_threadsafe(token_queue.put_nowait, None)

            loop.run_in_executor(None, _produce, prompt)

            # 3. Consume tokens — flush each complete sentence to TTS immediately
            buf = ""
            full_text = ""
            while True:
                token = await token_queue.get()
                if token is None:
                    break
                buf += token
                full_text += token
                # Dispatch every complete sentence to TTS as it arrives
                while True:
                    m = _SENT_RE.match(buf)
                    if not m:
                        break
                    sentence = m.group(0)
                    buf = buf[m.end():].lstrip()
                    clean_s, s_cmds = self._content_gen.extract_scene_commands(sentence)
                    if clean_s.strip():
                        self._tts.speak(clean_s.strip())
                        logger.info("[TTS] ▶ %s", clean_s.strip())
                    for cmd in s_cmds:
                        self._dispatch_scene(cmd)

            # Flush any trailing partial sentence
            if buf.strip():
                clean_s, s_cmds = self._content_gen.extract_scene_commands(buf)
                if clean_s.strip():
                    self._tts.speak(clean_s.strip())
                    logger.info("[TTS] ▶ %s", clean_s.strip())
                for cmd in s_cmds:
                    self._dispatch_scene(cmd)

            # 4. Record full response and dispatch scene commands
            print(f"[Orchestrator] LLM response: {full_text!r}")
            clean_full, scene_commands = self._content_gen.extract_scene_commands(full_text)
            self._dialogue.record_response(clean_full)
            for cmd in scene_commands:
                print(f"[Orchestrator] Scene command → {cmd}")
                self._dispatch_scene(cmd)


        finally:
            self._dialogue.finish_speaking()
            logger.debug("[Orchestrator] Turn complete. State → %s", self._dialogue.state)

    def _on_task_done(self, task: asyncio.Task) -> None:
        """Drain task exceptions so asyncio does not emit unhandled warnings."""
        self._tasks.discard(task)
        try:
            task.result()
        except Exception:
            logger.exception("[Orchestrator] Transcript task failed")

    def _dispatch_scene(self, cmd: dict) -> None:
        """Route a scene command to the renderer (non-blocking)."""
        self._scene_router.route(cmd)
        if self._scene_push:
            try:
                self._scene_push.send_json(cmd, flags=zmq.NOBLOCK)
            except zmq.Again:
                logger.debug("[Orchestrator] Scene push skipped (no peer): %s", cmd)

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def _cleanup(self) -> None:
        if self._asr_pull:
            self._asr_pull.close()
        if self._scene_push:
            self._scene_push.close()
        if self._zmq_ctx:
            self._zmq_ctx.term()


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import argparse

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    )

    parser = argparse.ArgumentParser(description="KidSpark Orchestrator")
    parser.add_argument("--child-id", required=True, help="Active child session ID")
    parser.add_argument("--model", required=True, help="Path to GGUF model file")
    parser.add_argument("--n-gpu-layers", type=int, default=-1)
    args = parser.parse_args()

    orch = Orchestrator(
        child_id=args.child_id,
        model_path=args.model,
        n_gpu_layers=args.n_gpu_layers,
    )
    asyncio.run(orch.run())


if __name__ == "__main__":
    main()
