"""Extensible 2-level typing mode and sub-mode registry backed by JSON packs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .packs import PracticePack, clean_tokens, load_practice_packs


@dataclass(frozen=True)
class SubMode:
    """Selectable vocabulary pool or sequential passage within a main typing mode."""

    id: str
    label: str
    short_label: str
    description: str
    words: tuple[str, ...]
    flow: str = "shuffled"
    charset: str = "ascii_alpha"


@dataclass(frozen=True)
class TypingMode:
    """Top-level typing mode containing one or more selectable sub-modes."""

    id: str
    label: str
    short_label: str
    description: str
    submodes: tuple[SubMode, ...]
    default_submode_id: str

    @property
    def default_submode(self) -> SubMode:
        """Return the default sub-mode configured for this main mode."""
        for sub in self.submodes:
            if sub.id == self.default_submode_id:
                return sub
        return self.submodes[0]

    @property
    def words(self) -> tuple[str, ...]:
        """Return the default sub-mode's word pool."""
        return self.default_submode.words


DEFAULT_MODE_ID: str = "english"

_LEGACY_MODE_ALIASES: dict[str, tuple[str, str]] = {
    "normal": ("english", "standard"),
    "english5k": ("english", "5k"),
}

MODES: tuple[TypingMode, ...] = ()
_MODES_BY_ID: dict[str, TypingMode] = {}
_SUBMODE_ALIASES: dict[str, dict[str, str]] = {}


def _build_modes_from_packs(
    packs: tuple[PracticePack, ...],
) -> tuple[tuple[TypingMode, ...], dict[str, dict[str, str]]]:
    grouped: dict[str, list[PracticePack]] = {}
    for pack in packs:
        grouped.setdefault(pack.mode, []).append(pack)

    mode_order: list[str] = []
    for canonical in ("english", "code"):
        if canonical in grouped:
            mode_order.append(canonical)
    for mode_id in sorted(grouped):
        if mode_id not in mode_order:
            mode_order.append(mode_id)

    modes_list: list[TypingMode] = []
    aliases_by_mode: dict[str, dict[str, str]] = {}

    for mode_id in mode_order:
        mode_packs = grouped[mode_id]
        first = mode_packs[0]
        submodes: list[SubMode] = []
        mode_aliases: dict[str, str] = {}

        if mode_id == "code":
            all_core = clean_tokens(
                (tok for p in mode_packs for tok in p.core_words),
                charset="ascii_alpha",
                deduplicate=True,
            )
            submodes.append(
                SubMode(
                    id="all",
                    label="all",
                    short_label="all",
                    description="Core everyday tokens across all 15 programming languages",
                    words=all_core,
                    flow="shuffled",
                    charset="ascii_alpha",
                )
            )

        for pack in mode_packs:
            submodes.append(
                SubMode(
                    id=pack.id,
                    label=pack.label,
                    short_label=pack.short_label,
                    description=pack.description,
                    words=pack.words,
                    flow=pack.flow,
                    charset=pack.charset,
                )
            )
            for alias in pack.aliases:
                mode_aliases[alias] = pack.id

        if mode_aliases:
            aliases_by_mode[mode_id] = mode_aliases

        sub_ids = {s.id for s in submodes}
        if mode_id == "english" and "standard" in sub_ids:
            default_sub = "standard"
        elif mode_id == "code" and "all" in sub_ids:
            default_sub = "all"
        else:
            default_sub = submodes[0].id

        modes_list.append(
            TypingMode(
                id=mode_id,
                label=first.mode_label,
                short_label=first.mode_short_label,
                description=first.mode_description,
                submodes=tuple(submodes),
                default_submode_id=default_sub,
            )
        )

    return tuple(modes_list), aliases_by_mode


def reload_modes(user_dir: Path | None = None) -> tuple[TypingMode, ...]:
    """Reload mode and sub-mode definitions from built-in and user JSON packs."""
    global MODES, _MODES_BY_ID, _SUBMODE_ALIASES
    packs = load_practice_packs(user_dir=user_dir, include_user=True)
    modes, aliases = _build_modes_from_packs(packs)
    MODES = modes
    _MODES_BY_ID = {mode.id: mode for mode in MODES}
    _SUBMODE_ALIASES = aliases
    return MODES


