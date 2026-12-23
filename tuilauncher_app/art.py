"""Pixel-art canvas, built-in game covers and PNG loading.

Covers are drawn at 28x16 real pixels and rendered in the terminal with
truecolor upper-half-block characters (U+2580), exactly like NEKO HQ does:
the foreground colour is the top pixel and the background colour is the
bottom pixel, so one terminal cell holds two vertical pixels.
"""

from __future__ import annotations

import os
import random
import struct
import zlib
from pathlib import Path

ART_W = 28
ART_H = 16

# Sweetie-16 inspired retro palette
P = {
    "ink":      (18, 16, 26),
    "night":    (27, 27, 51),
    "deep":     (45, 45, 78),
    "slate":    (67, 77, 111),
    "blue":     (92, 148, 252),
    "cyan":     (65, 166, 246),
    "ice":      (168, 216, 255),
    "white":    (244, 244, 244),
    "cream":    (255, 236, 200),
    "gold":     (255, 205, 117),
    "orange":   (247, 127, 0),
    "red":      (228, 59, 68),
    "pink":     (255, 107, 157),
    "purple":   (155, 93, 229),
    "plum":     (97, 57, 152),
    "green":    (56, 183, 100),
    "lime":     (167, 240, 112),
    "teal":     (37, 113, 121),
    "brown":    (168, 108, 59),
    "darkbrown":(102, 57, 49),
    "gray":     (107, 107, 128),
    "silver":   (174, 173, 187),
    "moss":     (40, 92, 68),
}


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


class PixelCanvas:
    """Tiny RGB drawing surface for crisp hand-crafted pixel art."""

    def __init__(self, w: int = ART_W, h: int = ART_H,
                 bg: tuple[int, int, int] | None = None):
        self.w, self.h = w, h
        self.d = [[bg or P["ink"] for _ in range(w)] for _ in range(h)]

    def set(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.d[y][x] = color

    def rect(self, x: int, y: int, w: int, h: int,
             color: tuple[int, int, int]) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def frame(self, x: int, y: int, w: int, h: int,
              color: tuple[int, int, int]) -> None:
        self.rect(x, y, w, 1, color)
        self.rect(x, y + h - 1, w, 1, color)
        self.rect(x, y, 1, h, color)
        self.rect(x + w - 1, y, 1, h, color)

    def disc(self, cx: int, cy: int, r: int,
             color: tuple[int, int, int]) -> None:
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r + 0.25:
                    self.set(xx, yy, color)

    def line(self, x0: int, y0: int, x1: int, y1: int,
             color: tuple[int, int, int]) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            self.set(round(x0 + (x1 - x0) * i / steps),
                     round(y0 + (y1 - y0) * i / steps), color)

    def sprite(self, x: int, y: int, rows: list[str],
               palette: dict[str, tuple[int, int, int]]) -> None:
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row.strip("\n")):
                if ch in palette:
                    self.set(x + dx, y + dy, palette[ch])

    def speckle(self, count: int, color: tuple[int, int, int], seed: int,
                region: tuple[int, int, int, int] = (0, 0, ART_W, ART_H)) -> None:
        rng = random.Random(seed)
        x0, y0, x1, y1 = region
        for _ in range(count):
            self.set(rng.randrange(x0, x1), rng.randrange(y0, y1), color)

    def scaled(self, factor: int) -> "PixelCanvas":
        out = PixelCanvas(self.w * factor, self.h * factor)
        for y in range(self.h):
            for x in range(self.w):
                out.rect(x * factor, y * factor, factor, factor, self.d[y][x])
        return out


# ---------- reusable sprites ----------

CLOUD = [
    "...WW...",
    "..WWWW..",
    ".WWWWWWW",
    "WWWWWWWW",
]

CHICKEN = [
    ".WW.",
    "WWWW",
    "W.O.",
    ".WW.",
    ".W.W",
]

KNIGHT = [
    ".A...A.",
    ".A...A.",
    ".AAAAA.",
    "A.#.#.A",
    ".AAAAA.",
    "..CCC..",
    ".CCCCC.",
    ".C.#.C.",
    ".C...C.",
]

CLIMBER = [
    "..HH..",
    ".HSS..",
    ".HRR..",
    "..RR..",
    ".D..D.",
    ".B..B.",
]

BAT = [
    "B.....B",
    "BB...BB",
    ".BB.BB.",
    "..BBB..",
    "...E...",
]

