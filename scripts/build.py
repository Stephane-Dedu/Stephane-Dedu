#!/usr/bin/env python3
"""Build the light and dark SVGs of the profile README, and the README itself.

    uv run --no-project --with fonttools --with brotli python scripts/build.py

Edit CONTENT below, run the command, commit README.md and assets/.

The look follows sdedu.cloud (see the sdedu-3d skill): one color for the void, cool
blue-white light, color only where it carries data (certification brands, status
dots), text on the page rather than in panels, hairline rows. The hero and the
project sculptures are 2D ports of the site's particle shapes (cloud, GPU, fissure).
The format follows GitSkins (https://github.com/Furina-he/gitskins): an 846px
canvas and a light and a dark file per image, swapped by <picture>.

Fonts (all SIL OFL, scripts/fonts): Eczar, JetBrains Mono, M PLUS Rounded 1c. Each
SVG embeds a subset, because GitHub shows SVGs through <img>, which cannot load
web fonts. Certification marks (scripts/cert-icons.json): AWS from Font Awesome
Free (CC BY 4.0), Terraform and Kubernetes from Simple Icons (CC0).
"""
from __future__ import annotations

import base64
import io
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "scripts" / "fonts"
OUT = ROOT / "assets"
ICONS = json.loads((ROOT / "scripts" / "cert-icons.json").read_text(encoding="utf-8"))
W = 846
TAU = math.tau

# --------------------------------------------------------------------------- content

CONTENT = {
    "name": "Stéphane Dedu",
    "role": "SRE / Cloud Engineer · Welcome to the Jungle",
    "certline": "CKA / CKS / AWS SAA / TFA",
    # (text, emphasized)
    "pitch": [("I came to infra from the application side. Today I work on ", False),
              ("Kubernetes on AWS, supply chain security and FinOps", True), (".", False)],
    "links": [  # id, label, url, arrow, primary
        ("cv", "CV", "https://cv.sdedu.cloud/public/en.pdf", "down", True),
        ("linkedin", "LinkedIn", "https://www.linkedin.com/in/st%C3%A9phane-dedu-14579a266/", "ne", False),
        ("site", "sdedu.cloud", "https://sdedu.cloud", "ne", False),
        ("blog", "blog", "https://sdedu.cloud/blog", "ne", False),
    ],
    "certs": [  # id, code, name, issuer, issued, icon, verify
        ("cks", "CKS", "Certified Kubernetes Security Specialist", "CNCF", "Jul 2026", "kubernetes",
         "https://www.credly.com/badges/ed54f617-6eb1-499a-8fcc-968e5a9b1686"),
        ("cka", "CKA", "Certified Kubernetes Administrator", "Linux Foundation", "Mar 2026", "kubernetes",
         "https://www.credly.com/badges/38edcc44-ba5c-4762-8b19-335f286b3a96"),
        ("saa", "SAA", "AWS Solutions Architect Associate", "AWS", "Jan 2026", "aws",
         "https://www.credly.com/badges/393932de-9587-40b5-96c7-9cdc582aebe1"),
        ("tfa", "TFA", "HashiCorp Terraform Associate (004)", "HashiCorp", "Jan 2026", "terraform",
         "https://www.credly.com/badges/99d7c8f1-d7e1-4326-abe1-4d5f0916b8a5"),
    ],
    "certs_next": "next: DOP-C02 · NCA-AIIO",
    "experience": [
        {
            "dates": "Sep 2026 - now",
            "current": True,
            "role": "Site Reliability Engineer",
            "org": "Welcome to the Jungle · Platform team, apprenticeship",
            "metrics": [
                ("$49k/yr", "savings found by the FinOps audit I led"),
                ("95%", "of AWS spend tagged, enforced in CI"),
                ("7.7M", "rows migrated to Dependency-Track v5, no maintenance window"),
                ("1.36 -> 1.37", "EKS upgrade I led, preprod then production"),
            ],
        },
        {
            "dates": "Oct 2025 - Sep 2026",
            "current": False,
            "role": "Backend & agentic developer",
            "org": "Swapn · apprenticeship",
            "metrics": [
                ("-40%", "AI inference cost on AWS Bedrock"),
                ("+30%", "deployment frequency after automating CI/CD"),
            ],
        },
    ],
    "projects": [
        {
            "id": "vllm",
            "shape": "gpu",
            "status": ("in progress", "wip"),
            "scope": "lab",
            "year": "2026",
            "title": "vLLM on EKS",
            "summary": "Running an LLM on an AWS GPU cluster as cleanly and reliably as I can, on a side-project budget.",
            "facts": [
                "~$10/month with tear-down, not ~$700 on-demand",
                "9 ADRs: every choice and what it costs",
                "EKS in Terraform, platform in GitOps with Argo CD",
            ],
            "url": "https://sdedu.cloud/projects/vllm-eks",
        },
        {
            "id": "fissure",
            "shape": "fissure",
            "status": ("live", "ok"),
            "scope": "production",
            "year": "2026",
            "title": "Fissure",
            "summary": "My mobile app's backend, moved off a public EC2 instance with every port open to ECS Fargate and Multi-AZ RDS in private subnets.",
            "facts": [
                "Compute from ~$30/month fixed to ~$8-15/month",
                "Rollbacks in minutes instead of a manual SSH session",
                "All of it in Terraform",
            ],
            "url": "https://sdedu.cloud/projects/fissure",
        },
    ],
    "toolbox": [
        ("platform", ["AWS", "EKS", "Terraform", "Terragrunt", "Argo CD", "Karpenter", "Helm"]),
        ("security", ["Dependency-Track", "Cloudflare Zero Trust", "OPA Gatekeeper", "Falco", "Trivy"]),
        ("finops & obs", ["CUR 2.0", "Athena", "Prometheus", "Grafana", "Datadog"]),
        ("code", ["Python", "FastAPI", "TypeScript", "Bash", "PostgreSQL"]),
    ],
    "footer": ("Paris · FR EN ES RO JA", "thanks for reading"),
    "sections": {  # id: (title, note)
        "certs": ("Certifications", "next: DOP-C02 · NCA-AIIO"),
        "impact": ("Impact", "2 roles · 2025 - now"),
        "projects": ("Projects", "case studies on sdedu.cloud"),
        "toolbox": ("Toolbox", ""),
    },
}

