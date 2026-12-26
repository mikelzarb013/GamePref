"""Unit tests for GamePerf core modules."""

from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

# Test detection module
from gameperf.utils.detection import (
    detect_distro, detect_device_type, detect_cpu, detect_gpu,
    detect_ram, detect_kernel, detect_desktop_and_session,
    detect_power_source, detect_system, SystemInfo,
    _run, _read_file,
)
# Test constants
from gameperf.core.constants import (
    BUILT_IN_PRESETS, KERNEL_CANDIDATES, Preset,
)
# Test tweak engine
from gameperf.tweaks.engine import TweakEngine, ALL_TWEAKS
# Test preset manager
from gameperf.presets.manager import PresetManager
# Test kernel manager
from gameperf.kernel.manager import KernelManager
# Test benchmark
from gameperf.benchmark.analyzer import analyze_log, compare


class TestDetection(unittest.TestCase):
    """Tests for system detection (read-only, no system changes)."""

    def test_detect_distro_returns_tuple(self):
        name, version = detect_distro()
        self.assertIsInstance(name, str)
        self.assertIsInstance(version, str)
        self.assertNotEqual(name, "")

    def test_detect_device_type(self):
        dt = detect_device_type()
        self.assertIn(dt, ("laptop", "mini_pc", "desktop"))

    def test_detect_cpu(self):
        model, cores = detect_cpu()
        self.assertIsInstance(model, str)
        self.assertIsInstance(cores, int)
        self.assertGreaterEqual(cores, 0)

    def test_detect_gpu(self):
        model, driver, vendor = detect_gpu()
        self.assertIsInstance(model, str)
        self.assertIsInstance(driver, str)
        self.assertIsInstance(vendor, str)

    def test_detect_ram(self):
        ram = detect_ram()
        self.assertIsInstance(ram, float)
        self.assertGreaterEqual(ram, 0)

    def test_detect_kernel(self):
        name, version = detect_kernel()
        self.assertIsInstance(name, str)
        self.assertIsInstance(version, str)

    def test_detect_desktop_and_session(self):
        desktop, session = detect_desktop_and_session()
        self.assertIsInstance(desktop, str)
        self.assertIsInstance(session, str)

    def test_detect_power_source(self):
        ps = detect_power_source()
        self.assertIn(ps, ("ac", "battery", "unknown"))

    def test_detect_system_returns_systeminfo(self):
        info = detect_system()
        self.assertIsInstance(info, SystemInfo)
        self.assertIsInstance(info.distro, str)
        self.assertIsInstance(info.cpu_cores, int)
        self.assertIsInstance(info.ram_gb, float)
        self.assertIsInstance(info.is_laptop, bool)

    def test_run_command_not_found(self):
        output = _run(["nonexistent-command-xyz"])
        self.assertEqual(output, "")

    def test_read_file_not_found(self):
        content = _read_file("/nonexistent/path/xyz")
        self.assertEqual(content, "")


class TestConstants(unittest.TestCase):
    """Tests for constants and validated settings."""

    def test_all_tweaks_not_empty(self):
        self.assertGreater(len(ALL_TWEAKS), 0)

    def test_tweak_has_required_fields(self):
        for tid, tweak in ALL_TWEAKS.items():
            self.assertEqual(tweak.id, tid)
            self.assertIsInstance(tweak.name, str)
            self.assertIsInstance(tweak.description, str)
            self.assertIsInstance(tweak.category, str)
            self.assertIsInstance(tweak.requires_root, bool)
            self.assertIsInstance(tweak.temporary, bool)
            self.assertIsInstance(tweak.risk, str)

    def test_builtin_presets(self):
        self.assertIn("laptop_performance", BUILT_IN_PRESETS)
        self.assertIn("laptop_battery", BUILT_IN_PRESETS)
        self.assertIn("mini_pc", BUILT_IN_PRESETS)
        for pid, preset in BUILT_IN_PRESETS.items():
            # All tweaks in preset must be known
            for tid in preset.tweaks:
                self.assertIn(tid, ALL_TWEAKS, f"Preset {pid} has unknown tweak {tid}")

    def test_kernel_candidates(self):
        expected = {"linux-zen", "liquorix", "xanmod", "cachyos"}
        self.assertEqual(set(KERNEL_CANDIDATES.keys()), expected)
        for kid, cand in KERNEL_CANDIDATES.items():
            self.assertEqual(cand.id, kid)
            self.assertIsInstance(cand.rating_desktop, str)
            self.assertIsInstance(cand.rating_laptop, str)
            self.assertIsInstance(cand.rating_mini_pc, str)
            self.assertIn(cand.rating_desktop, ("Good", "Mixed", "Not recommended", "Unknown"))

    def test_preset_dataclass(self):
        p = Preset(
            id="test", name="Test", description="A test preset",
            device_type="desktop", power_source="ac",
            tweaks=["cpu_governor_performance"], kernel=None,
            fps_cap=None, upscaling=None,
        )
        self.assertEqual(p.id, "test")
        self.assertEqual(len(p.tweaks), 1)


