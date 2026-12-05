"""Curated lowercase English word list and sequence generator for typing tests."""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Iterable, Sequence

from .packs import clean_tokens, load_practice_packs


def _clean_words(raw_words: Iterable[str]) -> list[str]:
    """Normalize to lowercase ASCII a-z words and deduplicate preserving order."""
    return list(clean_tokens(raw_words, charset="ascii_alpha", deduplicate=True))


def _load_builtin_english_pools() -> tuple[tuple[str, ...], tuple[str, ...]]:
    packs = {
        p.id: p.words
        for p in load_practice_packs(include_user=False)
        if p.mode == "english"
    }
    return packs.get("standard", ()), packs.get("5k", ())


WORDS_200, WORDS_5K = _load_builtin_english_pools()
WORDS: tuple[str, ...] = WORDS_200
WORD_COUNT: int = len(WORDS)


def generate_sequence(
    n: int = 200,
    seed: int | None = None,
    pool: Sequence[str] | None = None,
) -> list[str]:
    """Generate ``n`` uniformly chosen words, avoiding repeats in a recent window.

    When ``pool`` is provided, words are drawn from ``pool`` instead of ``WORDS``.
    """
    if n < 0:
        raise ValueError(f"n must be non-negative, got {n}")
    source: Sequence[str] = WORDS if pool is None else pool
    if n == 0 or not source:
        return []

    rng = random.Random(seed)
    work_pool = list(source)
    distinct_count = len(set(work_pool))
    if distinct_count <= 1:
        return [work_pool[0]] * n

    # Keep a small avoidance window so repeats never occur back-to-back without
    # constraining uniform randomness on 200-word or smaller pools.
    window = min(4, distinct_count - 1)
    recent: deque[str] = deque(maxlen=window)
    result: list[str] = []

    while len(result) < n:
        cand = rng.choice(work_pool)
        if cand in recent:
            continue
        result.append(cand)
        recent.append(cand)

    return result
