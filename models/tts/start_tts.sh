#!/usr/bin/env bash
# =============================================================================
# start_tts.sh — DEPRECATED
#
# XTTSv2 and Riva ASR now share the same container (kidspark-speech).
# The unified start script is:
#
#   bash models/asr/start_riva.sh
#
# That script starts kidspark-speech:latest which serves:
#   • Riva ASR    gRPC  localhost:50051
#   • XTTSv2      gRPC  localhost:8001  (Triton Python backend)
#   • Triton HTTP        localhost:8000  (health / metrics)
#
# setup_tts.sh injects the XTTS model into ~/kidspark_models/asr/models/xtts/
# so that the same tritonserver instance loads both ASR and TTS models.
# =============================================================================
echo "[INFO] start_tts.sh is deprecated."
echo "       The unified speech container (ASR + TTS) is started with:"
echo ""
echo "         bash models/asr/start_riva.sh"
echo ""
echo "       Run setup_tts.sh first if you have not built the image yet:"
echo ""
echo "         bash models/tts/setup_tts.sh"
echo ""
exit 0
set -euo pipefail
