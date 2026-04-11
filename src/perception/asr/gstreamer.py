import gi
import zmq
import logging
import signal

gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING SETUP
# ─────────────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%H:%M:%S'
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# INITIALIZATION
# ─────────────────────────────────────────────────────────────────────────────
log.info("Initializing GStreamer...")
Gst.init(None)
log.info("GStreamer initialized")

# ZeroMQ PUSH socket setup
context = zmq.Context()
push_socket = context.socket(zmq.PUSH)
push_socket.setsockopt(zmq.SNDHWM, 0)   # unlimited — never drop audio chunks
push_socket.setsockopt(zmq.LINGER, 0)   # drop unsent data immediately on close
try:
    push_socket.bind("tcp://*:5555")
except zmq.ZMQError as e:
    log.error(f"Cannot bind to tcp://*:5555: {e}")
    log.error("A previous instance may still be running. Kill it with: fuser -k 5555/tcp")
    context.term()
    exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# CALLBACK FUNCTIONS
# ─────────────────────────────────────────────────────────────────────────────
def on_new_sample(sink):
    """Callback when new audio sample arrives from appsink."""
    log.debug("on_new_sample called")
    sample = sink.emit("pull-sample")
    buffer = sample.get_buffer()
    result, map_info = buffer.map(Gst.MapFlags.READ)
    if not result:
        log.warning("Failed to map buffer")
        return Gst.FlowReturn.OK

    chunk = bytes(map_info.data)  # raw PCM bytes (S16LE)
    buffer.unmap(map_info)

    push_socket.send(chunk)
    log.debug("Queued audio chunk: %d bytes", len(chunk))
    return Gst.FlowReturn.OK


def on_bus_message(bus, message):
    """Callback for GStreamer bus messages (errors, warnings, state changes)."""
    t = message.type
    if t == Gst.MessageType.ERROR:
        err, debug = message.parse_error()
        log.error(f"Bus error: {err.message}")
        log.error(f"Debug: {debug}")
        src = message.src
        if src:
            log.error(f"Failed element: {src.name} ({type(src).__name__})")
        pipeline.set_state(Gst.State.NULL)
        exit(1)
    elif t == Gst.MessageType.WARNING:
        err, debug = message.parse_warning()
        log.warning(f"Bus warning: {err.message}")
    elif t == Gst.MessageType.INFO:
        err, debug = message.parse_info()
        log.info(f"Bus info: {err.message}")
    elif t == Gst.MessageType.STATE_CHANGED:
        old, new, pending = message.parse_state_changed()
        src = message.src
        if src and src.name == "pipeline0":
            log.debug(f"Pipeline state: {old.name if hasattr(old, 'name') else old} → {new.name if hasattr(new, 'name') else new}")
    return True

# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE CREATION
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE
# webrtcdsp (gst-plugins-bad) — Google WebRTC APM, runs in-place per 10 ms frame:
#   echo-cancel=false       — no webrtcechoprobe paired; saves ~0.5 ms
#   noise-suppression=true  — spectral NS for stationary noise (fans, HVAC, hum)
#   noise-suppression-level=3 — VERY_HIGH: maximum NS; safe for children's voices
#                               because speech is non-stationary and protected by
#                               the WebRTC speech-activity detector inside APM
#   high-pass-filter=true   — attenuates sub-80 Hz rumble before NS sees it
#   gain-control=false      — AGC disabled; would re-amplify background during
#                               silence and undermine the RMS gate below
# ─────────────────────────────────────────────────────────────────────────────
pipeline_description = (
    "pulsesrc ! audioconvert ! audioresample ! "
    "audio/x-raw,format=S16LE,channels=1,rate=16000 ! "
    "webrtcdsp echo-cancel=false noise-suppression=true noise-suppression-level=2 "
    "high-pass-filter=true gain-control=false ! "
    "appsink name=appsink emit-signals=True max-buffers=0 drop=False"
)

log.info("Creating GStreamer pipeline with webrtcdsp NS level 2...")
try:
    pipeline = Gst.parse_launch(pipeline_description)
except Exception as e:
    log.error("Failed to create pipeline: %s", e)
    context.term()
    exit(1)

log.info("Pipeline created successfully")

appsink = pipeline.get_by_name("appsink")
if not appsink:
    log.error("Failed to get appsink element from pipeline")
    exit(1)

appsink.connect("new-sample", on_new_sample)
log.info("Connected on_new_sample callback to appsink")

# ─────────────────────────────────────────────────────────────────────────────
# BUS LISTENER & STATE CONTROL
# ─────────────────────────────────────────────────────────────────────────────
bus = pipeline.get_bus()
bus.add_signal_watch()
bus.connect("message", on_bus_message)
log.info("Added bus error listener")

log.info("Setting pipeline to PLAYING state...")
ret = pipeline.set_state(Gst.State.PLAYING)

if ret == Gst.StateChangeReturn.FAILURE:
    log.error("Failed to set pipeline to PLAYING")
    exit(1)
elif ret == Gst.StateChangeReturn.ASYNC:
    log.info("Pipeline state change is async - waiting...")
else:
    log.info("Pipeline is now PLAYING")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN LOOP & CLEANUP
# ─────────────────────────────────────────────────────────────────────────────
log.info("Starting GStreamer main loop...")
loop = GLib.MainLoop()

def _request_shutdown():
    """Called from within the GLib event loop to quit cleanly."""
    log.info("Shutdown requested — stopping pipeline...")
    loop.quit()
    return False  # don't repeat

# GLib.unix_signal_add is the only reliable way to catch SIGINT/SIGTERM
# when GLib owns the thread. Python's signal.signal() is not called while
# loop.run() blocks inside the C event loop.
GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGINT,  _request_shutdown)
GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, _request_shutdown)

try:
    loop.run()  # returns after _request_shutdown calls loop.quit()
finally:
    # Set pipeline to NULL here (outside GLib callbacks) to avoid deadlocks
    pipeline.set_state(Gst.State.NULL)
    push_socket.close()
    context.term()
    log.info("Pipeline stopped and resources released")
