"""JSON content pack discovery, validation, and loading for taptype."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_VERSION: int = 1
VALID_FLOWS: Tuple[str, ...] = ("shuffled", "sequential")
VALID_CHARSETS: Tuple[str, ...] = ("ascii_alpha", "unicode_alpha", "printable")
VALID_DOJO_GENERATORS: Tuple[str, ...] = (
    "warmup",
    "pattern_pool",
    "keyset_filter",
    "alternating",
    "full_flow",
    "custom_text",
)

BUILTIN_DATA_DIR: Path = Path(__file__).resolve().parent / "data"
DEFAULT_USER_PACKS_DIR: Path = Path.home() / ".config" / "taptype" / "packs"

CANONICAL_CODE_LANGUAGES: Tuple[str, ...] = (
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


def user_packs_dir(override: Optional[Path] = None) -> Path:
    """Return the active user packs directory, honoring `TAPTYPE_PACKS_DIR`."""
    if override is not None:
        return override
    env_dir = os.environ.get("TAPTYPE_PACKS_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return DEFAULT_USER_PACKS_DIR


def clean_tokens(
    raw_tokens: Iterable[str],
    charset: str = "ascii_alpha",
    *,
    deduplicate: bool = True,
) -> Tuple[str, ...]:
    """Normalize raw string tokens according to `charset` rules."""
    if charset not in VALID_CHARSETS:
        raise ValueError(f"Unsupported charset {charset!r}. Expected one of {VALID_CHARSETS}")

    cleaned: List[str] = []
    seen: set[str] = set()
    for raw in raw_tokens:
        if not isinstance(raw, str):
            continue
        if charset == "ascii_alpha":
            token = raw.strip().lower()
            if not token or not token.isascii() or not token.isalpha():
                continue
        elif charset == "unicode_alpha":
            token = raw.strip().lower()
            if not token or not token.isalpha():
                continue
        else:  # printable
            token = raw.strip()
            if not token or not all(ch.isprintable() and not ch.isspace() for ch in token):
                continue

        if deduplicate:
            if token in seen:
                continue
            seen.add(token)
        cleaned.append(token)
    return tuple(cleaned)


@dataclass(frozen=True)
class PracticePack:
    """Validated practice typing vocabulary or sequential passage pack."""

    id: str
    mode: str
    mode_label: str
    mode_short_label: str
    mode_description: str
    label: str
    short_label: str
    description: str
    aliases: Tuple[str, ...]
    flow: str
    charset: str
    words: Tuple[str, ...]
    core_words: Tuple[str, ...]
    extended_words: Tuple[str, ...]
    source: str
    path: Path


@dataclass(frozen=True)
class WarmupPhaseSpec:
    """Single warmup phase configuration loaded from a Dojo JSON pack."""

    label: str
    focus_keys: Tuple[str, ...]
    source_stage: Optional[str] = None
    source_practice: Optional[str] = None
    generator: Optional[str] = None
    allowed_keys: str = ""
    required_any_keys: str = ""
    min_len: int = 1
    max_len: int = 32
    fallback_stage: Optional[str] = None


@dataclass(frozen=True)
class DojoStageSpec:
    """Single stage specification loaded from a Dojo JSON pack."""

    id: str
    slug: str
    title: str
    subtitle: str
    is_warmup: bool
    duration_s: Optional[float]
    target_chars: int
    focus_keys: Tuple[str, ...]
    adaptive: bool
    aliases: Tuple[str, ...]
    generator: str
    patterns: Tuple[str, ...] = ()
    curated_words: Tuple[str, ...] = ()
    allowed_keys: str = ""
    required_any_keys: str = ""
    min_required_keys: str = ""
    min_required_count: int = 0
    min_len: int = 1
    max_len: int = 32
    custom_words: Tuple[str, ...] = ()


@dataclass(frozen=True)
class DojoPack:
    """Validated Dojo curriculum pack loaded from JSON."""

    id: str
    label: str
    warmup_duration_s: float
    warmup_phase_seconds: float
    warmup_phases: Tuple[WarmupPhaseSpec, ...]
    stages: Tuple[DojoStageSpec, ...]
    source: str
    path: Path


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _validate_practice_dict(data: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not _is_nonempty_str(data.get("mode")):
        errors.append("practice pack requires a non-empty string 'mode'")
    if not _is_nonempty_str(data.get("id")):
        errors.append("practice pack requires a non-empty string 'id'")

    flow = data.get("flow", "shuffled")
    if flow not in VALID_FLOWS:
        errors.append(f"invalid 'flow' {flow!r}; expected one of {VALID_FLOWS}")

    charset = data.get("charset", "ascii_alpha")
    if charset not in VALID_CHARSETS:
        errors.append(f"invalid 'charset' {charset!r}; expected one of {VALID_CHARSETS}")

    if "aliases" in data and not _is_str_list(data["aliases"]):
        errors.append("'aliases' must be a list of strings")

    has_words = "words" in data
    has_pools = "pools" in data
    if not has_words and not has_pools:
        errors.append("practice pack must define either 'words' or 'pools'")
        return errors

    if charset in VALID_CHARSETS and flow in VALID_FLOWS:
        dedupe = flow == "shuffled"
        if has_pools:
            pools = data["pools"]
            if not isinstance(pools, dict) or not _is_str_list(pools.get("core")):
                errors.append("'pools' must be an object containing a string list 'core'")
            elif "extended" in pools and not _is_str_list(pools["extended"]):
                errors.append("'pools.extended' must be a list of strings")
            else:
                core = clean_tokens(pools["core"], charset, deduplicate=dedupe)
                ext = clean_tokens(pools.get("extended", ()), charset, deduplicate=dedupe)
                if not core and not ext:
                    errors.append("practice pack 'pools' produced 0 valid tokens after cleaning")
        elif has_words:
            if not _is_str_list(data["words"]):
                errors.append("'words' must be a list of strings")
            else:
                cleaned = clean_tokens(data["words"], charset, deduplicate=dedupe)
                if not cleaned:
                    errors.append("practice pack 'words' produced 0 valid tokens after cleaning")
    return errors


def _validate_dojo_dict(data: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not _is_nonempty_str(data.get("id")):
        errors.append("dojo pack requires a non-empty string 'id'")

    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append("dojo pack requires a non-empty list 'stages'")
        return errors

    seen_ids: set[str] = set()
    for idx, stage in enumerate(stages):
        prefix = f"stages[{idx}]"
        if not isinstance(stage, dict):
            errors.append(f"{prefix} must be an object")
            continue
        sid = stage.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"{prefix}.id must be a non-empty string")
        elif sid in seen_ids:
            errors.append(f"duplicate stage id {sid!r}")
        else:
            seen_ids.add(sid)

        for field_name in ("slug", "title"):
            if not _is_nonempty_str(stage.get(field_name)):
                errors.append(f"{prefix}.{field_name} must be a non-empty string")

        gen = stage.get("generator")
        if gen not in VALID_DOJO_GENERATORS:
            errors.append(
                f"{prefix}.generator {gen!r} invalid; expected one of {VALID_DOJO_GENERATORS}"
            )

        focus_keys = stage.get("focus_keys", [])
        if not _is_str_list(focus_keys):
            errors.append(f"{prefix}.focus_keys must be a list of strings")

        if gen == "pattern_pool":
            patterns = stage.get("patterns")
            if (
                not isinstance(patterns, list)
                or not all(isinstance(p, str) for p in patterns)
                or not any(p.strip() for p in patterns)
            ):
                errors.append(f"{prefix}.patterns must be a non-empty list of strings")
        elif gen == "custom_text":
            words = stage.get("words")
            text = stage.get("text")
            has_valid_words = (
                isinstance(words, list)
                and all(isinstance(w, str) for w in words)
                and any(w.strip() for w in words)
            )
            has_valid_text = isinstance(text, str) and bool(text.strip())
            if not has_valid_words and not has_valid_text:
                errors.append(
                    f"{prefix} with generator 'custom_text' requires non-empty 'words' or 'text'"
                )
    return errors


def validate_pack_dict(data: Any) -> List[str]:
    """Validate a parsed JSON pack mapping and return a list of error strings."""
    if not isinstance(data, dict):
        return ["pack root must be a JSON object"]

    errors: List[str] = []
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"unsupported or missing 'schema_version' {data.get('schema_version')!r}; "
            f"expected {SCHEMA_VERSION}"
        )

    kind = data.get("kind")
    if kind == "practice":
        errors.extend(_validate_practice_dict(data))
    elif kind == "dojo":
        errors.extend(_validate_dojo_dict(data))
    else:
        errors.append("pack 'kind' must be 'practice' or 'dojo'")
    return errors


def validate_pack_file(path: Path) -> List[str]:
    """Read and validate a JSON pack file on disk, returning any validation errors."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"cannot read file: {exc}"]
    except UnicodeDecodeError as exc:
        return [f"invalid UTF-8 encoding: {exc}"]

    try:
        data = json.loads(raw)
    except ValueError as exc:
        return [f"invalid JSON: {exc}"]

    return validate_pack_dict(data)


