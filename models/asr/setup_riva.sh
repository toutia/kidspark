#!/usr/bin/env bash
# =============================================================================
# setup_riva.sh — Pull the Riva Speech container and initialise ASR models
#
# Run once on the Jetson AGX Orin before starting the ASR service.
# Requires:
#   • Docker with NVIDIA container runtime (nvidia-docker2 or CDI)
#   • NGC API key exported as NGC_API_KEY or stored in ~/.ngc/config
#   • Internet access (first run only; models are cached locally after)
#
# Usage:
#   export NGC_API_KEY=<your-ngc-api-key>   # or configure via: ngc config set
#   bash setup_riva.sh
# =============================================================================
set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
# Target platform
RIVA_TARGET_GPU_FAMILY="tegra"
RIVA_TEGRA_PLATFORM="orin"

# NGC coordinates — keep in sync with the pulled image tag
RIVA_NGC_ORG="nvidia"
RIVA_NGC_TEAM="riva"
RIVA_NGC_IMAGE_VERSION="2.17.0"
RIVA_NGC_MODEL_VERSION="2.17.0"

RIVA_IMAGE="nvcr.io/${RIVA_NGC_ORG}/${RIVA_NGC_TEAM}/riva-speech:${RIVA_NGC_IMAGE_VERSION}-l4t-aarch64"
CONTAINER_NAME="riva-speech"

# Persisted model store on host (mounted as /data inside the container)
RIVA_DATA_DIR="${HOME}/riva_model_repo"

RIVA_API_PORT=50051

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
    echo "[ERROR] NGC_API_KEY is not set."
    echo "        Export it, or run 'ngc config set' to store it in ~/.ngc/config."
    exit 1
fi

# ── Docker version check ──────────────────────────────────────────────────────
version_string=$(docker version --format '{{.Server.Version}}')
maj_ver=$(echo "${version_string}" | awk -F. '{print $1}')
min_ver=$(echo "${version_string}" | awk -F. '{print $2}')
if [[ "${maj_ver}" -lt 19 ]] || ([[ "${maj_ver}" -eq 19 ]] && [[ "${min_ver}" -lt 3 ]]); then
    echo "[ERROR] Docker >= 19.03 required (found ${version_string})."
    exit 1
fi

# ── NGC login ─────────────────────────────────────────────────────────────────
echo "[INFO] Logging into NGC container registry..."
echo "${NGC_API_KEY}" | docker login nvcr.io -u "\$oauthtoken" --password-stdin

# ── Pull the Riva image ───────────────────────────────────────────────────────
if [[ $(docker images --filter=reference="${RIVA_IMAGE}" -q | wc -l) -eq 1 ]]; then
    echo "[INFO] Image ${RIVA_IMAGE} already present. Skipping pull."
else
    echo "[INFO] Pulling Riva image: ${RIVA_IMAGE}"
    docker pull "${RIVA_IMAGE}"
fi

# ── Download pre-built models (tegra path) ────────────────────────────────────
# On Jetson/tegra the servicemaker cannot run (requires CUDA >= 12.2).
# Instead the speech-api container itself is used to download pre-built
# model tarballs from NGC, which are then extracted directly into
# ${RIVA_DATA_DIR}/models — no RMIR conversion step needed.
mkdir -p "${RIVA_DATA_DIR}"

if [[ -d "${RIVA_DATA_DIR}/models" ]] && [[ -n "$(ls -A "${RIVA_DATA_DIR}/models" 2>/dev/null)" ]]; then
    echo "[INFO] Models already present in ${RIVA_DATA_DIR}/models. Skipping download."
else
    echo "[INFO] Downloading pre-built ASR models from NGC..."
    echo "       ASR model : ${MODEL_ASR}"
    echo "       PnC model : ${MODEL_PNC}"

    # Start the Riva container in the background so we can exec into it
    docker rm -f riva-models-download &>/dev/null || true
    docker run -it -d --rm \
        -v "${RIVA_DATA_DIR}:/data" \
        -e "NGC_CLI_API_KEY=${NGC_API_KEY}" \
        -e "NGC_CLI_ORG=${RIVA_NGC_ORG}" \
        --name riva-models-download \
        "${RIVA_IMAGE}" &>/dev/null

    # Install NGC CLI inside the container, then download all models
    docker exec riva-models-download bash -c '
        set -e
        cd /usr/local/bin
        wget --no-verbose \
            https://api.ngc.nvidia.com/v2/resources/nvidia/ngc-apps/ngc_cli/versions/3.50.0/files/ngccli_arm64.zip
        unzip -qo ngccli_arm64.zip
        chmod u+x ngc-cli/ngc
        rm -f ngccli_arm64.zip
        mv ngc-cli/* .
        cd -

        rm -rf /tmp/artifacts
        mkdir -p /tmp/artifacts
        cd /tmp/artifacts

        for model in '"${MODEL_ASR}"' '"${MODEL_PNC}"'; do
            echo "[INFO] Downloading: ${model}"
            ngc registry model download-version "${model}"
        done

        mkdir -p /data/prebuilt /data/models
        for f in /tmp/artifacts/*/*.tar.gz; do
            mv "${f}" /data/prebuilt/ 2>/dev/null || true
        done
    '

    docker container stop riva-models-download &>/dev/null

    # Extract the pre-built tarballs into the model repository
    echo "[INFO] Extracting pre-built models into ${RIVA_DATA_DIR}/models..."
    docker rm -f riva-models-extract &>/dev/null || true
    docker run -it -d --rm \
        -v "${RIVA_DATA_DIR}:/data" \
        --name riva-models-extract \
        "${RIVA_IMAGE}" &>/dev/null

    docker exec riva-models-extract bash -c '
        mkdir -p /data/models
        for f in /data/prebuilt/*.tar.gz; do
            echo "[INFO] Extracting: $(basename ${f})"
            tar xf "${f}" -C /data/models/ 2>/dev/null
        done
    '

    docker container stop riva-models-extract &>/dev/null
fi

echo
echo "[INFO] Model initialisation complete. Models stored in: ${RIVA_DATA_DIR}"
echo "[INFO] Run start_riva.sh to launch the inference server."
