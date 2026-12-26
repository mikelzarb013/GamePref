"""Benchmarking - parse MangoHud logs and compare before/after FPS & 1% lows."""

from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from gameperf.utils.logger import log_info, log_warning, log_error


@dataclass
class FrameSample:
    """A single frame timestamp sample from MangoHud CSV."""
    timestamp_ms: float
    fps: float


@dataclass
class BenchmarkResult:
    """Parsed benchmark result from a MangoHud log."""
    label: str
    log_path: str
    average_fps: float
    one_percent_low: float
    frame_count: int
    min_fps: float
    max_fps: float
    duration_sec: float

    def summary(self) -> str:
        return (
            f"{self.label}: avg FPS={self.average_fps:.1f}, "
            f"1% low={self.one_percent_low:.1f}, "
            f"frames={self.frame_count}, "
            f"duration={self.duration_sec:.1f}s"
        )


@dataclass
class Comparison:
    """Before/after comparison."""
    before: BenchmarkResult
    after: BenchmarkResult

    @property
    def avg_fps_delta(self) -> float:
        return self.after.average_fps - self.before.average_fps

    @property
    def avg_fps_delta_pct(self) -> float:
        if self.before.average_fps == 0:
            return 0.0
        return (self.avg_fps_delta / self.before.average_fps) * 100.0

    @property
    def one_percent_low_delta(self) -> float:
        return self.after.one_percent_low - self.before.one_percent_low

    @property
    def one_percent_low_delta_pct(self) -> float:
        if self.before.one_percent_low == 0:
            return 0.0
        return (self.one_percent_low_delta / self.before.one_percent_low) * 100.0

    def summary(self) -> str:
        return (
            f"Comparison: {self.before.label} -> {self.after.label}\n"
            f"  Avg FPS: {self.before.average_fps:.1f} -> {self.after.average_fps:.1f} "
            f"({self.avg_fps_delta:+.1f} / {self.avg_fps_delta_pct:+.1f}%)\n"
            f"  1% low:  {self.before.one_percent_low:.1f} -> {self.after.one_percent_low:.1f} "
            f"({self.one_percent_low_delta:+.1f} / {self.one_percent_low_delta_pct:+.1f}%)"
        )


def _parse_mangohud_csv(path: str) -> list[FrameSample]:
    """Parse a MangoHud CSV log into frame samples.

    MangoHud CSV typically has columns like:
    timestamp,frame_time,API,...
    We look for FPS or frame time columns.
    """
    samples: list[FrameSample] = []
    if not os.path.exists(path):
        return samples

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if not header:
                return samples

            # Find fps column
            fps_idx = None
            time_idx = None
            for i, col in enumerate(header):
                cl = col.lower().strip()
                if "fps" in cl:
                    fps_idx = i
                if "timestamp" in cl or "time" in cl:
                    if time_idx is None:
                        time_idx = i

            for row in reader:
                if len(row) <= max(fps_idx or 0, time_idx or 0):
                    continue
                try:
                    if fps_idx is not None:
                        fps = float(row[fps_idx])
                        ts = float(row[time_idx]) if time_idx is not None else 0.0
                    else:
                        # No FPS column - derive from frame time (ms)
                        frame_time_ms = float(row[time_idx or 0])
                        if frame_time_ms > 0:
                            fps = 1000.0 / frame_time_ms
                        else:
                            continue
                        ts = float(row[time_idx]) if time_idx is not None else 0.0
                    samples.append(FrameSample(timestamp_ms=ts, fps=fps))
                except (ValueError, IndexError):
                    continue
    except (OSError, csv.Error) as exc:
        log_warning(f"Failed to parse MangoHud log {path}: {exc}")

    return samples


def analyze_log(path: str, label: str = "Benchmark") -> Optional[BenchmarkResult]:
    """Analyze a MangoHud CSV log and return a BenchmarkResult."""
    samples = _parse_mangohud_csv(path)
    if not samples:
        log_warning(f"No frame samples found in {path}")
        return None

    fps_values = [s.fps for s in samples if s.fps > 0]
    if not fps_values:
        return None

    fps_values.sort()
    count = len(fps_values)
    average_fps = sum(fps_values) / count

    # 1% low: average of the worst 1% of frames
    low_count = max(1, int(count * 0.01))
    one_percent_low = sum(fps_values[:low_count]) / low_count

    min_fps = fps_values[0]
    max_fps = fps_values[-1]

    # Duration from timestamps
    timestamps = [s.timestamp_ms for s in samples]
    duration_sec = (max(timestamps) - min(timestamps)) / 1000.0 if timestamps else 0.0

    result = BenchmarkResult(
        label=label,
        log_path=path,
        average_fps=round(average_fps, 2),
        one_percent_low=round(one_percent_low, 2),
        frame_count=count,
        min_fps=round(min_fps, 2),
        max_fps=round(max_fps, 2),
        duration_sec=round(duration_sec, 2),
    )
    log_info(f"Benchmark analyzed: {result.summary()}")
    return result


def compare(before_path: str, after_path: str,
            before_label: str = "Before",
            after_label: str = "After") -> Optional[Comparison]:
    """Compare two MangoHud logs."""
    before = analyze_log(before_path, before_label)
    after = analyze_log(after_path, after_label)
    if not before or not after:
        return None
    return Comparison(before=before, after=after)
