#!/usr/bin/env python3
"""taptype — minimal, monkeytype-inspired terminal typing test."""

from __future__ import annotations

import argparse
import curses
import math
import os
from pathlib import Path
import sys
import time
from typing import Any, List, Optional, Sequence, Tuple

from . import __version__, dojo as dojo_registry, modes as modes_registry, sound
from .dojo import get_stage, set_active_dojo_pack
from .dojo_ui import read_key, run_dojo_loop, run_main_menu
from .engine import (
    FinalStats,
    MODE_LABELS,
    TypingSession,
    build_lines,
)
from .modes import (
    DEFAULT_MODE_ID,
    SubMode,
    TypingMode,
    parse_mode_spec,
)
from .pack_builder import create_pack_file, format_pack_list, init_pack_template
from .packs import VALID_CHARSETS, VALID_FLOWS, validate_pack_file
from .progress import ProgressStore
from .theme import (
    attr_accent,
    attr_caret,
    attr_caret_line,
    attr_error,
    attr_error_dim,
    attr_main,
    attr_mode_badge,
    attr_sub,
    attr_sub_dim,
    attr_success,
    init_colors,
)

GRAPH_H = 7
GRAPH_W = 52
MIN_TERM_W = 50
MIN_TERM_H = 16

_CLEAR_WORD_KEYS = (23, 127) if sys.platform == "win32" else (23, 8)
_BACKSPACE_KEYS = (
    (curses.KEY_BACKSPACE, 8, 263)
    if sys.platform == "win32"
    else (curses.KEY_BACKSPACE, 127, 263)
)


def _safe_addstr(stdscr: curses.window, y: int, x: int, text: str, attr: int) -> None:
    """Write text to curses window, degrading gracefully on bounds or encoding errors."""
    if y < 0 or x < 0:
        return
    try:
        stdscr.addstr(y, x, text, attr)
    except UnicodeEncodeError:
        try:
            stdscr.addstr(y, x, text.encode("ascii", "replace").decode("ascii"), attr)
        except curses.error:
            pass
    except curses.error:
        pass


