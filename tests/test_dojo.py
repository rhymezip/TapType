"""Tests for taptype.dojo and taptype.dojo_ui."""

from __future__ import annotations

import curses
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from taptype.dojo import (
    ALLOWED_DRILL_CHARS,
    DOJO_STAGES,
    ERROR_FLASH_DURATION_S,
    FINGER_LABELS,
    FINGER_ORDER,
    LEFT_ROWS,
    RIGHT_ROWS,
    TIMED_DURATION_S,
    WARMUP_DURATION_S,
    DojoSession,
    compute_stars,
    generate_stage_text,
    get_stage,
    is_alternating_word,
    key_finger,
    key_hand,
    next_run_mode,
    step_stage,
    warmup_focus_keys,
    warmup_phase_for_elapsed,
)
from taptype.dojo_ui import (
    GUIDE_MODES,
    MIN_TERM_H,
    MIN_TERM_W,
    draw_dojo_live,
    draw_dojo_result,
    draw_main_menu,
    run_dojo_loop,
    run_main_menu,
    wrap_dojo_lines,
)
from taptype.progress import ProgressStore, StageRecord


class RecordingFakeStdscr:
    """Minimal curses.window double for bounds & rendering verification."""

    def __init__(self, keys: list[int] | None = None, h: int = 24, w: int = 80) -> None:
        self._keys = list(keys or [])
        self._h = h
        self._w = w
        self.writes: list[tuple[int, int, str]] = []
        self.timeouts: list[int] = []

    def timeout(self, ms: int) -> None:
        self.timeouts.append(ms)

    def getmaxyx(self) -> tuple[int, int]:
        return (self._h, self._w)

    def erase(self) -> None:
        self.writes.clear()

    def addstr(self, y: int, x: int, text: str, _attr: int = 0) -> None:
        self.writes.append((y, x, text))

    def refresh(self) -> None:
        pass

    def getch(self) -> int:
        return self._keys.pop(0) if self._keys else ord("Q")


class DojoCurriculumTests(unittest.TestCase):
    def test_qwerty_finger_and_hand_mapping(self) -> None:
        for row in LEFT_ROWS:
            for ch in row:
                self.assertEqual(key_hand(ch), "left")
                self.assertIn(key_finger(ch), FINGER_ORDER)
        for row in RIGHT_ROWS:
            for ch in row:
                self.assertEqual(key_hand(ch), "right")
                self.assertIn(key_finger(ch), FINGER_ORDER)

        self.assertEqual(key_finger(" "), "THUMB")
        self.assertEqual(key_hand(" "), "thumb")
        self.assertEqual(key_finger("f"), "L_INDEX")
        self.assertEqual(key_finger("j"), "R_INDEX")
        self.assertEqual(key_finger(";"), "R_PINKY")
        self.assertIsNone(key_finger("1"))
        self.assertIsNone(key_hand("1"))

    def test_unlocked_curriculum_lookup_and_wraparound(self) -> None:
        self.assertEqual(len(DOJO_STAGES), 13)
        self.assertEqual(DOJO_STAGES[0].id, "00")
        self.assertEqual(DOJO_STAGES[-1].id, "12")

        self.assertEqual(get_stage("warmup").id, "00")
        self.assertEqual(get_stage("0").id, "00")
        self.assertEqual(get_stage("1").id, "01")
        self.assertEqual(get_stage("home").id, "06")
        self.assertEqual(get_stage("alternation").id, "11")
        self.assertEqual(get_stage("full_flow").id, "12")

        with self.assertRaises(ValueError):
            get_stage("99")

        self.assertEqual(step_stage("00", -1).id, "12")
        self.assertEqual(step_stage("12", 1).id, "00")

    def test_generated_text_purity_and_stage_constraints(self) -> None:
        rng = random.Random(42)
        home_set = set("asdfghjkl")
        left_set = {ch for row in LEFT_ROWS for ch in row}
        right_set = {ch for row in RIGHT_ROWS for ch in row}
        top_home = set("qwertyuiopasdfghjkl")
        bottom_home = set("zxcvbnmasdfghjkl")

        for stage in DOJO_STAGES:
            text = generate_stage_text(stage.id, 120, rng)
            self.assertTrue(text)
            self.assertTrue(
                set(text).issubset(ALLOWED_DRILL_CHARS),
                f"invalid chars in stage {stage.id}: {set(text) - ALLOWED_DRILL_CHARS}",
            )

        home_words = generate_stage_text("06", 120, rng).split()
        for w in home_words:
            self.assertTrue(set(w).issubset(home_set), f"non-homerow word {w!r}")

        left_words = generate_stage_text("07", 120, rng).split()
        for w in left_words:
            self.assertTrue(set(w).issubset(left_set), f"non-left word {w!r}")

        right_words = generate_stage_text("08", 120, rng).split()
        for w in right_words:
            self.assertTrue(set(w).issubset(right_set), f"non-right word {w!r}")

        top_words = generate_stage_text("09", 120, rng).split()
        for w in top_words:
            self.assertTrue(set(w).issubset(top_home), f"non-top/home word {w!r}")

        bottom_words = generate_stage_text("10", 120, rng).split()
        for w in bottom_words:
            self.assertTrue(set(w).issubset(bottom_home), f"non-bottom/home word {w!r}")

        alt_words = generate_stage_text("11", 120, rng).split()
        for w in alt_words:
            self.assertTrue(is_alternating_word(w), f"non-alternating word {w!r}")

    def test_adaptive_full_flow_weights_weak_keys(self) -> None:
        rng = random.Random(7)
        text = generate_stage_text("12", 400, rng, weak_keys=frozenset({"z"}))
        words = text.split()
        z_ratio = sum(1 for w in words if "z" in w) / len(words)
        self.assertGreater(z_ratio, 0.02)


