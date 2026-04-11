#!/usr/bin/env bash
# =============================================================================
# setup_llm.sh — Download the Mistral 7B model for KidSpark
#
# This script does NOT install any Python packages.
# All required modules must already be present in your active virtual
# environment.  If any are missing the script will print the exact commands
# to run and exit — nothing will be downloaded until the environment is ready.
#
# Model is stored at ~/kidspark_models/llm/ (outside the Git repo).
#
# Requirements:
#   • An activated Python virtualenv with the packages listed below
#   • Internet access (first run only; model is cached locally after)
#
# Usage:
#   source .venv/bin/activate          # activate your virtualenv first
#   cd models/llm
#   bash setup_llm.sh
#
# Optional — skip re-download if model already present:
#   SKIP_DOWNLOAD=1 bash setup_llm.sh
# =============================================================================
set -euo pipefail

# ── Helpers ───────────────────────────────────────────────────────────────────
info()  { echo "[INFO]  $*"; }
warn()  { echo "[WARN]  $*" >&2; }
err()   { echo "[ERROR] $*" >&2; }
die()   { err "$*"; exit 1; }

# ── Configuration (mirrors README.env) ────────────────────────────────────────
LLM_MODEL_DIR="${LLM_MODEL_DIR:-${HOME}/kidspark_models/llm}"
LLM_MODEL_REPO="${LLM_MODEL_REPO:-bartowski/Mistral-7B-Instruct-v0.3-GGUF}"
LLM_MODEL_FILE="${LLM_MODEL_FILE:-Mistral-7B-Instruct-v0.3-Q4_K_M.gguf}"
SKIP_DOWNLOAD="${SKIP_DOWNLOAD:-0}"

MODEL_PATH="${LLM_MODEL_DIR}/${LLM_MODEL_FILE}"

# ── Step 0 — Preflight: Python ────────────────────────────────────────────────
info "=== KidSpark LLM setup ==="

if ! command -v python3 >/dev/null 2>&1; then
    die "python3 not found. Install Python 3.10+ and re-run."
fi
PYTHON=$(command -v python3)
PYTHON_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
info "Python          : $($PYTHON --version 2>&1)"

# ── Step 1 — Virtual environment check ───────────────────────────────────────
echo ""
info "--- Checking virtual environment ---"

IN_VENV=$($PYTHON -c "import sys; print('yes' if sys.prefix != sys.base_prefix else 'no')")

if [[ "${IN_VENV}" != "yes" ]]; then
    echo ""
    err "No active virtual environment detected."
    echo ""
    echo "  Please activate a virtualenv before running this script."
    echo "  If you do not have one yet, create it first:"
    echo ""
    echo "    # Create (run once from the repo root):"
    echo "    python3 -m venv .venv"
    echo ""
    echo "    # Activate:"
    echo "    source .venv/bin/activate"
    echo ""
    echo "  Then re-run:"
    echo "    bash models/llm/setup_llm.sh"
    echo ""
    exit 1
fi

info "Virtual env     : ${VIRTUAL_ENV}"

# ── Step 2 — Module availability check ───────────────────────────────────────
echo ""
info "--- Checking required Python modules ---"

MISSING=0

# ── llama_cpp ─────────────────────────────────────────────────────────────────
if $PYTHON -c "import llama_cpp" >/dev/null 2>&1; then
    LLAMA_VER=$($PYTHON -c "import llama_cpp; print(llama_cpp.__version__)")
    info "  [OK] llama-cpp-python  ${LLAMA_VER}"
else
    err "  [MISSING] llama-cpp-python"
    echo ""
    echo "  Install with CUDA support (Jetson AGX Orin / JetPack 6.x):"
    echo ""
    echo "    PATH=/usr/local/cuda/bin:\$PATH \\"
    echo "    CMAKE_ARGS=\"-DGGML_CUDA=on -DCUDAToolkit_ROOT=/usr/local/cuda\" \\"
    echo "    pip install llama-cpp-python"
    echo ""
    echo "  CPU-only fallback (no GPU acceleration):"
    echo ""
    echo "    pip install llama-cpp-python"
    echo ""
    MISSING=1
fi

# ── huggingface_hub ───────────────────────────────────────────────────────────
if $PYTHON -c "import huggingface_hub" >/dev/null 2>&1; then
    HF_VER=$($PYTHON -c "import huggingface_hub; print(huggingface_hub.__version__)")
    info "  [OK] huggingface_hub   ${HF_VER}"
else
    err "  [MISSING] huggingface_hub"
    echo ""
    echo "  Install:"
    echo ""
    echo "    pip install \"huggingface_hub>=0.22\""
    echo ""
    MISSING=1
fi

# ── pyyaml ────────────────────────────────────────────────────────────────────
if $PYTHON -c "import yaml" >/dev/null 2>&1; then
    YAML_VER=$($PYTHON -c "import yaml; print(yaml.__version__)")
    info "  [OK] pyyaml            ${YAML_VER}"
