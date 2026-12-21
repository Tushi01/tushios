#!/usr/bin/env python3
"""Screenshot superfici ISO13 su host (I9): rendering reali Qt offscreen
per le app, composizioni PIL per boot/lock/desktop dagli asset veri.

NON sono screenshot VM: provano layout/palette/icone, non il boot.
Il gate visivo completo resta in VM (checklist in
docs/screenshots/iso13/README.md).

Uso (serve PyQt6):  QT_QPA_PLATFORM=offscreen python3 \
    packages/tushios-branding/tools/screenshot-iso13.py
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
OUT = REPO / "docs" / "screenshots" / "iso13"
ASSETS = ROOT / "assets"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def grab_app(run_gui, filename, size=(1280, 800), **kwargs):
    """Esegue run_gui con exec() sostituita da grab+uscita."""
    from PyQt6.QtWidgets import QApplication

    def fake_exec(self):
        self.processEvents()
        for widget in self.topLevelWidgets():
            if widget.isVisible():
                widget.resize(*size)
                self.processEvents()
                widget.grab().save(str(OUT / filename))
                print("screenshot", filename)
                return 0
        print("NESSUNA finestra per", filename, file=sys.stderr)
        return 1

    QApplication.exec = fake_exec
    return run_gui(**kwargs)


def qt_screenshots():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    gaming = load_module(
        "tushios_gaming", REPO / "packages/tushios-gaming/tushios-gaming.py")
    welcome = load_module(
        "tushios_welcome",
        REPO / "packages/tushios-welcome/tushios-welcome.py")
    for theme in ("light", "dark"):
        os.environ["TUSHIOS_UI_THEME"] = theme
        grab_app(gaming.run_gui, f"iso13-gaming-{theme}-1280x800.png")
        # QApplication singleton: riusa la stessa istanza tra le app.
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            for widget in app.topLevelWidgets():
                widget.close()
        grab_app(welcome.run_gui, f"iso13-welcome-{theme}-1280x800.png",
                 autostart=False)
        app = QApplication.instance()
        if app is not None:
            for widget in app.topLevelWidgets():
                widget.close()


def pil_screenshots():
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=False):
        name = "Inter-Bold.otf" if bold else "Inter-Regular.otf"
        for base in ("/usr/share/fonts/opentype/inter",
                     "/usr/share/fonts/truetype/dejavu"):
            path = Path(base) / name
            if path.exists():
                return ImageFont.truetype(str(path), size)
            path = Path(base) / ("DejaVuSans-Bold.ttf" if bold
                                 else "DejaVuSans.ttf")
            if path.exists():
                return ImageFont.truetype(str(path), size)
        return ImageFont.load_default()

    def center(draw, y, text, fnt, fill, width=1280):
        box = draw.textbbox((0, 0), text, font=fnt)
        draw.text(((width - (box[2] - box[0])) / 2, y), text,
                  font=fnt, fill=fill)

    logo = Image.open(ASSETS / "tushios.png").convert("RGBA")

    # Icone famiglia 128 + 32px su navy.
    names = ["tushios", "tushios-recovery", "tushios-emergency",
             "tushios-gaming", "tushios-windows", "tushios-updater",
             "tushios-installer"]
    sheet = Image.new("RGB", (1280, 360), (11, 21, 51))
    draw = ImageDraw.Draw(sheet)
    center(draw, 18, "Icone famiglia TushiOS (128px e 32px)",
           font(26, True), (248, 250, 252))
    for i, name in enumerate(names):
        x = 55 + i * 172
        big = Image.open(ASSETS / "icons" / f"{name}-128.png") \
            .convert("RGBA")
        sheet.paste(big, (x, 80), big)
        small = Image.open(ASSETS / "icons" / f"{name}-32.png") \
            .convert("RGBA")
        sheet.paste(small, (x + 48, 240), small)
        label = name.replace("tushios-", "").replace("tushios", "logo")
        box = draw.textbbox((0, 0), label, font=font(18))
        draw.text((x + (128 - (box[2] - box[0])) / 2, 300), label,
                  font=font(18), fill=(168, 179, 199))
    sheet.save(OUT / "iso13-icone-famiglia-1280x360.png")
    print("screenshot icone")

    # GRUB installato: background vero + layout theme.txt (rendering host).
    bg = Image.open(ROOT / "grub" / "background.png").convert("RGB") \
        .resize((1280, 720))
    draw = ImageDraw.Draw(bg, "RGBA")
    center(draw, 78, "TushiOS", font(44, True), (248, 250, 252))
    center(draw, 140, "Scegli come avviare il computer", font(20),
           (168, 179, 199))
    entries = ["TushiOS", "Opzioni avanzate per TushiOS",
               "TushiOS: avvio di soccorso", "Windows Boot Manager",
               "Istantanee (snapshot)"]
    x0, y0, w = 345, 230, 590
    draw.rounded_rectangle([x0, y0, x0 + w, y0 + 308], 18,
                           fill=(11, 21, 51, 205))
    for i, entry in enumerate(entries):
        y = y0 + 14 + i * 46
        if i == 0:
            draw.rounded_rectangle([x0 + 14, y, x0 + w - 14, y + 38], 10,
                                   fill=(37, 99, 235, 255))
        draw.text((x0 + 32, y + 7), entry, font=font(20, i == 0),
                  fill=(255, 255, 255) if i == 0 else (244, 247, 255))
    draw.rounded_rectangle([x0, y0 + 328, x0 + w, y0 + 352], 12,
                           fill=(11, 21, 51, 220))
    draw.rounded_rectangle([x0, y0 + 328, x0 + w * 3 // 5, y0 + 352], 12,
                           fill=(34, 211, 238, 255))
    center(draw, 674, "Usa le frecce per scegliere, Invio per avviare",
           font(17), (168, 179, 199))
    bg.save(OUT / "iso13-grub-installato-host-1280x720.png")
    print("screenshot grub")

    # Ksplash: navy, logo, wordmark, barra gradiente.
    img = Image.new("RGB", (1280, 720), (7, 11, 30))
    img.paste(logo.resize((168, 168)), (556, 216),
              logo.resize((168, 168)))
    draw = ImageDraw.Draw(img)
    center(draw, 410, "TushiOS", font(40, True), (248, 250, 252))
    draw.rounded_rectangle([500, 478, 780, 484], 3, fill=(30, 64, 175))
    for i, color in enumerate([(34, 211, 238), (37, 99, 235),
                               (124, 58, 237)]):
        draw.rounded_rectangle([500 + i * 62, 478, 562 + i * 62, 484], 3,
                               fill=color)
    img.save(OUT / "iso13-ksplash-host-1280x720.png")
    print("screenshot ksplash")

    # Lockscreen: wallpaper lock vero + orologio/avatar/campo password.
    img = Image.open(ASSETS / "wallpaper-lock.png").convert("RGB") \
        .resize((1280, 720))
    draw = ImageDraw.Draw(img, "RGBA")
    center(draw, 120, "21:47", font(72, True), (248, 250, 252))
    center(draw, 210, "domenica 20 dicembre", font(24), (168, 179, 199))
    img.paste(logo.resize((96, 96)), (592, 320), logo.resize((96, 96)))
    draw.rounded_rectangle([440, 450, 840, 506], 28,
                           fill=(11, 21, 51, 200),
                           outline=(34, 211, 238, 255), width=2)
    center(draw, 466, "••••••••", font(24), (248, 250, 252))
    img.save(OUT / "iso13-lockscreen-host-1280x720.png")
    print("screenshot lockscreen")

    # Desktop chiaro/scuro: wallpaper + pannello + icone famiglia.
    for theme, wallpaper, panel in [
            ("light", "wallpaper-light.png", (244, 247, 255, 235)),
            ("dark", "wallpaper.png", (11, 21, 51, 235))]:
        img = Image.open(ASSETS / wallpaper).convert("RGB") \
            .resize((1280, 720))
        draw = ImageDraw.Draw(img, "RGBA")
        draw.rounded_rectangle([340, 656, 940, 712], 20, fill=panel)
        for i, name in enumerate(names[:6]):
            icon = Image.open(ASSETS / "icons" / f"{name}-48.png") \
                .convert("RGBA")
            img.paste(icon, (372 + i * 92, 660), icon)
        center(draw, 24, f"Desktop TushiOS {'chiaro' if theme == 'light' else 'scuro'}",
               font(22, True),
               (17, 24, 39) if theme == "light" else (248, 250, 252))
        img.save(OUT / f"iso13-desktop-{theme}-host-1280x720.png")
        print("screenshot desktop", theme)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pil_screenshots()
    try:
        qt_screenshots()
    except ImportError as exc:
        print(f"PyQt6 assente ({exc}): screenshot app saltati",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
