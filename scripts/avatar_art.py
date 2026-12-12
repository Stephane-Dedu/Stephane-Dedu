#!/usr/bin/env python3
"""Turn the GitHub avatar into the ASCII art of the neofetch block.

    uv run --no-project --with rembg --with onnxruntime --with pillow --with numpy \
        --with fonttools --with brotli python scripts/avatar_art.py avatar.jpg

Writes scripts/avatar-art.json, which build.py reads; run this again only when the
avatar changes. rembg cuts the person out of the background (u2net_human_seg model,
downloaded on first use). Each character cell then gets the JetBrains Mono glyph whose
shape is closest to that patch of the photo, not just the one with the closest
brightness, so hair and face keep their outlines.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "scripts" / "fonts" / "jetbrains-mono-latin-wght-normal.woff2"
OUT = ROOT / "scripts" / "avatar-art.json"

CELL_W, CELL_H = 12, 21  # glyph raster per cell: advance 0.6 em at 20 px, line height 1.05 em
BASELINE = 16  # baseline inside the cell, in raster pixels
COLS = 50
# tone curve per theme: floor inside the silhouette, gamma, edge weight, gain, cap
TONE = {"dark": (0.16, 1.25, 0.5, 1.1, 1.0), "light": (0.06, 1.9, 0.4, 1.05, 0.62)}
CROP, CROP_X = 0.8, 0.74  # keep the top of the figure and the middle of its width: head and shoulders
BLUR = 2.2
CHARSET = " .,:;'`\"-_~=+*^<>!?/\\|()[]{}#%&$@ocsxzCOSXZ08"


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid"), 1, a)


def glyph_bank() -> tuple[list[str], np.ndarray]:
    font = TTFont(FONT)
    font = instancer.instantiateVariableFont(font, {"wght": 500}, inplace=False)
    font.flavor = None
    buf = io.BytesIO()
    font.save(buf)
    pil = ImageFont.truetype(io.BytesIO(buf.getvalue()), 20)
    chars, bank = [], []
    for ch in CHARSET:
        img = Image.new("L", (CELL_W, CELL_H), 0)
        ImageDraw.Draw(img).text((0, BASELINE), ch, font=pil, fill=255, anchor="ls")
        chars.append(ch)
        # compare blurred shapes: plain pixel distance would always prefer the empty glyph
        bank.append(np.asarray(img.filter(ImageFilter.GaussianBlur(BLUR)), dtype=np.float32) / 255)
    return chars, np.stack(bank)


def cutout(photo: Image.Image) -> Image.Image:
    from rembg import new_session, remove

    return remove(photo, session=new_session("u2net_human_seg"), only_mask=True)


def art(photo: Image.Image, mask: Image.Image, chars: list[str], bank: np.ndarray, mode: str) -> list[str]:
    floor, gamma, edge_w, gain, cap = TONE[mode]
    x0, y0, x1, y1 = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
    cut = round((x1 - x0) * (1 - CROP_X) / 2)
    box = (x0 + cut, y0, x1 - cut, y0 + round((y1 - y0) * CROP))  # head and shoulders
    photo, mask = photo.crop(box), mask.crop(box)
    rows = round(COLS * photo.height / photo.width * CELL_W / CELL_H)
    size = (COLS * CELL_W, rows * CELL_H)
    gray = np.asarray(ImageOps.grayscale(photo).resize(size, Image.LANCZOS), dtype=np.float32) / 255
    alpha = np.asarray(mask.resize(size, Image.LANCZOS), dtype=np.float32) / 255
    # contrast from the head only (top half), so the black shirt does not flatten hair and face together
    head = gray[: size[1] // 2][alpha[: size[1] // 2] > 0.5]
    lo, hi = np.percentile(head, [4, 99])
    lum = np.clip((gray - lo) / (hi - lo), 0, 1)
    gy, gx = np.gradient(blur(gray, 1.2))
    edges = np.clip(np.hypot(gx, gy) * 18, 0, 1)
    # ink is light on dark pages, dark on light pages
    tone = (lum if mode == "dark" else 1 - lum) ** gamma * cap
    # the floor keeps the silhouette visible where the photo is flat (black shirt, dark hair)
    target = np.clip((floor + (1 - floor) * tone + edge_w * edges) * alpha, 0, 1)
    flat = bank.reshape(len(chars), -1)
    target = blur(target * flat.mean(1).max() * gain, BLUR * 0.6)
    out = []
    for r in range(rows):
        line = []
        for c in range(COLS):
            cell = target[r * CELL_H:(r + 1) * CELL_H, c * CELL_W:(c + 1) * CELL_W].reshape(-1)
            line.append(chars[int(((flat - cell) ** 2).sum(1).argmin())])
        out.append("".join(line).rstrip())
    while out and not out[-1].strip():
        out.pop()
    return out


def main() -> None:
    photo = Image.open(sys.argv[1]).convert("RGB")
    mask = cutout(photo)
    chars, bank = glyph_bank()
    data = {"cols": COLS, "dark": art(photo, mask, chars, bank, "dark"), "light": art(photo, mask, chars, bank, "light")}
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("\n".join(data["dark"]))
    print(f"{len(data['dark'])} rows x {COLS} cols -> {OUT}")


if __name__ == "__main__":
    main()
