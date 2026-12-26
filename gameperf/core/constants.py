"""Constants, paths, and validated settings for GamePerf."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Final

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
APP_NAME: Final[str] = "gameperf"
CONFIG_DIR: Final[str] = os.path.join(
    os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), APP_NAME
)
DATA_DIR: Final[str] = os.path.join(
    os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), APP_NAME
)
LOG_DIR: Final[str] = os.path.join(
    os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), APP_NAME, "logs"
)
PRESETS_DIR: Final[str] = os.path.join(DATA_DIR, "presets")
KERNEL_DIR: Final[str] = os.path.join(DATA_DIR, "kernels")
BENCHMARK_DIR: Final[str] = os.path.join(DATA_DIR, "benchmarks")
BACKUP_DIR: Final[str] = os.path.join(DATA_DIR, "backups")
LOG_FILE: Final[str] = os.path.join(LOG_DIR, "gameperf.log")

# Default paths for external tools
GAMEMODE_INI_SYSTEM: Final[str] = "/etc/gamemode.ini"
GAMEMODE_INI_USER: Final[str] = os.path.join(
    os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "gamemode.ini"
)

# ---------------------------------------------------------------------------
# Validated tweak settings (no raw commands in presets)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TweakSetting:
    """A single validated, reversible tweak setting."""
    id: str
    name: str
    description: str
    category: str  # cpu, gamemode, gpu, sysctl, steam, compositor
    # The command to apply (previewed before execution)
    apply_cmd: str
    # The command to undo/restore
    restore_cmd: str
    # Whether this requires root privileges
    requires_root: bool = False
    # Temporary by default (reverted on session end / restore-all)
    temporary: bool = True
    # Human-readable risk note
    risk: str = "Low"
    # Evidence source
    source: str = ""


# CPU governor tweaks
CPU_GOVERNOR_PERFORMANCE = TweakSetting(
    id="cpu_governor_performance",
    name="CPU Governor: Performance",
    description="Sets CPU frequency governor to performance for maximum FPS.",
    category="cpu",
    apply_cmd="cpupower frequency-set -g performance",
    restore_cmd="cpupower frequency-set -g powersave",
    requires_root=True,
    temporary=True,
    risk="Higher power draw, heat, and fan noise on laptops.",
    source="GameMode README (Feral Interactive) - CPU governor optimisation",
)

CPU_PROFILE_PERFORMANCE = TweakSetting(
    id="cpu_profile_performance",
    name="Power Profile: Performance",
    description="Sets system power profile to performance via power-profiles-daemon.",
    category="cpu",
    apply_cmd="powerprofilesctl set performance",
    restore_cmd="powerprofilesctl set balanced",
    requires_root=True,
    temporary=True,
    risk="Higher power draw and heat.",
    source="power-profiles-daemon documentation",
)

# GameMode tweaks
GAMEMODE_ENABLE = TweakSetting(
    id="gamemode_enable",
    name="GameMode: Enable Daemon",
    description="Starts the gamemoded daemon so games can request optimisations.",
    category="gamemode",
    apply_cmd="systemctl --user start gamemoded.service",
    restore_cmd="systemctl --user stop gamemoded.service",
    requires_root=False,
    temporary=True,
    risk="None - temporary, reversible daemon start.",
    source="GameMode README / Arch Wiki GameMode",
)

GAMEMODE_GPU_AMD = TweakSetting(
    id="gamemode_gpu_amd",
    name="GameMode: AMD GPU Performance Mode",
    description="Forces AMD GPU into high performance power level via GameMode.",
    category="gpu",
    apply_cmd="gamemoderun --gpu amd_performance_level=high true 2>/dev/null || true",
    restore_cmd="true",
    requires_root=False,
    temporary=True,
    risk="Higher GPU power draw, heat, fan noise.",
    source="GameMode README - amd_performance_level=high",
)

GAMEMODE_GPU_NVIDIA = TweakSetting(
    id="gamemode_gpu_nvidia",
    name="GameMode: NVIDIA GPU Max Performance",
    description="Sets NVIDIA PowerMizer to 'Prefer Maximum Performance' via GameMode.",
    category="gpu",
    apply_cmd="gamemoderun --gpu nv_powermizer_mode=1 true 2>/dev/null || true",
    restore_cmd="true",
    requires_root=False,
    temporary=True,
    risk="Higher GPU power draw, heat. Requires coolbits enabled in nvidia-settings.",
    source="GameMode README - nv_powermizer_mode=1",
)

GAMEMODE_OVERCLOCK_REJECTED = TweakSetting(
    id="gamemode_gpu_overclock",
    name="GameMode: GPU Overclocking",
    description="REJECTED - overclocking is not permitted by safety policy.",
    category="gpu",
    apply_cmd="",
    restore_cmd="",
    requires_root=True,
    temporary=False,
    risk="Hardware damage risk - not permitted.",
    source="Safety policy: no overclocking",
)

# Sysctl tweaks
SYSCTL_MAX_MAP_COUNT = TweakSetting(
    id="sysctl_max_map_count",
    name="vm.max_map_count: 262144",
    description="Increases max memory map count for Proton/Wine games.",
    category="sysctl",
    apply_cmd="sysctl -w vm.max_map_count=262144",
    restore_cmd="sysctl -w vm.max_map_count=65530",
    requires_root=True,
    temporary=True,
    risk="System-wide kernel parameter change; safe default is 65530.",
    source="Proton/Wine community documentation",
)

SYSCTL_SWAPPINESS = TweakSetting(
    id="sysctl_swappiness",
    name="vm.swappiness: 10",
    description="Reduces swap tendency to keep game data in RAM.",
    category="sysctl",
    apply_cmd="sysctl -w vm.swappiness=10",
    restore_cmd="sysctl -w vm.swappiness=60",
    requires_root=True,
    temporary=True,
    risk="Low memory systems may OOM if swappiness too low.",
    source="Linux kernel documentation (sysctl vm.swappiness)",
)

# ---------------------------------------------------------------------------
# Kernel candidates
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KernelCandidate:
    id: str
    name: str
    description: str
    expected_benefit: str
    supported_distros: str
    supported_cpus: str
    maintenance: str
    rating_desktop: str  # Good / Mixed / Not recommended / Unknown
    rating_laptop: str
    rating_mini_pc: str
    reasons: str
    package_arch: str | None = None
    package_ubuntu: str | None = None
    package_fedora: str | None = None


KERNEL_CANDIDATES: dict[str, KernelCandidate] = {
    "linux-zen": KernelCandidate(
        id="linux-zen",
        name="linux-zen",
        description="Zen Kernel trades throughput and power usage for responsiveness. "
                    "Good choice for desktops, laptops, and workstations, not servers.",
        expected_benefit="Lower latency under load, smoother frame times, better desktop responsiveness.",
        supported_distros="Arch (official), Ubuntu/Fedora via third-party repos",
        supported_cpus="x86_64 (generic)",
        maintenance="Actively maintained (heftig, damentz)",
        rating_desktop="Good",
        rating_laptop="Mixed",
        rating_mini_pc="Good",
        reasons=(
            "Desktop: designed for responsiveness - Good. "
            "Laptop: 'somewhat worse battery life' than stock; heat/fan noise may increase - Mixed. "
            "Sleep/resume and Wi-Fi unaffected by kernel choice. "
            "Mini PC: responsiveness tuning suits small form factors - Good."
        ),
        package_arch="linux-zen",
    ),
    "liquorix": KernelCandidate(
        id="liquorix",
        name="Liquorix",
        description="A distribution of Zen Kernel with an alternative configuration, "
                    "trading power consumption for higher performance.",
        expected_benefit="Low latency, favoured for desktop/multimedia/gaming workloads.",
        supported_distros="Debian (primary), Arch via AUR (linux-lqx)",
        supported_cpus="x86_64",
        maintenance="Actively maintained",
        rating_desktop="Good",
        rating_laptop="Mixed",
        rating_mini_pc="Mixed",
        reasons=(
            "Desktop: designed for desktop/gaming - Good. "
            "Laptop: trades power for performance; battery impact - Mixed. "
            "Mini PC: may run hot in limited cooling - Mixed."
        ),
        package_arch="linux-lqx",
    ),
    "xanmod": KernelCandidate(
        id="xanmod",
        name="XanMod",
        description="Desktop and gaming tuning with several variants (stable, LTS, RT, BORE). "
                    "Uses BFQ I/O scheduler, TCP BBRv3, x86_64 advanced instruction support.",
        expected_benefit="Responsive desktop, gaming-focused tuning, multiple variants.",
        supported_distros="Ubuntu/Debian (own repo), Arch via AUR",
        supported_cpus="x86_64-v2/v3/v4 variants",
        maintenance="Actively maintained",
        rating_desktop="Good",
        rating_laptop="Mixed",
        rating_mini_pc="Good",
        reasons=(
            "Desktop: multiple variants for different needs - Good. "
            "Laptop: performance variants may impact battery/heat - Mixed. "
            "Mini PC: x86_64-v3/v4 builds match modern CPUs - Good."
        ),
        package_arch="linux-xanmod",
    ),
    "cachyos": KernelCandidate(
        id="cachyos",
        name="CachyOS (linux-cachyos)",
        description="Performance-focused kernel with SCHED-EXT + BORE schedulers and "
                    "CPU-optimised builds (x86-64-v3/v4, Zen4).",
        expected_benefit="Smoother frame times via tuned schedulers, CPU-specific optimisations.",
        supported_distros="CachyOS natively, Arch via AUR (linux-cachyos)",
        supported_cpus="x86_64-v3/v4, Zen4",
        maintenance="Actively maintained (CachyOS team)",
        rating_desktop="Good",
        rating_laptop="Unknown",
        rating_mini_pc="Good",
        reasons=(
            "Desktop: performance-focused schedulers - Good. "
            "Laptop: limited public data on battery/thermal impact - Unknown. "
            "Mini PC: CPU-optimised builds help integrated graphics - Good."
        ),
        package_arch="linux-cachyos",
    ),
}

# ---------------------------------------------------------------------------
# Preset definitions (validated settings only - no raw commands)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str
    device_type: str  # laptop, mini_pc, desktop, any
    power_source: str  # ac, battery, any
    # List of tweak setting IDs to apply
    tweaks: list[str]
    # Whether a kernel switch is part of this preset (None = no kernel)
    kernel: str | None = None
    # FPS cap (None = no cap)
    fps_cap: int | None = None
    # Upscaling (None = none, "fsr", "nis", "sgsr", "integer")
    upscaling: str | None = None


BUILT_IN_PRESETS: dict[str, Preset] = {
    "laptop_performance": Preset(
        id="laptop_performance",
        name="Laptop Performance",
        description="Plugged in - best FPS while monitoring temperatures.",
        device_type="laptop",
        power_source="ac",
        tweaks=[
            "cpu_governor_performance",
            "gamemode_enable",
            "gamemode_gpu_amd",
            "gamemode_gpu_nvidia",
            "sysctl_max_map_count",
        ],
        kernel=None,
        fps_cap=None,
        upscaling=None,
    ),
    "laptop_battery": Preset(
        id="laptop_battery",
        name="Laptop Battery",
        description="FPS cap and power saving for battery operation.",
        device_type="laptop",
        power_source="battery",
        tweaks=[
            "cpu_profile_performance",  # balanced via restore to powersave
            "gamemode_enable",
        ],
        kernel=None,
        fps_cap=30,
        upscaling="fsr",
    ),
    "mini_pc": Preset(
        id="mini_pc",
        name="Mini PC",
        description="Suited to integrated graphics and limited cooling, "
                    "with upscaling and FPS cap options.",
        device_type="mini_pc",
        power_source="ac",
        tweaks=[
            "cpu_governor_performance",
            "gamemode_enable",
            "sysctl_max_map_count",
        ],
        kernel=None,
        fps_cap=60,
        upscaling="fsr",
    ),
}

# ---------------------------------------------------------------------------
# Per-game assignment
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GameAssignment:
    game_id: str
    game_name: str
    preset_id: str | None
    launch_options: str  # Steam launch options string
    env_vars: dict[str, str]


# ---------------------------------------------------------------------------
# Registry of all tweak settings (imported by engine and presets)
# ---------------------------------------------------------------------------
ALL_TWEAKS: dict[str, TweakSetting] = {
    t.id: t for t in (
        CPU_GOVERNOR_PERFORMANCE,
        CPU_PROFILE_PERFORMANCE,
        GAMEMODE_ENABLE,
        GAMEMODE_GPU_AMD,
        GAMEMODE_GPU_NVIDIA,
        SYSCTL_MAX_MAP_COUNT,
        SYSCTL_SWAPPINESS,
    )
}