class TestTweakEngine(unittest.TestCase):
    """Tests for the tweak engine (dry-run mode)."""

    def test_dry_run_applies_without_executing(self):
        engine = TweakEngine(dry_run=True)
        tweak = ALL_TWEAKS["cpu_governor_performance"]
        result = engine.apply_tweak(tweak)
        self.assertTrue(result.success)
        self.assertFalse(result.executed)  # dry-run: not executed
        self.assertEqual(result.command, tweak.apply_cmd)

    def test_restore_all_dry_run(self):
        engine = TweakEngine(dry_run=True)
        tweak = ALL_TWEAKS["cpu_governor_performance"]
        engine.apply_tweak(tweak)
        results = engine.restore_all()
        # All should succeed in dry-run
        for r in results:
            self.assertTrue(r.success)

    def test_preview_tweak(self):
        engine = TweakEngine(dry_run=True)
        tweak = ALL_TWEAKS["gamemode_enable"]
        preview = engine.preview_tweak(tweak)
        self.assertIn(tweak.name, preview)
        self.assertIn(tweak.apply_cmd, preview)

    def test_unknown_tweak_id(self):
        engine = TweakEngine(dry_run=True)
        # Should not crash
        tweak = ALL_TWEAKS.get("nonexistent")
        self.assertIsNone(tweak)


