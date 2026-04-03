#!/usr/bin/env bash
# =============================================================================
# install_service.sh — Register and enable the KidSpark ASR systemd service
#
# Usage (run once as a user with sudo rights):
#   bash install_service.sh
# =============================================================================
set -euo pipefail

SERVICE_FILE="$(dirname "$0")/asr.service"
SERVICE_NAME="asr.service"

# Copy service file to the systemd user/system directory
sudo cp "${SERVICE_FILE}" /etc/systemd/system/${SERVICE_NAME}

# Reload systemd to pick up the new unit
sudo systemctl daemon-reload

# Enable so it starts automatically at boot
sudo systemctl enable ${SERVICE_NAME}

# Start immediately
sudo systemctl start ${SERVICE_NAME}

# Show current status
sudo systemctl status ${SERVICE_NAME}

echo ""
echo "To follow live logs:"
echo "  journalctl -u ${SERVICE_NAME} -f"