# --------------------------------------------------------------------------- themes
# Dark = the site's stage tokens; light = its blog light theme.

THEMES = {
    "dark": dict(bg="#0C0C0D", fg="#ECECEA", muted="#9A9A93", faint="#5E5E57", line="#26262A",
                 accent="#8197FF", ok="#3CCF7A", wip="#E8B85A", dot="#EDF2FF", shaft="#8094C2",
                 btn_line="#34343A", dark=True),
    "light": dict(bg="#F5F5F2", fg="#141414", muted="#66665F", faint="#A6A69F", line="#E0E0D9",
                  accent="#2B50F0", ok="#17924D", wip="#B7791F", dot="#1D2230", shaft="#9AA3B8",
                  btn_line="#D6D6CE", dark=False),
}

# --------------------------------------------------------------------------- fonts


class Face:
    def __init__(self, file: str, wght: int | None, family: str, cls: str, css: str, features: list[str]):
        font = TTFont(FONTS / file)
        if "fvar" in font:
            font = instancer.instantiateVariableFont(font, {"wght": wght}, inplace=False)
        buf = io.BytesIO()
        font.flavor = None
        font.save(buf)
        self.ttf = buf.getvalue()
        font = TTFont(io.BytesIO(self.ttf))
        self.upm = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.hmtx = font["hmtx"]
        self.family, self.wght, self.cls, self.css, self.features = family, wght, cls, css, features
        self._cache: dict[str, str] = {}

    def width(self, text: str, size: float, ls: float = 0) -> float:
        total = 0
        for ch in text:
            gid = self.cmap.get(ord(ch))
            if gid is None:
                sys.exit(f"glyph missing in {self.family} {self.wght}: {ch!r} (U+{ord(ch):04X}) in {text!r}")
            total += self.hmtx[gid][0]
        return total * size / self.upm + ls * len(text)

    def fontface(self, chars: set[str]) -> str:
        key = "".join(sorted(chars))
        if key not in self._cache:
            font = TTFont(io.BytesIO(self.ttf))
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = self.features
            opts.hinting = False
            opts.desubroutinize = True
            opts.name_IDs = [1, 2]
            sub = subset.Subsetter(opts)
            sub.populate(text=key + " ")
            sub.subset(font)
            out = io.BytesIO()
            font.flavor = "woff2"
            font.save(out)
            self._cache[key] = base64.b64encode(out.getvalue()).decode()
        return (f"@font-face{{font-family:'{self.family}';font-weight:{self.wght};"
                f"src:url(data:font/woff2;base64,{self._cache[key]}) format('woff2')}}")


MONO_STACK = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SERIF_STACK = "'Iowan Old Style',Georgia,'Times New Roman',serif"
ROUND_STACK = "ui-rounded,'SF Pro Rounded',system-ui,sans-serif"


def _serif(w, cls):
    return Face("eczar-latin-wght-normal.woff2", w, "SD Eczar", cls, f"font-family:'SD Eczar',{SERIF_STACK};font-weight:{w}", ["kern"])


DISPLAY = _serif(700, "d")  # titles
SEMI = _serif(600, "s")  # emphasis
READ = _serif(400, "r")  # running text (the site's Wremena falls back to a serif too)
MONO = Face("jetbrains-mono-latin-wght-normal.woff2", 400, "SD Mono", "m",
            f"font-family:'SD Mono',{MONO_STACK};font-weight:400;font-variant-ligatures:none", [])
MONOM = Face("jetbrains-mono-latin-wght-normal.woff2", 500, "SD Mono", "mm",
             f"font-family:'SD Mono',{MONO_STACK};font-weight:500;font-variant-ligatures:none", [])
ROUND = Face("m-plus-rounded-1c-latin-400-normal.woff2", 400, "SD Rounded", "o",
             f"font-family:'SD Rounded',{ROUND_STACK};font-weight:400", ["kern"])
ROUNDM = Face("m-plus-rounded-1c-latin-500-normal.woff2", 500, "SD Rounded", "om",
              f"font-family:'SD Rounded',{ROUND_STACK};font-weight:500", ["kern"])
FACES = (DISPLAY, SEMI, READ, MONO, MONOM, ROUND, ROUNDM)

# --------------------------------------------------------------------------- svg helpers


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def f(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


class Svg:
    def __init__(self, w: float, h: float, label: str):
        self.w, self.h, self.label = w, h, label
        self.body: list[str] = []
        self.defs: list[str] = []
        self.css: list[str] = []
        self.used: dict[Face, set[str]] = defaultdict(set)
        self.canvas: tuple[float, float] | None = None  # (canvas width, x offset) for a tile in a row

    def add(self, *parts: str) -> None:
        self.body.extend(parts)

    def style(self, css: str) -> None:
        if css not in self.css:
            self.css.append(css)

    def text(self, x, y, s, face, size, fill, anchor="start", ls=0.0, extra="") -> float:
        full = face.width(s, size, ls)
        if anchor == "start" and s != s.lstrip(" "):  # renderers may drop leading spaces: move x instead
            x += face.width(s[: len(s) - len(s.lstrip(" "))], size, ls)
        s = s.strip(" ")
        self.used[face].update(s)
        attrs = f'x="{f(x)}" y="{f(y)}" class="{face.cls}" font-size="{f(size)}" fill="{fill}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if ls:
            attrs += f' letter-spacing="{f(ls)}"'
        self.body.append(f"<text {attrs}{extra}>{esc(s)}</text>")
        return full

    def render(self) -> str:
        fonts = "".join(face.fontface(chars) for face, chars in self.used.items())
        classes = "text{white-space:pre}" + "".join(f".{fc.cls}{{{fc.css}}}" for fc in FACES)
        motion = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        style = f"<style>{fonts}{classes}{''.join(self.css)}{motion}</style>"
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        w, body = self.w, "".join(self.body)
        if self.canvas:
            w, dx = self.canvas
            body = f'<g transform="translate({f(dx)} 0)">{body}</g>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(w)} {f(self.h)}" role="img" aria-label="{esc(self.label)}">'
                f"<title>{esc(self.label)}</title>{style}{defs}{body}</svg>")


