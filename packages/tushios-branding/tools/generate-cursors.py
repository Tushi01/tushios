#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Set cursori TushiOS (revamp): contorno navy, riempimento bianco,
punto accento ciano. Genera file Xcursor (24/32/48 in un file) in
assets/cursors/tushios-cursors/cursors/ + index.theme, dai token
palette.json (cursor). Solo stdlib: rasterizza poligoni con
supersampling, scrive il formato Xcursor a mano.

Fallback dichiarato: se il set manca, breeze_cursors (kcminputrc /
look-and-feel puntano a tushios-cursors solo se installato dal
pacchetto branding; mai cursore invisibile in VM/software renderer:
forme piene, niente trasparenze critiche).
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PALETTE = json.loads((ROOT / "branding" / "palette.json")
                     .read_text(encoding="utf-8"))
CUR = PALETTE["cursor"]
OUT = ROOT / "assets" / "cursors" / CUR["theme"]


def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


FILL = _rgb(CUR["fill"]) + (255,)
OUTLINE = _rgb(CUR["outline"]) + (255,)
ACCENT = _rgb(CUR["accent"]) + (255,)

# Forme in coordinate normalizzate 0..1 (x, y), hotspot incluso.
# Ogni forma: lista di (poligono, colore) disegnati in ordine; il
# contorno si ottiene disegnando il poligono ingrandito dal centroide.
ARROW = [(0.08, 0.04), (0.08, 0.78), (0.28, 0.60), (0.40, 0.92),
         (0.54, 0.86), (0.42, 0.56), (0.68, 0.56)]
HAND = [(0.38, 0.95), (0.38, 0.45), (0.38, 0.18), (0.50, 0.18),
        (0.50, 0.42), (0.56, 0.30), (0.66, 0.34), (0.66, 0.46),
        (0.74, 0.40), (0.82, 0.46), (0.80, 0.68), (0.70, 0.95)]
IBEAM = [(0.30, 0.08), (0.70, 0.08), (0.70, 0.20), (0.56, 0.20),
         (0.56, 0.80), (0.70, 0.80), (0.70, 0.92), (0.30, 0.92),
         (0.30, 0.80), (0.44, 0.80), (0.44, 0.20), (0.30, 0.20)]


def _arrow4(angle_deg):
    """Freccia a 4 vie / ridimensiona: due punte opposte."""
    pts = [(0.50, 0.04), (0.68, 0.26), (0.58, 0.26), (0.58, 0.74),
           (0.68, 0.74), (0.50, 0.96), (0.32, 0.74), (0.42, 0.74),
           (0.42, 0.26), (0.32, 0.26)]
    a = math.radians(angle_deg)
    return [(0.5 + (x - 0.5) * math.cos(a) - (y - 0.5) * math.sin(a),
             0.5 + (x - 0.5) * math.sin(a) + (y - 0.5) * math.cos(a))
            for x, y in pts]


def _ring(cx=0.5, cy=0.5, r_out=0.40, r_in=0.26, n=40):
    outer = [(cx + r_out * math.cos(2 * math.pi * i / n),
              cy + r_out * math.sin(2 * math.pi * i / n))
             for i in range(n)]
    inner = [(cx + r_in * math.cos(2 * math.pi * i / n),
              cy + r_in * math.sin(2 * math.pi * i / n))
             for i in range(n)]
    return outer, inner


def _shapes(name):
    """Ritorna (layers, hotspot): layers = [(poligono, colore, buco)]."""
    if name in ("left_ptr", "default"):
        return [(ARROW, FILL, None)], (0.08, 0.04)
    if name in ("pointer", "hand2"):
        return [(HAND, FILL, None)], (0.44, 0.18)
    if name in ("text", "xterm"):
        return [(IBEAM, FILL, None)], (0.5, 0.5)
    if name in ("wait", "watch"):
        outer, inner = _ring()
        return [(outer, ACCENT, inner)], (0.5, 0.5)
    if name in ("progress", "left_ptr_watch"):
        outer, inner = _ring(0.68, 0.68, 0.26, 0.16)
        return [(ARROW, FILL, None), (outer, ACCENT, inner)], (0.08, 0.04)
    if name in ("not-allowed", "no-drop"):
        outer, inner = _ring()
        bar = [(0.24, 0.68), (0.68, 0.24), (0.76, 0.32), (0.32, 0.76)]
        return [(outer, FILL, inner), (bar, ACCENT, None)], (0.5, 0.5)
    if name in ("move", "fleur", "grab", "grabbing"):
        return [(_arrow4(0), FILL, None),
                (_arrow4(90), FILL, None)], (0.5, 0.5)
    if name == "ew-resize":
        return [(_arrow4(90), FILL, None)], (0.5, 0.5)
    if name == "ns-resize":
        return [(_arrow4(0), FILL, None)], (0.5, 0.5)
    if name == "nwse-resize":
        return [(_arrow4(45), FILL, None)], (0.5, 0.5)
    if name == "nesw-resize":
        return [(_arrow4(-45), FILL, None)], (0.5, 0.5)
    if name in ("help", "question_arrow"):
        return [(ARROW, FILL, None)], (0.08, 0.04)
    if name == "crosshair":
        v = [(0.46, 0.06), (0.54, 0.06), (0.54, 0.94), (0.46, 0.94)]
        h = [(0.06, 0.46), (0.94, 0.46), (0.94, 0.54), (0.06, 0.54)]
        return [(v, FILL, None), (h, FILL, None)], (0.5, 0.5)
    raise ValueError(name)