def _read_valid_pack_json(path: Path) -> Optional[Dict[str, Any]]:
    """Load a pack JSON file if valid; return None if unreadable or invalid."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or validate_pack_dict(data):
        return None
    return data


def _parse_practice_pack(data: Dict[str, Any], *, source: str, path: Path) -> PracticePack:
    mode = str(data["mode"]).strip().lower()
    pack_id = str(data["id"]).strip().lower()
    flow = str(data.get("flow", "shuffled"))
    charset = str(data.get("charset", "ascii_alpha"))
    dedupe = flow == "shuffled"

    if "pools" in data:
        pools = data["pools"]
        core_words = clean_tokens(pools["core"], charset, deduplicate=dedupe)
        raw_ext = clean_tokens(pools.get("extended", ()), charset, deduplicate=dedupe)
        core_set = set(core_words)
        extended_words = tuple(tok for tok in raw_ext if tok not in core_set)
        all_words = clean_tokens((*core_words, *extended_words), charset, deduplicate=dedupe)
    else:
        all_words = clean_tokens(data["words"], charset, deduplicate=dedupe)
        core_words = all_words
        extended_words = ()

    label = str(data.get("label") or pack_id).strip()
    short_label = str(data.get("short_label") or label).strip()
    mode_label = str(data.get("mode_label") or mode).strip()
    mode_short_label = str(data.get("mode_short_label") or mode_label).strip()
    mode_description = str(data.get("mode_description") or f"{mode_label} packs").strip()
    description = str(data.get("description") or f"{label} typing pack").strip()
    aliases = tuple(
        a.strip().lower()
        for a in data.get("aliases", ())
        if isinstance(a, str) and a.strip()
    )

    return PracticePack(
        id=pack_id,
        mode=mode,
        mode_label=mode_label,
        mode_short_label=mode_short_label,
        mode_description=mode_description,
        label=label,
        short_label=short_label,
        description=description,
        aliases=aliases,
        flow=flow,
        charset=charset,
        words=all_words,
        core_words=core_words,
        extended_words=extended_words,
        source=source,
        path=path,
    )


def _parse_dojo_pack(data: Dict[str, Any], *, source: str, path: Path) -> DojoPack:
    pack_id = str(data["id"]).strip().lower()
    label = str(data.get("label") or pack_id).strip()

    warmup_raw = data.get("warmup") or {}
    warmup_duration_s = float(warmup_raw.get("duration_s", 60.0))
    warmup_phase_seconds = float(warmup_raw.get("phase_seconds", 15.0))
    phases: List[WarmupPhaseSpec] = []
    for p in warmup_raw.get("phases", ()):
        if not isinstance(p, dict):
            continue
        phases.append(
            WarmupPhaseSpec(
                label=str(p.get("label", "")),
                focus_keys=tuple(str(k) for k in p.get("focus_keys", ())),
                source_stage=p.get("source_stage"),
                source_practice=p.get("source_practice"),
                generator=p.get("generator"),
                allowed_keys=str(p.get("allowed_keys", "")),
                required_any_keys=str(p.get("required_any_keys", "")),
                min_len=int(p.get("min_len", 1)),
                max_len=int(p.get("max_len", 32)),
                fallback_stage=p.get("fallback_stage"),
            )
        )

    stages: List[DojoStageSpec] = []
    for s in data["stages"]:
        custom_words: Tuple[str, ...] = ()
        if s.get("generator") == "custom_text":
            if isinstance(s.get("words"), list):
                custom_words = tuple(str(w).strip() for w in s["words"] if str(w).strip())
            elif isinstance(s.get("text"), str):
                custom_words = tuple(w for w in s["text"].split() if w.strip())

        dur_val = s.get("duration_s")
        stages.append(
            DojoStageSpec(
                id=str(s["id"]).strip(),
                slug=str(s["slug"]).strip(),
                title=str(s["title"]).strip(),
                subtitle=str(s.get("subtitle", "")).strip(),
                is_warmup=bool(s.get("is_warmup", False)),
                duration_s=float(dur_val) if dur_val is not None else None,
                target_chars=int(s.get("target_chars", 80)),
                focus_keys=tuple(str(k) for k in s.get("focus_keys", ())),
                adaptive=bool(s.get("adaptive", False)),
                aliases=tuple(
                    str(a).strip().lower()
                    for a in s.get("aliases", ())
                    if str(a).strip()
                ),
                generator=str(s["generator"]),
                patterns=tuple(str(p) for p in s.get("patterns", ())),
                curated_words=tuple(str(w) for w in s.get("curated_words", ())),
                allowed_keys=str(s.get("allowed_keys", "")),
                required_any_keys=str(s.get("required_any_keys", "")),
                min_required_keys=str(s.get("min_required_keys", "")),
                min_required_count=int(s.get("min_required_count", 0)),
                min_len=int(s.get("min_len", 1)),
                max_len=int(s.get("max_len", 32)),
                custom_words=custom_words,
            )
        )

    return DojoPack(
        id=pack_id,
        label=label,
        warmup_duration_s=warmup_duration_s,
        warmup_phase_seconds=warmup_phase_seconds,
        warmup_phases=tuple(phases),
        stages=tuple(stages),
        source=source,
        path=path,
    )


def _ordered_builtin_practice_paths() -> List[Path]:
    practice_dir = BUILTIN_DATA_DIR / "practice"
    if not practice_dir.is_dir():
        return []

    ordered: List[Path] = []
    seen: set[Path] = set()

    priority = [
        practice_dir / "english" / "standard.json",
        practice_dir / "english" / "5k.json",
        *(practice_dir / "code" / f"{lang}.json" for lang in CANONICAL_CODE_LANGUAGES),
    ]
    for path in priority:
        if path.is_file():
            resolved = path.resolve()
            ordered.append(path)
            seen.add(resolved)

    for path in sorted(practice_dir.rglob("*.json")):
        resolved = path.resolve()
        if resolved not in seen:
            ordered.append(path)
            seen.add(resolved)
    return ordered


def _iter_user_pack_files(user_dir: Optional[Path]) -> List[Path]:
    target = user_packs_dir(user_dir)
    if not target.is_dir():
        return []
    return sorted(p for p in target.rglob("*.json") if p.is_file())


def load_practice_packs(
    user_dir: Optional[Path] = None,
    *,
    include_user: bool = True,
) -> Tuple[PracticePack, ...]:
    """Load built-in and optional user practice packs (user overrides built-in by (mode, id))."""
    ordered_keys: List[Tuple[str, str]] = []
    by_key: Dict[Tuple[str, str], PracticePack] = {}

    for path in _ordered_builtin_practice_paths():
        data = _read_valid_pack_json(path)
        if data is None or data.get("kind") != "practice":
            continue
        pack = _parse_practice_pack(data, source="builtin", path=path)
        key = (pack.mode, pack.id)
        if key not in by_key:
            ordered_keys.append(key)
        by_key[key] = pack

    if include_user:
        for path in _iter_user_pack_files(user_dir):
            data = _read_valid_pack_json(path)
            if data is None or data.get("kind") != "practice":
                continue
            pack = _parse_practice_pack(data, source="user", path=path)
            key = (pack.mode, pack.id)
            if key not in by_key:
                ordered_keys.append(key)
            by_key[key] = pack

    return tuple(by_key[k] for k in ordered_keys)


def load_dojo_packs(
    user_dir: Optional[Path] = None,
    *,
    include_user: bool = True,
) -> Dict[str, DojoPack]:
    """Load built-in and optional user Dojo packs keyed by pack ID."""
    packs: Dict[str, DojoPack] = {}

    dojo_dir = BUILTIN_DATA_DIR / "dojo"
    if dojo_dir.is_dir():
        for path in sorted(dojo_dir.glob("*.json")):
            data = _read_valid_pack_json(path)
            if data is None or data.get("kind") != "dojo":
                continue
            pack = _parse_dojo_pack(data, source="builtin", path=path)
            packs[pack.id] = pack

    if include_user:
        for path in _iter_user_pack_files(user_dir):
            data = _read_valid_pack_json(path)
            if data is None or data.get("kind") != "dojo":
                continue
            pack = _parse_dojo_pack(data, source="user", path=path)
            packs[pack.id] = pack

    return packs


def get_dojo_pack(pack_id: str = "default", user_dir: Optional[Path] = None) -> DojoPack:
    """Resolve a Dojo pack by ID, raising ValueError if not found."""
    key = pack_id.strip().lower()
    packs = load_dojo_packs(user_dir=user_dir)
    if key not in packs:
        available = ", ".join(sorted(packs.keys()))
        raise ValueError(f"Unknown Dojo pack {pack_id!r}. Available packs: {available}")
    return packs[key]
