#!/usr/bin/env bash
# GamePerf updater
# Usage: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/update.sh | bash
set -euo pipefail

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
if command_exists pip3 2>/dev/null; then
    pip3 install --user "$INSTALL_DIR"
elif command_exists pip 2>/dev/null; then
    pip install --user "$INSTALL_DIR"
else
    echo "[GamePerf] Error: pip not found."
    exit 1
fi

echo ""
echo "========================================="
echo "  GamePerf updated!"
echo "========================================="
echo ""
echo "Run: gameperf"
echo ""
