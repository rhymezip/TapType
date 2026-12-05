"""Tests for taptype.words."""

from __future__ import annotations

import random
import unittest

from taptype.words import (
    WORD_COUNT,
    WORDS,
    WORDS_5K,
    WORDS_200,
    _clean_words,
    generate_sequence,
)


class WordsTests(unittest.TestCase):
    def test_words_are_lowercase_ascii_and_unique(self) -> None:
        self.assertEqual(len(WORDS_200), 200)
        self.assertEqual(len(WORDS_200), len(set(WORDS_200)))
        self.assertEqual(WORDS, WORDS_200)
        self.assertEqual(WORD_COUNT, 200)

        self.assertGreaterEqual(len(WORDS_5K), 5000)
        self.assertEqual(len(WORDS_5K), len(set(WORDS_5K)))

        for word in WORDS_200:
            self.assertTrue(word.isascii() and word.isalpha() and word.islower(), word)
        for word in WORDS_5K:
            self.assertTrue(word.isascii() and word.isalpha() and word.islower(), word)

    def test_clean_words_normalizes_filters_and_dedupes(self) -> None:
        raw = [" Hello ", "WORLD", "hello", "123", "a-b", "café", "", "  ", "test"]
        self.assertEqual(_clean_words(raw), ["hello", "world", "test"])

    def test_generate_sequence_validation_and_empty(self) -> None:
        self.assertEqual(generate_sequence(0), [])
        with self.assertRaises(ValueError):
            generate_sequence(-1)

    def test_generate_sequence_deterministic_without_mutating_global_rng(self) -> None:
        random.seed(999)
        expected_global = random.random()

        random.seed(999)
        seq1 = generate_sequence(50, seed=42)
        seq2 = generate_sequence(50, seed=42)
        actual_global = random.random()

        self.assertEqual(seq1, seq2)
        self.assertEqual(len(seq1), 50)
        self.assertEqual(actual_global, expected_global)

    def test_generate_sequence_larger_than_pool_avoids_immediate_repeats(self) -> None:
        n = WORD_COUNT + 150
        seq = generate_sequence(n, seed=7)
        self.assertEqual(len(seq), n)
        for i in range(1, len(seq)):
            self.assertNotEqual(seq[i], seq[i - 1])

    def test_generate_sequence_with_custom_pool(self) -> None:
        pool = ("alpha", "beta", "gamma", "delta")
        seq1 = generate_sequence(25, seed=123, pool=pool)
        seq2 = generate_sequence(25, seed=123, pool=pool)
        self.assertEqual(seq1, seq2)
        self.assertEqual(len(seq1), 25)
        self.assertTrue(set(seq1).issubset(set(pool)))

        self.assertEqual(generate_sequence(10, pool=()), [])
        self.assertEqual(generate_sequence(4, pool=("solo",)), ["solo"] * 4)

        seq_5k = generate_sequence(100, seed=55, pool=WORDS_5K)
        self.assertEqual(len(seq_5k), 100)
        self.assertTrue(set(seq_5k).issubset(set(WORDS_5K)))
        for i in range(1, len(seq_5k)):
            self.assertNotEqual(seq_5k[i], seq_5k[i - 1])
