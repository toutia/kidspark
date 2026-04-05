#!/usr/bin/env bash
# =============================================================================
# start_riva.sh — Start the Riva Speech container (Triton backend + gRPC API)
#
# Run after setup_riva.sh has populated the model repository.
# The container exposes the gRPC endpoint at localhost:50051 which is consumed
# by src/perception/asr/speech_recognizer.py via riva.client.
#
# Usage:
#   bash start_riva.sh
# =============================================================================
set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
# Unified speech image: Riva base + XTTSv2 Triton backend.
# Build with: bash models/tts/setup_tts.sh
RIVA_IMAGE="kidspark-speech:latest"
CONTAINER_NAME="kidspark-speech"
RIVA_DATA_DIR="${HOME}/kidspark_models/asr"
RIVA_API_PORT=50051

# ── Guard: model repository must be populated before starting ─────────────────
if [[ ! -d "${RIVA_DATA_DIR}/models" ]] || [[ -z "$(ls -A "${RIVA_DATA_DIR}/models" 2>/dev/null)" ]]; then
    echo "[ERROR] Model repository not found or empty: ${RIVA_DATA_DIR}/models"
    echo "        Run setup_riva.sh first to download and initialise the ASR models."
    exit 1
fi

# ── Guard: do not start a second instance ─────────────────────────────────────
if docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    echo "[INFO] Container '${CONTAINER_NAME}' is already running."
    exit 0
fi

# ── Remove any stopped container with the same name ───────────────────────────
if docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    echo "[INFO] Removing stopped container '${CONTAINER_NAME}'..."
    docker rm "${CONTAINER_NAME}"
fi

# ── Start container ───────────────────────────────────────────────────────────
# Entrypoint: /opt/riva/bin/start-riva (no .sh)
#   • starts tritonserver reading /data/models, waits until healthy
#   • then starts riva_server --triton_uri=localhost:8001
#   • passes remaining args ($@) to riva_server
# Flags from inference_server/riva_start.sh (tegra path):
#   --ipc=host          shared memory between triton and riva_server
#   --network host      gRPC port exposed directly on the host
#   --ulimit memlock=-1 required by tritonserver for GPU memory locking
#   --device /dev/bus/usb --device /dev/snd  tegra/Jetson USB + audio devices
echo "[INFO] Starting Riva Speech container..."
# The Riva 2.17.0-l4t base image ships cuDNN 8 internally, but the torch
# wheels installed for TTS require cuDNN 9. On Jetson (JetPack 6.1), cuDNN 9
# is installed on the host at /usr/lib/aarch64-linux-gnu/. We mount that
# directory into the container under a separate path and prepend it to
# LD_LIBRARY_PATH so PyTorch can find libcudnn.so.9 without overwriting the
# container's cuDNN 8 (needed by TensorRT / Riva ASR models).

 
docker run -d \
    --init \
    --name "${CONTAINER_NAME}" \
    --runtime=nvidia \
    --ipc=host \
    --network host \
    --ulimit memlock=-1 \
    --ulimit stack=67108864 \
    --device /dev/bus/usb \
    --device /dev/snd \
    -p "${RIVA_API_PORT}:${RIVA_API_PORT}" \
    -p 8000:8000 \
    -p 8001:8001 \
    -p 8002:8002 \
    -v "${RIVA_DATA_DIR}:/data" \
    "${RIVA_IMAGE}" \
    start-riva --riva-uri="0.0.0.0:${RIVA_API_PORT}" \
               --asr_service=true \
               --tts_service=false \
               --nlp_service=false

# ── Wait for gRPC endpoint to become healthy ──────────────────────────────────
# start-riva waits for Triton internally before launching riva_server,
# so we just poll grpc_health_probe until the gRPC API is ready.
echo "[INFO] Waiting for Riva gRPC service on port ${RIVA_API_PORT}..."
for i in $(seq 1 30); do
    if docker exec "${CONTAINER_NAME}" /bin/grpc_health_probe \
            -addr="localhost:${RIVA_API_PORT}" 2>/dev/null; then
        echo "[OK] Riva Speech service is ready at localhost:${RIVA_API_PORT}"
        exit 0
    fi
    echo "  ... not ready yet, retrying in 10s (attempt ${i}/30)"
    sleep 10
done

echo "[ERROR] Riva did not become healthy after 5 minutes."
echo "        Check logs with: docker logs ${CONTAINER_NAME}"
exit 1
