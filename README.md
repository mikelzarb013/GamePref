# GamePerf - Linux Gaming Performance Optimiser

A Linux desktop app (Python 3 + GTK4/libadwaita) that improves gaming performance
through safe, reversible tweaks. Supports Ubuntu, Fedora, and Arch.

## Quick Install

```bash
# Install
curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/install.sh | bash

# Update
curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/update.sh | bash

# Uninstall
curl -fsSL https://raw.githubusercontent.com/mikelzarb013/GamePref/main/uninstall.sh | bash
```

Run with: `gameperf`  
Dry-run mode: `gameperf --dry-run`

## Features

### Detection
- Distro, device type (laptop/mini PC/desktop), CPU, GPU, driver, RAM, kernel
- Desktop environment, X11/Wayland session, battery/AC power source
- Shows only what applies to your hardware

### Tweaks (all safe & reversible)
- CPU governor & power profile (via GameMode / power-profiles-daemon)
- GameMode daemon integration (`gamemoderun`)
- GPU performance mode (AMD `amd_performance_level=high`, NVIDIA PowerMizer)
- `vm.max_map_count` (262144 for Proton/Wine) and `vm.swappiness` (10)
- Per-game Steam launch options & environment variables
- MangoHud benchmarks (before/after average FPS & 1% lows)
- Gamescope upscaling/FPS cap options (preset-driven)

**Rejected:** GPU overclocking, voltage changes, security mitigation disabling,
compositor pausing (placebo/risky).

### Presets
- **Laptop Performance** (plugged in, best FPS, temperature monitoring)
- **Laptop Battery** (FPS cap + power saving)
- **Mini PC** (integrated graphics, limited cooling, upscaling + FPS cap)
- **Custom**: create, name, duplicate, edit, delete, import, export
- Assign one preset per game
- Recommended preset shown for your device — never applied without asking
- Imported presets contain only known, validated settings (never raw commands)

### Custom Kernel (optional, OFF by default)
- Info cards for linux-zen, Liquorix, XanMod, CachyOS
- Pre-install checks: disk space, Secure Boot, DKMS GPU driver
- Stock kernel kept as bootable fallback
- Reboot required, never automatic
- Toggle off returns to stock kernel; uninstall is a separate confirmed action
- Presets never install or switch kernels automatically

### Safety
- Every tweak previewed before execution (command shown)
- Tweaks temporary by default; original values backed up
- "Restore all" button
- UI runs as normal user; polkit (pkexec) only for privileged actions
- All changes logged
- Dry-run mode (`--dry-run`) previews commands without executing

## Installation

The recommended install is via curl (see Quick Install above). For manual source install:

```bash
git clone https://github.com/mikelzarb013/GamePref.git
cd GamePref
pip install -e .
gameperf
```

## Dry-run mode

Preview all commands without executing:

```bash
gameperf --dry-run
```

## Research Basis

All tweaks and kernel recommendations are based on official documentation:
- GameMode: https://github.com/FeralInteractive/gamemode (README)
- Gamescope: https://github.com/Plagman/gamescope (README)
- Arch Wiki: GameMode, Kernel, linux-zen
- Zen Kernel Wiki: https://github.com/zen-kernel/zen-kernel/wiki
- CachyOS: https://cachyos.org/, https://github.com/cachyos/kernel

Note: MangoHud official README was not directly fetchable; claims are based on
its established role as the standard Linux gaming overlay.

## Safety Policy

- No overclocking, voltage changes, or disabling security mitigations
- All changes are logged to `~/.cache/gameperf/logs/gameperf.log`
- Original values backed up before changes; "Restore all" available
- Kernel switching requires explicit reboot confirmation
