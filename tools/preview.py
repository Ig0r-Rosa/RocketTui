#!/usr/bin/env python3
"""Render a RocketTui frame to PNG (for visual testing without a TTY)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from tuilauncher_app.config import config_path, load_config  # noqa: E402
from tuilauncher_app.main import App, render_frame  # noqa: E402

FONT_PATH = "/usr/share/fonts/TTF/MesloLGMNerdFontMono-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/TTF/MesloLGMNerdFontMono-Bold.ttf"
CELL_W, CELL_H = 9, 18


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="132x40")
    ap.add_argument("--out", default="/tmp/opencode/rockettui-preview.png")
    ap.add_argument("--config")
    args = ap.parse_args()
    cols, rows = (int(x) for x in args.size.lower().split("x"))
    path = config_path(args.config)
    app = App(path, load_config(path))
    screen = render_frame(app, cols, rows)

    img = Image.new("RGB", (cols * CELL_W, rows * CELL_H), (18, 16, 26))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_PATH, 14)
    font_bold = ImageFont.truetype(FONT_BOLD, 14)
    for y, row in enumerate(screen.cells):
        for x, cell in enumerate(row):
            px, py = x * CELL_W, y * CELL_H
            if cell.ch == "▀":
                draw.rectangle((px, py, px + CELL_W - 1, py + CELL_H // 2 - 1), fill=cell.fg)
                draw.rectangle((px, py + CELL_H // 2, px + CELL_W - 1, py + CELL_H - 1), fill=cell.bg)
            else:
                draw.rectangle((px, py, px + CELL_W - 1, py + CELL_H - 1), fill=cell.bg)
                if cell.ch != " ":
                    draw.text((px, py - 1), cell.ch, font=font_bold if cell.bold else font, fill=cell.fg)
    img.save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()
