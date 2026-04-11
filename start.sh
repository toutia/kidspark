#!/usr/bin/env bash
# =============================================================================
# start.sh — Launch the full KidSpark pipeline in a tmux session
#
# Usage:
#   bash start.sh [--child-id <id>] [--model <path>]
#
# Defaults:
#   --child-id  yaacoub
#   --model     ~/kidspark_models/llm/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf
#
# Controls:
#   Ctrl+b arrow    — move between panes
#   Ctrl+b d        — detach (session keeps running)
#   tmux attach -t kidspark  — come back
#   bash stop.sh    — kill everything
# =============================================================================
set -euo pipefail

SESSION="kidspark"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${REPO}/tts_venv"
ACTIVATE="source ${VENV}/bin/activate"

# ── Parse optional arguments ──────────────────────────────────────────────────
CHILD_ID="yaacoub"
MODEL="${HOME}/kidspark_models/llm/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --child-id) CHILD_ID="$2"; shift 2 ;;
        --model)    MODEL="$2";    shift 2 ;;
        *) echo "Unknown argument: $1"; exit 1 ;;
    esac
done

# ── Kill any existing session ─────────────────────────────────────────────────
tmux kill-session -t "${SESSION}" 2>/dev/null || true

# ── Create new detached session ───────────────────────────────────────────────
tmux new-session -d -s "${SESSION}" -x 220 -y 50

# ── Build exact layout ────────────────────────────────────────────────────────
#
#  ┌──────────────────────┬──────────────────────┐
#  │  1. gstreamer_player │  2. tts_service      │  pane 0  pane 3
#  ├──────────────────────┼──────────────────────┤
#  │  3. gstreamer (ASR)  │  4. orchestrator     │  pane 2  pane 4
#  ├──────────────────────┴──────────────────────┤
#  │  5. speech_recognizer (full width)          │  pane 1
#  └─────────────────────────────────────────────┘
#
# Split strategy:
#   Step 1 — split full window bottom 25%  → pane 0 (top 75%) | pane 1 (bottom 25%)
#   Step 2 — split pane 0 vertically 50/50 → pane 0 (top row) | pane 2 (mid row)
#   Step 3 — split pane 0 horizontally     → pane 0 (top-left) | pane 3 (top-right)
#   Step 4 — split pane 2 horizontally     → pane 2 (mid-left)  | pane 4 (mid-right)

# Step 1: carve out full-width bottom pane (speech_recognizer)
tmux split-window -t "${SESSION}:0.0" -v -p 25

# Step 2: split the top area into top-row and mid-row
tmux select-pane -t "${SESSION}:0.0"
tmux split-window -t "${SESSION}:0.0" -v -p 50

# Step 3: split top-row left/right
tmux select-pane -t "${SESSION}:0.0"
tmux split-window -t "${SESSION}:0.0" -h -p 50

# Step 4: split mid-row left/right
tmux select-pane -t "${SESSION}:0.2"
tmux split-window -t "${SESSION}:0.2" -h -p 50

# ── Send commands to each pane (in start order) ───────────────────────────────

# Pane 0 — top-left: gstreamer_player  (binds 5559, first)
tmux send-keys -t "${SESSION}:0.0" \
    "cd ${REPO} && ${ACTIVATE} && echo '[1] GStreamer Player' && python src/generation/gstreamer_player.py" \
    Enter

# Pane 3 — top-right: tts_service  (binds 5558, connects 5559)
tmux send-keys -t "${SESSION}:0.3" \
    "cd ${REPO} && ${ACTIVATE} && echo '[2] TTS Service' && sleep 1 && python src/generation/tts_service.py" \
    Enter

# Pane 2 — mid-left: gstreamer ASR capture  (binds 5555)
tmux send-keys -t "${SESSION}:0.2" \
    "cd ${REPO} && ${ACTIVATE} && echo '[3] GStreamer ASR' && sleep 1 && python src/perception/asr/gstreamer.py" \
    Enter

# Pane 4 — mid-right: orchestrator  (binds 5556, connects 5558)
tmux send-keys -t "${SESSION}:0.4" \
    "cd ${REPO} && ${ACTIVATE} && echo '[4] Orchestrator' && sleep 2 && python -m src.core.orchestrator --child-id ${CHILD_ID} --model ${MODEL}" \
    Enter

# Pane 1 — bottom full-width: speech_recognizer  (connects 5555 & 5556, last)
tmux send-keys -t "${SESSION}:0.1" \
    "cd ${REPO} && ${ACTIVATE} && echo '[5] Speech Recognizer' && sleep 3 && python src/perception/asr/speech_recognizer.py" \
    Enter

# Focus orchestrator by default
tmux select-pane -t "${SESSION}:0.4"

# ── Attach ────────────────────────────────────────────────────────────────────
echo "Starting KidSpark session (child=${CHILD_ID}) ..."
tmux attach -t "${SESSION}"
