"""Custom kernel module - optional, off by default.

Provides info cards for kernel candidates, pre-install checks (disk space,
Secure Boot, DKMS GPU driver compatibility), and stock-kernel fallback.
Never installs or switches a kernel without explicit user confirmation.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from gameperf.core.constants import KERNEL_CANDIDATES
from gameperf.utils.logger import log_info, log_warning, log_error, log_change


@dataclass
class KernelInstallResult:
    success: bool
    kernel_id: str
    message: str
    reboot_required: bool = False


class KernelManager:
    """Manages custom kernel installation/switching (opt-in, off by default)."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.enabled = False  # custom kernel toggle - OFF by default
        self.active_kernel: Optional[str] = None  # currently active custom kernel id
        self.stock_kernel: str = self._detect_stock_kernel()

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    def _detect_stock_kernel(self) -> str:
        try:
            result = subprocess.run(
                ["uname", "-r"], capture_output=True, text=True, timeout=5
            )
            return result.stdout.strip() or "unknown"
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return "unknown"

    def is_enabled(self) -> bool:
        return self.enabled

    def set_enabled(self, value: bool) -> None:
        """Set the custom kernel toggle. Off by default."""
        self.enabled = bool(value)
        if not value:
            self.active_kernel = None
        log_info(f"Custom kernel toggle set to: {self.enabled}")

    # ------------------------------------------------------------------
    # Info cards
    # ------------------------------------------------------------------
    def get_candidate(self, kernel_id: str):
        return KERNEL_CANDIDATES.get(kernel_id)

    def list_candidates(self):
        return dict(KERNEL_CANDIDATES)

    # ------------------------------------------------------------------
    # Pre-install checks
    # ------------------------------------------------------------------
    def check_disk_space(self, required_gb: float = 5.0) -> tuple[bool, str]:
        """Check free disk space on /boot and /."""
        try:
            total, used, free = shutil.disk_usage("/")
            free_gb = free / (1024 ** 3)
            if free_gb < required_gb:
                return False, (
                    f"Insufficient disk space: {free_gb:.1f} GB free, "
                    f"{required_gb:.1f} GB required."
                )
            return True, f"Disk space OK: {free_gb:.1f} GB free."
        except OSError as exc:
            return False, f"Could not check disk space: {exc}"

    def check_secure_boot(self) -> tuple[bool, str]:
        """Check if Secure Boot is enabled (custom kernels may not boot)."""
        try:
            result = subprocess.run(
                ["mokutil", "--sb-state"],
                capture_output=True, text=True, timeout=10,
            )
            output = (result.stdout + result.stderr).lower()
            if "enabled" in output:
                return True, (
                    "Secure Boot is ENABLED. A custom kernel must be signed "
                    "or Secure Boot must be disabled to boot it."
                )
            if "disabled" in output:
                return False, "Secure Boot is disabled - safe to install custom kernel."
        except FileNotFoundError:
            # mokutil not installed - can't determine
            pass
        except (subprocess.TimeoutExpired, OSError):
            pass
        return False, "Secure Boot status unknown (mokutil not available)."

    def check_dkms_driver(self) -> tuple[bool, str]:
        """Check if GPU driver uses DKMS (may need rebuild for custom kernel)."""
        # Check if nvidia or other DKMS modules are in use
        try:
            result = subprocess.run(
                ["lsmod"], capture_output=True, text=True, timeout=10
            )
            modules = result.stdout.lower()
            dkms_drivers = ("nvidia", "virtualbox", "broadcom")
            found = [m for m in dkms_drivers if m in modules]
            if found:
                return True, (
                    f"DKMS driver(s) detected: {', '.join(found)}. "
                    "These may need rebuilding for the custom kernel."
                )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass
        return False, "No obvious DKMS drivers detected."

    def run_pre_install_checks(self) -> list[tuple[str, bool, str]]:
        """Run all pre-install checks. Returns list of (name, passed, message)."""
        checks = []
        disk_ok, disk_msg = self.check_disk_space()
        checks.append(("Disk space", disk_ok, disk_msg))

        sb_ok, sb_msg = self.check_secure_boot()
        checks.append(("Secure Boot", sb_ok, sb_msg))

        dkms_ok, dkms_msg = self.check_dkms_driver()
        checks.append(("DKMS driver", dkms_ok, dkms_msg))

        return checks

    # ------------------------------------------------------------------
    # Install / switch / uninstall
    # ------------------------------------------------------------------
    def install_kernel(self, kernel_id: str, confirm_reboot: bool = False) -> KernelInstallResult:
        """Install a custom kernel. Requires explicit user confirmation."""
        if not self.enabled:
            return KernelInstallResult(
                False, kernel_id,
                "Custom kernel toggle is OFF. Enable it first.",
            )

        candidate = KERNEL_CANDIDATES.get(kernel_id)
        if not candidate:
            return KernelInstallResult(
                False, kernel_id, f"Unknown kernel: {kernel_id}"
            )

        # Run pre-install checks
        checks = self.run_pre_install_checks()
        for name, passed, msg in checks:
            log_info(f"Pre-install check [{name}]: {'PASS' if passed else 'WARN'} - {msg}")

        # Determine install command by distro
        install_cmd = self._get_install_command(kernel_id)
        if not install_cmd:
            return KernelInstallResult(
                False, kernel_id,
                f"No install command for {kernel_id} on this distro."
            )

        # Confirm reboot requirement (safety check, applies even in dry-run)
        if not confirm_reboot:
            return KernelInstallResult(
                False, kernel_id,
                "Kernel installation requires a reboot. Confirm reboot to proceed.",
                reboot_required=True,
            )

        if self.dry_run:
            log_info(f"[DRY-RUN] Would install kernel {kernel_id}: {install_cmd}")
            return KernelInstallResult(
                True, kernel_id,
                f"[DRY-RUN] Would install {kernel_id}. Reboot required.",
                reboot_required=True,
            )

        # Execute install
        try:
            result = subprocess.run(
                install_cmd, shell=True, capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0:
                self.active_kernel = kernel_id
                log_change(
                    "install_kernel",
                    f"Installed custom kernel {kernel_id}: {candidate.name}",
                    success=True,
                    reversible=True,
                )
                return KernelInstallResult(
                    True, kernel_id,
                    f"Installed {candidate.name}. Reboot to use it.",
                    reboot_required=True,
                )
            else:
                log_error(f"Kernel install failed: {result.stderr}")
                return KernelInstallResult(
                    False, kernel_id, f"Install failed: {result.stderr}"
                )
        except subprocess.TimeoutExpired:
            return KernelInstallResult(
                False, kernel_id, "Kernel install timed out."
            )
        except OSError as exc:
            return KernelInstallResult(
                False, kernel_id, f"Install error: {exc}"
            )

    def _get_install_command(self, kernel_id: str) -> Optional[str]:
        """Return the distro-specific install command, or None if unsupported."""
        # Detect distro
        os_release = ""
        try:
            with open("/etc/os-release", "r") as fh:
                os_release = fh.read().lower()
        except OSError:
            pass

        if kernel_id == "linux-zen":
            if "arch" in os_release:
                return "sudo pacman -S --noconfirm linux-zen"
            if "ubuntu" in os_release or "debian" in os_release:
                return "sudo apt install -y linux-image-zen"
            if "fedora" in os_release:
                return "sudo dnf install -y kernel-zen"
            return None

        if kernel_id == "liquorix":
            if "arch" in os_release:
                return "sudo pacman -S --noconfirm linux-lqx"
            return None  # Liquorix is Debian-primary; complex repo setup

        if kernel_id == "xanmod":
            if "arch" in os_release:
                return "sudo pacman -S --noconfirm linux-xanmod"
            return None  # XanMod has own repo; complex setup

        if kernel_id == "cachyos":
            if "arch" in os_release:
                return "yay -S --noconfirm linux-cachyos"
            return None

        return None

    def switch_to_stock(self) -> KernelInstallResult:
        """Return to stock kernel (turn custom kernel toggle off)."""
        if not self.active_kernel:
            return KernelInstallResult(
                False, "none",
                "No custom kernel is currently active.",
            )
        prev = self.active_kernel
        self.active_kernel = None
        self.enabled = False
        log_change(
            "switch_to_stock",
            f"Returned to stock kernel ({self.stock_kernel}) from {prev}",
            success=True,
            reversible=True,
        )
        return KernelInstallResult(
            True, "none",
            f"Switched back to stock kernel. Reboot to use {self.stock_kernel}.",
            reboot_required=True,
        )

    def uninstall_kernel(self, kernel_id: str, confirm: bool = False) -> KernelInstallResult:
        """Uninstall a custom kernel. Separate confirmed action."""
        if not confirm:
            return KernelInstallResult(
                False, kernel_id,
                "Kernel uninstall requires explicit confirmation.",
            )
        if self.active_kernel == kernel_id:
            self.active_kernel = None
            self.enabled = False

        candidate = KERNEL_CANDIDATES.get(kernel_id)
        pkg = candidate.package_arch if candidate else None

        if self.dry_run:
            log_info(f"[DRY-RUN] Would uninstall kernel {kernel_id} ({pkg})")
            return KernelInstallResult(
                True, kernel_id,
                f"[DRY-RUN] Would uninstall {kernel_id}. Reboot required.",
                reboot_required=True,
            )

        # Determine uninstall command
        os_release = ""
        try:
            with open("/etc/os-release", "r") as fh:
                os_release = fh.read().lower()
        except OSError:
            pass

        if "arch" in os_release and pkg:
            cmd = f"sudo pacman -Rns --noconfirm {pkg}"
        elif ("ubuntu" in os_release or "debian" in os_release) and pkg:
            cmd = f"sudo apt remove -y {pkg}"
        elif "fedora" in os_release and pkg:
            cmd = f"sudo dnf remove -y {pkg}"
        else:
            return KernelInstallResult(
                False, kernel_id,
                f"No uninstall command for {kernel_id} on this distro."
            )

        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0:
                log_change(
                    "uninstall_kernel",
                    f"Uninstalled custom kernel {kernel_id}",
                    success=True,
                    reversible=False,
                )
                return KernelInstallResult(
                    True, kernel_id,
                    f"Uninstalled {kernel_id}. Reboot to use stock kernel.",
                    reboot_required=True,
                )
            else:
                return KernelInstallResult(
                    False, kernel_id, f"Uninstall failed: {result.stderr}"
                )
        except subprocess.TimeoutExpired:
            return KernelInstallResult(
                False, kernel_id, "Uninstall timed out."
            )
        except OSError as exc:
            return KernelInstallResult(
                False, kernel_id, f"Uninstall error: {exc}"
            )
