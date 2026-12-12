#!/usr/bin/env python3
"""Build the light and dark SVGs of the profile README, and the README itself.

    uv run --no-project --with fonttools --with brotli python scripts/build.py

Edit CONTENT below, run the command, commit README.md and assets/.

The intro is a neofetch run in a terminal window: ASCII art of a cat (drawn and
converted by scripts/ascii_art.py, stored in scripts/ascii-art.json) next to the profile.
Fonts and colors are the ones of sdedu.cloud. The format follows GitSkins (https://github.com/Furina-he/gitskins):
an 846px canvas and a light and a dark file per image, swapped by <picture>.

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
ART = json.loads((ROOT / "scripts" / "ascii-art.json").read_text(encoding="utf-8"))
W = 846

# --------------------------------------------------------------------------- content

CONTENT = {
    "name": "Stéphane Dedu",
    "user": "stephane-dedu",
    "host": "github",
    "info": [
        ("Name", "Stéphane Dedu"),
        ("Role", "SRE at Welcome to the Jungle"),
        ("Focus", "Kubernetes · Cloud Infrastructure · AI Inference"),
        ("Location", "Paris, France"),
        ("Languages", "FR · EN · ES · RO · JA"),
        ("Uptime", "on GitHub since May 2022"),
    ],
    "stack": [
        ("Platform", "AWS · EKS · Terraform · Argo CD · Karpenter"),
        ("Security", "Trivy · Falco · OPA Gatekeeper · Dependency-Track"),
        ("Obs & FinOps", "Prometheus · Grafana · Datadog · CUR 2.0"),
        ("Code", "Python · TypeScript · Bash · FastAPI"),
    ],
    "about": "I work on Kubernetes reliability, platform security and cloud costs.",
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
        ("saa", "AWS SAA", "AWS Solutions Architect Associate", "AWS", "Jan 2026", "aws",
         "https://www.credly.com/badges/393932de-9587-40b5-96c7-9cdc582aebe1"),
        ("tfa", "Terraform", "HashiCorp Terraform Associate (004)", "HashiCorp", "Jan 2026", "terraform",
         "https://www.credly.com/badges/99d7c8f1-d7e1-4326-abe1-4d5f0916b8a5"),
    ],
    "certs_next": "DOP-C02 · NCA-AIIO",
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
}

# --------------------------------------------------------------------------- themes
# Dark: the site's tokens. Light: its blog's light theme. Windows have no fill, so they
# sit on whatever background GitHub uses (dark, dimmed, light).

THEMES = {
    "dark": dict(fg="#ECECEA", muted="#9A9A93", faint="#5E5E57", line="#2A2A2E", accent="#8197FF",
                 ok="#3CCF7A", wip="#E8B85A", btn_line="#34343A", bg="#0C0C0D", term="#323A4E",
                 art="#3CCF7A"),
    "light": dict(fg="#141414", muted="#66665F", faint="#A6A69F", line="#E0E0D9", accent="#2B50F0",
                  ok="#17924D", wip="#B7791F", btn_line="#D6D6CE", bg="#F5F5F2", term="#C9D0E0",
                  art="#17924D"),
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


def _mono(w, cls):
    return Face("jetbrains-mono-latin-wght-normal.woff2", w, "SD Mono", cls,
                f"font-family:'SD Mono',{MONO_STACK};font-weight:{w};font-variant-ligatures:none", [])


DISPLAY = _serif(700, "d")  # titles
MONO, MONOM, MONOB = _mono(400, "m"), _mono(500, "mm"), _mono(700, "mb")
ROUND = Face("m-plus-rounded-1c-latin-400-normal.woff2", 400, "SD Rounded", "o",
             f"font-family:'SD Rounded',{ROUND_STACK};font-weight:400", ["kern"])
FACES = (DISPLAY, MONO, MONOM, MONOB, ROUND)

# --------------------------------------------------------------------------- svg helpers


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


class Svg:
    def __init__(self, w: float, h: float, label: str):
        self.w, self.h, self.label = w, h, label
        self.body: list[str] = []
        self.css: list[str] = []
        self.used: dict[Face, set[str]] = defaultdict(set)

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
        if not s:
            return full
        self.used[face].update(s)
        attrs = f'x="{f(x)}" y="{f(y)}" class="{face.cls}" font-size="{f(size)}" fill="{fill}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if ls:
            attrs += f' letter-spacing="{f(ls)}"'
        self.body.append(f"<text {attrs}>{esc(s)}</text>")
        return full

    def runs(self, x, y, parts, size) -> float:
        """parts: [(text, face, color)] drawn one after the other. Returns the end x."""
        for s, face, color in parts:
            x += self.text(x, y, s, face, size, color)
        return x

    def render(self) -> str:
        fonts = "".join(face.fontface(chars) for face, chars in self.used.items())
        classes = "text{white-space:pre}" + "".join(f".{fc.cls}{{{fc.css}}}" for fc in FACES if fc in self.used)
        motion = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        style = f"<style>{fonts}{classes}{''.join(self.css)}{motion}</style>"
        w, body = self.w, "".join(self.body)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(w)} {f(self.h)}" role="img" aria-label="{esc(self.label)}">'
                f"<title>{esc(self.label)}</title>{style}{body}</svg>")


def arrow(kind: str, x, y, color, s=6.5, sw=1.3) -> str:
    """Drawn arrows (the fonts' Latin subsets have no diagonal arrow). (x, y): left end, mid height."""
    if kind == "ne":
        d = f"M{f(x)} {f(y + s / 2)} L{f(x + s)} {f(y - s / 2)} M{f(x + s * 0.3)} {f(y - s / 2)} H{f(x + s)} V{f(y + s * 0.2)}"
    elif kind == "down":
        d = f"M{f(x + s / 2)} {f(y - s / 2 - 1)} V{f(y + s / 2 + 1)} M{f(x)} {f(y + 0.5)} L{f(x + s / 2)} {f(y + s / 2 + 1)} L{f(x + s)} {f(y + 0.5)}"
    else:  # right
        d = f"M{f(x)} {f(y)} H{f(x + s * 1.6)} M{f(x + s * 1.6 - 3.5)} {f(y - 3.5)} L{f(x + s * 1.6)} {f(y)} L{f(x + s * 1.6 - 3.5)} {f(y + 3.5)}"
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'


def hline(svg: Svg, x1, x2, y, color) -> None:
    svg.add(f'<path d="M{f(x1)} {f(y + .5)} H{f(x2)}" stroke="{color}"/>')


def brand(svg: Svg, icon: str, x, y, size) -> None:
    """Certification mark, (x, y) top left, fitted in a size x size box."""
    ic = ICONS[icon]
    vb = [float(v) for v in ic["viewBox"].split()]
    w = size
    h = w * vb[3] / vb[2]
    inner = "".join(f'<path d="{d}"/>' for d in ic["paths"])
    if icon == "kubernetes":  # the mark is a cut-out: keep its wheel white on dark backgrounds
        inner = '<circle cx="12" cy="12" r="8" fill="#fff"/>' + inner
    svg.add(f'<svg x="{f(x)}" y="{f(y + (size - h) / 2)}" width="{f(w)}" height="{f(h)}" viewBox="{ic["viewBox"]}" '
            f'fill="{ICONS["_colors"][icon]}">{inner}</svg>')


def cursor(svg: Svg, x, y, color, cw, h) -> None:
    svg.style("@keyframes blink{50%{opacity:0}}.cur{animation:blink 1.1s steps(1) infinite}")
    svg.add(f'<rect class="cur" x="{f(x)}" y="{f(y - h * 0.8)}" width="{f(cw)}" height="{f(h)}" fill="{color}"/>')


# --------------------------------------------------------------------------- terminal windows

PAD = 24  # inside a window
R = 10  # window corner radius


def prompt(t: dict, cmd: str) -> list:
    c = CONTENT
    return [(f"{c['user']}@{c['host']}", MONOB, t["accent"]), (":", MONO, t["fg"]), ("~", MONOB, t["accent"]),
            ("$ ", MONO, t["fg"]), (cmd, MONO, t["fg"])]


def window(svg: Svg, t: dict) -> None:
    svg.add(f'<rect x=".5" y=".5" width="{f(svg.w - 1)}" height="{f(svg.h - 1)}" rx="{R}" fill="none" stroke="{t["term"]}"/>')


def neofetch(t: dict, mode: str) -> Svg:
    c = CONTENT
    size, lh = 11.5, 16.5  # info text
    adv = MONO.width("M", size)
    keycol = 14  # value column, in characters

    def kv(key, value_parts):
        dots = "." * max(keycol - len(key) - 2, 0)
        return [(key + " ", MONOM, t["accent"]), (dots + " " if dots else " ", MONO, t["faint"])] + value_parts

    head = f"{c['user']}@{c['host']}"
    info: list = [("head", head), ("rule", len(head))]
    info += [("kv", kv(k, [(v, MONO, t["fg"])])) for k, v in c["info"]]
    certs = [("cert", cid, code, icon) for cid, code, _, _, _, icon, _ in c["certs"]]
    info += [("certs", certs), ("kv", kv("Next", [(c["certs_next"], MONO, t["muted"])])), ("gap",)]
    info += [("section", "Stack")]
    info += [("kv", kv(k, [(v, MONO, t["fg"])])) for k, v in c["stack"]]
    info += [("gap",), ("blocks",)]
    info_w = max(len("".join(s for s, *_ in item[1])) for item in info if item[0] == "kv") * adv
    gap = 30
    art = ART[mode]
    cols = ART["cols"]
    info_h = len(info) * lh
    room = W - 2 * PAD - gap - info_w
    art_adv = min(room / cols, (info_h + 24) / (len(art) * 1.05 / 0.6))
    art_size = art_adv / 0.6
    art_lh = art_size * 1.05
    assert art_size >= 7, art_size
    art_h = len(art) * art_lh
    art_x = PAD + (room - cols * art_adv) / 2
    top = 62
    block = max(info_h, art_h)
    y_after = top + block + 26
    h = y_after + 3 * 20 + 22
    label = (f"neofetch. {c['name']}. " + ". ".join(f"{k}: {v}" for k, v in c["info"]) + ". Certifications: "
             + ", ".join(name for _, _, name, *_ in c["certs"]) + f". Next: {c['certs_next']}. "
             + ". ".join(f"{k}: {v}" for k, v in c["stack"]) + f". {c['about']} ASCII art of a cat.")
    svg = Svg(W, h, label)
    window(svg, t)
    svg.runs(PAD, 36, prompt(t, "neofetch"), 12.5)

    # the cat, centered against the info column
    ay = top + (block - art_h) / 2 + art_size * 0.8
    for r, row in enumerate(art):
        col = 0
        while col < len(row):
            if row[col] == " ":
                col += 1
                continue
            end = col
            while end < len(row) and row[end] != " ":
                end += 1
            svg.text(art_x + col * art_adv, ay + r * art_lh, row[col:end], MONOM, art_size, t["art"])
            col = end

    ix = W - PAD - info_w
    for k, item in enumerate(info):
        y = top + k * lh + size * 0.85
        kind = item[0]
        if kind == "head":
            svg.text(ix, y, item[1], MONOB, size, t["accent"])
        elif kind == "rule":
            hline(svg, ix, ix + item[1] * adv, y - size * 0.35, t["faint"])
        elif kind == "kv":
            end = svg.runs(ix, y, item[1], size)
            assert end <= W - PAD + 0.5, item
        elif kind == "section":
            end = svg.text(ix, y, item[1], MONOB, size, t["fg"])
            hline(svg, ix + end + adv, W - PAD, y - size * 0.35, t["faint"])
        elif kind == "certs":
            x = svg.runs(ix, y, kv("Certs", []), size)
            for _, _, code, icon in item[1]:
                svg.add(f'<circle cx="{f(x + 4)}" cy="{f(y - size * 0.33)}" r="3.6" fill="{ICONS["_colors"][icon]}"/>')
                x += 12
                x += svg.text(x, y, code, MONO, size, t["fg"]) + adv * 1.5
            assert x <= W - PAD + adv * 1.5, x
        elif kind == "blocks":
            colors = [t["fg"], t["muted"], t["accent"], t["ok"], t["wip"], "#326CE5", "#FF9900", "#844FBA"]
            for j, col in enumerate(colors):
                svg.add(f'<rect x="{f(ix + j * 26)}" y="{f(y - 10)}" width="22" height="11" rx="2" fill="{col}"/>')

    y = y_after
    svg.runs(PAD, y, prompt(t, "cat about.txt"), 12.5)
    svg.text(PAD, y + 22, c["about"], MONOM, 13, t["fg"])
    end = svg.runs(PAD, y + 48, prompt(t, ""), 12.5)
    cursor(svg, end + 2, y + 48, t["accent"], 7.5, 14)
    return svg


# --------------------------------------------------------------------------- buttons and badges


def button(t: dict, lab: str, kind: str, primary: bool) -> Svg:
    size, h = 12.5, 32
    tw = MONOM.width(lab, size)
    w = math.ceil(13 + tw + 8 + 7 + 13)
    svg = Svg(w, h, lab)
    if primary:
        svg.add(f'<rect width="{w}" height="{h}" rx="6" fill="{t["fg"]}"/>')
        ink = t["bg"]
    else:
        svg.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="5.5" fill="none" stroke="{t["btn_line"]}"/>')
        ink = t["fg"]
    svg.text(13, 20.5, lab, MONOM, size, ink)
    svg.add(arrow(kind, 13 + tw + 8, 16, ink, s=6.5, sw=1.4))
    return svg


def badge(t: dict, i: int) -> Svg:
    _, code, name, issuer, issued, icon, _ = CONTENT["certs"][i]
    size, h = 12.5, 32
    tw = MONOM.width(code, size)
    w = math.ceil(11 + 16 + 8 + tw + 12)
    svg = Svg(w, h, f"{name}, {issuer}, {issued}. Verify on Credly.")
    svg.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="5.5" fill="none" stroke="{t["btn_line"]}"/>')
    brand(svg, icon, 11, 8, 16)
    svg.text(11 + 16 + 8, 20.5, code, MONOM, size, t["fg"])
    return svg


# --------------------------------------------------------------------------- experience


def heading(svg: Svg, t: dict, title: str) -> None:
    svg.text(0, 27, title, DISPLAY, 23, t["fg"], ls=-0.4)
    hline(svg, 0, W, 39, t["line"])


def experience(t: dict) -> Svg:
    entries = CONTENT["experience"]
    x_body = 170
    rows, y = [], 40
    for e in entries:
        rows.append((e, y))
        y += 44 + (30 if e["metrics"] else 0)
    h = y
    label = "Experience. " + " ".join(
        f"{e['role']}, {e['dates']}" + (": " + "; ".join(f"{v} {lab}" for v, lab in e["metrics"]) if e["metrics"] else "") + "."
        for e in entries)
    svg = Svg(W, h, label)
    heading(svg, t, "Experience")
    for k, (e, y0) in enumerate(rows):
        if k:
            hline(svg, 0, W, y0, t["line"])
        svg.text(0, y0 + 27, e["dates"], MONO, 11.5, t["muted"])
        rw = svg.text(x_body, y0 + 28, e["role"], DISPLAY, 18.5, t["fg"], ls=-0.2)
        assert x_body + rw < W
        x = x_body
        for val, lab in e["metrics"]:
            x += svg.text(x, y0 + 60, val, DISPLAY, 19, t["fg"]) + 9
            x += svg.text(x, y0 + 59, lab, ROUND, 12.5, t["muted"]) + 34
        assert x - 34 < W, x
    hline(svg, 0, W, h - 1, t["line"])
    return svg


# --------------------------------------------------------------------------- README


def pic(name: str, alt: str, size: str, url: str | None = None) -> str:
    img = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
           f'<img src="./assets/{name}-light.svg" alt="{esc(alt)}" {size}></picture>')
    return f'<a href="{url}">{img}</a>' if url else img


