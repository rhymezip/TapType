"""Tests for taptype.packs code pools and taptype.modes (2-level mode/submode registry)."""

from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError

from taptype.modes import (
    DEFAULT_MODE_ID,
    MODES,
    SubMode,
    TypingMode,
    get_mode,
    get_submode,
    mode_ids,
    next_mode,
    parse_mode_spec,
    step_submode,
    submode_ids,
)
from taptype.packs import CANONICAL_CODE_LANGUAGES, load_practice_packs
from taptype.words import WORDS, WORDS_5K, WORDS_200, generate_sequence

_BUILTIN_CODE_PACKS = {
    p.id: p for p in load_practice_packs(include_user=False) if p.mode == "code"
}
CODE_LANGUAGES = CANONICAL_CODE_LANGUAGES
CODE_WORDS_BY_LANG = {lang: _BUILTIN_CODE_PACKS[lang].core_words for lang in CODE_LANGUAGES}
CODE_EXTENDED_WORDS_BY_LANG = {
    lang: _BUILTIN_CODE_PACKS[lang].extended_words for lang in CODE_LANGUAGES
}
CODE_FULL_WORDS_BY_LANG = {lang: _BUILTIN_CODE_PACKS[lang].words for lang in CODE_LANGUAGES}
CODE_WORDS = get_submode("code", "all").words
CODE_WORD_COUNT = len(CODE_WORDS)


EXPECTED_LANGUAGES = (
    "python",
    "javascript",
    "typescript",
    "cpp",
    "c",
    "csharp",
    "java",
    "swift",
    "kotlin",
    "react_native",
    "html",
    "css",
    "go",
    "rust",
    "sql",
)


class CodeWordsTests(unittest.TestCase):
    def test_exact_fifteen_languages_present(self) -> None:
        self.assertEqual(len(CODE_LANGUAGES), 15)
        self.assertEqual(CODE_LANGUAGES, EXPECTED_LANGUAGES)
        self.assertEqual(set(CODE_WORDS_BY_LANG.keys()), set(EXPECTED_LANGUAGES))
        self.assertEqual(set(CODE_EXTENDED_WORDS_BY_LANG.keys()), set(EXPECTED_LANGUAGES))
        self.assertEqual(set(CODE_FULL_WORDS_BY_LANG.keys()), set(EXPECTED_LANGUAGES))

    def test_core_extended_and_full_per_language_vocabularies(self) -> None:
        for lang in CODE_LANGUAGES:
            core = CODE_WORDS_BY_LANG[lang]
            ext = CODE_EXTENDED_WORDS_BY_LANG[lang]
            full = CODE_FULL_WORDS_BY_LANG[lang]

            self.assertGreaterEqual(len(core), 50, f"{lang} core has too few tokens")
            self.assertGreaterEqual(len(ext), 40, f"{lang} extended has too few tokens")
            self.assertGreater(len(full), len(core), f"{lang} full must exceed core")
            self.assertEqual(len(core), len(set(core)), f"duplicate core token in {lang}")
            self.assertEqual(len(ext), len(set(ext)), f"duplicate extended token in {lang}")
            self.assertEqual(len(full), len(set(full)), f"duplicate full token in {lang}")
            self.assertTrue(set(core).isdisjoint(set(ext)), f"overlap in {lang}")
            self.assertEqual(set(full), set(core) | set(ext), f"full != core|ext in {lang}")

            for token in full:
                self.assertTrue(
                    token.isascii() and token.isalpha() and token.islower(),
                    f"invalid token {token!r} in {lang}",
                )

    def test_code_words_are_lowercase_ascii_alpha_and_deduplicated(self) -> None:
        self.assertEqual(CODE_WORD_COUNT, len(CODE_WORDS))
        self.assertGreaterEqual(CODE_WORD_COUNT, 400)
        self.assertEqual(len(CODE_WORDS), len(set(CODE_WORDS)))

        union = {tok for tokens in CODE_WORDS_BY_LANG.values() for tok in tokens}
        self.assertEqual(set(CODE_WORDS), union)

        for word in CODE_WORDS:
            self.assertTrue(word, "empty token in CODE_WORDS")
            self.assertFalse(any(ch.isspace() for ch in word), word)
            self.assertTrue(
                word.isascii() and word.isalpha() and word.islower(),
                f"CODE_WORDS token must be pure lowercase a-z: {word!r}",
            )

    def test_familiar_core_and_extended_tokens_present(self) -> None:
        code_set = set(CODE_WORDS)
        for token in (
            "print",
            "def",
            "async",
            "await",
            "cout",
            "printf",
            "malloc",
            "struct",
            "usestate",
            "flatlist",
            "stylesheet",
            "div",
            "span",
            "flex",
            "margin",
            "padding",
            "select",
            "where",
            "join",
            "guard",
            "suspend",
            "linq",
            "impl",
            "goroutine",
        ):
            self.assertIn(token, code_set)

        self.assertIn("frozenset", CODE_FULL_WORDS_BY_LANG["python"])
        self.assertIn("associatedtype", CODE_FULL_WORDS_BY_LANG["swift"])
        self.assertIn("asyncstorage", CODE_FULL_WORDS_BY_LANG["react_native"])