CURSORS = ["left_ptr", "pointer", "text", "wait", "progress",
           "not-allowed", "move", "ew-resize", "ns-resize",
           "nwse-resize", "nesw-resize", "help", "crosshair", "grab"]
# Alias creati in package() come symlink (niente doppioni binari).
ALIASES = {"default": "left_ptr", "hand2": "pointer", "xterm": "text",
           "watch": "wait", "left_ptr_watch": "progress",
           "no-drop": "not-allowed", "fleur": "move",
           "openhand": "grab", "closedhand": "grab",
           "question_arrow": "help", "sb_h_double_arrow": "ew-resize",
           "sb_v_double_arrow": "ns-resize"}


def _inside(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


def _grown(poly, amount):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy) or 1.0
        out.append((x + dx / dist * amount, y + dy / dist * amount))
    return out


def rasterize(name, size, ss=4):
    layers, hotspot = _shapes(name)
    # Contorno: stesso poligono cresciuto di ~1.6px alla taglia nominale.
    drawn = []
    for poly, color, hole in layers:
        drawn.append((_grown(poly, 1.6 / size), OUTLINE, hole))
        drawn.append((poly, color, hole))
    # Punto accento ciano sulla freccia principale.
    pixels = []
    for py in range(size):
        for px in range(size):
            r = g = b = a = 0
            for sy in range(ss):
                for sx in range(ss):
                    x = (px + (sx + 0.5) / ss) / size
                    y = (py + (sy + 0.5) / ss) / size
                    color = (0, 0, 0, 0)
                    for poly, col, hole in drawn:
                        if _inside(x, y, poly) and not (
                                hole and _inside(x, y, hole)):
                            color = col
                    if name in ("left_ptr", "default", "help",
                                "progress") and math.hypot(
                                    x - 0.30, y - 0.34) < 0.055:
                        color = ACCENT
                    r += color[0] * color[3] // 255
                    g += color[1] * color[3] // 255
                    b += color[2] * color[3] // 255
                    a += color[3]
            n = ss * ss
            alpha = a // n
            if alpha:
                # de-premoltiplica per ARGB non premoltiplicato
                rr = min(255, r * 255 // max(a, 1))
                gg = min(255, g * 255 // max(a, 1))
                bb = min(255, b * 255 // max(a, 1))
            else:
                rr = gg = bb = 0
            pixels.append((alpha << 24) | (rr << 16) | (gg << 8) | bb)
    hx = min(size - 1, int(hotspot[0] * size))
    hy = min(size - 1, int(hotspot[1] * size))
    return pixels, hx, hy


def xcursor(name, sizes):
    images = []
    for size in sizes:
        pixels, hx, hy = rasterize(name, size)
        chunk = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1,
                            size, size, hx, hy, 0)
        chunk += struct.pack(f"<{len(pixels)}I", *pixels)
        images.append((size, chunk))
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(images))
    offset = 16 + 12 * len(images)
    toc = b""
    for size, chunk in images:
        toc += struct.pack("<III", 0xFFFD0002, size, offset)
        offset += len(chunk)
    return header + toc + b"".join(chunk for _, chunk in images)


def main():
    cursors_dir = OUT / "cursors"
    cursors_dir.mkdir(parents=True, exist_ok=True)
    for name in CURSORS:
        data = xcursor(name, CUR["sizes"])
        (cursors_dir / name).write_bytes(data)
        print(f"cursore {name}: {len(data)} byte, taglie {CUR['sizes']}")
    (OUT / "index.theme").write_text(
        "[Icon Theme]\nName=TushiOS Cursors\n"
        "Comment=Cursori TushiOS: contorno navy, accento ciano\n"
        f"Inherits={CUR['fallback']}\n", encoding="utf-8")
    (OUT / "cursor.theme").write_text(
        "[Icon Theme]\nName=TushiOS Cursors\n"
        f"Inherits={CUR['fallback']}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
