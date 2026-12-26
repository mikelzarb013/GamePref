"""System detection: distro, device type, CPU, GPU, driver, RAM, kernel, desktop,
X11/Wayland, power source."""

from __future__ import annotations

import os
import platform
import subprocess
from dataclasses import dataclass, field
from typing import Optional

from gameperf.utils.logger import log_info, log_warning


def _run(cmd: list[str]) -> str:
    """Run a command and return stripped stdout, or empty string on failure."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def _read_file(path: str) -> str:
    """Read a file and return stripped contents, or empty string on failure."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except (OSError, IOError):
        return ""


@dataclass
class SystemInfo:
    """Detected system characteristics."""

    distro: str = "Unknown"
    distro_version: str = "Unknown"
    device_type: str = "desktop"  # laptop, mini_pc, desktop
    cpu_model: str = "Unknown"
    cpu_cores: int = 0
    gpu_model: str = "Unknown"
    gpu_driver: str = "Unknown"  # amdgpu, nvidia, intel, i915, nouveau, etc.
    gpu_vendor: str = "Unknown"  # AMD, NVIDIA, Intel
    ram_gb: float = 0.0
    kernel: str = "Unknown"
    kernel_version: str = "Unknown"
    desktop: str = "Unknown"  # GNOME, KDE, Sway, etc.
    session_type: str = "Unknown"  # X11, Wayland
    power_source: str = "unknown"  # ac, battery, unknown
    is_laptop: bool = False


def detect_distro() -> tuple[str, str]:
    """Detect distribution name and version."""
    # Try /etc/os-release first
    os_release = _read_file("/etc/os-release")
    name = "Unknown"
    version = "Unknown"
    if os_release:
        for line in os_release.splitlines():
            if line.startswith("PRETTY_NAME="):
                name = line.split("=", 1)[1].strip('"')
            elif line.startswith("VERSION_ID="):
                version = line.split("=", 1)[1].strip('"')
    if name == "Unknown":
        name = platform.system() or "Unknown"
    return name, version


def detect_device_type() -> str:
    """Detect laptop / mini PC / desktop."""
    # Check for laptop indicators
    indicators = [
        "/sys/class/dmi/id/chassis_type",
        "/sys/class/dmi/id/laptop_type",
        "/sys/class/power_supply/BAT0/uevent",
        "/sys/class/power_supply/BAT1/uevent",
    ]
    for path in indicators:
        if os.path.exists(path):
            return "laptop"

    # Check chassis type
    chassis = _read_file("/sys/class/dmi/id/chassis_type")
    if chassis:
        try:
            ct = int(chassis)
            # Chassis types 8-10 are portable/laptop, 14 is laptop
            if ct in (8, 9, 10, 14):
                return "laptop"
        except ValueError:
            pass

    # Check product name for mini PC indicators
    product = _read_file("/sys/class/dmi/id/product_name").lower()
    board = _read_file("/sys/class/dmi/id/board_name").lower()
    mini_keywords = ["nuc", "mini", "mini-stick", "brix", "gigabyte brix",
                     "intel nuc", "asus mini", "ztec", "beelink"]
    for kw in mini_keywords:
        if kw in product or kw in board:
            return "mini_pc"

    return "desktop"


def detect_cpu() -> tuple[str, int]:
    """Detect CPU model and core count."""
    model = "Unknown"
    cores = 0
    cpuinfo = _read_file("/proc/cpuinfo")
    if cpuinfo:
        for line in cpuinfo.splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
        # Count unique processors
        proc_ids = set()
        for line in cpuinfo.splitlines():
            if line.startswith("processor"):
                try:
                    proc_ids.add(int(line.split(":", 1)[1].strip()))
                except ValueError:
                    pass
        cores = len(proc_ids)
    if model == "Unknown":
        model = platform.processor() or "Unknown"
    return model, cores


