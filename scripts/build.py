#!/usr/bin/env python3
"""Build the light and dark SVGs used by README.md.

    uv run --no-project --with fonttools --with brotli python scripts/build.py

Edit CONTENT below, run the command, commit assets/. Each SVG embeds a subset of
Eczar and JetBrains Mono (both SIL OFL, see scripts/fonts/), because an SVG shown
through <img> on GitHub cannot load web fonts. The layout follows the GitSkins
conventions (https://github.com/Furina-he/gitskins): an 846px canvas, paired
light/dark files for <picture>, chamfered link buttons, section strips and a card
grid. Colors and fonts are the ones of sdedu.cloud.
"""
from __future__ import annotations

import base64
import io
import math
import random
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
W = 846

# --------------------------------------------------------------------------- content

CONTENT = {
    "name": "Stéphane Dedu",
    "kicker": ("SITE RELIABILITY ENGINEER", "PLATFORM TEAM"),
    "pitch": "Kubernetes on AWS, supply chain security and FinOps.",
    "stackline": "EKS · Terraform · Argo CD · Karpenter · Prometheus",
    "whoami": "came to infra from the application side",
    "facts": [  # label, value, detail
        ("ROLE", "SRE apprentice", "Welcome to the Jungle"),
        ("CERTIFIED", "CKS · CKA", "AWS SAA · Terraform"),
        ("STUDYING", "Cloud Engineering", "Master's, 2026-2028"),
        ("BASED IN", "Paris", "FR · EN · ES · RO · JA"),
    ],
    "links": [  # id, label, url
        ("site", "sdedu.cloud", "https://sdedu.cloud"),
        ("blog", "blog", "https://sdedu.cloud/blog"),
        ("cv", "CV (PDF)", "https://cv.sdedu.cloud/public/en.pdf"),
        ("linkedin", "LinkedIn", "https://www.linkedin.com/in/st%C3%A9phane-dedu-14579a266/"),
    ],
    "certs": [  # id, code, issuer, full name, issued, url
        ("cks", "CKS", "CNCF", "Certified Kubernetes Security Specialist", "JUL 2026", "https://sdedu.cloud/blog/cks"),
        ("cka", "CKA", "The Linux Foundation", "Certified Kubernetes Administrator", "MAR 2026", "https://sdedu.cloud/blog/cka"),
        ("saa", "SAA", "AWS", "Certified Solutions Architect, Associate (SAA-C03)", "JAN 2026", "https://sdedu.cloud/blog/aws-saa"),
        ("tfa", "TA-004", "HashiCorp", "Certified Terraform Associate (004)", "JAN 2026", "https://sdedu.cloud/blog/terraform-associate"),
    ],
    "certs_next": [
        "AWS DevOps Engineer, Professional (DOP-C02)",
        "NVIDIA AI Infrastructure and Operations (NCA-AIIO)",
    ],
    "stack": [  # row label, items; a leading "*" marks a main tool
        ("Cloud & IaC", ["*AWS", "EKS", "ECS Fargate", "RDS", "S3", "IAM", "KMS", "Organizations", "Bedrock",
                         "*Terraform", "Terragrunt", "CloudFormation", "Ansible"]),
        ("Kubernetes", ["*Kubernetes", "Karpenter", "Helm", "Argo CD", "Traefik (Gateway API)", "Docker"]),
        ("K8s security", ["NetworkPolicies", "Seccomp", "AppArmor", "OPA Gatekeeper", "ValidatingAdmissionPolicy",
                          "Falco", "Trivy", "audit logging"]),
        ("Supply chain & access", ["Dependency-Track", "SBOM (CycloneDX, SPDX)", "Cloudflare Zero Trust", "Okta (OIDC, SAML)"]),
        ("FinOps", ["CUR 2.0", "FOCUS", "AWS Cost Categories", "Athena", "Metabase", "Savings Plans"]),
        ("Observability", ["*Prometheus", "Grafana", "Datadog", "Sentry", "SLOs & error budgets"]),
        ("CI/CD", ["GitHub Actions", "CircleCI", "Bash", "Linux"]),
        ("Code", ["*Python", "FastAPI", "LangChain", "Celery", "TypeScript", "React", "Express", "NestJS", "SQL"]),
        ("Data", ["PostgreSQL", "pgvector", "Redis"]),
    ],
    "projects": [
        {
            "id": "vllm",
            "tag": "PRJ-01",
            "status": ("IN PROGRESS", "warn"),
            "title": "vLLM-inference-EKS",
            "summary": "LLM inference on a GPU Kubernetes cluster on EKS, provisioned with Terraform. The repo covers SLOs, observability, load testing and chaos experiments.",
            "highlight": None,
            "bom": "Terraform · EKS · GPU nodes · vLLM",
            "cta": "repo",
            "url": "https://github.com/Stephane-Dedu/vLLM-inference-EKS",
        },
        {
            "id": "fissure",
            "tag": "PRJ-02",
            "status": ("WRITE-UP", "accent"),
            "title": "Fissure on AWS",
            "summary": "A mobile app backend moved off one public EC2 instance to ECS Fargate behind an ALB, with RDS PostgreSQL Multi-AZ in private subnets. All of it in Terraform.",
            "highlight": ("$30/mo fixed", "$8-15/mo pay-per-use"),
            "bom": "ECS · ECR · ALB · RDS · NAT",
            "cta": "write-up",
            "url": "https://sdedu.cloud/blog/fissure-retex",
        },
    ],
    "experience": [
        {
            "rev": "REV 2 · CURRENT",
            "dates": "Sep 2026 - present",
            "role": "Site Reliability Engineer",
            "org": "Welcome to the Jungle",
            "note": "apprenticeship, Platform team",
            "current": True,
            "metrics": [("1.36 -> 1.37", "EKS upgrade I led"), ("7.7M", "rows migrated"),
                        ("95%", "of AWS spend tagged"), ("$49k/yr", "savings identified")],
            "bullets": [
                "Led the EKS upgrade from Kubernetes 1.36 to 1.37, preprod then production: control plane and add-ons in Terraform, Karpenter nodes through Argo CD, and an upgrade runbook the team reuses.",
                "Migrated Dependency-Track from v4 to v5 in production with no maintenance window. 60 projects, 1,000+ vulnerabilities, findings parity checked (127/128).",
                "Took the SBOM console of 32 repositories off the public internet with Cloudflare Zero Trust (WARP + Okta). CI uploads through a service token, all in Terraform.",
                "Led FinOps on a $20k/month AWS bill. The audit found CPU requests 4x above usage, and 80% of spend is now allocated per product (CUR 2.0, Athena, Metabase).",
                "Enforced cost tagging in Terraform and Kubernetes with a tag policy, ValidatingAdmissionPolicy and a CI check. Wrote and presented the ADRs.",
            ],
        },
        {
            "rev": "REV 1",
            "dates": "Oct 2025 - Sep 2026",
            "role": "Backend & agentic developer",
            "org": "Swapn",
            "note": "apprenticeship",
            "current": False,
            "metrics": [("-40%", "AI inference cost"), ("+30%", "deployment frequency"), ("90%+", "errors tracked in Sentry")],
            "bullets": [
                "Cut AWS Bedrock inference costs by 40% with prompt caching and ElastiCache (Redis). Locked down S3 assets with fine-grained IAM, KMS and signed URLs.",
                "Async FastAPI microservices in Clean Architecture, PostgreSQL/pgvector, Celery and LLM agent tooling, deployed to Kubernetes with Helm and watched with Prometheus and Grafana.",
                "Automated tests and CI/CD with GitHub Actions and Docker.",
            ],
        },
    ],
    "sections": {  # id: (number, title, note)
        "certs": ("01", "Certifications", "4 PASSED · 2 IN PROGRESS"),
        "experience": ("02", "Experience", "ROLLOUT HISTORY"),
        "work": ("03", "Featured work", "SIDE PROJECTS"),
        "stack": ("04", "Stack", "WHAT I WORK WITH"),
    },
}

