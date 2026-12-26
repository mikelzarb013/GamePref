"""Preset system - built-in and custom presets with CRUD, import/export.

Presets contain only known, validated settings - never raw commands.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict
from typing import Optional

from gameperf.core.constants import (
    PRESETS_DIR,
    BUILT_IN_PRESETS,
    Preset,
    ALL_TWEAKS,
    KERNEL_CANDIDATES,
)
from gameperf.utils.logger import log_info, log_warning, log_error, log_change


class PresetManager:
    """Manages built-in and custom presets."""

    def __init__(self):
        os.makedirs(PRESETS_DIR, exist_ok=True)
        self._custom_presets: dict[str, Preset] = {}
        self._load_custom_presets()
        # Per-game assignments: game_id -> preset_id
        self._game_assignments: dict[str, str] = {}
        self._load_game_assignments()

    # ------------------------------------------------------------------
    # Built-in presets
    # ------------------------------------------------------------------
    def get_builtin_preset(self, preset_id: str) -> Optional[Preset]:
        return BUILT_IN_PRESETS.get(preset_id)

    def list_builtin_presets(self) -> dict[str, Preset]:
        return dict(BUILT_IN_PRESETS)

    def recommend_preset(self, device_type: str, power_source: str) -> Optional[str]:
        """Recommend a built-in preset for the detected device/power."""
        # Exact match first
        for pid, preset in BUILT_IN_PRESETS.items():
            if preset.device_type == device_type and preset.power_source == power_source:
                return pid
        # Match device_type only
        for pid, preset in BUILT_IN_PRESETS.items():
            if preset.device_type == device_type:
                return pid
        # Fallback to first laptop/desktop preset
        for pid, preset in BUILT_IN_PRESETS.items():
            if preset.device_type in ("desktop", "any"):
                return pid
        if BUILT_IN_PRESETS:
            return next(iter(BUILT_IN_PRESETS))
        return None

    # ------------------------------------------------------------------
    # Custom presets (CRUD)
    # ------------------------------------------------------------------
    def _preset_path(self, preset_id: str) -> str:
        return os.path.join(PRESETS_DIR, f"{preset_id}.json")

    def _load_custom_presets(self) -> None:
        if not os.path.isdir(PRESETS_DIR):
            return
        for filename in os.listdir(PRESETS_DIR):
            if not filename.endswith(".json"):
                continue
            path = os.path.join(PRESETS_DIR, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                preset = self._dict_to_preset(data)
                self._custom_presets[preset.id] = preset
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                log_warning(f"Failed to load preset {filename}: {exc}")

    def _dict_to_preset(self, data: dict) -> Preset:
        return Preset(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            device_type=data.get("device_type", "desktop"),
            power_source=data.get("power_source", "ac"),
            tweaks=data.get("tweaks", []),
            kernel=data.get("kernel"),
            fps_cap=data.get("fps_cap"),
            upscaling=data.get("upscaling"),
        )

    def list_custom_presets(self) -> dict[str, Preset]:
        return dict(self._custom_presets)

    def list_all_presets(self) -> dict[str, Preset]:
        """Combine built-in and custom (custom overrides built-in by id)."""
        combined = dict(BUILT_IN_PRESETS)
        combined.update(self._custom_presets)
        return combined

    def get_preset(self, preset_id: str) -> Optional[Preset]:
        if preset_id in self._custom_presets:
            return self._custom_presets[preset_id]
        return BUILT_IN_PRESETS.get(preset_id)

    def create_custom_preset(self, preset: Preset) -> bool:
        """Create a new custom preset. Validates all tweak IDs are known."""
        # Validate tweaks
        for tid in preset.tweaks:
            if tid not in ALL_TWEAKS:
                log_warning(f"Cannot create preset {preset.id}: unknown tweak {tid}")
                return False
        # Validate kernel if specified
        if preset.kernel and preset.kernel not in KERNEL_CANDIDATES:
            log_warning(f"Cannot create preset {preset.id}: unknown kernel {preset.kernel}")
            return False
        if preset.id in BUILT_IN_PRESETS:
            log_warning(f"Cannot override built-in preset {preset.id}")
            return False

        self._custom_presets[preset.id] = preset
        self._save_preset(preset)
        log_info(f"Created custom preset: {preset.id}")
        return True

    def _save_preset(self, preset: Preset) -> None:
        path = self._preset_path(preset.id)
        data = asdict(preset)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def update_custom_preset(self, preset: Preset) -> bool:
        """Update an existing custom preset."""
        if preset.id in BUILT_IN_PRESETS:
            log_warning(f"Cannot update built-in preset {preset.id}")
            return False
        if preset.id not in self._custom_presets:
            log_warning(f"Custom preset {preset.id} not found")
            return False
        # Validate
        for tid in preset.tweaks:
            if tid not in ALL_TWEAKS:
                log_warning(f"Unknown tweak {tid}")
                return False
        self._custom_presets[preset.id] = preset
        self._save_preset(preset)
        log_info(f"Updated custom preset: {preset.id}")
        return True

    def duplicate_preset(self, source_id: str, new_id: str, new_name: str) -> bool:
        """Duplicate a preset (built-in or custom) with a new id/name."""
        source = self.get_preset(source_id)
        if not source:
            log_warning(f"Source preset {source_id} not found")
            return False
        if new_id in BUILT_IN_PRESETS or new_id in self._custom_presets:
            log_warning(f"Preset id {new_id} already exists")
            return False

        new_preset = Preset(
            id=new_id,
            name=new_name,
            description=f"Copy of {source.name}",
            device_type=source.device_type,
            power_source=source.power_source,
            tweaks=list(source.tweaks),
            kernel=source.kernel,
            fps_cap=source.fps_cap,
            upscaling=source.upscaling,
        )
        return self.create_custom_preset(new_preset)

    def delete_custom_preset(self, preset_id: str) -> bool:
        """Delete a custom preset. Built-in presets cannot be deleted."""
        if preset_id in BUILT_IN_PRESETS:
            log_warning(f"Cannot delete built-in preset {preset_id}")
            return False
        if preset_id not in self._custom_presets:
            log_warning(f"Custom preset {preset_id} not found")
            return False
        # Remove from game assignments
        to_remove = [gid for gid, pid in self._game_assignments.items() if pid == preset_id]
        for gid in to_remove:
            del self._game_assignments[gid]
        self._save_game_assignments()

        del self._custom_presets[preset_id]
        path = self._preset_path(preset_id)
        if os.path.exists(path):
            os.remove(path)
        log_info(f"Deleted custom preset: {preset_id}")
        log_change("delete_preset", f"Deleted custom preset {preset_id}")
        return True

    # ------------------------------------------------------------------
    # Import / export
    # ------------------------------------------------------------------
    def export_preset(self, preset_id: str, export_path: str) -> bool:
        """Export a preset to a JSON file. Only validated settings allowed."""
        preset = self.get_preset(preset_id)
        if not preset:
            log_warning(f"Preset {preset_id} not found for export")
            return False
        # Validate all tweaks are known (should always be true)
        for tid in preset.tweaks:
            if tid not in ALL_TWEAKS:
                log_warning(f"Cannot export {preset_id}: unknown tweak {tid}")
                return False
        data = asdict(preset)
        try:
            with open(export_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
            log_info(f"Exported preset {preset_id} to {export_path}")
            log_change("export_preset", f"Exported {preset_id} to {export_path}")
            return True
        except OSError as exc:
            log_error(f"Failed to export preset: {exc}")
            return False

    def import_preset(self, import_path: str, new_id: Optional[str] = None) -> Optional[Preset]:
        """Import a preset from a JSON file. Validates all settings."""
        try:
            with open(import_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            log_error(f"Failed to read import file {import_path}: {exc}")
            return None

        # Validate structure
        required = {"id", "name", "device_type", "power_source", "tweaks"}
        missing = required - set(data.keys())
        if missing:
            log_error(f"Import file missing fields: {missing}")
            return None

        # Validate tweaks are known
        for tid in data.get("tweaks", []):
            if tid not in ALL_TWEAKS:
                log_error(f"Import rejected: unknown tweak {tid} (raw commands not allowed)")
                return None

        # Validate kernel if specified
        if data.get("kernel") and data["kernel"] not in KERNEL_CANDIDATES:
            log_error(f"Import rejected: unknown kernel {data['kernel']}")
            return None

        preset_id = new_id or data["id"]
        if preset_id in BUILT_IN_PRESETS or preset_id in self._custom_presets:
            log_error(f"Preset id {preset_id} already exists")
            return None

        preset = Preset(
            id=preset_id,
            name=data["name"],
            description=data.get("description", ""),
            device_type=data.get("device_type", "desktop"),
            power_source=data.get("power_source", "ac"),
            tweaks=data.get("tweaks", []),
            kernel=data.get("kernel"),
            fps_cap=data.get("fps_cap"),
            upscaling=data.get("upscaling"),
        )

        self._custom_presets[preset.id] = preset
        self._save_preset(preset)
        log_info(f"Imported preset: {preset.id}")
        log_change("import_preset", f"Imported {preset.id} from {import_path}")
        return preset

    # ------------------------------------------------------------------
    # Per-game assignment
    # ------------------------------------------------------------------
    def _assignments_path(self) -> str:
        return os.path.join(PRESETS_DIR, "game_assignments.json")

    def _load_game_assignments(self) -> None:
        path = self._assignments_path()
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                self._game_assignments = json.load(fh)
        except (OSError, json.JSONDecodeError):
            self._game_assignments = {}

    def _save_game_assignments(self) -> None:
        path = self._assignments_path()
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self._game_assignments, fh, indent=2)
        except OSError as exc:
            log_error(f"Failed to save game assignments: {exc}")

    def assign_game(self, game_id: str, game_name: str, preset_id: Optional[str],
                    launch_options: str = "", env_vars: Optional[dict] = None) -> None:
        """Assign a preset to a game."""
        self._game_assignments[game_id] = preset_id
        self._save_game_assignments()
        log_info(f"Assigned game {game_id} ({game_name}) to preset {preset_id}")

    def get_game_preset(self, game_id: str) -> Optional[str]:
        return self._game_assignments.get(game_id)

    def list_game_assignments(self) -> dict[str, Optional[str]]:
        return dict(self._game_assignments)
