"""Utilities and CLI helpers for creating, validating, and listing taptype JSON packs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .packs import (
    SCHEMA_VERSION,
    VALID_CHARSETS,
    VALID_FLOWS,
    clean_tokens,
    load_dojo_packs,
    load_practice_packs,
    user_packs_dir,
    validate_pack_dict,
)

_SAFE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def _normalize_id(raw: str, field_name: str) -> str:
    norm = raw.strip().lower().replace(" ", "_")
    if not norm:
        raise ValueError(f"{field_name} cannot be empty")
    if not _SAFE_ID_RE.match(norm):
        raise ValueError(
            f"{field_name} must start with a letter or digit and contain only "
            "lowercase letters, digits, underscores, or hyphens"
        )
    return norm


def build_practice_pack_from_text(
    text: str,
    *,
    mode: str = "custom",
    pack_id: str,
    label: Optional[str] = None,
    short_label: Optional[str] = None,
    description: str = "",
    flow: str = "shuffled",
    charset: str = "ascii_alpha",
) -> Dict[str, Any]:
    """Convert raw text into a validated schema-v1 practice JSON payload."""
    norm_mode = _normalize_id(mode, "mode")
    norm_id = _normalize_id(pack_id, "pack_id")

    if flow not in VALID_FLOWS:
        raise ValueError(f"Unsupported flow {flow!r}. Expected one of {VALID_FLOWS}")
    if charset not in VALID_CHARSETS:
        raise ValueError(f"Unsupported charset {charset!r}. Expected one of {VALID_CHARSETS}")

    dedupe = flow == "shuffled"
    tokens = clean_tokens(text.split(), charset=charset, deduplicate=dedupe)
    if not tokens:
        raise ValueError(
            f"No valid tokens extracted from input using charset={charset!r}"
        )

    display_label = (label or norm_id).strip()
    display_short = (short_label or display_label[:6]).strip()
    desc = description.strip() or f"Custom {display_label} pack"

    payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "practice",
        "mode": norm_mode,
        "mode_label": norm_mode,
        "mode_short_label": norm_mode[:4],
        "mode_description": f"Custom {norm_mode} packs",
        "id": norm_id,
        "label": display_label,
        "short_label": display_short,
        "description": desc,
        "aliases": [],
        "flow": flow,
        "charset": charset,
        "words": list(tokens),
    }
    errors = validate_pack_dict(payload)
    if errors:
        raise ValueError("; ".join(errors))
    return payload


def create_pack_file(
    text: str,
    *,
    mode: str = "custom",
    pack_id: str,
    label: Optional[str] = None,
    short_label: Optional[str] = None,
    description: str = "",
    flow: str = "shuffled",
    charset: str = "ascii_alpha",
    output: Optional[Path] = None,
    user_dir: Optional[Path] = None,
) -> Tuple[Path, int]:
    """Build a practice pack from `text`, validate it, and write it as UTF-8 JSON."""
    payload = build_practice_pack_from_text(
        text,
        mode=mode,
        pack_id=pack_id,
        label=label,
        short_label=short_label,
        description=description,
        flow=flow,
        charset=charset,
    )
    dest = (
        output
        if output is not None
        else user_packs_dir(user_dir) / "practice" / payload["mode"] / f"{payload['id']}.json"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest, len(payload["words"])


def init_pack_template(
    kind: str,
    pack_id: str,
    *,
    mode: str = "custom",
    output: Optional[Path] = None,
    user_dir: Optional[Path] = None,
) -> Path:
    """Write a starter JSON template for a `practice` or `dojo` pack."""
    norm_id = _normalize_id(pack_id, "pack_id")
    if kind == "practice":
        norm_mode = _normalize_id(mode, "mode")
        payload: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "kind": "practice",
            "mode": norm_mode,
            "mode_label": norm_mode,
            "mode_short_label": norm_mode[:4],
            "mode_description": f"Custom {norm_mode} packs",
            "id": norm_id,
            "label": norm_id,
            "short_label": norm_id[:6],
            "description": "Edit words below and customize flow/charset",
            "aliases": [],
            "flow": "shuffled",
            "charset": "unicode_alpha",
            "words": ["sample", "typing", "words", "go", "here"],
        }
        default_dest = user_packs_dir(user_dir) / "practice" / norm_mode / f"{norm_id}.json"
    elif kind == "dojo":
        payload = {
            "schema_version": SCHEMA_VERSION,
            "kind": "dojo",
            "id": norm_id,
            "label": f"Custom Dojo ({norm_id})",
            "warmup": {
                "duration_s": 60.0,
                "phase_seconds": 15.0,
                "phases": [
                    {
                        "label": "1/1 · custom warmup",
                        "source_stage": "01",
                        "focus_keys": ["a", "s", "d", "f", "j", "k", "l"],
                    }
                ],
            },
            "stages": [
                {
                    "id": "01",
                    "slug": "anchors",
                    "title": "01 · anchors",
                    "subtitle": "edit patterns and focus keys",
                    "is_warmup": False,
                    "duration_s": None,
                    "target_chars": 80,
                    "focus_keys": ["f", "j", "d", "k"],
                    "adaptive": False,
                    "aliases": [],
                    "generator": "pattern_pool",
                    "patterns": ["fj", "jf", "dk", "kd", "fjdk", "kdfj"],
                },
                {
                    "id": "02",
                    "slug": "custom_words",
                    "title": "02 · custom words",
                    "subtitle": "edit custom words list",
                    "is_warmup": False,
                    "duration_s": None,
                    "target_chars": 100,
                    "focus_keys": ["a", "s", "d", "f", "j", "k", "l"],
                    "adaptive": False,
                    "aliases": [],
                    "generator": "custom_text",
                    "words": ["ask", "dad", "fall", "salad", "glass", "flash"],
                },
            ],
        }
        default_dest = user_packs_dir(user_dir) / "dojo" / f"{norm_id}.json"
    else:
        raise ValueError(f"Unsupported pack kind {kind!r}. Expected 'practice' or 'dojo'")

    errors = validate_pack_dict(payload)
    if errors:
        raise ValueError("; ".join(errors))

    dest = output if output is not None else default_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def format_pack_list(user_dir: Optional[Path] = None) -> str:
    """Format a human-readable summary of all discovered practice and dojo packs."""
    practice_packs = load_practice_packs(user_dir=user_dir, include_user=True)
    dojo_packs = load_dojo_packs(user_dir=user_dir, include_user=True)

    lines: List[str] = ["PRACTICE PACKS:"]
    for p in practice_packs:
        lines.append(
            f"  {p.mode}:{p.id:<14} [{p.source:<7}] "
            f"flow={p.flow:<10} charset={p.charset:<13} words={len(p.words):>5}  {p.path}"
        )

    lines.append("")
    lines.append("DOJO PACKS:")
    for pack_id in sorted(dojo_packs):
        d = dojo_packs[pack_id]
        lines.append(
            f"  {d.id:<20} [{d.source:<7}] "
            f"stages={len(d.stages):>2}  label={d.label!r}  {d.path}"
        )
    return "\n".join(lines)