def slot(i: int, n: int, gap: float) -> tuple[float, float, float]:
    """Canvas width, x offset and tile width so that n images at 100/n % each, with no
    whitespace between them, fill the 846px row with equal gaps and flush outer edges."""
    tile = (W - (n - 1) * gap) / n
    return W / n, i * (tile + gap - W / n), tile


def wrap(text: str, face: Face, size: float, maxw: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}" if cur else word
        if face.width(trial, size) <= maxw:
            cur = trial
        else:
            if not cur:
                sys.exit(f"word too long for {maxw}px: {word!r}")
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def wrap_runs(runs, size, maxw):
    """runs: [(text, face, color)] -> lines of [(word, face, color, x)]"""
    words, pending = [], False
    for text, face, color in runs:
        for k, part in enumerate(text.split(" ")):
            if part:
                words.append((part, face, color, k > 0 or pending))
            pending = False
        pending = text.endswith(" ")
    lines, cur, x = [], [], 0.0
    for word, face, color, spaced in words:
        gap = face.width(" ", size) if (cur and spaced) else 0
        w = face.width(word, size)
        if cur and x + gap + w > maxw:
            lines.append(cur)
            cur, x, gap = [], 0.0, 0
        cur.append((word, face, color, x + gap))
        x += gap + w
    lines.append(cur)
    return lines


def arrow(kind: str, x, y, color, s=6.5, sw=1.3) -> str:
    """Hand-drawn arrows (the fonts' Latin subsets have no arrow glyphs). (x, y): left end, mid height."""
    if kind == "ne":
        d = f"M{f(x)} {f(y + s / 2)} L{f(x + s)} {f(y - s / 2)} M{f(x + s * 0.3)} {f(y - s / 2)} H{f(x + s)} V{f(y + s * 0.2)}"
    elif kind == "down":
        d = f"M{f(x + s / 2)} {f(y - s / 2 - 1)} V{f(y + s / 2 + 1)} M{f(x)} {f(y + 0.5)} L{f(x + s / 2)} {f(y + s / 2 + 1)} L{f(x + s)} {f(y + 0.5)}"
    else:  # right
        d = f"M{f(x)} {f(y)} H{f(x + s * 1.6)} M{f(x + s * 1.6 - 3.5)} {f(y - 3.5)} L{f(x + s * 1.6)} {f(y)} L{f(x + s * 1.6 - 3.5)} {f(y + 3.5)}"
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'


PULSE = (".pulse{transform-box:fill-box;transform-origin:center;animation:pulse 2.6s ease-out infinite}"
         "@keyframes pulse{0%{transform:scale(1);opacity:.6}80%,100%{transform:scale(2.8);opacity:0}}")


