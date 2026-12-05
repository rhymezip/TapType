"""GTA-style main menu and ultra-minimal PRACTICE-style Dojo (LEARN) TUI."""

from __future__ import annotations

import curses
import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from . import sound
from .dojo import (
    FINGER_LABELS,
    LEFT_ROWS,
    RIGHT_ROWS,
    DojoResult,
    DojoSession,
    key_finger,
    next_run_mode,
    step_stage,
    warmup_phase_for_elapsed,
)
from .progress import ProgressStore, StageRecord
from .theme import (
    attr_accent,
    attr_caret,
    attr_error,
    attr_error_flash,
    attr_finger_block,
    attr_finger_key,
    attr_hand,
    attr_heatmap,
    attr_main_bold,
    attr_sub,
    attr_sub_dim,
)

MIN_TERM_W = 50
MIN_TERM_H = 16
GUIDE_MODES: Tuple[str, ...] = ("masked", "full", "blind")


def _safe_addstr(
    stdscr: Any,
    y: int,
    x: int,
    text: str,
    attr: int,
    *,
    max_h: Optional[int] = None,
    max_w: Optional[int] = None,
) -> None:
    """Safely write text to a curses window, clipping bounds and handling encoding errors."""
    if not text or y < 0 or x < 0:
        return
    if max_h is None or max_w is None:
        try:
            h, w = stdscr.getmaxyx()
        except Exception:
            h, w = 999, 999
        if max_h is None:
            max_h = h
        if max_w is None:
            max_w = w
    if y >= max_h or x >= max_w:
        return
    avail = max_w - x
    if y == max_h - 1:
        avail -= 1
    if avail <= 0:
        return
    clipped = text[:avail]
    try:
        stdscr.addstr(y, x, clipped, attr)
    except UnicodeEncodeError:
        try:
            stdscr.addstr(y, x, clipped.encode("ascii", "replace").decode("ascii"), attr)
        except curses.error:
            pass
    except curses.error:
        pass


