#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Icone famiglia TushiOS (revamp): stessa squircle, tinta propria per app
glifo bianco semplice e spesso (leggibile a 32px) per ogni app.

Genera assets/icons-svg/tushios-<app>.svg (canonici) e
assets/icons/tushios-<app>-<size>.png (16..256) con numpy+PIL, come
generate-assets.py per il logo. Colori da branding/palette.json.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
PALETTE = json.loads(open(os.path.join(
    HERE, "..", "branding", "palette.json"), encoding="utf-8").read())
C = PALETTE["colors"]


def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


WHITE = (255, 255, 255, 255)
DOT = _rgb(C["cyanPale"]) + (255,)
NAVY = _rgb(C["navy"]) + (255,)
SIZES = (16, 22, 24, 32, 48, 64, 128, 256)

# Glifi SVG (viewBox 512, tratti bianchi spessi): stessa geometria dei PNG.
GLYPHS_SVG = {
    "recovery": (
        '<path d="M356 196 A112 112 0 1 0 368 300" fill="none" '
        'stroke="#ffffff" stroke-width="52" stroke-linecap="round"/>'
        '<path d="M368 128 L368 224 L272 224 Z" fill="#ffffff"/>'),
    "emergency": (
        '<circle cx="256" cy="256" r="118" fill="none" stroke="#ffffff" '
        'stroke-width="54"/>'
        '<circle cx="256" cy="256" r="34" fill="#ffffff"/>'
        '<path d="M256 138 L256 192 M256 320 L256 374 M138 256 L192 256 '
        'M320 256 L374 256" stroke="#ffffff" stroke-width="40" '
        'stroke-linecap="round"/>'),
    "gaming": (
        '<rect x="104" y="176" width="304" height="168" rx="84" '
        'fill="#ffffff"/>'
        '<path d="M176 224 L176 296 M140 260 L212 260" stroke="#0b1533" '
        'stroke-width="30" stroke-linecap="round"/>'
        '<circle cx="316" cy="232" r="20" fill="#2563eb"/>'
        '<circle cx="356" cy="272" r="20" fill="#7c3aed"/>'
        '<circle cx="276" cy="272" r="20" fill="#22d3ee"/>'),
    "windows": (
        '<rect x="132" y="132" width="112" height="112" rx="24" '
        'fill="#ffffff"/><rect x="268" y="132" width="112" height="112" '
        'rx="24" fill="#ffffff"/><rect x="132" y="268" width="112" '
        'height="112" rx="24" fill="#ffffff"/>'
        '<rect x="268" y="268" width="112" height="112" rx="24" '
        'fill="#67e8f9"/>'),
    "updater": (
        '<path d="M256 356 L256 196 M176 268 L256 176 L336 268" '
        'fill="none" stroke="#ffffff" stroke-width="56" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M148 396 L364 396" stroke="#67e8f9" stroke-width="40" '
        'stroke-linecap="round"/>'),
    "installer": (
        '<path d="M256 140 L256 316 M176 240 L256 332 L336 240" '
        'fill="none" stroke="#ffffff" stroke-width="56" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M140 348 L140 396 L372 396 L372 348" fill="none" '
        'stroke="#67e8f9" stroke-width="40" stroke-linecap="round" '
        'stroke-linejoin="round"/>'),
}

SVG_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!-- TushiOS {name}: icona famiglia, opera originale GPL-3.0-or-later.
     Squircle tinta-app (palette iconTints), glifo bianco spesso. Generata da
     tools/generate-icons.py: non modificare a mano. -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-labelledby="title">
  <title id="title">TushiOS {name}</title>
  <defs>
    <linearGradient id="body" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{cyan}"/>
      <stop offset="0.45" stop-color="{blue}"/>
      <stop offset="1" stop-color="{violet}"/>
    </linearGradient>
    <radialGradient id="sheen" cx="0.5" cy="-0.15" r="0.95">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.32"/>
      <stop offset="0.55" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect x="28" y="28" width="456" height="456" rx="132" fill="url(#body)"/>
  <rect x="28" y="28" width="456" height="456" rx="132" fill="url(#sheen)"/>
  <rect x="29" y="29" width="454" height="454" rx="131" fill="none"
        stroke="#ffffff" stroke-opacity="0.18" stroke-width="2"/>
  {glyph}