else
    err "  [MISSING] pyyaml"
    echo ""
    echo "  Install:"
    echo ""
    echo "    pip install pyyaml"
    echo ""
    MISSING=1
fi

# ── pyzmq ─────────────────────────────────────────────────────────────────────
if $PYTHON -c "import zmq" >/dev/null 2>&1; then
    ZMQ_VER=$($PYTHON -c "import zmq; print(zmq.__version__)")
    info "  [OK] pyzmq             ${ZMQ_VER}"
else
    err "  [MISSING] pyzmq"
    echo ""
    echo "  Install:"
    echo ""
    echo "    pip install pyzmq"
    echo ""
    MISSING=1
fi

# ── Abort if any module is missing ────────────────────────────────────────────
if [[ "${MISSING}" -eq 1 ]]; then
    echo ""
    err "One or more required modules are missing."
    echo ""
    echo "  Install all missing packages and re-run:"
    echo ""
    echo "    # All at once (from the repo root):"
    echo "    PATH=/usr/local/cuda/bin:\$PATH \\"
    echo "    CMAKE_ARGS=\"-DGGML_CUDA=on -DCUDAToolkit_ROOT=/usr/local/cuda\" \\"
    echo "    pip install llama-cpp-python"
    echo "    pip install \"huggingface_hub>=0.22\" pyyaml pyzmq"
    echo ""
    echo "  Or install from the root requirements file:"
    echo ""
    echo "    PATH=/usr/local/cuda/bin:\$PATH \\"
    echo "    CMAKE_ARGS=\"-DGGML_CUDA=on -DCUDAToolkit_ROOT=/usr/local/cuda\" \\"
    echo "    pip install -r requirements.txt"
    echo ""
    exit 1
fi

# ── Step 3 — CUDA info (informational only) ───────────────────────────────────
echo ""
info "--- CUDA info ---"
if command -v nvcc >/dev/null 2>&1; then
    CUDA_VER=$(nvcc --version | grep -oP 'release \K[0-9.]+')
    info "  CUDA toolkit   : ${CUDA_VER}"
else
    warn "  nvcc not found — GPU acceleration may not be available."
    warn "  Install the CUDA toolkit matching your JetPack version for best performance."
fi

# ── Step 4 — Create model directory ──────────────────────────────────────────
echo ""
info "--- Creating model store ---"
info "  Directory : ${LLM_MODEL_DIR}"
mkdir -p "${LLM_MODEL_DIR}"

# ── Step 5 — Download model ───────────────────────────────────────────────────
echo ""
info "--- Model download ---"

if [[ -f "${MODEL_PATH}" ]] && [[ "${SKIP_DOWNLOAD}" -eq 1 ]]; then
    info "  SKIP_DOWNLOAD=1 and model already present — skipping."
elif [[ -f "${MODEL_PATH}" ]]; then
    info "  Already present at ${MODEL_PATH} — skipping download."
else
    info "  Repo : ${LLM_MODEL_REPO}"
    info "  File : ${LLM_MODEL_FILE}"
    info "  Dest : ${LLM_MODEL_DIR}"
    info "  Size : ~4.1 GB — this will take a few minutes."

    if [[ -n "${HF_TOKEN:-}" ]]; then
        info "  Using HF_TOKEN for authenticated download."
    fi

    $PYTHON - <<PYEOF
from huggingface_hub import hf_hub_download

token = "${HF_TOKEN:-}" or None
dest = hf_hub_download(
    repo_id="${LLM_MODEL_REPO}",
    filename="${LLM_MODEL_FILE}",
    local_dir="${LLM_MODEL_DIR}",
    token=token,
    resume_download=True,
)
print(f"[INFO]  Downloaded → {dest}")
PYEOF
fi

# ── Step 6 — Smoke test ───────────────────────────────────────────────────────
echo ""
info "--- Smoke test ---"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

$PYTHON - <<PYEOF
import sys, os
sys.path.insert(0, "${REPO_ROOT}/src")

from generation.llm_client import LLMClient

model_path = "${MODEL_PATH}"
print(f"[INFO]  Loading model: {model_path}")
client = LLMClient(model_path=model_path, n_gpu_layers=-1, verbose=False)
result = client.generate("Dis bonjour en une phrase très courte.", max_tokens=20)
print(f"[INFO]  LLM output: {result}")
print("[OK]    Smoke test passed.")
PYEOF

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
info "=== Setup complete ==="
info "  Model path : ${MODEL_PATH}"
echo ""
info "  Benchmark:"
info "    python src/generation/llm_client.py ${MODEL_PATH} --bench"
echo ""
info "  Start the full pipeline:"
info "    python -m src.core.orchestrator --child-id alice --model ${MODEL_PATH}"