def _draw_header(
    stdscr: curses.window,
    w: int,
    mode_idx: int,
    active_mode: TypingMode,
    muted: bool,
    active_submode: SubMode | None = None,
) -> None:
    """Render minimalist top brand, duration pills, active mode/submode badge, and sound."""
    logo = "taptype"
    _safe_addstr(
        stdscr, 1, max(0, (w - len(logo)) // 2), logo, attr_sub_dim() | curses.A_BOLD
    )

    sub = active_submode if active_submode is not None else active_mode.default_submode
    y = 3
    snd = "♪ off" if muted else "♪ on"
    sep = "  •  "
    mode_pill = f" {active_mode.label} · {sub.label} "
    durations_w = sum(len(lbl) + 2 for lbl in MODE_LABELS) + (len(MODE_LABELS) - 1)
    bar_w = durations_w + len(sep) + len(mode_pill) + len(sep) + len(snd)
    if bar_w > w - 6:
        sep = " • "
        mode_pill = f" {active_mode.short_label}·{sub.short_label} "
        bar_w = durations_w + len(sep) + len(mode_pill) + len(sep) + len(snd)

    x = max(2, (w - bar_w) // 2)

    for i, label in enumerate(MODE_LABELS):
        txt = f" {label} "
        attr = attr_caret() if i == mode_idx else attr_sub()
        _safe_addstr(stdscr, y, x, txt, attr)
        x += len(txt)
        if i < len(MODE_LABELS) - 1:
            x += 1

    _safe_addstr(stdscr, y, x, sep, attr_sub_dim())
    x += len(sep)
    is_base_default = (
        active_mode.id == DEFAULT_MODE_ID and sub.id == active_mode.default_submode_id
    )
    _safe_addstr(
        stdscr,
        y,
        x,
        mode_pill,
        attr_mode_badge(is_base_default),
    )
    x += len(mode_pill)
    _safe_addstr(stdscr, y, x, sep, attr_sub_dim())
    x += len(sep)
    _safe_addstr(stdscr, y, x, snd, attr_sub() if not muted else attr_sub_dim())

    line = "─" * max(0, min(w - 8, 56))
    _safe_addstr(
        stdscr, y + 1, max(0, (w - len(line)) // 2), line, attr_sub_dim() | curses.A_DIM
    )


def _draw_footer(
    stdscr: curses.window, w: int, h: int, *, allow_menu_return: bool = False
) -> None:
    """Render minimal keyboard shortcut hints along the bottom of the screen."""
    y = h - 3
    if y < 6:
        return
    if allow_menu_return:
        candidates: Tuple[str, ...] = (
            "tab  restart   •   1 / 2  time   •   C / shift+tab  mode   •   ← / → / S  sub   •   M  sound   •   Esc  menu   •   Q  quit",
            "tab restart  •  1/2 time  •  C mode  •  ←/→ sub  •  M sound  •  Esc menu  •  Q quit",
            "tab restart • 1/2 time • C mode • ←/→ sub • M snd • Esc menu • Q quit",
            "tab • 1/2 • C mode • ←/→ sub • M snd • Q quit",
        )
    else:
        candidates = (
            "tab  restart   •   1 / 2  time   •   C / shift+tab  mode   •   ← / → / S  sub   •   M  sound   •   Q  quit",
            "tab restart  •  1/2 time  •  C mode  •  ←/→ sub  •  M sound  •  Q quit",
            "tab restart • 1/2 time • C mode • ←/→ sub • M sound • Q quit",
            "tab • 1/2 • C mode • ←/→ sub • M snd • Q quit",
        )
    txt = candidates[-1]
    for candidate in candidates:
        if len(candidate) <= w - 4:
            txt = candidate
            break
    _safe_addstr(stdscr, y, max(0, (w - len(txt)) // 2), txt, attr_sub_dim())


def _draw_words(
    stdscr: curses.window,
    session: TypingSession,
    lines: List[List[int]],
    h: int,
    w: int,
    available_w: int,
    time_left: int,
    live_wpm: int,
    live_acc: float,
) -> None:
    """Render live timer/metrics above a spacious 3-line word block with steady caret."""
    start_x = (w - available_w) // 2

    cur_line_idx = 0
    for li, line in enumerate(lines):
        if session.cur_word in line:
            cur_line_idx = li
            break

    visible_lines = 3
    top = max(0, cur_line_idx - 1)
    if top + visible_lines > len(lines):
        top = max(0, len(lines) - visible_lines)

    # Balanced vertical line spacing when terminal height permits
    line_step = 2 if h >= 20 else 1
    block_h = 1 + (visible_lines - 1) * line_step
    base_y = max(7, (h - block_h) // 2)

    timer_y = base_y - 2
    if timer_y >= 5:
        if session.started:
            timer_str = f"{time_left}"
            timer_attr = attr_error() if time_left <= 5 else attr_accent()
            _safe_addstr(stdscr, timer_y, start_x, timer_str, timer_attr)
            meta = f"{live_wpm} wpm  •  {live_acc:.0f}%"
            meta_x = start_x + available_w - len(meta)
            if meta_x > start_x + len(timer_str) + 2:
                _safe_addstr(stdscr, timer_y, meta_x, meta, attr_sub())
        else:
            timer_str = f"{session.duration}"
            _safe_addstr(
                stdscr, timer_y, start_x, timer_str, attr_accent() | curses.A_DIM
            )
            hint = "type to start"
            hint_x = start_x + available_w - len(hint)
            if hint_x > start_x + len(timer_str) + 2:
                _safe_addstr(
                    stdscr, timer_y, hint_x, hint, attr_sub_dim() | curses.A_DIM
                )

    for offset in range(visible_lines):
        li = top + offset
        if li >= len(lines):
            break
        y = base_y + offset * line_step
        if y >= h - 4 or y < 5:
            continue

        line = lines[li]
        x = start_x
        for idx_pos, word_idx in enumerate(line):
            word = session.words[word_idx]
            typed = session.inputs[word_idx] if word_idx < len(session.inputs) else ""
            is_current = word_idx == session.cur_word
            is_past = word_idx < session.cur_word

            for j, ch in enumerate(word):
                if is_current and j == len(typed):
                    attr = attr_caret_line()
                elif j < len(typed) and (is_past or is_current):
                    attr = attr_main() if typed[j] == ch else attr_error()
                elif is_past:
                    attr = attr_error_dim()
                else:
                    attr = attr_sub()

                _safe_addstr(stdscr, y, x, ch, attr)
                x += 1

            if len(typed) > len(word):
                extra_attr = attr_error() if is_current else attr_error_dim()
                for ch in typed[len(word) :]:
                    _safe_addstr(stdscr, y, x, ch, extra_attr)
                    x += 1
                if is_current:
                    _safe_addstr(stdscr, y, x, " ", attr_caret())
            elif is_current and len(typed) == len(word):
                _safe_addstr(stdscr, y, x, " ", attr_caret())

            if idx_pos != len(line) - 1:
                _safe_addstr(stdscr, y, x, " ", attr_sub_dim())
                x += 1


def _draw_graph(
    stdscr: curses.window,
    y0: int,
    x0: int,
    wpm_history: Sequence[int],
    raw_history: Sequence[int],
    width: int,
    height: int,
) -> None:
    """Render a block-character WPM history chart with raw WPM overlay."""
    if not wpm_history or width <= 0 or height <= 0:
        return

    peak = max(
        max(wpm_history),
        max(raw_history) if raw_history else 0,
        20,
    )
    max_wpm = max(30, int(peak * 1.1) + 5)
    n = len(wpm_history)
    blocks = (" ", "▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")

    for col in range(width):
        if n <= width:
            if col >= n:
                continue
            idx = col
        else:
            idx = min(n - 1, int(col / width * n))

        wpm = wpm_history[idx]
        raw = raw_history[idx] if idx < len(raw_history) else 0
        h_int = max(0, min(height, int(wpm / max_wpm * height)))
        h_raw = max(0, min(height, int(raw / max_wpm * height)))

        for row in range(height):
            y = y0 + height - 1 - row
            x = x0 + col
            if row < h_int:
                if row == h_int - 1 and height > 1:
                    rem = (wpm / max_wpm * height) - (h_int - 1) - 0.001
                    b_idx = max(1, min(int(rem * (len(blocks) - 1)), len(blocks) - 1))
                    ch = blocks[b_idx] if rem < 0.95 else "█"
                    _safe_addstr(stdscr, y, x, ch, attr_accent())
                else:
                    _safe_addstr(stdscr, y, x, "█", attr_accent())
            elif row < h_raw:
                _safe_addstr(stdscr, y, x, "░", attr_sub_dim())
            else:
                _safe_addstr(stdscr, y, x, " ", attr_sub_dim())

    dim_sub = attr_sub_dim() | curses.A_DIM
    _safe_addstr(stdscr, y0, max(0, x0 - 5), f"{max_wpm:3d}", dim_sub)
    _safe_addstr(stdscr, y0 + height // 2, max(0, x0 - 5), f"{max_wpm // 2:3d}", dim_sub)
    _safe_addstr(stdscr, y0 + height - 1, max(0, x0 - 5), f"{0:3d}", dim_sub)
    _safe_addstr(stdscr, y0 + height, x0, "0s", dim_sub)
    end_label = f"{n}s"
    _safe_addstr(stdscr, y0 + height, x0 + width - len(end_label), end_label, dim_sub)
    _safe_addstr(stdscr, y0 - 1, x0, "wpm history", dim_sub)


def _draw_result(
    stdscr: curses.window,
    h: int,
    w: int,
    stats: FinalStats,
    wpm_history: Sequence[int],
    raw_history: Sequence[int],
    duration: int,
    active_mode: TypingMode,
    active_submode: SubMode | None = None,
) -> None:
    """Render the Monkeytype-style end-of-test summary and WPM graph."""
    sub = active_submode if active_submode is not None else active_mode.default_submode
    y = max(6, h // 2 - 9)

    wpm_val = f"{stats.wpm}"
    acc_val = f"{stats.acc:.1f}%"
    hero_w = len("wpm ") + len(wpm_val) + 6 + len("acc ") + len(acc_val)
    hx = max(2, (w - hero_w) // 2)
    _safe_addstr(stdscr, y, hx, "wpm ", attr_sub())
    _safe_addstr(stdscr, y, hx + 4, wpm_val, attr_accent())
    ax = hx + 4 + len(wpm_val) + 6
    _safe_addstr(stdscr, y, ax, "acc ", attr_sub())
    _safe_addstr(stdscr, y, ax + 4, acc_val, attr_accent())
    y += 2

    breakdown = (
        f" ({stats.correct_chars}/{stats.incorrect_chars}/"
        f"{stats.extra_chars}/{stats.missed_chars})"
        if w > 74
        else ""
    )
    is_base_default = (
        stats.mode_id == DEFAULT_MODE_ID and stats.submode_id == active_mode.default_submode_id
    )
    mode_attr = attr_main() if is_base_default else attr_success()
    mode_display = f"{stats.mode_label} · {stats.submode_label}"
    meta_parts = [
        ("raw ", attr_sub_dim()),
        (f"{stats.raw}", attr_main()),
        ("   •   chars ", attr_sub_dim()),
        (f"{stats.chars_str}", attr_main()),
        (breakdown, attr_sub_dim() | curses.A_DIM),
        ("   •   mode ", attr_sub_dim()),
        (mode_display, mode_attr),
        ("   •   time ", attr_sub_dim()),
        (f"{duration}s", attr_main()),
    ]
    meta_len = sum(len(text) for text, _ in meta_parts)
    if meta_len > w - 4:
        compact_parts = [
            ("raw ", attr_sub_dim()),
            (f"{stats.raw}", attr_main()),
            ("  •  chars ", attr_sub_dim()),
            (f"{stats.chars_str}", attr_main()),
            ("  •  ", attr_sub_dim()),
            (f"{mode_display} {duration}s", mode_attr),
        ]
        if sum(len(text) for text, _ in compact_parts) <= w - 4:
            meta_parts = compact_parts
        else:
            short_display = f"{active_mode.short_label}·{sub.short_label}"
            meta_parts = [
                ("raw ", attr_sub_dim()),
                (f"{stats.raw}", attr_main()),
                ("  •  chars ", attr_sub_dim()),
                (f"{stats.chars_str}", attr_main()),
                ("  •  ", attr_sub_dim()),
                (f"{short_display} {duration}s", mode_attr),
            ]
        meta_len = sum(len(text) for text, _ in meta_parts)

    mx = max(2, (w - meta_len) // 2)
    for text, attr in meta_parts:
        if text:
            _safe_addstr(stdscr, y, mx, text, attr)
            mx += len(text)
    y += 2

    graph_w = min(GRAPH_W, w - 12)
    gx = max(0, (w - graph_w) // 2)
    gy = y + 1
    if gy + GRAPH_H + 3 < h - 3:
        _draw_graph(stdscr, gy, gx, wpm_history, raw_history, graph_w, GRAPH_H)
        y = gy + GRAPH_H + 2
    else:
        y += 1

    hint_candidates = (
        "tab / enter  restart  •  1/2 time  •  C mode  •  ←/→ sub  •  Q quit",
        "tab restart • 1/2 time • C mode • ←/→ sub • Q quit",
        "tab • 1/2 • C mode • ←/→ sub • Q quit",
    )
    hint = hint_candidates[-1]
    for candidate in hint_candidates:
        if len(candidate) <= w - 4:
            hint = candidate
            break
    _safe_addstr(
        stdscr, y + 1, max(0, (w - len(hint)) // 2), hint, attr_sub_dim()
    )
    pool_hint = f"{len(sub.words)} {sub.label} pool"
    if y + 3 < h - 3:
        _safe_addstr(
            stdscr,
            y + 3,
            max(0, (w - len(pool_hint)) // 2),
            pool_hint,
            attr_sub_dim() | curses.A_DIM,
        )


def _draw_too_small(stdscr: curses.window, h: int, w: int) -> None:
    """Display a resize prompt when the terminal is below minimum dimensions."""
    stdscr.erase()
    msg = f"terminal too small — resize to at least {MIN_TERM_W}x{MIN_TERM_H}"
    _safe_addstr(stdscr, h // 2, max(0, (w - len(msg)) // 2), msg, attr_error())
    _safe_addstr(
        stdscr, h // 2 + 1, max(0, (w - 15) // 2), "press Q to quit", attr_sub_dim()
    )
    try:
        stdscr.refresh()
    except curses.error:
        pass


def _available_width(w: int) -> int:
    available_w = min(76, max(28, w - 10))
    return min(available_w, max(1, w - 4))


def _is_typing_protected(session: TypingSession, ch: str) -> bool:
    """Return True when single-key shortcuts must defer to typing `ch` mid-test."""
    if not session.started or session.finished:
        return False
    if session.cur_word >= len(session.words):
        return False
    target = session.words[session.cur_word]
    if ch in target:
        return True
    return not (target.isascii() and target.isalpha() and target.islower())


def _run_tui(
    stdscr: curses.window,
    initial_mode_id: str = DEFAULT_MODE_ID,
    initial_submode_id: str | None = None,
    *,
    start_screen: str = "practice",
    learn_stage: str | None = None,
) -> None:
    """Initialize curses/audio and route between Main Menu, LEARN, and PRACTICE."""
    if hasattr(curses, "set_escdelay"):
        curses.set_escdelay(25)
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.nodelay(False)
    stdscr.timeout(-1)
    stdscr.keypad(True)
    init_colors()

    try:
        stdscr.bkgd(" ", attr_sub() | curses.A_NORMAL)
    except curses.error:
        pass

    try:
        sound.ensure_sound()
    except Exception:
        pass

    muted = False
    sound.set_mute(muted)
    progress = ProgressStore()
    active_stage = learn_stage or "00"
    screen = start_screen

    try:
        while True:
            if screen == "menu":
                choice, muted = run_main_menu(stdscr, muted=muted)
                if choice == "quit":
                    break
                screen = choice
            elif screen == "learn":
                action, muted, active_stage = run_dojo_loop(
                    stdscr,
                    initial_stage_id=active_stage,
                    progress=progress,
                    muted=muted,
                )
                if action == "quit":
                    break
                screen = "menu"
            else:
                action, muted = _event_loop(
                    stdscr,
                    initial_mode_id=initial_mode_id,
                    initial_submode_id=initial_submode_id,
                    initial_muted=muted,
                    allow_menu_return=True,
                )
                if action == "quit":
                    break
                screen = "menu"
    finally:
        sound.shutdown()


def _event_loop(
    stdscr: curses.window,
    initial_mode_id: str = DEFAULT_MODE_ID,
    initial_submode_id: str | None = None,
    *,
    initial_muted: bool = False,
    allow_menu_return: bool = False,
) -> Tuple[str, bool]:
    """Main curses render and input loop for PRACTICE mode."""
    session = TypingSession(mode_id=initial_mode_id, submode_id=initial_submode_id)
    muted = initial_muted
    sound.set_mute(muted)

    needs_redraw = True
    current_timeout = -1

    cached_lines_key: Tuple[int, int] = (-1, -1)
    cached_lines: List[List[int]] = []

    while True:
        now = time.monotonic()
        if session.tick(now):
            needs_redraw = True

        desired_timeout = 100 if (session.started and not session.finished) else -1
        if desired_timeout != current_timeout:
            stdscr.timeout(desired_timeout)
            current_timeout = desired_timeout

        h, w = stdscr.getmaxyx()

        if h < MIN_TERM_H or w < MIN_TERM_W:
            if needs_redraw:
                _draw_too_small(stdscr, h, w)
                needs_redraw = False
            small_key = stdscr.getch()
            if small_key in (3, ord("Q")):
                return "quit", muted
            if allow_menu_return and small_key == 27:
                return "menu", muted
            if small_key == curses.KEY_RESIZE:
                if hasattr(curses, "update_lines_cols"):
                    curses.update_lines_cols()
                needs_redraw = True
            continue

        if needs_redraw:
            stdscr.erase()
            live_wpm, live_acc = session.live_metrics()
            time_left = int(math.ceil(session.remaining)) if session.remaining > 0 else 0
            active_mode = session.active_mode
            active_submode = session.active_submode
            _draw_header(
                stdscr,
                w,
                session.mode_idx,
                active_mode,
                muted,
                active_submode=active_submode,
            )

            if not session.finished:
                avail_w = _available_width(w)
                cache_key = (session.words_version, avail_w)
                if cache_key != cached_lines_key:
                    cached_lines = build_lines(session.words, avail_w)
                    cached_lines_key = cache_key
                _draw_words(
                    stdscr,
                    session,
                    cached_lines,
                    h,
                    w,
                    avail_w,
                    time_left,
                    live_wpm,
                    live_acc,
                )
            else:
                stats = session.final_stats()
                _draw_result(
                    stdscr,
                    h,
                    w,
                    stats,
                    session.wpm_history,
                    session.raw_history,
                    session.duration,
                    active_mode,
                    active_submode=active_submode,
                )

            _draw_footer(stdscr, w, h, allow_menu_return=allow_menu_return)
            try:
                stdscr.refresh()
            except curses.error:
                pass
            needs_redraw = False

        key = read_key(stdscr)
        if key is None:
            continue

        if key == curses.KEY_RESIZE:
            if hasattr(curses, "update_lines_cols"):
                curses.update_lines_cols()
            try:
                stdscr.bkgd(" ", attr_sub() | curses.A_NORMAL)
            except curses.error:
                pass
            needs_redraw = True
            continue

        if key == 3:
            return "quit", muted

        if key == curses.KEY_BTAB:
            session.cycle_mode()
            needs_redraw = True
            continue

        if key == curses.KEY_LEFT:
            session.step_submode(-1)
            needs_redraw = True
            continue

        if key == curses.KEY_RIGHT:
            session.step_submode(1)
            needs_redraw = True
            continue

        if isinstance(key, str):
            accepted, is_correct = session.type_char(key, now)
            if accepted:
                if is_correct:
                    sound.play_click(key=key)
                else:
                    sound.play_error(key=key)
                needs_redraw = True
            else:
                sound.play_error(key=key)
            continue

        typing_protected = 33 <= key <= 126 and _is_typing_protected(session, chr(key))

        if not typing_protected:
            if key == ord("Q"):
                return "quit", muted

            if key == ord("M"):
                muted = not muted
                sound.set_mute(muted)
                needs_redraw = True
                continue

            if key == ord("C"):
                session.cycle_mode()
                needs_redraw = True
                continue

            if key == ord("S"):
                session.step_submode(1)
                needs_redraw = True
                continue

            if key == ord("1"):
                session.reset(new_mode_idx=0)
                needs_redraw = True
                continue
            if key == ord("2"):
                session.reset(new_mode_idx=1)
                needs_redraw = True
                continue

        if session.finished:
            if allow_menu_return and key == 27:
                return "menu", muted
            if key == ord("m"):
                muted = not muted
                sound.set_mute(muted)
                needs_redraw = True
            elif key == ord("c"):
                session.cycle_mode()
                needs_redraw = True
            elif key == ord("s"):
                session.step_submode(1)
                needs_redraw = True
            elif key in (10, 13, curses.KEY_ENTER, 9, 27, ord("r"), ord("R")):
                session.reset()
                needs_redraw = True
            continue

        if allow_menu_return and key == 27:
            return "menu", muted

        if key in (9, 27):
            session.reset()
            needs_redraw = True
            continue

        if key in (10, 13, curses.KEY_ENTER):
            continue

        if key in _CLEAR_WORD_KEYS:
            sound.play_click(key="ctrl+backspace")
            if session.clear_word():
                needs_redraw = True
            continue

        if key in _BACKSPACE_KEYS:
            sound.play_click(key="backspace")
            if session.backspace():
                needs_redraw = True
            continue

        if key == 32:
            sound.play_click(key=" ")
            if session.advance_word(now):
                needs_redraw = True
            continue

        if 33 <= key <= 126:
            ch = chr(key)
            accepted, is_correct = session.type_char(ch, now)
            if accepted:
                if is_correct:
                    sound.play_click(key=ch)
                else:
                    sound.play_error(key=ch)
                needs_redraw = True
            else:
                sound.play_error(key=ch)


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
        help="Optional sub-mode within the selected mode (e.g. standard, 5k, all, python, swift). Skips main menu.",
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

    # pack create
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
