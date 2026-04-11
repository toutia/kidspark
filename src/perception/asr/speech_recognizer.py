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
# ZeroMQ PUSH — publishes FINAL transcripts to the Orchestrator (port 5556)
# ─────────────────────────────────────────────────────────────────────────────
finals_socket = context.socket(zmq.PUSH)
finals_socket.connect("tcp://localhost:5556")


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
        default=560,
        help="Frames per chunk forwarded to Riva (560 = 35 ms at 16 kHz ≈ 1 AM timestep).",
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
    print(args)
    last_interim = None

    auth = riva.client.Auth(
        args.ssl_client_cert, args.use_ssl, riva_config["RIVA_SPEECH_API_URL"], args.metadata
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

    # Endpointing config — reduces time-to-final by shortening the silence window
    # and enabling 2-pass EOU (stop_history_eou < stop_history).
    endpointing_cfg = None
    eou = asr_config.get("ENDPOINTING", {})
    if eou and getattr(riva.client, "EndpointingConfig", None):
        endpointing_cfg = riva.client.EndpointingConfig(
            start_history=eou.get("start_history", 200),
            start_threshold=eou.get("start_threshold", 0.1),
            stop_history=eou.get("stop_history", 400),
            stop_threshold=eou.get("stop_threshold", 0.98),
            stop_history_eou=eou.get("stop_history_eou", 160),
            stop_threshold_eou=eou.get("stop_threshold_eou", 0.6),
        )
    elif eou:
        print("[WARN] EndpointingConfig not available in this Riva client version; using server defaults.")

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
            endpointing_config=endpointing_cfg,
        ),
        interim_results=True,
    )

    chunk_ms = args.file_streaming_chunk / args.sample_rate_hz * 1000
    print(
        f"Language: {asr_config['LANGUAGE_CODE']}  |  Rate: {asr_config['SAMPLING_RATE']} Hz  "
        f"|  Chunk: {args.file_streaming_chunk} frames ({chunk_ms:.0f} ms)"
    )
    print("Listening via GStreamer/ZeroMQ... (Ctrl+C to stop)")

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

                if not transcript.strip():
                    continue

               # Interim results are printed with a carriage return to overwrite the same line.
                if not result.is_final:
                    last_interim = transcript
                    print(f"\r[INTERIM] {transcript}  (conf: {confidence:.2f})", end="", flush=True)

                if result.is_final and confidence >= asr_config["CONFIDENCE_THRESHOLD"]:
                    if last_interim is not None:
                        last_interim = None
                    print()
                    print(f"[FINAL] {transcript}  (conf: {confidence:.2f})", flush=True)
                    # Publish to Orchestrator via ZeroMQ PUSH (port 5556)
                    finals_socket.send_string(transcript, flags=zmq.NOBLOCK)
                

    except KeyboardInterrupt:
        pass
    finally:
        pull_socket.close()
        finals_socket.close()
        context.term()


if __name__ == "__main__":
    main()