def status_dot(svg: Svg, cx, cy, color, r=3.0, pulse=False) -> None:
    if pulse:
        svg.style(PULSE)
        svg.add(f'<circle class="pulse" cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{color}"/>')
    svg.add(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{color}"/>')


def hline(svg: Svg, x1, x2, y, color) -> None:
    svg.add(f'<path d="M{f(x1)} {f(y + .5)} H{f(x2)}" stroke="{color}"/>')


# --------------------------------------------------------------------------- particle sculptures (ports of src/stage/shapes.ts)


def rng(seed: int):
    s = seed & 0xFFFFFFFF

    def r() -> float:
        nonlocal s
        s = (s + 0x6D2B79F5) & 0xFFFFFFFF
        t = s
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296

    return r


def sample(pts: list, n: int) -> list:
    return pts if len(pts) <= n else [pts[int(k * len(pts) / n)] for k in range(n)]


def box(pts, r, count, cx, cy, cz, w, h, d, shade=0.5, edge=0.35):
    faces = [(w * h, 0), (w * h, 1), (w * d, 2), (w * d, 3), (h * d, 4), (h * d, 5)]
    total = sum(a for a, _ in faces)
    for _ in range(count):
        u, v = r() - 0.5, r() - 0.5
        if r() < edge:
            if r() < 0.5:
                u = math.copysign(0.5, u)
            else:
                v = math.copysign(0.5, v)
        pick, face = r() * total, 0
        for area, fc in faces:
            pick -= area
            if pick <= 0:
                face = fc
                break
        s = shade
        if face == 0:
            x, y, z = u * w, v * h, d / 2
        elif face == 1:
            x, y, z, s = u * w, v * h, -d / 2, s * 0.7
        elif face == 2:
            x, y, z, s = u * w, h / 2, v * d, min(1, s * 1.35)
        elif face == 3:
            x, y, z, s = u * w, -h / 2, v * d, s * 0.5
        elif face == 4:
            x, y, z, s = w / 2, u * h, v * d, s * 0.85
        else:
            x, y, z, s = -w / 2, u * h, v * d, s * 0.85
        pts.append((cx + x, cy + y, cz + z, s))


def cloud_shape(n: int) -> list:
    r = rng(11)
    puffs = []
    for _ in range(26):
        a = r() * TAU
        d = math.sqrt(r()) * 1.45
        rad = 0.45 + r() * 0.55 * (1 - d / 2.2)
        puffs.append((math.cos(a) * d * 1.3, 1.6 + rad * 0.6 + r() * 0.35 * (1.6 - d), math.sin(a) * d * 0.75, rad))
    puffs += [(0, 2.15, 0, 0.95), (-0.7, 2, 0.1, 0.8), (0.75, 2.05, -0.1, 0.85), (0.2, 2.6, 0, 0.7)]
    base, pts = 1.25, []
    for _ in range(int(n * 2.2)):
        px, py, pz, pr = puffs[int(r() * len(puffs))]
        u, t = r() * 2 - 1, r() * TAU
        rr = pr * (1 if r() < 0.8 else r() ** (1 / 3))
        s = math.sqrt(1 - u * u)
        x, y, z = px + rr * s * math.cos(t), py + rr * u, pz + rr * s * math.sin(t)
        if y < base:
            if r() < 0.85:
                continue
            y = base + r() * 0.04
        inside = any((x - qx) ** 2 + (y - qy) ** 2 + (z - qz) ** 2 < (qr * 0.92) ** 2
                     for qx, qy, qz, qr in puffs if not (qr == pr and qx == px))
        if inside and r() < 0.9:
            continue
        pts.append((x, y, z, min(1, 0.25 + (y - base) * 0.55 + u * 0.2)))
    return sample(pts, n)


def fissure_shape(n: int) -> list:
    r = rng(101)
    Wd, H, D = 1.3, 3.1, 0.55
    pts = []

    def crack(y):
        return 0.08 * math.sin(y * 7.1) + 0.12 * math.sin(y * 2.3 + 1) + 0.05 * math.sin(y * 17)

    for _ in range(n * 2):
        y = r() * H
        cut = crack(y)
        side = -1 if r() < 0.5 else 1
        gap = 0.07 + y * 0.035
        face = r()
        if face < 0.55:
            x = -Wd / 2 + r() * (Wd / 2 + cut) if side < 0 else cut + r() * (Wd / 2 - cut)
            z = (0.5 if r() < 0.6 else -0.5) * D
            s = 0.65 if z > 0 else 0.4
        elif face < 0.75:
            x, z, s = cut, (r() - 0.5) * D, 1.15  # the crack walls, lit from inside: runs hot
        else:
            x, z, s = side * (Wd / 2), (r() - 0.5) * D, 0.5
        lean = side * (gap + y * 0.02)
        pts.append((x + lean, y + 0.05, z, s))
    box(pts, r, round(n * 0.12), 0, 0.03, 0, Wd * 1.5, 0.06, D * 1.8, 0.45, 0.6)
    return sample(pts, n)


def gpu_shape(n: int) -> list:
    r = rng(202)
    L, H, T = 3.3, 1.32, 0.48
    front, x0 = T / 2, -L / 2 + 0.1
    fans = [(-0.58, 0.52), (0.82, 0.52)]
    card = []

    def in_fan(x, y):
        return any(math.hypot(x - fx, y) < fr + 0.015 for fx, fr in fans)

    for _ in range(int(n * 0.42)):
        x, y = x0 + r() * (L / 2 - x0), (r() - 0.5) * H
        if r() < 0.22:
            if r() < 0.5:
                y = math.copysign(H / 2, y)
            else:
                x = x0 if r() < 0.5 else L / 2
        if in_fan(x, y):
            continue
        edge = abs(y) > H / 2 - 0.01 or x <= x0 + 0.01 or x >= L / 2 - 0.01
        card.append((x, y, front, 0.95 if edge else 0.55))
    for _ in range(int(n * 0.04)):  # light bar: runs hot
        card.append((0.05 + r() * (L / 2 - 0.3), H / 2 - 0.075 + (r() - 0.5) * 0.02, front + 0.004, 1.2))
    for fx, fr in fans:
        for _ in range(int(n * 0.035)):
            a, rr = r() * TAU, fr + (r() - 0.5) * 0.025
            card.append((fx + math.cos(a) * rr, math.sin(a) * rr, front, 1))
        for _ in range(int(n * 0.1)):
            blade, t, u = int(r() * 9), r(), r() - 0.5
            rr = 0.14 + t * (fr - 0.19)
            a = blade / 9 * TAU + t * 0.95 + u * 0.36
            card.append((fx + math.cos(a) * rr, math.sin(a) * rr, front - 0.07 + u * 0.05, 0.8 + 0.15 * t))
        for _ in range(int(n * 0.025)):
            a = r() * TAU
            rr = 0.135 if r() < 0.35 else math.sqrt(r()) * 0.13
            card.append((fx + math.cos(a) * rr, math.sin(a) * rr, front - 0.035, 1 if rr > 0.13 else 0.7))
    for _ in range(int(n * 0.12)):
        x = x0 + 0.08 + int(r() * 52) * ((L / 2 - x0 - 0.16) / 52)
        top = r() < 0.7
        card.append((x, (1 if top else -1) * (H / 2 - r() * 0.05), -T / 2 + 0.06 + r() * (T - 0.1), 0.75 if top else 0.45))
    for _ in range(int(n * 0.08)):
        card.append((x0 + r() * (L / 2 - x0), (r() - 0.5) * H, -T / 2, 0.38))
    for _ in range(int(n * 0.03)):
        card.append((L / 2, (r() - 0.5) * H, (r() - 0.5) * T, 0.5))
    for _ in range(int(n * 0.05)):  # board and gold fingers
        x, y = x0 + r() * (L / 2 - x0 - 0.05), -H / 2 - r() * 0.09
        finger = -1.1 < x < 0.45 and y < -H / 2 - 0.03
        if finger and int((x + 1.1) * 38) % 2 == 1:
            continue
        card.append((x, y, -T / 2 + 0.05, 1.15 if finger else 0.5))
    box(card, r, round(n * 0.025), L / 2 - 0.55, H / 2 + 0.07, -0.04, 0.34, 0.14, 0.2, 0.65, 0.6)
    tilt = -0.1
    ct, st = math.cos(tilt), math.sin(tilt)
    return sample([(x, 1.72 + y * ct - z * st, y * st + z * ct, s) for x, y, z, s in card], n)


def project_points(pts, yaw, pitch, dist, scale, cx, cy, y_mid=1.6):
    cyw, syw, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    out = []
    for x, y, z, s in pts:
        x1, z1 = x * cyw - z * syw, x * syw + z * cyw
        y0 = y - y_mid
        y1, z2 = y0 * cp - z1 * sp, y0 * sp + z1 * cp
        k = dist / (dist - z2)
        out.append((cx + x1 * k * scale, cy - y1 * k * scale, z2, s, k))
    return out


def draw_points(svg: Svg, t: dict, proj, size=1.0, twinkle=0) -> tuple[float, float, float, float]:
    """Dots as zero-length round-capped subpaths, grouped by size and opacity. Returns the bbox."""
    zs = [p[2] for p in proj]
    zmin, zmax = min(zs), max(zs)
    groups: dict[tuple[float, float], list[str]] = defaultdict(list)
    glow: list[str] = []
    tw: list[str] = []
    for i, (x, y, z, s, k) in enumerate(proj):
        depth = (z - zmin) / ((zmax - zmin) or 1)
        lit = min(s, 1.0)
        if t["dark"]:
            op = (0.16 + 0.7 * lit) * (0.55 + 0.45 * depth)
        else:
            op = (0.12 + 0.55 * lit) * (0.6 + 0.4 * depth)
        d = (0.9 + 0.9 * lit) * k * size
        key = (round(d * 4) / 4, round(min(op, 1) * 10) / 10)
        seg = f"M{f(x)} {f(y)}h0"
        if twinkle and i % twinkle == 0 and s > 0.6:
            tw.append(seg)
        else:
            groups[key].append(seg)
        if s > 1 and t["dark"]:
            glow.append(seg)
    for (d, op), segs in sorted(groups.items()):
        svg.add(f'<path d="{"".join(segs)}" stroke="{t["dot"]}" stroke-width="{d}" stroke-opacity="{op}" stroke-linecap="round"/>')
    if glow:
        svg.add(f'<path d="{"".join(glow)}" stroke="{t["dot"]}" stroke-width="{f(5 * size)}" stroke-opacity="0.12" stroke-linecap="round"/>',
                f'<path d="{"".join(glow)}" stroke="#FFFFFF" stroke-width="{f(2 * size)}" stroke-opacity="0.9" stroke-linecap="round"/>')
    if tw:
        svg.style(".tw{animation:tw 3.2s ease-in-out infinite}.tw2{animation-delay:-1.6s}"
                  "@keyframes tw{0%,100%{stroke-opacity:.25}50%{stroke-opacity:1}}")
        half = len(tw) // 2
        for cls, segs in (("tw", tw[:half]), ("tw tw2", tw[half:])):
            if segs:
                svg.add(f'<path class="{cls}" d="{"".join(segs)}" stroke="{t["dot"]}" stroke-width="{f(2.2 * size)}" stroke-linecap="round"/>')
    xs, ys = [p[0] for p in proj], [p[1] for p in proj]
    return min(xs), min(ys), max(xs), max(ys)


def leader(svg: Svg, t: dict, x, y, label: str, direction: int, rise=30, run=70) -> None:
    """The site's readout: a 1px line up at 45 degrees, then out, then the label."""
    lw = MONO.width(label, 10.5)
    end = x + direction * (rise + run + 8 + lw)
    if end > svg.w - 14 or end < 14:
        direction = -direction
    x1, y1 = x + direction * rise, y - rise
    x2 = x1 + direction * run
    col = "rgb(231,233,237)" if t["dark"] else t["fg"]
    svg.add(f'<path d="M{f(x)} {f(y)} L{f(x1)} {f(y1)} H{f(x2)}" fill="none" stroke="{col}" stroke-opacity="0.45"/>',
            f'<circle cx="{f(x)}" cy="{f(y)}" r="1.8" fill="{col}" fill-opacity="0.8"/>')
    svg.text(x2 + direction * 8, y1 + 3.5, label, MONO, 10.5, t["fg"], anchor="start" if direction > 0 else "end")


def floor_glow(svg: Svg, t: dict, cx, cy, rx, ry, gid="fl") -> None:
    svg.defs.append(f'<radialGradient id="{gid}"><stop offset="0" stop-color="{t["shaft"]}" stop-opacity="{0.22 if t["dark"] else 0.18}"/>'
                    f'<stop offset="1" stop-color="{t["shaft"]}" stop-opacity="0"/></radialGradient>')
    svg.add(f'<ellipse cx="{f(cx)}" cy="{f(cy)}" rx="{f(rx)}" ry="{f(ry)}" fill="url(#{gid})"/>')


# --------------------------------------------------------------------------- hero


def hero(t: dict) -> Svg:
    c = CONTENT
    x0, text_w = 44, 410
    pitch = wrap_runs([(s, SEMI if em else READ, t["fg"] if em else t["muted"]) for s, em in c["pitch"]], 19, text_w)
    py0 = 232
    H = max(330, py0 + (len(pitch) - 1) * 27 + 52)
    label = (f"{c['name']}. {c['role']}. Certified {c['certline'].replace(' / ', ', ')}. "
             + "".join(s for s, _ in c["pitch"]))
    svg = Svg(W, H, label)
    svg.add(f'<rect width="{W}" height="{H}" rx="8" fill="{t["bg"]}"/>')

    # the room, right side: shaft of light, floor grid, cloud, rain, dust
    cx, horizon = 662, H - 74
    if t["dark"]:
        svg.defs.append(f'<linearGradient id="shaft" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["shaft"]}" stop-opacity="0.16"/>'
                        f'<stop offset="1" stop-color="{t["shaft"]}" stop-opacity="0"/></linearGradient>')
        svg.add(f'<path d="M{cx - 70} 0 H{cx + 70} L{cx + 140} {horizon + 40} H{cx - 140} Z" fill="url(#shaft)"/>')
    # the floor fades out toward the horizon and away from the light, so it never runs under the text
    svg.defs.append(f'<radialGradient id="fade" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{H}" r="300">'
                    '<stop offset="0" stop-color="#fff"/><stop offset="0.45" stop-color="#fff" stop-opacity="0.8"/>'
                    '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
                    f'<mask id="floor"><rect x="0" y="{horizon}" width="{W}" height="{H - horizon}" fill="url(#fade)"/></mask>')
    grid = []
    for k in range(1, 7):  # horizontal lines, closer together toward the horizon
        y = horizon + (H - horizon) * (k / 6) ** 1.6
        grid.append(f"M{cx - 330} {f(y)} H{W}")
    for k in range(-9, 10):
        grid.append(f"M{f(cx + k * 14)} {horizon} L{f(cx + k * 95)} {H}")
    svg.add(f'<path d="{" ".join(grid)}" stroke="{t["line"] if not t["dark"] else "#2A2D36"}" fill="none" mask="url(#floor)"/>')
    floor_glow(svg, t, cx, horizon + 22, 150, 26)

    proj = project_points(cloud_shape(1700), yaw=0.35, pitch=0.12, dist=9, scale=58, cx=cx, cy=112, y_mid=2.25)
    bx0, by0, bx1, by1 = draw_points(svg, t, proj, size=1.0, twinkle=23)
    r = rng(5)
    drops = []  # rain from the cloud base to the floor
    for _ in range(34):
        dx = bx0 + 30 + r() * (bx1 - bx0 - 60)
        dy = by1 - 12 + r() * 10
        dur = 1.6 + r() * 1.6
        drops.append(f'<path class="rain" d="M{f(dx)} {f(dy)} v5" style="animation-duration:{f(dur)}s;animation-delay:-{f(r() * dur)}s"/>')
    fall = horizon + 10 - by1
    svg.style(f".rain{{animation:rain 2s linear infinite;opacity:0}}"
              f"@keyframes rain{{0%{{transform:translateY(0);opacity:0}}15%{{opacity:.8}}100%{{transform:translateY({f(fall)}px);opacity:0}}}}")
    svg.add(f'<g stroke="{t["dot"]}" stroke-width="1" stroke-linecap="round">{"".join(drops)}</g>')
    dust = []
    for _ in range(70):
        dx, dy = 470 + r() * 370, 20 + r() * (horizon - 20)
        dust.append(f"M{f(dx)} {f(dy)}h0")
    svg.add(f'<path d="{"".join(dust)}" stroke="{t["dot"]}" stroke-width="1.3" stroke-opacity="{0.35 if t["dark"] else 0.25}" stroke-linecap="round"/>')
    top = min(proj, key=lambda p: p[1] - 0.3 * p[0])
    leader(svg, t, top[0] + 6, top[1] + 4, "sdedu.cloud", +1, rise=22, run=28)

    # text, left
    svg.text(x0, 78, "~", MONO, 12, t["accent"])
    svg.text(x0 + MONO.width("~ ", 12), 78, "$ whoami", MONO, 12, t["muted"])
    nw = svg.text(x0 - 3, 136, c["name"], DISPLAY, 58, t["fg"], ls=-1.2)
    assert x0 + nw < bx0 - 12 and by0 > 8, (nw, bx0, by0)
    svg.text(x0, 170, c["role"], MONO, 13, t["muted"])
    svg.text(x0, 191, c["certline"], MONO, 11, t["faint"])
    for li, line in enumerate(pitch):
        for word, face, color, x in line:
            svg.text(x0 + x, py0 + li * 27, word, face, 19, color)
    return svg


# --------------------------------------------------------------------------- buttons and section headers


def button(t: dict, lab: str, kind: str, primary: bool) -> Svg:
    size, h = 13, 34
    tw = MONOM.width(lab, size)
    w = math.ceil(14 + tw + 8 + 7 + 14)
    svg = Svg(w, h, lab)
    if primary:
        svg.add(f'<rect width="{w}" height="{h}" rx="6" fill="{t["fg"]}"/>')
        ink = t["bg"]
    else:
        svg.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="5.5" fill="none" stroke="{t["btn_line"]}"/>')
        ink = t["fg"]
    svg.text(14, 21.5, lab, MONOM, size, ink)
    svg.add(arrow(kind, 14 + tw + 8, 17, ink, s=6.5, sw=1.4))
    return svg


def section(t: dict, key: str) -> Svg:
    title, note = CONTENT["sections"][key]
    svg = Svg(W, 64, title + (f". {note}" if note else ""))
    svg.text(0, 44, title, DISPLAY, 30, t["fg"], ls=-0.5)
    if note:
        svg.text(W, 44, note, MONO, 11, t["muted"], anchor="end")
    hline(svg, 0, W, 59, t["line"])
    return svg


# --------------------------------------------------------------------------- certifications


def cert(t: dict, i: int, n: int) -> Svg:
    _, code, name, issuer, issued, icon, _ = CONTENT["certs"][i]
    cw, dx, w = slot(i % 2, 2, 28)
    h = 78
    svg = Svg(w, h, f"{name}, {issuer}, {issued}. Verify on Credly.")
    svg.canvas = (cw, dx)
    hline(svg, 0, w, h - 1, t["line"])
    ic = ICONS[icon]
    vb = [float(v) for v in ic["viewBox"].split()]
    iw = 26 if icon != "aws" else 30
    ih = iw * vb[3] / vb[2]
    ix, iy = 6 + (30 - iw) / 2, h / 2 - ih / 2
    inner = "".join(f'<path d="{d}"/>' for d in ic["paths"])
    if icon == "kubernetes":
        inner = '<circle cx="12" cy="12" r="8" fill="#fff"/>' + inner
    svg.add(f'<svg x="{f(ix)}" y="{f(iy)}" width="{f(iw)}" height="{f(ih)}" viewBox="{ic["viewBox"]}" '
            f'fill="{ICONS["_colors"][icon]}" opacity="0.92">{inner}</svg>')
    nw = svg.text(54, 35, name, ROUNDM, 15.5, t["fg"])
    svg.text(54, 56, f"{issuer} · {issued}", ROUND, 13, t["muted"])
    cwid = svg.text(w - 4, 41, code, MONO, 11.5, t["muted"], anchor="end", ls=0.3)
    assert 54 + nw < w - 4 - cwid - 14, (name, nw)
    return svg


# --------------------------------------------------------------------------- impact (experience as numbers)


def metric_value(svg: Svg, x, y, value: str, t: dict, size=30) -> float:
    if " -> " in value:
        left, right = value.split(" -> ")
        x1 = x + svg.text(x, y, left, DISPLAY, size, t["faint"], ls=-0.4)
        svg.add(arrow("right", x1 + 6, y - size * 0.32, t["faint"], s=8, sw=1.6))
        return x1 + 26 + svg.text(x1 + 26, y, right, DISPLAY, size, t["fg"], ls=-0.4) - x
    return svg.text(x, y, value, DISPLAY, size, t["fg"], ls=-0.4)


def impact(t: dict) -> Svg:
    entries = CONTENT["experience"]
    x_body, gap = 200, 22
    ncol = max(len(e["metrics"]) for e in entries)
    colw = (W - x_body - (ncol - 1) * gap) / ncol
    lab_size, lab_lh = 12.5, 17
    laid, y = [], 0
    for e in entries:
        labels = [wrap(lab, ROUND, lab_size, colw - 6) for _, lab in e["metrics"]]
        assert max(len(lb) for lb in labels) <= 3, labels
        mtop = y + 84
        bottom = mtop + 52 + (max(len(lb) for lb in labels) - 1) * lab_lh + 30
        laid.append((e, y, mtop, labels))
        y = bottom
    h = y + 1
    label = " ".join(f"{e['role']}, {e['org']}, {e['dates']}: "
                     + "; ".join(f"{v.replace(' -> ', ' to ')} {lab}" for v, lab in e["metrics"]) + "." for e in entries)
    svg = Svg(W, h, label)
    for e, y0, mtop, labels in laid:
        if y0:
            hline(svg, 0, W, y0, t["line"])
        svg.text(0, y0 + 40, e["dates"], MONO, 11.5, t["muted"])
        if e["current"]:
            status_dot(svg, 4, y0 + 58, t["ok"], r=3, pulse=True)
            svg.text(14, y0 + 62, "current", MONO, 11, t["ok"])
        svg.text(x_body, y0 + 42, e["role"], DISPLAY, 24, t["fg"], ls=-0.4)
        svg.text(x_body, y0 + 64, e["org"], ROUND, 14, t["muted"])
        for j, ((val, _), lines) in enumerate(zip(e["metrics"], labels)):
            mx = x_body + j * (colw + gap)
            vw = metric_value(svg, mx, mtop + 30, val, t)
            assert vw < colw, (val, vw)
            for li, line in enumerate(lines):
                svg.text(mx, mtop + 52 + li * lab_lh, line, ROUND, lab_size, t["muted"])
    hline(svg, 0, W, h - 1, t["line"])
    return svg


# --------------------------------------------------------------------------- projects


def project(t: dict, i: int) -> Svg:
    p = CONTENT["projects"][i]
    n = len(CONTENT["projects"])
    text_w, sculpt_right = 440, i % 2 == 0
    x0 = 0 if sculpt_right else W - text_w
    summary = wrap(p["summary"], READ, 16.5, text_w)
    facts = [wrap(fact, ROUNDM, 14.5, text_w - 26) for fact in p["facts"]]
    y_sum = 104
    y_rule = y_sum + (len(summary) - 1) * 24 + 22
    y = y_rule + 32
    fact_pos = []
    for lines in facts:
        fact_pos.append(y)
        y += len(lines) * 21 + 6
    y_link = y + 22
    h = y_link + 18
    label = (f"{i + 1:02d} / {n:02d}, {p['status'][0]}, {p['scope']}, {p['year']}. {p['title']}. {p['summary']} "
             + " ".join(f"{fc}." for fc in p["facts"]) + " Read the case study.")
    svg = Svg(W, h, label)

    # sculpture on the other side
    scx = W - (W - text_w) / 2 + 10 if sculpt_right else (W - text_w) / 2 - 10
    shape = {"gpu": gpu_shape, "fissure": fissure_shape}[p["shape"]]
    if p["shape"] == "gpu":
        proj = project_points(shape(1600), yaw=-0.55, pitch=0.18, dist=8, scale=88, cx=scx, cy=h / 2 - 6, y_mid=1.72)
    else:
        proj = project_points(shape(1200), yaw=0.5, pitch=0.12, dist=8, scale=62, cx=scx, cy=h / 2 - 8, y_mid=1.55)
    floor_glow(svg, t, scx, max(pp[1] for pp in proj) + 6, 150, 18, gid=f"fl{i}")
    bx0, by0, bx1, by1 = draw_points(svg, t, proj, size=1.0, twinkle=31)
    top = min(proj, key=lambda q: q[1])
    direction = 1 if sculpt_right else -1
    leader(svg, t, top[0], top[1] + 2, f"{i + 1:02d} · {p['title']}", direction, rise=24, run=40)

    # text
    x = x0
    x += svg.text(x, 26, f"{i + 1:02d} / {n:02d}", MONO, 11.5, t["fg"]) + 16
    status, tone = p["status"]
    status_dot(svg, x + 3, 22, t[tone], r=3, pulse=tone == "wip")
    x += 12
    x += svg.text(x, 26, status, MONO, 11.5, t["muted"]) + 16
    x += svg.text(x, 26, p["scope"], MONO, 11.5, t["muted"]) + 16
    svg.text(x, 26, p["year"], MONO, 11.5, t["muted"])
    svg.text(x0 - 2, 72, p["title"], DISPLAY, 36, t["fg"], ls=-0.8)
    for li, line in enumerate(summary):
        svg.text(x0, y_sum + li * 24, line, READ, 16.5, t["muted"])
    hline(svg, x0, x0 + text_w, y_rule, t["line"])
    for lines, fy in zip(facts, fact_pos):
        svg.add(f'<path d="M{f(x0)} {f(fy - 5)} h12" stroke="{t["accent"]}"/>')
        for li, line in enumerate(lines):
            svg.text(x0 + 26, fy + li * 21, line, ROUNDM, 14.5, t["fg"])
    lw = svg.text(x0, y_link, "read the case study", MONOM, 12.5, t["fg"])
    svg.add(arrow("right", x0 + lw + 8, y_link - 4.5, t["fg"], s=7, sw=1.4))
    assert (bx1 < W - 2 and bx0 > x0 + text_w + 10) if sculpt_right else (bx0 > 2 and bx1 < x0 - 10), (bx0, bx1)
    return svg


# --------------------------------------------------------------------------- toolbox and footer


def toolbox(t: dict) -> Svg:
    rows = CONTENT["toolbox"]
    rh = 44
    h = len(rows) * rh + 1
    svg = Svg(W, h, "Toolbox. " + " ".join(f"{lab}: {', '.join(items)}." for lab, items in rows))
    for k, (lab, items) in enumerate(rows):
        y = k * rh
        if k:
            hline(svg, 0, W, y, t["line"])
        svg.text(0, y + 27, lab, MONO, 11.5, t["muted"])
        x = 200
        for j, item in enumerate(items):
            if j:
                x += svg.text(x, y + 27, " · ", MONO, 13, t["faint"])
            x += svg.text(x, y + 27, item, MONO, 13, t["fg"])
        assert x < W, (lab, x)
    hline(svg, 0, W, h - 1, t["line"])
    return svg


def footer(t: dict) -> Svg:
    left, right = CONTENT["footer"]
    h = 170
    svg = Svg(W, h, f"Contact: sdedu.cloud. {left}.")
    r = rng(9)
    drops = []  # light rain, as in the site's contact block
    for _ in range(40):
        dx, dy = 470 + r() * 370, r() * 40
        dur = 2.2 + r() * 1.8
        drops.append(f'<path class="rain" d="M{f(dx)} {f(dy)} v5" style="animation-duration:{f(dur)}s;animation-delay:-{f(r() * dur)}s"/>')
    svg.style(".rain{animation:rain 2s linear infinite;opacity:0}"
              "@keyframes rain{0%{transform:translateY(0);opacity:0}15%{opacity:.7}100%{transform:translateY(96px);opacity:0}}")
    svg.add(f'<g stroke="{t["dot"]}" stroke-width="1" stroke-linecap="round">{"".join(drops)}</g>')
    svg.text(0, 46, "contact", MONO, 11.5, t["muted"])
    svg.text(-3, 104, "sdedu.cloud", DISPLAY, 54, t["fg"], ls=-1.2)
    hline(svg, 0, W, 128, t["line"])
    svg.text(0, 156, left, MONO, 11.5, t["muted"])
    svg.text(W, 156, right, MONO, 11.5, t["muted"], anchor="end")
    return svg


# --------------------------------------------------------------------------- README


def pic(name: str, alt: str, size: str, url: str | None = None) -> str:
    img = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
           f'<img src="./assets/{name}-light.svg" alt="{esc(alt)}" {size}></picture>')
    return f'<a href="{url}">{img}</a>' if url else img


