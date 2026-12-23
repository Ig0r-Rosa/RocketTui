"""RocketTui — interactive pixel-art TUI game launcher."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import signal
import sys
import termios
import tty
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__, runner
from .art import ART_H, ART_W, BUILTIN_NAMES, PixelCanvas, get_canvas, random_cover_name
from .config import load_config, save_config
from .ui import (
    ACCENT, BG, BORDER, CYAN, DANGER, GREEN, MUTED, PANEL, PANEL_HI,
    PINK, STEAM, TEXT, Screen, fmt_duration, pad, truncate, wrap,
)

CARD_W, CARD_H, GAP = 32, 13, 2
ART_ROWS = ART_H // 2
SIDEBAR_W = 34
CONTENT_TOP = 5

SORTS = ("favoritos", "nome", "recentes", "tempo")
FIELDS = ("name", "appid", "path", "command", "gamescope", "art", "genre", "description", "favorite", "detach")


@dataclass
class App:
    cfg_path: Path
    cfg: dict
    games: list[dict] = field(default_factory=list)
    selected: int = 0
    scroll: int = 0
    search: str = ""
    search_active: bool = False
    sort_idx: int = 0
    sidebar: bool = True
    help_open: bool = False
    modal: dict | None = None
    confirm_delete: bool = False
    status: str = ""
    status_error: bool = False
    cache: dict[str, PixelCanvas] = field(default_factory=dict)
    running: bool = True
    resized: bool = False

    def __post_init__(self) -> None:
        self.refresh()

    def canvas(self, art: str | None, w: int = ART_W, h: int = ART_H) -> PixelCanvas:
        key = art or "builtin:arcade"
        cache_key = (key, w, h)
        if cache_key not in self.cache:
            try:
                self.cache[cache_key] = get_canvas(key, w, h)
            except (OSError, ValueError):
                self.cache[cache_key] = get_canvas("builtin:arcade", w, h)
        return self.cache[cache_key]

    def playtime(self, game: dict) -> dict:
        return runner.load_playtime().get(game.get("id", ""), {})

    def refresh(self) -> None:
        q = self.search.strip().lower()
        games = [g for g in self.cfg.get("games", [])
                 if not q or any(q in str(g.get(k, "")).lower()
                                 for k in ("name", "genre", "source", "description"))]
        pt = runner.load_playtime()
        sort = SORTS[self.sort_idx]
        if sort == "favoritos":
            games.sort(key=lambda g: (not g.get("favorite"),
                                      str(g.get("name", "")).lower()))
        elif sort == "nome":
            games.sort(key=lambda g: str(g.get("name", "")).lower())
        elif sort == "recentes":
            games.sort(key=lambda g: pt.get(g.get("id", ""), {}).get("last") or "",
                       reverse=True)
        elif sort == "tempo":
            games.sort(key=lambda g: pt.get(g.get("id", ""), {}).get("total", 0),
                       reverse=True)
        old_id = self.games[self.selected].get("id") if self.games and self.selected < len(self.games) else None
        self.games = games
        if old_id:
            for i, g in enumerate(games):
                if g.get("id") == old_id:
                    self.selected = i
                    break
        self.selected = max(0, min(self.selected, max(0, len(games) - 1)))

    def current(self) -> dict | None:
        return self.games[self.selected] if self.games else None

    def set_status(self, msg: str, error: bool = False) -> None:
        self.status, self.status_error = msg, error

    def save(self) -> None:
        save_config(self.cfg_path, self.cfg)


def layout(w: int, h: int, app: App) -> dict:
    show_side = app.sidebar and w >= 132
    side_x = w - SIDEBAR_W - 2 if show_side else None
    grid_w = (side_x - 4) if show_side else (w - 4)
    cols = max(1, (grid_w + GAP) // (CARD_W + GAP))
    grid_x = 2 + max(0, (grid_w - (cols * CARD_W + (cols - 1) * GAP)) // 2)
    content_bottom = h - 3 if show_side else h - 6
    rows = max(1, (content_bottom - CONTENT_TOP + GAP) // (CARD_H + GAP))
    return {
        "sidebar": show_side, "side_x": side_x, "cols": cols,
        "grid_x": grid_x, "rows": rows, "content_bottom": content_bottom,
    }


def render_frame(app: App, w: int, h: int) -> Screen:
    s = Screen(w, h, BG)
    L = layout(w, h, app)
    draw_header(s, app, w)
    draw_grid(s, app, L)
    if L["sidebar"]:
        draw_sidebar(s, app, L["side_x"], h - 3)
    else:
        draw_strip(s, app, h - 5, w)
    draw_footer(s, app, h, w)
    if app.modal is not None:
        draw_modal(s, app, w, h)
    elif app.confirm_delete:
        draw_confirm(s, app, w, h)
    elif app.help_open:
        draw_help(s, w, h)
    return s


def draw_header(s: Screen, app: App, w: int) -> None:
    s.art(2, 0, app.canvas("builtin:rocket", 8, 8), bg=BG)
    s.text(12, 1, "ROCKETTUI", ACCENT, BG, True)
    n_games = len(app.cfg.get("games", []))
    n_fav = sum(1 for g in app.cfg.get("games", []) if g.get("favorite"))
    info = f"{n_games} jogos · {n_fav} favoritos · {dt.datetime.now():%H:%M}"
    s.text(max(12, w - len(info) - 2), 2, info, MUTED, BG)
    for x in range(w):
        s.put(x, 4, "─", BORDER, BG)
    s.put(0, 4, "╞", ACCENT, BG)
    s.put(w - 1, 4, "╡", ACCENT, BG)


def draw_grid(s: Screen, app: App, L: dict) -> None:
    cols, rows = L["cols"], L["rows"]
    games = app.games
    if not games:
        s.text(4, CONTENT_TOP + 2, "Nenhum jogo encontrado.", MUTED, BG)
        s.text(4, CONTENT_TOP + 4, "Pressione 'a' para adicionar ou 'c' para limpar o filtro.", MUTED, BG)
        return

    n_rows = (len(games) + cols - 1) // cols
    app.scroll = max(0, min(app.scroll, max(0, n_rows - rows)))
    sel_row = app.selected // cols
    if sel_row < app.scroll:
        app.scroll = sel_row
    elif sel_row >= app.scroll + rows:
        app.scroll = sel_row - rows + 1

    pt = runner.load_playtime()
    for idx in range(app.scroll * cols, min(len(games), (app.scroll + rows) * cols)):
        row, col = divmod(idx - app.scroll * cols, cols)
        x = L["grid_x"] + col * (CARD_W + GAP)
        y = CONTENT_TOP + row * (CARD_H + GAP)
        g = games[idx]
        sel = idx == app.selected
        fg = ACCENT if sel else BORDER
        bg = PANEL_HI if sel else PANEL
        s.box(x, y, CARD_W, CARD_H, fg, bg, double=sel)
        s.art(x + 2, y + 1, app.canvas(g.get("art")), bg=bg)
        for xx in range(x + 1, x + CARD_W - 1):
            s.put(xx, y + 9, "─", BORDER if not sel else ACCENT, bg)
        name = ("▶ " if sel else "  ") + str(g.get("name", "?"))
        s.text(x + 2, y + 10, truncate(name, CARD_W - 4),
               ACCENT if sel else TEXT, bg, True)
        source = str(g.get("source", "cmd")).upper()
        badge = "[STEAM]" if source == "STEAM" or g.get("appid") else "[CMD]"
        badge_fg = STEAM if badge == "[STEAM]" else GREEN
        s.text(x + 2, y + 11, badge, badge_fg, bg, True)
        genre = truncate(str(g.get("genre", "")), CARD_W - 18)
        s.text(x + 11, y + 11, genre, MUTED, bg)
        stat = pt.get(g.get("id", ""), {})
        dur = fmt_duration(stat.get("total", 0))
        s.text(x + CARD_W - len(dur) - 2, y + 11, dur, MUTED, bg)
        if g.get("favorite"):
            s.put(x + CARD_W - 3, y + 10, "♥", PINK, bg, True)




def draw_sidebar(s: Screen, app: App, x: int, bottom: int) -> None:
    h = bottom - CONTENT_TOP
    s.box(x, CONTENT_TOP, SIDEBAR_W, h, BORDER, PANEL, title="DETALHES")
    g = app.current()
    if not g:
        s.text(x + 2, CONTENT_TOP + 2, "Selecione um jogo", MUTED, PANEL)
        return
    ax = x + (SIDEBAR_W - ART_W) // 2
    s.art(ax, CONTENT_TOP + 2, app.canvas(g.get("art")), bg=PANEL)
    y = CONTENT_TOP + 11
    for line in wrap(str(g.get("name", "")), SIDEBAR_W - 4, 2):
        s.text(x + 2, y, line, ACCENT, PANEL, True)
        y += 1
    src = "STEAM" if g.get("source") == "steam" or g.get("appid") else "COMANDO"
    s.text(x + 2, y, truncate(f"{src} · {g.get('genre', '')}", SIDEBAR_W - 4), MUTED, PANEL)
    y += 2
    if y < bottom - 1:
        s.text(x + 2, y, "COMANDO", CYAN, PANEL, True)
        y += 1
        cmd, _ = safe_build(g)
        for line in wrap(cmd, SIDEBAR_W - 4, 2):
            s.text(x + 2, y, line, TEXT, PANEL)
            y += 1
    y += 1
    if y < bottom - 2:
        s.text(x + 2, y, "DESCRIÇÃO", CYAN, PANEL, True)
        y += 1
        for line in wrap(str(g.get("description", "")), SIDEBAR_W - 4, 3):
            s.text(x + 2, y, line, MUTED, PANEL)
            y += 1
    stat = app.playtime(g)
    info_y = bottom - 4
    s.text(x + 2, info_y, "─" * (SIDEBAR_W - 4), BORDER, PANEL)
    s.text(x + 2, info_y + 1,
           f"Sessões: {stat.get('sessions', 0)}",
           MUTED, PANEL)
    s.text(x + 2, info_y + 2,
           f"Última sessão: {(stat.get('last') or '—')[:16]}", MUTED, PANEL)
    btn = "[ ENTER ]  JOGAR"
    s.fill(x + 2, bottom - 2, SIDEBAR_W - 4, 1, ACCENT)
    s.text(x + 2 + (SIDEBAR_W - 4 - len(btn)) // 2, bottom - 2, btn, BG, ACCENT, True)


def draw_strip(s: Screen, app: App, y: int, w: int) -> None:
    if w < 40:
        return
    s.fill(0, y, w, 2, PANEL)
    for xx in range(w):
        s.put(xx, y - 1, "─", BORDER, BG)
    g = app.current()
    if not g:
        return
    cmd, _ = safe_build(g)
    stat = app.playtime(g)
    line1 = f"▶ {g.get('name', '')}  ·  {g.get('genre', '')}  ·  {cmd}"
    s.text(2, y, truncate(line1, w - 4), ACCENT, PANEL, True)
    line2 = (f"Sessões: {stat.get('sessions', 0)}  ·  "
             f"Última: {(stat.get('last') or '—')[:16]}  ·  "
             f"{'♥ favorito' if g.get('favorite') else ''}")
    s.text(2, y + 1, truncate(line2, w - 28), MUTED, PANEL)
    s.text(w - 26, y + 1, "[ENTER] jogar  [e] editar", CYAN, PANEL, True)


def safe_build(g: dict) -> tuple[str, bool]:
    try:
        cmd, is_shell = runner.build_command(g)
        return cmd if isinstance(cmd, str) else " ".join(cmd), is_shell
    except ValueError as e:
        return f"(!) {e}", False


def draw_footer(s: Screen, app: App, h: int, w: int) -> None:
    status_y = h - 2
    hint_y = h - 1
    s.fill(0, status_y, w, 2, PANEL)
    if app.search_active:
        s.text(0, status_y, " / ", ACCENT, PANEL_HI, True)
        s.text(3, status_y, pad(app.search + "▌", w - 3), TEXT, PANEL)
    else:
        fg = DANGER if app.status_error else (CYAN if app.status.startswith("▶") else MUTED)
        s.text(2, status_y, truncate(app.status, w - 4), fg, PANEL)
    s.text(2, hint_y, truncate("Ajuda : ?", w - 4), MUTED, PANEL)


def draw_modal(s: Screen, app: App, w: int, h: int) -> None:
    from .ui import scroll_text, text_width, char_width
    m = app.modal
    d = m["data"]
    labels = {"name": "Nome       ", "appid": "AppID Steam",
              "path": "Caminho    ", "command": "Comando    ",
              "gamescope": "Gamescope  ",
              "art": "Arte       ",
              "genre": "Gênero     ", "description": "Descrição  ",
              "favorite": "Favorito   ", "detach": "Sem saída   "}
    # Dynamic width: grow with content, capped to screen.
    max_content = 0
    for key in FIELDS:
        val = str(d.get(key, ""))
        if key in ("favorite", "detach", "gamescope"):
            val = "sim" if d.get(key) else "não"
        max_content = max(max_content, text_width(val))
    mw = min(max(52, 17 + max_content + 4), max(30, w - 4))
    mh = 17
    mx, my = (w - mw) // 2, max(0, (h - mh) // 2)
    s.box(mx, my, mw, mh, ACCENT, PANEL, double=True,
          title="NOVO JOGO" if m.get("new") else "EDITAR JOGO")
    value_x = mx + 15
    value_w = max(8, mw - 17)
    for i, key in enumerate(FIELDS):
        y = my + 2 + i
        active = i == m["field"]
        label = labels[key]
        s.text(mx + 2, y, label, CYAN if active else MUTED, PANEL, active)
        val = str(d.get(key, ""))
        if key in ("favorite", "detach", "gamescope"):
            val = "sim" if d.get(key) else "não"
        if active:
            inner_w = max(1, value_w - 1)  # room for cursor marker
            full = val
            cur = max(0, min(int(m.get("cursor", len(full))), len(full)))
            chars = list(full)
            widths = [char_width(ch) for ch in chars]
            cum = [0]
            for ww in widths:
                cum.append(cum[-1] + ww)
            total = cum[-1]

            # choose left edge so cursor is visible
            left = 0
            if total > inner_w:
                # ensure cursor column fits in window
                while left < cur and (cum[cur] - cum[left]) > inner_w:
                    left += 1
                # if cursor at end, show tail
                if cur == len(chars):
                    left = len(chars)
                    used = 0
                    while left > 0 and used + widths[left - 1] <= inner_w:
                        left -= 1
                        used += widths[left - 1]
                # if there's room after cursor, include some right-side chars
                # (left already ensures cursor visible)
            # build visible right edge
            right = left
            used = 0
            while right < len(chars) and used + widths[right] <= inner_w:
                used += widths[right]
                right += 1
            # make sure cursor is within [left,right]
            if cur < left:
                left = cur
                right = left
                used = 0
                while right < len(chars) and used + widths[right] <= inner_w:
                    used += widths[right]
                    right += 1
            if cur > right:
                right = cur

            # markers for overflow
            left_mark = left > 0
            right_mark = right < len(chars)
            # adjust for markers if needed
            avail = inner_w
            l = left
            r = right
            if left_mark:
                avail = max(1, inner_w - 1)
                # recompute right with reduced avail
                r = l
                used = 0
                while r < len(chars) and used + widths[r] <= avail:
                    used += widths[r]
                    r += 1
                while l < cur and (cum[cur] - cum[l]) > avail:
                    l += 1
                    r = l
                    used = 0
                    while r < len(chars) and used + widths[r] <= avail:
                        used += widths[r]
                        r += 1
            if r < len(chars):
                # show right ellipsis by trimming one col if possible
                # (we'll render … at draw time by replacing last visible char if needed)
                pass

            vis = "".join(chars[l:r])
            # place cursor
            cursor_in_vis = max(0, min(cur - l, len(vis)))
            vis = vis[:cursor_in_vis] + "▌" + vis[cursor_in_vis:]
            if left_mark:
                vis = "…" + vis
            # right overflow indicator (only when not active-end and there's hidden content)
            # Keep simple: if there's hidden right content, replace final display char before end when no room
            if r < len(chars):
                # ensure it fits value_w; append ellipsis if room, else replace last char
                if text_width(vis) < value_w:
                    vis = vis + "…"
                elif len(vis) > 0:
                    vis = vis[:-1] + "…"
            shown = vis
        else:
            shown = scroll_text(val, value_w, cursor=0)
            if text_width(val) > value_w and value_w > 1:
                shown = scroll_text(val, value_w - 1, cursor=0) + "…"
        s.text(value_x, y, " " * value_w, TEXT, PANEL_HI if active else PANEL, active)
        s.text(value_x, y, shown,
               ACCENT if active else TEXT, PANEL_HI if active else PANEL, active)


def draw_confirm(s: Screen, app: App, w: int, h: int) -> None:
    g = app.current() or {}
    name = str(g.get("name", ""))
    msg = f"Remover '{name}'?"
    mw = min(max(36, len(msg) + 6), max(20, w - 4))
    mh = 7
    mx, my = (w - mw) // 2, (h - mh) // 2
    s.box(mx, my, mw, mh, DANGER, PANEL, double=True, title="EXCLUIR JOGO")
    s.text(mx + 3, my + 2, truncate(msg, mw - 6), TEXT, PANEL)
    s.text(mx + 3, my + 4, truncate("[y] confirmar    [n / ESC] cancelar", mw - 6), ACCENT, PANEL, True)


def draw_help(s: Screen, w: int, h: int) -> None:
    lines = [
        ("↑ ↓ ← → / hjkl", "Navegar pelos cards"),
        ("ENTER", "Executar o jogo selecionado"),
        ("/  ou  qualquer letra", "Buscar por nome, gênero ou descrição"),
        ("c", "Limpar busca"),
        ("a / e / d", "Adicionar / editar / excluir jogo"),
        ("Ctrl+S", "Salvar (na criação/edição)"),
        ("Ctrl+R", "Wallpaper/arte aleatória (na criação/edição)"),
        ("f", "Marcar ou desmarcar favorito"),
        ("s", "Alternar ordenação"),
        ("i", "Mostrar/ocultar painel de detalhes"),
        ("?", "Abrir/fechar esta ajuda"),
        ("q", "Sair"),
    ]
    mh = min(h - 2, len(lines) + 4)
    mw = min(w - 4, 84)
    mx, my = (w - mw) // 2, (h - mh) // 2
    s.box(mx, my, mw, mh, CYAN, PANEL, double=True, title="ATALHOS E CONFIGURAÇÃO")
    for i, (k, desc) in enumerate(lines[:mh - 4]):
        s.text(mx + 2, my + 2 + i, pad(k, 22), ACCENT, PANEL, True)
        s.text(mx + 25, my + 2 + i, truncate(desc, mw - 27), TEXT, PANEL)
    s.text(mx + 2, my + mh - 1, "Pressione ESC ou ? para fechar", MUTED, PANEL)


# ---------- input ----------

SINGLE_KEYS = {
    b"\r": "ENTER", b"\n": "ENTER",
    b"\x7f": "BACKSPACE", b"\x08": "BACKSPACE",
    b"\t": "TAB", b"\x13": "SAVE",
    b"\x12": "RANDART",
}


def _drain_wakes(wake_fds: tuple[int, ...], ready: list[int]) -> None:
    for wfd in wake_fds:
        if wfd in ready:
            try:
                os.read(wfd, 4096)
            except (BlockingIOError, OSError):
                pass


def _read_byte(fd: int, timeout: float) -> bytes | None:
    import select
    if not select.select([fd], [], [], timeout)[0]:
        return None
    b = os.read(fd, 1)
    return b or None


def read_key(fd: int, wake_fds: tuple[int, ...] = ()) -> str:
    """Read one key, returning 'TICK' when idle or woken by SIGWINCH."""
    import select
    watch = [fd, *wake_fds]
    ready, _, _ = select.select(watch, [], [], 0.5)
    if fd not in ready:
        _drain_wakes(wake_fds, ready)
        return "TICK"
    b = os.read(fd, 1)
    if not b:
        return "EOF"

    # UTF-8 multibyte (accented chars, etc.)
    if b != b"\x1b":
        if b in SINGLE_KEYS:
            return SINGLE_KEYS[b]
        seq = bytearray(b)
        # determine expected UTF-8 length
        first = b[0]
        extra = 0
        if first & 0xE0 == 0xC0:
            extra = 1
        elif first & 0xF0 == 0xE0:
            extra = 2
        elif first & 0xF8 == 0xF0:
            extra = 3
        for _ in range(extra):
            nb = _read_byte(fd, 0.01)
            if nb is None:
                break
            seq.extend(nb)
        try:
            return seq.decode("utf-8")
        except UnicodeDecodeError:
            return seq.decode("latin-1", "replace")

    # Escape sequence
    seq = bytearray(b)
    nb = _read_byte(fd, 0.05)
    if nb is None:
        return "ESC"
    seq.extend(nb)

    # CSI: ESC [ ... <final 0x40-0x7E>
    if nb == b"[":
        # read params + final byte
        while len(seq) < 64:
            nb = _read_byte(fd, 0.05)
            if nb is None:
                break
            seq.extend(nb)
            # SGR mouse: ESC [ < ... M/m
            if seq.startswith(b"\x1b[<") and nb in (b"M", b"m"):
                return "MOUSE"
            # X10 mouse: ESC [ M Cb Cx Cy (3 raw bytes after M)
            if seq == b"\x1b[M":
                for _ in range(3):
                    mb = _read_byte(fd, 0.05)
                    if mb is None:
                        break
                    seq.extend(mb)
                return "MOUSE"
            # normal CSI final
            if 0x40 <= nb[0] <= 0x7E:
                break
        s = seq.decode("utf-8", "replace")
        keys = {
            "\x1b[A": "UP", "\x1b[B": "DOWN", "\x1b[C": "RIGHT", "\x1b[D": "LEFT",
            "\x1b[H": "HOME", "\x1b[F": "END", "\x1b[1~": "HOME", "\x1b[4~": "END",
            "\x1b[5~": "PGUP", "\x1b[6~": "PGDN", "\x1b[3~": "DEL",
            "\x1b[Z": "SHIFT_TAB",
        }
        if s in keys:
            return keys[s]
        # ignore mouse/focus/unknown CSI (wheel can leak as mouse sequences)
        if seq.startswith(b"\x1b[<") or (len(seq) > 2 and seq[2:3] in (b"M", b"m")):
            return "MOUSE"
        return "IGNORE"

    # SS3: ESC O x
    if nb == b"O":
        nb = _read_byte(fd, 0.05)
        if nb is not None:
            seq.extend(nb)
        s = seq.decode("utf-8", "replace")
        keys = {"\x1bOA": "UP", "\x1bOB": "DOWN", "\x1bOC": "RIGHT", "\x1bOD": "LEFT",
                "\x1bOH": "HOME", "\x1bOF": "END"}
        return keys.get(s, "IGNORE")

    # Other ESC sequences: consume a bit more if pending, then ignore
    # (prevents stray bytes from becoming ESC/quit on next loop)
    while True:
        nb = _read_byte(fd, 0.01)
        if nb is None:
            break
        seq.extend(nb)
        if len(seq) > 64:
            break
    return "IGNORE"


def handle_key(app: App, key: str, w: int, h: int) -> None:
    L = layout(w, h, app)
    cols = L["cols"]

    if key == "SIGWINCH":
        app.resized = True
        return

    if app.confirm_delete:
        if key in ("y", "Y"):
            g = app.current()
            if g:
                app.cfg["games"] = [x for x in app.cfg["games"] if x is not g]
                app.save()
                app.refresh()
                app.set_status(f"Jogo removido: {g.get('name')}")
            app.confirm_delete = False
        elif key in ("ESC", "n", "N"):
            app.confirm_delete = False
        return

    if app.modal:
        m = app.modal
        d = m["data"]
        f = FIELDS[m["field"]]
        val = str(d.get(f, ""))
        cur = max(0, min(int(m.get("cursor", len(val))), len(val)))
        is_bool = f in ("favorite", "detach", "gamescope")

        def _set_field(new_idx: int) -> None:
            m["field"] = new_idx % len(FIELDS)
            nf = FIELDS[m["field"]]
            if nf in ("favorite", "detach", "gamescope"):
                m["cursor"] = 0
            else:
                m["cursor"] = len(str(d.get(nf, "")))

        if key in ("ESC",):
            app.modal = None
            return
        if key == "TAB":
            _set_field(m["field"] + 1)
            return
        if key == "SHIFT_TAB":
            _set_field(m["field"] - 1)
            return
        if key in ("UP", "DOWN"):
            _set_field(m["field"] + (-1 if key == "UP" else 1))
            return
        if key == "SAVE" or (key == "ENTER" and m["field"] == len(FIELDS) - 1):
            name = str(d.get("name", "")).strip()
            if not name:
                app.set_status("Informe um nome para o jogo.", True)
                return
            has_appid = bool(str(d.get("appid", "")).strip())
            has_path = bool(str(d.get("path", "")).strip())
            has_cmd = bool(str(d.get("command", "")).strip())
            if not (has_appid or has_path or has_cmd):
                app.set_status("Informe AppID Steam, caminho ou comando.", True)
                return
            d["id"] = d.get("id") or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "game"
            for k in ("favorite", "detach", "gamescope"):
                if isinstance(d.get(k), str):
                    d[k] = d[k].lower() in ("sim", "s", "true", "1", "yes")
            for k in ("command", "appid", "path", "art", "genre", "description"):
                d[k] = str(d.get(k, "")).strip()
            if not d["art"]:
                d["art"] = f"builtin:{random_cover_name()}"
            d["source"] = "steam" if str(d.get("appid", "")).strip() else "cmd"
            if m.get("new"):
                app.cfg["games"].append(d)
            else:
                oldg = m["old"]
                idx = app.cfg["games"].index(oldg)
                d["id"] = oldg.get("id", d["id"])
                app.cfg["games"][idx] = d
            app.save()
            for k in list(app.cache):
                if isinstance(k, tuple) and k[0] == d["art"]:
                    app.cache.pop(k, None)
            app.modal = None
            app.refresh()
            app.set_status(f"Jogo salvo: {name}")
            return
        if key == "ENTER":
            _set_field(m["field"] + 1)
            return
        if key == "RANDART":
            d["art"] = f"builtin:{random_cover_name()}"
            app.set_status("Arte aleatória aplicada (salve com Ctrl+S).")
            if FIELDS[m["field"]] == "art":
                m["cursor"] = len(str(d["art"]))
            return
        if not is_bool:
            if key == "LEFT":
                m["cursor"] = max(0, cur - 1)
                return
            if key == "RIGHT":
                m["cursor"] = min(len(val), cur + 1)
                return
            if key == "HOME":
                m["cursor"] = 0
                return
            if key == "END":
                m["cursor"] = len(val)
                return
            if key == "DEL":
                if cur < len(val):
                    d[f] = val[:cur] + val[cur + 1:]
                return
        if key == "BACKSPACE":
            if is_bool:
                d[f] = not bool(d.get(f, False))
            else:
                if cur > 0:
                    d[f] = val[:cur - 1] + val[cur:]
                    m["cursor"] = cur - 1
            return
        if len(key) >= 1 and not key.startswith(("UP","DOWN","LEFT","RIGHT","HOME","END","PGUP","PGDN","DEL","MOUSE","IGNORE","SHIFT_TAB","SAVE","RANDART")) and key.isprintable():
            if is_bool:
                if len(key) == 1:
                    d[f] = key.lower() in ("s", "y", "1", "t")
            else:
                d[f] = val[:cur] + key + val[cur:]
                m["cursor"] = cur + len(key)
        return

    if app.help_open:
        if key in ("ESC", "?", "q"):
            app.help_open = False
        return

    if app.search_active:
        if key == "ESC":
            app.search_active = False
            if not app.search:
                return
        if key == "ENTER":
            app.search_active = False
            return
        if key == "BACKSPACE":
            app.search = app.search[:-1]
        elif len(key) == 1 and key.isprintable():
            app.search += key
        app.selected = 0
        app.scroll = 0
        app.refresh()
        return

    n = len(app.games)
    if key in ("q", "Q", "EOF"):
        app.running = False
    elif key == "ESC":
        if app.search:
            app.search, app.search_active = "", False
            app.refresh()
        # ESC solto não sai do launcher (evita sair por sequência de mouse/scroll quebrada).
        # Use 'q' para sair.
    elif key == "UP" or key == "k":
        app.selected = max(0, app.selected - cols)
    elif key == "DOWN" or key == "j":
        app.selected = min(max(0, n - 1), app.selected + cols)
    elif key == "LEFT" or key == "h":
        app.selected = max(0, app.selected - 1)
    elif key == "RIGHT" or key == "l":
        app.selected = min(max(0, n - 1), app.selected + 1)
    elif key == "HOME":
        app.selected = 0
    elif key == "END":
        app.selected = max(0, n - 1)
    elif key == "PGUP":
        app.selected = max(0, app.selected - cols * L["rows"])
    elif key == "PGDN":
        app.selected = min(max(0, n - 1), app.selected + cols * L["rows"])
    elif key == "ENTER":
        g = app.current()
        if g:
            app.set_status(f"▶ Iniciando {g.get('name')} ...", True)
            app.running = False
            app.launch_requested = g
    elif key == "/":
        app.search_active = True
    elif key == "c":
        app.search = ""
        app.refresh()
        app.set_status("Filtro limpo.")
    elif key == "f":
        g = app.current()
        if g:
            g["favorite"] = not g.get("favorite", False)
            app.save()
            app.refresh()
            app.set_status("Favorito atualizado.")
    elif key == "s":
        app.sort_idx = (app.sort_idx + 1) % len(SORTS)
        app.refresh()
        app.set_status(f"Ordenação: {SORTS[app.sort_idx]}")
    elif key == "i":
        app.sidebar = not app.sidebar
    elif key == "?":
        app.help_open = True
    elif key == "a":
        app.modal = {"new": True, "field": 0, "cursor": 0,
                     "data": {"name": "", "appid": "", "path": "", "command": "",
                              "gamescope": False,
                              "art": f"builtin:{random_cover_name()}", "genre": "",
                              "description": "", "favorite": False,
                              "detach": False}}
    elif key == "e":
        g = app.current()
        if g:
            data = dict(g)
            first = str(data.get(FIELDS[0], ""))
            app.modal = {"new": False, "field": 0, "cursor": len(first), "old": g, "data": data}
    elif key == "d":
        if app.current():
            app.confirm_delete = True
    elif len(key) == 1 and key.isprintable() and key not in (" ",):
        app.search_active = True
        app.search = key
        app.selected = 0
        app.refresh()


# ---------- terminal lifecycle ----------

class Terminal:
    def __init__(self) -> None:
        self.fd = sys.stdin.fileno()
        self.old = termios.tcgetattr(self.fd) if sys.stdin.isatty() else None

    def enter(self) -> None:
        if self.old:
            tty.setraw(self.fd)
        # alt screen + hide cursor + home + disable mouse/focus/paste modes
        sys.stdout.write(
            "\x1b[?1049h\x1b[?25l\x1b[2J\x1b[H"
            "\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l\x1b[?1015l\x1b[?1005l"
            "\x1b[?1004l\x1b[?2004l"
        )
        sys.stdout.flush()

    def exit(self) -> None:
        sys.stdout.write(
            "\x1b[0m"
            "\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l\x1b[?1015l\x1b[?1005l"
            "\x1b[?1004l\x1b[?2004l"
            "\x1b[?25h\x1b[?1049l"
        )
        sys.stdout.flush()
        if self.old:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    def size(self) -> tuple[int, int]:
        sz = shutil.get_terminal_size((100, 32))
        return max(60, sz.columns), max(20, sz.lines)


def _run_uninstall(full: bool = False) -> int:
    import shutil
    home = Path.home()
    prefix = home / ".local"
    bin_path = prefix / "bin" / "rockettui"
    app_dir = prefix / "share" / "rockettui" / "app"
    share_dir = prefix / "share" / "rockettui"
    icon_file = prefix / "share" / "icons" / "hicolor" / "256x256" / "apps" / "rockettui.png"
    desktop_file = prefix / "share" / "applications" / "rockettui.desktop"
    config_dir = home / ".config" / "rockettui"
    legacy_config_dir = home / ".config" / "tuilauncher"
    data_dir = home / ".local" / "share" / "rockettui"
    cache_dir = home / ".cache" / "rockettui"

    meta = app_dir / "install_meta.env"
    if meta.exists():
        for line in meta.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k == "BIN_PATH": bin_path = Path(v)
            elif k == "APP_DIR": app_dir = Path(v)
            elif k == "ICON_FILE": icon_file = Path(v)
            elif k == "DESKTOP_FILE": desktop_file = Path(v)
            elif k == "CONFIG_DIR": config_dir = Path(v)
            elif k == "LEGACY_CONFIG_DIR": legacy_config_dir = Path(v)
            elif k == "DATA_DIR": data_dir = Path(v)
            elif k == "CACHE_DIR": cache_dir = Path(v)

    for pth in (bin_path, desktop_file, icon_file):
        try:
            pth.unlink()
        except FileNotFoundError:
            pass
        except Exception:
            pass

    shutil.rmtree(app_dir, ignore_errors=True)
    shutil.rmtree(share_dir, ignore_errors=True)

    if full:
        for d in (config_dir, legacy_config_dir, data_dir, cache_dir):
            shutil.rmtree(d, ignore_errors=True)
        print("RocketTui removido completamente (incluindo config/cache/dados).")
    else:
        print("RocketTui removido (config/dados preservados).")
        print("Use --uninstall-full para remover também config/cache/dados.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rockettui",
                                 description="Pixel-art TUI game launcher")
    ap.add_argument("--config", help="caminho do games.json")
    ap.add_argument("--preview", type=str, metavar="COLxROW",
                    help="renderiza um frame ANSI (ex.: 132x40) e sai")
    ap.add_argument("--preview-out", help="arquivo para salvar o ANSI do preview")
    ap.add_argument("--version", action="version", version=f"rockettui {__version__}")
    ap.add_argument("--uninstall", action="store_true",
                    help="desinstala o RocketTui (preserva config/dados)")
    ap.add_argument("--uninstall-full", action="store_true",
                    help="desinstala completamente (inclui config/cache/dados)")
    args = ap.parse_args(argv)

    if args.uninstall_full:
        return _run_uninstall(full=True)
    if args.uninstall:
        return _run_uninstall(full=False)

    path = load_config_path(args.config)
    app = App(path, load_config(path))
    app.launch_requested = None

    if args.preview:
        cols, rows = (int(x) for x in args.preview.lower().split("x"))
        frame = render_frame(app, cols, rows).to_ansi()
        if args.preview_out:
            with open(args.preview_out, "w", encoding="utf-8") as f:
                f.write(frame)
        else:
            sys.stdout.write(frame)
        return 0

    term = Terminal()
    exit_code = 0
    while True:
        app.launch_requested = None
        term.enter()
        try:
            run_tui(app, term)
        finally:
            term.exit()

        if not app.launch_requested:
            return exit_code

        g = app.launch_requested
        ok, msg = runner.launch(g)
        exit_code = 0 if ok else 1
        if ok and runner.is_detached(g):
            # Steam / GUI game already running detached: leave the terminal clean.
            return 0

        print(f"\n  \x1b[{'32' if ok else '31'}m{msg}\x1b[0m")
        if sys.stdin.isatty():
            try:
                input("\nPressione ENTER para voltar ao launcher...")
            except (EOFError, KeyboardInterrupt):
                return exit_code
        # loop back into launcher


def run_tui(app: App, term: Terminal) -> None:
    """Event loop with live SIGWINCH-driven resize."""
    app.running = True
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_r, False)
    os.set_blocking(wake_w, False)

    def on_winch(signum, frame):
        app.resized = True
        try:
            os.write(wake_w, b"\x01")
        except (BlockingIOError, OSError):
            pass

    signal.signal(signal.SIGWINCH, on_winch)
    dirty = True
    last_minute = dt.datetime.now().minute
    try:
        while app.running:
            w, h = term.size()
            if dirty:
                if app.resized:
                    sys.stdout.write("\x1b[2J")
                    app.resized = False
                sys.stdout.write(render_frame(app, w, h).to_ansi())
                sys.stdout.flush()
                dirty = False
            key = read_key(term.fd, (wake_r,))
            if key == "TICK":
                minute = dt.datetime.now().minute
                if app.resized or minute != last_minute:
                    last_minute = minute
                    dirty = True
                continue
            dirty = True
            if key == "EOF":
                app.running = False
            else:
                handle_key(app, key, w, h)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGWINCH, signal.SIG_DFL)
        os.close(wake_r)
        os.close(wake_w)


def load_config_path(explicit: str | None) -> Path:
    from .config import config_path
    return config_path(explicit)


if __name__ == "__main__":
    raise SystemExit(main())
