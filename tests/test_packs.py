"""Tests for taptype.packs (JSON pack loading, validation, overrides, and Dojo packs)."""

from __future__ import annotations

import json
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from taptype import dojo, modes
from taptype.packs import (
    CANONICAL_CODE_LANGUAGES,
    SCHEMA_VERSION,
    clean_tokens,
    get_dojo_pack,
    load_dojo_packs,
    load_practice_packs,
    user_packs_dir,
    validate_pack_dict,
    validate_pack_file,
)
from taptype.words import WORDS_5K, WORDS_200


class PacksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.packs_dir = Path(self._tmp.name)
        self._env_patch = patch.dict(os.environ, {"TAPTYPE_PACKS_DIR": str(self.packs_dir)})
        self._env_patch.start()
        modes.reload_modes()
        dojo.reload_dojo("default")

    def tearDown(self) -> None:
        self._env_patch.stop()
        modes.reload_modes()
        dojo.reload_dojo("default")
        self._tmp.cleanup()

    def test_builtin_practice_and_dojo_packs_loaded(self) -> None:
        practice = load_practice_packs(include_user=False)
        self.assertGreaterEqual(len(practice), 17)
        self.assertEqual(len(WORDS_200), 200)
        self.assertGreater(len(WORDS_5K), 5000)
        self.assertEqual(len(CANONICAL_CODE_LANGUAGES), 15)
        code_packs = {p.id: p for p in practice if p.mode == "code"}
        for lang in CANONICAL_CODE_LANGUAGES:
            self.assertGreater(len(code_packs[lang].core_words), 0)

        dojo_packs = load_dojo_packs(include_user=False)
        self.assertIn("default", dojo_packs)
        self.assertEqual(len(dojo_packs["default"].stages), 13)
        self.assertEqual(len(dojo.DOJO_STAGES), 13)

    def test_clean_tokens_charsets_and_deduplication(self) -> None:
        raw = ["Merhaba", "dünya!", "merhaba", "çalışma", "std::vector", "std::vector"]

        ascii_tokens = clean_tokens(raw, charset="ascii_alpha", deduplicate=True)
        self.assertEqual(ascii_tokens, ("merhaba",))

        tr_tokens = clean_tokens(raw, charset="unicode_alpha", deduplicate=True)
        self.assertEqual(tr_tokens, ("merhaba", "çalışma"))

        seq_tokens = clean_tokens(raw, charset="unicode_alpha", deduplicate=False)
        self.assertEqual(seq_tokens, ("merhaba", "merhaba", "çalışma"))

        printable_tokens = clean_tokens(raw, charset="printable", deduplicate=True)
        self.assertEqual(
            printable_tokens,
            ("Merhaba", "dünya!", "merhaba", "çalışma", "std::vector"),
        )

    def test_user_packs_dir_env_override(self) -> None:
        self.assertEqual(user_packs_dir(), self.packs_dir)

    def test_validate_pack_dict_and_file(self) -> None:
        self.assertNotEqual(validate_pack_dict(["not", "a", "dict"]), [])
        self.assertNotEqual(validate_pack_dict({"schema_version": 99, "kind": "practice"}), [])
        self.assertNotEqual(
            validate_pack_dict(
                {
                    "schema_version": SCHEMA_VERSION,
                    "kind": "practice",
                    "mode": "custom",
                    "id": "empty",
                    "words": ["123", "!!!"],
                    "charset": "ascii_alpha",
                }
            ),
            [],
        )

        valid_file = self.packs_dir / "valid.json"
        valid_file.write_text(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "kind": "practice",
                    "mode": "custom",
                    "id": "demo",
                    "words": ["alpha", "beta"],
                }
            ),
            encoding="utf-8",
        )
        self.assertEqual(validate_pack_file(valid_file), [])

        bad_file = self.packs_dir / "bad.json"
        bad_file.write_text("{not valid json", encoding="utf-8")
        self.assertNotEqual(validate_pack_file(bad_file), [])

    def test_user_pack_discovery_override_and_corrupt_skip(self) -> None:
        # Corrupt file should never crash loader
        (self.packs_dir / "broken.json").write_text("{broken", encoding="utf-8")

        # New custom mode pack
        custom_path = self.packs_dir / "practice" / "turkish" / "gunluk.json"
        custom_path.parent.mkdir(parents=True, exist_ok=True)
        custom_path.write_text(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "kind": "practice",
                    "mode": "turkish",
                    "id": "gunluk",
                    "flow": "shuffled",
                    "charset": "unicode_alpha",
                    "words": ["merhaba", "dünya", "geliştirme", "klavye"],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        # Override built-in english:standard
        override_path = self.packs_dir / "practice" / "english" / "standard.json"
        override_path.parent.mkdir(parents=True, exist_ok=True)
        override_path.write_text(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "kind": "practice",
                    "mode": "english",
                    "id": "standard",
                    "words": ["overrideone", "overridetwo"],
                }
            ),
            encoding="utf-8",
        )

        modes.reload_modes()
        self.assertIn("turkish", modes.mode_ids())
        turkish_sub = modes.get_submode("turkish", "gunluk")
        self.assertEqual(turkish_sub.charset, "unicode_alpha")
        self.assertIn("geliştirme", turkish_sub.words)

        std_sub = modes.get_submode("english", "standard")
        self.assertEqual(std_sub.words, ("overrideone", "overridetwo"))

    def test_custom_dojo_pack_loading_and_generation(self) -> None:
        dojo_path = self.packs_dir / "dojo" / "custom_tr.json"
        dojo_path.parent.mkdir(parents=True, exist_ok=True)
        dojo_path.write_text(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "kind": "dojo",
                    "id": "custom_tr",
                    "label": "Türkçe Pratik Dojo",
                    "stages": [
                        {
                            "id": "01",
                            "slug": "tr_home",
                            "title": "01 · Türkçe temel",
                            "subtitle": "ş ve ğ alıştırması",
                            "target_chars": 40,
                            "focus_keys": ["ş", "ğ", "a", "s"],
                            "generator": "custom_text",
                            "words": ["şaş", "dağ", "ağaç", "yağış"],
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        loaded = get_dojo_pack("custom_tr")
        self.assertEqual(loaded.id, "custom_tr")
        dojo.set_active_dojo_pack("custom_tr")
        self.assertEqual(len(dojo.DOJO_STAGES), 1)
        self.assertEqual(dojo.get_stage("tr_home").id, "01")
        text = dojo.generate_stage_text("01", 30, random.Random(1))
        self.assertGreaterEqual(len(text), 30)
        self.assertTrue(any(w in text for w in ("şaş", "dağ", "ağaç", "yağış")))
