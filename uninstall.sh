#!/usr/bin/env bash
# GamePerf uninstaller
# Usage: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/uninstall.sh | bash
set -euo pipefail

INSTALL_DIR="${GAMEPERF_INSTALL_DIR:-$HOME/.local/share/gameperf}"
BIN_DIR="${GAMEPERF_BIN_DIR:-$HOME/.local/bin}"
DESKTOP_DIR="${GAMEPERF_DESKTOP_DIR:-$HOME/.local/share/applications}"

echo "========================================="
echo "  GamePerf Uninstaller"
echo "========================================="
echo ""

# Remove launcher
if [ -f "$BIN_DIR/gameperf" ]; then
    echo "[GamePerf] Removing launcher: $BIN_DIR/gameperf"
    rm -f "$BIN_DIR/gameperf"
fi

# Remove desktop entry
if [ -f "$DESKTOP_DIR/gameperf.desktop" ]; then
    echo "[GamePerf] Removing desktop entry: $DESKTOP_DIR/gameperf.desktop"
    rm -f "$DESKTOP_DIR/gameperf.desktop"
fi

# Remove installation directory
if [ -d "$INSTALL_DIR" ]; then
    echo "[GamePerf] Removing installation: $INSTALL_DIR"
    rm -rf "$INSTALL_DIR"
fi

# Uninstall Python package
echo "[GamePerf] Uninstalling Python package..."
if command_exists pip3 2>/dev/null; then
    pip3 uninstall -y gameperf 2>/dev/null || true
elif command_exists pip 2>/dev/null; then
    pip uninstall -y gameperf 2>/dev/null || true
fi

echo ""
echo "========================================="
echo "  GamePerf uninstalled!"
echo "========================================="
echo ""
echo "Your data (logs, presets, backups) was NOT removed."
echo "To remove everything, also delete:"
echo "  ~/.cache/gameperf"
echo "  ~/.local/share/gameperf"