class ModesRegistryTests(unittest.TestCase):
    def test_two_level_modes_registry_and_defaults(self) -> None:
        self.assertEqual(DEFAULT_MODE_ID, "english")
        ids = mode_ids()
        self.assertEqual(ids, ("english", "code"))
        self.assertEqual(ids, tuple(m.id for m in MODES))
        self.assertEqual(len(ids), len(set(ids)))

        english = get_mode("english")
        code = get_mode("code")
        self.assertIsInstance(english, TypingMode)
        self.assertEqual(english.label, "english")
        self.assertEqual(english.short_label, "eng")
        self.assertEqual(english.default_submode_id, "standard")
        self.assertEqual(submode_ids("english"), ("standard", "5k"))
        self.assertEqual(english.words, WORDS_200)

        std_sub = get_submode("english", "standard")
        fivek_sub = get_submode("english", "5k")
        self.assertIsInstance(std_sub, SubMode)
        self.assertEqual((std_sub.label, std_sub.short_label), ("standard", "std"))
        self.assertEqual(std_sub.words, WORDS_200)
        self.assertEqual((fivek_sub.label, fivek_sub.short_label), ("5k", "5k"))
        self.assertEqual(fivek_sub.words, WORDS_5K)

        self.assertEqual(code.label, "code")
        self.assertEqual(code.short_label, "code")
        self.assertEqual(code.default_submode_id, "all")
        self.assertEqual(submode_ids("code"), ("all", *CODE_LANGUAGES))
        self.assertEqual(code.words, CODE_WORDS)
        self.assertEqual(get_submode("code").id, "all")

        for lang in CODE_LANGUAGES:
            sub = get_submode("code", lang)
            self.assertEqual(sub.words, CODE_FULL_WORDS_BY_LANG[lang])

        cpp_sub = get_submode("code", "cpp")
        self.assertEqual((cpp_sub.label, cpp_sub.short_label), ("c++", "c++"))
        cs_sub = get_submode("code", "csharp")
        self.assertEqual((cs_sub.label, cs_sub.short_label), ("c#", "c#"))
        rn_sub = get_submode("code", "react_native")
        self.assertEqual((rn_sub.label, rn_sub.short_label), ("react native", "rn"))
        self.assertEqual(get_submode("code", "python").short_label, "py")

    def test_mode_and_submode_dataclasses_are_frozen(self) -> None:
        mode = get_mode(DEFAULT_MODE_ID)
        sub = mode.default_submode
        with self.assertRaises(FrozenInstanceError):
            mode.id = "other"  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            sub.id = "other"  # type: ignore[misc]

    def test_get_mode_and_submode_normalization_aliases_and_errors(self) -> None:
        self.assertEqual(get_mode("  CODE "), get_mode("code"))
        self.assertEqual(get_submode("code", "C++"), get_submode("code", "cpp"))
        self.assertEqual(get_submode("code", "C#"), get_submode("code", "csharp"))
        self.assertEqual(get_submode("code", "react-native"), get_submode("code", "react_native"))
        self.assertEqual(get_submode("code", "react native"), get_submode("code", "react_native"))

        with self.assertRaises(ValueError):
            get_mode("nonexistent")
        with self.assertRaises(ValueError):
            get_submode("english", "python")
        with self.assertRaises(ValueError):
            get_submode("code", "nonexistent")

    def test_next_mode_and_step_submode_wrap_around(self) -> None:
        self.assertEqual(next_mode("english").id, "code")
        self.assertEqual(next_mode("code").id, "english")
        with self.assertRaises(ValueError):
            next_mode("unknown-mode")

        # English sub-modes: standard <-> 5k
        self.assertEqual(step_submode("english", "standard", 1).id, "5k")
        self.assertEqual(step_submode("english", "5k", 1).id, "standard")
        self.assertEqual(step_submode("english", "standard", -1).id, "5k")

        # Code sub-modes: all -> python -> ... -> sql -> all
        code_subs = submode_ids("code")
        self.assertEqual(len(code_subs), 16)
        self.assertEqual(step_submode("code", "all", 1).id, "python")
        self.assertEqual(step_submode("code", "all", -1).id, "sql")
        self.assertEqual(step_submode("code", "sql", 1).id, "all")

        cur = code_subs[0]
        visited = [cur]
        for _ in range(len(code_subs)):
            cur = step_submode("code", cur, 1).id
            visited.append(cur)
        self.assertEqual(visited[-1], code_subs[0])
        self.assertEqual(tuple(visited[:-1]), code_subs)

    def test_parse_mode_spec(self) -> None:
        cases = (
            (("english",), ("english", "standard")),
            (("code",), ("code", "all")),
            (("code:python",), ("code", "python")),
            (("code:c++",), ("code", "cpp")),
            (("code:react-native",), ("code", "react_native")),
            (("english:5k",), ("english", "5k")),
            (("code", "swift"), ("code", "swift")),
            (("CODE:python", "python"), ("code", "python")),
            (("normal",), ("english", "standard")),
            (("english5k",), ("english", "5k")),
            (("normal", "5k"), ("english", "5k")),
        )
        for args, (exp_mode, exp_sub) in cases:
            self.assertEqual(
                parse_mode_spec(*args),
                (get_mode(exp_mode), get_submode(exp_mode, exp_sub)),
            )

        for bad_args in (
            ("unknown", None),
            ("code:", None),
            (":python", None),
            ("code:unknown", None),
            ("english", "python"),
            ("normal:5k", None),
            ("code:python", "swift"),
        ):
            with self.assertRaises(ValueError, msg=f"expected ValueError for {bad_args!r}"):
                parse_mode_spec(*bad_args)

    def test_generate_sequence_with_mode_and_submode_pools(self) -> None:
        english_seq = generate_sequence(40, seed=11, pool=get_submode("english", "standard").words)
        self.assertEqual(len(english_seq), 40)
        self.assertTrue(set(english_seq).issubset(set(WORDS_200)))
        self.assertTrue(set(english_seq).issubset(set(WORDS)))

        english5k_seq = generate_sequence(40, seed=11, pool=get_submode("english", "5k").words)
        self.assertEqual(len(english5k_seq), 40)
        self.assertTrue(set(english5k_seq).issubset(set(WORDS_5K)))

        py_pool = get_submode("code", "python").words
        py_seq1 = generate_sequence(60, seed=11, pool=py_pool)
        py_seq2 = generate_sequence(60, seed=11, pool=py_pool)
        self.assertEqual(py_seq1, py_seq2)
        self.assertEqual(len(py_seq1), 60)
        self.assertTrue(set(py_seq1).issubset(set(py_pool)))
        for tok in py_seq1:
            self.assertTrue(tok.isascii() and tok.isalpha() and tok.islower(), tok)
