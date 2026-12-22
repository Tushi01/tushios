#!/usr/bin/env python3
"""Mockup revamp GUI/DE TushiOS (proposta post-ISO13) — solo design, nessun codice app.

Genera PNG in questa cartella con PIL dagli asset veri (wallpaper/icone ISO13)
e dalla palette sorgente unica packages/tushios-branding/branding/palette.json.
Uso: python3 generate-mockups.py
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ASSETS = os.path.join(ROOT, "packages/tushios-branding/assets")
SHOTS = os.path.join(ROOT, "docs/screenshots")

# --- palette: ISO13 (palette.json) + token proposti nel revamp (vedi GUI-REVAMP.md)
NAVY_DEEP = (7, 11, 30); NAVY = (11, 21, 51); INDIGO = (20, 16, 56)
BLUE = (37, 99, 235); SKY = (56, 189, 248); CYAN = (34, 211, 238)
CYAN_PALE = (103, 232, 249); VIOLET = (124, 58, 237); PURPLE = (168, 85, 247)
# superfici proposte: neutri tinti navy, gradiente solo come firma
D_BG = (13, 18, 38); D_S1 = (19, 26, 52); D_S2 = (25, 34, 66); D_S3 = (33, 44, 82)
D_LINE = (52, 66, 112); D_TEXT = (242, 245, 255); D_MUT = (168, 179, 199); D_FAINT = (122, 134, 163)
L_BG = (238, 242, 251); L_S1 = (255, 255, 255); L_S2 = (244, 247, 255); L_S3 = (231, 237, 250)
L_LINE = (211, 220, 242); L_TEXT = (17, 24, 39); L_MUT = (82, 96, 122); L_FAINT = (124, 138, 165)
OK = (74, 222, 128); OK_D = (21, 128, 61); WARN = (251, 191, 36); ERR = (248, 113, 113)
WHITE = (255, 255, 255)

FD = "/usr/share/fonts/opentype/inter/"
def F(size, weight="Regular"):
    name = {"Regular": "Inter-Regular.otf", "Medium": "Inter-Medium.otf",
            "SemiBold": "Inter-SemiBold.otf", "Bold": "Inter-Bold.otf",
            "Light": "Inter-Light.otf", "Display": "InterDisplay-Bold.otf",
            "DisplayLight": "InterDisplay-Light.otf"}[weight]
    return ImageFont.truetype(FD + name, size)

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

_GRAD_CACHE = {}
def grad(size, stops, angle=135):
    key = (size, tuple(stops), angle)
    if key in _GRAD_CACHE:
        return _GRAD_CACHE[key]
    """Gradiente lineare multi-stop (stops: [(offset, rgb)])."""
    w, h = size
    small = Image.new("RGB", (256, 256))
    px = small.load()
    rad = math.radians(angle - 90)
    dx, dy = math.cos(rad), math.sin(rad)
    for y in range(256):
        for x in range(256):
            t = (x / 255 * dx + y / 255 * dy + 1) / 2
            t = max(0.0, min(1.0, t))
            for (o1, c1), (o2, c2) in zip(stops, stops[1:]):
                if o1 <= t <= o2:
                    px[x, y] = lerp(c1, c2, (t - o1) / max(o2 - o1, 1e-6))
                    break
            else:
                px[x, y] = stops[-1][1]
    out = small.resize((w, h), Image.BILINEAR)
    _GRAD_CACHE[key] = out
    return out

SIG = [(0.0, CYAN), (0.45, BLUE), (1.0, VIOLET)]  # gradiente firma ISO13

def rrect(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)

def shadow(img, box, r=20, blur=28, alpha=110, dy=10):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [box[0], box[1] + dy, box[2], box[3] + dy], radius=r, fill=(2, 4, 16, alpha))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))

def glass(img, box, r=20, dark=True, alpha=205, blur_bg=18):
    """Pannello vetro: sfondo sfocato + tinta + bordo luminoso 1px."""
    x0, y0, x1, y1 = [int(v) for v in box]
    region = img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(blur_bg))
    tint = Image.new("RGBA", region.size, (16, 22, 48, alpha) if dark else (250, 252, 255, alpha))
    region.alpha_composite(tint)
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, region.size[0] - 1, region.size[1] - 1], radius=r, fill=255)
    img.paste(region, (x0, y0), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=r, outline=(96, 116, 168) if dark else WHITE, width=1)
    return d

def text(d, xy, s, size=15, weight="Regular", fill=D_TEXT, anchor="la"):
    d.text(xy, s, font=F(size, weight), fill=fill, anchor=anchor)

def wrap(d, xy, s, width, size=14, weight="Regular", fill=D_MUT, lh=1.45, max_lines=3):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=F(size, weight)) <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    for i, ln in enumerate(lines[:max_lines]):
        text(d, (xy[0], xy[1] + i * size * lh), ln, size, weight, fill)
    return xy[1] + min(len(lines), max_lines) * size * lh

def pill(d, box, label, dark=True, active=False, size=13, dot=None):
    r = (box[3] - box[1]) // 2
    if active:
        d.rounded_rectangle(box, radius=r, fill=BLUE)
        fill = WHITE
    else:
        d.rounded_rectangle(box, radius=r, fill=D_S2 if dark else L_S3,
                            outline=D_LINE if dark else L_LINE, width=1)
        fill = D_TEXT if dark else L_TEXT
    cx = (box[0] + box[2]) / 2
    if dot:
        tw = d.textlength(label, font=F(size, "Medium"))
        d.ellipse([cx - tw / 2 - 16, (box[1] + box[3]) / 2 - 4, cx - tw / 2 - 8, (box[1] + box[3]) / 2 + 4], fill=dot)
        cx += 8
    text(d, (cx, (box[1] + box[3]) / 2), label, size, "Medium", fill, anchor="mm")

def button(img, box, label, kind="primary", dark=True, size=14):
    d = ImageDraw.Draw(img)
    r = 12
    if kind == "primary":
        g = grad((int(box[2] - box[0]), int(box[3] - box[1])), [(0, BLUE), (1, VIOLET)], 90)
        mask = Image.new("L", g.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, g.size[0] - 1, g.size[1] - 1], radius=r, fill=255)
        img.paste(g, (int(box[0]), int(box[1])), mask)
        fill = WHITE
    elif kind == "danger":
        d.rounded_rectangle(box, radius=r, fill=(185, 28, 28)); fill = WHITE
    else:
        d.rounded_rectangle(box, radius=r, fill=D_S2 if dark else L_S1,
                            outline=D_LINE if dark else L_LINE, width=1)
        fill = D_TEXT if dark else L_TEXT
    text(d, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), label, size, "SemiBold", fill, anchor="mm")

def toggle(d, cx, cy, on=True, dark=True):
    w, h = 46, 26
    box = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
    d.rounded_rectangle(box, radius=h // 2, fill=BLUE if on else (D_S3 if dark else L_LINE))
    kx = cx + w / 2 - 14 if on else cx - w / 2 + 14
    d.ellipse([kx - 10, cy - 10, kx + 10, cy + 10], fill=WHITE)

def wallpaper(w, h, light=False, dim=0, blur=0):
    name = "wallpaper-light.png" if light else "wallpaper.png"
    img = Image.open(os.path.join(ASSETS, name)).convert("RGBA")
    scale = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
    x = (img.width - w) // 2; y = (img.height - h) // 2
    img = img.crop((x, y, x + w, y + h))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if dim:
        img.alpha_composite(Image.new("RGBA", (w, h), (5, 8, 24, dim)))
    return img

# --- icone famiglia revamp: squircle, tinta propria per app, glifo grande
ICON_STYLE = {  # kind: (gradiente, glifo)
    "logo": (SIG, "T."), "recovery": ([(0, SKY), (1, BLUE)], "↺"),
    "emergency": ([(0, (251, 146, 60)), (1, (220, 38, 38))], "✚"),
    "gaming": ([(0, PURPLE), (1, VIOLET)], "🎮"), "windows": ([(0, CYAN), (1, BLUE)], "⊞"),
    "updater": ([(0, (52, 211, 153)), (1, (13, 148, 136))], "↑"),
    "installer": ([(0, BLUE), (1, (30, 64, 175))], "↓"),
    "files": ([(0, (251, 191, 36)), (1, (245, 158, 11))], "▰"),
    "browser": ([(0, SKY), (1, (14, 116, 144))], "◎"),
    "settings": ([(0, (148, 163, 184)), (1, (71, 85, 105))], "⚙"),
    "store": ([(0, (244, 114, 182)), (1, PURPLE)], "✦"),
    "terminal": ([(0, (51, 65, 85)), (1, (15, 23, 42))], ">_"),
    "mail": ([(0, (96, 165, 250)), (1, BLUE)], "✉"),
    "photos": ([(0, (52, 211, 153)), (1, SKY)], "❀"),
    "music": ([(0, (248, 113, 113)), (1, (190, 24, 93))], "♪"),
    "shield": ([(0, (45, 212, 191)), (1, (13, 148, 136))], "⛨"),
    "help": ([(0, (165, 180, 252)), (1, (99, 102, 241))], "?"),
}

def icon(img, x, y, size, kind):
    stops, glyph = ICON_STYLE[kind]
    g = grad((size, size), stops, 135).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.28), fill=255)
    # sheen superiore + bordo interno
    sheen = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.rounded_rectangle([1, 1, size - 2, size * 0.52], radius=int(size * 0.28), fill=(255, 255, 255, 42))
    g.alpha_composite(sheen.filter(ImageFilter.GaussianBlur(size // 8 + 1)))
    img.paste(g, (int(x), int(y)), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y, x + size - 1, y + size - 1], radius=int(size * 0.28),
                        outline=(255, 255, 255, 70), width=1)
    if kind == "gaming":  # gamepad disegnato (niente emoji a colori)
        cx, cy, w = x + size / 2, y + size / 2, size * 0.62
        gh = max(8, int(w * 0.58))
        d.rounded_rectangle([int(cx - w / 2), int(cy - gh / 2), int(cx + w / 2), int(cy + gh / 2)],
                            radius=max(2, gh // 2 - 1), fill=WHITE)
        d.line([cx - w * 0.28, cy - w * 0.12, cx - w * 0.28, cy + w * 0.12], fill=VIOLET, width=max(2, size // 16))
        d.line([cx - w * 0.40, cy, cx - w * 0.16, cy], fill=VIOLET, width=max(2, size // 16))
        for dx, dy in [(0.24, -0.10), (0.36, 0.02), (0.24, 0.14)]:
            r = max(2, size // 22)
            d.ellipse([cx + w * dx - r, cy + w * dy - r, cx + w * dx + r, cy + w * dy + r], fill=VIOLET)
    elif kind == "windows":
        cx, cy, s, gap = x + size / 2, y + size / 2, size * 0.24, size * 0.045
        for dx in (-1, 1):
            for dy in (-1, 1):
                x0 = cx + (gap if dx > 0 else -gap - s); y0 = cy + (gap if dy > 0 else -gap - s)
                d.rounded_rectangle([x0, y0, x0 + s, y0 + s], radius=int(s * 0.25), fill=WHITE)
    elif kind in ("emergency", "files", "browser", "settings", "store", "mail", "photos", "music", "shield"):
        cx, cy, u = x + size / 2, y + size / 2, size / 100.0
        def rr(box, r, **kw):
            r = max(0, min(r, int((box[3] - box[1]) / 2) - 1, int((box[2] - box[0]) / 2) - 1))
            d.rounded_rectangle([int(v) for v in box], radius=r, **kw)
        lw = max(2, int(7 * u))
        if kind == "emergency":
            rr([cx - 9 * u, cy - 26 * u, cx + 9 * u, cy + 26 * u], int(5 * u), fill=WHITE)
            rr([cx - 26 * u, cy - 9 * u, cx + 26 * u, cy + 9 * u], int(5 * u), fill=WHITE)
        elif kind == "files":
            rr([cx - 30 * u, cy - 22 * u, cx - 4 * u, cy - 10 * u], int(6 * u), fill=WHITE)
            rr([cx - 32 * u, cy - 14 * u, cx + 32 * u, cy + 24 * u], int(8 * u), fill=WHITE)
            d.line([cx - 32 * u, cy - 2 * u, cx + 32 * u, cy - 2 * u], fill=(245, 158, 11), width=lw)
        elif kind == "browser":
            d.ellipse([cx - 27 * u, cy - 27 * u, cx + 27 * u, cy + 27 * u], outline=WHITE, width=lw)
            d.ellipse([cx - 13 * u, cy - 27 * u, cx + 13 * u, cy + 27 * u], outline=WHITE, width=max(2, lw - 1))
            d.line([cx - 27 * u, cy, cx + 27 * u, cy], fill=WHITE, width=max(2, lw - 1))
        elif kind == "settings":
            for j, kx in enumerate([-12, 14, -4]):
                yy = cy + (j - 1) * 18 * u
                d.line([cx - 28 * u, yy, cx + 28 * u, yy], fill=WHITE, width=lw)
                d.ellipse([cx + kx * u - 8 * u, yy - 8 * u, cx + kx * u + 8 * u, yy + 8 * u],
                          fill=WHITE, outline=(71, 85, 105), width=max(1, lw - 2))
        elif kind == "store":
            d.arc([cx - 14 * u, cy - 30 * u, cx + 14 * u, cy - 2 * u], 180, 360, fill=WHITE, width=lw)
            rr([cx - 26 * u, cy - 14 * u, cx + 26 * u, cy + 28 * u], int(8 * u), fill=WHITE)
            d.ellipse([cx - 5 * u, cy + 2 * u, cx + 5 * u, cy + 12 * u], fill=PURPLE)
        elif kind == "mail":
            rr([cx - 30 * u, cy - 20 * u, cx + 30 * u, cy + 20 * u], int(7 * u), fill=WHITE)
            d.line([cx - 28 * u, cy - 16 * u, cx, cy + 6 * u], fill=BLUE, width=lw)
            d.line([cx + 28 * u, cy - 16 * u, cx, cy + 6 * u], fill=BLUE, width=lw)
        elif kind == "photos":
            d.ellipse([cx + 8 * u, cy - 26 * u, cx + 26 * u, cy - 8 * u], fill=WHITE)
            d.polygon([(cx - 30 * u, cy + 24 * u), (cx - 8 * u, cy - 8 * u), (cx + 6 * u, cy + 8 * u),
                       (cx + 16 * u, cy - 2 * u), (cx + 30 * u, cy + 24 * u)], fill=WHITE)
        elif kind == "music":
            d.line([cx + 16 * u, cy - 26 * u, cx + 16 * u, cy + 16 * u], fill=WHITE, width=lw)
            d.line([cx - 14 * u, cy - 18 * u, cx - 14 * u, cy + 22 * u], fill=WHITE, width=lw)
            d.polygon([(cx - 14 * u, cy - 26 * u), (cx + 20 * u, cy - 32 * u),
                       (cx + 20 * u, cy - 18 * u), (cx - 14 * u, cy - 12 * u)], fill=WHITE)
            d.ellipse([cx - 28 * u, cy + 12 * u, cx - 8 * u, cy + 28 * u], fill=WHITE)
            d.ellipse([cx + 2 * u, cy + 6 * u, cx + 22 * u, cy + 22 * u], fill=WHITE)
        elif kind == "shield":
            d.polygon([(cx, cy - 30 * u), (cx + 24 * u, cy - 20 * u), (cx + 24 * u, cy + 4 * u),
                       (cx, cy + 30 * u), (cx - 24 * u, cy + 4 * u), (cx - 24 * u, cy - 20 * u)], fill=WHITE)
            d.line([cx - 11 * u, cy, cx - 3 * u, cy + 9 * u], fill=(13, 148, 136), width=lw + 1)
            d.line([cx - 3 * u, cy + 9 * u, cx + 13 * u, cy - 11 * u], fill=(13, 148, 136), width=lw + 1)
    else:
        fs = int(size * (0.52 if len(glyph) == 1 else 0.44))
        text(d, (x + size / 2, y + size / 2 + 1), glyph, fs, "Bold", WHITE, anchor="mm")

def chip_icon(img, x, y, size, kind, dark=True):
    """Icona piccola su tinta morbida (card app)."""
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y, x + size, y + size], radius=int(size * 0.30),
                        fill=D_S2 if dark else L_S3)
    icon(img, x + size * 0.14, y + size * 0.14, int(size * 0.72), kind)

def panel(img, dark=True, running=("files", "browser"), clock="21:47", date="lun 21 dic"):
    """Pannello/taskbar revamp: vetro flottante, Start centrato (familiare Win11),
    meteo a sinistra, tray+orologio a destra, indicatori app aperte."""
    W, H = img.size
    box = [14, H - 72, W - 14, H - 14]
    shadow(img, box, r=20, blur=24, alpha=90, dy=6)
    d = glass(img, box, r=20, dark=dark, alpha=215)
    ink = D_TEXT if dark else L_TEXT; mut = D_MUT if dark else L_MUT
    # sinistra: meteo/widget
    text(d, (38, H - 43), "12°", 16, "SemiBold", ink, anchor="lm")
    text(d, (38, H - 24), "Sereno · Roma", 11, "Regular", mut, anchor="lm")
    # centro: Start + app
    apps = ["logo", "files", "browser", "store", "windows", "gaming", "settings"]
    step, isz = 58, 40
    x0 = W / 2 - step * len(apps) / 2
    for i, k in enumerate(apps):
        x = x0 + i * step + (step - isz) / 2
        if i == 0:  # Start evidenziato
            d.rounded_rectangle([x - 6, H - 66, x + isz + 6, H - 20], radius=14,
                                fill=D_S3 if dark else (219, 230, 252))
        icon(img, x, H - 63, isz, k)
        if k in running:  # indicatore: pillola gradiente
            g = grad((18, 4), SIG, 0)
            m = Image.new("L", (18, 4), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, 17, 3], radius=2, fill=255)
            img.paste(g, (int(x + isz / 2 - 9), H - 18), m)
    # destra: tray + orologio
    text(d, (W - 268, H - 43), "⌃", 15, "Medium", ink, anchor="mm")
    for r in (6, 11, 16):  # wifi
        d.arc([W - 246 - r, H - 46 - r, W - 246 + r, H - 46 + r], 215, 325, fill=ink, width=2)
    d.ellipse([W - 249, H - 38, W - 243, H - 32], fill=ink)
    d.polygon([(W - 214, H - 48), (W - 206, H - 54), (W - 206, H - 32), (W - 214, H - 38)], fill=ink)
    d.rectangle([W - 220, H - 47, W - 214, H - 39], fill=ink)  # altoparlante
    d.rounded_rectangle([W - 188, H - 52, W - 156, H - 34], radius=5, outline=ink, width=2)
    d.rounded_rectangle([W - 185, H - 49, W - 164, H - 37], radius=3, fill=OK if dark else OK_D)  # batteria
    text(d, (W - 36, H - 46), clock, 16, "SemiBold", ink, anchor="rm")
    text(d, (W - 36, H - 26), date, 11, "Regular", mut, anchor="rm")
    return box

def window(img, box, title, kind="logo", dark=True, r=18):
    shadow(img, box, r=r, blur=34, alpha=120, dy=14)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=r, fill=D_BG if dark else L_BG,
                        outline=D_LINE if dark else L_LINE, width=1)
    icon(img, box[0] + 18, box[1] + 14, 26, kind)
    text(d, (box[0] + 54, box[1] + 27), title, 14, "SemiBold", D_TEXT if dark else L_TEXT, anchor="lm")
    mut = D_MUT if dark else L_MUT
    cx = box[2] - 26
    d.rounded_rectangle([cx - 17, box[1] + 10, cx + 17, box[1] + 44], radius=10, fill=(220, 38, 38))
    d.line([cx - 5, box[1] + 22, cx + 5, box[1] + 32], fill=WHITE, width=2)
    d.line([cx + 5, box[1] + 22, cx - 5, box[1] + 32], fill=WHITE, width=2)
    d.rounded_rectangle([cx - 46 - 6, box[1] + 21, cx - 46 + 6, box[1] + 33], radius=2, outline=mut, width=2)
    d.line([cx - 92 - 6, box[1] + 32, cx - 92 + 6, box[1] + 32], fill=mut, width=2)
    return d

def sidebar(d, box, items, active=0, dark=True):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=D_S1 if dark else L_S2)
    y = y0 + 14
    for i, (kind, label) in enumerate(items):
        if i == active:
            d.rounded_rectangle([x0 + 10, y, x1 - 10, y + 44], radius=12,
                                fill=(30, 52, 110) if dark else (219, 230, 252))
            d.rounded_rectangle([x0 + 10, y + 10, x0 + 14, y + 34], radius=2, fill=CYAN)
        d.ellipse([x0 + 26, y + 18, x0 + 34, y + 26], fill=CYAN if dark else BLUE)
        text(d, (x0 + 30, y + 22), "", 15, "Medium",
             CYAN if dark else BLUE, anchor="mm")
        text(d, (x0 + 50, y + 22), label, 14, "SemiBold" if i == active else "Medium",
             D_TEXT if dark else L_TEXT, anchor="lm")
        y += 50
    return y

def save(img, name):
    img.convert("RGB").save(os.path.join(HERE, name), optimize=True)
    print(name, img.size)

# ---------------------------------------------------------------- desktop
def widgets(img, dark=True):
    d = glass(img, [28, 28, 330, 196], r=22, dark=dark, alpha=185)
    ink = D_TEXT if dark else L_TEXT; mut = D_MUT if dark else L_MUT
    text(d, (52, 48), "21:47", 44, "DisplayLight", ink)
    text(d, (54, 104), "lunedì 21 dicembre", 15, "Medium", mut)
    d.line([52, 140, 306, 140], fill=D_LINE if dark else L_LINE, width=1)
    text(d, (52, 154), "12° · Sereno", 14, "SemiBold", ink)
    text(d, (306, 154), "✓ Protetto", 14, "SemiBold", OK if dark else OK_D, anchor="ra")
    d2 = glass(img, [28, 212, 330, 300], r=22, dark=dark, alpha=185)
    text(d2, (52, 230), "IL TUO PC", 11, "Bold", D_FAINT if dark else L_FAINT)
    text(d2, (52, 252), "Tutto aggiornato", 16, "SemiBold", ink)
    text(d2, (52, 276), "Copia di sicurezza: oggi, 18:30", 13, "Regular", mut)

def mini_window(img, dark=True):
    box = [520, 120, 1250, 640]
    d = window(img, box, "File — Documenti", "files", dark)
    sb = [box[0] + 16, box[1] + 64, box[0] + 196, box[3] - 16]
    sidebar(d, sb, [("logo", "Home"), ("x", "Documenti"), ("x", "Immagini"),
                    ("x", "Download"), ("x", "Musica")], active=1, dark=dark)
    # barra percorso + ricerca
    d.rounded_rectangle([box[0] + 216, box[1] + 64, box[2] - 190, box[1] + 104], radius=12,
                        fill=D_S1 if dark else L_S1, outline=D_LINE if dark else L_LINE)
    text(d, (box[0] + 234, box[1] + 84), "Home  ›  Documenti", 13, "Medium",
         D_MUT if dark else L_MUT, anchor="lm")
    d.rounded_rectangle([box[2] - 174, box[1] + 64, box[2] - 16, box[1] + 104], radius=12,
                        fill=D_S1 if dark else L_S1, outline=D_LINE if dark else L_LINE)
    text(d, (box[2] - 156, box[1] + 84), "Cerca", 13, "Regular", D_FAINT if dark else L_FAINT, anchor="lm")
    files = [("files", "Progetti"), ("photos", "Foto 2026"), ("music", "Musica"),
             ("mail", "Lettere"), ("windows", "Programmi .exe"), ("shield", "Backup")]
    for i, (k, label) in enumerate(files):
        cx = box[0] + 280 + (i % 3) * 170; cy = box[1] + 150 + (i // 3) * 170
        if i == 0:
            d.rounded_rectangle([cx - 62, cy - 14, cx + 62, cy + 122], radius=16,
                                fill=(30, 52, 110) if dark else (219, 230, 252))
        icon(img, cx - 30, cy, 60, k)
        text(d, (cx, cy + 76), label, 13, "Medium", D_TEXT if dark else L_TEXT, anchor="ma")
    # snap hint sul bordo destro
    pill(d, [box[2] - 196, box[3] - 52, box[2] - 16, box[3] - 16],
         "Trascina per affiancare", dark=dark, size=12)

def toast(img, dark=True):
    box = [1130, 28, 1572, 128]
    shadow(img, box, r=18, blur=22, alpha=90, dy=8)
    d = glass(img, box, r=18, dark=dark, alpha=225)
    icon(img, box[0] + 18, box[1] + 18, 40, "updater")
    text(d, (box[0] + 72, box[1] + 20), "Aggiornamento pronto", 15, "SemiBold",
         D_TEXT if dark else L_TEXT)
    text(d, (box[0] + 72, box[1] + 46), "Si installa al prossimo riavvio, con copia di sicurezza.", 12.5,
         "Regular", D_MUT if dark else L_MUT)
    pill(d, [box[0] + 72, box[1] + 70, box[0] + 190, box[1] + 98], "Riavvia ora", dark=dark, active=True, size=12)
    pill(d, [box[0] + 200, box[1] + 70, box[0] + 300, box[1] + 98], "Più tardi", dark=dark, size=12)

def desktop(dark=True):
    img = wallpaper(1600, 900, light=not dark)
    widgets(img, dark)
    mini_window(img, dark)
    toast(img, dark)
    # icone desktop (familiari) in basso a destra, sopra il pannello
    d = ImageDraw.Draw(img)
    for i, (k, label) in enumerate([("installer", "Installa\nTushiOS"), ("recovery", "Torna indietro")]):
        x = 1600 - 110 - i * 110; y = 900 - 210
        icon(img, x, y, 52, k)
        for j, ln in enumerate(label.split("\n")):
            text(d, (x + 26, y + 60 + j * 16), ln, 12, "Medium", WHITE if dark else L_TEXT, anchor="ma")
    panel(img, dark=dark)
    save(img, "01-desktop-scuro.png" if dark else "02-desktop-chiaro.png")

def start_menu():
    img = wallpaper(1600, 900, dim=70, blur=6)
    box = [430, 96, 1170, 792]
    shadow(img, box, r=26, blur=40, alpha=140, dy=16)
    d = glass(img, box, r=26, dark=True, alpha=228)
    # ricerca
    d.rounded_rectangle([box[0] + 32, box[1] + 28, box[2] - 32, box[1] + 82], radius=16,
                        fill=D_S3, outline=D_LINE)
    text(d, (box[0] + 56, box[1] + 55), "Cerca app, file e impostazioni", 15, "Regular", D_MUT, anchor="lm")
    text(d, (box[0] + 36, box[1] + 108), "Aggiunte", 15, "SemiBold", D_TEXT)
    pill(d, [box[2] - 150, box[1] + 102, box[2] - 32, box[1] + 132], "Tutte le app  ›", size=12)
    pinned = [("browser", "Browser"), ("files", "File"), ("store", "Negozio app"),
              ("windows", "Programmi\nWindows"), ("gaming", "Giochi"), ("settings", "Impostazioni"),
              ("photos", "Foto"), ("music", "Musica"), ("mail", "Posta"),
              ("shield", "Protezione"), ("recovery", "Torna\nindietro"), ("help", "Aiuto")]
    for i, (k, label) in enumerate(pinned):
        cx = box[0] + 96 + (i % 6) * 112; cy = box[1] + 152 + (i // 6) * 118
        if i == 3:
            d.rounded_rectangle([cx - 50, cy - 10, cx + 50, cy + 92], radius=16, fill=D_S3)
        icon(img, cx - 28, cy, 56, k)
        for j, ln in enumerate(label.split("\n")):
            text(d, (cx, cy + 64 + j * 16), ln, 12.5, "Medium", D_TEXT, anchor="ma")
    text(d, (box[0] + 36, box[1] + 404), "Consigliati", 15, "SemiBold", D_TEXT)
    rec = [("files", "Relazione.docx", "Modificato 2 ore fa"),
           ("photos", "Foto vacanze", "Ieri"), ("windows", "SetupGioco.exe", "Scaricato oggi")]
    for i, (k, t, s) in enumerate(rec):
        x = box[0] + 36 + (i % 2) * 356; y = box[1] + 440 + (i // 2) * 72
        d.rounded_rectangle([x, y, x + 336, y + 60], radius=14, fill=D_S2)
        icon(img, x + 12, y + 10, 40, k)
        text(d, (x + 66, y + 12), t, 14, "SemiBold", D_TEXT)
        text(d, (x + 66, y + 34), s, 12, "Regular", D_MUT)
    # footer utente + energia
    d.line([box[0] + 32, box[3] - 84, box[2] - 32, box[3] - 84], fill=D_LINE, width=1)
    av = grad((44, 44), SIG, 135)
    m = Image.new("L", (44, 44), 0); ImageDraw.Draw(m).ellipse([0, 0, 43, 43], fill=255)
    img.paste(av, (box[0] + 36, box[3] - 64), m)
    text(d, (box[0] + 58, box[3] - 42), "T", 20, "Bold", WHITE, anchor="mm")
    text(d, (box[0] + 94, box[3] - 42), "Tushi", 15, "SemiBold", D_TEXT, anchor="lm")
    for i, label in enumerate(["Spegni", "Riavvia", "Sospendi"]):
        pill(d, [box[2] - 32 - (i + 1) * 118 + 10, box[3] - 62, box[2] - 32 - i * 118, box[3] - 22], label, size=13)
    panel(img, dark=True)
    save(img, "03-menu-start.png")

def overview():
    img = wallpaper(1600, 900, dim=110, blur=22)
    d = ImageDraw.Draw(img)
    # ricerca + desktop virtuali
    d.rounded_rectangle([560, 36, 1040, 88], radius=26, fill=(16, 22, 48), outline=(120, 140, 190))
    text(d, (800, 62), "Cerca finestre, app e file", 15, "Regular", D_MUT, anchor="mm")
    for i, label in enumerate(["Desktop 1", "Giochi", "+ Nuovo"]):
        pill(d, [560 + i * 168, 108, 560 + i * 168 + 152, 146], label, active=(i == 0), size=13)
    wins = [("files", "File — Documenti", False), ("browser", "Browser — Notizie", False),
            ("gaming", "TushiOS Giochi", False), ("windows", "Programmi Windows", False),
            ("settings", "Impostazioni", False), ("music", "Musica", True)]
    for i, (k, title, dimmed) in enumerate(wins):
        x = 90 + (i % 3) * 490; y = 190 + (i // 3) * 300
        box = [x, y, x + 450, y + 262]
        shadow(img, box, r=18, blur=26, alpha=110, dy=10)
        d.rounded_rectangle(box, radius=18, fill=D_S1, outline=CYAN if i == 0 else D_LINE,
                            width=3 if i == 0 else 1)
        icon(img, x + 18, y + 16, 28, k)
        text(d, (x + 56, y + 30), title, 14, "SemiBold", D_TEXT, anchor="lm")
        text(d, (x + 426, y + 30), "×", 13, "Medium", D_MUT, anchor="mm")
        # contenuto miniatura astratto
        d.rounded_rectangle([x + 18, y + 60, x + 130, y + 244], radius=12, fill=D_S2)
        for j in range(4):
            d.rounded_rectangle([x + 32, y + 78 + j * 42, x + 116, y + 96 + j * 42], radius=6,
                                fill=D_S3)
        for j in range(3):
            for c in range(3):
                icon(img, x + 168 + c * 92, y + 72 + j * 62, 40,
                     ["files", "photos", "music", "mail", "store", "shield"][ (j * 3 + c + i) % 6])
        if dimmed:  # finestra su altro desktop: presente ma in secondo piano
            d.rounded_rectangle(box, radius=18, outline=D_FAINT, width=1)
            pill(d, [x + 18, y + 222, x + 210, y + 252], "Su un altro desktop", size=11.5)
    text(d, (800, 842), "Trascina una finestra su un altro desktop · Esc per tornare",
         13, "Regular", D_MUT, anchor="ma")
    save(img, "04-overview.png")

def notifications():
    img = wallpaper(1600, 900, dim=40, blur=4)
    widgets(img, True)
    box = [1052, 24, 1576, 796]
    shadow(img, box, r=24, blur=36, alpha=130, dy=12)
    d = glass(img, box, r=24, dark=True, alpha=232)
    text(d, (box[0] + 28, box[1] + 26), "lunedì 21 dicembre", 20, "SemiBold", D_TEXT)
    text(d, (box[2] - 28, box[1] + 30), "21:47", 15, "Medium", D_MUT, anchor="ra")
    qs = [("Wi-Fi", "Casa · attivo", True), ("Bluetooth", "Spento", False), ("Non disturbare", "Spento", False),
          ("Tema scuro", "Attivo", True), ("Luce notturna", "Attiva", True), ("Modalità aereo", "Spenta", False)]
    for i, (sym, label, on) in enumerate(qs):
        x = box[0] + 28 + (i % 3) * 158; y = box[1] + 78 + (i // 3) * 104
        if on:
            g = grad((142, 90), [(0, BLUE), (1, VIOLET)], 90)
            m = Image.new("L", (142, 90), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, 141, 89], radius=16, fill=255)
            img.paste(g, (x, y), m)
        else:
            d.rounded_rectangle([x, y, x + 142, y + 90], radius=16, fill=D_S2)
        wrap(d, (x + 18, y + 14), sym, 110, 15, "SemiBold", WHITE if on else D_TEXT, lh=1.25, max_lines=2)
        text(d, (x + 18, y + 62), label, 12, "Regular", (221, 214, 254) if on else D_MUT)
    # luminosità / volume
    for i, (sym, frac) in enumerate([("Luminosità", 0.75), ("Volume", 0.45)]):
        y = box[1] + 300 + i * 52
        text(d, (box[0] + 28, y + 10), sym, 13, "Medium", D_TEXT, anchor="lm")
        d.rounded_rectangle([box[0] + 128, y, box[2] - 28, y + 20], radius=10, fill=D_S3)
        g = grad((int((box[2] - box[0] - 156) * frac), 20), SIG, 0)
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.size[0] - 1, 19], radius=10, fill=255)
        img.paste(g, (box[0] + 128, y), m)
    text(d, (box[0] + 28, box[1] + 424), "Notifiche", 15, "SemiBold", D_TEXT)
    pill(d, [box[2] - 140, box[1] + 420, box[2] - 28, box[1] + 450], "Cancella tutto", size=12)
    notes = [("updater", "Aggiornamento pronto", "Si installa al riavvio · 10 min fa", True),
             ("shield", "Copia di sicurezza completata", "Oggi, 18:30 · tutto a posto", False),
             ("mail", "Posta", "2 nuovi messaggi", False)]
    for i, (k, t, s, act) in enumerate(notes):
        y = box[1] + 464 + i * 96
        d.rounded_rectangle([box[0] + 28, y, box[2] - 28, y + 84], radius=16,
                            fill=D_S2 if act else D_S1)
        icon(img, box[0] + 44, y + 16, 44, k)
        text(d, (box[0] + 104, y + 16), t, 14.5, "SemiBold", D_TEXT)
        text(d, (box[0] + 104, y + 42), s, 12.5, "Regular", D_MUT)
        text(d, (box[2] - 48, y + 22), "×", 12, "Medium", D_FAINT, anchor="mm")
    panel(img, dark=True)
    save(img, "05-notifiche-impostazioni-rapide.png")

def lockscreen():
    img = wallpaper(1600, 900, dim=55)
    d = ImageDraw.Draw(img)
    text(d, (800, 120), "21:47", 110, "DisplayLight", WHITE, anchor="ma")
    text(d, (800, 252), "lunedì 21 dicembre", 22, "Medium", (226, 232, 255), anchor="ma")
    # notifica discreta
    box = [560, 316, 1040, 384]
    d2 = glass(img, box, r=18, dark=True, alpha=170)
    icon(img, box[0] + 16, box[1] + 14, 40, "mail")
    text(d2, (box[0] + 70, box[1] + 14), "Posta · 2 nuovi messaggi", 14, "SemiBold", D_TEXT)
    text(d2, (box[0] + 70, box[1] + 40), "Contenuto nascosto finché non sblocchi", 12.5, "Regular", D_MUT)
    # avatar + password
    av = grad((104, 104), SIG, 135)
    m = Image.new("L", (104, 104), 0); ImageDraw.Draw(m).ellipse([0, 0, 103, 103], fill=255)
    img.paste(av, (748, 448), m)
    d.ellipse([748, 448, 851, 551], outline=(200, 215, 255), width=2)
    text(d, (800, 500), "T", 48, "Bold", WHITE, anchor="mm")
    text(d, (800, 572), "Tushi", 24, "SemiBold", WHITE, anchor="ma")
    pw = [590, 624, 1010, 684]
    d3 = glass(img, pw, r=30, dark=True, alpha=200)
    d3.rounded_rectangle(pw, radius=30, outline=CYAN, width=2)
    text(d3, (800, 654), "● ● ● ● ● ● ● ●", 16, "Medium", D_TEXT, anchor="mm")
    text(d3, (972, 654), "→", 20, "Bold", CYAN_PALE, anchor="mm")
    text(d, (800, 700), "Premi Invio · impronta o PIN se attivi", 13, "Regular", D_MUT, anchor="ma")
    for i, label in enumerate(["Sospendi", "Riavvia", "Spegni"]):
        cx = 800 + (i - 1) * 150
        d.ellipse([cx - 24, 796, cx + 24, 844], fill=(10, 16, 40), outline=(140, 155, 195))
        if i == 0:
            d.rectangle([cx - 8, 810, cx - 3, 830], fill=WHITE)
            d.rectangle([cx + 3, 810, cx + 8, 830], fill=WHITE)
        elif i == 1:
            d.arc([cx - 11, 809, cx + 11, 831], 40, 330, fill=WHITE, width=3)
            d.polygon([(cx + 6, 804), (cx + 15, 812), (cx + 4, 815)], fill=WHITE)
        else:
            d.arc([cx - 11, 810, cx + 11, 832], -60, 240, fill=WHITE, width=3)
            d.line([cx, 806, cx, 820], fill=WHITE, width=3)
        text(d, (cx, 852), label, 12, "Medium", D_MUT, anchor="ma")
    save(img, "06-lockscreen-login.png")

# ---------------------------------------------------------------- app TushiOS
def app_canvas(title, kind, dark=True):
    img = wallpaper(1440, 900, light=not dark, dim=30 if dark else 0, blur=8)
    box = [70, 60, 1370, 780]
    d = window(img, box, title, kind, dark)
    panel(img, dark=dark, running=(kind,))
    return img, box, d

def card(d, box, dark=True, fill=None):
    d.rounded_rectangle(box, radius=18, fill=fill or (D_S1 if dark else L_S1),
                        outline=D_LINE if dark else L_LINE, width=1)

def welcome():
    img, box, d = app_canvas("TushiOS — Centro di controllo", "logo")
    sb = [box[0] + 16, box[1] + 64, box[0] + 256, box[3] - 16]
    sidebar(d, sb, [("logo", "Panoramica"), ("x", "App"), ("x", "Aggiornamenti"),
                    ("x", "Programmi Windows"), ("x", "Giochi"), ("x", "Protezione"),
                    ("x", "Aiuto")], active=0)
    x = box[0] + 292
    text(d, (x, box[1] + 78), "Ciao Tushi", 32, "Display", D_TEXT)
    text(d, (x, box[1] + 124), "Il tuo PC è a posto. Ecco le cose utili, senza terminale.",
         15, "Regular", D_MUT)
    for i, (label, dot) in enumerate([("Sistema aggiornato", OK), ("Copia di sicurezza oggi", OK),
                                      ("Driver grafici OK", OK)]):
        pill(d, [x + i * 238, box[1] + 160, x + i * 238 + 222, box[1] + 196], label, dot=dot, size=12.5)
    actions = [("store", "Installa app", "Negozio gratuito, senza account"),
               ("windows", "Programmi Windows", "Doppio clic sul .exe, pensiamo noi"),
               ("gaming", "Giochi", "Steam e Proton in un clic"),
               ("shield", "Proteggi i tuoi file", "Copie automatiche e ripristino"),
               ("settings", "Impostazioni", "Schermo, audio, Wi-Fi e altro"),
               ("help", "Aiuto e primi passi", "Guide brevi in italiano")]
    for i, (k, t, s) in enumerate(actions):
        cx = x + (i % 2) * 492; cy = box[1] + 224 + (i // 2) * 118
        card(d, [cx, cy, cx + 468, cy + 100])
        chip_icon(img, cx + 18, cy + 18, 64, k)
        text(d, (cx + 102, cy + 22), t, 17, "SemiBold", D_TEXT)
        text(d, (cx + 102, cy + 52), s, 13.5, "Regular", D_MUT)
        text(d, (cx + 438, cy + 50), "›", 22, "Medium", D_FAINT, anchor="mm")
    # checklist setup
    cy = box[1] + 592
    card(d, [x, cy, x + 960, cy + 84], fill=D_S2)
    text(d, (x + 24, cy + 18), "Configurazione iniziale · 3 di 5 fatte", 14.5, "SemiBold", D_TEXT)
    d.rounded_rectangle([x + 24, cy + 52, x + 640, cy + 64], radius=6, fill=D_S3)
    g = grad((int(616 * 0.6), 12), SIG, 0)
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, g.size[0] - 1, 11], radius=6, fill=255)
    img.paste(g, (x + 24, cy + 52), m)
    button(img, [x + 700, cy + 20, x + 936, cy + 64], "Continua la configurazione")
    save(img, "07-welcome-centro-controllo.png")

def recovery():
    img, box, d = app_canvas("TushiOS — Torna indietro", "recovery")
    x = box[0] + 48
    text(d, (x, box[1] + 80), "Torna a una copia di sicurezza", 30, "Display", D_TEXT)
    wrap(d, (x, box[1] + 126),
         "Se dopo un aggiornamento qualcosa non funziona, riporta il computer a com'era prima. "
         "I tuoi file personali non vengono toccati.", 760, 15)
    snaps = [("Dopo l'aggiornamento di oggi", "oggi, ore 18:42 · copia n. 43", False, "Sistema"),
             ("Prima dell'aggiornamento di oggi", "oggi, ore 18:30 · copia n. 42", True, "Consigliata"),
             ("Copia automatica di ieri", "ieri, ore 09:15 · copia n. 41", False, "Automatica"),
             ("Prima dell'aggiornamento del 15 dicembre", "15 dicembre, ore 21:03 · copia n. 38", False, "Sistema")]
    y = box[1] + 196
    d.line([x + 17, y + 20, x + 17, y + 4 * 104 - 60], fill=D_LINE, width=3)
    for i, (t, s, rec, tag) in enumerate(snaps):
        cy = y + i * 104
        card(d, [x + 52, cy, x + 820, cy + 88],
             fill=(25, 40, 84) if rec else D_S1)
        if rec:
            d.rounded_rectangle([x + 52, cy, x + 820, cy + 88], radius=18, outline=CYAN, width=2)
        d.ellipse([x + 6, cy + 32, x + 28, cy + 54], fill=CYAN if rec else D_S3,
                  outline=NAVY_DEEP, width=3)
        text(d, (x + 80, cy + 18), t, 16.5, "SemiBold", D_TEXT)
        text(d, (x + 80, cy + 48), s, 13.5, "Regular", D_MUT)
        pill(d, [x + 820 - 170, cy + 24, x + 820 - 24, cy + 60],
             "★ Consigliata" if rec else tag, active=rec, size=12.5)
    button(img, [x + 52, y + 432, x + 380, y + 486], "Ripristina questa copia")
    button(img, [x + 396, y + 432, x + 600, y + 486], "Aggiorna l'elenco", kind="ghost")
    # pannello soccorso/emergenza a destra
    px = box[2] - 400
    card(d, [px, box[1] + 80, box[2] - 40, box[3] - 40], fill=(42, 22, 34))
    d.rounded_rectangle([px, box[1] + 80, box[2] - 40, box[1] + 86], radius=3, fill=ERR)
    icon(img, px + 28, box[1] + 112, 56, "emergency")
    text(d, (px + 100, box[1] + 118), "Soccorso", 22, "Display", D_TEXT)
    text(d, (px + 100, box[1] + 150), "Quando il PC non parte", 13.5, "Regular", D_MUT)
    wrap(d, (px + 28, box[1] + 196),
         "Avvia TushiOS in modalità soccorso dal menu di avvio: da lì puoi ripristinare una copia, "
         "controllare il disco o salvare i file su una chiavetta.", 304, 14, lh=1.5, max_lines=5)
    for i, label in enumerate(["Ripristina una copia", "Salva i miei file", "Controlla il disco"]):
        button(img, [px + 28, box[1] + 330 + i * 68, box[2] - 68, box[1] + 382 + i * 68],
               label, kind="ghost")
    pill(d, [px + 28, box[3] - 96, box[2] - 68, box[3] - 60],
         "Nessuna azione cancella i file senza conferma", size=11.5)
    save(img, "08-recovery-emergenza.png")

def windows_apps():
    img, box, d = app_canvas("TushiOS — Programmi Windows", "windows")
    sb = [box[0] + 16, box[1] + 64, box[0] + 256, box[3] - 16]
    sidebar(d, sb, [("logo", "I miei programmi"), ("x", "Installa da file .exe"),
                    ("x", "Compatibilità"), ("x", "Aiuto")], active=0)
    x = box[0] + 292
    text(d, (x, box[1] + 78), "I tuoi programmi Windows", 30, "Display", D_TEXT)
    text(d, (x, box[1] + 122), "Doppio clic sul file .exe: TushiOS lo prepara e lo avvia, senza configurazioni.",
         14.5, "Regular", D_MUT)
    # drop zone
    dz = [x, box[1] + 162, x + 960, box[1] + 286]
    d.rounded_rectangle(dz, radius=18, fill=(20, 36, 78))
    for i in range(0, 960, 26):  # bordo tratteggiato
        d.line([x + i, dz[1], x + i + 14, dz[1]], fill=CYAN, width=2)
        d.line([x + i, dz[3], x + i + 14, dz[3]], fill=CYAN, width=2)
    icon(img, x + 448, dz[1] + 20, 56, "windows")
    text(d, (x + 480, dz[1] + 88), "Trascina qui un file .exe  ·  oppure  Scegli un file",
         15, "SemiBold", D_TEXT, anchor="ma")
    apps = [("EditorFoto.exe", "Pronto · si avvia dal menu Start", OK, "Avvia"),
            ("GestionaleStudio.exe", "Pronto · collegamento sul desktop", OK, "Avvia"),
            ("VecchioGioco.exe", "Da verificare · potrebbe servire un componente", WARN, "Controlla")]
    for i, (t, s, dot, btn) in enumerate(apps):
        cy = box[1] + 314 + i * 104
        card(d, [x, cy, x + 960, cy + 88])
        chip_icon(img, x + 16, cy + 12, 64, "windows")
        text(d, (x + 100, cy + 18), t, 16.5, "SemiBold", D_TEXT)
        d.ellipse([x + 100, cy + 54, x + 112, cy + 66], fill=dot)
        text(d, (x + 122, cy + 50), s, 13.5, "Regular", D_MUT)
        button(img, [x + 960 - 180, cy + 20, x + 960 - 24, cy + 68], btn,
               kind="primary" if btn == "Avvia" else "ghost")
    pill(d, [x, box[3] - 76, x + 560, box[3] - 36],
         "Ogni programma sta nel suo spazio: non tocca il resto del sistema", dot=CYAN, size=12.5)
    save(img, "09-programmi-windows.png")

def gaming():
    img, box, d = app_canvas("TushiOS — Giochi", "gaming")
    x = box[0] + 48
    text(d, (x, box[1] + 80), "Giochi su TushiOS", 30, "Display", D_TEXT)
    text(d, (x, box[1] + 124), "Solo se lo vuoi tu: niente è preinstallato. Ogni installazione chiede conferma.",
         14.5, "Regular", D_MUT)
    # modalità gaming hero
    hero = [x, box[1] + 168, x + 1204, box[1] + 300]
    g = grad((1204, 132), [(0, (30, 27, 75)), (0.55, (76, 29, 149)), (1, (124, 58, 237))], 0)
    m = Image.new("L", (1204, 132), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, 1203, 131], radius=20, fill=255)
    img.paste(g, (hero[0], hero[1]), m)
    icon(img, x + 28, hero[1] + 28, 76, "gaming")
    text(d, (x + 128, hero[1] + 30), "Modalità Giochi", 22, "Display", WHITE)
    text(d, (x + 128, hero[1] + 66),
         "Prestazioni al massimo, notifiche in silenzio finché giochi. Si spegne da sola.", 14, "Regular",
         (221, 214, 254))
    pill(d, [x + 128, hero[1] + 92, x + 330, hero[1] + 120], "Scheda grafica: pronta ✓", size=12)
    toggle(d, hero[2] - 70, hero[1] + 66, on=True)
    stores = [("Steam", "La libreria più grande: i giochi Windows girano con Proton, integrato.",
               "Installato", "Apri Steam", True),
              ("Heroic", "Epic e GOG in un'unica libreria, senza launcher pesanti.",
               "Non installato · 180 MB", "Installa", False),
              ("Lutris", "Per giochi e launcher particolari, con ricette già pronte.",
               "Non installato · 95 MB", "Installa", False)]
    for i, (t, s, status, btn, primary) in enumerate(stores):
        cx = x + i * 416; cy = box[1] + 332
        card(d, [cx, cy, cx + 388, cy + 216])
        chip_icon(img, cx + 20, cy + 20, 60, "gaming")
        text(d, (cx + 96, cy + 28), t, 19, "SemiBold", D_TEXT)
        text(d, (cx + 96, cy + 58), status, 12.5, "Regular", OK if primary else D_MUT)
        wrap(d, (cx + 20, cy + 100), s, 348, 13.5, lh=1.5)
        button(img, [cx + 20, cy + 156, cx + 368, cy + 200], btn,
               kind="primary" if primary else "ghost")
    cy = box[1] + 580
    card(d, [x, cy, x + 1204, cy + 76], fill=D_S2)
    text(d, (x + 24, cy + 16), "Contatore FPS in gioco (MangoHud)", 15, "SemiBold", D_TEXT)
    text(d, (x + 24, cy + 44), "Mostra fotogrammi e temperature mentre giochi. Tasto destro sul gioco › Opzioni.",
         13, "Regular", D_MUT)
    toggle(d, x + 1204 - 60, cy + 38, on=False)
    save(img, "10-gaming.png")

def installer():
    img = wallpaper(1440, 900, dim=35, blur=6)
    box = [120, 70, 1320, 800]
    d = window(img, box, "Installa TushiOS", "installer")
    # progresso superiore gradiente
    d.rounded_rectangle([box[0] + 24, box[1] + 58, box[2] - 24, box[1] + 64], radius=3, fill=D_S3)
    g = grad((int((box[2] - box[0] - 48) * 0.55), 6), SIG, 0)
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, g.size[0] - 1, 5], radius=3, fill=255)
    img.paste(g, (box[0] + 24, box[1] + 58), m)
    steps = ["Benvenuto", "Posizione e tastiera", "Disco", "Il tuo account", "Riepilogo", "Installazione"]
    sx = box[0] + 36; sy = box[1] + 104
    for i, s in enumerate(steps):
        cy = sy + i * 62
        if i < 2:
            d.ellipse([sx, cy, sx + 30, cy + 30], fill=OK_D)
            text(d, (sx + 15, cy + 15), "✓", 15, "Bold", WHITE, anchor="mm")
        elif i == 2:
            av = grad((30, 30), SIG, 135)
            mm = Image.new("L", (30, 30), 0); ImageDraw.Draw(mm).ellipse([0, 0, 29, 29], fill=255)
            img.paste(av, (sx, cy), mm)
            text(d, (sx + 15, cy + 15), "3", 14, "Bold", WHITE, anchor="mm")
        else:
            d.ellipse([sx, cy, sx + 30, cy + 30], outline=D_LINE, width=2)
            text(d, (sx + 15, cy + 15), str(i + 1), 13, "Medium", D_FAINT, anchor="mm")
        if i < len(steps) - 1:
            d.line([sx + 15, cy + 34, sx + 15, cy + 58], fill=D_LINE, width=2)
        text(d, (sx + 46, cy + 15), s, 14.5, "SemiBold" if i == 2 else "Medium",
             D_TEXT if i <= 2 else D_FAINT, anchor="lm")
    x = box[0] + 360
    text(d, (x, box[1] + 104), "Dove installiamo TushiOS?", 28, "Display", D_TEXT)
    text(d, (x, box[1] + 148), "Consigliamo l'installazione accanto a Windows: non perdi nulla e scegli all'avvio.",
         14.5, "Regular", D_MUT)
    opts = [("Accanto a Windows", "Dual boot · TushiOS in 80 GB liberi · Windows resta com'è", True, "Consigliato"),
            ("Su tutto il disco", "Cancella tutto il contenuto del disco scelto", False, ""),
            ("Partizioni manuali", "Per chi sa già cosa fare", False, "Avanzato")]
    for i, (t, s, sel, tag) in enumerate(opts):
        cy = box[1] + 196 + i * 104
        card(d, [x, cy, box[2] - 48, cy + 88], fill=(25, 40, 84) if sel else D_S1)
        if sel:
            d.rounded_rectangle([x, cy, box[2] - 48, cy + 88], radius=18, outline=CYAN, width=2)
        d.ellipse([x + 24, cy + 30, x + 52, cy + 58], outline=CYAN if sel else D_LINE, width=2)
        if sel:
            d.ellipse([x + 32, cy + 38, x + 44, cy + 50], fill=CYAN)
        text(d, (x + 72, cy + 18), t, 17, "SemiBold", D_TEXT)
        text(d, (x + 72, cy + 50), s, 13.5, "Regular", D_MUT)
        if tag:
            pill(d, [box[2] - 48 - 170, cy + 24, box[2] - 48 - 24, cy + 60], tag, active=sel, size=12.5)
    # opzioni sicurezza
    cy = box[1] + 524
    card(d, [x, cy, box[2] - 48, cy + 76], fill=D_S2)
    text(d, (x + 24, cy + 14), "Cifra il disco (consigliato su portatili)", 15, "SemiBold", D_TEXT)
    text(d, (x + 24, cy + 42), "Ti chiederemo una frase di sblocco all'avvio.", 13, "Regular", D_MUT)
    toggle(d, box[2] - 48 - 56, cy + 38, on=True)
    button(img, [x, box[3] - 92, x + 170, box[3] - 40], "Indietro", kind="ghost")
    text(d, ((x + box[2]) / 2, box[3] - 66), "Nessuna modifica finché non confermi nel riepilogo",
         12.5, "Regular", D_FAINT, anchor="mm")
    button(img, [box[2] - 48 - 210, box[3] - 92, box[2] - 48, box[3] - 40], "Continua  →")
    panel(img, dark=True, running=("installer",))
    save(img, "11-installer-calamares.png")

# ---------------------------------------------------------------- sistema
def icons_theme():
    img = Image.new("RGBA", (1600, 1100), NAVY_DEEP + (255,))
    d = ImageDraw.Draw(img)
    text(d, (56, 44), "Icone, cursori e tema — famiglia TushiOS", 30, "Display", D_TEXT)
    text(d, (56, 92), "Squircle e glifo restano; ogni app guadagna una tinta propria: riconoscibile a colpo d'occhio, anche a 24px.",
         15, "Regular", D_MUT)
    fam = [("logo", "TushiOS"), ("recovery", "Torna\nindietro"), ("emergency", "Soccorso"),
           ("gaming", "Giochi"), ("windows", "Programmi\nWindows"), ("updater", "Aggiorna-\nmenti"),
           ("installer", "Installa"), ("files", "File"), ("browser", "Browser"),
           ("store", "Negozio"), ("settings", "Impostazioni"), ("shield", "Protezione")]
    for i, (k, label) in enumerate(fam):
        cx = 56 + (i % 6) * 150; cy = 150 + (i // 6) * 190
        icon(img, cx, cy, 96, k)
        icon(img, cx + 104, cy + 64, 32, k)  # prova piccola dimensione
        for j, ln in enumerate(label.split("\n")):
            text(d, (cx + 48, cy + 108 + j * 18), ln, 13, "Medium", D_TEXT, anchor="ma")
    # prima ISO13: tutte stesso gradiente
    text(d, (56, 560), "ISO13 (prima): stesso gradiente per tutte → si confondono nel pannello", 14, "SemiBold", D_MUT)
    old = ["tushios", "tushios-recovery", "tushios-emergency", "tushios-gaming",
           "tushios-windows", "tushios-updater", "tushios-installer"]
    for i, name in enumerate(old):
        p = os.path.join(ASSETS, "icons", name + "-64.png")
        if os.path.exists(p):
            img.paste(Image.open(p).convert("RGBA"), (56 + i * 84, 592))
    # palette
    text(d, (980, 560), "Palette: gradiente firma solo come accento", 14, "SemiBold", D_MUT)
    sw = [("Ciano", CYAN, "#22D3EE"), ("Blu", BLUE, "#2563EB"), ("Viola", VIOLET, "#7C3AED"),
          ("Navy", NAVY, "#0B1533"), ("Superficie scura", D_S2, "#192242"),
          ("Perla chiara", L_BG, "#EEF2FB"), ("OK", OK, "#4ADE80"), ("Attenzione", WARN, "#FBBF24")]
    for i, (label, col, hx) in enumerate(sw):
        x = 980 + (i % 4) * 140; y = 592 + (i // 4) * 96
        d.rounded_rectangle([x, y, x + 120, y + 52], radius=12, fill=col, outline=D_LINE)
        text(d, (x, y + 60), label, 12, "SemiBold", D_TEXT)
        text(d, (x, y + 78), hx, 11, "Regular", D_FAINT)
    # cursori + tipografia/raggi
    text(d, (56, 806), "Cursori TushiOS (24/32/48px, contorno navy, accento ciano)", 14, "SemiBold", D_MUT)
    for i, s in enumerate([28, 40, 56]):
        x = 56 + i * 110; y = 846
        d.polygon([(x, y), (x, y + s), (x + s * 0.32, y + s * 0.72), (x + s * 0.5, y + s),
                   (x + s * 0.66, y + s * 0.92), (x + s * 0.48, y + s * 0.64), (x + s * 0.78, y + s * 0.64)],
                  fill=WHITE, outline=NAVY_DEEP)
        d.ellipse([x + s * 0.72, y + s * 0.08, x + s * 0.92, y + s * 0.28], fill=CYAN)
    text(d, (420, 842), "Aa", 54, "Display", D_TEXT)
    text(d, (420, 920), "Inter · Display 28/32 · Titoli 17–20 · Corpo 14–15 · Minimo 12", 13.5, "Regular", D_MUT)
    text(d, (980, 806), "Raggi e spazi (griglia 4pt)", 14, "SemiBold", D_MUT)
    for i, (r, label) in enumerate([(8, "8 controlli"), (12, "12 pulsanti"), (18, "18 card"), (26, "26 pannelli")]):
        x = 980 + i * 140
        d.rounded_rectangle([x, 846, x + 110, 916], radius=r, fill=D_S2, outline=CYAN, width=2)
        text(d, (x + 55, 928), label, 12, "Medium", D_TEXT, anchor="ma")
    text(d, (56, 1010), "Tema Plasma chiaro/scuro dagli stessi token: superfici neutre tinte navy, vetro con blur limitato, focus ciano sempre visibile.",
         14, "Regular", D_MUT)
    save(img, "12-icone-cursori-tema.png")

def multimonitor_motion():
    img = Image.new("RGBA", (1600, 1000), NAVY_DEEP + (255,))
    d = ImageDraw.Draw(img)
    text(d, (56, 44), "Multi-monitor, finestre e animazioni", 30, "Display", D_TEXT)
    # due monitor
    for i, (x, w, label) in enumerate([(56, 880, "Monitor principale · pannello + Start"),
                                       (980, 564, "Secondo monitor · solo orologio")]):
        box = [x, 120, x + w, 560]
        wp = wallpaper(w - 16, 424, dim=20)
        img.paste(wp, (x + 8, 128))
        d.rounded_rectangle(box, radius=18, outline=D_LINE, width=3)
        text(d, (x + w / 2, 576), label, 13.5, "Medium", D_MUT, anchor="ma")
        if i == 0:
            d.rounded_rectangle([x + 90, 190, x + 560, 470], radius=16, fill=D_BG, outline=D_LINE)
            text(d, (x + 118, 214), "Finestra agganciata a sinistra (½)", 14, "SemiBold", D_TEXT)
            d.rounded_rectangle([x + 576, 190, x + 800, 322], radius=16, fill=D_S1, outline=D_LINE)
            d.rounded_rectangle([x + 576, 338, x + 800, 470], radius=16, fill=D_S1, outline=D_LINE)
            text(d, (x + 688, 246), "¼", 20, "Bold", CYAN, anchor="mm")
            text(d, (x + 688, 394), "¼", 20, "Bold", CYAN, anchor="mm")
            # pannello mini
            d.rounded_rectangle([x + 16, 492, x + w - 16, 544], radius=16, fill=(16, 22, 48))
            for j, k in enumerate(["logo", "files", "browser", "gaming"]):
                icon(img, x + w / 2 - 110 + j * 56, 500, 36, k)
            text(d, (x + w - 36, 518), "21:47", 14, "SemiBold", D_TEXT, anchor="rm")
        else:
            d.rounded_rectangle([x + 60, 200, x + w - 60, 440], radius=16, fill=D_BG, outline=D_LINE)
            text(d, (x + 88, 226), "La finestra si ricorda dove stava", 14, "SemiBold", D_TEXT)
            text(d, (x + 88, 258), "Se stacchi il monitor, torna sul principale:", 13, "Regular", D_MUT)
            text(d, (x + 88, 282), "mai finestre perse fuori schermo.", 13, "Regular", D_MUT)
            d.rounded_rectangle([x + w - 150, 492, x + w - 16, 544], radius=16, fill=(16, 22, 48))
            text(d, (x + w - 36, 518), "21:47", 14, "SemiBold", D_TEXT, anchor="rm")
    # storyboard animazione Start
    text(d, (56, 640), "Animazioni: brevi, con uno scopo (mai decorazione lenta)", 16, "SemiBold", D_TEXT)
    frames = [("0 ms", 0.86, 90), ("90 ms", 0.95, 170), ("180 ms", 1.0, 255)]
    for i, (label, scale, alpha) in enumerate(frames):
        cx = 220 + i * 300; base = 920
        w, h = int(240 * scale), int(190 * scale)
        box = [cx - w / 2, base - h, cx + w / 2, base]
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rounded_rectangle(box, radius=18, fill=(25, 34, 66, alpha), outline=(103, 232, 249, alpha))
        ld.rounded_rectangle([box[0] + 18, box[1] + 16, box[2] - 18, box[1] + 48], radius=10,
                             fill=(255, 255, 255, alpha // 3))
        for r in range(2):
            for c in range(4):
                ld.rounded_rectangle([box[0] + 24 + c * 52, box[1] + 66 + r * 52,
                                      box[0] + 60 + c * 52, box[1] + 102 + r * 52],
                                     radius=10, fill=(37, 99, 235, alpha))
        img.alpha_composite(layer)
        text(d, (cx, base + 14), label, 13, "Medium", D_MUT, anchor="ma")
        if i < 2:
            text(d, (cx + 150, 820), "→", 26, "Medium", CYAN, anchor="mm")
    notes = ["Start/Overview: 180 ms, scala 96→100% + dissolvenza",
             "Finestre: 160 ms apertura, aggancio con anteprima vetro",
             "Notifiche: scivolano da destra, 220 ms, mai sopra i giochi",
             "«Riduci animazioni» e PC lenti: tutto istantaneo, zero blur"]
    for i, n in enumerate(notes):
        text(d, (1040, 700 + i * 56), "•  " + n, 14.5, "Regular", D_TEXT)
    save(img, "13-multimonitor-animazioni.png")

def contact_sheet():
    rows = [
        ("Desktop", "iso13/iso13-desktop-dark-host-1280x720.png", "01-desktop-scuro.png"),
        ("Menu Start e pannello", "start-menu.png", "03-menu-start.png"),
        ("Welcome → Centro di controllo", "iso13/iso13-welcome-light-1280x800.png",
         "07-welcome-centro-controllo.png"),
        ("Giochi", "iso13/iso13-gaming-light-1280x800.png", "10-gaming.png"),
        ("Programmi Windows / Recovery", "recovery-main.png", "08-recovery-emergenza.png"),
        ("Installer Calamares", "installer.png", "11-installer-calamares.png"),
        ("Lockscreen / login", "iso13/iso13-lockscreen-host-1280x720.png", "06-lockscreen-login.png"),
        ("Icone famiglia", "iso13/iso13-icone-famiglia-1280x360.png", "12-icone-cursori-tema.png"),
    ]
    W, rh, head = 1680, 330, 120
    img = Image.new("RGBA", (W, head + rh * len(rows) + 30), (10, 14, 32, 255))
    d = ImageDraw.Draw(img)
    text(d, (48, 36), "TushiOS — revamp GUI/DE: prima (ISO13) / dopo (proposta)", 32, "Display", D_TEXT)
    text(d, (48, 82), "Mockup di design, non screenshot VM. Dettagli e piano in docs/GUI-REVAMP.md",
         15, "Regular", D_MUT)
    tw, th = 720, 252
    for i, (label, before, after) in enumerate(rows):
        y = head + i * rh
        text(d, (48, y + 6), label, 19, "SemiBold", D_TEXT)
        text(d, (48, y + 38), "PRIMA · ISO13", 12, "Bold", D_FAINT)
        text(d, (W - 48 - tw, y + 38), "DOPO · REVAMP", 12, "Bold", CYAN)
        for j, (path, x) in enumerate([(os.path.join(SHOTS, before), 48),
                                       (os.path.join(HERE, after), W - 48 - tw)]):
            if os.path.exists(path):
                pic = Image.open(path).convert("RGB")
                scale = max(tw / pic.width, th / pic.height)
                pic = pic.resize((int(pic.width * scale) + 1, int(pic.height * scale) + 1), Image.LANCZOS)
                px, py = (pic.width - tw) // 2, (pic.height - th) // 2
                bg = pic.crop((px, py, px + tw, py + th))
                img.paste(bg, (x, y + 62))
                d.rounded_rectangle([x, y + 62, x + tw - 1, y + 62 + th - 1], radius=14,
                                    outline=D_LINE, width=1)
        text(d, (W / 2, y + 62 + th / 2), "→", 40, "Bold", CYAN, anchor="mm")
    save(img, "00-contact-sheet-prima-dopo.png")

if __name__ == "__main__":
    desktop(dark=True)
    desktop(dark=False)
    start_menu()
    overview()
    notifications()
    lockscreen()
    welcome()
    recovery()
    windows_apps()
    gaming()
    installer()
    icons_theme()
    multimonitor_motion()
    contact_sheet()