class TestPresetManager(unittest.TestCase):
    """Tests for preset CRUD and import/export."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        # Patch PRESETS_DIR
        self.patcher = patch("gameperf.presets.manager.PRESETS_DIR", self.tmpdir)
        self.patcher.start()
        self.mgr = PresetManager()

    def tearDown(self):
        self.patcher.stop()
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_list_builtin(self):
        presets = self.mgr.list_builtin_presets()
        self.assertIn("laptop_performance", presets)
        self.assertIn("laptop_battery", presets)
        self.assertIn("mini_pc", presets)

    def test_recommend_laptop_ac(self):
        rec = self.mgr.recommend_preset("laptop", "ac")
        self.assertEqual(rec, "laptop_performance")

    def test_recommend_laptop_battery(self):
        rec = self.mgr.recommend_preset("laptop", "battery")
        self.assertEqual(rec, "laptop_battery")

    def test_recommend_mini_pc(self):
        rec = self.mgr.recommend_preset("mini_pc", "ac")
        self.assertEqual(rec, "mini_pc")

    def test_create_custom_preset(self):
        preset = Preset(
            id="my_custom", name="My Custom", description="Test",
            device_type="desktop", power_source="ac",
            tweaks=["cpu_governor_performance"], kernel=None,
            fps_cap=60, upscaling="fsr",
        )
        result = self.mgr.create_custom_preset(preset)
        self.assertTrue(result)
        self.assertIn("my_custom", self.mgr.list_custom_presets())

    def test_create_preset_unknown_tweak_rejected(self):
        preset = Preset(
            id="bad", name="Bad", description="Test",
            device_type="desktop", power_source="ac",
            tweaks=["nonexistent_tweak"], kernel=None,
            fps_cap=None, upscaling=None,
        )
        result = self.mgr.create_custom_preset(preset)
        self.assertFalse(result)

    def test_duplicate_preset(self):
        result = self.mgr.duplicate_preset("laptop_performance", "my_dup", "My Duplicate")
        self.assertTrue(result)
        self.assertIn("my_dup", self.mgr.list_custom_presets())

    def test_delete_custom_preset(self):
        self.mgr.create_custom_preset(Preset(
            id="temp_del", name="Temp Del", description="Test",
            device_type="desktop", power_source="ac",
            tweaks=[], kernel=None, fps_cap=None, upscaling=None,
        ))
        result = self.mgr.delete_custom_preset("temp_del")
        self.assertTrue(result)
        self.assertNotIn("temp_del", self.mgr.list_custom_presets())

    def test_delete_builtin_rejected(self):
        result = self.mgr.delete_custom_preset("laptop_performance")
        self.assertFalse(result)

    def test_import_preset_valid(self):
        preset_data = {
            "id": "imported_test",
            "name": "Imported Test",
            "description": "An imported preset",
            "device_type": "desktop",
            "power_source": "ac",
            "tweaks": ["cpu_governor_performance"],
            "kernel": None,
            "fps_cap": None,
            "upscaling": None,
        }
        path = os.path.join(self.tmpdir, "import_test.json")
        with open(path, "w") as fh:
            json.dump(preset_data, fh)
        preset = self.mgr.import_preset(path)
        self.assertIsNotNone(preset)
        self.assertEqual(preset.id, "imported_test")

    def test_import_preset_unknown_tweak_rejected(self):
        preset_data = {
            "id": "bad_import",
            "name": "Bad Import",
            "description": "Test",
            "device_type": "desktop",
            "power_source": "ac",
            "tweaks": ["nonexistent_tweak"],
            "kernel": None,
            "fps_cap": None,
            "upscaling": None,
        }
        path = os.path.join(self.tmpdir, "bad_import.json")
        with open(path, "w") as fh:
            json.dump(preset_data, fh)
        preset = self.mgr.import_preset(path)
        self.assertIsNone(preset)

    def test_export_preset(self):
        self.mgr.create_custom_preset(Preset(
            id="exp_test", name="Exp Test", description="Test",
            device_type="desktop", power_source="ac",
            tweaks=["cpu_governor_performance"], kernel=None,
            fps_cap=None, upscaling=None,
        ))
        export_path = os.path.join(self.tmpdir, "exported.json")
        result = self.mgr.export_preset("exp_test", export_path)
        self.assertTrue(result)
        self.assertTrue(os.path.exists(export_path))

    def test_game_assignment(self):
        self.mgr.assign_game("game_1", "Test Game", "laptop_performance")
        self.assertEqual(self.mgr.get_game_preset("game_1"), "laptop_performance")
        self.mgr.assign_game("game_1", "Test Game", None)
        self.assertIsNone(self.mgr.get_game_preset("game_1"))


class TestKernelManager(unittest.TestCase):
    """Tests for kernel manager (dry-run, no actual installs)."""

    def test_default_off(self):
        mgr = KernelManager(dry_run=True)
        self.assertFalse(mgr.is_enabled())

    def test_toggle(self):
        mgr = KernelManager(dry_run=True)
        mgr.set_enabled(True)
        self.assertTrue(mgr.is_enabled())
        mgr.set_enabled(False)
        self.assertFalse(mgr.is_enabled())

    def test_list_candidates(self):
        mgr = KernelManager(dry_run=True)
        candidates = mgr.list_candidates()
        self.assertIn("linux-zen", candidates)
        self.assertIn("liquorix", candidates)
        self.assertIn("xanmod", candidates)
        self.assertIn("cachyos", candidates)

    def test_check_disk_space(self):
        mgr = KernelManager(dry_run=True)
        ok, msg = mgr.check_disk_space(required_gb=0.001)  # tiny requirement
        self.assertTrue(ok)

    def test_install_when_disabled(self):
        mgr = KernelManager(dry_run=True)
        result = mgr.install_kernel("linux-zen", confirm_reboot=True)
        self.assertFalse(result.success)
        self.assertIn("OFF", result.message)

    def test_install_requires_confirm_reboot(self):
        mgr = KernelManager(dry_run=True)
        mgr.set_enabled(True)
        result = mgr.install_kernel("linux-zen", confirm_reboot=False)
        self.assertFalse(result.success)
        self.assertTrue(result.reboot_required)

    def test_install_dry_run(self):
        mgr = KernelManager(dry_run=True)
        mgr.set_enabled(True)
        result = mgr.install_kernel("linux-zen", confirm_reboot=True)
        self.assertTrue(result.success)
        self.assertTrue(result.reboot_required)


class TestBenchmark(unittest.TestCase):
    """Tests for MangoHud log analysis."""

    def test_analyze_csv(self):
        # Create a temporary CSV
        tmpdir = tempfile.mkdtemp()
        try:
            path = os.path.join(tmpdir, "test.csv")
            with open(path, "w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["timestamp", "fps", "frame_time"])
                for i in range(100):
                    writer.writerow([i * 10, 60.0, 16.67])
            result = analyze_log(path, "Test")
            self.assertIsNotNone(result)
            self.assertEqual(result.label, "Test")
            self.assertEqual(result.frame_count, 100)
            self.assertEqual(result.average_fps, 60.0)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_compare(self):
        tmpdir = tempfile.mkdtemp()
        try:
            path1 = os.path.join(tmpdir, "before.csv")
            path2 = os.path.join(tmpdir, "after.csv")
            with open(path1, "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["timestamp", "fps"])
                for i in range(50):
                    w.writerow([i * 10, 50.0])
            with open(path2, "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["timestamp", "fps"])
                for i in range(50):
                    w.writerow([i * 10, 60.0])
            comp = compare(path1, path2, "Before", "After")
            self.assertIsNotNone(comp)
            self.assertGreater(comp.avg_fps_delta, 0)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
