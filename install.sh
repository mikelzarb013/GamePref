#!/usr/bin/env bash
# GamePerf installer
# Usage: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/install.sh | bash
set -uo pipefail

REPO="https://github.com/mikelzarb013/GamePref.git"
INSTALL_DIR="${GAMEPERF_INSTALL_DIR:-$HOME/.local/share/gameperf}"
BIN_DIR="${GAMEPERF_BIN_DIR:-$HOME/.local/bin}"
DESKTOP_DIR="${GAMEPERF_DESKTOP_DIR:-$HOME/.local/share/applications}"

command_exists() {
    command -v "$1" >/dev/null 2>&1
}

detect_distro() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        echo "$ID"
    else
        echo "unknown"
    fi
}

install_deps_ubuntu() {
    echo "[GamePerf] Installing dependencies (Ubuntu/Debian)..."
    sudo apt-get update
    sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0 libadwaita-1-0 pkg-config python3-pip
}

install_deps_fedora() {
    echo "[GamePerf] Installing dependencies (Fedora)..."
    sudo dnf install -y python3-gobject gtk4 libadwaita pkgconfig python3-pip
}

install_deps_arch() {
    echo "[GamePerf] Installing dependencies (Arch)..."
    sudo pacman -Sy --needed --noconfirm python-gobject gtk4 libadwaita pkgconf python-pip
}

install_deps() {
    local distro
    distro=$(detect_distro)
    case "$distro" in
        ubuntu|debian) install_deps_ubuntu ;;
        fedora) install_deps_fedora ;;
        arch) install_deps_arch ;;
        *) echo "[GamePerf] Warning: unsupported distro '$distro'. You must install GTK4/libadwaita dependencies manually." ;;
    esac
}

clone_or_update() {
    if [ -d "$INSTALL_DIR/.git" ]; then
        echo "[GamePerf] Updating existing installation at $INSTALL_DIR..."
        git -C "$INSTALL_DIR" pull
    else
        echo "[GamePerf] Cloning to $INSTALL_DIR..."
        mkdir -p "$(dirname "$INSTALL_DIR")"
        git clone "$REPO" "$INSTALL_DIR"
    fi
}

install_package() {
    echo "[GamePerf] Installing Python package..."

    # PEP 668: externally-managed-environment. Prefer pipx for user apps.
    if command_exists pipx; then
        echo "[GamePerf] Using pipx to install..."
        pipx install "$INSTALL_DIR"
        return
    fi

    INSTALLED=false
    # PEP 668 systems block --user outright; --break-system-packages is the
    # sanctioned override. Try it first on modern distros (Ubuntu 24.04+,
    # Debian 12+, Fedora, etc.), then fall back to --user for older systems.
    if command_exists pip3; then
        pip3 install --break-system-packages "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
        if [ "$INSTALLED" = false ]; then
            pip3 install --user "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
        fi
    fi

    if [ "$INSTALLED" = false ] && command_exists pip; then
        pip install --break-system-packages "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
        if [ "$INSTALLED" = false ]; then
            pip install --user "$INSTALL_DIR" 2>/dev/null && INSTALLED=true
        fi
    fi

    if [ "$INSTALLED" = false ]; then
        echo "[GamePerf] Error: pip install failed. Try installing pipx or python3-pip."
        exit 1
    fi
}

create_desktop_entry() {
    echo "[GamePerf] Creating desktop entry..."
    mkdir -p "$DESKTOP_DIR"
    cat > "$DESKTOP_DIR/gameperf.desktop" <<EOF
[Desktop Entry]
Name=GamePerf
Comment=Linux Gaming Performance Optimiser
Exec=$BIN_DIR/gameperf
Icon=applications-games
Terminal=false
Type=Application
Categories=Game;Settings;
EOF
}

create_launcher() {
    echo "[GamePerf] Creating launcher..."
    mkdir -p "$BIN_DIR"
    cat > "$BIN_DIR/gameperf" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="\$PYTHONPATH:$INSTALL_DIR"
exec python3 -m gameperf.app "\$@"
EOF
    chmod +x "$BIN_DIR/gameperf"
}

main() {
    echo "========================================="
    echo "  GamePerf Installer"
    echo "========================================="
    echo ""

    install_deps
    clone_or_update
    install_package
    create_launcher
    create_desktop_entry

    echo ""
    echo "========================================="
    echo "  GamePerf installed!"
    echo "========================================="
    echo ""
    echo "Run: gameperf"
    echo "Or:  $BIN_DIR/gameperf"
    echo ""
    echo "Dry-run mode: gameperf --dry-run"
    echo ""
    echo "Installed to: $INSTALL_DIR"
    echo "Launcher:     $BIN_DIR/gameperf"
    echo "Desktop:      $DESKTOP_DIR/gameperf.desktop"
    echo ""
    echo "Uninstall: curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/uninstall.sh | bash"
}

main "$@"