# --------------------------------------------------------------------------- themes

THEMES = {
    "light": dict(bg="#F5F5F2", surface="#FBFBF9", ink="#141414", sub="#3A3A35", muted="#66665F",
                  faint="#A6A69F", line="#DCDCD4", grid="#E2E2DA", chip="#F1F1EC", accent="#2B50F0",
                  accentFg="#FFFFFF", ok="#17924D", warn="#B45309"),
    "dark": dict(bg="#0C0C0D", surface="#131315", ink="#ECECEA", sub="#C9C9C3", muted="#8E8E88",
                 faint="#56564F", line="#2A2A2E", grid="#1E1E21", chip="#18181B", accent="#8197FF",
                 accentFg="#0C0C0D", ok="#3CCF7A", warn="#FBBF24"),
}

# --------------------------------------------------------------------------- fonts


class Face:
    def __init__(self, file: str, wght: int, family: str, cls: str, css: str, features: list[str]):
        varfont = TTFont(FONTS / file)
        static = instancer.instantiateVariableFont(varfont, {"wght": wght}, inplace=False)
        buf = io.BytesIO()
        static.flavor = None
        static.save(buf)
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
SERIF = Face("eczar-latin-wght-normal.woff2", 600, "SD Eczar", "se",
             "font-family:'SD Eczar',Georgia,'Times New Roman',serif;font-weight:600", ["kern"])
MONO = Face("jetbrains-mono-latin-wght-normal.woff2", 400, "SD Mono", "m",
            f"font-family:'SD Mono',{MONO_STACK};font-weight:400;font-variant-ligatures:none", [])
MONOB = Face("jetbrains-mono-latin-wght-normal.woff2", 700, "SD Mono", "mb",
             f"font-family:'SD Mono',{MONO_STACK};font-weight:700;font-variant-ligatures:none", [])

# --------------------------------------------------------------------------- svg helpers


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


class Svg:
    def __init__(self, w: float, h: float, t: dict, label: str):
        self.w, self.h, self.t, self.label = w, h, t, label
        self.body: list[str] = []
        self.defs: list[str] = []
        self.css: list[str] = []
        self.used: dict[Face, set[str]] = defaultdict(set)
        self.canvas: tuple[float, float] | None = None  # (canvas width, x offset) for tiles in a row

    def add(self, *parts: str) -> None:
        self.body.extend(parts)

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

    def run(self, x, y, parts, size, gap=0.0) -> float:
        """Place (text, face, fill) parts one after the other; returns the end x."""
        for s, face, fill in parts:
            x += self.text(x, y, s, face, size, fill) + gap
        return x

    def render(self) -> str:
        fonts = "".join(face.fontface(chars) for face, chars in self.used.items())
        classes = "text{white-space:pre}" + "".join(f".{face.cls}{{{face.css}}}" for face in (SERIF, MONO, MONOB))
        motion = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        style = f"<style>{fonts}{classes}{''.join(self.css)}{motion}</style>"
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        w, body = self.w, "".join(self.body)
        if self.canvas:
            w, dx = self.canvas
            body = f'<g transform="translate({f(dx)} 0)">{body}</g>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="{f(w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(w)} {f(self.h)}" role="img" aria-label="{esc(self.label)}">'
                f"<title>{esc(self.label)}</title>{style}{defs}{body}</svg>")


def slot(i: int, n: int, gap: float = 8) -> tuple[float, float, float]:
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


