#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render superfici revamp dai token/asset REALI implementati.

Non sono screenshot VM (PyQt6/Plasma non girano sull'host): disegna
con PIL usando palette.json (surface/semantic/radius), wallpaper e
icone tinta-app versionati, e la configurazione DE dichiarata
(pannello flottante 56px, Start centrato, widget orologio). Serve a
verificare gerarchia/contrasto/leggibilita' 24-32px prima della VM;
la prova finale resta lo screenshot in VM dopo il merge (gate ISO).
Output: docs/screenshots/revamp-implemented/*.png + contact sheet.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent.parent
OUT = REPO / "docs" / "screenshots" / "revamp-implemented"
PALETTE = json.loads((ROOT / "branding" / "palette.json")
                     .read_text(encoding="utf-8"))
S = PALETTE["surface"]
SEM = PALETTE["semantic"]
C = PALETTE["colors"]
W, H = 1280, 720


def rgb(hexcolor, alpha=255):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf" if bold
        else "/usr/share/fonts/opentype/inter/InterDisplay-Regular.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def rr(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill,
                           outline=outline, width=width)


def text(draw, xy, value, size=16, color="#FFFFFF", bold=False,
         anchor="la"):
    draw.text(xy, value, font=font(size, bold), fill=rgb(color),
              anchor=anchor)


def icon(name, size):
    if name == "tushios":
        path = ROOT / "assets" / "icons" / f"tushios-{size}.png"
        if not path.exists():
            path = ROOT / "assets" / "tushios.png"
    else:
        path = ROOT / "assets" / "icons" / f"tushios-{name}-{size}.png"
        if not path.exists():  # taglie non canoniche: scala da 128
            path = ROOT / "assets" / "icons" / f"tushios-{name}-128.png"
    return Image.open(path).convert("RGBA").resize((size, size),
                                                    Image.LANCZOS)


def paste(img, overlay, xy):
    img.alpha_composite(overlay, xy)


def wallpaper(dark=True):
    name = "wallpaper.png" if dark else "wallpaper-light.png"
    img = Image.open(ROOT / "assets" / name).convert("RGBA")
    img = img.resize((W, H), Image.LANCZOS)
    return img


def glass_panel(img, box, dark=True, radius=26):
    """Vetro calmo: tinta surface.s1 quasi opaca + bordo line 1px.
    (In Plasma aggiunge blur budget; opaco = fallback software.)"""
    surf = S["dark" if dark else "light"]
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    alpha = int(255 * PALETTE["glass"]["darkOpacity" if dark
                                     else "lightOpacity"])
    rr(d, box, radius, rgb(surf["s1"], alpha), rgb(surf["line"], 220), 1)
    img.alpha_composite(layer)


def panel(img, dark=True):
    surf = S["dark" if dark else "light"]
    glass_panel(img, (24, H - 80, W - 24, H - 24), dark, 26)
    d = ImageDraw.Draw(img)
    # Start + app centrati (icone tinta-app reali a 32px)
    names = ["tushios", "windows", "gaming", "recovery", "updater"]
    total = len(names) * 52
    x = (W - total) // 2
    for i, name in enumerate(names):
        paste(img, icon(name, 32), (x + i * 52 + 10, H - 68))
        if i == 0:  # indicatore attivo gradiente firma
            for j in range(28):
                t = j / 28
                col = tuple(int(a + (b - a) * t) for a, b in zip(
                    rgb(C["cyan"])[:3], rgb(C["violet"])[:3])) + (255,)
                d.line([(x + 12 + j, H - 30), (x + 12 + j, H - 27)],
                       fill=col)
    text(d, (W - 44, H - 66), "19:26", 17, surf["text"], True, "ra")
    text(d, (W - 44, H - 44), "lun 21 dic", 12, surf["muted"],
         anchor="ra")
    text(d, (44, H - 60), "Wi-Fi  ·  Audio  ·  Batteria", 13,
         surf["muted"])


def desktop(dark=True):
    img = wallpaper(dark)
    surf = S["dark" if dark else "light"]
    # Widget orologio calmo a sinistra
    glass_panel(img, (36, 36, 300, 150), dark, 18)
    d = ImageDraw.Draw(img)
    text(d, (56, 52), "19:26", 40, surf["text"], True)
    text(d, (58, 104), "lunedì 21 dicembre", 15, surf["muted"])
    # Finestra app (Centro di controllo) con chrome calma
    glass_panel(img, (360, 90, 1120, 560), dark, 18)
    d = ImageDraw.Draw(img)
    text(d, (392, 116), "Centro di controllo TushiOS", 24,
         surf["text"], True)
    text(d, (392, 152), "✓ Aggiornato    Spazio libero 84 GiB", 14,
         SEM["dark" if dark else "light"]["ok"])
    for i, (title, sub) in enumerate([
            ("Sistema", "Aggiornamenti e rete"),
            ("Gaming", "Steam, Heroic, Lutris"),
            ("Programmi Windows", "Trascina un .exe"),
            ("Recovery", "Copie di sicurezza")]):
        x = 392 + (i % 2) * 356
        y = 196 + (i // 2) * 150
        rr(d, (x, y, x + 332, y + 126), 18, rgb(surf["s2"]),
           rgb(surf["line"]))
        text(d, (x + 22, y + 20), title, 19, surf["text"], True)
        text(d, (x + 22, y + 54), sub, 14, surf["muted"])
    panel(img, dark)
    return img


def start_menu():
    img = wallpaper(True)
    glass_panel(img, (340, 92, 940, 616), True, 26)
    d = ImageDraw.Draw(img)
    surf = S["dark"]
    rr(d, (372, 120, 908, 168), 24, rgb(surf["s2"]), rgb(surf["line"]))
    text(d, (396, 133), "Cerca app, file e impostazioni…", 16,
         surf["muted"])
    text(d, (372, 188), "AGGIUNTE", 12, surf["muted"], True)
    apps = [("tushios", "Centro di\ncontrollo"),
            ("windows", "Programmi\nWindows"), ("gaming", "Gaming"),
            ("recovery", "Ripristina"), ("emergency", "Emergenza"),
            ("updater", "Aggiorna"), ("installer", "Installa"),
            ("tushios", "File"), ("windows", "Browser"),
            ("gaming", "Impostazioni"), ("recovery", "Terminale"),
            ("updater", "Store")]
    for i, (name, label) in enumerate(apps):
        x = 396 + (i % 6) * 86
        y = 224 + (i // 6) * 112
        paste(img, icon(name, 48), (x, y))
        for j, line in enumerate(label.split("\n")):
            text(d, (x + 24, y + 54 + j * 16), line, 12, surf["text"],
                 anchor="ma")
    text(d, (372, 470), "CONSIGLIATI", 12, surf["muted"], True)
    for i, name in enumerate(["Documento.odt", "Foto vacanze",
                              "programma.exe"]):
        y = 498 + i * 34
        text(d, (396, y), name, 15, surf["text"])
    text(d, (372, 584), "Tushi", 15, surf["text"], True)
    text(d, (908, 584), "⏻  Energia", 15, surf["muted"], anchor="ra")
    panel(img, True)
    return img


def overview():
    img = wallpaper(True).filter(ImageFilter.GaussianBlur(6))
    overlay = Image.new("RGBA", img.size, rgb(S["dark"]["bg"], 150))
    img.alpha_composite(overlay)
    d = ImageDraw.Draw(img)
    surf = S["dark"]
    rr(d, (440, 36, 840, 84), 24, rgb(surf["s1"], 230),
       rgb(surf["line"]))
    text(d, (640, 50), "Cerca…", 16, surf["muted"], anchor="ma")
    for i, name in enumerate(["Desktop 1", "Giochi", "+"]):
        x = 470 + i * 130
        fill = rgb(C["blue"]) if i == 0 else rgb(surf["s2"], 220)
        rr(d, (x, 104, x + 112, 142), 19, fill, rgb(surf["line"]))
        text(d, (x + 56, 113), name, 14, "#FFFFFF", i == 0, "ma")
    for i, title in enumerate(["Centro di controllo", "Browser",
                               "Gaming"]):
        x = 90 + i * 390
        rr(d, (x, 190, x + 350, 470), 18, rgb(surf["s1"], 235),
           rgb(C["cyan"]) if i == 0 else rgb(surf["line"]),
           3 if i == 0 else 1)
        text(d, (x + 24, 214), title, 19, surf["text"], True)
        rr(d, (x + 24, 260, x + 326, 430), 12, rgb(surf["s2"]))
    text(d, (640, 540), "Trascina le finestre tra i desktop · Meta+Tab",
         15, surf["muted"], anchor="ma")
    panel(img, True)
    return img


def notifications():
    img = desktop(True)
    glass_panel(img, (820, 36, 1244, 616), True, 26)
    d = ImageDraw.Draw(img)
    surf = S["dark"]
    rr(d, (820, 36, 1244, 616), 26, rgb(surf["s1"], 245),
       rgb(surf["line"]))
    text(d, (852, 58), "Impostazioni rapide", 20, surf["text"], True)
    tiles = [("Wi-Fi", True), ("Bluetooth", False),
             ("Non disturbare", False), ("Tema scuro", True),
             ("Luce notturna", False), ("Modalità aereo", False)]
    for i, (label, active) in enumerate(tiles):
        x = 852 + (i % 2) * 188
        y = 100 + (i // 2) * 84
        fill = rgb(C["blue"]) if active else rgb(surf["s2"])
        rr(d, (x, y, x + 172, y + 68), 18, fill, rgb(surf["line"]))
        text(d, (x + 16, y + 22), label, 15, "#FFFFFF", active)
    for i, label in enumerate(["Luminosità", "Volume"]):
        y = 368 + i * 52
        text(d, (852, y), label, 14, surf["muted"])
        rr(d, (852, y + 24, 1212, y + 36), 6, rgb(surf["s3"]))
        rr(d, (852, y + 24, 852 + 240 - i * 70, y + 36), 6,
           rgb(C["cyan"]))
    text(d, (852, 486), "Notifiche", 18, surf["text"], True)
    text(d, (1212, 486), "Cancella tutto", 13, C["cyanPale"],
         anchor="ra")
    rr(d, (852, 522, 1212, 592), 18, rgb(surf["s2"]), rgb(surf["line"]))
    text(d, (872, 536), "Aggiornamenti pronti", 15, surf["text"], True)
    text(d, (872, 562), "Installa quando vuoi · Apri", 13, surf["muted"])
    return img


def lockscreen():
    img = Image.open(ROOT / "assets" / "wallpaper-lock.png") \
        .convert("RGBA").resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    text(d, (640, 70), "19:26", 76, "#F8FAFC", anchor="ma")
    text(d, (640, 162), "lunedì 21 dicembre", 20, "#A8B3C7",
         anchor="ma")
    glass_panel(img, (440, 300, 840, 560), True, 26)
    d = ImageDraw.Draw(img)
    paste(img, icon("tushios", 64), (608, 326))
    text(d, (640, 404), "Tushi", 22, "#F8FAFC", True, "ma")
    rr(d, (492, 446, 788, 498), 26, rgb(S["dark"]["s2"], 230),
       rgb(C["cyan"]), 2)
    text(d, (522, 460), "Password", 16, "#A8B3C7")
    text(d, (640, 516), "Impronta o PIN, se li hai impostati", 13,
         "#A8B3C7", anchor="ma")
    text(d, (640, 664), "⏻   Riavvia   Sospendi", 15, "#A8B3C7",
         anchor="ma")
    return img


def app_window(title, subtitle, dark=False):
    img = Image.new("RGBA", (W, H), rgb(S["dark" if dark else "light"]["bg"]))
    surf = S["dark" if dark else "light"]
    d = ImageDraw.Draw(img)
    rr(d, (60, 48, 1220, 672), 18, rgb(surf["s1"]), rgb(surf["line"]))
    # barra accento gradiente firma
    for j in range(92):
        t = j / 92
        col = tuple(int(a + (b - a) * t) for a, b in zip(
            rgb(C["cyan"])[:3], rgb(C["violet"])[:3])) + (255,)
        d.line([(92, 84 + j), (97, 84 + j)], fill=col)
    text(d, (122, 80), title, 30, surf["text"], True)
    text(d, (122, 124), subtitle, 16, surf["muted"])
    return img, d, surf


def pill(d, x, y, label, kind="ok", dark=False):
    sem = SEM["dark" if dark else "light"]
    w = 24 + len(label) * 8
    rr(d, (x, y, x + w, y + 32), 16, rgb(sem[kind + "Bg"]),
       rgb(sem[kind]))
    text(d, (x + w // 2, y + 6), label, 13, sem[kind], True, "ma")
    return x + w + 12


def control_center():
    img, d, surf = app_window(
        "Centro di controllo TushiOS",
        "Un unico posto per capire se il PC sta bene.")
    # sidebar
    rr(d, (60, 48, 292, 672), 18, rgb(surf["s2"]), rgb(surf["line"]))
    text(d, (88, 76), "CENTRO DI CONTROLLO", 12, surf["muted"], True)
    items = ["Panoramica", "Sistema", "Prestazioni", "Gaming",
             "Manutenzione", "Aspetto", "Sicurezza", "Recovery"]
    for i, name in enumerate(items):
        y = 112 + i * 52
        if i == 0:
            rr(d, (76, y, 276, y + 42), 12, rgb(surf["s3"]))
            d.rectangle((76, y + 6, 79, y + 36), fill=rgb(C["cyan"]))
        text(d, (96, y + 10), name, 16, surf["text"], i == 0)
    # titolo/contenuto spostati a destra della sidebar
    d.rectangle((292, 48, 1220, 216), fill=rgb(surf["s1"]))
    text(d, (340, 80), "Centro di controllo TushiOS", 30,
         surf["text"], True)
    text(d, (340, 124), "Un unico posto per capire se il PC sta bene.",
         16, surf["muted"])
    x = pill(d, 340, 168, "✓ Aggiornato", "ok")
    pill(d, x, 168, "Spazio libero 84 GiB", "info")
    cards = [("Sistema", "Tutto a posto"), ("App", "Catalogo pronto"),
             ("Aggiornamenti", "Nessuno in attesa"),
             ("Programmi Windows", "Trascina un .exe"),
             ("Giochi", "Niente preinstallato"),
             ("Protezione", "Copie di sicurezza attive")]
    for i, (title, sub) in enumerate(cards):
        x = 340 + (i % 2) * 430
        y = 228 + (i // 2) * 132
        rr(d, (x, y, x + 402, y + 108), 18, rgb(surf["s1"]),
           rgb(surf["line"]))
        text(d, (x + 24, y + 20), title, 20, surf["text"], True)
        text(d, (x + 24, y + 56), sub, 15, surf["muted"])
    return img


def recovery():
    img, d, surf = app_window(
        "Torna a una copia di sicurezza",
        "Timeline delle copie: la consigliata è evidenziata.")
    pill(d, 122, 168, "✓ I tuoi file non vengono toccati", "ok")
    rows = [("Prima dell'aggiornamento", "oggi 18:30 · copia n. 42",
             True), ("Copia automatica", "ieri 09:15 · copia n. 41",
             False), ("Prima dell'aggiornamento",
                     "15 dic 21:03 · copia n. 38", False)]
    for i, (title, sub, rec) in enumerate(rows):
        y = 228 + i * 118
        rr(d, (122, y, 1158, y + 96), 18, rgb(surf["s1"]),
           rgb(C["cyan"]) if rec else rgb(surf["line"]), 3 if rec else 1)
        text(d, (152, y + 24), "●", 20, C["cyan"])
        text(d, (190, y + 18), title, 20, surf["text"], True)
        text(d, (190, y + 52), sub, 15, surf["muted"])
        if rec:
            pill(d, 880, y + 30, "★ Consigliata", "info")
        rr(d, (1030, y + 26, 1134, y + 70), 12,
           rgb(C["blue"]) if rec else rgb(surf["s2"]),
           rgb(surf["line"]))
        text(d, (1082, y + 36), "Scegli", 15,
             "#FFFFFF" if rec else surf["text"], True, "ma")
    return img


def windows_apps():
    img, d, surf = app_window(
        "Programmi Windows",
        "Avviali o rimuovili con un clic, senza pensieri.")
    pill(d, 122, 168, "Isolati dal resto del sistema", "info")
    # drop-zone tratteggiata
    box = (122, 228, 1158, 380)
    for x in range(box[0], box[2], 26):
        d.line([(x, box[1]), (min(x + 14, box[2]), box[1])],
               fill=rgb(C["blue"]), width=3)
        d.line([(x, box[3]), (min(x + 14, box[2]), box[3])],
               fill=rgb(C["blue"]), width=3)
    for y in range(box[1], box[3], 26):
        d.line([(box[0], y), (box[0], min(y + 14, box[3]))],
               fill=rgb(C["blue"]), width=3)
        d.line([(box[2], y), (box[2], min(y + 14, box[3]))],
               fill=rgb(C["blue"]), width=3)
    text(d, (640, 272), "Trascina qui un programma Windows (.exe o .msi)",
         22, surf["text"], True, "ma")
    text(d, (640, 312), "Scaricalo solo dal sito ufficiale: pensiamo "
         "noi al resto.", 15, surf["muted"], anchor="ma")
    for i, (name, state) in enumerate([
            ("Programma di esempio", "✓ Pronto"), ("Gioco Windows",
                                                   "Da verificare")]):
        y = 420 + i * 96
        rr(d, (122, y, 1158, y + 76), 18, rgb(surf["s1"]),
           rgb(surf["line"]))
        paste(img, icon("windows", 40), (146, y + 18))
        text(d, (204, y + 24), name, 18, surf["text"], True)
        pill(d, 820, y + 22, state, "ok" if i == 0 else "warn")
        text(d, (1080, y + 24), "Avvia", 16, C["blueDarkText"], True,
             "ma")
    return img


def gaming():
    img, d, surf = app_window(
        "Modalità Giochi",
        "Niente è preinstallato: installi solo se lo chiedi tu.",
        dark=True)
    rr(d, (92, 196, 1188, 330), 18, rgb(surf["s2"]), rgb(surf["line"]))
    text(d, (122, 220), "Scheda grafica rilevata · Vulkan pronto", 17,
         surf["text"], True)
    # toggle
    rr(d, (122, 264, 176, 294), 15, rgb(C["blue"]))
    d.ellipse((146, 267, 170, 291), fill=rgb("#FFFFFF"))
    text(d, (192, 268), "Modalità Gaming attiva", 16, surf["text"])
    text(d, (700, 268), "Contatore FPS: spento", 15, surf["muted"])
    for i, name in enumerate(["Steam", "Heroic", "Lutris"]):
        x = 92 + i * 372
        rr(d, (x, 366, x + 348, 560), 18, rgb(surf["s1"]),
           rgb(surf["line"]))
        paste(img, icon("gaming", 48), (x + 24, 390))
        text(d, (x + 88, 400), name, 22, surf["text"], True)
        text(d, (x + 24, 462), "Dimensione e fonte mostrate\n"
             "prima dell'installazione.", 15, surf["muted"])
        rr(d, (x + 24, 506, x + 150, 544), 12, rgb(C["blue"]))
        text(d, (x + 87, 514), "Installa…", 15, "#FFFFFF", True, "ma")
    return img


def emergency():
    img, d, surf = app_window(
        "Il computer non si avvia? Ripariamolo da qui",
        "Dalla chiavetta USB: cerco l'installazione e la riparo.")
    pill(d, 122, 168, "✓ Nessuna azione cancella i file senza conferma",
         "warn")
    actions = [("Cerca installazioni", True),
               ("Mostra copie di sicurezza", False),
               ("Ripara l'avvio (GRUB)", False),
               ("Reimposta desktop KDE", False)]
    for i, (label, primary) in enumerate(actions):
        y = 240 + i * 96
        rr(d, (122, y, 1158, y + 76), 18,
           rgb(C["blue"]) if primary else rgb(surf["s1"]),
           rgb(surf["line"]))
        paste(img, icon("emergency", 40), (146, y + 18))
        text(d, (204, y + 24), label, 19,
             "#FFFFFF" if primary else surf["text"], primary)
    return img


def calamares():
    img = Image.new("RGBA", (W, H), rgb(S["light"]["bg"]))
    d = ImageDraw.Draw(img)
    surf, dark = S["light"], S["dark"]
    d.rectangle((0, 0, 300, H), fill=rgb(dark["bg"]))
    paste(img, icon("tushios", 64), (36, 36))
    text(d, (116, 52), "TushiOS", 26, "#F8FAFC", True)
    steps = ["Benvenuto", "Lingua", "Disco", "Utente", "Installazione",
             "Fine"]
    for i, step in enumerate(steps):
        y = 150 + i * 64
        if i == 2:
            rr(d, (24, y - 8, 276, y + 40), 12, rgb(dark["s2"]))
            d.rectangle((24, y - 8, 27, y + 40), fill=rgb(C["cyan"]))
        mark = "✓ " if i < 2 else ""
        text(d, (48, y), mark + step, 17,
             "#F8FAFC" if i == 2 else dark["muted"], i == 2)
    text(d, (348, 56), "Dove installiamo TushiOS?", 30, surf["text"],
         True)
    text(d, (348, 102), "Nessuna modifica finché non confermi tu.", 16,
         surf["muted"])
    cards = [("Accanto a Windows", "Consigliato: scegli all'avvio",
              True), ("Cancella il disco", "Solo TushiOS sul disco",
              False), ("Manuale", "Per utenti esperti", False)]
    for i, (title, sub, rec) in enumerate(cards):
        y = 160 + i * 128
        rr(d, (348, y, 1216, y + 106), 18, rgb(surf["s1"]),
           rgb(C["cyan"]) if rec else rgb(surf["line"]), 3 if rec else 1)
        text(d, (380, y + 22), title, 21, surf["text"], True)
        text(d, (380, y + 58), sub, 15, surf["muted"])
        if rec:
            pill(d, 980, y + 34, "Consigliato", "info")
    # progresso gradiente firma
    rr(d, (348, 580, 1216, 598), 9, rgb(surf["s3"]))
    for j in range(430):
        t = j / 868
        col = tuple(int(a + (b - a) * t) for a, b in zip(
            rgb(C["cyan"])[:3], rgb(C["violet"])[:3])) + (255,)
        d.line([(348 + j, 580), (348 + j, 598)], fill=col)
    rr(d, (1040, 626, 1216, 678), 12, rgb(C["blue"]))
    text(d, (1128, 640), "Avanti", 17, "#FFFFFF", True, "ma")
    return img


def icons_cursors():
    img, d, surf = app_window(
        "Icone a tinta per app e cursori",
        "Prova leggibilità reale a 24px e 32px (asset versionati).")
    apps = ["recovery", "emergency", "gaming", "windows", "updater",
            "installer"]
    for i, name in enumerate(apps):
        x = 122 + i * 176
        paste(img, icon(name, 64), (x, 210))
        paste(img, icon(name, 32), (x + 16, 300))
        paste(img, icon(name, 24), (x + 20, 352))
        text(d, (x + 32, 392), name, 14, surf["text"], anchor="ma")
        text(d, (x + 32, 414), "64 · 32 · 24", 12, surf["muted"],
             anchor="ma")
    text(d, (122, 480), "Cursori TushiOS 24/32/48: contorno navy, "
         "accento ciano, fallback Breeze", 17, surf["text"], True)
    # freccia cursore ingrandita
    pts = [(160, 540), (160, 640), (196, 606), (216, 654),
           (240, 644), (220, 596), (262, 596)]
    d.polygon(pts, fill=rgb("#FFFFFF"), outline=rgb(C["navy"]), width=4)
    d.ellipse((188, 570, 204, 586), fill=rgb(C["cyan"]))
    text(d, (320, 580), "left_ptr · pointer · text · wait · progress · "
         "resize…", 16, surf["muted"])
    return img


def multimonitor():
    img = Image.new("RGBA", (W, H), rgb(S["dark"]["bg"]))
    d = ImageDraw.Draw(img)
    surf = S["dark"]
    for i, (x, w, label) in enumerate([(40, 760, "Principale"),
                                       (840, 400, "Secondario")]):
        rr(d, (x, 60, x + w, 520), 18, rgb(surf["s1"]),
           rgb(surf["line"]))
        text(d, (x + 24, 84), label, 20, surf["text"], True)
        if i == 0:
            # snap 1/2 + 1/4 + 1/4
            rr(d, (x + 24, 130, x + 380, 430), 12, rgb(surf["s2"]),
               rgb(C["cyan"]), 2)
            rr(d, (x + 396, 130, x + 736, 274), 12, rgb(surf["s2"]),
               rgb(surf["line"]))
            rr(d, (x + 396, 290, x + 736, 430), 12, rgb(surf["s2"]),
               rgb(surf["line"]))
            glass_panel(img, (x + 24, 452, x + 736, 500), True, 24)
            d = ImageDraw.Draw(img)
            text(d, (x + 380, 464), "Pannello completo · Start centrato",
                 14, surf["text"], anchor="ma")
        else:
            text(d, (x + 24, 130), "Niente pannello duplicato.\n"
                 "Le finestre tornano sul\nprincipale allo stacco.",
                 16, surf["muted"])
            text(d, (x + w - 24, 464), "19:26", 16, surf["text"],
                 anchor="ra")
    text(d, (640, 570), "Animazioni: Start/overview 180ms · finestre "
         "160ms · notifiche 220ms · Riduci = istantaneo", 16,
         surf["muted"], anchor="ma")
    text(d, (640, 606), "Snap: bordi/angoli + Meta+Alt+Q/W/A/S · "
         "Overview: Meta+Tab o angolo in alto a sinistra", 16,
         surf["muted"], anchor="ma")
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shots = {
        "01-desktop-scuro.png": desktop(True),
        "02-desktop-chiaro.png": desktop(False),
        "03-menu-start.png": start_menu(),
        "04-overview.png": overview(),
        "05-notifiche-impostazioni-rapide.png": notifications(),
        "06-lockscreen-login.png": lockscreen(),
        "07-welcome-centro-controllo.png": control_center(),
        "08-recovery.png": recovery(),
        "09-programmi-windows.png": windows_apps(),
        "10-gaming.png": gaming(),
        "11-emergenza.png": emergency(),
        "12-installer-calamares.png": calamares(),
        "13-icone-cursori.png": icons_cursors(),
        "14-multimonitor-animazioni.png": multimonitor(),
    }
    for name, img in shots.items():
        img.convert("RGB").save(OUT / name, optimize=True)
        print("render", name)
    # contact sheet 2 colonne
    thumbs = [img.resize((640, 360), Image.LANCZOS)
              for img in shots.values()]
    sheet = Image.new("RGB", (1280, 360 * ((len(thumbs) + 1) // 2)),
                      (13, 18, 38))
    for i, thumb in enumerate(thumbs):
        sheet.paste(thumb.convert("RGB"),
                    ((i % 2) * 640, (i // 2) * 360))
    sheet.save(OUT / "00-contact-sheet.png", optimize=True)
    print("render 00-contact-sheet.png")


if __name__ == "__main__":
    main()
