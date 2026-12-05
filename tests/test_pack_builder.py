"""Tests for Pack Builder CLI, sequential flow, Unicode typing, and read_key."""

from __future__ import annotations

import curses
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from taptype import app, dojo, modes
from taptype.dojo_ui import read_key
from taptype.engine import TypingSession
from taptype.packs import validate_pack_file


class _FakeWchStdscr:
    def __init__(self, items: list[object]) -> None:
        self._items = list(items)

    def get_wch(self) -> object:
        if not self._items:
            raise curses.error("no input")
        item = self._items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class PackBuilderAndUnicodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.packs_dir = Path(self._tmp.name) / "packs"
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        self._env_patch = patch.dict(os.environ, {"TAPTYPE_PACKS_DIR": str(self.packs_dir)})
        self._env_patch.start()
        modes.reload_modes()
        dojo.reload_dojo("default")

    def tearDown(self) -> None:
        self._env_patch.stop()
        modes.reload_modes()
        dojo.reload_dojo("default")
        self._tmp.cleanup()

    def test_cli_pack_create_validate_list_init(self) -> None:
        src_file = Path(self._tmp.name) / "passage.txt"
        src_file.write_text("merhaba dünya merhaba yazılım geliştirme", encoding="utf-8")

        out_buf = io.StringIO()
        with patch("sys.stdout", out_buf):
            rc = app.main(
                [
                    "pack",
                    "create",
                    str(src_file),
                    "--id",
                    "tr_pasaj",
                    "--mode",
                    "custom",
                    "--flow",
                    "sequential",
                    "--charset",
                    "unicode_alpha",
                ]
            )
        self.assertEqual(rc, 0)
        created = self.packs_dir / "practice" / "custom" / "tr_pasaj.json"
        self.assertTrue(created.is_file())
        self.assertEqual(validate_pack_file(created), [])

        # Validate CLI returns 0 for valid file, 1 for invalid file
        with patch("sys.stdout", io.StringIO()):
            self.assertEqual(app.main(["pack", "validate", str(created)]), 0)
        bad_file = self.packs_dir / "bad.json"
        bad_file.write_text("{}", encoding="utf-8")
        with patch("sys.stderr", io.StringIO()):
            self.assertEqual(app.main(["pack", "validate", str(bad_file)]), 1)

        # List CLI displays created pack
        list_buf = io.StringIO()
        with patch("sys.stdout", list_buf):
            self.assertEqual(app.main(["pack", "list"]), 0)
        self.assertIn("custom:tr_pasaj", list_buf.getvalue())

        # Init practice & dojo templates produce valid JSON
        with patch("sys.stdout", io.StringIO()):
            self.assertEqual(
                app.main(["pack", "init", "--kind", "practice", "--id", "starter_p"]),
                0,
            )
            self.assertEqual(
                app.main(["pack", "init", "--kind", "dojo", "--id", "starter_d"]),
                0,
            )
        self.assertEqual(
            validate_pack_file(self.packs_dir / "practice" / "custom" / "starter_p.json"),
            [],
        )
        self.assertEqual(
            validate_pack_file(self.packs_dir / "dojo" / "starter_d.json"),
            [],
        )

    def test_sequential_flow_and_unicode_typing_session(self) -> None:
        with patch("sys.stdout", io.StringIO()):
            rc = app.main(
                [
                    "pack",
                    "create",
                    "--text",
                    "bir iki bir üç",
                    "--id",
                    "sirali",
                    "--mode",
                    "turkce",
                    "--flow",
                    "sequential",
                    "--charset",
                    "unicode_alpha",
                ]
            )
        self.assertEqual(rc, 0)
        modes.reload_modes()

        session = TypingSession(mode_id="turkce", submode_id="sirali")
        # Exact sequence preserved and wrapped
        self.assertEqual(session.words[:8], ["bir", "iki", "bir", "üç", "bir", "iki", "bir", "üç"])

        # Turkish Unicode characters accepted in unicode_alpha pack
        for idx, ch in enumerate("bir"):
            self.assertEqual(session.type_char(ch, now=1.0 + idx * 0.1), (True, True))
        self.assertTrue(session.advance_word(now=1.5))
        for idx, ch in enumerate("iki"):
            self.assertEqual(session.type_char(ch, now=2.0 + idx * 0.1), (True, True))
        self.assertTrue(session.advance_word(now=2.5))
        self.assertTrue(session.advance_word(now=3.0) is False)  # empty word cannot advance
        self.assertEqual(session.type_char("b", now=3.1), (True, True))
        self.assertEqual(session.type_char("i", now=3.2), (True, True))
        self.assertEqual(session.type_char("r", now=3.3), (True, True))
        self.assertTrue(session.advance_word(now=3.4))
        self.assertEqual(session.type_char("ü", now=3.5), (True, True))
        self.assertEqual(session.type_char("ç", now=3.6), (True, True))

        # Built-in ascii_alpha still rejects non-ASCII
        ascii_session = TypingSession(mode_id="english", submode_id="standard")
        self.assertEqual(ascii_session.type_char("ü", now=1.0), (False, False))

    def test_read_key_handles_unicode_without_curses_key_collision(self) -> None:
        fake = _FakeWchStdscr(
            [
                "ğ",  # ord 287 (would collide with curses keys if returned as int)
                "ş",  # ord 351
                "a",  # ASCII str -> 97
                "\x1b",  # Esc -> 27
                curses.KEY_LEFT,  # int 260
                curses.error("timeout"),
            ]
        )
        self.assertEqual(read_key(fake), "ğ")
        self.assertEqual(read_key(fake), "ş")
        self.assertEqual(read_key(fake), ord("a"))
        self.assertEqual(read_key(fake), 27)
        self.assertEqual(read_key(fake), curses.KEY_LEFT)
        self.assertIsNone(read_key(fake))

    def test_cli_learn_pack_routing(self) -> None:
        with patch("sys.stdout", io.StringIO()):
            self.assertEqual(
                app.main(["pack", "init", "--kind", "dojo", "--id", "my_dojo"]),
                0,
            )

        captured: dict[str, object] = {}

        def fake_wrapper(fn, *args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs

        with patch("curses.wrapper", side_effect=fake_wrapper):
            rc = app.main(["--learn-pack", "my_dojo"])
        self.assertEqual(rc, 0)
        self.assertEqual(captured["kwargs"]["start_screen"], "learn")
        self.assertEqual(captured["kwargs"]["learn_stage"], "01")

    def test_pack_builder_rejects_unsafe_ids(self) -> None:
        from taptype.pack_builder import build_practice_pack_from_text, init_pack_template

        for bad_id in ("../escape", "foo/bar", "a\\b", ".hidden", ""):
            with self.assertRaises(ValueError):
                build_practice_pack_from_text("hello world", pack_id=bad_id)
            with self.assertRaises(ValueError):
                build_practice_pack_from_text("hello world", mode=bad_id, pack_id="ok")
            with self.assertRaises(ValueError):
                init_pack_template("practice", bad_id, user_dir=self.packs_dir)
