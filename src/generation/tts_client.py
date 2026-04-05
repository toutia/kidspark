"""XTTSv2 TTS client — real-time streaming synthesis via Triton gRPC.

Architecture:
    TTSClient  →  Triton gRPC (localhost:8001)  →  XTTSv2 inference_stream
         ↓ audio chunks (FP32, 24 kHz)
    GStreamer appsrc → audioconvert → audioresample → pulsesink

Features:
  - Streaming: audio starts playing before synthesis is complete
  - Voice cloning: pass any WAV file as ``speaker_wav`` for a custom voice
  - Default voice: uses the speaker.wav baked into the Triton container
  - Async-friendly: ``speak()`` runs synchronously (use run_in_executor
    from asyncio for non-blocking operation — see orchestrator.py)

Prerequisites (host venv):
    pip install "tritonclient[grpc]" numpy
    sudo apt-get install python3-gst-1.0 gstreamer1.0-plugins-good gstreamer1.0-pulseaudio

Start the Triton container first:
    bash models/tts/start_tts.sh

Usage:
    from generation.tts_client import TTSClient

    tts = TTSClient()
    tts.speak("Bonjour, comment tu t'appelles ?")

    # Voice cloning
    tts.speak("Salut !", speaker_wav="/path/to/voice.wav")
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from pathlib import Path
from typing import Iterator

import numpy as np

# Configure logging once at import time so `python tts_client.py 'text'` shows
# output without any extra flags.  Libraries that import this module and set up
# their own handlers will take precedence (basicConfig is a no-op if handlers
# are already configured).
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

_TRITON_URL     = "localhost:8001"
_MODEL_NAME     = "xtts"
_SAMPLE_RATE    = 24000   # XTTSv2 native output: 24 kHz FP32
_DEFAULT_LANG   = "fr"


class TTSClient:
    """Stream XTTSv2 synthesis via Triton and play in real-time with GStreamer.

    Parameters
    ----------
    triton_url :
        Triton gRPC endpoint (host:port).
    language :
        Default BCP-47 language tag passed to XTTSv2.
        See Coqui docs for supported codes: ``fr``, ``en``, ``ar``, etc.
    sample_rate :
        Audio playback sample rate (must match XTTSv2 output: 24 000 Hz).
    """

    def __init__(
        self,
        triton_url: str = _TRITON_URL,
        language: str = _DEFAULT_LANG,
        sample_rate: int = _SAMPLE_RATE,
    ) -> None:
        self._url = triton_url
        self._language = language
        self._sample_rate = sample_rate
        self._client = self._connect()

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(
        self,
        text: str,
        language: str | None = None,
        speaker_wav: str | Path | None = None,
    ) -> None:
        """Synthesize *text* and play through the default audio device.

        Blocks until playback finishes.

        Parameters
        ----------
        text :
            Text to synthesize (any length; XTTSv2 handles sentence chunking).
        language :
            Override the client default language for this call.
            Use short codes: ``"fr"``, ``"en"``, ``"ar"``, etc.
        speaker_wav :
            Path to a WAV file (6–22 s, clean speech) for voice cloning.
            If ``None``, the default speaker baked into the Triton container
            is used (zero extra latency).
        """
        if not text.strip():
            return

        import tritonclient.grpc as grpcclient
        try:
            _check_client = grpcclient.InferenceServerClient(self._url)
            live = _check_client.is_server_live()
        except Exception:
            live = False
        if not live:
            raise RuntimeError(
                f"[TTS] Triton server at {self._url} is not reachable. "
                "Start it with: bash models/asr/start_riva.sh"
            )

        lang = language or self._language
        spk_bytes = self._load_speaker_wav(speaker_wav)

        audio_queue: queue.Queue[np.ndarray | None] = queue.Queue(maxsize=32)
        playback_exc: list[BaseException] = []

        def _playback_target():
            try:
                self._playback_worker(audio_queue)
            except Exception as exc:
                playback_exc.append(exc)

        # Start playback thread before streaming starts so the first chunk
        # plays immediately when it arrives.
        playback_thread = threading.Thread(target=_playback_target, daemon=True)
        playback_thread.start()

        try:
            for chunk in self._stream(text, lang, spk_bytes):
                audio_queue.put(chunk)
        finally:
            audio_queue.put(None)   # sentinel → stop playback worker
            playback_thread.join()

        if playback_exc:
            raise playback_exc[0]

    def synthesize_to_file(
        self,
        text: str,
        output_path: str | Path,
        language: str | None = None,
        speaker_wav: str | Path | None = None,
    ) -> Path:
        """Synthesize *text* and save as a WAV file (no audio playback).

        Returns the path to the written file.
        """
        import wave

        lang = language or self._language
        spk_bytes = self._load_speaker_wav(speaker_wav)

        all_audio: list[np.ndarray] = []
        for chunk in self._stream(text, lang, spk_bytes):
            all_audio.append(chunk)

        if not all_audio:
            raise RuntimeError("[TTS] No audio chunks received from Triton.")

        pcm = np.concatenate(all_audio, axis=-1).flatten()
        pcm_int16 = (pcm * 32767).clip(-32768, 32767).astype(np.int16)

        out = Path(output_path)
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)       # 16-bit
            wf.setframerate(self._sample_rate)
            wf.writeframes(pcm_int16.tobytes())

        logger.info("[TTS] Saved %d frames to %s", len(pcm_int16), out)
        return out

    # ── Streaming from Triton ─────────────────────────────────────────────────

    def _stream(
        self,
        text: str,
        language: str,
        speaker_wav_bytes: bytes | None,
    ) -> Iterator[np.ndarray]:
        """Yield FP32 numpy audio chunks as they arrive from Triton."""
        import tritonclient.grpc as grpcclient
        from tritonclient.utils import np_to_triton_dtype

        result_queue: queue.Queue = queue.Queue()

        def _callback(result, error):
            if error:
                result_queue.put(error)
            else:
                result_queue.put(result)

        with grpcclient.InferenceServerClient(self._url) as client:
            client.start_stream(callback=_callback)

            # ── Build inputs ──────────────────────────────────────────────────
            text_arr = np.array([text], dtype=np.object_)
            lang_arr = np.array([language], dtype=np.object_)

            inputs = [
                grpcclient.InferInput("text",     text_arr.shape, np_to_triton_dtype(text_arr.dtype)),
                grpcclient.InferInput("language", lang_arr.shape, np_to_triton_dtype(lang_arr.dtype)),
            ]
            inputs[0].set_data_from_numpy(text_arr)
            inputs[1].set_data_from_numpy(lang_arr)

            if speaker_wav_bytes is not None:
                raw = np.frombuffer(speaker_wav_bytes, dtype=np.uint8)
                spk_input = grpcclient.InferInput(
                    "speaker_wav", raw.shape, np_to_triton_dtype(raw.dtype)
                )
                spk_input.set_data_from_numpy(raw)
                inputs.append(spk_input)

            outputs = [grpcclient.InferRequestedOutput("audio")]

            logger.debug("[TTS] sending inference request: text=%r lang=%s spk=%s",
                         text, language, "custom" if speaker_wav_bytes else "default")

            try:
                client.async_stream_infer(
                    model_name=_MODEL_NAME,
                    inputs=inputs,
                    request_id="0",
                    outputs=outputs,
                )
            except Exception as exc:
                raise RuntimeError(
                    f"[TTS] Failed to send inference request to Triton: {exc}"
                ) from exc

            # ── Consume chunks until FINAL ────────────────────────────────────
            chunks_received = 0
            while True:
                item = result_queue.get()

                if isinstance(item, Exception):
                    logger.error("[TTS] Triton stream error: %s", item)
                    raise item

                if item is None:
                    break   # FINAL sentinel (set by callback on stream end)

                audio_chunk = item.as_numpy("audio")
                if audio_chunk is not None and audio_chunk.size > 0:
                    chunks_received += 1
                    logger.debug("[TTS] received audio chunk %d: shape=%s", chunks_received, audio_chunk.shape)
                    yield audio_chunk.flatten()

            logger.info("[TTS] stream complete — %d audio chunks received", chunks_received)
            client.stop_stream()

    # ── Audio playback via GStreamer ──────────────────────────────────────────

    def _playback_worker(self, audio_queue: queue.Queue) -> None:
        """Pull audio chunks from *audio_queue* and push to GStreamer appsrc."""
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)

        pipeline_str = (
            "appsrc name=src format=time is-live=true block=true "
            "caps=audio/x-raw,format=F32LE,channels=1,"
            f"rate={self._sample_rate},layout=interleaved "
            "! audioconvert ! audioresample ! queue ! pulsesink"
        )
        logger.debug("[TTS] GStreamer pipeline: %s", pipeline_str)

        pipeline = Gst.parse_launch(pipeline_str)
        if pipeline is None:
            raise RuntimeError(
                "[TTS] Gst.parse_launch returned None — pipeline string is invalid."
            )

        bus = pipeline.get_bus()
        appsrc = pipeline.get_by_name("src")

        ret = pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            # Drain bus for the actual GStreamer error message
            msg = bus.timed_pop_filtered(
                Gst.CLOCK_TIME_NONE,
                Gst.MessageType.ERROR | Gst.MessageType.WARNING,
            )
            detail = ""
            if msg:
                err, dbg = msg.parse_error() if msg.type == Gst.MessageType.ERROR else msg.parse_warning()
                detail = f": {err.message} — {dbg}"
            raise RuntimeError(
                f"[TTS] GStreamer pipeline failed to reach PLAYING state{detail}\n"
                "Check: pulseaudio running? `sudo apt install gstreamer1.0-pulseaudio`"
            )
        logger.debug("[TTS] GStreamer pipeline playing")

        chunks_pushed = 0
        while True:
            # Check bus for async errors before blocking on the queue
            msg = bus.timed_pop_filtered(0, Gst.MessageType.ERROR | Gst.MessageType.WARNING)
            if msg:
                if msg.type == Gst.MessageType.ERROR:
                    err, dbg = msg.parse_error()
                    raise RuntimeError(
                        f"[TTS] GStreamer error: {err.message}\nDebug: {dbg}"
                    )
                else:
                    warn, dbg = msg.parse_warning()
                    logger.warning("[TTS] GStreamer warning: %s | %s", warn.message, dbg)

            chunk = audio_queue.get()
            if chunk is None:
                break
            data = chunk.astype(np.float32).tobytes()
            buf = Gst.Buffer.new_allocate(None, len(data), None)
            buf.fill(0, data)
            buf.duration = int(Gst.SECOND * len(chunk) / self._sample_rate)
            appsrc.emit("push-buffer", buf)
            chunks_pushed += 1
            logger.debug("[TTS] pushed chunk %d (%d samples)", chunks_pushed, len(chunk))

        logger.debug("[TTS] stream done — %d chunks pushed, sending EOS", chunks_pushed)
        appsrc.emit("end-of-stream")
        # Wait for EOS to propagate through the pipeline before tearing down
        bus.timed_pop_filtered(5 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        pipeline.set_state(Gst.State.NULL)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _connect(self):
        """Establish and validate the Triton gRPC connection."""
        try:
            import tritonclient.grpc as grpcclient
            client = grpcclient.InferenceServerClient(self._url)
            if not client.is_server_live():
                logger.warning(
                    "[TTS] Triton server at %s is not live yet. "
                    "Start it with: bash models/tts/start_tts.sh",
                    self._url,
                )
            else:
                logger.info("[TTS] Connected to Triton at %s", self._url)
            return client
        except Exception as exc:
            logger.warning(
                "[TTS] Cannot connect to Triton (%s): %s — "
                "speak() will fail at runtime.",
                self._url, exc,
            )
            return None

    @staticmethod
    def _load_speaker_wav(speaker_wav: str | Path | None) -> bytes | None:
        if speaker_wav is None:
            return None
        path = Path(speaker_wav)
        if not path.exists():
            raise FileNotFoundError(f"speaker_wav not found: {path}")
        return path.read_bytes()




if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="TTSClient demo",
        usage="%(prog)s 'Text to speak' [--language fr] [--speaker-wav voice.wav]",
    )
    parser.add_argument("text", help="Text to synthesize (quote it: 'Bonjour')")
    parser.add_argument("--language", "-l", default=_DEFAULT_LANG,
                        help=f"Language code (default: {_DEFAULT_LANG})")
    parser.add_argument("--speaker-wav", "-s", help="Path to speaker WAV for voice cloning")
    args = parser.parse_args()

    tts = TTSClient()
    tts.speak(args.text, language=args.language, speaker_wav=args.speaker_wav)