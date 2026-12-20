#!/usr/bin/env python3
"""Genera gli asset PNG TushiOS (logo, icone, wallpaper, barre Plymouth).

Gli SVG in assets/ sono la sorgente vettoriale canonica e descrivono la
stessa composizione; questo script la rende in PNG con numpy+PIL senza
dipendere da rsvg-convert/Inkscape (i filtri di blur SVG renderebbero
comunque in modo diverso da renderer a renderer).

Design (originale, nessun asset Microsoft):
  - Logo: squircle con gradiente ciano -> blu -> viola, "T" bianca
    geometrica con barra leggermente arcuata e punto-accento ciano
    allineato alla linea di base. Tratti spessi: leggibile a 32px.
  - Wallpaper "bloom": petali di luce morbidi e sovrapposti su fondo
    blu notte, meta' sinistra calma per icone e card di login, grana
    finissima (dithering) contro il banding dei gradienti.

Uso:
  python3 tools/generate-assets.py            # tutti gli asset
  python3 tools/generate-assets.py --quick    # solo anteprime piccole

Licenza: GPL-3.0-or-later.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
PLYMOUTH = os.path.join(HERE, "..", "plymouth")

# Palette (vedi branding/palette.json - tenere allineati).
NAVY = (7, 11, 30)        # #070B1E fondo profondo
NAVY2 = (11, 21, 51)      # #0B1533
INDIGO = (20, 16, 56)     # #141038
CYAN = (34, 211, 238)     # #22D3EE
SKY = (56, 189, 248)      # #38BDF8
BLUE = (37, 99, 235)      # #2563EB
VIOLET = (124, 58, 237)   # #7C3AED
PURPLE = (168, 85, 247)   # #A855F7
TEAL = (14, 116, 144)     # #0E7490
DOT = (103, 232, 249)     # #67E8F9


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(a, b, t):
    a = np.array(a, dtype=np.float32) / 255.0
    b = np.array(b, dtype=np.float32) / 255.0
    return a[None, None, :] * (1.0 - t[..., None]) + b[None, None, :] * t[..., None]


def screen(base, color, alpha):
    return 1.0 - (1.0 - base) * (1.0 - color * alpha[..., None])


def wallpaper(w, h):
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    X = xs / h
    Y = ys / h
    xn = xs / w
    yn = Y
    t = np.clip(0.25 * xn + 0.75 * yn, 0, 1)
    img = mix(NAVY2, INDIGO, smoothstep(0.0, 1.0, t))
    img *= (1.0 - 0.35 * smoothstep(0.55, 0.0, xn))[..., None]

    def glow(cx, cy, rx, ry, color, strength):
        nonlocal img
        d = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
        a = np.exp(-d * 2.2) * strength
        img = screen(img, np.array(color, np.float32)[None, None, :] / 255.0, a)

    glow(0.25, 0.05, 0.85, 0.55, TEAL, 0.22)
    glow(1.55, 0.95, 0.95, 0.65, VIOLET, 0.45)
    glow(1.62, 0.08, 0.70, 0.45, PURPLE, 0.30)
    glow(1.16, 0.56, 0.62, 0.62, BLUE, 0.32)

    def petal(cx, cy, angle_deg, length, width, col_a, col_b, alpha,
              bend=0.10, shade=0.85):
        nonlocal img
        th = math.radians(angle_deg)
        cx += math.cos(th) * length * 0.42   # base al fuoco, punta fuori
        cy += math.sin(th) * length * 0.42
        dx, dy = X - cx, Y - cy
        u = (dx * math.cos(th) + dy * math.sin(th)) / length + 0.5
        v = (-dx * math.sin(th) + dy * math.cos(th)) / length
        prof = np.sin(np.pi * np.clip(u, 0, 1) ** 0.85) ** 0.75 * (1.0 - 0.30 * u)
        half = np.maximum(width / length * 0.5 * prof, 1e-4)
        centerline = bend * np.sin(np.pi * np.clip(u, 0, 1)) * (width / length)
        d = np.abs(v - centerline) / half
        mask = smoothstep(1.0, 0.80, d) * smoothstep(-0.02, 0.10, u) \
            * smoothstep(1.02, 0.92, u)
        side = np.clip((v - centerline) / half, -1, 1)
        fold = 1.18 - shade * smoothstep(-1.0, 1.0, side)
        crest = np.exp(-((side + 0.55) ** 2) / 0.08) * 0.18
        color = mix(col_a, col_b, smoothstep(0.0, 1.0, np.clip(u, 0, 1)))
        color = np.clip(color * (fold + crest)[..., None], 0, 1)
        a = (mask * alpha)[..., None]
        img = img * (1.0 - a) + color * a
        rim = np.exp(-((d - 0.92) ** 2) / 0.02) * smoothstep(0.2, -0.6, side) \
            * smoothstep(0.05, 0.35, u) * smoothstep(1.0, 0.8, u)
        img = screen(img, np.array((186, 230, 253), np.float32)[None, None, :] / 255.0,
                     rim * alpha * 0.16)

    fx, fy = 1.16, 0.56
    petal(fx, fy, -108, 1.75, 0.70, (76, 29, 149), PURPLE, 0.88, bend=0.16)
    petal(fx, fy, -64, 2.05, 0.80, (23, 37, 84), VIOLET, 0.90, bend=0.12)
    petal(fx, fy, -18, 2.10, 0.82, (30, 64, 175), SKY, 0.88, bend=0.08)
    petal(fx, fy, 28, 1.95, 0.76, (21, 94, 117), CYAN, 0.85, bend=-0.06)
    petal(fx, fy, 72, 1.65, 0.64, (22, 78, 99), TEAL, 0.88, bend=-0.14)
    petal(fx, fy, 118, 1.45, 0.56, (49, 46, 129), (109, 40, 217), 0.85, bend=-0.18)
    petal(fx, fy, -42, 1.50, 0.44, BLUE, PURPLE, 0.78, bend=0.10)
    petal(fx, fy, 4, 1.45, 0.42, (2, 132, 199), SKY, 0.75, bend=0.02)
    petal(fx, fy, 48, 1.30, 0.38, TEAL, CYAN, 0.72, bend=-0.08)

    petal(fx, fy, 152, 1.60, 0.50, (30, 27, 75), (67, 56, 202), 0.38, bend=-0.22)
    glow(fx, fy, 0.30, 0.30, (147, 197, 253), 0.18)
    glow(fx, fy, 0.13, 0.13, (224, 242, 254), 0.12)

    wave_y = 0.88 + 0.045 * np.sin((xn * 1.6 + 0.15) * 2 * math.pi)
    band = np.exp(-((yn - wave_y) ** 2) / 0.0016)
    ribbon = mix(CYAN, PURPLE, smoothstep(0.1, 0.95, xn))
    img = screen(img, ribbon, band * 0.16)
    band2 = np.exp(-((yn - wave_y - 0.055) ** 2) / 0.004)
    img = screen(img, ribbon, band2 * 0.07)

    vig = 1.0 - 0.28 * smoothstep(0.45, 1.25,
                                  ((xn - 0.52) ** 2 + (yn - 0.5) ** 2) ** 0.5 * 1.4)
    img *= vig[..., None]
    rng = np.random.default_rng(20261219)
    img += (rng.random((h, w, 1), dtype=np.float32) - 0.5) * (2.4 / 255.0)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB")


def _squircle_points(cx, cy, r, exponent=4.4, n=720):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        pts.append((cx + r * math.copysign(abs(c) ** (2 / exponent), c),
                    cy + r * math.copysign(abs(s) ** (2 / exponent), s)))
    return pts


def logo(size=512):
    ss = 4
    s = size * ss
    k = s / 512.0
    ys, xs = np.mgrid[0:s, 0:s].astype(np.float32)
    t = np.clip((xs + ys) / (2 * s), 0, 1)
    img = np.where((t < 0.45)[..., None],
                   mix(CYAN, BLUE, np.clip(t / 0.45, 0, 1)),
                   mix(BLUE, VIOLET, np.clip((t - 0.45) / 0.55, 0, 1)))
    img *= (1.06 - 0.16 * (ys / s))[..., None]
    body = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).polygon(_squircle_points(s / 2, s / 2, 228 * k), fill=255)
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.paste(body, (0, 0), mask)
    sheen = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([-0.25 * s, -0.55 * s, 1.25 * s, 0.42 * s],
                                  fill=(255, 255, 255, 52))
    sheen = sheen.filter(ImageFilter.GaussianBlur(0.09 * s))
    sheen.putalpha(Image.composite(sheen.getchannel("A"),
                                   Image.new("L", (s, s), 0), mask))
    out = Image.alpha_composite(out, sheen)
    edge = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    pts = _squircle_points(s / 2, s / 2, 226.5 * k)
    ImageDraw.Draw(edge).line(pts + [pts[0]], fill=(255, 255, 255, 46),
                              width=max(1, int(2 * k)))
    out = Image.alpha_composite(out, edge)

    def t_points(dy=0.0):
        pts = []
        for i in range(41):
            x = 144 + (368 - 144) * i / 40
            y = 152 - 13 * math.sin(math.pi * i / 40) + dy
            pts.append((x * k, y * k))
        def arc(x0, y0, cx, cy, x1, y1):
            return [(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1) * k,
                     ((1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1 + dy) * k)
                    for t in (0.25, 0.5, 0.75, 1.0)]
        pts += [(368 * k, (196 + dy) * k)]
        pts += arc(368, 196, 368, 212, 352, 212)
        pts += [(288 * k, (212 + dy) * k), (288 * k, (352 + dy) * k)]
        pts += arc(288, 352, 288, 368, 272, 368)
        pts += [(240 * k, (368 + dy) * k)]
        pts += arc(240, 368, 224, 368, 224, 352)
        pts += [(224 * k, (212 + dy) * k), (160 * k, (212 + dy) * k)]
        pts += arc(160, 212, 144, 212, 144, 196)
        return pts

    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.polygon(t_points(7), fill=(8, 20, 60, 90))
    r = 26 * k
    sd.ellipse([(352 * k - r, 349 * k - r), (352 * k + r, 349 * k + r)],
               fill=(8, 20, 60, 90))
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(7 * k)))
    d = ImageDraw.Draw(out)
    d.polygon(t_points(), fill=(255, 255, 255, 255))
    d.ellipse([(352 * k - r, 342 * k - r), (352 * k + r, 342 * k + r)],
              fill=DOT + (255,))
    return out.resize((size, size), Image.LANCZOS)


def progress_bar(width=360, height=8, fill=False):
    ss = 4
    img = Image.new("RGBA", (width * ss, height * ss), (0, 0, 0, 0))
    if fill:
        ys, xs = np.mgrid[0:height * ss, 0:width * ss].astype(np.float32)
        grad = mix(CYAN, VIOLET, xs / (width * ss))
        bar = Image.fromarray((grad * 255).astype(np.uint8), "RGB").convert("RGBA")
        bar.putalpha(235)
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, width * ss - 1, height * ss - 1],
                                            radius=height * ss // 2, fill=255)
        img.paste(bar, (0, 0), m)
    else:
        ImageDraw.Draw(img).rounded_rectangle(
            [0, 0, width * ss - 1, height * ss - 1],
            radius=height * ss // 2, fill=(255, 255, 255, 46))
    return img.resize((width, height), Image.LANCZOS)


def main():
    if "--quick" in sys.argv:
        wallpaper(960, 540).save("/tmp/wallpaper-quick.png")
        logo(512).save("/tmp/logo-quick.png")
        print("quick previews in /tmp")
        return
    os.makedirs(os.path.join(ASSETS, "icons"), exist_ok=True)
    logo(512).save(os.path.join(ASSETS, "tushios.png"), optimize=True)
    print("tushios.png 512x512")
    for size in (16, 22, 24, 32, 48, 64, 128, 256):
        logo(size).save(os.path.join(ASSETS, "icons", f"tushios-{size}.png"),
                        optimize=True)
        print(f"icons/tushios-{size}.png")
    wallpaper(1920, 1080).save(os.path.join(ASSETS, "wallpaper.png"), optimize=True)
    print("wallpaper.png 1920x1080")
    wallpaper(3840, 2160).save(os.path.join(ASSETS, "wallpaper-3840x2160.png"),
                               optimize=True)
    print("wallpaper-3840x2160.png 3840x2160")
    progress_bar(fill=False).save(os.path.join(PLYMOUTH, "progress-track.png"),
                                  optimize=True)
    progress_bar(fill=True).save(os.path.join(PLYMOUTH, "progress-fill.png"),
                                 optimize=True)
    print("plymouth progress bars 360x8")


if __name__ == "__main__":
    main()
