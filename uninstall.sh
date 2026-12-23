#!/usr/bin/env bash
set -euo pipefail

APP_NAME="rockettui"
PREFIX="${HOME}/.local"
BIN_DIR="${PREFIX}/bin"
APP_DIR="${PREFIX}/share/${APP_NAME}/app"
ICON_FILE="${PREFIX}/share/icons/hicolor/256x256/apps/${APP_NAME}.png"
DESKTOP_FILE="${PREFIX}/share/applications/${APP_NAME}.desktop"
CONFIG_DIR="${HOME}/.config/${APP_NAME}"
LEGACY_CONFIG_DIR="${HOME}/.config/tuilauncher"
DATA_DIR="${HOME}/.local/share/${APP_NAME}"
CACHE_DIR="${HOME}/.cache/${APP_NAME}"

MODE="normal" # normal|full
if [[ "${1:-}" == "--full" || "${1:-}" == "--uninstall-full" ]]; then
  MODE="full"
elif [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  echo "Uso: ./uninstall.sh [--full]"
  exit 0
fi

# load install metadata if present
META_FILE="${APP_DIR}/install_meta.env"
if [[ -f "$META_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$META_FILE"
fi

rm -f "${BIN_PATH:-${BIN_DIR}/${APP_NAME}}" || true
rm -f "${BIN_DIR}/${APP_NAME}" || true
rm -f "${DESKTOP_FILE}" || true
rm -f "${ICON_FILE}" || true
rm -rf "${APP_DIR}" || true
rm -rf "${PREFIX}/share/${APP_NAME}" || true

if [[ "$MODE" == "full" ]]; then
  rm -rf "${CONFIG_DIR}" "${LEGACY_CONFIG_DIR}" "${DATA_DIR}" "${CACHE_DIR}" || true
  echo "RocketTui removido completamente (incluindo config/cache/dados)."
else
  echo "RocketTui removido (config/dados preservados)."
  echo "Use --full para remover também config/cache/dados."
fi