def detect_gpu() -> tuple[str, str, str]:
    """Detect GPU model, driver, and vendor."""
    model = "Unknown"
    driver = "Unknown"
    vendor = "Unknown"

    # Try lspci
    lspci = _run(["lspci", "-nn"])
    for line in lspci.splitlines():
        if "VGA" in line or "3D controller" in line:
            # Extract model
            if ":" in line:
                model = line.split(":", 1)[1].strip()
            # Detect vendor
            lower = line.lower()
            if "nvidia" in lower:
                vendor = "NVIDIA"
            elif "amd" in lower or "ati" in lower or "radeon" in lower:
                vendor = "AMD"
            elif "intel" in lower:
                vendor = "Intel"
            break

    # Detect driver
    # Check loaded kernel modules
    modules = _run(["lsmod"])
    for mod in ("nvidia", "amdgpu", "i915", "nouveau", "radeon"):
        if mod in modules:
            driver = mod
            if vendor == "Unknown":
                if mod == "nvidia":
                    vendor = "NVIDIA"
                elif mod in ("amdgpu", "radeon"):
                    vendor = "AMD"
                elif mod in ("i915",):
                    vendor = "Intel"
            break

    # Fallback: check /sys/class/drm
    if driver == "Unknown" and os.path.exists("/sys/class/drm"):
        for entry in sorted(os.listdir("/sys/class/drm")):
            if entry.startswith("card"):
                device_path = f"/sys/class/drm/{entry}/device"
                if os.path.isdir(device_path):
                    driver_file = os.path.join(device_path, "driver")
                    if os.path.islink(driver_file):
                        driver = os.path.basename(os.readlink(driver_file))
                        break

    return model, driver, vendor


def detect_ram() -> float:
    """Detect total RAM in GB."""
    meminfo = _read_file("/proc/meminfo")
    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            try:
                kb = int(line.split(":")[1].strip().split()[0])
                return round(kb / 1024 / 1024, 1)
            except (ValueError, IndexError):
                return 0.0
    return 0.0


def detect_kernel() -> tuple[str, str]:
    """Detect kernel name and version."""
    name = _run(["uname", "-s"]) or "Linux"
    version = _run(["uname", "-r"]) or "Unknown"
    return name, version


def detect_desktop_and_session() -> tuple[str, str]:
    """Detect desktop environment and session type (X11/Wayland)."""
    desktop = "Unknown"
    session = os.environ.get("XDG_SESSION_TYPE", "Unknown")

    # Desktop from XDG_CURRENT_DESKTOP
    xdg_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    if xdg_desktop:
        desktop = xdg_desktop
    elif os.environ.get("DESKTOP_SESSION"):
        desktop = os.environ.get("DESKTOP_SESSION", "Unknown")

    return desktop, session


def detect_power_source() -> str:
    """Detect AC or battery power."""
    # Check all power supplies
    ps_dir = "/sys/class/power_supply"
    if os.path.isdir(ps_dir):
        for entry in os.listdir(ps_dir):
            path = os.path.join(ps_dir, entry, "uevent")
            content = _read_file(path)
            if not content:
                continue
            # Determine if it's a battery
            is_battery = "POWER_SUPPLY_NAME=BAT" in content or "BAT" in entry
            if is_battery:
                for line in content.splitlines():
                    if line.startswith("POWER_SUPPLY_STATUS="):
                        status = line.split("=", 1)[1]
                        if status in ("Charging", "Discharging"):
                            return "battery"
                        if status == "Full":
                            return "ac"  # plugged in and full
                # If no status line but it's a battery, assume battery
                return "battery"
            # AC adapter
            if "AC" in entry or "ADP" in entry:
                for line in content.splitlines():
                    if line.startswith("POWER_SUPPLY_ONLINE="):
                        try:
                            if int(line.split("=", 1)[1]) == 1:
                                return "ac"
                        except ValueError:
                            pass

    # Fallback: try powerprofilesctl
    pprof = _run(["powerprofilesctl", "get"])
    if pprof:
        return "ac"  # if powerprofiles works, likely AC (laptop on battery may still work though)

    return "unknown"


def detect_system() -> SystemInfo:
    """Run all detection and return a SystemInfo object."""
    info = SystemInfo()

    info.distro, info.distro_version = detect_distro()
    info.device_type = detect_device_type()
    info.is_laptop = info.device_type == "laptop"
    info.cpu_model, info.cpu_cores = detect_cpu()
    info.gpu_model, info.gpu_driver, info.gpu_vendor = detect_gpu()
    info.ram_gb = detect_ram()
    info.kernel, info.kernel_version = detect_kernel()
    info.desktop, info.session_type = detect_desktop_and_session()
    info.power_source = detect_power_source()

    log_info(
        "System detected: %s %s | %s | CPU: %s (%d cores) | GPU: %s (%s/%s) | "
        "RAM: %.1f GB | Kernel: %s %s | DE: %s (%s) | Power: %s"
        % (
            info.distro, info.distro_version, info.device_type,
            info.cpu_model, info.cpu_cores, info.gpu_model, info.gpu_vendor,
            info.gpu_driver, info.ram_gb, info.kernel, info.kernel_version,
            info.desktop, info.session_type, info.power_source,
        )
    )

    return info