def chamfer(x, y, w, h, c=7) -> str:
    """Rectangle with the top-right and bottom-left corners cut at 45 degrees."""
    return (f"{f(x)},{f(y)} {f(x + w - c)},{f(y)} {f(x + w)},{f(y + c)} "
            f"{f(x + w)},{f(y + h)} {f(x + c)},{f(y + h)} {f(x)},{f(y + h - c)}")


def arrow_ne(x, y, color, s=7.0, sw=1.4) -> str:
    return (f'<path d="M{f(x)} {f(y + s)} L{f(x + s)} {f(y)} M{f(x + s * 0.3)} {f(y)} H{f(x + s)} V{f(y + s * 0.7)}" '
            f'fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="square"/>')


def arrow_right(x, y, w, color, sw=1.3) -> str:
    return (f'<path d="M{f(x)} {f(y)} H{f(x + w)} M{f(x + w - 4)} {f(y - 3.5)} L{f(x + w)} {f(y)} L{f(x + w - 4)} {f(y + 3.5)}" '
            f'fill="none" stroke="{color}" stroke-width="{sw}"/>')


def crosshair(x, y, color, r=4.5) -> str:
    return (f'<path d="M{f(x - r)} {f(y)} H{f(x + r)} M{f(x)} {f(y - r)} V{f(y + r)}" stroke="{color}" stroke-width="1"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r * 0.55)}" fill="none" stroke="{color}" stroke-width="1"/>')


PULSE_CSS = (".pulse{transform-box:fill-box;transform-origin:center;animation:pulse 2.6s ease-out infinite}"
             "@keyframes pulse{0%{transform:scale(1);opacity:.6}80%,100%{transform:scale(2.8);opacity:0}}")


