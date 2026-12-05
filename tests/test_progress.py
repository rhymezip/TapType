"""Tests for taptype.progress."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from taptype.dojo import DojoResult
from taptype.progress import ProgressStore, StageRecord


def _sample_result(
    stage_id: str = "01",
    *,
    acc: float = 95.0,
    wpm: int = 35,
    stars: int = 2,
    avg_lat: float = 160.0,
) -> DojoResult:
    return DojoResult(
        stage_id=stage_id,
        stage_title=f"{stage_id} · test",
        accuracy=acc,
        wpm=wpm,
        avg_latency_ms=avg_lat,
        cadence_jitter_ms=15.0,
        left_pct=50.0,
        right_pct=50.0,
        stars=stars,
        correct_keystrokes=80,
        error_keystrokes=4,
        elapsed=25.0,
        heatmap={"f": "good", "j": "good"},
        per_key={"f": (40, 0, 150.0), "j": (40, 4, 170.0)},
    )


class ProgressStoreTests(unittest.TestCase):
    def test_missing_file_starts_empty_and_roundtrips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "progress.json"
            store = ProgressStore(path)
            self.assertEqual(store.get("01"), StageRecord())

            rec1, best1 = store.record_result(
                _sample_result("01", acc=92.0, wpm=25, stars=2, avg_lat=180.0)
            )
            self.assertTrue(best1)
            self.assertEqual(rec1.best_stars, 2)
            self.assertEqual(rec1.completions, 1)
            self.assertTrue(path.exists())

            # Lower score does not overwrite bests, but increments completions
            rec2, best2 = store.record_result(
                _sample_result("01", acc=80.0, wpm=15, stars=1, avg_lat=220.0)
            )
            self.assertFalse(best2)
            self.assertEqual(rec2.best_stars, 2)
            self.assertEqual(rec2.best_wpm, 25)
            self.assertEqual(rec2.best_latency_ms, 180.0)
            self.assertEqual(rec2.completions, 2)

            # Higher score updates bests and persists to disk
            rec3, best3 = store.record_result(
                _sample_result("01", acc=98.0, wpm=42, stars=3, avg_lat=130.0)
            )
            self.assertTrue(best3)
            self.assertEqual(rec3.best_stars, 3)
            self.assertEqual(rec3.best_wpm, 42)
            self.assertEqual(rec3.best_latency_ms, 130.0)

            reloaded = ProgressStore(path)
            self.assertEqual(reloaded.get("01"), rec3)

    def test_corrupt_json_recovers_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            path.write_text("{not valid json", encoding="utf-8")
            store = ProgressStore(path)
            self.assertEqual(store.all_records(), {})

            # Non-dict JSON also ignored safely
            path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
            store2 = ProgressStore(path)
            self.assertEqual(store2.all_records(), {})

    def test_unwritable_path_falls_back_to_in_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            store = ProgressStore(path)
            with patch.object(Path, "mkdir", side_effect=PermissionError("read-only")):
                rec, is_best = store.record_result(_sample_result("06", acc=97.0, wpm=40, stars=3))
                self.assertTrue(is_best)
                self.assertEqual(rec.best_stars, 3)
                self.assertFalse(store.save())
                self.assertEqual(store.get("06").best_wpm, 40)
