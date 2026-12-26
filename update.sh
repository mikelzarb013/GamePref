#!/usr/bin/env bash
# GamePerf updater
# Usage: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/update.sh | bash
set -uo pipefail

INSTALL_DIR="${GAMEPERF_INSTALL_DIR:-$HOME/.local/share/gameperf}"
BIN_DIR="${GAMEPERF_BIN_DIR:-$HOME/.local/bin}"

echo "========================================="
echo "  GamePerf Updater"
echo "========================================="
echo ""

if [ ! -d "$INSTALL_DIR/.git" ]; then
    echo "[GamePerf] Error: GamePerf not installed at $INSTALL_DIR"
    echo "Install: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/install.sh | bash"
    exit 1
fi

echo "[GamePerf] Updating at $INSTALL_DIR..."
git -C "$INSTALL_DIR" pull

echo "[GamePerf] Reinstalling Python package..."

# PEP 668: externally-managed-environment
INSTALLED=false
if command -v pipx >/dev/null 2>&1; then
    pipx install --force "$INSTALL_DIR" && INSTALLED=true
elif command -v pip3 >/dev/null 2>&1; then
    pip3 install --break-system-packages "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
    if [ "$INSTALLED" = false ]; then
        pip3 install --user "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
    fi
elif command -v pip >/dev/null 2>&1; then
    pip install --break-system-packages "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
    if [ "$INSTALLED" = false ]; then
        pip install --user "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
    fi
fi

if [ "$INSTALLED" = false ]; then
    echo "[GamePerf] Error: pip install failed."
    exit 1
fi

echo ""
echo "========================================="
echo "  GamePerf updated!"
echo "========================================="
echo ""
echo "Run: gameperf"
echo ""
