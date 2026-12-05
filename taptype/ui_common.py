"""Shared curses TUI utilities for taptype screens."""

from __future__ import annotations

import curses
from typing import Any, Optional, Union

from .theme import attr_error, attr_sub, attr_sub_dim

MIN_TERM_W = 50
MIN_TERM_H = 16


def safe_addstr(
    stdscr: Any,
    y: int,
    x: int,
    text: str,
    attr: int = 0,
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


def safe_refresh(stdscr: Any) -> None:
    """Refresh a curses window, ignoring transient curses errors."""
    try:
        stdscr.refresh()
    except curses.error:
        pass


def handle_resize(stdscr: Any = None, *, reset_bkgd: bool = False) -> None:
    """Synchronize curses dimensions on terminal resize."""
    if hasattr(curses, "update_lines_cols"):
        curses.update_lines_cols()
    if reset_bkgd and stdscr is not None:
        try:
            stdscr.bkgd(" ", attr_sub() | curses.A_NORMAL)
        except curses.error:
            pass


def draw_too_small(stdscr: Any, h: int, w: int) -> None:
    """Display a resize prompt when the terminal is below minimum dimensions."""
    stdscr.erase()
    msg = f"terminal too small — resize to at least {MIN_TERM_W}x{MIN_TERM_H}"
    safe_addstr(stdscr, h // 2, max(0, (w - len(msg)) // 2), msg, attr_error(), max_h=h, max_w=w)
    quit_msg = "press Q to quit"
    safe_addstr(
        stdscr,
        h // 2 + 1,
        max(0, (w - len(quit_msg)) // 2),
        quit_msg,
        attr_sub_dim(),
        max_h=h,
        max_w=w,
    )
    safe_refresh(stdscr)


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