CABINET = [
    "..PPPPPPPP..",
    ".PCCCCCCCCP.",
    ".PCKKKKKKCP.",
    ".PCKGGGGKCP.",
    ".PCKGKKGKCP.",
    ".PCKGGGGKCP.",
    ".PCKKKKKKCP.",
    ".PCCCCCCCCP.",
    ".PPPPPPPPPP.",
    "...P....P...",
    "...P....P...",
    "..PPPPPPPP..",
]


# ---------- built-in game covers ----------

def _farm() -> PixelCanvas:
    """Sunny pixel farm: barn, tilled soil, crops, fence and chicken."""
    c = PixelCanvas(bg=P["blue"])
    for y in range(0, 9):
        c.rect(0, y, ART_W, 1, P["ice"] if y < 3 else P["blue"])
    c.disc(23, 3, 2, P["gold"])
    c.disc(23, 3, 1, P["cream"])
    c.sprite(2, 2, CLOUD, {"W": P["white"]})
    # distant hills
    for x in range(ART_W):
        h = 8 - int(2 * abs(x - 7) / 11)
        for y in range(max(7, h), 11):
            c.set(x, y, P["green"])
    c.rect(0, 10, ART_W, 6, P["brown"])
    c.rect(0, 10, ART_W, 1, P["lime"])
    # tilled furrows + sprouts
    for y in (12, 14, 15):
        for x in range(1, 13):
            if (x + y) % 2 == 0:
                c.set(x, y, P["darkbrown"])
    for x, y in ((2, 11), (5, 11), (8, 11), (11, 11),
                 (3, 13), (6, 13), (9, 13), (4, 15), (10, 15)):
        c.set(x, y, P["lime"])
        c.set(x, y - 1, P["green"])
    # farmhouse with red roof
    c.rect(14, 5, 11, 6, P["cream"])
    c.rect(13, 4, 13, 2, P["red"])
    c.rect(14, 3, 11, 1, P["red"])
    c.rect(14, 4, 11, 1, P["orange"])
    c.rect(16, 7, 3, 3, P["gold"])
    c.rect(16, 7, 3, 1, P["darkbrown"])
    c.rect(21, 7, 2, 4, P["darkbrown"])
    c.rect(13, 10, 13, 1, P["darkbrown"])
    # fence
    for x in (14, 18, 22, 26):
        c.rect(x, 11, 1, 3, P["darkbrown"])
    c.rect(14, 12, 13, 1, P["brown"])
    c.sprite(20, 11, CHICKEN, {"W": P["white"], "O": P["orange"]})
    return c


