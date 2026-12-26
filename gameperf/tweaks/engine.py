"""Tweak engine - applies, restores, previews, and logs all tweaks.

Supports dry-run mode (preview commands without executing) and polkit for
privileged actions. All changes are logged and reversible by default.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from typing import Optional

from gameperf.core.constants import (
    TweakSetting,
    ALL_TWEAKS,
)
from gameperf.utils.logger import log_change, log_info, log_warning, log_error


@dataclass
class TweakResult:
    """Result of applying or restoring a tweak."""
    tweak_id: str
    success: bool
    command: str
    executed: bool  # False in dry-run mode
    output: str = ""
    error: str = ""
    requires_root: bool = False


@dataclass
class BackupEntry:
    """A backed-up original value for restoration."""
    tweak_id: str
    setting_name: str
    original_value: str
    command_to_rore: str  # kept for backwards compat; use restore_cmd


class TweakEngine:
    """Applies and restores tweaks safely."""

    def __init__(self, dry_run: bool = False, use_polkit: bool = True):
        self.dry_run = dry_run
        self.use_polkit = use_polkit
        self.applied: list[TweakResult] = []
        self.backups: dict[str, BackupEntry] = {}

    # ------------------------------------------------------------------
    # Privilege escalation
    # ------------------------------------------------------------------
    def _needs_root(self, tweak: TweakSetting) -> bool:
        return tweak.requires_root and os.geteuid() != 0

    def _run_command(self, cmd: str, requires_root: bool) -> tuple[bool, str, str]:
        """Execute a command. Returns (success, stdout, stderr).

        In dry-run mode, returns (True, "", "") without executing.
        Uses pkexec (polkit) when root is needed and we're not root.
        """
        if self.dry_run:
            log_info(f"[DRY-RUN] Would run: {cmd} (root={requires_root})")
            return True, "", ""

        # Build the actual command
        actual_cmd = cmd
        if requires_root and os.geteuid() != 0:
            if self.use_polkit and self._pkexec_available():
                actual_cmd = f"pkexec {cmd}"
            else:
                # Try sudo
                actual_cmd = f"sudo {cmd}"

        try:
            result = subprocess.run(
                actual_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            success = result.returncode == 0
            return success, result.stdout.strip(), result.stderr.strip()
        except subprocess.TimeoutExpired:
            return False, "", "Command timed out"
        except OSError as exc:
            return False, "", str(exc)

    @staticmethod
    def _pkexec_available() -> bool:
        try:
            subprocess.run(["which", "pkexec"], capture_output=True, timeout=5)
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    # ------------------------------------------------------------------
    # Apply / restore
    # ------------------------------------------------------------------
    def apply_tweak(self, tweak: TweakSetting) -> TweakResult:
        """Apply a single tweak. Backs up the current value first."""
        result = TweakResult(
            tweak_id=tweak.id,
            success=False,
            command=tweak.apply_cmd,
            executed=not self.dry_run,
            requires_root=tweak.requires_root,
        )

        if not tweak.apply_cmd:
            result.error = "No apply command defined (rejected tweak)."
            log_warning(f"Rejected tweak {tweak.id}: {result.error}")
            self.applied.append(result)
            return result

        # Back up current value before applying (for reversible tweaks)
        if tweak.temporary and not self.dry_run:
            self._backup_tweak(tweak)

        success, stdout, stderr = self._run_command(tweak.apply_cmd, tweak.requires_root)
        result.success = success
        result.output = stdout
        result.error = stderr

        if success:
            log_change(
                "apply_tweak",
                f"{tweak.name}: {tweak.apply_cmd}",
                success=True,
                reversible=tweak.temporary,
            )
            log_info(f"Applied tweak: {tweak.name}")
        else:
            log_change(
                "apply_tweak",
                f"{tweak.name}: {tweak.apply_cmd} -> FAILED: {stderr}",
                success=False,
                reversible=tweak.temporary,
            )
            log_error(f"Failed to apply tweak {tweak.id}: {stderr}")

        self.applied.append(result)
        return result

    def restore_tweak(self, tweak: TweakSetting) -> TweakResult:
        """Restore a single tweak to its original value."""
        result = TweakResult(
            tweak_id=tweak.id,
            success=False,
            command=tweak.restore_cmd,
            executed=not self.dry_run,
            requires_root=tweak.requires_root,
        )

        if not tweak.restore_cmd:
            # No explicit restore - check backup
            backup = self.backups.get(tweak.id)
            if backup:
                result.command = backup.command_to_rore
                success, stdout, stderr = self._run_command(
                    backup.command_to_rore, tweak.requires_root
                )
                result.success = success
                result.output = stdout
                result.error = stderr
            else:
                result.error = "No restore command or backup available."
                self.applied.append(result)
                return result
        else:
            success, stdout, stderr = self._run_command(
                tweak.restore_cmd, tweak.requires_root
            )
            result.success = success
            result.output = stdout
            result.error = stderr

        if success:
            log_change(
                "restore_tweak",
                f"{tweak.name}: {result.command}",
                success=True,
                reversible=True,
            )
            log_info(f"Restored tweak: {tweak.name}")
        else:
            log_error(f"Failed to restore tweak {tweak.id}: {result.error}")

        self.applied.append(result)
        return result

    def _backup_tweak(self, tweak: TweakSetting) -> None:
        """Attempt to capture the current value before applying."""
        # We store the restore command as the backup reference
        # The actual restoration is handled by restore_cmd
        self.backups[tweak.id] = BackupEntry(
            tweak_id=tweak.id,
            setting_name=tweak.name,
            original_value="",  # captured lazily
            command_to_rore=tweak.restore_cmd,
        )

    def apply_preset_tweaks(self, tweak_ids: list[str]) -> list[TweakResult]:
        """Apply a list of tweaks by ID. Returns results."""
        results: list[TweakResult] = []
        for tid in tweak_ids:
            tweak = ALL_TWEAKS.get(tid)
            if not tweak:
                log_warning(f"Unknown tweak ID: {tid}")
                continue
            results.append(self.apply_tweak(tweak))
        return results

    def restore_all(self) -> list[TweakResult]:
        """Restore all applied tweaks in reverse order."""
        results: list[TweakResult] = []
        # Restore in reverse order of application
        applied_ids = [r.tweak_id for r in self.applied if r.success]
        for tid in reversed(applied_ids):
            tweak = ALL_TWEAKS.get(tid)
            if tweak:
                results.append(self.restore_tweak(tweak))
        return results

    def preview_tweak(self, tweak: TweakSetting) -> str:
        """Return a human-readable preview of what the tweak will do."""
        lines = [
            f"Tweak: {tweak.name}",
            f"  Description: {tweak.description}",
            f"  Category: {tweak.category}",
            f"  Apply command: {tweak.apply_cmd or '(none - rejected)'}",
            f"  Restore command: {tweak.restore_cmd or '(none)'}",
            f"  Requires root: {tweak.requires_root}",
            f"  Temporary: {tweak.temporary}",
            f"  Risk: {tweak.risk}",
            f"  Source: {tweak.source or 'N/A'}",
        ]
        return "\n".join(lines)

    def preview_tweak_ids(self, tweak_ids: list[str]) -> str:
        """Preview multiple tweaks."""
        parts = []
        for tid in tweak_ids:
            tweak = ALL_TWEAKS.get(tid)
            if tweak:
                parts.append(self.preview_tweak(tweak))
                parts.append("-" * 40)
        return "\n".join(parts)