def _draw_too_small(stdscr: Any, h: int, w: int) -> None:
    stdscr.erase()
    msg = f"terminal too small — resize to at least {MIN_TERM_W}x{MIN_TERM_H}"
    _safe_addstr(stdscr, h // 2, max(0, (w - len(msg)) // 2), msg, attr_error(), max_h=h, max_w=w)
    quit_msg = "press Q to quit"
    _safe_addstr(
        stdscr,
        h // 2 + 1,
        max(0, (w - len(quit_msg)) // 2),
        quit_msg,
        attr_sub_dim(),
        max_h=h,
        max_w=w,
    )
    try:
        stdscr.refresh()
    except curses.error:
        pass


# --- GTA San Andreas-Style Main Menu ----------------------------------------


def draw_main_menu(
    stdscr: Any,
    h: int,
    w: int,
    selected_idx: int,
    *,
    muted: bool = False,
) -> None:
    """Render the centered GTA-style opening menu with inward-pointing triangles."""
    base_y = max(2, h // 2 - 5)

    logo = "t a p t y p e"
    _safe_addstr(stdscr, base_y, max(0, (w - len(logo)) // 2), logo, attr_accent(), max_h=h, max_w=w)

    sub_y = base_y + 1
    tagline = "terminal typing dojo & speed test"
    if h >= 18 and len(tagline) <= w - 4:
        _safe_addstr(
            stdscr, sub_y, max(0, (w - len(tagline)) // 2), tagline, attr_sub_dim(), max_h=h, max_w=w
        )

    items = (
        ("L E A R N", "LEARN", "zero-latency finger & hand dojo"),
        ("P R A C T I C E", "PRACTICE", "monkeytype-inspired speed test"),
    )
    menu_y = base_y + 3
    for idx, (spaced, plain, desc) in enumerate(items):
        y = menu_y + idx * 2
        if idx == selected_idx:
            inner = f"  {spaced}  "
            left_tri = "▶"
            right_tri = "◀"
            total_w = len(left_tri) + 2 + len(inner) + 2 + len(right_tri)
            x0 = max(1, (w - total_w) // 2)
            _safe_addstr(stdscr, y, x0, left_tri, attr_accent(), max_h=h, max_w=w)
            _safe_addstr(
                stdscr, y, x0 + len(left_tri) + 2, inner, attr_main_bold(), max_h=h, max_w=w
            )
            _safe_addstr(
                stdscr,
                y,
                x0 + len(left_tri) + 2 + len(inner) + 2,
                right_tri,
                attr_accent(),
                max_h=h,
                max_w=w,
            )
            if h >= 18 and menu_y + 4 < h - 3:
                _safe_addstr(
                    stdscr,
                    menu_y + 4,
                    max(0, (w - len(desc)) // 2),
                    desc,
                    attr_sub(),
                    max_h=h,
                    max_w=w,
                )
        else:
            _safe_addstr(
                stdscr, y, max(0, (w - len(plain)) // 2), plain, attr_sub(), max_h=h, max_w=w
            )

    snd = "♪ off" if muted else "♪ on"
    snd_y = min(h - 4, menu_y + 6)
    if snd_y > menu_y + 3:
        _safe_addstr(
            stdscr,
            snd_y,
            max(0, (w - len(snd)) // 2),
            snd,
            attr_sub_dim() if muted else attr_sub(),
            max_h=h,
            max_w=w,
        )

    hint_y = h - 2
    if hint_y > snd_y or hint_y >= 12:
        candidates = (
            "[ ← / → ] select   ·   [ Enter ] start   ·   [ M ] sound   ·   [ Q ] quit",
            "[ ← / → ] select  ·  [ Enter ] start  ·  [ Q ] quit",
            "[←/→] select · [Enter] start · [Q] quit",
        )
        hint = candidates[-1]
        for cand in candidates:
            if len(cand) <= w - 2:
                hint = cand
                break
        _safe_addstr(
            stdscr, hint_y, max(0, (w - len(hint)) // 2), hint, attr_sub_dim(), max_h=h, max_w=w
        )


def read_key(stdscr: Any) -> Union[int, str, None]:
    """Read a key from curses using get_wch (Unicode-safe) with getch fallback.

    Returns:
        - ``None`` on nodelay timeout / no input.
        - ``int`` for ASCII keys (< 128) and curses special ``KEY_*`` constants.
        - ``str`` for non-ASCII single Unicode characters (avoids ``KEY_*`` overlap).
    """
    if hasattr(stdscr, "get_wch"):
        try:
            val = stdscr.get_wch()
        except curses.error:
            return None
        if isinstance(val, int):
            return val
        if isinstance(val, str):
            if len(val) == 1 and ord(val) < 128:
                return ord(val)
            return val
        return None
    key = stdscr.getch()
    return None if key == -1 else int(key)


def run_main_menu(stdscr: Any, *, muted: bool = False) -> Tuple[str, bool]:
    """Run the GTA-style main menu loop. Returns ('learn' | 'practice' | 'quit', muted)."""
    selected_idx = 0
    needs_redraw = True
    stdscr.timeout(-1)

    while True:
        h, w = stdscr.getmaxyx()
        if h < MIN_TERM_H or w < MIN_TERM_W:
            if needs_redraw:
                _draw_too_small(stdscr, h, w)
                needs_redraw = False
            key = stdscr.getch()
            if key in (3, ord("q"), ord("Q"), 27):
                return "quit", muted
            if key == curses.KEY_RESIZE:
                if hasattr(curses, "update_lines_cols"):
                    curses.update_lines_cols()
                needs_redraw = True
            continue

        if needs_redraw:
            stdscr.erase()
            draw_main_menu(stdscr, h, w, selected_idx, muted=muted)
            try:
                stdscr.refresh()
            except curses.error:
                pass
            needs_redraw = False

        key = stdscr.getch()
        if key == curses.KEY_RESIZE:
            if hasattr(curses, "update_lines_cols"):
                curses.update_lines_cols()
            needs_redraw = True
            continue

        if key in (3, 27, ord("q"), ord("Q")):
            return "quit", muted

        if key in (ord("m"), ord("M")):
            muted = not muted
            sound.set_mute(muted)
            needs_redraw = True
            continue

        if key in (curses.KEY_LEFT, curses.KEY_RIGHT, curses.KEY_UP, curses.KEY_DOWN, 9):
            selected_idx = 1 - selected_idx
            sound.play_click(key=" ")
            needs_redraw = True
            continue

        if key in (10, 13, curses.KEY_ENTER, 32):
            sound.play_click(key=" ")
            return ("learn" if selected_idx == 0 else "practice"), muted


# --- Multi-Line PRACTICE-Style Text Rendering --------------------------------


def wrap_dojo_lines(text: str, max_w: int) -> List[Tuple[int, int]]:
    """Wrap `text` at word boundaries into contiguous (start, end) character spans."""
    if not text:
        return [(0, 0)]
    width = max(1, max_w)
    lines: List[Tuple[int, int]] = []
    i = 0
    n = len(text)
    while i < n:
        if n - i <= width:
            lines.append((i, n))
            break
        sp = text.rfind(" ", i, i + width)
        end = (sp + 1) if sp != -1 else (i + width)
        lines.append((i, end))
        i = end
    return lines


def draw_dojo_text(
    stdscr: Any,
    y0: int,
    w: int,
    avail_w: int,
    session: DojoSession,
    *,
    visible_lines: int = 3,
    line_step: int = 2,
    max_h: int = 24,
) -> int:
    """Render airy multi-line PRACTICE-style text with smooth 1-line scrolling.

    Returns the bottom y coordinate rendered.
    """
    lines = wrap_dojo_lines(session.text, avail_w)
    cur_line_idx = len(lines) - 1
    for li, (start, end) in enumerate(lines):
        if start <= session.pos < end:
            cur_line_idx = li
            break

    top = max(0, cur_line_idx - 1)
    if top + visible_lines > len(lines):
        top = max(0, len(lines) - visible_lines)

    start_x = max(2, (w - avail_w) // 2)
    is_flashing = session.error_flash_until > 0.0
    bottom_y = y0

    for offset in range(visible_lines):
        li = top + offset
        if li >= len(lines):
            break
        y = y0 + offset * line_step
        if y >= max_h - 1:
            break
        bottom_y = y
        start, end = lines[li]
        for col, idx in enumerate(range(start, end)):
            ch = session.text[idx]
            if idx == session.pos and not session.finished:
                attr = attr_error_flash() if is_flashing else attr_caret()
            elif idx < session.pos:
                had_err = idx < len(session.history_errors) and session.history_errors[idx]
                attr = attr_error() if had_err else attr_main_bold()
            else:
                attr = attr_sub()
            _safe_addstr(stdscr, y, start_x + col, ch, attr, max_h=max_h, max_w=w)

    return bottom_y


# --- Borderless Split Keyboard & Single-Line Finger Label --------------------


def _split_layout_metrics(w: int) -> Tuple[int, int, bool]:
    """Return (hand_width, gap, use_stagger) for the borderless split keyboard."""
    if w >= 58:
        return 21, 6, True
    return 19, 4, False


def _draw_key_panel(
    stdscr: Any,
    y0: int,
    x0: int,
    rows: Sequence[Sequence[str]],
    *,
    use_stagger: bool,
    active_key: Optional[str],
    flash_key: Optional[str],
    focus_keys: frozenset[str],
    mask_inactive: bool,
    heatmap: Optional[Dict[str, str]],
    max_h: int,
    max_w: int,
) -> None:
    """Render a 3-row borderless hand grid."""
    for r_idx, row in enumerate(rows):
        y = y0 + r_idx
        stagger = r_idx if use_stagger else 0
        kx = x0 + stagger
        for ch in row:
            if heatmap is not None:
                label = f" {ch} "
                level = heatmap.get(ch)
                attr = attr_heatmap(level, reverse=True) if level is not None else attr_sub_dim()
            else:
                finger = key_finger(ch) or "L_INDEX"
                if flash_key is not None and ch == flash_key:
                    label = f" {ch} "
                    attr = attr_error_flash()
                elif active_key is not None and ch == active_key:
                    label = f" {ch} "
                    attr = attr_finger_key(finger, active=True)
                elif mask_inactive and ch not in focus_keys:
                    label = " · "
                    attr = attr_sub_dim()
                else:
                    label = f" {ch} "
                    attr = attr_sub()
            _safe_addstr(stdscr, y, kx, label, attr, max_h=max_h, max_w=max_w)
            kx += 4


def draw_split_keyboard(
    stdscr: Any,
    y0: int,
    w: int,
    *,
    active_key: Optional[str] = None,
    flash_key: Optional[str] = None,
    focus_keys: Sequence[str] = (),
    mask_inactive: bool = True,
    heatmap: Optional[Dict[str, str]] = None,
    max_h: int = 24,
) -> Tuple[int, int, int]:
    """Render borderless LEFT and RIGHT hand grids. Returns (left_x0, right_x0, hand_w)."""
    hand_w, gap, use_stagger = _split_layout_metrics(w)
    total_w = hand_w * 2 + gap
    left_x0 = max(1, (w - total_w) // 2)
    right_x0 = left_x0 + hand_w + gap
    focus_set = frozenset(k.lower() for k in focus_keys)

    _draw_key_panel(
        stdscr,
        y0,
        left_x0,
        LEFT_ROWS,
        use_stagger=use_stagger,
        active_key=active_key,
        flash_key=flash_key,
        focus_keys=focus_set,
        mask_inactive=mask_inactive,
        heatmap=heatmap,
        max_h=max_h,
        max_w=w,
    )
    _draw_key_panel(
        stdscr,
        y0,
        right_x0,
        RIGHT_ROWS,
        use_stagger=use_stagger,
        active_key=active_key,
        flash_key=flash_key,
        focus_keys=focus_set,
        mask_inactive=mask_inactive,
        heatmap=heatmap,
        max_h=max_h,
        max_w=w,
    )
    return left_x0, right_x0, hand_w


def draw_finger_label(
    stdscr: Any,
    y: int,
    w: int,
    session: DojoSession,
    *,
    max_h: int = 24,
) -> None:
    """Render a single clean lowercase finger name centered below the keyboard."""
    active_f = session.current_finger
    if active_f is None:
        return
    label = "space" if active_f == "THUMB" else FINGER_LABELS.get(active_f, "")
    if not label:
        return
    attr = attr_error() if session.error_flash_until > 0.0 else attr_finger_block(active_f, active=True)
    _safe_addstr(stdscr, y, max(1, (w - len(label)) // 2), label, attr, max_h=max_h, max_w=w)


# --- Quiet Live Status Line, Header & Heatmap Result Screen ------------------


def draw_telemetry(
    stdscr: Any,
    y: int,
    w: int,
    session: DojoSession,
    *,
    max_h: int,
) -> None:
    """Render a single quiet status line (no jumping WPM or jitter)."""
    acc, _, _, _, _, _ = session.live_metrics()
    acc_str = f"{acc:.0f}% acc"

    if session.run_mode == "endless":
        elapsed_s = max(0, int(session.elapsed))
        t_str = f"{elapsed_s // 60}:{elapsed_s % 60:02d}"
        wide = f"∞  ·  {session.pos} chars  ·  {t_str}  ·  {acc_str}"
        compact = f"∞ · {session.pos}ch · {t_str} · {acc_str}"
        txt = wide if len(wide) <= w - 4 else compact
    elif session.run_mode == "timed":
        sec_left = max(0, int(math.ceil(session.remaining)))
        if session.stage.is_warmup:
            phase_idx, _ = warmup_phase_for_elapsed(session.elapsed)
            wide = f"phase {phase_idx + 1}/4  ·  {sec_left}s  ·  {acc_str}"
            compact = f"phase {phase_idx + 1}/4 · {sec_left}s · {acc_str}"
            txt = wide if len(wide) <= w - 4 else compact
        else:
            txt = f"{sec_left}s  ·  {acc_str}"
    else:
        pct = int(round(session.progress_ratio * 100))
        txt = f"{pct}%  ·  {acc_str}"

    _safe_addstr(stdscr, y, max(1, (w - len(txt)) // 2), txt, attr_sub(), max_h=max_h, max_w=w)


def _draw_dojo_header(
    stdscr: Any,
    h: int,
    w: int,
    session: DojoSession,
    record: StageRecord,
    muted: bool,
    *,
    guide_mode: str = "masked",
) -> int:
    y_start = 1 if h >= 20 else 0
    title = f"▶  {session.stage.title}  ◀"
    _safe_addstr(
        stdscr, y_start, max(1, (w - len(title)) // 2), title, attr_accent(), max_h=h, max_w=w
    )

    stars_str = "★" * record.best_stars + "☆" * (3 - record.best_stars)
    snd = "♪ off" if muted else "♪ on"
    mode_lbl = session.run_mode or "drill"
    sub_line = f"guide: {guide_mode}  ·  mode: {mode_lbl}  ·  {stars_str}  ·  {snd}"
    if len(sub_line) > w - 4:
        sub_line = f"{guide_mode} · {mode_lbl} · {stars_str} · {snd}"
    _safe_addstr(
        stdscr,
        y_start + 1,
        max(1, (w - len(sub_line)) // 2),
        sub_line,
        attr_sub_dim(),
        max_h=h,
        max_w=w,
    )

    if h >= 20:
        line = "─" * max(0, min(w - 8, 56))
        _safe_addstr(
            stdscr,
            y_start + 2,
            max(0, (w - len(line)) // 2),
            line,
            attr_sub_dim() | curses.A_DIM,
            max_h=h,
            max_w=w,
        )
        return y_start + 3
    return y_start + 2


def draw_dojo_live(
    stdscr: Any,
    h: int,
    w: int,
    session: DojoSession,
    record: StageRecord,
    *,
    guide_mode: str = "masked",
    muted: bool = False,
) -> None:
    """Render the airy, borderless PRACTICE-style Dojo screen."""
    header_bottom = _draw_dojo_header(stdscr, h, w, session, record, muted, guide_mode=guide_mode)

    avail_w = min(64, max(32, w - 12))
    avail_w = min(avail_w, max(1, w - 4))
    visible_lines = 3 if h >= 20 else 2
    line_step = 2 if h >= 22 else 1
    text_h = 1 + (visible_lines - 1) * line_step

    y_footer = h - 2 if h >= 20 else h - 1
    y_tel = y_footer - 2

    if guide_mode == "blind":
        area_top = header_bottom + 1
        area_bot = y_tel - 1
        y_text = max(area_top, area_top + (area_bot - area_top - text_h) // 2)
        draw_dojo_text(
            stdscr,
            y_text,
            w,
            avail_w,
            session,
            visible_lines=visible_lines,
            line_step=line_step,
            max_h=h,
        )
    else:
        # Stack: text_h + 2 blank + 3 keyboard + 1 blank + 1 finger label = text_h + 7
        stack_h = text_h + 7
        area_top = header_bottom + 1
        area_bot = y_tel - 1
        extra = max(0, (area_bot - area_top - stack_h) // 2)
        y_text = area_top + extra
        text_bottom = draw_dojo_text(
            stdscr,
            y_text,
            w,
            avail_w,
            session,
            visible_lines=visible_lines,
            line_step=line_step,
            max_h=h,
        )

        y_kb = text_bottom + (2 if h >= 18 else 1)
        flash_key = session.last_error_key if session.error_flash_until > 0.0 else None
        if y_kb + 2 < y_tel:
            draw_split_keyboard(
                stdscr,
                y_kb,
                w,
                active_key=session.current_char,
                flash_key=flash_key,
                focus_keys=session.active_focus_keys,
                mask_inactive=(guide_mode == "masked"),
                heatmap=None,
                max_h=h,
            )

        y_finger = y_kb + 4
        if y_finger < y_tel:
            draw_finger_label(stdscr, y_finger, w, session, max_h=h)

    draw_telemetry(stdscr, y_tel, w, session, max_h=h)

    if session.run_mode == "endless" and session.started:
        footer_candidates: Tuple[str, ...] = (
            "[←/→] drill  ·  [G] guide  ·  [T] mode  ·  [Enter] finish  ·  [Esc] menu",
            "[←/→] drill · [G] guide · [T] mode · [Enter] finish · [Esc] menu",
            "[←/→] drill · [G] guide · [Enter] finish · [Esc] menu",
        )
    else:
        footer_candidates = (
            "[←/→] drill  ·  [G] guide  ·  [T] mode  ·  [Tab] restart  ·  [M] sound  ·  [Esc] menu",
            "[←/→] drill · [G] guide · [T] mode · [Tab] restart · [Esc] menu",
            "[←/→] drill · [G] guide · [Tab] · [Esc] menu",
        )
    footer = footer_candidates[-1]
    for cand in footer_candidates:
        if len(cand) <= w - 2:
            footer = cand
            break
    _safe_addstr(
        stdscr, y_footer, max(0, (w - len(footer)) // 2), footer, attr_sub_dim(), max_h=h, max_w=w
    )


def draw_dojo_result(
    stdscr: Any,
    h: int,
    w: int,
    result: DojoResult,
    *,
    is_new_best: bool = False,
    max_h: Optional[int] = None,
) -> None:
    """Render post-drill results, star rating, L/R hand balance, and borderless heatmap."""
    mh = h if max_h is None else max_h
    stars = "★" * result.stars + "☆" * (3 - result.stars)
    badge = "  NEW BEST" if is_new_best else ""
    header = f"{result.stage_title}   {stars}{badge}"
    _safe_addstr(
        stdscr, 1, max(1, (w - len(header)) // 2), header, attr_accent(), max_h=mh, max_w=w
    )

    if h >= 18:
        line1 = (
            f"acc {result.accuracy:.1f}%   ·   wpm {result.wpm}   ·   "
            f"lat {result.avg_latency_ms:.0f}ms ±{result.cadence_jitter_ms:.0f}"
        )
        _safe_addstr(
            stdscr, 3, max(1, (w - len(line1)) // 2), line1, attr_main_bold(), max_h=mh, max_w=w
        )

        bar_w = 10
        left_blocks = max(0, min(bar_w, round(result.left_pct / 100.0 * bar_w)))
        right_blocks = bar_w - left_blocks
        l_txt = f"L {result.left_pct:.0f}% "
        r_txt = f" {result.right_pct:.0f}% R"
        bx = max(1, (w - (len(l_txt) + bar_w + len(r_txt))) // 2)
        _safe_addstr(stdscr, 4, bx, l_txt, attr_hand("left"), max_h=mh, max_w=w)
        bx += len(l_txt)
        _safe_addstr(stdscr, 4, bx, "█" * left_blocks, attr_hand("left"), max_h=mh, max_w=w)
        bx += left_blocks
        _safe_addstr(stdscr, 4, bx, "█" * right_blocks, attr_hand("right"), max_h=mh, max_w=w)
        bx += right_blocks
        _safe_addstr(stdscr, 4, bx, r_txt, attr_hand("right"), max_h=mh, max_w=w)
        y_kb = 7
    else:
        line1 = (
            f"acc {result.accuracy:.1f}% · wpm {result.wpm} · "
            f"{result.avg_latency_ms:.0f}ms · L{result.left_pct:.0f}/R{result.right_pct:.0f}%"
        )
        _safe_addstr(
            stdscr, 3, max(1, (w - len(line1)) // 2), line1, attr_main_bold(), max_h=mh, max_w=w
        )
        y_kb = 6

    draw_split_keyboard(
        stdscr,
        y_kb,
        w,
        heatmap=result.heatmap,
        max_h=mh,
    )

    y_leg = y_kb + 5
    if y_leg < mh - 2:
        legend_items: List[Tuple[str, int]] = [
            ("■", attr_heatmap("good", reverse=False)),
            (" fast  ", attr_sub()),
            ("■", attr_heatmap("slow", reverse=False)),
            (" slow  ", attr_sub()),
            ("■", attr_heatmap("bad", reverse=False)),
            (" error  ", attr_sub()),
            ("■", attr_sub_dim()),
            (" idle", attr_sub_dim()),
        ]
        leg_w = sum(len(t) for t, _ in legend_items)
        lx = max(1, (w - leg_w) // 2)
        for txt, attr in legend_items:
            _safe_addstr(stdscr, y_leg, lx, txt, attr, max_h=mh, max_w=w)
            lx += len(txt)

    footer_candidates = (
        "Enter / Tab  retry   ·   ← / →  stage   ·   M  sound   ·   Esc  menu   ·   Q  quit",
        "Enter/Tab retry · ←/→ stage · Esc menu · Q quit",
        "Tab retry · ←/→ stage · Esc menu · Q quit",
    )
    footer = footer_candidates[-1]
    for cand in footer_candidates:
        if len(cand) <= w - 2:
            footer = cand
            break
    y_foot = mh - 2 if mh >= 18 else mh - 1
    _safe_addstr(
        stdscr,
        y_foot,
        max(0, (w - len(footer)) // 2),
        footer,
        attr_sub_dim(),
        max_h=mh,
        max_w=w,
    )


# --- Dojo Interactive Event Loop ---------------------------------------------


def run_dojo_loop(
    stdscr: Any,
    *,
    initial_stage_id: str = "00",
    progress: Optional[ProgressStore] = None,
    muted: bool = False,
) -> Tuple[str, bool, str]:
    """Run the interactive Dojo (LEARN) event loop.

    Returns ('menu' | 'quit', muted, last_stage_id).
    """
    store = progress if progress is not None else ProgressStore()
    session = DojoSession(stage_id=initial_stage_id)
    sound.set_mute(muted)

    guide_mode = "masked"
    needs_redraw = True
    current_timeout = -2
    last_result: Optional[Tuple[DojoResult, StageRecord, bool]] = None

    while True:
        now = time.monotonic()
        if session.tick(now):
            if session.finished and last_result is None:
                res = session.final_result()
                rec, is_best = store.record_result(res)
                last_result = (res, rec, is_best)
            needs_redraw = True

        if session.error_flash_until > 0.0:
            desired_timeout = 50
        elif session.started and not session.finished:
            desired_timeout = 100
        else:
            desired_timeout = -1

        if desired_timeout != current_timeout:
            stdscr.timeout(desired_timeout)
            current_timeout = desired_timeout

        h, w = stdscr.getmaxyx()
        if h < MIN_TERM_H or w < MIN_TERM_W:
            if needs_redraw:
                _draw_too_small(stdscr, h, w)
                needs_redraw = False
            key = stdscr.getch()
            if key in (3, ord("q"), ord("Q")):
                return "quit", muted, session.stage.id
            if key == 27:
                return "menu", muted, session.stage.id
            if key == curses.KEY_RESIZE:
                if hasattr(curses, "update_lines_cols"):
                    curses.update_lines_cols()
                needs_redraw = True
            continue

        if needs_redraw:
            stdscr.erase()
            if session.finished and last_result is not None:
                res, _, is_best = last_result
                draw_dojo_result(stdscr, h, w, res, is_new_best=is_best)
            else:
                rec = store.get(session.stage.id)
                draw_dojo_live(stdscr, h, w, session, rec, guide_mode=guide_mode, muted=muted)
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
            needs_redraw = True
            continue

        if key in (3, ord("Q")):
            return "quit", muted, session.stage.id

        if key == 27:
            return "menu", muted, session.stage.id

        if key == ord("M"):
            muted = not muted
            sound.set_mute(muted)
            needs_redraw = True
            continue

        if key == ord("G"):
            guide_mode = GUIDE_MODES[(GUIDE_MODES.index(guide_mode) + 1) % len(GUIDE_MODES)]
            sound.play_click(key=" ")
            needs_redraw = True
            continue

        if key == ord("T"):
            nxt_mode = next_run_mode(session.stage, session.run_mode or "drill")
            session.reset(run_mode=nxt_mode)
            last_result = None
            sound.play_click(key=" ")
            needs_redraw = True
            continue

        if key == curses.KEY_LEFT:
            nxt = step_stage(session.stage.id, -1)
            session.reset(nxt.id)
            last_result = None
            sound.play_click(key=" ")
            needs_redraw = True
            continue

        if key == curses.KEY_RIGHT:
            nxt = step_stage(session.stage.id, 1)
            session.reset(nxt.id)
            last_result = None
            sound.play_click(key=" ")
            needs_redraw = True
            continue

        if key == 9:  # Tab -> restart
            session.reset()
            last_result = None
            needs_redraw = True
            continue

        if key in (10, 13, curses.KEY_ENTER):
            if session.finished:
                session.reset()
                last_result = None
                needs_redraw = True
            elif session.run_mode == "endless" and session.started:
                if session.finish_now(time.monotonic()) and last_result is None:
                    res = session.final_result()
                    rec, is_best = store.record_result(res)
                    last_result = (res, rec, is_best)
                needs_redraw = True
            elif not session.started:
                session.start(time.monotonic())
                needs_redraw = True
            continue

        if session.finished:
            if key in (ord("r"), ord("R")):
                session.reset()
                last_result = None
                needs_redraw = True
            elif key == ord("m"):
                muted = not muted
                sound.set_mute(muted)
                needs_redraw = True
            elif key == ord("q"):
                return "quit", muted, session.stage.id
            continue

        if isinstance(key, str) or (isinstance(key, int) and 32 <= key <= 126):
            ch = key if isinstance(key, str) else chr(key)
            accepted, is_correct = session.type_char(ch, time.monotonic())
            if accepted:
                if is_correct:
                    sound.play_click(key=ch)
                else:
                    sound.play_error(key=ch)
                if session.finished and last_result is None:
                    res = session.final_result()
                    rec, is_best = store.record_result(res)
                    last_result = (res, rec, is_best)
                needs_redraw = True