def _knight() -> PixelCanvas:
    """Hollow cave, glowing crystals and a little horned knight."""
    c = PixelCanvas(bg=P["night"])
    c.speckle(22, P["deep"], 11, (0, 0, 28, 12))
    # stalactites
    for x, length in ((2, 4), (5, 2), (9, 5), (13, 2), (17, 4), (22, 3), (26, 5)):
        for i in range(length):
            c.rect(x, i, max(1, 3 - i // 2), 1, P["deep"])
    # glowing crystals
    for x, y, h in ((3, 12, 4), (24, 11, 5), (20, 13, 3)):
        for i in range(h):
            c.set(x, y - i, P["cyan"])
            c.set(x + 1, y - i, P["ice"] if i > h // 2 else P["blue"])
    # ground ledge
    c.rect(0, 14, 28, 2, P["deep"])
    c.rect(0, 14, 28, 1, P["slate"])
    for x in (1, 6, 12, 19, 25):
        c.rect(x, 15, 2, 1, P["night"])
    c.sprite(10, 5, KNIGHT, {"A": P["white"], "#": P["ink"], "C": P["slate"]})
    c.set(9, 11, P["cyan"])
    c.set(10, 12, P["ice"])
    c.set(11, 14, P["cyan"])
    c.set(15, 14, P["cyan"])
    # fireflies
    for x, y in ((7, 7), (18, 6), (22, 9), (4, 8), (17, 11)):
        c.set(x, y, P["gold"])
    return c


def _terrain() -> PixelCanvas:
    """Overworld with trees, clouds, dirt & ore and a sword-wielding hero."""
    c = PixelCanvas(bg=P["blue"])
    c.rect(0, 0, 28, 3, P["cyan"])
    c.disc(22, 3, 2, P["gold"])
    c.sprite(2, 2, CLOUD, {"W": P["white"]})
    c.sprite(12, 1, CLOUD, {"W": P["white"]})
    # trees
    for tx, ty in ((3, 5), (20, 4)):
        c.rect(tx + 2, ty + 5, 2, 4, P["brown"])
        c.rect(tx, ty + 2, 6, 4, P["green"])
        c.rect(tx + 1, ty, 4, 3, P["green"])
        c.set(tx + 1, ty + 1, P["lime"])
        c.set(tx + 4, ty + 3, P["lime"])
    # ground
    c.rect(0, 10, 28, 1, P["lime"])
    c.rect(0, 11, 28, 5, P["brown"])
    c.speckle(14, P["darkbrown"], 22, (0, 11, 28, 16))
    for x, y in ((4, 13), (11, 14), (18, 12), (24, 14)):
        c.rect(x, y, 2, 1, P["silver"])
        c.set(x, y, P["gold"])
    # hero + sword
    c.rect(13, 7, 2, 2, P["cream"])
    c.set(13, 8, P["ink"])
    c.rect(13, 9, 2, 1, P["red"])
    c.rect(13, 10, 2, 1, P["blue"])
    c.line(15, 9, 18, 6, P["silver"])
    c.set(18, 6, P["white"])
    return c


def _mountain() -> PixelCanvas:
    """Starry peaks, snow caps and a tiny climber with a lantern."""
    c = PixelCanvas(bg=P["night"])
    c.speckle(26, P["white"], 33, (0, 0, 28, 8))
    c.disc(23, 3, 2, P["cream"])
    c.disc(24, 2, 1, P["night"])  # crescent bite
    # back mountains
    for x in range(28):
        y1 = 9 - abs(9 - x) // 2
        y2 = 8 - abs(21 - x)
        for y in range(max(y1, 0), 13):
            c.set(x, y, P["plum"])
        for y in range(max(y2, 0), 13):
            c.set(x, y, P["slate"])
    # snow caps
    for x in range(6, 13):
        y = 8 - abs(9 - x)
        c.set(x, y, P["white"])
        c.set(x, y + 1, P["ice"])
    for x in range(17, 26):
        y = 8 - abs(21 - x)
        c.set(x, y, P["white"])
        c.set(x, y + 1, P["ice"])
    # foreground ledge + climber
    c.rect(0, 13, 28, 3, P["deep"])
    c.rect(0, 13, 28, 1, P["ice"])
    c.sprite(15, 7, CLIMBER, {"H": P["cream"], "S": P["cream"],
                              "R": P["red"], "D": P["darkbrown"],
                              "B": P["ink"]})
    c.set(18, 11, P["gold"])
    c.set(18, 10, P["cream"])
    return c


def _survivors() -> PixelCanvas:
    """Blood moon, graveyard silhouettes and bats."""
    c = PixelCanvas(bg=P["night"])
    for y in range(0, 10):
        c.rect(0, y, 28, 1, P["plum"] if y > 6 else P["night"])
    c.disc(20, 5, 4, P["orange"])
    c.disc(20, 5, 3, P["gold"])
    c.set(19, 4, P["cream"])
    c.set(22, 6, P["orange"])
    c.sprite(3, 3, BAT, {"B": P["ink"], "E": P["red"]})
    c.sprite(11, 2, BAT, {"B": P["ink"], "E": P["red"]})
    # dead tree
    c.rect(5, 8, 2, 6, P["ink"])
    c.line(6, 9, 2, 6, P["ink"])
    c.line(6, 8, 10, 5, P["ink"])
    # gravestones
    for gx, gh in ((1, 3), (9, 4), (14, 3), (24, 4)):
        c.rect(gx, 13 - gh, 3, gh, P["slate"])
        c.rect(gx, 13 - gh, 3, 1, P["gray"])
        c.set(gx + 1, 12 - gh, P["gray"])
    c.rect(0, 13, 28, 3, P["ink"])
    c.rect(0, 13, 28, 1, P["plum"])
    # glowing eyes & fog
    for x in (12, 17, 22):
        c.set(x, 12, P["red"])
        c.set(x + 1, 12, P["red"])
    for x in (2, 8, 15, 20, 26):
        c.set(x, 15, P["purple"])
    return c


def _cards() -> PixelCanvas:
    """Fanned playing cards on felt with gold chips and sparkles."""
    c = PixelCanvas(bg=P["teal"])
    c.frame(0, 0, 28, 16, P["plum"])
    c.rect(1, 1, 26, 14, P["moss"])
    c.speckle(12, P["teal"], 44, (2, 2, 26, 14))
    # three cards
    cards = [(5, 3, P["red"], "H"), (10, 2, P["ink"], "S"), (15, 4, P["red"], "H")]
    for x, y, pip, _ in cards:
        c.rect(x + 1, y, 7, 10, P["ink"])
        c.rect(x, y, 7, 10, P["white"])
        c.set(x + 1, y + 1, pip)
        c.set(x + 5, y + 8, pip)
        c.disc(x + 3, y + 5, 1, pip)
    # gold chip
    c.disc(23, 12, 2, P["gold"])
    c.set(23, 12, P["cream"])
    for x, y in ((4, 13), (13, 14), (25, 3), (2, 5)):
        c.set(x, y, P["gold"])
    return c


def _booth() -> PixelCanvas:
    """Border inspection booth: window, passport and a red stamp."""
    c = PixelCanvas(bg=P["brown"])
    c.rect(0, 0, 28, 16, P["darkbrown"])
    c.rect(2, 2, 11, 7, P["ice"])
    c.rect(2, 2, 11, 7, P["ice"])
    c.speckle(8, P["white"], 55, (3, 3, 12, 8))
    c.frame(2, 2, 11, 7, P["cream"])
    c.rect(2, 5, 11, 1, P["brown"])
    c.rect(7, 2, 1, 7, P["brown"])
    # officer silhouette
    c.rect(16, 3, 6, 5, P["ink"])
    c.rect(16, 2, 6, 2, P["moss"])
    c.rect(17, 5, 1, 1, P["cream"])
    c.rect(20, 5, 1, 1, P["cream"])
    c.rect(15, 8, 8, 4, P["moss"])
    # desk
    c.rect(0, 12, 28, 4, P["brown"])
    c.rect(0, 12, 28, 1, P["cream"])
    # passport + stamp
    c.rect(4, 10, 8, 5, P["red"])
    c.rect(5, 10, 6, 4, P["cream"])
    c.rect(6, 11, 4, 1, P["darkbrown"])
    c.rect(6, 12, 3, 1, P["gray"])
    c.disc(20, 12, 2, P["red"])
    c.set(20, 12, P["cream"])
    return c


def _arcade() -> PixelCanvas:
    """Glowing retro cabinet in a dark room."""
    c = PixelCanvas(bg=P["night"])
    c.speckle(14, P["deep"], 66, (0, 0, 28, 16))
    c.rect(0, 14, 28, 2, P["deep"])
    c.sprite(8, 2, CABINET, {"P": P["pink"], "C": P["purple"],
                             "K": P["ink"], "G": P["lime"]})
    # tiny invaders on screen
    for x, y in ((12, 5), (15, 5), (18, 5), (13, 6), (16, 6), (17, 6)):
        c.set(x, y, P["lime"])
    c.set(15, 7, P["cyan"])
    # joystick
    c.rect(5, 12, 3, 2, P["slate"])
    c.rect(6, 10, 1, 2, P["gray"])
    c.set(6, 9, P["red"])
    c.rect(21, 12, 3, 2, P["slate"])
    c.rect(21, 12, 1, 1, P["cyan"])
    c.rect(23, 12, 1, 1, P["gold"])
    return c


def _rocket() -> PixelCanvas:
    """8x8 pixel rocket mascot used in the header."""
    c = PixelCanvas(8, 8, bg=P["ink"])
    c.sprite(0, 0, [
        "...RR...",
        "..RRRR..",
        "..RWWR..",
        "..RWWR..",
        ".RRRRRR.",
        ".RCRRCR.",
        "..O..O..",
        ".O....O.",
    ], {
        "R": P["red"], "W": P["white"], "C": P["cyan"],
        "O": P["orange"], ".": P["ink"],
    })
    # window highlight
    c.set(3, 2, P["ice"])
    c.set(3, 3, P["cyan"])
    return c


def _cat() -> PixelCanvas:
    """Backward-compatible alias."""
    return _rocket()


# ---------- downloaded/converted game covers (pixel art PNGs) ----------

COVERS_DIR = Path(__file__).resolve().parent / "assets" / "covers"
COVER_COUNT = 500


def _cover_files() -> list[Path]:
    if not COVERS_DIR.exists():
        return []
    return sorted(COVERS_DIR.glob("*.png"))


def cover_name(idx: int) -> str:
    files = _cover_files()
    if not files:
        return "arcade"
    return f"cover-{idx % len(files):03d}"


def random_cover_name(rng: random.Random | None = None) -> str:
    r = rng or random
    files = _cover_files()
    if not files:
        return random.choice(list(BUILTIN_NAMES))
    return cover_name(r.randrange(len(files)))


def _cover_canvas(key: str) -> PixelCanvas:
    # key: cover-000
    files = _cover_files()
    if not files:
        return _arcade()
    try:
        idx = int(key.split("-", 1)[1])
    except Exception:
        idx = 0
    path = files[idx % len(files)]
    return from_png(str(path), ART_W, ART_H)


# Backward-compat aliases (older saved configs may reference proc-XX)
PROC_ART_COUNT = 100

def random_proc_name(rng: random.Random | None = None) -> str:
    return random_cover_name(rng)


BUILTIN_ART = {
    "farm": _farm,
    "knight": _knight,
    "terrain": _terrain,
    "mountain": _mountain,
    "survivors": _survivors,
    "cards": _cards,
    "booth": _booth,
    "arcade": _arcade,
    "rocket": _rocket,
    "cat": _cat,
}

BUILTIN_NAMES = tuple(k for k in BUILTIN_ART if k not in ("cat", "rocket"))


def all_builtin_names() -> tuple[str, ...]:
    files = _cover_files()
    covers = tuple(cover_name(i) for i in range(len(files))) if files else tuple()
    return BUILTIN_NAMES + covers


def get_canvas(art: str | None, w: int = ART_W, h: int = ART_H) -> PixelCanvas:
    """Resolve 'builtin:<key>' or a PNG path into a PixelCanvas."""
    if not art or art.startswith("builtin:"):
        key = (art or "arcade").split(":", 1)[-1]
        if key.startswith("cover-") or key.startswith("proc-"):
            # proc-* kept for backward compat, maps to cover pool
            canvas = _cover_canvas(key.replace("proc-", "cover-"))
        else:
            fn = BUILTIN_ART.get(key, _arcade)
            canvas = fn()
    else:
        canvas = from_png(art, w, h)
    if canvas.w != w or canvas.h != h:
        canvas = resize_nearest(canvas, w, h)
    return canvas


def resize_nearest(src: PixelCanvas, w: int, h: int) -> PixelCanvas:
    out = PixelCanvas(w, h, bg=P["ink"])
    for y in range(h):
        sy = min(src.h - 1, int((y + 0.5) * src.h / h))
        for x in range(w):
            sx = min(src.w - 1, int((x + 0.5) * src.w / w))
            out.d[y][x] = src.d[sy][sx]
    return out


# ---------- PNG decoding (stdlib fallback, optional Pillow) ----------

def _png_raw(path: str) -> tuple[int, int, int, bytes, list[tuple[int, int, int]] | None]:
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    pos, idat, pal = 8, bytearray(), None
    w = h = depth = ctype = 0
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif tag == b"PLTE":
            pal = [tuple(chunk[i:i + 3]) for i in range(0, len(chunk), 3)]
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
    if depth != 8:
        raise ValueError("only 8-bit PNG covers are supported by the stdlib decoder")
    return w, h, ctype, zlib.decompress(bytes(idat)), pal


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _decode_png_stdlib(path: str) -> PixelCanvas:
    w, h, ctype, raw, pal = _png_raw(path)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride = w * channels
    out, prev, pos = PixelCanvas(w, h, bg=P["ink"]), bytearray(stride), 0
    for y in range(h):
        ft = raw[pos]
        pos += 1
        cur = bytearray(raw[pos:pos + stride])
        pos += stride
        for i in range(stride):
            a = cur[i - channels] if i >= channels else 0
            b = prev[i]
            c = prev[i - channels] if i >= channels else 0
            if ft == 1:
                cur[i] = (cur[i] + a) & 255
            elif ft == 2:
                cur[i] = (cur[i] + b) & 255
            elif ft == 3:
                cur[i] = (cur[i] + (a + b) // 2) & 255
            elif ft == 4:
                cur[i] = (cur[i] + _paeth(a, b, c)) & 255
        for x in range(w):
            px = cur[x * channels:(x + 1) * channels]
            if ctype == 3:
                rgb = pal[px[0]] if pal and px[0] < len(pal) else P["ink"]
            elif ctype == 0 or ctype == 4:
                rgb = (px[0], px[0], px[0])
            else:
                rgb = (px[0], px[1], px[2])
            out.d[y][x] = rgb
        prev = cur
    return out


def from_png(path: str, w: int = ART_W, h: int = ART_H) -> PixelCanvas:
    """Load a PNG as pixel art (Pillow if available, stdlib otherwise)."""
    try:
        from PIL import Image
        with Image.open(path) as img:
            img = img.convert("RGB")
            out = PixelCanvas(img.width, img.height)
            px = img.load()
            for y in range(img.height):
                for x in range(img.width):
                    out.d[y][x] = px[x, y]
            return out
    except ImportError:
        return _decode_png_stdlib(path)
