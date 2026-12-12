#!/usr/bin/env python3
"""Draw the cat of the neofetch block and turn it into ASCII art.

    uv run --no-project --with pillow --with numpy --with fonttools --with brotli python scripts/ascii_art.py

Writes scripts/ascii-art.json, which build.py reads. The cat is drawn here from simple
shapes (a brightness map, a silhouette and a layer of lines that are always ink, such
as whiskers). Each character cell then gets the JetBrains Mono glyph whose blurred shape
is closest to that patch of the drawing, so outlines and stripes keep their direction.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "scripts" / "fonts" / "jetbrains-mono-latin-wght-normal.woff2"
OUT = ROOT / "scripts" / "ascii-art.json"

COLS = 48
CELL_W, CELL_H = 12, 21  # glyph raster per cell: advance 0.6 em at 20 px, line height 1.05 em
BASELINE = 16
BLUR = 2.0
# per theme: floor inside the silhouette, gamma, edge weight, gain
TONE = {"dark": (0.08, 1.4, 0.55, 1.1), "light": (0.06, 1.3, 0.55, 1.0)}
CHARSET = " .,:;'`\"-_~=+*^<>!?/\\|()[]{}#%&$@ocsxzCOSXZ08"

# drawing, in units of a 540 x 540 canvas
S = 4  # supersampling
FUR, LIGHT, STRIPE, DARK = 0.42, 0.8, 0.16, 0.0


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid"), 1, a)


def bezier(p, n=80):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t**3
        pts.append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
    return pts


def draw_cat() -> tuple[Image.Image, Image.Image, Image.Image]:
    size = 540 * S
    lum = Image.new("L", (size, size), 0)
    sil = Image.new("L", (size, size), 0)
    ink = Image.new("L", (size, size), 0)
    L, M, K = ImageDraw.Draw(lum), ImageDraw.Draw(sil), ImageDraw.Draw(ink)

    def sc(v):
        return [c * S for c in v]

    def shape(kind, box, tone, outline=True):
        getattr(L, kind)(sc(box), fill=round(tone * 255))
        if outline:
            getattr(M, kind)(sc(box), fill=255)

    def stroke(points, width, tone, to_sil=False):
        pts = [(x * S, y * S) for x, y in points]
        L.line(pts, fill=round(tone * 255), width=round(width * S), joint="curve")
        for x, y in pts[:: max(1, len(pts) - 1)]:
            r = width * S / 2
            L.ellipse((x - r, y - r, x + r, y + r), fill=round(tone * 255))
        if to_sil:
            M.line(pts, fill=255, width=round(width * S), joint="curve")
            for x, y in pts[:: max(1, len(pts) - 1)]:
                r = width * S / 2
                M.ellipse((x - r, y - r, x + r, y + r), fill=255)

    # tail, behind the body, curling up on the right, with darker rings
    tail = bezier([(320, 505), (470, 520), (520, 420), (448, 318)])
    for i, (x, y) in enumerate(tail):
        r = 19 - 5 * i / len(tail)
        tone = STRIPE if (i // 9) % 2 else FUR
        L.ellipse(sc((x - r, y - r, x + r, y + r)), fill=round(tone * 255))
        M.ellipse(sc((x - r, y - r, x + r, y + r)), fill=255)

    # body, haunches, chest
    shape("ellipse", (112, 250, 388, 535), FUR)
    shape("ellipse", (92, 380, 222, 535), FUR)
    shape("ellipse", (278, 380, 408, 535), FUR)
    for y in (330, 372, 414, 456):  # stripes on the flanks
        stroke(bezier([(104, y + 20), (120, y), (150, y - 6), (172, y + 4)]), 9, STRIPE)
        stroke(bezier([(396, y + 20), (380, y), (350, y - 6), (328, y + 4)]), 9, STRIPE)
    shape("ellipse", (192, 262, 308, 440), LIGHT)
    # front legs and paws
    shape("rounded_rectangle", (190, 380, 240, 528), FUR)
    shape("rounded_rectangle", (260, 380, 310, 528), FUR)
    stroke([(250, 400), (250, 525)], 5, DARK)
    shape("ellipse", (182, 498, 246, 536), LIGHT)
    shape("ellipse", (254, 498, 318, 536), LIGHT)
    for x in (204, 224, 276, 296):
        stroke([(x, 512), (x, 534)], 3.5, DARK)

    # head: ears, skull, cheek fluff
    for ear, inner in (([(124, 160), (132, 14), (228, 96)], [(146, 136), (148, 50), (204, 98)]),
                       ([(376, 160), (368, 14), (272, 96)], [(354, 136), (352, 50), (296, 98)])):
        L.polygon(sc([c for p in ear for c in p]), fill=round(FUR * 255))
        M.polygon(sc([c for p in ear for c in p]), fill=255)
        L.polygon(sc([c for p in inner for c in p]), fill=round(LIGHT * 255))
    shape("ellipse", (112, 80, 388, 300), FUR)
    shape("ellipse", (98, 160, 200, 298), FUR)
    shape("ellipse", (300, 160, 402, 298), FUR)
    # forehead "M" and cheek stripes
    for a, b in (((250, 88), (250, 128)), ((224, 94), (232, 130)), ((276, 94), (268, 130))):
        stroke([a, b], 8, STRIPE)
    for y in (206, 230):
        stroke([(104, y + 6), (150, y + 10)], 7, STRIPE)
        stroke([(396, y + 6), (350, y + 10)], 7, STRIPE)
    # muzzle
    shape("ellipse", (200, 212, 254, 266), LIGHT, outline=False)
    shape("ellipse", (246, 212, 300, 266), LIGHT, outline=False)
    shape("ellipse", (214, 250, 286, 286), LIGHT, outline=False)
    # eyes: dark rim, bright iris, slit pupil, highlight
    for cx in (194, 306):
        shape("ellipse", (cx - 40, 146, cx + 40, 206), DARK, outline=False)
        shape("ellipse", (cx - 33, 152, cx + 33, 200), 1.0, outline=False)
        shape("ellipse", (cx - 8, 152, cx + 8, 200), DARK, outline=False)
        shape("ellipse", (cx + 9, 160, cx + 18, 169), 1.0, outline=False)
    # nose and mouth
    L.polygon(sc([236, 214, 264, 214, 250, 230]), fill=round(0.7 * 255))
    stroke([(250, 230), (250, 242)], 4, DARK)
    stroke(bezier([(250, 242), (246, 252), (236, 254), (230, 247)]), 4, DARK)
    stroke(bezier([(250, 242), (254, 252), (264, 254), (270, 247)]), 4, DARK)

    # whiskers: ink in both themes, and they reach past the silhouette
    for dy, ey in ((-8, -26), (0, 2), (8, 30)):
        for side in (-1, 1):
            x0 = 250 + side * 44
            pts = bezier([(x0, 240 + dy), (x0 + side * 50, 236 + dy + ey * 0.3),
                          (x0 + side * 100, 236 + dy + ey * 0.8), (x0 + side * 150, 240 + dy + ey)])
            K.line([(x * S, y * S) for x, y in pts], fill=255, width=round(3.2 * S))
    return lum, sil, ink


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
        bank.append(blur(np.asarray(img, dtype=np.float32) / 255, BLUR))
    return chars, np.stack(bank)


def to_ascii(lum, sil, ink, chars, bank, mode: str) -> list[str]:
    floor, gamma, edge_w, gain = TONE[mode]
    box = Image.fromarray(np.maximum(np.asarray(sil), np.asarray(ink))).getbbox()
    lum, sil, ink = (im.crop(box) for im in (lum, sil, ink))
    rows = round(COLS * lum.height / lum.width * CELL_W / CELL_H)
    size = (COLS * CELL_W, rows * CELL_H)
    arr = lambda im: np.asarray(im.resize(size, Image.LANCZOS), dtype=np.float32) / 255  # noqa: E731
    lum, sil, ink = arr(lum), arr(sil), arr(ink)
    gy, gx = np.gradient(blur(lum * sil, 1.2))
    sy, sx = np.gradient(blur(sil, 1.2))
    edges = np.clip(np.hypot(gx, gy) * 10 + np.hypot(sx, sy) * 8, 0, 1)
    # ink is light on dark pages, dark on light pages
    tone = (lum if mode == "dark" else 1 - lum) ** gamma
    target = np.clip((floor + (1 - floor) * tone + edge_w * edges) * sil + ink, 0, 1)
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
    while out and not out[0].strip():
        out.pop(0)
    return out


def main() -> None:
    lum, sil, ink = draw_cat()
    chars, bank = glyph_bank()
    data = {"cols": COLS, **{m: to_ascii(lum, sil, ink, chars, bank, m) for m in ("dark", "light")}}
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("\n".join(data["dark"]))
    print(f"{len(data['dark'])} rows x {COLS} cols -> {OUT}")


if __name__ == "__main__":
    main()
