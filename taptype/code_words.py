"""Curated lowercase multi-language programming vocabulary loaded from JSON packs."""

from __future__ import annotations

from collections.abc import Iterable

from .packs import CANONICAL_CODE_LANGUAGES, clean_tokens, load_practice_packs

CODE_LANGUAGES: tuple[str, ...] = CANONICAL_CODE_LANGUAGES


def _clean_code_words(raw_words: Iterable[str]) -> tuple[str, ...]:
    """Normalize to lowercase ASCII a-z tokens and deduplicate preserving order."""
    return clean_tokens(raw_words, charset="ascii_alpha", deduplicate=True)


def _load_builtin_code_pools() -> tuple[
    dict[str, tuple[str, ...]],
    dict[str, tuple[str, ...]],
    dict[str, tuple[str, ...]],
    tuple[str, ...],
]:
    by_lang: dict[str, tuple[str, ...]] = {}
    ext_by_lang: dict[str, tuple[str, ...]] = {}
    full_by_lang: dict[str, tuple[str, ...]] = {}

    for pack in load_practice_packs(include_user=False):
        if pack.mode != "code":
            continue
        by_lang[pack.id] = pack.core_words
        ext_by_lang[pack.id] = pack.extended_words
        full_by_lang[pack.id] = pack.words

    for lang in CODE_LANGUAGES:
        by_lang.setdefault(lang, ())
        ext_by_lang.setdefault(lang, ())
        full_by_lang.setdefault(lang, ())

    combined = _clean_code_words(
        token for lang in CODE_LANGUAGES for token in by_lang[lang]
    )
    return by_lang, ext_by_lang, full_by_lang, combined


(
    CODE_WORDS_BY_LANG,
    CODE_EXTENDED_WORDS_BY_LANG,
    CODE_FULL_WORDS_BY_LANG,
    CODE_WORDS,
) = _load_builtin_code_pools()

CODE_WORD_COUNT: int = len(CODE_WORDS)