reload_modes()


def mode_ids() -> tuple[str, ...]:
    """Return all registered main typing mode IDs in display/cycle order."""
    return tuple(mode.id for mode in MODES)


def get_mode(mode_id: str) -> TypingMode:
    """Look up a registered main typing mode by ``mode_id``.

    Raises ``ValueError`` if ``mode_id`` is not registered.
    """
    key = mode_id.strip().lower()
    if key not in _MODES_BY_ID:
        available = ", ".join(mode_ids())
        raise ValueError(f"Unknown typing mode {mode_id!r}. Available modes: {available}")
    return _MODES_BY_ID[key]


def next_mode(mode_id: str) -> TypingMode:
    """Return the next main typing mode after ``mode_id``, wrapping around."""
    current = get_mode(mode_id)
    idx = MODES.index(current)
    return MODES[(idx + 1) % len(MODES)]


def submode_ids(mode_id: str) -> tuple[str, ...]:
    """Return all registered sub-mode IDs for ``mode_id`` in cycle order."""
    mode = get_mode(mode_id)
    return tuple(sub.id for sub in mode.submodes)


def get_submode(mode_id: str, submode_id: str | None = None) -> SubMode:
    """Look up a sub-mode within ``mode_id`` (defaults to the mode's default sub-mode).

    Raises ``ValueError`` if ``mode_id`` or ``submode_id`` is invalid.
    """
    mode = get_mode(mode_id)
    if submode_id is None:
        return mode.default_submode

    key = submode_id.strip().lower()
    aliases = _SUBMODE_ALIASES.get(mode.id, {})
    key = aliases.get(key, key)
    for sub in mode.submodes:
        if sub.id == key:
            return sub
    available = ", ".join(sub.id for sub in mode.submodes)
    raise ValueError(
        f"Unknown sub-mode {submode_id!r} for mode {mode.id!r}. "
        f"Available sub-modes: {available}"
    )


def step_submode(mode_id: str, submode_id: str, delta: int = 1) -> SubMode:
    """Step forward or backward among sub-modes of ``mode_id``, wrapping around."""
    mode = get_mode(mode_id)
    current = get_submode(mode.id, submode_id)
    idx = mode.submodes.index(current)
    return mode.submodes[(idx + delta) % len(mode.submodes)]


def parse_mode_spec(
    mode_arg: str, submode_arg: str | None = None
) -> tuple[TypingMode, SubMode]:
    """Parse CLI/user mode specs such as ``english``, ``code:python``, or legacy aliases.

    Supports ``--mode code --submode python``, ``code:python``, ``english:5k``,
    and legacy aliases ``normal`` -> ``english:standard`` and ``english5k`` -> ``english:5k``.
    Raises ``ValueError`` on invalid or conflicting specifications.
    """
    raw_mode = mode_arg.strip().lower()
    inline_submode: str | None = None
    if ":" in raw_mode:
        mode_part, sub_part = raw_mode.split(":", 1)
        if not mode_part or not sub_part:
            raise ValueError(f"Invalid mode specification {mode_arg!r}")
        raw_mode = mode_part.strip()
        inline_submode = sub_part.strip()

    if raw_mode in _LEGACY_MODE_ALIASES:
        canonical_mode, alias_submode = _LEGACY_MODE_ALIASES[raw_mode]
        mode = get_mode(canonical_mode)
        if inline_submode is not None:
            raise ValueError(
                f"Legacy mode alias {raw_mode!r} cannot be combined with ':{inline_submode}'"
            )
        target_submode = submode_arg if submode_arg is not None else alias_submode
        return mode, get_submode(mode.id, target_submode)

    mode = get_mode(raw_mode)
    if inline_submode is not None and submode_arg is not None:
        sub_from_inline = get_submode(mode.id, inline_submode)
        sub_from_arg = get_submode(mode.id, submode_arg)
        if sub_from_inline.id != sub_from_arg.id:
            raise ValueError(
                f"Conflicting sub-modes {inline_submode!r} and {submode_arg!r} "
                f"for mode {mode.id!r}"
            )
        return mode, sub_from_arg

    chosen_sub = inline_submode if inline_submode is not None else submode_arg
    return mode, get_submode(mode.id, chosen_sub)