def status_dot(svg: Svg, cx, cy, color, r=3.6) -> None:
    svg.css.append(PULSE_CSS) if PULSE_CSS not in svg.css else None
    svg.add(f'<circle class="pulse" cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{color}"/>',
            f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{color}"/>')


def frame(svg: Svg, x, y, w, h, fill, stroke, rx=6) -> None:
    svg.add(f'<rect x="{f(x + .5)}" y="{f(y + .5)}" width="{f(w - 1)}" height="{f(h - 1)}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}"/>')


# --------------------------------------------------------------------------- hero


def sparkline(seed: int, n: int, kind: str) -> list[float]:
    rnd = random.Random(seed)
    vals = []
    for i in range(n):
        p = i / (n - 1)
        if kind == "latency":
            v = 0.34 + 0.07 * math.sin(p * 17) + rnd.uniform(-0.06, 0.06) + (0.2 if 0.62 < p < 0.66 else 0)
        elif kind == "traffic":
            v = 0.5 + 0.32 * math.sin(p * math.tau * 2 - 1.2) + rnd.uniform(-0.05, 0.05)
        elif kind == "errors":
            v = 0.1 + rnd.uniform(-0.04, 0.04) + (0.42 if 0.63 < p < 0.66 else 0)
        else:
            v = 0.48 + 0.12 * math.sin(p * 5) + 0.12 * p + rnd.uniform(-0.03, 0.03)
        vals.append(min(max(v, 0.03), 0.97))
    return vals


def hero(t: dict) -> Svg:
    c = CONTENT
    H, TOP, BLOCK = 316, 34, 246
    label = (f"{c['name']}, Site Reliability Engineer (apprentice) at Welcome to the Jungle, Paris. "
             f"{c['pitch']} Certified CKS, CKA, AWS Solutions Architect Associate and Terraform Associate.")
    svg = Svg(W, H, t, label)
    svg.defs.append(f'<pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">'
                    f'<circle cx="1" cy="1" r="0.9" fill="{t["grid"]}"/></pattern>')
    frame(svg, 0, 0, W, H, t["bg"], t["line"])
    svg.add(f'<rect x="1" y="{TOP}" width="{W - 2}" height="{BLOCK - TOP}" fill="url(#dots)"/>')

    # top bar
    svg.add(f'<line x1="1" y1="{TOP}" x2="{W - 1}" y2="{TOP}" stroke="{t["line"]}"/>')
    status_dot(svg, 20, 17.5, t["ok"])
    svg.text(32, 21.5, "all systems operational", MONO, 11, t["ok"])
    svg.text(W - 18, 21.5, "sdedu.cloud · paris, fr", MONO, 11, t["muted"], anchor="end")
    mid = "~/stephane-dedu · README.md"
    svg.text(W / 2, 21.5, mid, MONO, 11, t["faint"], anchor="middle")

    for x, y in ((14, TOP + 12), (W - 14, TOP + 12), (14, BLOCK - 12), (W - 14, BLOCK - 12)):
        svg.add(crosshair(x, y, t["faint"]))

    # identity, left
    x0 = 36
    k1, k2 = c["kicker"]
    end = svg.text(x0, 72, k1, MONOB, 10.5, t["accent"], ls=1.2) + x0
    svg.text(end + 4, 72, f"// {k2}", MONO, 10.5, t["muted"], ls=1.2)
    name_w = svg.text(x0 - 2, 128, c["name"], SERIF, 54, t["ink"])
    assert name_w < 490, name_w
    svg.add(f'<line x1="{x0}" y1="142" x2="{f(x0 + name_w - 4)}" y2="142" stroke="{t["accent"]}" stroke-width="2"/>')
    svg.text(x0, 168, c["pitch"], MONO, 13, t["sub"])
    svg.text(x0, 189, c["stackline"], MONO, 11.5, t["muted"])
    # whoami callout
    parts = [("$ ", MONOB, t["accent"]), ("whoami", MONOB, t["ink"]), ("  # ", MONO, t["muted"]), (c["whoami"], MONO, t["sub"])]
    tw = sum(face.width(s, 11.5) for s, face, _ in parts)
    bw = tw + 30
    svg.add(f'<polygon points="{chamfer(x0, 204, bw, 26)}" fill="{t["surface"]}" stroke="{t["accent"]}"/>')
    endx = svg.run(x0 + 12, 221, parts, 11.5)
    svg.add(f'<rect class="caret" x="{f(endx + 3)}" y="211" width="7" height="13" fill="{t["accent"]}"/>')
    svg.css.append(".caret{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")
    assert x0 + bw < 540, bw

    # golden signals panel, right
    px, py, pw, ph = 560, 50, 258, 178
    frame(svg, px, py, pw, ph, t["surface"], t["line"], rx=4)
    svg.text(px + 14, py + 21, "GOLDEN SIGNALS", MONOB, 9.5, t["sub"], ls=1.1)
    svg.text(px + pw - 14, py + 21, "SRE BOOK · CH.6", MONO, 9.5, t["muted"], anchor="end", ls=0.6)
    svg.add(f'<line x1="{px + 1}" y1="{py + 31}" x2="{px + pw - 1}" y2="{py + 31}" stroke="{t["line"]}"/>')
    gx0, gx1 = px + 92, px + pw - 14
    rows = [("LATENCY", "latency"), ("TRAFFIC", "traffic"), ("ERRORS", "errors"), ("SATURATION", "saturation")]
    rh = (ph - 31) / len(rows)
    n = 44
    for i, (lab, kind) in enumerate(rows):
        top = py + 31 + i * rh
        cy = top + rh / 2
        if i:
            svg.add(f'<line x1="{px + 1}" y1="{f(top)}" x2="{px + pw - 1}" y2="{f(top)}" stroke="{t["grid"]}"/>')
        svg.text(px + 14, cy + 3.5, lab, MONO, 9.5, t["muted"], ls=0.8)
        vals = sparkline(7 + i, n, kind)
        y_lo, y_hi = top + rh - 9, top + 9
        pts = [(gx0 + (gx1 - gx0) * j / (n - 1), y_lo - (y_lo - y_hi) * v) for j, v in enumerate(vals)]
        d = "M" + " L".join(f"{f(a)} {f(b)}" for a, b in pts)
        color = {"latency": t["accent"], "traffic": t["accent"], "errors": t["warn"], "saturation": t["ok"]}[kind]
        if kind == "traffic":
            svg.add(f'<path d="{d} L{f(gx1)} {f(y_lo)} L{f(gx0)} {f(y_lo)} Z" fill="{color}" opacity="0.12"/>')
        if kind == "latency":
            slo_y = y_lo - (y_lo - y_hi) * 0.78
            svg.add(f'<line x1="{f(gx0)}" y1="{f(slo_y)}" x2="{f(gx1)}" y2="{f(slo_y)}" stroke="{t["warn"]}" '
                    f'stroke-dasharray="3 3" opacity="0.9"/>')
            svg.text(gx0 - 6, slo_y + 3, "SLO", MONOB, 7.5, t["warn"], anchor="end")
        svg.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.4" stroke-linejoin="round"/>')
    scan_w = gx1 - gx0
    svg.add(f'<line class="scan" x1="{f(gx0)}" y1="{py + 34}" x2="{f(gx0)}" y2="{py + ph - 3}" '
            f'stroke="{t["ink"]}" stroke-width="1" opacity="0.35"/>')
    svg.css.append(f".scan{{animation:scan 11s linear infinite}}"
                   f"@keyframes scan{{from{{transform:translateX(0)}}to{{transform:translateX({f(scan_w)}px)}}}}")

    # title block
    svg.add(f'<line x1="1" y1="{BLOCK}" x2="{W - 1}" y2="{BLOCK}" stroke="{t["line"]}"/>')
    svg.add(f'<rect x="1" y="{BLOCK + .5}" width="{W - 2}" height="{H - BLOCK - 2}" rx="5" fill="{t["surface"]}"/>')
    cw = W / len(c["facts"])
    for i, (lab, val, det) in enumerate(c["facts"]):
        cx = i * cw
        if i:
            svg.add(f'<line x1="{f(cx)}" y1="{BLOCK}" x2="{f(cx)}" y2="{H - 1}" stroke="{t["line"]}"/>')
        svg.text(cx + 20, BLOCK + 19, lab, MONOB, 9, t["muted"], ls=1.2)
        vw = svg.text(cx + 20, BLOCK + 43, val, SERIF, 19, t["ink"])
        dw = svg.text(cx + 20, BLOCK + 60, det, MONO, 10.5, t["muted"])
        assert max(vw, dw) < cw - 30, (val, vw, dw)
    return svg


# --------------------------------------------------------------------------- buttons and section strips


def button(t: dict, idx: int, lab: str, url: str) -> Svg:
    num = f"[{idx:02d}]"
    size = 12
    tw = MONOB.width(num, size) + 8 + MONO.width(lab, size)
    w = math.ceil(tw + 24 + 16)
    svg = Svg(w, 32, t, f"{num} {lab}")
    svg.add(f'<polygon points="{chamfer(0.5, 0.5, w - 1, 31, 8)}" fill="{t["surface"]}" stroke="{t["line"]}"/>')
    svg.add(f'<rect x="0.5" y="0.5" width="3" height="31" fill="{t["accent"]}"/>')
    x = svg.run(13, 20.5, [(num, MONOB, t["accent"])], size) + 8
    x = svg.run(x, 20.5, [(lab, MONO, t["ink"])], size)
    svg.add(arrow_ne(x + 8, 12.5, t["muted"], s=6.5, sw=1.3))
    return svg


def section(t: dict, key: str) -> Svg:
    num, title, note = CONTENT["sections"][key]
    svg = Svg(W, 50, t, f"{num} {title}")
    svg.add(f'<rect x="0" y="20" width="8" height="8" fill="{t["accent"]}"/>')
    svg.text(16, 29, num, MONOB, 11, t["accent"])
    tw = svg.text(42, 32, title, SERIF, 23, t["ink"])
    nw = svg.text(W, 29, note, MONO, 10, t["muted"], anchor="end", ls=1)
    svg.add(f'<line x1="{f(42 + tw + 16)}" y1="25.5" x2="{f(W - nw - 16)}" y2="25.5" stroke="{t["faint"]}" '
            f'stroke-dasharray="2 5"/>')
    return svg


# --------------------------------------------------------------------------- certifications


def cert(t: dict, code: str, issuer: str, name: str, issued: str, i: int, n: int) -> Svg:
    cw, dx, w = slot(i, n)
    h = 160
    svg = Svg(w, h, t, f"{code}: {name}, {issuer}, issued {issued.title()}")
    svg.canvas = (cw, dx)
    frame(svg, 0, 0, w, h, t["surface"], t["line"], rx=4)
    svg.add(f'<rect x="0.5" y="0.5" width="{w - 1}" height="3" rx="1.5" fill="{t["accent"]}"/>')
    svg.text(14, 25, issuer.upper(), MONOB, 8.5, t["muted"], ls=1)
    size = 40 if SERIF.width(code, 40) < 118 else 118 / SERIF.width(code, 1)
    svg.text(13, 74, code, SERIF, size, t["ink"])
    # seal
    cx, cy = w - 34, 56
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="19" fill="none" stroke="{t["ok"]}" stroke-dasharray="2.2 2.6" opacity="0.9"/>',
            f'<circle cx="{cx}" cy="{cy}" r="13" fill="none" stroke="{t["ok"]}" opacity="0.45"/>',
            f'<path d="M{cx - 6} {cy} L{cx - 1.5} {cy + 4.5} L{cx + 6.5} {cy - 4.5}" fill="none" stroke="{t["ok"]}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    lines = wrap(name, MONO, 10.5, w - 28)
    assert len(lines) <= 3, lines
    for i, line in enumerate(lines):
        svg.text(14, 98 + i * 14, line, MONO, 10.5, t["sub"])
    svg.add(f'<line x1="1" y1="{h - 30}" x2="{w - 1}" y2="{h - 30}" stroke="{t["line"]}" stroke-dasharray="2 3"/>')
    svg.text(14, h - 11, f"ISSUED {issued}", MONO, 9, t["muted"], ls=0.8)
    rw = svg.text(w - 26, h - 11, "WRITE-UP", MONOB, 9, t["accent"], anchor="end", ls=0.8)
    svg.add(arrow_ne(w - 21, h - 19, t["accent"], s=6, sw=1.3))
    return svg


# --------------------------------------------------------------------------- stack


def stack(t: dict) -> Svg:
    x_chip, x_end, chip_h, size, pad, gap = 214, W - 20, 24, 11.5, 10, 6
    rows = []
    for lab, items in CONTENT["stack"]:
        lines, cur, x = [], [], x_chip
        for item in items:
            main = item.startswith("*")
            text = item.lstrip("*")
            cw = MONO.width(text, size) + 2 * pad
            if cur and x + cw > x_end:
                lines.append(cur)
                cur, x = [], x_chip
            cur.append((text, main, x, cw))
            x += cw + gap
        lines.append(cur)
        rows.append((lab, lines))
    row_pad, line_h = 12, chip_h + 6
    h = 16 + sum(2 * row_pad + len(lines) * line_h - 6 for _, lines in rows) + 4
    label = "Stack. " + " ".join(f"{lab}: {', '.join(i.lstrip('*') for i in items)}." for lab, items in CONTENT["stack"])
    svg = Svg(W, h, t, label)
    frame(svg, 0, 0, W, h, t["surface"], t["line"], rx=4)
    y = 10
    for r, (lab, lines) in enumerate(rows):
        block = 2 * row_pad + len(lines) * line_h - 6
        if r:
            svg.add(f'<line x1="20" y1="{f(y)}" x2="{W - 20}" y2="{f(y)}" stroke="{t["grid"]}"/>')
        top = y + row_pad
        svg.add(f'<rect x="20" y="{f(top + 5)}" width="3" height="14" fill="{t["accent"]}"/>')
        svg.text(32, top + 16, lab.upper(), MONOB, 10, t["ink"], ls=0.9)
        for li, line in enumerate(lines):
            cy = top + li * line_h
            for text, main, x, cw in line:
                stroke = t["accent"] if main else t["line"]
                fill = t["accent"] if main else t["sub"]
                svg.add(f'<rect x="{f(x + .5)}" y="{f(cy + .5)}" width="{f(cw - 1)}" height="{chip_h - 1}" rx="3" '
                        f'fill="{t["chip"]}" stroke="{stroke}"/>')
                svg.text(x + pad, cy + 16.5, text, MONOB if main else MONO, size, fill)
        y += block
    return svg


# --------------------------------------------------------------------------- project cards


def schematic_vllm(svg: Svg, t: dict, x, y, w, h) -> None:
    a, m = t["accent"], t["muted"]
    svg.add(f'<rect x="{x + 8}" y="{y + 26}" width="{w - 16}" height="{h - 34}" rx="4" fill="none" stroke="{t["faint"]}" stroke-dasharray="3 3"/>')
    svg.text(x + 14, y + 39, "EKS", MONOB, 8, m, ls=0.8)
    # ingress arrow
    svg.add(f'<path d="M{x + w / 2} {y + 6} V{y + 22}" stroke="{a}" stroke-width="1.3"/>'
            f'<path d="M{x + w / 2 - 3.5} {y + 18} L{x + w / 2} {y + 22.5} L{x + w / 2 + 3.5} {y + 18}" fill="none" stroke="{a}" stroke-width="1.3"/>')
    nw = (w - 16 - 18) / 2
    for i in range(2):
        nx = x + 14 + i * (nw + 6)
        ny = y + 46
        svg.add(f'<rect x="{f(nx)}" y="{ny}" width="{f(nw)}" height="{h - 62}" rx="2" fill="{t["chip"]}" stroke="{t["line"]}"/>')
        svg.text(nx + nw / 2, ny + 11, "GPU", MONOB, 7.5, m, anchor="middle", ls=0.6)
        for j in range(2):
            px = nx + 6 + j * ((nw - 12 - 6) / 2 + 6)
            pw = (nw - 12 - 6) / 2
            cls = ' class="pod"' if (i, j) == (1, 0) else ""
            svg.add(f'<rect{cls} x="{f(px)}" y="{ny + 16}" width="{f(pw)}" height="{f(pw)}" rx="1.5" fill="{a}" opacity="0.85"/>')
    svg.css.append(".pod{animation:pod 3s ease-in-out infinite}@keyframes pod{50%{opacity:.25}}")


def schematic_fissure(svg: Svg, t: dict, x, y, w, h) -> None:
    a, m, ln = t["accent"], t["muted"], t["line"]
    cx = x + w / 2
    # ALB
    svg.add(f'<rect x="{f(cx - 26)}" y="{y + 4}" width="52" height="16" rx="2" fill="{t["chip"]}" stroke="{a}"/>')
    svg.text(cx, y + 15.5, "ALB", MONOB, 8, a, anchor="middle", ls=0.6)
    # tasks
    for i, dx in enumerate((-22, 22)):
        tx = cx + dx
        svg.add(f'<path d="M{f(cx)} {y + 20} V{y + 28} H{f(tx)} V{y + 36}" fill="none" stroke="{m}"/>')
        svg.add(f'<rect x="{f(tx - 17)}" y="{y + 36}" width="34" height="18" rx="2" fill="{t["chip"]}" stroke="{ln}"/>')
        svg.text(tx, y + 48, "task", MONO, 8, m, anchor="middle")
        svg.add(f'<path d="M{f(tx)} {y + 54} V{y + 62} H{f(cx)}" fill="none" stroke="{m}"/>')
    svg.add(f'<path d="M{f(cx)} {y + 62} V{y + 68}" stroke="{m}"/>')
    # RDS primary + standby
    for i, (dx, op) in enumerate(((-15, 1), (15, 0.45))):
        dbx = cx + dx
        top = y + 70
        dash = '' if i == 0 else ' stroke-dasharray="2 2"'
        svg.add(f'<path d="M{f(dbx - 11)} {top + 3} V{top + 17} A11 3 0 0 0 {f(dbx + 11)} {top + 17} V{top + 3}" '
                f'fill="{t["chip"]}" stroke="{a}" opacity="{op}"{dash}/>'
                f'<ellipse cx="{f(dbx)}" cy="{top + 3}" rx="11" ry="3" fill="{t["chip"]}" stroke="{a}" opacity="{op}"{dash}/>')
    svg.text(cx, y + h - 3, "MULTI-AZ", MONOB, 7, m, anchor="middle", ls=0.8)


def project(t: dict, p: dict, i: int, n: int) -> Svg:
    cw, dx, w = slot(i, n)
    h = 236
    svg = Svg(w, h, t, f"{p['title']}. {p['summary']}" + (f" {p['highlight'][0]} to {p['highlight'][1]}." if p["highlight"] else ""))
    svg.canvas = (cw, dx)
    frame(svg, 0, 0, w, h, t["surface"], t["line"], rx=4)
    # tag + status
    tw = MONOB.width(p["tag"], 9.5, 0.8) + 22
    svg.add(f'<polygon points="{chamfer(14, 14, tw, 20, 6)}" fill="{t["accent"]}"/>')
    svg.text(25, 28, p["tag"], MONOB, 9.5, t["accentFg"], ls=0.8)
    status, tone = p["status"]
    sw = svg.text(w - 16, 28, status, MONOB, 9, t[tone], anchor="end", ls=0.9)
    status_dot(svg, w - 16 - sw - 9, 25, t[tone], r=3) if tone == "warn" else \
        svg.add(f'<circle cx="{f(w - 16 - sw - 9)}" cy="25" r="3" fill="{t[tone]}"/>')
    # title + summary
    svg.text(15, 67, p["title"], SERIF, 23, t["ink"])
    text_w = 268
    lines = wrap(p["summary"], MONO, 11, text_w)
    assert len(lines) <= 5, lines
    for i, line in enumerate(lines):
        svg.text(16, 92 + i * 16, line, MONO, 11, t["sub"])
    # schematic box (right of the text column)
    sx, sy, sw_, sh = w - 117, 48, 103, 104
    assert 16 + text_w < sx - 8
    svg.add(f'<rect x="{sx + .5}" y="{sy + .5}" width="{sw_ - 1}" height="{sh - 1}" rx="3" fill="{t["bg"]}" stroke="{t["line"]}"/>')
    {"vllm": schematic_vllm, "fissure": schematic_fissure}[p["id"]](svg, t, sx, sy, sw_, sh)
    svg.text(sx + sw_ / 2, sy + sh + 14, f"FIG. {p['tag'][-1]}", MONO, 8, t["muted"], anchor="middle", ls=1)
    # highlight
    hy = 92 + len(lines) * 16 + 14
    if p["highlight"]:
        old, new = p["highlight"]
        hy = max(hy, 186)
        x = svg.run(16, hy, [(old, MONO, t["muted"])], 11.5)
        svg.add(f'<line x1="16" y1="{hy - 4}" x2="{f(x)}" y2="{hy - 4}" stroke="{t["muted"]}"/>')
        svg.add(arrow_right(x + 8, hy - 4, 16, t["ok"]))
        svg.run(x + 32, hy, [(new, MONOB, t["ok"])], 11.5)
    # footer
    fy = h - 34
    svg.add(f'<line x1="1" y1="{fy}" x2="{w - 1}" y2="{fy}" stroke="{t["line"]}" stroke-dasharray="2 3"/>')
    x = svg.run(16, h - 13, [("BOM ", MONOB, t["muted"]), (p["bom"], MONO, t["muted"])], 10)
    cw = svg.text(w - 28, h - 13, p["cta"].upper(), MONOB, 9.5, t["accent"], anchor="end", ls=0.8)
    svg.add(arrow_ne(w - 22, h - 21, t["accent"], s=6, sw=1.3))
    assert x < w - 28 - cw - 12, p["bom"]
    return svg


# --------------------------------------------------------------------------- experience


def metric_value(svg: Svg, x, y, value: str, t: dict, size=18) -> float:
    """Draw a metric value; "a -> b" gets a drawn arrow instead of a glyph."""
    if " -> " in value:
        left, right = value.split(" -> ")
        x1 = x + svg.text(x, y, left, SERIF, size, t["muted"])
        svg.add(arrow_right(x1 + 6, y - size * 0.3, 13, t["ok"]))
        return x1 + 26 + svg.text(x1 + 26, y, right, SERIF, size, t["ink"]) - x
    return svg.text(x, y, value, SERIF, size, t["ink"])


def experience(t: dict) -> Svg:
    entries = CONTENT["experience"]
    x_date, x_body, size, lh = 58, 236, 11, 16.5
    body_w = W - 22 - x_body
    laid = []
    y = 40
    for e in entries:
        base = y + 34
        mtop = base + 30
        btop = mtop + 46 + 26
        bullets = [wrap(b, MONO, size, body_w - 16) for b in e["bullets"]]
        yy = btop
        for lines in bullets:
            yy += len(lines) * lh + 6
        laid.append((e, base, mtop, btop, bullets))
        y = yy + 14
    h = y + 4
    label = "Experience. " + " ".join(
        f"{e['role']} ({e['note']}) at {e['org']}, {e['dates']}. " + " ".join(e["bullets"]) for e in entries)
    svg = Svg(W, h, t, label)
    frame(svg, 0, 0, W, h, t["surface"], t["line"], rx=4)
    svg.text(20, 25, "$ kubectl rollout history deployment/stephane", MONO, 10.5, t["muted"])
    svg.text(W - 20, 25, f"{len(entries)} REVISIONS", MONOB, 9, t["muted"], anchor="end", ls=1)
    svg.add(f'<line x1="1" y1="40" x2="{W - 1}" y2="40" stroke="{t["line"]}"/>')
    dots = [base - 5 for _, base, *_ in laid]
    svg.add(f'<line x1="34" y1="{f(dots[0])}" x2="34" y2="{f(dots[-1])}" stroke="{t["line"]}" stroke-width="1.5"/>')
    for i, (e, base, mtop, btop, bullets) in enumerate(laid):
        if i:
            svg.add(f'<line x1="{x_date}" y1="{f(base - 34)}" x2="{W - 20}" y2="{f(base - 34)}" stroke="{t["grid"]}"/>')
        if e["current"]:
            status_dot(svg, 34, base - 5, t["ok"], r=4.5)
        else:
            svg.add(f'<circle cx="34" cy="{f(base - 5)}" r="4.5" fill="{t["surface"]}" stroke="{t["muted"]}" stroke-width="1.5"/>')
        svg.text(x_date, base - 1, e["dates"], MONO, 11.5, t["ink"])
        svg.text(x_date, base + 17, e["rev"], MONOB, 8.5, t["ok"] if e["current"] else t["muted"], ls=1)
        rw = svg.text(x_body, base, e["role"], SERIF, 20, t["ink"])
        ow = svg.text(x_body + rw + 10, base - 1, f"@ {e['org']}", MONOB, 11.5, t["accent"])
        assert x_body + rw + 10 + ow < W - 20, e["role"]
        svg.text(x_body, base + 18, e["note"], MONO, 10.5, t["muted"])
        # metric tiles
        n = len(e["metrics"])
        tw = (body_w - (n - 1) * 8) / n
        for j, (val, lab) in enumerate(e["metrics"]):
            tx = x_body + j * (tw + 8)
            svg.add(f'<rect x="{f(tx + .5)}" y="{f(mtop + .5)}" width="{f(tw - 1)}" height="45" rx="3" '
                    f'fill="{t["chip"]}" stroke="{t["line"]}"/>')
            svg.add(f'<rect x="{f(tx + .5)}" y="{f(mtop + .5)}" width="2.5" height="45" fill="{t["ok"] if e["current"] else t["accent"]}"/>')
            vw = metric_value(svg, tx + 12, mtop + 22, val, t)
            lw = svg.text(tx + 12, mtop + 37, lab, MONO, 9, t["muted"])
            assert max(vw, lw) < tw - 18, (val, lab, vw, lw, tw)
        # bullets
        yy = btop
        for lines in bullets:
            svg.add(f'<rect x="{x_body + 1}" y="{f(yy - 6.5)}" width="5" height="5" fill="{t["faint"]}"/>')
            for li, line in enumerate(lines):
                svg.text(x_body + 16, yy + li * lh, line, MONO, size, t["sub"])
            yy += len(lines) * lh + 6
    return svg


def certs_next(t: dict) -> Svg:
    items = CONTENT["certs_next"]
    h = 40
    svg = Svg(W, h, t, "In progress: " + ", ".join(items))
    svg.add(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="4" fill="{t["surface"]}" '
            f'stroke="{t["line"]}" stroke-dasharray="4 3"/>')
    svg.add(f'<circle class="spin" cx="22" cy="20" r="6" fill="none" stroke="{t["warn"]}" stroke-width="1.8" '
            f'stroke-dasharray="22 16" stroke-linecap="round"/>')
    svg.css.append(".spin{transform-box:fill-box;transform-origin:center;animation:spin 1.6s linear infinite}"
                   "@keyframes spin{to{transform:rotate(360deg)}}")
    x = 38 + svg.text(38, 24, "IN PROGRESS", MONOB, 9.5, t["warn"], ls=1) + 18
    for k, item in enumerate(items):
        if k:
            x += svg.text(x, 24, "  ·  ", MONO, 11, t["faint"])
        x += svg.text(x, 24, item, MONO, 11, t["sub"])
    assert x < W - 16, x
    return svg


# --------------------------------------------------------------------------- build


def pic(name: str, alt: str, size: str, url: str | None = None) -> str:
    img = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg">'
           f'<img src="./assets/{name}-light.svg" alt="{esc(alt)}" {size}></picture>')
    return f'<a href="{url}">{img}</a>' if url else img


