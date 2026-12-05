"""Fault-tolerant local JSON progress persistence for Dojo stages."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .dojo import DojoResult

DEFAULT_PROGRESS_PATH: Path = Path.home() / ".config" / "taptype" / "progress.json"


@dataclass
class StageRecord:
    """Best recorded metrics for a single Dojo stage."""

    best_stars: int = 0
    best_acc: float = 0.0
    best_wpm: int = 0
    best_latency_ms: float = 0.0
    completions: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> StageRecord:
        """Safely construct a StageRecord from untrusted JSON mapping."""
        try:
            stars = max(0, min(3, int(data.get("best_stars", 0))))
        except (TypeError, ValueError):
            stars = 0
        try:
            acc = max(0.0, min(100.0, float(data.get("best_acc", 0.0))))
        except (TypeError, ValueError):
            acc = 0.0
        try:
            wpm = max(0, int(data.get("best_wpm", 0)))
        except (TypeError, ValueError):
            wpm = 0
        try:
            lat = max(0.0, float(data.get("best_latency_ms", 0.0)))
        except (TypeError, ValueError):
            lat = 0.0
        try:
            completions = max(0, int(data.get("completions", 0)))
        except (TypeError, ValueError):
            completions = 0
        return cls(
            best_stars=stars,
            best_acc=acc,
            best_wpm=wpm,
            best_latency_ms=lat,
            completions=completions,
        )


class ProgressStore:
    """Read and write per-stage Dojo progress to JSON, degrading silently on I/O errors."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path: Path = path if path is not None else DEFAULT_PROGRESS_PATH
        self._records: Dict[str, StageRecord] = {}
        self.load()

    def load(self) -> None:
        """Load progress from disk if present and valid; ignore missing/corrupt files."""
        self._records = {}
        try:
            if not self.path.exists():
                return
            raw = self.path.read_text(encoding="utf-8")
            payload = json.loads(raw)
        except (OSError, ValueError, UnicodeDecodeError):
            return

        if not isinstance(payload, dict):
            return
        stages = payload.get("stages")
        if not isinstance(stages, dict):
            return
        for stage_id, item in stages.items():
            if isinstance(stage_id, str) and isinstance(item, dict):
                self._records[stage_id] = StageRecord.from_dict(item)

    def get(self, stage_id: str) -> StageRecord:
        """Return the stored StageRecord for `stage_id` (or an empty default)."""
        return self._records.get(stage_id, StageRecord())

    def all_records(self) -> Dict[str, StageRecord]:
        """Return a shallow copy of all stage records."""
        return dict(self._records)

    def record_result(self, result: DojoResult) -> Tuple[StageRecord, bool]:
        """Update bests for `result.stage_id`, persist to disk, and return (record, is_new_best)."""
        prev = self.get(result.stage_id)
        is_new_best = (
            prev.completions == 0
            or result.stars > prev.best_stars
            or result.wpm > prev.best_wpm
            or result.accuracy > prev.best_acc
        )
        if result.avg_latency_ms > 0.0:
            if prev.best_latency_ms <= 0.0:
                best_lat = result.avg_latency_ms
            else:
                best_lat = min(prev.best_latency_ms, result.avg_latency_ms)
        else:
            best_lat = prev.best_latency_ms

        updated = StageRecord(
            best_stars=max(prev.best_stars, result.stars),
            best_acc=max(prev.best_acc, result.accuracy),
            best_wpm=max(prev.best_wpm, result.wpm),
            best_latency_ms=round(best_lat, 1),
            completions=prev.completions + 1,
        )
        self._records[result.stage_id] = updated
        self.save()
        return updated, is_new_best

    def save(self) -> bool:
        """Write progress JSON atomically. Returns True on success, False on I/O failure."""
        payload = {
            "version": 1,
            "stages": {sid: asdict(rec) for sid, rec in sorted(self._records.items())},
        }
        serialized = json.dumps(payload, indent=2, sort_keys=True) + "\n"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
            try:
                tmp_path.write_text(serialized, encoding="utf-8")
                os.replace(str(tmp_path), str(self.path))
            except OSError:
                if tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass
                self.path.write_text(serialized, encoding="utf-8")
            return True
        except OSError:
            return False