def readme(light: dict[str, Svg]) -> str:
    c = CONTENT
    alt = lambda name: light[name].label  # noqa: E731
    full, btn = 'width="100%"', 'height="32"'
    out = [
        "<!-- Generated by scripts/build.py from its CONTENT block: edit it there, then rebuild. -->",
        "<!-- Fonts and colors: sdedu.cloud. Format: GitSkins (https://github.com/Furina-he/gitskins). -->",
        "",
        f"<p>{pic('neofetch', alt('neofetch'), full)}</p>",
        "",
        "<p>",
        *[f"  {pic(f'btn-{bid}', alt(f'btn-{bid}'), btn, url)}" for bid, _, url, *_ in c["links"]],
        *[f"  {pic(f'cert-{cid}', alt(f'cert-{cid}'), btn, url)}" for cid, *_, url in c["certs"]],
        "</p>",
        "",
        f"<p>{pic('experience', alt('experience'), full)}</p>",
        "",
        "<details>",
        "<summary>Plain-text version</summary>",
        "",
        f"### {c['name']}",
        "",
        "  \n".join(f"{k}: {v}" for k, v in c["info"]),
        "",
        c["about"],
        "",
        "**Certifications.** " + "; ".join(f"[{name}]({url}), {issued}" for _, _, name, _, issued, _, url in c["certs"])
        + f". Next: {c['certs_next']}.",
        "",
        "**Stack.** " + " ".join(f"{k}: {v.replace(' · ', ', ')}." for k, v in c["stack"]),
        "",
        "**Experience**",
        "",
    ]
    for e in c["experience"]:
        out.append(f"- {e['role']}, {e['dates']}" + (": " + "; ".join(f"{v} {lab}" for v, lab in e["metrics"]) if e["metrics"] else ""))
    out += ["", " · ".join(f"[{lab}]({url})" for _, lab, url, *_ in c["links"]), "", "</details>", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- build


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files: dict[str, Svg] = {}
    for mode, t in THEMES.items():
        files[f"neofetch-{mode}"] = neofetch(t, mode)
        for bid, lab, _, kind, primary in CONTENT["links"]:
            files[f"btn-{bid}-{mode}"] = button(t, lab, kind, primary)
        for i, cdata in enumerate(CONTENT["certs"]):
            files[f"cert-{cdata[0]}-{mode}"] = badge(t, i)
        files[f"experience-{mode}"] = experience(t)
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
