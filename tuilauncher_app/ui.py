"""Cell-buffer terminal renderer with truecolor ANSI output."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from .art import PixelCanvas

RGB = tuple[int, int, int]

# UI theme (dark retro / neko-inspired)
BG       = (18, 16, 26)      # #12101a
PANEL    = (27, 24, 40)      # #1b1828
PANEL_HI = (35, 31, 54)      # #231f36
BORDER   = (62, 55, 92)      # #3e375c
TEXT     = (235, 232, 245)
MUTED    = (139, 132, 163)
ACCENT   = (255, 205, 117)   # gold (selection)
CYAN     = (124, 231, 255)
PINK     = (255, 107, 157)
GREEN    = (167, 240, 112)
STEAM    = (102, 192, 244)
DANGER   = (228, 59, 68)

HALF = "▀"


@dataclass
class Cell:
    ch: str = " "
    fg: RGB = TEXT
    bg: RGB = BG
    bold: bool = False


class Screen:
    def __init__(self, w: int, h: int, bg: RGB = BG):
        self.w, self.h = w, h
        self.bg = bg
        self.cells = [[Cell(bg=bg) for _ in range(w)] for _ in range(h)]

    def clear(self) -> None:
        for row in self.cells:
            for cell in row:
                cell.ch, cell.fg, cell.bg, cell.bold = " ", TEXT, self.bg, False

    def put(self, x: int, y: int, ch: str, fg: RGB = TEXT,
            bg: RGB | None = None, bold: bool = False) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            c = self.cells[y][x]
            c.ch = ch
            c.fg = fg
            if bg is not None:
                c.bg = bg
            c.bold = bold

    def text(self, x: int, y: int, s: str, fg: RGB = TEXT,
             bg: RGB | None = None, bold: bool = False) -> None:
        for i, ch in enumerate(s):
            self.put(x + i, y, ch, fg, bg, bold)

    def fill(self, x: int, y: int, w: int, h: int, bg: RGB) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.put(xx, yy, " ", TEXT, bg)

    def box(self, x: int, y: int, w: int, h: int, fg: RGB = BORDER,
            bg: RGB = PANEL, double: bool = False,
            title: str | None = None) -> None:
        tl, tr, bl, br = ("╔", "╗", "╚", "╝") if double else ("╭", "╮", "╰", "╯")
        hz, vt = ("═", "║") if double else ("─", "│")
        self.fill(x, y, w, h, bg)
        for xx in range(x + 1, x + w - 1):
            self.put(xx, y, hz, fg, bg)
            self.put(xx, y + h - 1, hz, fg, bg)
        for yy in range(y + 1, y + h - 1):
            self.put(x, yy, vt, fg, bg)
            self.put(x + w - 1, yy, vt, fg, bg)
        for px, py, ch in ((x, y, tl), (x + w - 1, y, tr),
                           (x, y + h - 1, bl), (x + w - 1, y + h - 1, br)):
            self.put(px, py, ch, fg, bg)
        if title:
            label = f" {title} "
            self.text(x + 2, y, label[:max(0, w - 4)], fg, bg, True)

    def art(self, x: int, y: int, canvas: PixelCanvas,
            bg: RGB | None = None) -> None:
        """Render a pixel canvas with upper-half blocks: 1 cell = 2 px tall."""
        fill_bg = bg or PANEL
        for ry in range(0, canvas.h, 2):
            top = canvas.d[ry]
            bot = canvas.d[ry + 1] if ry + 1 < canvas.h else [fill_bg] * canvas.w
            for rx in range(canvas.w):
                self.put(x + rx, y + ry // 2, HALF, top[rx], bot[rx])

    def to_ansi(self, home: bool = True) -> str:
        out = ["\x1b[H" if home else ""]
        last_fg = last_bg = None
        last_bold = False
        for row in self.cells:
            for c in row:
                if c.fg != last_fg or c.bg != last_bg or c.bold != last_bold:
                    out.append(
                        f"\x1b[0m"
                        f"\x1b[38;2;{c.fg[0]};{c.fg[1]};{c.fg[2]}m"
                        f"\x1b[48;2;{c.bg[0]};{c.bg[1]};{c.bg[2]}m"
                        + ("\x1b[1m" if c.bold else "")
                    )
                    last_fg, last_bg, last_bold = c.fg, c.bg, c.bold
                out.append(c.ch)
            out.append("\x1b[0m")
            last_fg = last_bg = None
            last_bold = False
            if row is not self.cells[-1]:
                out.append("\r\n")
        return "".join(out)


def char_width(ch: str) -> int:
    if not ch:
        return 0
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def text_width(s: str) -> int:
    return sum(char_width(ch) for ch in s)


def truncate(s: str, width: int) -> str:
    """Truncate to display columns (CJK/wide aware). No padding."""
    if width <= 0:
        return ""
    out, used = [], 0
    for ch in s:
        w = char_width(ch)
        if used + w > width:
            break
        out.append(ch)
        used += w
    return "".join(out)


def scroll_text(s: str, width: int, cursor: int | None = None) -> str:
    """Return a visible window of s that keeps cursor in view (display-width aware)."""
    if width <= 0:
        return ""
    chars = list(s)
    if cursor is None:
        cursor = len(chars)
    cursor = max(0, min(cursor, len(chars)))

    # Build prefix widths
    widths = [char_width(ch) for ch in chars]
    cum = [0]
    for w in widths:
        cum.append(cum[-1] + w)
    total = cum[-1]
    if total <= width:
        return s

    # Ensure cursor visible: show window ending at cursor when cursor near end,
    # otherwise start so cursor is at right edge.
    target = cum[cursor]
    # prefer showing tail when editing at end
    if cursor == len(chars):
        start = len(chars)
        used = 0
        while start > 0 and used + widths[start - 1] <= width:
            start -= 1
            used += widths[start]
        return "".join(chars[start:])

    # general case
    left = 0
    # move left until cursor fits
    while left < cursor and (target - cum[left]) > width:
        left += 1
    # extend right while fits
    right = left
    used = 0
    while right < len(chars) and used + widths[right] <= width:
        used += widths[right]
        right += 1
    # ensure cursor included
    if cursor > right:
        right = cursor
        left = cursor
        used = 0
        while left > 0 and used + widths[left - 1] <= width:
            left -= 1
            used += widths[left - 1]
    return "".join(chars[left:right])


def pad(s: str, width: int) -> str:
    return truncate(s, width)


def wrap(s: str, width: int, max_lines: int = 99) -> list[str]:
    lines: list[str] = []
    for para in s.splitlines() or [""]:
        words = para.split()
        cur = ""
        for word in words:
            cand = (cur + " " + word).strip()
            if len(cand) <= width:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = word[:width]
                while len(cur) > width:
                    lines.append(cur[:width])
                    cur = cur[width:]
        lines.append(cur)
    return lines[:max_lines]


def fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds <= 0:
        return "0m"
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m" if h else f"{m}m"
