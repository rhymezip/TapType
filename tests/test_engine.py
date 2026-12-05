"""Tests for taptype.engine."""

from __future__ import annotations

import unittest

from taptype.engine import (
    INITIAL_WORDS,
    MAX_EXTRA_CHARS,
    MODES,
    REPLENISH_BATCH,
    REPLENISH_THRESHOLD,
    TypingSession,
    build_lines,
    compute_final_stats,
    visible_correct_chars,
)
from taptype.modes import get_mode, get_submode
from taptype.words import WORDS, WORDS_5K, WORDS_200


def _fixed_words(n: int) -> list[str]:
    base = ["the", "quick", "brown", "fox", "jumps"]
    return [base[i % len(base)] for i in range(n)]


class EngineTests(unittest.TestCase):
    def test_session_init_and_reset(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        self.assertEqual(session.mode_idx, 0)
        self.assertEqual(session.duration, MODES[0])
        self.assertEqual(len(session.words), INITIAL_WORDS)
        self.assertEqual(len(session.inputs), INITIAL_WORDS)
        self.assertFalse(session.started)
        self.assertFalse(session.finished)

        session.type_char("t", now=10.0)
        self.assertTrue(session.started)
        session.reset(new_mode_idx=1)
        self.assertEqual(session.mode_idx, 1)
        self.assertEqual(session.duration, MODES[1])
        self.assertFalse(session.started)
        self.assertEqual(session.cur_word, 0)
        self.assertEqual(session.total_keystrokes, 0)

    def test_type_char_backspace_and_clear_word(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        self.assertFalse(session.backspace())
        self.assertFalse(session.clear_word())

        self.assertEqual(session.type_char("t", now=1.0), (True, True))
        self.assertEqual(session.type_char("x", now=1.1), (True, False))
        self.assertEqual(session.inputs[0], "tx")
        self.assertEqual(session.total_keystrokes, 2)
        self.assertEqual(session.correct_keystrokes, 1)

        self.assertTrue(session.backspace())
        self.assertEqual(session.inputs[0], "t")
        self.assertTrue(session.clear_word())
        self.assertEqual(session.inputs[0], "")
        self.assertFalse(session.backspace())

    def test_backspace_crosses_word_only_on_error_or_incomplete(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        # Word 0 ("the") typed correctly -> locked
        for ch in "the":
            session.type_char(ch, now=1.0)
        self.assertTrue(session.advance_word(now=1.1))
        self.assertFalse(session.backspace())
        self.assertEqual(session.cur_word, 1)

        # Word 1 ("quick") typed with error -> backspace returns to word 1
        for ch in "qux":
            session.type_char(ch, now=1.2)
        self.assertTrue(session.advance_word(now=1.3))
        self.assertEqual(session.cur_word, 2)
        self.assertTrue(session.backspace())
        self.assertEqual(session.cur_word, 1)
        self.assertEqual(session.inputs[1], "qux")

    def test_max_extra_chars_cap(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        word_len = len(session.words[0])  # "the" -> 3
        for i in range(word_len + MAX_EXTRA_CHARS):
            accepted, _ = session.type_char("a", now=1.0 + i * 0.01)
            self.assertTrue(accepted)
        self.assertEqual(session.type_char("a", now=2.0), (False, False))

    def test_advance_word_and_replenish(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        # Cannot advance on empty current word
        self.assertFalse(session.advance_word(now=1.0))

        for ch in "the":
            session.type_char(ch, now=1.0)
        self.assertTrue(session.advance_word(now=1.2))
        self.assertEqual(session.cur_word, 1)
        self.assertEqual(session.correct_keystrokes, 4)  # 3 chars + 1 space

        # Advance until replenish threshold triggers
        initial_version = session.words_version
        target = INITIAL_WORDS - REPLENISH_THRESHOLD
        while session.cur_word < target:
            session.type_char("a", now=2.0)
            session.advance_word(now=2.1)

        self.assertEqual(len(session.words), INITIAL_WORDS + REPLENISH_BATCH)
        self.assertEqual(len(session.inputs), len(session.words))
        self.assertGreater(session.words_version, initial_version)

    def test_tick_records_history_and_finishes(self) -> None:
        session = TypingSession(word_generator=_fixed_words)
        for ch in "the":
            session.type_char(ch, now=100.0)

        self.assertTrue(session.tick(101.0))
        self.assertEqual(len(session.wpm_history), 1)
        self.assertEqual(len(session.raw_history), 1)
        self.assertFalse(session.finished)

        self.assertTrue(session.tick(100.0 + session.duration))
        self.assertTrue(session.finished)
        self.assertEqual(session.remaining, 0.0)
        self.assertFalse(session.tick(200.0))
        self.assertEqual(session.type_char("q", now=200.0), (False, False))

    def test_compute_final_stats_empty_and_mixed(self) -> None:
        empty = compute_final_stats(["the", "quick"], ["", ""], cur_word=0, elapsed=10.0)
        self.assertEqual(empty.wpm, 0)
        self.assertEqual(empty.raw, 0)
        self.assertEqual(empty.acc, 100.0)
        self.assertEqual(empty.chars_str, "0/0")

        # Word 0: "the" -> "the" (3 correct + 1 correct space)
        # Word 1: "quick" -> "quxckz" (4 correct, 1 incorrect, 1 extra, 0 missed, 0 correct space)
        # Word 2 (partial): "brown" -> "br" (2 correct, 3 missed)
        stats = compute_final_stats(
            ["the", "quick", "brown"],
            ["the", "quxckz", "br"],
            cur_word=2,
            elapsed=60.0,
        )
        self.assertEqual(stats.correct_chars, 9)
        self.assertEqual(stats.incorrect_chars, 1)
        self.assertEqual(stats.extra_chars, 1)
        self.assertEqual(stats.missed_chars, 3)
        self.assertEqual(stats.correct_spaces, 1)
        self.assertEqual(stats.total_spaces, 2)
        self.assertEqual(stats.raw_chars, 16)
        self.assertEqual(stats.wpm, 2)  # (9 + 1) / 5 / 1.0 = 2
        self.assertEqual(stats.raw, 3)  # round(16 / 5 / 1.0) = 3
        self.assertEqual(stats.acc, 81.8)  # round(9 / 11 * 100, 1)
        self.assertEqual(stats.chars_str, "10/16")

    def test_visible_correct_chars(self) -> None:
        self.assertEqual(
            visible_correct_chars(["the", "quick", "fox"], ["the", "qux", "f"], cur_word=2),
            7,  # "the" (3+1) + "qu" (2, no space since not exact) + "f" (1) = 7
        )

    def test_build_lines_wrapping(self) -> None:
        words = ["alpha", "beta", "gamma", "superlongword"]
        lines = build_lines(words, available_w=10)
        # "alpha beta" = 5 + 1 + 4 = 10 -> fits on line 0
        # "gamma" = 5 -> line 1
        # "superlongword" = 13 (> 10) -> own line 2
        self.assertEqual(lines, [[0, 1], [2], [3]])

    def test_session_code_mode_and_replenish(self) -> None:
        session = TypingSession(mode_id="code", submode_id="python")
        py_set = set(get_submode("code", "python").words)
        self.assertEqual(session.mode_id, "code")
        self.assertEqual(session.submode_id, "python")
        self.assertEqual(session.active_mode, get_mode("code"))
        self.assertEqual(session.active_submode, get_submode("code", "python"))
        self.assertEqual(len(session.words), INITIAL_WORDS)
        self.assertTrue(set(session.words).issubset(py_set))

        # Replenishing draws from the active sub-mode pool too
        target = INITIAL_WORDS - REPLENISH_THRESHOLD
        while session.cur_word < target:
            session.type_char("a", now=1.0)
            session.advance_word(now=1.1)
        self.assertEqual(len(session.words), INITIAL_WORDS + REPLENISH_BATCH)
        self.assertTrue(set(session.words).issubset(py_set))

    def test_cycle_mode_step_submode_and_per_mode_memory(self) -> None:
        session = TypingSession()
        self.assertEqual(session.mode_id, "english")
        self.assertEqual(session.submode_id, "standard")
        self.assertTrue(set(session.words).issubset(set(WORDS_200)))

        # Step english sub-mode: standard -> 5k -> standard
        sub1 = session.step_submode(1)
        self.assertEqual(sub1.id, "5k")
        self.assertEqual(session.submode_id, "5k")
        self.assertTrue(set(session.words).issubset(set(WORDS_5K)))

        session.type_char("t", now=5.0)
        self.assertTrue(session.started)
        prev_version = session.words_version

        # Cycle main mode english -> code (defaults to 'all')
        nxt_mode = session.cycle_mode()
        self.assertEqual(nxt_mode.id, "code")
        self.assertEqual(session.mode_id, "code")
        self.assertEqual(session.submode_id, "all")
        self.assertFalse(session.started)
        self.assertEqual(session.cur_word, 0)
        self.assertEqual(session.total_keystrokes, 0)
        self.assertGreater(session.words_version, prev_version)
        self.assertTrue(set(session.words).issubset(set(get_submode("code", "all").words)))

        # Step code sub-mode forward to python and backward with wrap-around
        self.assertEqual(session.step_submode(1).id, "python")
        self.assertEqual(session.submode_id, "python")
        self.assertTrue(set(session.words).issubset(set(get_submode("code", "python").words)))
        self.assertEqual(session.step_submode(-1).id, "all")
        self.assertEqual(session.step_submode(-1).id, "sql")
        self.assertEqual(session.step_submode(1).id, "all")
        self.assertEqual(session.step_submode(1).id, "python")

        # Cycling back to english restores '5k', and cycling back to code restores 'python'
        self.assertEqual(session.cycle_mode().id, "english")
        self.assertEqual(session.submode_id, "5k")
        self.assertEqual(session.cycle_mode().id, "code")
        self.assertEqual(session.submode_id, "python")

        session.reset(new_mode_id="english", new_submode_id="standard")
        self.assertEqual((session.mode_id, session.submode_id), ("english", "standard"))
        self.assertTrue(set(session.words).issubset(set(WORDS)))

        with self.assertRaises(ValueError):
            session.reset(new_mode_id="unknown")
        with self.assertRaises(ValueError):
            session.reset(new_mode_id="english", new_submode_id="python")

    def test_typing_code_words_and_printable_ascii_tokens(self) -> None:
        # Lowercase code tokens from CODE_WORDS
        tokens = ["usestate", "flatlist", "printf", "malloc", "select", "goroutine"]
        session = TypingSession(
            mode_id="code",
            submode_id="python",
            word_generator=lambda n: (tokens * ((n // len(tokens)) + 1))[:n],
        )
        for idx, tok in enumerate(tokens):
            for ch in tok:
                accepted, correct = session.type_char(ch, now=1.0 + idx)
                self.assertEqual((accepted, correct), (True, True))
            self.assertTrue(session.advance_word(now=1.5 + idx))

        stats = session.final_stats()
        self.assertEqual(stats.mode_id, "code")
        self.assertEqual(stats.mode_label, "code")
        self.assertEqual(stats.submode_id, "python")
        self.assertEqual(stats.submode_label, "python")
        self.assertEqual(stats.mode_display, "code · python")
        self.assertEqual(stats.acc, 100.0)

        # Engine also cleanly accepts uppercase, underscores, dots, colons, and symbols
        symbol_tokens = ["std::vector", "FlatList", "console.log", "use_state", "#define", "$var"]
        sym_session = TypingSession(
            word_generator=lambda n: (symbol_tokens * ((n // len(symbol_tokens)) + 1))[:n]
        )
        for idx, tok in enumerate(symbol_tokens):
            for ch in tok:
                accepted, correct = sym_session.type_char(ch, now=2.0 + idx)
                self.assertEqual((accepted, correct), (True, True), f"failed on {ch!r} in {tok!r}")
            self.assertTrue(sym_session.advance_word(now=2.5 + idx))

        # Control chars, spaces, multi-char strings, and non-ASCII are rejected by type_char
        for bad in ("", "ab", " ", "\n", "\x1b", "é"):
            self.assertEqual(sym_session.type_char(bad, now=10.0), (False, False))

    def test_compute_final_stats_tracks_mode_metadata(self) -> None:
        stats = compute_final_stats(
            ["async", "await"],
            ["async", "await"],
            cur_word=2,
            elapsed=12.0,
            mode_id="code",
            submode_id="python",
        )
        self.assertEqual(stats.mode_id, "code")
        self.assertEqual(stats.mode_label, "code")
        self.assertEqual(stats.submode_id, "python")
        self.assertEqual(stats.submode_label, "python")
        self.assertEqual(stats.mode_display, "code · python")

        empty_code = compute_final_stats(["async"], [""], cur_word=0, elapsed=0.0, mode_id="code")
        self.assertEqual(empty_code.mode_id, "code")
        self.assertEqual(empty_code.mode_label, "code")
        self.assertEqual(empty_code.submode_id, "all")
        self.assertEqual(empty_code.submode_label, "all")
