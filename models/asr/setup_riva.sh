#!/usr/bin/env bash
# =============================================================================
# setup_riva.sh — Download and initialise Riva ASR models
#
# Run once on the Jetson AGX Orin before starting the speech service.
# Requires:
#   • kidspark-speech:latest image already built (run setup_tts.sh first)
#   • NGC API key exported as NGC_API_KEY or stored in ~/.ngc/config
#   • Internet access (first run only; models are cached locally after)
#
# Usage:
#   export NGC_API_KEY=<your-ngc-api-key>
#   bash models/asr/setup_riva.sh
# =============================================================================
set -euo pipefail

err()  { echo "[ERROR] $*" >&2; }
info() { echo "[INFO] $*"; }
die()  { err "$*"; exit 1; }

# ── Configuration ─────────────────────────────────────────────────────────────
# Unified speech image: Riva base + XTTSv2. Build with: bash models/tts/setup_tts.sh
KIDSPARK_IMAGE="kidspark-speech:latest"
CONTAINER_NAME="kidspark-speech"

# ASR model store — unified under ~/kidspark_models/ alongside LLM and TTS
RIVA_DATA_DIR="${HOME}/kidspark_models/asr"

RIVA_API_PORT=50051

# NGC coordinates for model downloads
RIVA_NGC_ORG="nvidia"
RIVA_TARGET_GPU_FAMILY="tegra"
RIVA_TEGRA_PLATFORM="orin"
RIVA_NGC_MODEL_VERSION="2.17.0"

# Language to deploy — must match asr_config["LANGUAGE_CODE"] in config.py
# Builds the NGC model path component, e.g. fr-FR → fr_fr
LANGUAGE_CODE="fr-FR"
LANG_LOWER="${LANGUAGE_CODE//-/_}"
LANG_LOWER="${LANG_LOWER,,}"

# NGC model ref for streaming conformer ASR (tegra/orin prebuilt)
# Pattern: nvidia/riva/models_asr_<arch>_<lang>_str:<version>-tegra-<platform>
MODEL_ASR="nvidia/riva/models_asr_conformer_${LANG_LOWER}_str:${RIVA_NGC_MODEL_VERSION}-${RIVA_TARGET_GPU_FAMILY}-${RIVA_TEGRA_PLATFORM}"

# NGC model ref for punctuation (required by the ASR pipeline)
LANG_BASE="${LANG_LOWER%%_*}"         # e.g. fr
LANG_REGION="${LANG_LOWER##*_}"       # e.g. fr
MODEL_PNC="nvidia/riva/models_nlp_punctuation_bert_base_${LANG_BASE}_${LANG_REGION}:${RIVA_NGC_MODEL_VERSION}-${RIVA_TARGET_GPU_FAMILY}-${RIVA_TEGRA_PLATFORM}"

# ── NGC API key ───────────────────────────────────────────────────────────────
# Prefer the environment variable; fall back to ~/.ngc/config
if [[ -z "${NGC_API_KEY:-}" ]] && [[ -f "${HOME}/.ngc/config" ]]; then
    NGC_API_KEY=$(grep -m1 -G '^\s*apikey\s*=.*' "${HOME}/.ngc/config" | sed 's/^\s*apikey\s*=\s*//')
fi

if [[ -z "${NGC_API_KEY:-}" ]]; then
    err "NGC_API_KEY is not set."
    echo "        Export it in your current shell:"
    echo "          export NGC_API_KEY=<your-ngc-api-key>"
    echo "        Or persist it in ~/.bashrc, then open a new shell."
    echo "        Optional: if you have the NGC CLI installed, run 'ngc config set'."
    exit 1
fi

# ── Preflight checks ──────────────────────────────────────────────────────────
if ! command -v docker >/dev/null 2>&1; then
    err "Docker is not installed or not in PATH."
    echo "        Install Docker first, then re-run this script."
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    err "Cannot access Docker daemon (permission denied or daemon not running)."
    echo "        Fix steps:"
    echo "          1) sudo systemctl enable --now docker"
    echo "          2) sudo usermod -aG docker \"$USER\""
    echo "          3) newgrp docker   (or log out/in)"
    echo "          4) docker info"
    exit 1
fi