class DojoSessionTests(unittest.TestCase):
    def test_strict_progression_error_flash_and_telemetry(self) -> None:
        session = DojoSession(stage_id="01", seed=123)
        target0 = session.current_char
        self.assertIsNotNone(target0)
        assert target0 is not None
        wrong = "x" if target0 != "x" else "y"

        # Wrong key does not advance pos and triggers ~180ms flash
        accepted, ok = session.type_char(wrong, now=10.0)
        self.assertTrue(accepted)
        self.assertFalse(ok)
        self.assertEqual(session.pos, 0)
        self.assertEqual(session.last_error_key, wrong)
        self.assertAlmostEqual(session.error_flash_until, 10.0 + ERROR_FLASH_DURATION_S)

        # Flash expires cleanly on tick
        self.assertFalse(session.tick(10.1))
        self.assertTrue(session.tick(10.2))
        self.assertIsNone(session.last_error_key)
        self.assertEqual(session.error_flash_until, 0.0)

        # Correct key advances pos and clears error flash
        accepted, ok = session.type_char(target0, now=10.3)
        self.assertTrue(accepted)
        self.assertTrue(ok)
        self.assertEqual(session.pos, 1)
        self.assertEqual(session.history_errors, [True])

        # Type remaining chars to finish drill
        t = 10.45
        while not session.finished:
            ch = session.current_char
            assert ch is not None
            _, ok = session.type_char(ch, now=t)
            self.assertTrue(ok)
            t += 0.12

        res = session.final_result()
        self.assertGreater(res.wpm, 0)
        self.assertGreater(res.avg_latency_ms, 0.0)
        self.assertAlmostEqual(res.left_pct + res.right_pct, 100.0, places=1)
        self.assertIn(res.stars, (1, 2, 3))
        self.assertIn(target0, res.heatmap)

    def test_warmup_four_phases_and_completion(self) -> None:
        self.assertEqual(warmup_phase_for_elapsed(0.0)[0], 0)
        self.assertEqual(warmup_phase_for_elapsed(15.0)[0], 1)
        self.assertEqual(warmup_phase_for_elapsed(30.0)[0], 2)
        self.assertEqual(warmup_phase_for_elapsed(45.0)[0], 3)

        session = DojoSession(stage_id="00", seed=5)
        session.start(100.0)
        self.assertTrue(session.started)
        self.assertEqual(session.warmup_phase, 0)

        self.assertTrue(session.tick(116.0))
        self.assertEqual(session.warmup_phase, 1)

        self.assertTrue(session.tick(131.0))
        self.assertEqual(session.warmup_phase, 2)

        self.assertTrue(session.tick(146.0))
        self.assertEqual(session.warmup_phase, 3)

        self.assertTrue(session.tick(100.0 + WARMUP_DURATION_S))
        self.assertTrue(session.finished)
        self.assertEqual(session.remaining, 0.0)

    def test_warmup_progressive_focus_keys_and_phase_text(self) -> None:
        rng = random.Random(11)
        expected_counts = (4, 10, 22, 26)
        for phase_idx, exp_len in enumerate(expected_counts):
            keys = warmup_focus_keys(phase_idx)
            self.assertEqual(len(keys), exp_len)
            allowed = set(keys) | {" "}
            text = generate_stage_text("00", 120, rng, warmup_phase=phase_idx)
            self.assertTrue(set(text).issubset(allowed))

        session = DojoSession(stage_id="00", seed=11)
        self.assertEqual(session.active_focus_keys, warmup_focus_keys(0))
        session.start(10.0)
        session.tick(26.0)
        self.assertEqual(session.active_focus_keys, warmup_focus_keys(1))
        session.tick(41.0)
        self.assertEqual(session.active_focus_keys, warmup_focus_keys(2))
        session.tick(56.0)
        self.assertEqual(session.active_focus_keys, warmup_focus_keys(3))

    def test_timed_and_endless_run_modes(self) -> None:
        # Drill -> timed -> endless -> drill on 06 · home row
        s = DojoSession(stage_id="06", seed=5)
        self.assertEqual(s.run_mode, "drill")
        self.assertEqual(next_run_mode(s.stage, "drill"), "timed")
        self.assertEqual(next_run_mode(s.stage, "timed"), "endless")
        self.assertEqual(next_run_mode(s.stage, "endless"), "drill")

        # Timed mode on 06 · home row counts down 60s and replenishes
        s.reset(run_mode="timed")
        self.assertEqual(s.remaining, TIMED_DURATION_S)
        s.start(100.0)
        self.assertTrue(s.tick(130.0))
        self.assertFalse(s.finished)
        self.assertTrue(s.tick(100.0 + TIMED_DURATION_S))
        self.assertTrue(s.finished)

        # Endless mode never finishes on char count or timer, and finish_now() produces a result
        s.reset(run_mode="endless")
        s.start(200.0)
        t = 200.1
        for _ in range(150):
            ch = s.current_char
            assert ch is not None
            s.type_char(ch, now=t)
            t += 0.1
        self.assertFalse(s.finished)
        self.assertGreater(len(s.text), 150)
        self.assertTrue(s.finish_now(t + 1.0))
        self.assertTrue(s.finished)
        res = s.final_result()
        self.assertEqual(res.correct_keystrokes, 150)

    def test_heatmap_and_stars_classification(self) -> None:
        self.assertEqual(compute_stars(98.0, 40, 50), 3)
        self.assertEqual(compute_stars(92.0, 22, 50), 2)
        self.assertEqual(compute_stars(75.0, 12, 50), 1)
        self.assertEqual(compute_stars(100.0, 0, 0), 0)

        session = DojoSession(stage_id="01", seed=1)
        # Force known key_stats for heatmap classification
        session.text = "fjfj"
        session.type_char("f", now=1.0)
        session.type_char("j", now=1.1)  # 100ms -> fast
        session.type_char("f", now=1.2)  # 100ms -> fast
        # slow + error on 'j'
        session.type_char("x", now=1.3)
        session.type_char("x", now=1.4)
        session.type_char("j", now=1.8)  # 600ms + 2 misses
        heatmap = session.compute_heatmap()
        self.assertEqual(heatmap["f"], "good")
        self.assertEqual(heatmap["j"], "bad")


