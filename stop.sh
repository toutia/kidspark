#!/usr/bin/env bash
# Kill the KidSpark tmux session and free all ZMQ ports.
tmux kill-session -t kidspark 2>/dev/null && echo "KidSpark session stopped." || echo "No session running."
