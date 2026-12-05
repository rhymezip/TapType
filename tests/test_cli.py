"""Tests for taptype CLI entry points and TUI mode/key handling."""

from __future__ import annotations

import curses
import io
import locale
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from taptype import __version__
from taptype.app import (
    MIN_TERM_H,
    MIN_TERM_W,
    _build_parser,
    _draw_footer,
    _draw_header,
    _draw_result,
    _event_loop,
    _is_typing_protected,
    main,
)
from taptype.engine import FinalStats, TypingSession
from taptype.modes import DEFAULT_MODE_ID, get_mode, get_submode, mode_ids

REPO_ROOT = Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def test_help_and_version_flags(self) -> None:
        for flag in ("--help", "-h", "help"):
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
                main([flag])
            self.assertEqual(ctx.exception.code, 0)
            self.assertIn("taptype", buf.getvalue())

        for flag in ("--version", "-v", "version"):
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
                main([flag])
            self.assertEqual(ctx.exception.code, 0)
            self.assertIn(__version__, buf.getvalue())

    def test_module_cli_smoke(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT)
        res = subprocess.run(
            [sys.executable, "-m", "taptype", "--version"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn(__version__, res.stdout)

    def test_main_script_smoke(self) -> None:
        res = subprocess.run(
            [sys.executable, str(REPO_ROOT / "main.py"), "--version"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn(__version__, res.stdout)

    def test_cli_mode_flag_parsing_and_validation(self) -> None:
        parser = _build_parser()
        default_args = parser.parse_args([])
        self.assertEqual(default_args.mode, DEFAULT_MODE_ID)
        self.assertIsNone(default_args.submode)

        for argv, expected_mode, expected_sub in (
            (["--mode", "code"], "code", None),
            (["-m", "code", "-s", "python"], "code", "python"),
            (["--mode=CODE:SWIFT"], "code:swift", None),
            (["--mode", "  CoDe ", "--submode", " C++ "], "code", "c++"),
            (["--mode=ENGLISH:5K"], "english:5k", None),
        ):
            parsed = parser.parse_args(argv)
            self.assertEqual(parsed.mode, expected_mode)
            self.assertEqual(parsed.submode, expected_sub)

        for bad_argv in (
            ["--mode", "invalid_mode"],
            ["--mode", "code:unknown"],
            ["--mode", "english", "--submode", "python"],
            ["--mode", "code:python", "--submode", "swift"],
        ):
            err_buf = io.StringIO()
            with redirect_stderr(err_buf), self.assertRaises(SystemExit) as ctx:
                main(bad_argv)
            self.assertEqual(ctx.exception.code, 2)

        help_buf = io.StringIO()
        with redirect_stdout(help_buf), self.assertRaises(SystemExit) as ctx:
            main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        help_text = help_buf.getvalue()
        self.assertIn("--mode", help_text)
        self.assertIn("--submode", help_text)
        for mode_id in mode_ids():
            self.assertIn(mode_id, help_text)

    def test_main_passes_selected_mode_and_submode_to_curses_wrapper(self) -> None:
        cases = (
            ([], "english", "standard", "menu", None),
            (["--mode", "code"], "code", "all", "practice", None),
            (["--mode", "code:python"], "code", "python", "practice", None),
            (["-m", "code", "-s", "swift"], "code", "swift", "practice", None),
            (["--mode", "english:5k"], "english", "5k", "practice", None),
            (["--mode", "normal"], "english", "standard", "practice", None),
            (["--mode", "english5k"], "english", "5k", "practice", None),
            (["-s", "5k"], "english", "5k", "practice", None),
            (["--learn"], "english", "standard", "learn", "00"),
            (["--learn", "warmup"], "english", "standard", "learn", "00"),
            (["--learn", "01"], "english", "standard", "learn", "01"),
        )
        for argv, exp_mode, exp_sub, exp_screen, exp_stage in cases:
            with patch("taptype.app.curses.wrapper") as mock_wrapper:
                with patch("taptype.app.sound.shutdown"):
                    rc = main(argv)
            self.assertEqual(rc, 0)
            self.assertEqual(mock_wrapper.call_count, 1)
            self.assertEqual(mock_wrapper.call_args.args[1:], (exp_mode, exp_sub))
            self.assertEqual(mock_wrapper.call_args.kwargs.get("start_screen"), exp_screen)
            self.assertEqual(mock_wrapper.call_args.kwargs.get("learn_stage"), exp_stage)

        for bad_learn_argv in (
            ["--learn", "99"],
            ["--learn", "--mode", "code"],
            ["--learn", "01", "-s", "5k"],
        ):
            err_buf = io.StringIO()
            with redirect_stderr(err_buf), self.assertRaises(SystemExit) as ctx:
                main(bad_learn_argv)
            self.assertEqual(ctx.exception.code, 2)

    def test_typing_protection_prevents_shortcut_hijack(self) -> None:
        # Pure lowercase word: shortcuts Q/M/C/1/2 are NOT hijacked,
        # while characters present in target word (e.g. 'c' in 'async') are protected.
        session = TypingSession(mode_id="code", word_generator=lambda n: ["async"] * n)
        self.assertFalse(_is_typing_protected(session, "C"))
        session.type_char("a", now=1.0)
        self.assertTrue(session.started)
        self.assertFalse(_is_typing_protected(session, "C"))
        self.assertFalse(_is_typing_protected(session, "Q"))
        self.assertFalse(_is_typing_protected(session, "M"))
        self.assertTrue(_is_typing_protected(session, "c"))

        # Mixed-case / symbol word: Q/M/C/1/2 must defer to typing mid-test
        sym_session = TypingSession(word_generator=lambda n: ["FlatList"] * n)
        self.assertFalse(_is_typing_protected(sym_session, "Q"))  # not started yet
        sym_session.type_char("F", now=1.0)
        for key in ("Q", "M", "C", "1", "2", "L"):
            self.assertTrue(_is_typing_protected(sym_session, key))

        # Finished session: shortcuts are active again
        sym_session.finished = True
        self.assertFalse(_is_typing_protected(sym_session, "Q"))

    def test_event_loop_mode_switching_and_code_typing(self) -> None:
        class FakeStdscr:
            def __init__(self, keys: list[int], h: int = 24, w: int = 80) -> None:
                self._keys = list(keys)
                self._h = h
                self._w = w
                self.writes: list[tuple[int, int, str]] = []

            def timeout(self, _ms: int) -> None:
                pass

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

        # Cycle english -> code ('C'), step submode -> python (KEY_RIGHT),
        # switch back to english (Shift+Tab) -> 5k ('S'), switch back to code ('C')
        # verifying 'python' was remembered, step left -> all, step right -> python,
        # then type a valid code token ("print") and quit with 'Q'.
        keys = [
            ord("C"),
            curses.KEY_RIGHT,
            curses.KEY_BTAB,
            ord("S"),
            ord("C"),
            curses.KEY_LEFT,
            curses.KEY_RIGHT,
            *[ord(ch) for ch in "print"],
            32,  # space
            ord("Q"),
        ]
        scr = FakeStdscr(keys)
        with patch("taptype.app.sound.play_click") as mock_click, patch(
            "taptype.app.sound.play_error"
        ) as mock_error, patch("taptype.app.sound.set_mute"), patch(
            "taptype.engine.generate_sequence", side_effect=lambda n, pool=None: ["print"] * n
        ):
            _event_loop(scr, initial_mode_id="english", initial_submode_id="standard")

        rendered = " ".join(txt for _, _, txt in scr.writes)
        self.assertIn("code · python", rendered)
        self.assertIn("sub", rendered)
        clicked_keys = [c.kwargs.get("key") for c in mock_click.call_args_list]
        self.assertEqual(clicked_keys, ["p", "r", "i", "n", "t", " "])
        mock_error.assert_not_called()

        # Verify Shift+Tab / S into english · 5k renders "english · 5k" on 80x24
        scr_5k = FakeStdscr([ord("S"), ord("Q")])
        with patch("taptype.app.sound.set_mute"):
            _event_loop(scr_5k, initial_mode_id="english", initial_submode_id="standard")
        self.assertIn("english · 5k", " ".join(txt for _, _, txt in scr_5k.writes))

        # Verify uppercase shortcut keys Q/M/C/S do not hijack typing mid-word on mixed-case tokens
        sym_keys = [*[ord(ch) for ch in "FlatQMCS12"], 32, ord("Q")]
        sym_scr = FakeStdscr(sym_keys)
        with patch("taptype.app.sound.play_click") as mock_click2, patch(
            "taptype.app.sound.play_error"
        ) as mock_error2, patch("taptype.app.sound.set_mute") as mock_mute2, patch(
            "taptype.engine.generate_sequence",
            side_effect=lambda n, pool=None: ["FlatQMCS12", *["print"] * max(0, n - 1)],
        ):
            _event_loop(sym_scr, initial_mode_id="code", initial_submode_id="all")

        self.assertEqual(
            [c.kwargs.get("key") for c in mock_click2.call_args_list],
            ["F", "l", "a", "t", "Q", "M", "C", "S", "1", "2", " "],
        )
        mock_error2.assert_not_called()
        self.assertEqual(mock_mute2.call_count, 1)  # only initial mute setup, never toggled by 'M'

        # Verify Esc returns to menu when allow_menu_return=True
        esc_scr = FakeStdscr([27])
        with patch("taptype.app.sound.set_mute"):
            action, _ = _event_loop(
                esc_scr,
                initial_mode_id="english",
                initial_submode_id="standard",
                allow_menu_return=True,
            )
        self.assertEqual(action, "menu")

    def test_narrow_and_wide_draw_bounds_show_mode_and_submode(self) -> None:
        class RecordingScr:
            def __init__(self) -> None:
                self.writes: list[tuple[int, int, str]] = []

            def addstr(self, y: int, x: int, text: str, _attr: int = 0) -> None:
                self.writes.append((y, x, text))

        # Verify narrow (50x16) & wide (80x24) screens show mode & submode without overflow
        cases = (
            ("english", "standard", "eng·std", "english · standard"),
            ("english", "5k", "english · 5k", "english · 5k"),
            ("code", "all", "code · all", "code · all"),
            ("code", "python", "code · python", "code · python"),
            ("code", "react_native", "code·rn", "code · react native"),
        )
        for mode_id, sub_id, expected_narrow, expected_wide in cases:
            mode = get_mode(mode_id)
            sub = get_submode(mode_id, sub_id)
            stats = FinalStats(
                wpm=65,
                raw=70,
                acc=96.5,
                correct_chars=120,
                incorrect_chars=3,
                extra_chars=1,
                missed_chars=0,
                correct_spaces=20,
                total_spaces=21,
                raw_chars=144,
                mode_id=mode.id,
                mode_label=mode.label,
                submode_id=sub.id,
                submode_label=sub.label,
            )

            narrow_scr = RecordingScr()
            _draw_header(
                narrow_scr,
                MIN_TERM_W,
                mode_idx=0,
                active_mode=mode,
                muted=False,
                active_submode=sub,
            )
            _draw_footer(narrow_scr, MIN_TERM_W, MIN_TERM_H)
            _draw_result(
                narrow_scr,
                MIN_TERM_H,
                MIN_TERM_W,
                stats,
                [50, 60, 65],
                [55, 65, 70],
                30,
                mode,
                active_submode=sub,
            )
            for y, x, text in narrow_scr.writes:
                self.assertGreaterEqual(y, 0)
                self.assertGreaterEqual(x, 0)
                self.assertLessEqual(x + len(text), MIN_TERM_W, f"overflow on {text!r} at x={x}")
            narrow_text = "".join(t for _, _, t in narrow_scr.writes)
            self.assertIn(expected_narrow, narrow_text)

            wide_scr = RecordingScr()
            _draw_header(
                wide_scr,
                80,
                mode_idx=0,
                active_mode=mode,
                muted=False,
                active_submode=sub,
            )
            _draw_footer(wide_scr, 80, 24)
            _draw_result(
                wide_scr,
                24,
                80,
                stats,
                [50, 60, 65],
                [55, 65, 70],
                30,
                mode,
                active_submode=sub,
            )
            wide_text = "".join(t for _, _, t in wide_scr.writes)
            self.assertIn(expected_wide, wide_text)
            self.assertIn(f"{len(sub.words)} {sub.label} pool", wide_text)

    def _create_mock_taptype_files(self, home: Path, tmp: Path) -> dict[str, Path]:
        cache_dir = home / ".cache" / "taptype"
        cache_dir.mkdir(parents=True)
        (cache_dir / "click.wav").write_bytes(b"RIFF")

        temp_click = tmp / "taptype_click.wav"
        temp_click.write_bytes(b"RIFF")

        temp_sounds = tmp / "taptype_sounds"
        temp_sounds.mkdir()
        (temp_sounds / "key.wav").write_bytes(b"RIFF")

        config_dir = home / ".config" / "taptype"
        packs_dir = config_dir / "packs"
        packs_dir.mkdir(parents=True)
        progress_file = config_dir / "progress.json"
        progress_file.write_text('{"version": 1, "stages": {}}', encoding="utf-8")
        custom_pack = packs_dir / "custom.json"
        custom_pack.write_text("{}", encoding="utf-8")

        return {
            "cache_dir": cache_dir,
            "temp_click": temp_click,
            "temp_sounds": temp_sounds,
            "config_dir": config_dir,
            "progress_file": progress_file,
            "custom_pack": custom_pack,
        }

    def test_clean_default_only_removes_cache_and_temp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = root / "home"
            tmp = root / "tmp"
            home.mkdir()
            tmp.mkdir()
            paths = self._create_mock_taptype_files(home, tmp)

            buf = io.StringIO()
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), redirect_stdout(buf):
                rc = main(["clean"])

            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn(f"Removed: {paths['cache_dir']}", out)
            self.assertIn(f"Removed: {paths['temp_click']}", out)
            self.assertIn(f"Removed: {paths['temp_sounds']}", out)
            self.assertFalse(paths["cache_dir"].exists())
            self.assertFalse(paths["temp_click"].exists())
            self.assertFalse(paths["temp_sounds"].exists())
            # Progress and custom packs must NOT be removed by default
            self.assertTrue(paths["progress_file"].exists())
            self.assertTrue(paths["custom_pack"].exists())

    def test_clean_progress_removes_cache_temp_and_progress_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = root / "home"
            tmp = root / "tmp"
            home.mkdir()
            tmp.mkdir()
            paths = self._create_mock_taptype_files(home, tmp)

            buf = io.StringIO()
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), redirect_stdout(buf):
                rc = main(["clean", "--progress"])

            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn(f"Removed: {paths['progress_file']}", out)
            self.assertFalse(paths["cache_dir"].exists())
            self.assertFalse(paths["progress_file"].exists())
            self.assertTrue(paths["custom_pack"].exists())

    def test_clean_all_and_external_packs_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = root / "home"
            tmp = root / "tmp"
            external_packs = root / "external_packs"
            home.mkdir()
            tmp.mkdir()
            external_packs.mkdir()
            ext_pack_file = external_packs / "my_pack.json"
            ext_pack_file.write_text("{}", encoding="utf-8")
            paths = self._create_mock_taptype_files(home, tmp)

            buf = io.StringIO()
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), patch.dict(
                os.environ, {"TAPTYPE_PACKS_DIR": str(external_packs)}
            ), redirect_stdout(buf):
                rc = main(["clean", "--all"])

            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn(f"Removed: {paths['config_dir']}", out)
            self.assertIn("TAPTYPE_PACKS_DIR", out)
            self.assertFalse(paths["config_dir"].exists())
            self.assertFalse(paths["cache_dir"].exists())
            # External TAPTYPE_PACKS_DIR must remain untouched
            self.assertTrue(ext_pack_file.exists())

    def test_clean_dry_run_and_already_clean(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = root / "home"
            tmp = root / "tmp"
            home.mkdir()
            tmp.mkdir()
            paths = self._create_mock_taptype_files(home, tmp)

            dry_buf = io.StringIO()
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), redirect_stdout(dry_buf):
                rc_dry = main(["clean", "--all", "--dry-run"])

            self.assertEqual(rc_dry, 0)
            dry_out = dry_buf.getvalue()
            self.assertIn(f"Would remove: {paths['cache_dir']}", dry_out)
            self.assertIn(f"Would remove: {paths['config_dir']}", dry_out)
            self.assertTrue(paths["cache_dir"].exists())
            self.assertTrue(paths["config_dir"].exists())

            # Remove everything, then verify already-clean output
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), redirect_stdout(io.StringIO()):
                main(["clean", "--all"])

            empty_buf = io.StringIO()
            with patch("pathlib.Path.home", return_value=home), patch(
                "tempfile.gettempdir", return_value=str(tmp)
            ), redirect_stdout(empty_buf):
                rc_empty = main(["clean", "--all"])

            self.assertEqual(rc_empty, 0)
            self.assertIn("Already clean", empty_buf.getvalue())

    def test_clean_help_and_locale_error_handling(self) -> None:
        help_buf = io.StringIO()
        with redirect_stdout(help_buf), self.assertRaises(SystemExit) as ctx:
            main(["clean", "--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("--progress", help_buf.getvalue())
        self.assertIn("--all", help_buf.getvalue())
        self.assertIn("--dry-run", help_buf.getvalue())

        main_help_buf = io.StringIO()
        with redirect_stdout(main_help_buf), self.assertRaises(SystemExit) as ctx2:
            main(["--help"])
        self.assertEqual(ctx2.exception.code, 0)
        self.assertIn("taptype clean --help", main_help_buf.getvalue())

        with patch(
            "taptype.cli.locale.setlocale", side_effect=locale.Error("unsupported")
        ), patch("taptype.app.curses.wrapper") as mock_wrapper, patch(
            "taptype.app.sound.shutdown"
        ):
            rc = main([])
        self.assertEqual(rc, 0)
        self.assertEqual(mock_wrapper.call_count, 1)