def readme(light: dict[str, Svg]) -> str:
    c = CONTENT
    alt = lambda name: light[name].label  # noqa: E731
    full, btn = 'width="100%"', 'height="34"'
    sec = lambda key: f"<p>{pic(f'sec-{key}', alt(f'sec-{key}'), full)}</p>"  # noqa: E731
    certs = [pic(f"cert-{cid}", alt(f"cert-{cid}"), 'width="50%"', url) for cid, *_, url in c["certs"]]
    projects = [pic(f"project-{p['id']}", alt(f"project-{p['id']}"), full, p["url"]) for p in c["projects"]]
    out = [
        "<!-- Generated by scripts/build.py from its CONTENT block: edit it there, then rebuild. -->",
        "<!-- Look: sdedu.cloud. Format: GitSkins (https://github.com/Furina-he/gitskins). -->",
        "",
        f"<p>{pic('hero', alt('hero'), full, 'https://sdedu.cloud')}</p>",
        "",
        "<p>",
        *[f"  {pic(f'btn-{bid}', alt(f'btn-{bid}'), btn, url)}" for bid, _, url, *_ in c["links"]],
        "</p>",
        "",
        sec("certs"),
        "",
        *[f"<p>{''.join(certs[k:k + 2])}</p>" for k in range(0, len(certs), 2)],
        "",
        sec("impact"),
        "",
        f"<p>{pic('impact', alt('impact'), full)}</p>",
        "",
        sec("projects"),
        "",
        *[f"<p>{img}</p>" for img in projects],
        "",
        sec("toolbox"),
        "",
        f"<p>{pic('toolbox', alt('toolbox'), full)}</p>",
        "",
        f"<p>{pic('footer', alt('footer'), full, 'https://sdedu.cloud')}</p>",
        "",
        "<details>",
        "<summary>Plain-text version</summary>",
        "",
        f"### {c['name']}",
        "",
        f"{c['role']}. " + "".join(s for s, _ in c["pitch"]),
        "",
        "**Certifications.** " + "; ".join(f"[{name}]({url}), {issued}" for _, _, name, _, issued, _, url in c["certs"])
        + f". {c['certs_next'].capitalize()}.",
        "",
        "**Impact**",
        "",
    ]
    for e in c["experience"]:
        out.append(f"- {e['role']}, {e['org']}, {e['dates']}: "
                   + "; ".join(f"{v.replace(' -> ', ' to ')} {lab}" for v, lab in e["metrics"]))
    out += ["", "**Projects**", ""]
    for p in c["projects"]:
        out.append(f"- [{p['title']}]({p['url']}): {p['summary']} " + " ".join(f"{fc}." for fc in p["facts"]))
    out += ["", "**Toolbox.** " + " ".join(f"{lab.capitalize()}: {', '.join(items)}." for lab, items in c["toolbox"]),
            "", " · ".join(f"[{lab}]({url})" for _, lab, url, *_ in c["links"]), "", "</details>", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- build


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files: dict[str, Svg] = {}
    for mode, t in THEMES.items():
        files[f"hero-{mode}"] = hero(t)
        for bid, lab, _, kind, primary in CONTENT["links"]:
            files[f"btn-{bid}-{mode}"] = button(t, lab, kind, primary)
        for key in CONTENT["sections"]:
            files[f"sec-{key}-{mode}"] = section(t, key)
        for i, cdata in enumerate(CONTENT["certs"]):
            files[f"cert-{cdata[0]}-{mode}"] = cert(t, i, len(CONTENT["certs"]))
        files[f"impact-{mode}"] = impact(t)
        for i, p in enumerate(CONTENT["projects"]):
            files[f"project-{p['id']}-{mode}"] = project(t, i)
        files[f"toolbox-{mode}"] = toolbox(t)
        files[f"footer-{mode}"] = footer(t)
    rendered = {}
    for name, svg in files.items():
        data = svg.render()
        ET.fromstring(data)  # must be well-formed XML
        assert "<script" not in data
        rendered[name] = data
    for old in OUT.glob("*.svg"):  # drop files from earlier layouts
        if old.stem not in rendered:
            old.unlink()
    for name, data in rendered.items():
        (OUT / f"{name}.svg").write_text(data, encoding="utf-8")
    light = {k[: -len("-light")]: v for k, v in files.items() if k.endswith("-light")}
    (ROOT / "README.md").write_text(readme(light), encoding="utf-8")
    total = sum(len(d) for d in rendered.values())
    print(f"{len(rendered)} SVGs, {total / 1024:.0f} KiB in {OUT}; README.md written")


if __name__ == "__main__":
    main()
