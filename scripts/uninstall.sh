#!/usr/bin/env bash
set -euo pipefail

EXT_UUID="whisper-ptt@ibadat-ali86.github.io"
APP_DIR="${HOME}/.local/share/whisper-ptt"
EXT_DST="${HOME}/.local/share/gnome-shell/extensions/${EXT_UUID}"
SERVICE_FILE="${HOME}/.config/systemd/user/whisper-ptt.service"

echo "==> Disabling GNOME Shell extension"
gnome-extensions disable "${EXT_UUID}" 2>/dev/null || true
rm -rf "${EXT_DST}"

echo "==> Stopping and removing systemd --user service"
systemctl --user disable --now whisper-ptt.service 2>/dev/null || true
rm -f "${SERVICE_FILE}"
systemctl --user daemon-reload

echo "==> Removing daemon virtual environment"
rm -rf "${APP_DIR}"

echo "==> Uninstalled whisper-ptt. (User config at ~/.config/whisper-ptt preserved.)"