if ! docker info --format '{{json .Runtimes}}' | grep -q 'nvidia'; then
    err "NVIDIA Docker runtime is not detected."
    echo "        Ensure your Docker daemon is configured with the nvidia runtime,"
    echo "        then restart Docker: sudo systemctl restart docker"
    exit 1
fi

# ── Docker version check ──────────────────────────────────────────────────────
version_string=$(docker version --format '{{.Server.Version}}')
maj_ver=$(echo "${version_string}" | awk -F. '{print $1}')
min_ver=$(echo "${version_string}" | awk -F. '{print $2}')
if [[ "${maj_ver}" -lt 19 ]] || ([[ "${maj_ver}" -eq 19 ]] && [[ "${min_ver}" -lt 3 ]]); then
    err "Docker >= 19.03 required (found ${version_string})."
    exit 1
fi

# kidspark-speech must exist before we can download models into it
if ! docker images --format '{{.Repository}}:{{.Tag}}' | grep -q "^${KIDSPARK_IMAGE}$"; then
    err "Image '${KIDSPARK_IMAGE}' not found."
    echo "        Build it first:"
    echo "          bash models/tts/setup_tts.sh"
    exit 1
fi

# ── NGC login ─────────────────────────────────────────────────────────────────
info "Logging into NGC container registry..."
echo "${NGC_API_KEY}" | docker login nvcr.io -u "\$oauthtoken" --password-stdin

# ── Download pre-built ASR models ────────────────────────────────────────────
# On Jetson/tegra the servicemaker cannot run (requires CUDA >= 12.2).
# Instead the speech-api container itself is used to download pre-built
# model tarballs from NGC, which are then extracted directly into
# ${RIVA_DATA_DIR}/models — no RMIR conversion step needed.
mkdir -p "${RIVA_DATA_DIR}"

asr_model_count=$(find "${RIVA_DATA_DIR}/models" -mindepth 1 -maxdepth 1 ! -name 'xtts' 2>/dev/null | wc -l)
if [[ "${asr_model_count}" -gt 0 ]]; then
    info "ASR models already present in ${RIVA_DATA_DIR}/models. Skipping download."
else
    info "Downloading pre-built ASR models from NGC..."
    echo "       ASR model : ${MODEL_ASR}"
    echo "       PnC model : ${MODEL_PNC}"

    # Run download + extraction using kidspark-speech (same container as TTS).
    # --entrypoint bash overrides start-riva so it doesn't crash without models.
    mkdir -p "${RIVA_DATA_DIR}/prebuilt" "${RIVA_DATA_DIR}/models"
    docker run --rm \
        --network host \
        -v "${RIVA_DATA_DIR}:/data" \
        -e "NGC_CLI_API_KEY=${NGC_API_KEY}" \
        -e "NGC_CLI_ORG=${RIVA_NGC_ORG}" \
        --entrypoint bash \
        "${KIDSPARK_IMAGE}" \
        -c '
        set -e

        # ── Install NGC CLI ────────────────────────────────────────────────
        cd /usr/local/bin
        wget --no-verbose \
            https://api.ngc.nvidia.com/v2/resources/nvidia/ngc-apps/ngc_cli/versions/3.50.0/files/ngccli_arm64.zip
        unzip -qo ngccli_arm64.zip
        chmod u+x ngc-cli/ngc
        rm -f ngccli_arm64.zip
        mv ngc-cli/* .

        # ── Download models ────────────────────────────────────────────────
        rm -rf /tmp/artifacts
        mkdir -p /tmp/artifacts
        cd /tmp/artifacts

        for model in '"${MODEL_ASR}"' '"${MODEL_PNC}"'; do
            echo "[INFO] Downloading: ${model}"
            ngc registry model download-version "${model}"
        done

        for f in /tmp/artifacts/*/*.tar.gz; do
            mv "${f}" /data/prebuilt/ 2>/dev/null || true
        done

        # ── Extract pre-built tarballs ─────────────────────────────────────
        echo "[INFO] Extracting pre-built models..."
        for f in /data/prebuilt/*.tar.gz; do
            echo "[INFO] Extracting: $(basename "${f}")"
            tar xf "${f}" -C /data/models/
        done
        '
fi

echo
info "Model initialisation complete. Models stored in: ${RIVA_DATA_DIR}"
info "Run start_riva.sh to launch the inference server."
