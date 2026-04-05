"""Main async event loop — connects ASR → Brain → TTS → Rendering.

ZeroMQ port assignments
-----------------------
5555 — GStreamer → speech_recognizer (audio chunks, managed by perception layer)
5556 — speech_recognizer → orchestrator (FINAL transcript strings)
5557 — orchestrator → rendering layer (scene commands, future use)

Usage
-----
    python -m src.core.orchestrator --child-id alice --model models/llm/mistral.gguf
"""
from __future__ import annotations

import asyncio
import logging
import threading
from pathlib import Path

import zmq
import zmq.asyncio

from core.dialogue_manager import DialogueManager, State
from core.learner_profile import LearnerProfile
from core.curriculum_engine import CurriculumEngine
from generation.llm_client import LLMClient
from generation.content_generator import ContentGenerator
from generation.tts_client import TTSClient
from rendering.scene_router import SceneRouter

logger = logging.getLogger(__name__)

# ── ZeroMQ port constants ─────────────────────────────────────────────────────
ASR_FINALS_PORT = 5556   # transcripts arrive here
SCENE_OUT_PORT  = 5557   # scene commands leave here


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
                # Each transcript is handled as an independent async task so
                # we can immediately start listening for the next one.
                asyncio.create_task(self._handle(transcript))
        except asyncio.CancelledError:
            logger.info("[Orchestrator] Shutting down.")
        finally:
            self._cleanup()

    # ── Pipeline steps ────────────────────────────────────────────────────────

    async def _handle(self, transcript: str) -> None:
        """Full pipeline for one user utterance."""
        should_respond = self._dialogue.process(transcript)
        if not should_respond:
            return

        # 1. Build prompt
        prompt = self._content_gen.build_prompt(transcript)

        # 2. Run LLM in a thread (llama.cpp is synchronous)
        raw_response = await asyncio.get_running_loop().run_in_executor(
            None,
            lambda: self._generate(prompt),
        )

        # 3. Strip scene commands
        clean_text, scene_commands = self._content_gen.extract_scene_commands(raw_response)

        # 4. Record response in dialogue history
        self._dialogue.record_response(clean_text)

        # 5. Dispatch scene commands
        for cmd in scene_commands:
            self._scene_router.route(cmd)
            if self._scene_push:
                await self._scene_push.send_json(cmd)

        # 6. TTS (blocking — run in thread to not block the event loop)
        await asyncio.get_running_loop().run_in_executor(
            None, self._tts.speak, clean_text
        )

        # 7. Back to IDLE
        self._dialogue.finish_speaking()
        logger.debug("[Orchestrator] Turn complete. State → %s", self._dialogue.state)

    def _generate(self, prompt: str) -> str:
        """Synchronous LLM call (runs inside a thread-pool executor)."""
        return self._llm.generate(
            prompt,
            max_tokens=256,
            temperature=0.7,
        )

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
