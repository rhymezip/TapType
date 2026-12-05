"""CLI argument parsing and subcommand routing for taptype."""

from __future__ import annotations

import argparse
import curses
import os
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

from . import __version__, sound
from . import dojo as dojo_registry
from . import modes as modes_registry
from .dojo import get_stage, set_active_dojo_pack
from .modes import DEFAULT_MODE_ID, parse_mode_spec
from .pack_builder import create_pack_file, format_pack_list, init_pack_template
from .packs import VALID_CHARSETS, VALID_FLOWS, validate_pack_file


def _normalize_mode_arg(value: str) -> str:
    """Normalize CLI ``--mode`` input before argparse choice validation."""
    return value.strip().lower()


class _TrackPracticeFlagAction(argparse.Action):
    """Store option value and mark that user explicitly requested PRACTICE mode."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: Optional[str] = None,
    ) -> None:
        setattr(namespace, self.dest, values)
        setattr(namespace, "_explicit_practice", True)


def _build_parser() -> argparse.ArgumentParser:
    mode_summary = ", ".join(
        f"{m.id} ({'/'.join(s.id for s in m.submodes)})" for m in modes_registry.MODES
    )
    parser = argparse.ArgumentParser(
        prog="taptype",
        description=(
            f"Minimal, monkeytype-inspired terminal typing test (30s / 50s; {mode_summary}) "
            "with zero-latency Dojo LEARN mode."
        ),
        epilog=(
            "in-app keys: type to start | space next word | backspace delete | "
            "ctrl+backspace clear word | 1/2 time | C or shift+tab mode | "
            "left/right or S sub-mode | Tab restart | Esc menu | M sound | Q quit | "
            "subcommand: taptype pack --help"
        ),
    )
    parser.add_argument(
        "-m",
        "--mode",
        action=_TrackPracticeFlagAction,
        default=DEFAULT_MODE_ID,
        type=_normalize_mode_arg,
        help=(
            f"Typing mode or mode:submode (e.g. english, english:5k, code, code:python; "
            f"default: {DEFAULT_MODE_ID}). Skips main menu."
        ),
    )
    parser.add_argument(
        "-s",
        "--submode",
        action=_TrackPracticeFlagAction,
        default=None,
        type=_normalize_mode_arg,
        help=(
            "Optional sub-mode within the selected mode "
            "(e.g. standard, 5k, all, python, swift). Skips main menu."
        ),
    )
    parser.add_argument(
        "--learn",
        nargs="?",
        const="00",
        default=None,
        type=_normalize_mode_arg,
        metavar="STAGE",
        help="Launch LEARN (Dojo) mode directly at optional stage (e.g. warmup, 01..12).",
    )
    parser.add_argument(
        "--learn-pack",
        default=None,
        type=_normalize_mode_arg,
        metavar="PACK_ID",
        help="Dojo curriculum pack ID to load for LEARN mode (default: 'default').",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _run_pack_cli(argv: Sequence[str]) -> int:
    """Handle `taptype pack <create|validate|list|init>` subcommands."""
    parser = argparse.ArgumentParser(
        prog="taptype pack",
        description="Create, validate, initialize, and list taptype JSON content packs.",
    )
    subparsers = parser.add_subparsers(dest="pack_cmd", required=True)

    create_p = subparsers.add_parser(
        "create",
        help="Convert a text/code file, --text string, or stdin into a JSON practice pack.",
    )
    create_p.add_argument("source", nargs="?", type=Path, help="Optional source text/code file.")
    create_p.add_argument("--id", required=True, dest="pack_id", help="Sub-mode / pack ID.")
    create_p.add_argument("--mode", default="custom", help="Target mode name (default: custom).")
    create_p.add_argument("--label", default=None, help="Display label.")
    create_p.add_argument("--short-label", default=None, help="Compact badge label.")
    create_p.add_argument("--description", default="", help="Pack description.")
    create_p.add_argument(
        "--flow",
        choices=VALID_FLOWS,
        default="shuffled",
        help="Word flow: shuffled (random pool) or sequential (ordered passage).",
    )
    create_p.add_argument(
        "--charset",
        choices=VALID_CHARSETS,
        default="ascii_alpha",
        help="Token filter: ascii_alpha, unicode_alpha, or printable.",
    )
    create_p.add_argument("--text", default=None, help="Inline text instead of a source file.")
    create_p.add_argument("--output", type=Path, default=None, help="Explicit output JSON path.")

    validate_p = subparsers.add_parser("validate", help="Validate a JSON pack file.")
    validate_p.add_argument("path", type=Path, help="Path to JSON pack file.")

    subparsers.add_parser("list", help="List all discovered built-in and user packs.")

    init_p = subparsers.add_parser("init", help="Generate a starter JSON pack template.")
    init_p.add_argument(
        "--kind",
        choices=("practice", "dojo"),
        default="practice",
        help="Template kind (practice or dojo).",
    )
    init_p.add_argument("--id", required=True, dest="pack_id", help="Pack ID.")
    init_p.add_argument("--mode", default="custom", help="Mode for practice template.")
    init_p.add_argument("--output", type=Path, default=None, help="Explicit output JSON path.")

    args = parser.parse_args(list(argv))

    if args.pack_cmd == "list":
        sys.stdout.write(format_pack_list() + "\n")
        return 0

    if args.pack_cmd == "validate":
        errors = validate_pack_file(args.path)
        if errors:
            for err in errors:
                sys.stderr.write(f"error: {err}\n")
            return 1
        sys.stdout.write(f"OK: {args.path}\n")
        return 0

    if args.pack_cmd == "init":
        try:
            dest = init_pack_template(
                args.kind,
                args.pack_id,
                mode=args.mode,
                output=args.output,
            )
        except ValueError as exc:
            parser.error(str(exc))
        sys.stdout.write(f"Created template: {dest}\n")
        return 0

    if args.text is not None:
        raw_text = args.text
    elif args.source is not None:
        try:
            raw_text = args.source.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parser.error(f"Cannot read {args.source}: {exc}")
    else:
        raw_text = sys.stdin.read()

    try:
        dest, count = create_pack_file(
            raw_text,
            mode=args.mode,
            pack_id=args.pack_id,
            label=args.label,
            short_label=args.short_label,
            description=args.description,
            flow=args.flow,
            charset=args.charset,
            output=args.output,
        )
    except ValueError as exc:
        parser.error(str(exc))
    sys.stdout.write(f"Created pack ({count} tokens): {dest}\n")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for taptype."""
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] == "pack":
        return _run_pack_cli(args_list[1:])

    if args_list == ["help"]:
        args_list = ["--help"]
    elif args_list == ["version"]:
        args_list = ["--version"]

    modes_registry.reload_modes()
    parser = _build_parser()
    args = parser.parse_args(args_list)
    try:
        selected_mode, selected_submode = parse_mode_spec(args.mode, args.submode)
    except ValueError as exc:
        parser.error(str(exc))

    explicit_practice = bool(getattr(args, "_explicit_practice", False))
    learn_stage: Optional[str] = None
    if args.learn is not None or args.learn_pack is not None:
        if explicit_practice:
            parser.error("--learn/--learn-pack cannot be combined with --mode or --submode")
        target_pack = args.learn_pack or "default"
        try:
            set_active_dojo_pack(target_pack)
            stage_spec = args.learn if args.learn is not None else dojo_registry.DOJO_STAGES[0].id
            learn_stage = get_stage(stage_spec).id
        except ValueError as exc:
            parser.error(str(exc))
        start_screen = "learn"
    elif explicit_practice:
        start_screen = "practice"
    else:
        start_screen = "menu"

    from .app import _run_tui

    os.environ.setdefault("ESCDELAY", "25")
    try:
        curses.wrapper(
            _run_tui,
            selected_mode.id,
            selected_submode.id,
            start_screen=start_screen,
            learn_stage=learn_stage,
        )
        return 0
    except KeyboardInterrupt:
        return 0
    except curses.error as exc:
        sys.stderr.write(f"terminal error: {exc}\n")
        sys.stderr.write("try resizing terminal or running with: python -m taptype\n")
        return 1
    except Exception:
        try:
            curses.endwin()
        except curses.error:
            pass
        raise
    finally:
        sound.shutdown()


if __name__ == "__main__":
    sys.exit(main())
