#!/usr/bin/env bash
set -euo pipefail

APP_NAME="rockettui"
PKG_NAME="tuilauncher_app"
PREFIX="${HOME}/.local"
BIN_DIR="${PREFIX}/bin"
APP_DIR="${PREFIX}/share/${APP_NAME}/app"
ICON_DIR="${PREFIX}/share/icons/hicolor/256x256/apps"
DESKTOP_DIR="${PREFIX}/share/applications"
DESKTOP_FILE="${DESKTOP_DIR}/${APP_NAME}.desktop"
ICON_FILE="${ICON_DIR}/${APP_NAME}.png"
CONFIG_DIR="${HOME}/.config/${APP_NAME}"
LEGACY_CONFIG_DIR="${HOME}/.config/tuilauncher"
DATA_DIR="${HOME}/.local/share/${APP_NAME}"
CACHE_DIR="${HOME}/.cache/${APP_NAME}"

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WANT_DESKTOP=0

usage() {
  cat <<'EOF'
Uso: ./install.sh [--desktop]

  --desktop   Cria atalho no menu de aplicativos (com ícone)
  -h, --help  Mostra esta ajuda
EOF
}

for arg in "$@"; do
  case "$arg" in
    --desktop) WANT_DESKTOP=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opção desconhecida: $arg" >&2; usage; exit 1 ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "Erro: python3 não encontrado." >&2
  exit 1
fi

mkdir -p "$BIN_DIR" "$APP_DIR" "$ICON_DIR" "$DESKTOP_DIR"

# copia app
rm -rf "$APP_DIR/$PKG_NAME" "$APP_DIR/tools" "$APP_DIR/assets"
cp -r "$SRC_DIR/$PKG_NAME" "$APP_DIR/"
cp -r "$SRC_DIR/tools" "$APP_DIR/"
cp -r "$SRC_DIR/assets" "$APP_DIR/"
cp "$SRC_DIR/games.json" "$APP_DIR/" 2>/dev/null || true

# launcher wrapper
cat > "${APP_DIR}/rockettui_launcher.py" <<'PY'
#!/usr/bin/env python3
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from tuilauncher_app.main import main
raise SystemExit(main())
PY
chmod +x "${APP_DIR}/rockettui_launcher.py"

cat > "${BIN_DIR}/${APP_NAME}" <<LAUNCH
#!/usr/bin/env bash
exec python3 "${APP_DIR}/rockettui_launcher.py" "\$@"
LAUNCH
chmod +x "${BIN_DIR}/${APP_NAME}"

# icon
cp "$SRC_DIR/assets/rockettui-icon.png" "$ICON_FILE"

# metadata for uninstall
cat > "${APP_DIR}/install_meta.env" <<META
APP_NAME=${APP_NAME}
BIN_PATH=${BIN_DIR}/${APP_NAME}
APP_DIR=${APP_DIR}
ICON_FILE=${ICON_FILE}
DESKTOP_FILE=${DESKTOP_FILE}
CONFIG_DIR=${CONFIG_DIR}
LEGACY_CONFIG_DIR=${LEGACY_CONFIG_DIR}
DATA_DIR=${DATA_DIR}
CACHE_DIR=${CACHE_DIR}
META

if [ "$WANT_DESKTOP" -eq 1 ]; then
  cat > "$DESKTOP_FILE" <<DESK
[Desktop Entry]
Type=Application
Name=RocketTui
Comment=Launcher de jogos em pixel art para terminal
Exec=${BIN_DIR}/${APP_NAME}
Icon=${ICON_FILE}
Terminal=true
Categories=Game;Utility;
Keywords=games;launcher;tui;steam;pixelart;
StartupNotify=false
DESK
  chmod +x "$DESKTOP_FILE" 2>/dev/null || true
  echo "Atalho desktop instalado: $DESKTOP_FILE"
fi

echo "RocketTui instalado com sucesso."
echo "Comando: ${APP_NAME}"
echo "Binário: ${BIN_DIR}/${APP_NAME}"
echo
if ! echo ":$PATH:" | grep -q ":${BIN_DIR}:"; then
  echo "Aviso: ${BIN_DIR} não está no PATH."
  echo "Adicione ao seu shell: export PATH=\"\$HOME/.local/bin:\$PATH\""
fi
