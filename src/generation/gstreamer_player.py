"""GStreamer audio player — standalone service, receives audio over ZMQ.

Pulls raw FP32 audio chunks from a ZMQ PULL socket and plays them
through GStreamer → pulsesink.  When no audio arrives it feeds silence
to keep the pipeline live (is-live=True), just like the ASR GStreamer
process on the perception side.

Start manually (once, before any other component):
    python src/generation/gstreamer_player.py
    python src/generation/gstreamer_player.py --port 5559 --rate 22050

Any process sends audio to it:
    import zmq, numpy as np
    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.PUSH)
    sock.connect("tcp://localhost:5559")
    sock.send(audio_float32_array.tobytes())   # raw FP32 bytes @ configured rate

ZMQ port assignments (all audio output):
    5559 — audio PUSH/PULL  (TTS service → player)
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import numpy as np
import zmq

if __name__ == "__main__":
    # Allow running as  python src/generation/gstreamer_player.py  from repo root
    sys.path.insert(0, str(Path(__file__).parent.parent))

logger = logging.getLogger(__name__)

AUDIO_OUT_PORT = 5559


class GStreamerPlayer:
    """Plays FP32 audio chunks received over ZMQ via GStreamer → pulsesink.

    Parameters
    ----------
    zmq_url :
        ZMQ PULL bind address.  Default ``tcp://*:5559``.
    sample_rate :
        PCM sample rate in Hz.  All senders must match this rate.
    chunk_duration_sec :
        Duration of each silence-fill tick when no audio is arriving.
        0.05 s keeps the pipeline responsive with minimal CPU load.
    device :
        PulseAudio sink name.  ``None`` = system default.
    """

    def __init__(
        self,
        zmq_url: str = f"tcp://*:{AUDIO_OUT_PORT}",
        sample_rate: int = 22050,
        chunk_duration_sec: float = 0.05,
        device: str | None = None,
    ) -> None:
        self._zmq_url = zmq_url
        self._sample_rate = sample_rate
        self._chunk_duration_sec = chunk_duration_sec
        self._device = device

    def run(self) -> None:
        """Block forever — pull audio from ZMQ, play via GStreamer.

        Call this from the main thread of the standalone process.
        Exits cleanly on KeyboardInterrupt.
        """
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)

        ctx = zmq.Context.instance()
        sock = ctx.socket(zmq.PULL)
        sock.bind(self._zmq_url)
        logger.info("[GST] listening on %s  rate=%d Hz  tick=%.2f s",
                    self._zmq_url, self._sample_rate, self._chunk_duration_sec)

        RATE = self._sample_rate
        TICK_SAMPLES = int(RATE * self._chunk_duration_sec)
        silence = np.zeros(TICK_SAMPLES, dtype=np.float32).tobytes()

        sink_opts = f"device={self._device}" if self._device else ""
        pipeline = Gst.parse_launch(
            f"appsrc name=src ! audioconvert ! audioresample ! queue ! pulsesink {sink_opts}"
        )
        appsrc = pipeline.get_by_name("src")
        appsrc.set_property("format", Gst.Format.TIME)
        appsrc.set_property("is-live", True)
        appsrc.set_property("block", True)
        appsrc.set_property(
            "caps",
            Gst.Caps.from_string(
                f"audio/x-raw,format=F32LE,channels=1,rate={RATE},layout=interleaved"
            ),
        )
        pipeline.set_state(Gst.State.PLAYING)
        logger.info("[GST] pipeline PLAYING")

        chunks = 0
        try:
            while True:
                try:
                    data = sock.recv(flags=zmq.NOBLOCK)
                    raw = data
                    chunks += 1
                    logger.debug("[GST] chunk %d  %.3f s",
                                 chunks, len(raw) / (4 * RATE))
                except zmq.Again:
                    raw = silence  # no audio → silence tick

                buf = Gst.Buffer.new_allocate(None, len(raw), None)
                buf.fill(0, raw)
                duration = Gst.SECOND * (len(raw) / (4 * RATE))
                buf.duration = int(duration)

                ret = appsrc.emit("push-buffer", buf)
                if ret != Gst.FlowReturn.OK:
                    logger.warning("[GST] push-buffer returned %s", ret)
                    break

                if raw is not silence:
                    pass  # audio chunk — duration already slept above

                time.sleep(duration / 1e9)

        except KeyboardInterrupt:
            logger.info("[GST] interrupted — shutting down")
        finally:
            appsrc.emit("end-of-stream")
            bus = pipeline.get_bus()
            bus.timed_pop_filtered(
                5 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR
            )
            pipeline.set_state(Gst.State.NULL)
            sock.close()
            logger.info("[GST] stopped  total_chunks=%d", chunks)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    p = argparse.ArgumentParser(description="KidSpark GStreamer audio player")
    p.add_argument("--port", type=int, default=AUDIO_OUT_PORT,
                   help=f"ZMQ PULL port (default {AUDIO_OUT_PORT})")
    p.add_argument("--rate", type=int, default=22050,
                   help="PCM sample rate Hz (default 22050)")
    p.add_argument("--tick", type=float, default=0.05,
                   help="Silence-fill tick duration in seconds (default 0.05)")
    p.add_argument("--device", default=None,
                   help="PulseAudio sink name (default: system default)")
    args = p.parse_args()

    GStreamerPlayer(
        zmq_url=f"tcp://*:{args.port}",
        sample_rate=args.rate,
        chunk_duration_sec=args.tick,
        device=args.device,
    ).run()
