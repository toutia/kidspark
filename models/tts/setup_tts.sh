#!/usr/bin/env bash
# =============================================================================
# setup_tts.sh — KidSpark TTS setup (Piper, CPU-native)
#
# Downloads the French Piper voice model to ~/kidspark_models/tts/voices/.
# No Docker image. No GPU. No server. Piper runs in-process via piper-tts.
#
# Usage:
#   source .venv/bin/activate   # or tts_venv
#   bash models/tts/setup_tts.sh
#
# Options:
#   PIPER_VOICES_DIR=<path>   Override default voices directory
#   SKIP_DOWNLOAD=1           Skip download if model already present
# =============================================================================
set -euo pipefail

info() { echo "[INFO]  $*"; }
warn() { echo "[WARN]  $*" >&2; }
err()  { echo "[ERROR] $*" >&2; }
die()  { err "$*"; exit 1; }

PIPER_VOICES_DIR="${PIPER_VOICES_DIR:-${HOME}/kidspark_models/tts/voices}"
SKIP_DOWNLOAD="${SKIP_DOWNLOAD:-0}"

VOICE_NAME="fr_FR-siwis-medium"
HF_BASE="https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
HF_PATH="fr/fr_FR/siwis/medium"
ONNX="${PIPER_VOICES_DIR}/${VOICE_NAME}.onnx"
JSON="${PIPER_VOICES_DIR}/${VOICE_NAME}.onnx.json"

info "=== KidSpark TTS setup (Piper) ==="
info "  Voices dir : ${PIPER_VOICES_DIR}"
info "  Voice      : ${VOICE_NAME}"

# ── Step 1 — Check Python environment ────────────────────────────────────────
echo ""
info "--- Checking Python environment ---"

PYTHON=$(command -v python3 2>/dev/null) || die "python3 not found."
IN_VENV=$("${PYTHON}" -c "import sys; print('yes' if sys.prefix != sys.base_prefix else 'no')")
if [[ "${IN_VENV}" != "yes" ]]; then
    warn "No active virtualenv detected — continuing anyway."
fi

check_module() {
    local mod="$1" install="$2"
    if "${PYTHON}" -c "import ${mod}" >/dev/null 2>&1; then
        local ver
        ver=$("${PYTHON}" -c "import ${mod}; print(getattr(${mod},'__version__','ok'))" 2>/dev/null)
        info "  [OK] ${mod}  ${ver}"
    else
        err "  [MISSING] ${mod}"
        echo "    Install: ${install}"
        MISSING=1
    fi
}

MISSING=0
check_module "piper"  'pip install "piper-tts>=1.2.0"'
check_module "numpy"  'pip install numpy'

if [[ "${MISSING}" -eq 1 ]]; then
    echo ""
    die "Missing modules — install them and re-run:$(echo)    pip install 'piper-tts>=1.2.0' numpy$(echo)    sudo apt-get install espeak-ng"
fi

# also check system espeak-ng
if ! command -v espeak-ng >/dev/null 2>&1; then
    warn "espeak-ng not found in PATH."
    warn "Install with: sudo apt-get install espeak-ng"
fi

# ── Step 2 — Download voice model ────────────────────────────────────────────
echo ""
info "--- Downloading Piper voice (${VOICE_NAME}) ---"
mkdir -p "${PIPER_VOICES_DIR}"

if [[ "${SKIP_DOWNLOAD}" -eq 1 ]] && [[ -f "${ONNX}" ]] && [[ -f "${JSON}" ]]; then
    info "  SKIP_DOWNLOAD=1 and model present — skipping."
elif [[ -f "${ONNX}" ]] && [[ -f "${JSON}" ]]; then
    info "  Model already present — skipping download."
else
    info "  Downloading ${VOICE_NAME}.onnx (~63 MB)..."
    wget -q --show-progress -O "${ONNX}" "${HF_BASE}/${HF_PATH}/${VOICE_NAME}.onnx"
    info "  Downloading ${VOICE_NAME}.onnx.json..."
    wget -q -O "${JSON}" "${HF_BASE}/${HF_PATH}/${VOICE_NAME}.onnx.json"
    info "  Done."
fi

# ── Step 3 — Smoke test ───────────────────────────────────────────────────────
echo ""
info "--- Smoke test (synthesis only, no audio) ---"
"${PYTHON}" - <<PYEOF
import sys
from pathlib import Path
from piper.voice import PiperVoice
model = Path("${ONNX}")
if not model.exists():
    print(f"[ERROR] model not found: {model}", file=sys.stderr)
    sys.exit(1)
voice = PiperVoice.load(str(model))
chunks = list(voice.synthesize("Bonjour."))
samples = sum(len(c.audio_float_array) for c in chunks if c.audio_float_array is not None)
print(f"[INFO]  synthesis OK — {samples} samples generated")
PYEOF

echo ""
info "=== Setup complete ==="
info "  Voice      : ${ONNX}"
info ""
info "  Test playback:"
info "    python src/generation/tts_client_piper.py 'Bonjour !'"
info ""
info "  Override voice path:"
info "    export PIPER_VOICE_PATH=${ONNX}"
