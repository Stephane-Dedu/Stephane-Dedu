#!/usr/bin/env python3
"""Build the light and dark SVGs of the profile README, and the README itself.

    uv run --no-project --with fonttools --with brotli python scripts/build.py

Edit CONTENT below, run the command, commit README.md and assets/.

Fonts and colors are the ones of sdedu.cloud; text sits on the page with hairline
rows, color only where it carries data (certification brands, status dots). The
format follows GitSkins (https://github.com/Furina-he/gitskins): an 846px canvas and
a light and a dark file per image, swapped by <picture>.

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

# --------------------------------------------------------------------------- content

CONTENT = {
    "name": "Stéphane Dedu",
    "role": "SRE at Welcome to the Jungle",
    "focus": "Kubernetes · Cloud Infrastructure · AI Inference",
    # (text, emphasized)
    "pitch": [("I work on ", False), ("Kubernetes reliability, platform security and cloud costs", True), (".", False)],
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
        {"dates": "Sep 2026 - now", "role": "SRE at Welcome to the Jungle", "metrics": []},
        {
            "dates": "Oct 2025 - Sep 2026",
            "role": "Backend & agentic developer at Swapn",
            "metrics": [
                ("-40%", "AI inference cost on AWS Bedrock"),
                ("+30%", "deployment frequency after automating CI/CD"),
            ],
        },
    ],
    "projects": [
        {
            "id": "vllm",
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
    "footer": ("Paris · FR EN ES RO JA", "sdedu.cloud"),
    "sections": {  # id: (title, note)
        "certs": ("Certifications", "next: DOP-C02 · NCA-AIIO"),
        "experience": ("Experience", ""),
        "projects": ("Projects", "case studies on sdedu.cloud"),
        "toolbox": ("Toolbox", ""),
    },
}

# --------------------------------------------------------------------------- themes
# Dark: the site's tokens. Light: its blog's light theme.

THEMES = {
    "dark": dict(fg="#ECECEA", muted="#9A9A93", faint="#5E5E57", line="#2A2A2E", accent="#8197FF",
                 ok="#3CCF7A", wip="#E8B85A", btn_line="#34343A", bg="#0C0C0D"),
    "light": dict(fg="#141414", muted="#66665F", faint="#A6A69F", line="#E0E0D9", accent="#2B50F0",
                  ok="#17924D", wip="#B7791F", btn_line="#D6D6CE", bg="#F5F5F2"),
}

# --------------------------------------------------------------------------- fonts


class Face:
    def __init__(self, file: str, wght: int, family: str, cls: str, css: str, features: list[str]):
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
        self.css: list[str] = []
        self.used: dict[Face, set[str]] = defaultdict(set)
        self.canvas: tuple[float, float] | None = None  # (canvas width, x offset) for a tile in a row

    def add(self, *parts: str) -> None:
        self.body.extend(parts)

    def style(self, css: str) -> None:
        if css not in self.css:
            self.css.append(css)

    def text(self, x, y, s, face, size, fill, anchor="start", ls=0.0) -> float:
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
        self.body.append(f"<text {attrs}>{esc(s)}</text>")
        return full

    def render(self) -> str:
        fonts = "".join(face.fontface(chars) for face, chars in self.used.items())
        classes = "text{white-space:pre}" + "".join(f".{fc.cls}{{{fc.css}}}" for fc in FACES)
        motion = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        style = f"<style>{fonts}{classes}{''.join(self.css)}{motion}</style>"
        w, body = self.w, "".join(self.body)
        if self.canvas:
            w, dx = self.canvas
            body = f'<g transform="translate({f(dx)} 0)">{body}</g>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(w)} {f(self.h)}" role="img" aria-label="{esc(self.label)}">'
                f"<title>{esc(self.label)}</title>{style}{body}</svg>")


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


def hline(svg: Svg, x1, x2, y, color) -> None:
    svg.add(f'<path d="M{f(x1)} {f(y + .5)} H{f(x2)}" stroke="{color}"/>')


# --------------------------------------------------------------------------- hero


def hero(t: dict) -> Svg:
    c = CONTENT
    pitch = wrap_runs([(s, SEMI if em else READ, t["fg"] if em else t["muted"]) for s, em in c["pitch"]], 20, W)
    py0 = 178
    H = py0 + (len(pitch) - 1) * 28 + 14
    label = f"{c['name']}. {c['role']}. {c['focus']}. " + "".join(s for s, _ in c["pitch"])
    svg = Svg(W, H, label)
    svg.text(0, 22, "~", MONO, 12, t["accent"])
    svg.text(MONO.width("~ ", 12), 22, "$ whoami", MONO, 12, t["muted"])
    svg.text(-3, 82, c["name"], DISPLAY, 58, t["fg"], ls=-1.2)
    svg.text(0, 118, c["role"], MONOM, 15, t["fg"])
    svg.text(0, 141, c["focus"], MONO, 13, t["muted"])
    for li, line in enumerate(pitch):
        for word, face, color, x in line:
            svg.text(x, py0 + li * 28, word, face, 20, color)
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


def cert(t: dict, i: int) -> Svg:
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
    if icon == "kubernetes":  # the mark is a cut-out: keep its wheel white on dark backgrounds
        inner = '<circle cx="12" cy="12" r="8" fill="#fff"/>' + inner
    svg.add(f'<svg x="{f(ix)}" y="{f(iy)}" width="{f(iw)}" height="{f(ih)}" viewBox="{ic["viewBox"]}" '
            f'fill="{ICONS["_colors"][icon]}" opacity="0.92">{inner}</svg>')
    nw = svg.text(54, 35, name, ROUNDM, 15.5, t["fg"])
    svg.text(54, 56, f"{issuer} · {issued}", ROUND, 13, t["muted"])
    cwid = svg.text(w - 4, 41, code, MONO, 11.5, t["muted"], anchor="end", ls=0.3)
    assert 54 + nw < w - 4 - cwid - 14, (name, nw)
    return svg


# --------------------------------------------------------------------------- experience


def experience(t: dict) -> Svg:
    entries = CONTENT["experience"]
    x_body, gap, ncol = 200, 22, 3
    colw = (W - x_body - (ncol - 1) * gap) / ncol
    lab_size, lab_lh = 12.5, 17
    laid, y = [], 0
    for e in entries:
        labels = [wrap(lab, ROUND, lab_size, colw - 6) for _, lab in e["metrics"]]
        if labels:
            assert len(labels) <= ncol and max(len(lb) for lb in labels) <= 3, labels
            bottom = y + 62 + 52 + (max(len(lb) for lb in labels) - 1) * lab_lh + 26
        else:
            bottom = y + 66
        laid.append((e, y, labels))
        y = bottom
    h = y + 1
    label = "Experience. " + " ".join(
        f"{e['role']}, {e['dates']}" + (": " + "; ".join(f"{v} {lab}" for v, lab in e["metrics"]) if e["metrics"] else "") + "."
        for e in entries)
    svg = Svg(W, h, label)
    for e, y0, labels in laid:
        if y0:
            hline(svg, 0, W, y0, t["line"])
        svg.text(0, y0 + 38, e["dates"], MONO, 11.5, t["muted"])
        rw = svg.text(x_body, y0 + 40, e["role"], DISPLAY, 23, t["fg"], ls=-0.4)
        assert x_body + rw < W, e["role"]
        mtop = y0 + 62
        for j, ((val, _), lines) in enumerate(zip(e["metrics"], labels)):
            mx = x_body + j * (colw + gap)
            vw = svg.text(mx, mtop + 30, val, DISPLAY, 30, t["fg"], ls=-0.4)
            assert vw < colw, (val, vw)
            for li, line in enumerate(lines):
                svg.text(mx, mtop + 52 + li * lab_lh, line, ROUND, lab_size, t["muted"])
    hline(svg, 0, W, h - 1, t["line"])
    return svg


# --------------------------------------------------------------------------- projects


def project_layout(p: dict, w: float) -> dict:
    summary = wrap(p["summary"], READ, 15.5, w)
    facts = [wrap(fact, ROUNDM, 13.5, w - 24) for fact in p["facts"]]
    y_sum = 94
    y_rule = y_sum + (len(summary) - 1) * 22 + 20
    y = y_rule + 30
    fact_pos = []
    for lines in facts:
        fact_pos.append(y)
        y += len(lines) * 19 + 6
    return dict(summary=summary, facts=facts, y_sum=y_sum, y_rule=y_rule, fact_pos=fact_pos, y_link=y + 16)


def project(t: dict, i: int) -> Svg:
    projects = CONTENT["projects"]
    n = len(projects)
    p = projects[i]
    cw, dx, w = slot(i, n, 28)
    lay = project_layout(p, w)
    h = max(project_layout(q, w)["y_link"] for q in projects) + 14  # same height for the whole row
    label = (f"{i + 1:02d} / {n:02d}, {p['status'][0]}, {p['scope']}, {p['year']}. {p['title']}. {p['summary']} "
             + " ".join(f"{fc}." for fc in p["facts"]) + " Read the case study.")
    svg = Svg(w, h, label)
    svg.canvas = (cw, dx)
    x = svg.text(0, 24, f"{i + 1:02d} / {n:02d}", MONO, 11.5, t["fg"]) + 16
    status, tone = p["status"]
    svg.add(f'<circle cx="{f(x + 3)}" cy="20" r="3" fill="{t[tone]}"/>')
    x += 12
    x += svg.text(x, 24, status, MONO, 11.5, t["muted"]) + 16
    x += svg.text(x, 24, p["scope"], MONO, 11.5, t["muted"]) + 16
    svg.text(x, 24, p["year"], MONO, 11.5, t["muted"])
    svg.text(-2, 64, p["title"], DISPLAY, 30, t["fg"], ls=-0.6)
    for li, line in enumerate(lay["summary"]):
        svg.text(0, lay["y_sum"] + li * 22, line, READ, 15.5, t["muted"])
    hline(svg, 0, w, lay["y_rule"], t["line"])
    for lines, fy in zip(lay["facts"], lay["fact_pos"]):
        svg.add(f'<path d="M0 {f(fy - 4.5)} h11" stroke="{t["accent"]}"/>')
        for li, line in enumerate(lines):
            svg.text(24, fy + li * 19, line, ROUNDM, 13.5, t["fg"])
    y_link = h - 14
    lw = svg.text(0, y_link, "read the case study", MONOM, 12, t["fg"])
    svg.add(arrow("right", lw + 8, y_link - 4.5, t["fg"], s=7, sw=1.4))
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
    svg = Svg(W, 40, f"{left}. {right}")
    svg.text(0, 26, left, MONO, 11.5, t["muted"])
    rw = svg.text(W - 15, 26, right, MONO, 11.5, t["muted"], anchor="end")
    svg.add(arrow("ne", W - 9, 22, t["muted"], s=6, sw=1.2))
    assert rw < W / 2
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
    half = f'width="{100 // 2}%"'
    certs = [pic(f"cert-{cid}", alt(f"cert-{cid}"), half, url) for cid, *_, url in c["certs"]]
    projects = [pic(f"project-{p['id']}", alt(f"project-{p['id']}"), f'width="{100 // len(c["projects"])}%"', p["url"])
                for p in c["projects"]]
    out = [
        "<!-- Generated by scripts/build.py from its CONTENT block: edit it there, then rebuild. -->",
        "<!-- Fonts and colors: sdedu.cloud. Format: GitSkins (https://github.com/Furina-he/gitskins). -->",
        "",
        f"<p>{pic('hero', alt('hero'), full)}</p>",
        "",
        "<p>",
        *[f"  {pic(f'btn-{bid}', alt(f'btn-{bid}'), btn, url)}" for bid, _, url, *_ in c["links"]],
        "</p>",
        "",
        sec("certs"),
        "",
        *[f"<p>{''.join(certs[k:k + 2])}</p>" for k in range(0, len(certs), 2)],
        "",
        sec("experience"),
        "",
        f"<p>{pic('experience', alt('experience'), full)}</p>",
        "",
        sec("projects"),
        "",
        f"<p>{''.join(projects)}</p>",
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
        f"{c['role']}  ",
        f"{c['focus']}",
        "",
        "".join(s for s, _ in c["pitch"]),
        "",
        "**Certifications.** " + "; ".join(f"[{name}]({url}), {issued}" for _, _, name, _, issued, _, url in c["certs"])
        + f". {c['certs_next'].capitalize()}.",
        "",
        "**Experience**",
        "",
    ]
    for e in c["experience"]:
        out.append(f"- {e['role']}, {e['dates']}" + (": " + "; ".join(f"{v} {lab}" for v, lab in e["metrics"]) if e["metrics"] else ""))
    out += ["", "**Projects**", ""]
    for p in c["projects"]:
        out.append(f"- [{p['title']}]({p['url']}): {p['summary']} " + " ".join(f"{fc}." for fc in p["facts"]))
    out += ["", "**Toolbox.** " + " ".join(f"{lab.capitalize()}: {', '.join(items)}." for lab, items in c["toolbox"]),
            "", " · ".join(f"[{lab}]({url})" for _, lab, url, *_ in c["links"]) + f" · {c['footer'][0]}",
            "", "</details>", ""]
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
            files[f"cert-{cdata[0]}-{mode}"] = cert(t, i)
        files[f"experience-{mode}"] = experience(t)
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