def readme(light: dict[str, Svg]) -> str:
    c = CONTENT
    alt = lambda name: light[f"{name}-light"].label  # noqa: E731
    full, btn = 'width="100%"', 'height="32"'
    sec = lambda key: f"<p>{pic(f'sec-{key}', alt(f'sec-{key}'), full)}</p>"  # noqa: E731
    out = [
        "<!-- Generated by scripts/build.py from its CONTENT block: edit it there, then rebuild. -->",
        "<!-- Light and dark SVG skin in the style of GitSkins (https://github.com/Furina-he/gitskins). -->",
        "",
        f"<p>{pic('hero', alt('hero'), full, 'https://sdedu.cloud')}</p>",
        "",
        "<p>",
        *[f"  {pic(f'btn-{bid}', alt(f'btn-{bid}'), btn, url)}" for bid, _, url in c["links"]],
        "</p>",
        "",
        sec("certs"),
        "",
        "<p>",
        "  " + "".join(pic(f"cert-{cid}", alt(f"cert-{cid}"), f'width="{100 // len(c["certs"])}%"', url)
                            for cid, *_, url in c["certs"]),
        "</p>",
        f"<p>{pic('certs-next', alt('certs-next'), full)}</p>",
        "",
        sec("experience"),
        "",
        f"<p>{pic('experience', alt('experience'), full)}</p>",
        "",
        sec("work"),
        "",
        "<p>",
        "  " + "".join(pic(f"card-{p['id']}", alt(f"card-{p['id']}"), f'width="{100 // len(c["projects"])}%"', p["url"])
                            for p in c["projects"]),
        "</p>",
        "",
        sec("stack"),
        "",
        f"<p>{pic('stack', alt('stack'), full)}</p>",
        "",
        "<details>",
        "<summary>Plain-text version</summary>",
        "",
        f"### {c['name']}",
        "",
        "Site Reliability Engineer (apprentice) on the Platform team at Welcome to the Jungle, Paris. "
        "Master's student in Cloud Engineering. I came to infra from the application side.",
        "",
        "**Certifications.** " + "; ".join(f"[{code}]({url}) {name}, {issued.title()}"
                                           for _, code, _, name, issued, url in c["certs"])
        + ". In progress: " + ", ".join(c["certs_next"]) + ".",
        "",
        "**Experience**",
        "",
    ]
    for e in c["experience"]:
        out.append(f"- {e['role']}, {e['org']} ({e['note']}), {e['dates']}")
        out.extend(f"  - {b}" for b in e["bullets"])
    out += ["", "**Featured work**", ""]
    for p in c["projects"]:
        extra = f" {p['highlight'][0]} to {p['highlight'][1]}." if p["highlight"] else ""
        out.append(f"- [{p['title']}]({p['url']}): {p['summary']}{extra}")
    out += ["", "**Stack**", ""]
    out += [f"- {lab}: {', '.join(i.lstrip('*') for i in items)}" for lab, items in c["stack"]]
    out += ["", " · ".join(f"[{lab}]({url})" for _, lab, url in c["links"]), "", "</details>", ""]
    return "\n".join(out)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files: dict[str, Svg] = {}
    for mode, t in THEMES.items():
        files[f"hero-{mode}"] = hero(t)
        for i, (bid, lab, url) in enumerate(CONTENT["links"], 1):
            files[f"btn-{bid}-{mode}"] = button(t, i, lab, url)
        for key in CONTENT["sections"]:
            files[f"sec-{key}-{mode}"] = section(t, key)
        for i, (cid, code, issuer, name, issued, _) in enumerate(CONTENT["certs"]):
            files[f"cert-{cid}-{mode}"] = cert(t, code, issuer, name, issued, i, len(CONTENT["certs"]))
        files[f"certs-next-{mode}"] = certs_next(t)
        files[f"stack-{mode}"] = stack(t)
        for i, p in enumerate(CONTENT["projects"]):
            files[f"card-{p['id']}-{mode}"] = project(t, p, i, len(CONTENT["projects"]))
        files[f"experience-{mode}"] = experience(t)
    total = 0
    for name, svg in files.items():
        data = svg.render()
        ET.fromstring(data)  # must be well-formed XML
        assert "<script" not in data
        (OUT / f"{name}.svg").write_text(data, encoding="utf-8")
        total += len(data)
    (ROOT / "README.md").write_text(readme({k: v for k, v in files.items() if k.endswith("-light")}), encoding="utf-8")
    print(f"{len(files)} SVGs, {total / 1024:.0f} KiB in {OUT}; README.md written")


if __name__ == "__main__":
    main()
