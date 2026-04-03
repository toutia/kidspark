import argparse
import zmq
import riva.client
from riva.client.argparse_utils import (
    add_asr_config_argparse_parameters,
    add_connection_argparse_parameters,
)
from config import riva_config, asr_config

# ─────────────────────────────────────────────────────────────────────────────
# ZeroMQ PULL — receives audio chunks from gstreamer.py
# ─────────────────────────────────────────────────────────────────────────────
context = zmq.Context()
pull_socket = context.socket(zmq.PULL)
pull_socket.setsockopt(zmq.RCVHWM, 0)          # unlimited — never drop audio chunks
pull_socket.connect("tcp://localhost:5555")


# ─────────────────────────────────────────────────────────────────────────────
# ARGUMENT PARSING
# ─────────────────────────────────────────────────────────────────────────────
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Streaming transcription via Riva AI Services (audio from GStreamer/ZeroMQ)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser = add_asr_config_argparse_parameters(parser, profanity_filter=True)
    parser = add_connection_argparse_parameters(parser)
    parser.add_argument(
        "--sample-rate-hz",
        type=int,
        default=16000,
        help="Audio sample rate in Hz.",
    )
    parser.add_argument(
        "--file-streaming-chunk",
        type=int,
        default=160,
        help="Frames per chunk forwarded to Riva (160 = 10 ms at 16 kHz).",
    )
    return parser.parse_args()


# ─────────────────────────────────────────────────────────────────────────────
# AUDIO GENERATOR
# Re-chunks ZeroMQ data into fixed-size frames before sending to Riva,
# ensuring consistent gRPC message sizes regardless of GStreamer output.
# ─────────────────────────────────────────────────────────────────────────────
def audio_generator(chunk_frames: int):
    """Pull audio from ZeroMQ and yield fixed-size PCM chunks."""
    target_bytes = chunk_frames * 2  # S16LE → 2 bytes per sample
    buf = b""
    while True:
        buf += pull_socket.recv()
        while len(buf) >= target_bytes:
            yield buf[:target_bytes]
            buf = buf[target_bytes:]


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    args = parse_args()

    auth = riva.client.Auth(
        args.ssl_cert, args.use_ssl, riva_config["RIVA_SPEECH_API_URL"], args.metadata
    )
    asr_service = riva.client.ASRService(auth)

    # Diarization config: only if available in this Riva client version
    diarization_cfg = None
    if getattr(riva.client, "SpeakerDiarizationConfig", None):
        diarization_cfg = riva.client.SpeakerDiarizationConfig(
            enable_speaker_diarization=asr_config.get("SPEAKER_DIARIZATION", False),
            max_speaker_count=asr_config.get("DIARIZATION_MAX_SPEAKERS", 2),
        )
    else:
        if asr_config.get("SPEAKER_DIARIZATION", False):
            print("[WARN] Speaker diarization not supported by this Riva client version; disabling.")

    config = riva.client.StreamingRecognitionConfig(
        config=riva.client.RecognitionConfig(
            encoding=riva.client.AudioEncoding.LINEAR_PCM,
            language_code=asr_config["LANGUAGE_CODE"],
            max_alternatives=1,
            profanity_filter=asr_config["PROFANITY_FILTER"],
            enable_automatic_punctuation=asr_config["ENABLE_AUTOMATIC_PUNCTUATION"],
            verbatim_transcripts=asr_config["VERBATIM_TRANSCRIPTS"],
            sample_rate_hertz=asr_config["SAMPLING_RATE"],
            audio_channel_count=1,
            diarization_config=diarization_cfg,
        ),
        interim_results=True,
    )

    chunk_ms = args.file_streaming_chunk / args.sample_rate_hz * 1000
    print(
        f"Language: {asr_config['LANGUAGE_CODE']}  |  Rate: {asr_config['SAMPLING_RATE']} Hz  "
        f"|  Chunk: {args.file_streaming_chunk} frames ({chunk_ms:.0f} ms)"
    )
    print("Listening via GStreamer/ZeroMQ... (Ctrl+C to stop)\n")

    try:
        responses = asr_service.streaming_response_generator(
            audio_chunks=audio_generator(args.file_streaming_chunk),
            streaming_config=config,
        )
        for response in responses:
            if not response.results:
                continue
            for result in response.results:
                if not result.alternatives:
                    continue

                transcript = result.alternatives[0].transcript
                confidence = result.alternatives[0].confidence

                if result.is_final and confidence >= asr_config["CONFIDENCE_THRESHOLD"]:
                    # If diarization is enabled, print per-speaker segments using word-level tags
                    words = getattr(result.alternatives[0], "words", [])
                    if words:
                        segments = []
                        current_speaker = None
                        current_tokens = []
                        for w in words:
                            tag = getattr(w, "speaker_tag", None)
                            token = w.word
                            if current_speaker is None:
                                current_speaker = tag
                            if tag != current_speaker:
                                segments.append((current_speaker, " ".join(current_tokens)))
                                current_tokens = []
                                current_speaker = tag
                            current_tokens.append(token)
                        if current_tokens:
                            segments.append((current_speaker, " ".join(current_tokens)))

                        print(f"[FINAL] (conf: {confidence:.2f})")
                        for speaker, text in segments:
                            label = speaker if speaker is not None else "?"
                            print(f"  Speaker {label}: {text}")
                    else:
                        print(f"[FINAL] {transcript}  (conf: {confidence:.2f})")

    except KeyboardInterrupt:
        pass
    finally:
        pull_socket.close()
        context.term()


if __name__ == "__main__":
    main()