</svg>
"""


def _mix(a, b, t):
    a = np.array(a, dtype=np.float32) / 255.0
    b = np.array(b, dtype=np.float32) / 255.0
    return a[None, None, :] * (1.0 - t[..., None]) + b[None, None, :] * t[..., None]


def _squircle_points(cx, cy, r, exponent=4.4, n=720):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        pts.append((cx + r * math.copysign(abs(c) ** (2 / exponent), c),
                    cy + r * math.copysign(abs(s) ** (2 / exponent), s)))
    return pts


def base(size=512, name=None):
    """Squircle con gradiente tinta-app (palette iconTints), senza glifo.
    Stessa famiglia, riconoscibile a 24-32px nel pannello."""
    ss = 4
    s = size * ss
    k = s / 512.0
    ys, xs = np.mgrid[0:s, 0:s].astype(np.float32)
    t = np.clip((xs + ys) / (2 * s), 0, 1)
    tints = PALETTE.get("iconTints", {})
    pair = tints.get(name) or [C["cyan"], C["violet"]]
    start, end = _rgb(pair[0]), _rgb(pair[1])
    mid = tuple((a + b) // 2 for a, b in zip(start, end))
    img = np.where((t < 0.5)[..., None],
                   _mix(start, mid, np.clip(t / 0.5, 0, 1)),
                   _mix(mid, end, np.clip((t - 0.5) / 0.5, 0, 1)))
    img *= (1.06 - 0.16 * (ys / s))[..., None]
    body = Image.fromarray(
        (np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).polygon(_squircle_points(s / 2, s / 2, 228 * k),
                                 fill=255)
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.paste(body, (0, 0), mask)
    sheen = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([-0.25 * s, -0.55 * s, 1.25 * s, 0.42 * s],
                                  fill=(255, 255, 255, 52))
    sheen = sheen.filter(ImageFilter.GaussianBlur(0.09 * s))
    sheen.putalpha(Image.composite(sheen.getchannel("A"),
                                   Image.new("L", (s, s), 0), mask))
    return Image.alpha_composite(out, sheen), k


def draw_glyph(d, name, k):
    def line(pts, fill, width):
        d.line([(x * k, y * k) for x, y in pts], fill=fill,
               width=max(1, int(width * k)), joint="curve")
        for x, y in (pts[0], pts[-1]):  # cap arrotondati
            r = width * k / 2
            d.ellipse([x * k - r, y * k - r, x * k + r, y * k + r],
                      fill=fill)

    def circle(cx, cy, r, fill=None, outline=None, width=1):
        d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k],
                  fill=fill, outline=outline, width=max(1, int(width * k)))

    if name == "recovery":
        d.arc([144 * k, 144 * k, 368 * k, 368 * k], start=-55, end=235,
              fill=WHITE, width=int(52 * k))
        d.polygon([(368 * k, 128 * k), (368 * k, 224 * k),
                   (272 * k, 224 * k)], fill=WHITE)
    elif name == "emergency":
        circle(256, 256, 118, outline=WHITE, width=54)
        for pts in ([(256, 138), (256, 192)], [(256, 320), (256, 374)],
                    [(138, 256), (192, 256)], [(320, 256), (374, 256)]):
            line(pts, WHITE, 40)
        circle(256, 256, 34, fill=WHITE)
    elif name == "gaming":
        d.rounded_rectangle([104 * k, 176 * k, 408 * k, 344 * k],
                            radius=84 * k, fill=WHITE)
        line([(176, 224), (176, 296)], NAVY, 30)
        line([(140, 260), (212, 260)], NAVY, 30)
        circle(316, 232, 20, fill=_rgb(C["blue"]) + (255,))
        circle(356, 272, 20, fill=_rgb(C["violet"]) + (255,))
        circle(276, 272, 20, fill=_rgb(C["cyan"]) + (255,))
    elif name == "windows":
        for x, y, fill in ((132, 132, WHITE), (268, 132, WHITE),
                           (132, 268, WHITE), (268, 268, DOT)):
            d.rounded_rectangle([x * k, y * k, (x + 112) * k, (y + 112) * k],
                                radius=24 * k, fill=fill)
    elif name == "updater":
        line([(256, 356), (256, 196)], WHITE, 56)
        line([(176, 268), (256, 176), (336, 268)], WHITE, 56)
        line([(148, 396), (364, 396)], DOT, 40)
    elif name == "installer":
        line([(256, 140), (256, 316)], WHITE, 56)
        line([(176, 240), (256, 332), (336, 240)], WHITE, 56)
        line([(140, 348), (140, 396), (372, 396), (372, 348)], DOT, 40)


def icon(name, size=512):
    img, k = base(size, name)
    draw_glyph(ImageDraw.Draw(img), name, k)
    return img.resize((size, size), Image.LANCZOS)


def main():
    svg_dir = os.path.join(ASSETS, "icons-svg")
    png_dir = os.path.join(ASSETS, "icons")
    os.makedirs(svg_dir, exist_ok=True)
    os.makedirs(png_dir, exist_ok=True)
    for name, glyph in GLYPHS_SVG.items():
        pair = PALETTE.get("iconTints", {}).get(
            name, [C["cyan"], C["violet"]])
        mid = "#%02x%02x%02x" % tuple(
            (a + b) // 2 for a, b in zip(_rgb(pair[0]), _rgb(pair[1])))
        svg = SVG_TEMPLATE.format(
            name=name, glyph=glyph, cyan=pair[0].lower(),
            blue=mid, violet=pair[1].lower())
        with open(os.path.join(svg_dir, f"tushios-{name}.svg"), "w",
                  encoding="utf-8") as fh:
            fh.write(svg)
        full = icon(name, 512)
        for size in SIZES:
            full.resize((size, size), Image.LANCZOS).save(
                os.path.join(png_dir, f"tushios-{name}-{size}.png"),
                optimize=True)
        print(f"tushios-{name}: svg + png {SIZES}")


if __name__ == "__main__":
    main()
