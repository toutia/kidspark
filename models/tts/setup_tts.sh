#!/usr/bin/env bash
# =============================================================================
# setup_tts.sh — Build the KidSpark TTS image and download XTTSv2 model
#
# This script does NOT install any Python packages.
# All required host-side modules must already be present in your active venv.
# If any are missing the script prints the exact install commands and exits.
#
# What this script does:
#   1. Check active virtualenv and required Python modules
#   2. Check Docker + NVIDIA runtime
#   3. Download XTTSv2 model files to ~/kidspark_models/tts/
#   4. Set up the Triton model repository structure
#   5. Build the kidspark-speech Docker image
#
# Usage:
#   source .venv/bin/activate
#   cd models/tts
#   bash setup_tts.sh
#
# Options:
#   SKIP_DOWNLOAD=1   Skip model download if already present
#   SKIP_BUILD=1      Skip Docker image build if already present
# =============================================================================
set -euo pipefail

# ── Helpers ───────────────────────────────────────────────────────────────────
info()  { echo "[INFO]  $*"; }
warn()  { echo "[WARN]  $*" >&2; }
err()   { echo "[ERROR] $*" >&2; }
die()   { err "$*"; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

# ── Configuration ─────────────────────────────────────────────────────────────
TTS_MODEL_DIR="${TTS_MODEL_DIR:-${HOME}/kidspark_models/tts}"
# Unified model repo: XTTS is injected alongside ASR models so one container
# (kidspark-speech) serves both via the same tritonserver instance.
TTS_MODEL_REPO="${TTS_MODEL_REPO:-${HOME}/kidspark_models/asr}"
TTS_IMAGE="${TTS_IMAGE:-kidspark-speech:latest}"
TTS_HF_REPO="coqui/XTTS-v2"
SKIP_DOWNLOAD="${SKIP_DOWNLOAD:-0}"
SKIP_BUILD="${SKIP_BUILD:-0}"

info "=== KidSpark TTS setup ==="
info "  Model weights  : ${TTS_MODEL_DIR}"
info "  Triton repo    : ${TTS_MODEL_REPO}"
info "  Docker image   : ${TTS_IMAGE}"

# ── Step 1 — Virtualenv check ─────────────────────────────────────────────────
echo ""
info "--- Checking virtual environment ---"

if ! command -v python3 >/dev/null 2>&1; then
    die "python3 not found. Install Python 3.10+ and re-run."
fi
PYTHON=$(command -v python3)

IN_VENV=$($PYTHON -c "import sys; print('yes' if sys.prefix != sys.base_prefix else 'no')")
if [[ "${IN_VENV}" != "yes" ]]; then
    echo ""
    err "No active virtual environment detected."
    echo ""
    echo "  Create and activate one first:"
    echo ""
    echo "    python3 -m venv .venv"
    echo "    source .venv/bin/activate"
    echo ""
    echo "  Then re-run: bash models/tts/setup_tts.sh"
    exit 1
fi
info "  Venv: ${VIRTUAL_ENV}"

# ── Step 2 — Python module check (host-side client modules only) ──────────────
echo ""
info "--- Checking required Python modules ---"

MISSING=0

check_module() {
    local module="$1"
    local install_cmd="$2"
    local display="${3:-$1}"
    if $PYTHON -c "import ${module}" >/dev/null 2>&1; then
        local ver
        ver=$($PYTHON -c "import ${module}; print(getattr(${module}, '__version__', 'ok'))" 2>/dev/null || echo "ok")
        info "  [OK] ${display}  ${ver}"
    else
        err "  [MISSING] ${display}"
        echo ""
        echo "    Install: ${install_cmd}"
        echo ""
        MISSING=1
    fi
}

check_module "tritonclient.grpc"  'pip install "tritonclient[grpc]"'   "tritonclient.grpc"
check_module "sounddevice"        'pip install sounddevice'             "sounddevice"
check_module "numpy"              'pip install numpy'                   "numpy"

if [[ "${MISSING}" -eq 1 ]]; then
    echo ""
    err "One or more required modules are missing. Install them and re-run:"
    echo ""
    echo '    pip install "tritonclient[grpc]" sounddevice numpy'
    echo ""
    exit 1
fi

# ── Step 3 — Docker check ─────────────────────────────────────────────────────
echo ""
info "--- Checking Docker ---"

command -v docker >/dev/null 2>&1 || die "Docker not found. Install Docker and re-run."
docker info >/dev/null 2>&1     || die "Cannot reach Docker daemon. Check daemon + user group."

if ! docker info --format '{{json .Runtimes}}' | grep -q 'nvidia'; then
    die "NVIDIA Docker runtime not found. Install nvidia-docker2 and restart Docker."
fi
info "  Docker OK — NVIDIA runtime detected."

# ── Step 4 — Download XTTSv2 model ───────────────────────────────────────────
echo ""
info "--- Downloading XTTSv2 model ---"
mkdir -p "${TTS_MODEL_DIR}"

MODEL_FILES=(
    "model.pth"
    "config.json"
    "vocab.json"
    "speakers_xtts.pth"
)

ALL_PRESENT=1
for f in "${MODEL_FILES[@]}"; do
    [[ -f "${TTS_MODEL_DIR}/${f}" ]] || ALL_PRESENT=0
done

if [[ "${SKIP_DOWNLOAD}" -eq 1 ]] && [[ "${ALL_PRESENT}" -eq 1 ]]; then
    info "  SKIP_DOWNLOAD=1 and all model files present — skipping."
elif [[ "${ALL_PRESENT}" -eq 1 ]]; then
    info "  All model files already present — skipping download."
else
    info "  Downloading from HuggingFace: ${TTS_HF_REPO}"
    info "  Destination: ${TTS_MODEL_DIR}"
    info "  Size: ~1.8 GB total"

    $PYTHON - <<PYEOF
from huggingface_hub import hf_hub_download

files = ["model.pth", "config.json", "vocab.json", "speakers_xtts.pth"]
for fname in files:
    print(f"[INFO]  Downloading {fname}...")
    dest = hf_hub_download(
        repo_id="${TTS_HF_REPO}",
        filename=fname,
        local_dir="${TTS_MODEL_DIR}",
        resume_download=True,
    )
    print(f"[INFO]    → {dest}")
print("[INFO]  All model files downloaded.")
PYEOF
fi

# Remind user to add a speaker.wav
if [[ ! -f "${TTS_MODEL_DIR}/speaker.wav" ]]; then
    warn ""
    warn "  No speaker.wav found at ${TTS_MODEL_DIR}/speaker.wav"
    warn "  The Triton backend requires a reference voice (6-22 sec, clean recording)."
    warn "  Place your speaker WAV at: ${TTS_MODEL_DIR}/speaker.wav"
    warn "  The container will fail to start until this file is present."
    warn ""
fi

# ── Step 5 — Build Triton model repository ────────────────────────────────────
echo ""
info "--- Building Triton model repository ---"

MODEL_REPO_XTTS="${TTS_MODEL_REPO}/models/xtts"
mkdir -p "${MODEL_REPO_XTTS}/1/xtts_model"

# Copy Triton backend files from this repo
cp "${SCRIPT_DIR}/xtts/config.pbtxt"  "${MODEL_REPO_XTTS}/config.pbtxt"
cp "${SCRIPT_DIR}/xtts/1/model.py"    "${MODEL_REPO_XTTS}/1/model.py"

# Copy all model files into the Triton model repo.
# The container only mounts ~/kidspark_models/asr as /data; the TTS weights dir
# is NOT mounted, so symlinks would be dangling inside the container.
info "  Copying model weights into Triton model repo..."
for f in model.pth config.json vocab.json speakers_xtts.pth speaker.wav; do
    source="${TTS_MODEL_DIR}/${f}"
    target="${MODEL_REPO_XTTS}/1/xtts_model/${f}"
    if [[ -f "${source}" ]]; then
        cp "${source}" "${target}"
        info "    → ${f}"
    fi
done

info "  Model repository ready at ${TTS_MODEL_REPO}"

# ── Step 6 — Build Docker image ─────────────────────────────────────────────


if [[ "${SKIP_BUILD}" -eq 1 ]]; then
    if docker images --format '{{.Repository}}:{{.Tag}}' | grep -q "^${TTS_IMAGE}$"; then
        info "  SKIP_BUILD=1 and image '${TTS_IMAGE}' already exists — skipping build."
    else
        warn "  SKIP_BUILD=1 but image '${TTS_IMAGE}' not found — building anyway."
        SKIP_BUILD=0
    fi
fi

if [[ "${SKIP_BUILD}" -eq 0 ]]; then
    info "  Building ${TTS_IMAGE}..."
    docker build \
        --no-cache \
        --network host \
        --tag "${TTS_IMAGE}" \
        --file "${SCRIPT_DIR}/Dockerfile" \
        "${SCRIPT_DIR}"
    info "  Image ${TTS_IMAGE} built successfully."
fi

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
info "=== Setup complete ==="
info "  Model weights  : ${TTS_MODEL_DIR}"
info "  Triton repo    : ${TTS_MODEL_REPO}"
info "  Docker image   : ${TTS_IMAGE}"
echo ""
info "  Next step — start the unified speech container (ASR + TTS):"
info "    bash models/asr/start_riva.sh"
echo ""
info "  Verify liveness (after start):"
info "    curl http://localhost:8000/v2/health/ready"