class DojoUiTests(unittest.TestCase):
    def _assert_no_overflow(self, writes: list[tuple[int, int, str]], h: int, w: int) -> None:
        for y, x, txt in writes:
            self.assertGreaterEqual(y, 0)
            self.assertLess(y, h)
            self.assertGreaterEqual(x, 0)
            self.assertLessEqual(x + len(txt), w, f"overflow {txt!r} at ({y},{x}) for {w}x{h}")
            if y == h - 1:
                self.assertLess(x + len(txt), w, f"wrote bottom-right cell at {w}x{h}")

    def test_main_menu_inward_triangles_and_bounds(self) -> None:
        for h, w in ((MIN_TERM_H, MIN_TERM_W), (24, 80)):
            scr = RecordingFakeStdscr(h=h, w=w)
            draw_main_menu(scr, h, w, selected_idx=0, muted=False)
            self._assert_no_overflow(scr.writes, h, w)
            rendered = " ".join(t for _, _, t in scr.writes)
            self.assertIn("▶", rendered)
            self.assertIn("◀", rendered)
            self.assertIn("L E A R N", rendered)
            self.assertIn("PRACTICE", rendered)

            # Verify ▶ is to the left of ◀ on the same row
            tri_rows = [
                (y, x, t) for y, x, t in scr.writes if t in ("▶", "◀")
            ]
            self.assertEqual(len(tri_rows), 2)
            self.assertEqual(tri_rows[0][0], tri_rows[1][0])
            self.assertLess(tri_rows[0][1], tri_rows[1][1])

    def test_dojo_live_and_result_bounds_narrow_and_wide(self) -> None:
        session = DojoSession(stage_id="00", seed=9)
        session.start(1.0)
        session.type_char(session.current_char or "f", now=1.1)
        rec = StageRecord(best_stars=2, best_acc=94.0, best_wpm=32, completions=1)

        for h, w in ((MIN_TERM_H, MIN_TERM_W), (20, 80), (24, 80), (36, 120)):
            for guide in GUIDE_MODES:
                for rmode in ("timed", "endless"):
                    session.reset(new_stage_id="00", seed=9, run_mode=rmode)
                    session.start(1.0)
                    session.type_char(session.current_char or "f", now=1.1)
                    # Also exercise error flash state
                    session.type_char("z" if session.current_char != "z" else "x", now=1.15)
                    scr = RecordingFakeStdscr(h=h, w=w)
                    draw_dojo_live(scr, h, w, session, rec, guide_mode=guide, muted=False)
                    self._assert_no_overflow(scr.writes, h, w)

            drill_s = DojoSession(stage_id="06", seed=9, run_mode="drill")
            drill_s.start(1.0)
            drill_s.type_char(drill_s.current_char or "a", now=1.1)
            scr_drill = RecordingFakeStdscr(h=h, w=w)
            draw_dojo_live(scr_drill, h, w, drill_s, rec, guide_mode="masked", muted=False)
            self._assert_no_overflow(scr_drill.writes, h, w)

            res = session.final_result()
            scr_res = RecordingFakeStdscr(h=h, w=w)
            draw_dojo_result(scr_res, h, w, res, is_new_best=True)
            self._assert_no_overflow(scr_res.writes, h, w)
            res_text = " ".join(t for _, _, t in scr_res.writes)
            self.assertIn("NEW BEST", res_text)
            self.assertIn("wpm", res_text)
            self.assertIn("L", res_text)
            if h >= 18:
                self.assertIn("±", res_text)

    def test_wrap_dojo_lines_word_boundaries_and_coverage(self) -> None:
        text = "ask dad fall flask salad glass flash"
        lines = wrap_dojo_lines(text, 14)
        self.assertEqual(lines[0][0], 0)
        self.assertEqual(lines[-1][1], len(text))
        reconstructed = ""
        for idx, (s, e) in enumerate(lines):
            self.assertLessEqual(e - s, 14)
            reconstructed += text[s:e]
            if idx > 0:
                self.assertEqual(s, lines[idx - 1][1])
        self.assertEqual(reconstructed, text)

        # Long single word falls back cleanly without exceeding max_w
        long_lines = wrap_dojo_lines("abcdefghij klm", 5)
        for s, e in long_lines:
            self.assertLessEqual(e - s, 5)
        self.assertEqual("".join("abcdefghij klm"[s:e] for s, e in long_lines), "abcdefghij klm")

    def test_borderless_practice_style_masking_and_finger_label(self) -> None:
        session = DojoSession(stage_id="01", seed=4)
        session.start(1.0)

        # Masked mode on 80x24: borderless keyboard, no box chars or thick blocks
        scr_masked = RecordingFakeStdscr(h=24, w=80)
        draw_dojo_live(scr_masked, 24, 80, session, StageRecord(), guide_mode="masked")
        all_text = "".join(t for _, _, t in scr_masked.writes)
        for forbidden in ("┌", "┐", "└", "┘", "│", "╭", "╰", "███", "▄▄▄", "○"):
            self.assertNotIn(forbidden, all_text, f"found {forbidden!r} in borderless UI")

        # Only 'f' and 'j' appear in keyboard rows; other keys are masked as ' · '
        kb_rows = sorted({y for y, _, t in scr_masked.writes if t == " · "})
        self.assertEqual(len(kb_rows), 3)
        kb_writes = [t for y, _, t in scr_masked.writes if y in kb_rows]
        kb_chars = "".join(kb_writes)
        self.assertIn("f", kb_chars)
        self.assertIn("j", kb_chars)
        self.assertIn("·", kb_chars)
        for hidden in ("q", "w", "z", "p"):
            self.assertNotIn(f" {hidden} ", kb_writes)

        # Single clean lowercase finger label right below the keyboard
        y_finger = kb_rows[-1] + 2
        finger_txt = "".join(t for y, _, t in scr_masked.writes if y == y_finger)
        expected_lbl = FINGER_LABELS[session.current_finger or "L_INDEX"]
        self.assertEqual(finger_txt, expected_lbl)

        # Calm live status line on row 20 (no wpm or ±)
        tel_text = " ".join(t for y, _, t in scr_masked.writes if y == 20)
        self.assertNotIn("wpm", tel_text)
        self.assertNotIn("±", tel_text)
        self.assertIn("acc", tel_text)

        # Full mode shows all keys
        scr_full = RecordingFakeStdscr(h=24, w=80)
        draw_dojo_live(scr_full, 24, 80, session, StageRecord(), guide_mode="full")
        full_kb_writes = [t for y, _, t in scr_full.writes if y in kb_rows]
        self.assertIn(" q ", full_kb_writes)
        self.assertIn(" ; ", full_kb_writes)

        # Blind mode hides keyboard and finger label while keeping multi-line text
        scr_blind = RecordingFakeStdscr(h=24, w=80)
        draw_dojo_live(scr_blind, 24, 80, session, StageRecord(), guide_mode="blind")
        blind_text = "".join(t for _, _, t in scr_blind.writes)
        self.assertNotIn("left index", blind_text)
        self.assertNotIn("right index", blind_text)
        self.assertIn(session.text[0], blind_text)

    def test_run_main_menu_and_dojo_loop_interactions(self) -> None:
        scr = RecordingFakeStdscr(keys=[curses.KEY_RIGHT, ord("M"), 10])
        with patch("taptype.dojo_ui.sound.play_click") as mock_click, patch(
            "taptype.dojo_ui.sound.set_mute"
        ) as mock_mute:
            choice, muted = run_main_menu(scr, muted=False)
        self.assertEqual(choice, "practice")
        self.assertTrue(muted)
        mock_mute.assert_called_once_with(True)
        self.assertGreaterEqual(mock_click.call_count, 2)

        with tempfile.TemporaryDirectory() as tmp:
            store = ProgressStore(Path(tmp) / "progress.json")
            # Step right to 01, toggle G (full), toggle T (timed -> endless), start with 'f',
            # press Enter to finish endless mode -> results screen, then Esc to menu.
            dojo_scr = RecordingFakeStdscr(
                keys=[curses.KEY_RIGHT, ord("G"), ord("T"), ord("T"), ord("f"), 10, 27]
            )
            with patch("taptype.dojo_ui.sound.play_click"), patch(
                "taptype.dojo_ui.sound.play_error"
            ), patch("taptype.dojo_ui.sound.set_mute"):
                action, _, stage_id = run_dojo_loop(
                    dojo_scr, initial_stage_id="00", progress=store, muted=False
                )
            self.assertEqual(action, "menu")
            self.assertEqual(stage_id, "01")
            self.assertEqual(store.get("01").completions, 1)
