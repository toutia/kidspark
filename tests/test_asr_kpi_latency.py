import audioop
import os
import sys
import time
import wave
from pathlib import Path

import pytest
import riva.client

# Allow importing src/perception/asr/config.py when tests run from repo root.
REPO_ROOT = Path(__file__).resolve().parents[1]
ASR_SRC = REPO_ROOT / "src" / "perception" / "asr"
sys.path.insert(0, str(ASR_SRC))

from config import asr_config, riva_config  # noqa: E402


def _build_endpointing_config():
    endpointing = asr_config.get("ENDPOINTING", {})
    if not endpointing or not getattr(riva.client, "EndpointingConfig", None):
        return None

    return riva.client.EndpointingConfig(
        start_history=endpointing.get("start_history", 200),
        start_threshold=endpointing.get("start_threshold", 0.1),
        stop_history=endpointing.get("stop_history", 400),
        stop_threshold=endpointing.get("stop_threshold", 0.98),
        stop_history_eou=endpointing.get("stop_history_eou", 160),
        stop_threshold_eou=endpointing.get("stop_threshold_eou", 0.6),
    )


def _load_wav_as_pcm16_mono(path: Path, target_rate: int) -> bytes:
    """Load WAV and convert to mono S16LE at target sample rate."""
    if not path.exists():
        raise FileNotFoundError(f"WAV file not found: {path}")

    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())

    # Convert to 16-bit first (Riva LINEAR_PCM expects 16-bit little-endian).
    if sampwidth != 2:
        frames = audioop.lin2lin(frames, sampwidth, 2)
        sampwidth = 2

    if channels > 1:
        frames = audioop.tomono(frames, sampwidth, 0.5, 0.5)

    if framerate != target_rate:
        frames, _ = audioop.ratecv(frames, sampwidth, 1, framerate, target_rate, None)

    return frames


@pytest.mark.integration
def test_finalization_latency_under_400ms():
    """
    KPI definition used here:
    latency = time(FINAL) - time(first interim with stability >= 0.99)

    This measures finalization delay after endpointing has triggered the
    near-final hypothesis. Threshold defaults to 400 ms.
    """
    threshold_ms = int(os.getenv("ASR_KPI_THRESHOLD_MS", "400"))
    sample_rate = int(asr_config.get("SAMPLING_RATE", 16000))
    chunk_frames = int(os.getenv("ASR_KPI_CHUNK_FRAMES", "560"))
    enable_punctuation = (
        os.getenv("ASR_KPI_ENABLE_PUNCTUATION", str(asr_config.get("ENABLE_AUTOMATIC_PUNCTUATION", True))).lower()
        in ("1", "true", "yes", "y")
    )

    auth = riva.client.Auth(
        use_ssl=False,
        uri=riva_config["RIVA_SPEECH_API_URL"],
    )
    asr_service = riva.client.ASRService(auth)

    recognition_config = riva.client.RecognitionConfig(
        encoding=riva.client.AudioEncoding.LINEAR_PCM,
        language_code=asr_config["LANGUAGE_CODE"],
        max_alternatives=1,
        profanity_filter=asr_config.get("PROFANITY_FILTER", False),
        enable_automatic_punctuation=enable_punctuation,
        verbatim_transcripts=asr_config.get("VERBATIM_TRANSCRIPTS", True),
        sample_rate_hertz=sample_rate,
        audio_channel_count=1,
        endpointing_config=_build_endpointing_config(),
    )

    streaming_config = riva.client.StreamingRecognitionConfig(
        config=recognition_config,
        interim_results=True,
    )

    wav_path = Path(os.getenv("ASR_KPI_WAV", str(REPO_ROOT / "tests" / "test.wav")))

    speech = _load_wav_as_pcm16_mono(path=wav_path, target_rate=sample_rate)
    payload = speech

    def chunked_audio():
        bytes_per_chunk = chunk_frames * 2
        for i in range(0, len(payload), bytes_per_chunk):
            yield payload[i : i + bytes_per_chunk]

    t_eou = None
    t_final = None
    final_transcript = ""

    responses = asr_service.streaming_response_generator(
        audio_chunks=chunked_audio(),
        streaming_config=streaming_config,
    )

    for response in responses:
        for result in response.results:
            if not result.alternatives:
                continue

            if not result.is_final and result.stability >= 0.99:
                # Keep the most recent high-stability interim right before FINAL.
                t_eou = time.perf_counter()

            if result.is_final:
                t_final = time.perf_counter()
                final_transcript = result.alternatives[0].transcript.strip()
                break
        if t_final is not None:
            break

    assert t_final is not None, "No FINAL transcript received from Riva."
    assert t_eou is not None, (
        "No high-stability interim (stability>=0.99) observed; cannot compute EOU->FINAL KPI."
    )
    assert final_transcript, "FINAL transcript is empty; audio was not recognized correctly."

    latency_ms = (t_final - t_eou) * 1000.0
    print(f"ASR punctuation enabled: {enable_punctuation}")
    print(f"ASR FINAL transcript: {final_transcript}")
    print(f"ASR KPI latency (EOU->FINAL): {latency_ms:.1f} ms")
    assert latency_ms < threshold_ms, f"ASR KPI failed: {latency_ms:.1f} ms >= {threshold_ms} ms"
