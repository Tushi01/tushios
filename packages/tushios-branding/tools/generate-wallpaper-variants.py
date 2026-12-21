#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Varianti wallpaper TushiOS (ISO13 I8) derivate dal bloom canonico:
  wallpaper-light.png  tema chiaro: bloom schiarito su fondo light
  wallpaper-lock.png   blocco schermo: bloom scurito (testo leggibile)
Deterministico da assets/wallpaper.png, colori da palette.json.
"""
import json
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
C = json.loads(open(os.path.join(
    HERE, "..", "branding", "palette.json"), encoding="utf-8").read())["colors"]


def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)],
                    dtype=np.float32) / 255.0


def main():
    base = Image.open(os.path.join(ASSETS, "wallpaper.png")).convert("RGB")
    arr = np.asarray(base).astype(np.float32) / 255.0
    # Chiaro: schiarisce verso light mantenendo i petali saturi a destra
    # (screen verso light, poi contrasto morbido): icone/testo scuri sopra.
    light = 1.0 - (1.0 - arr) * (1.0 - _rgb(C["light"]) * 0.82)
    light = np.clip((light - 0.5) * 1.06 + 0.5, 0, 1)
    Image.fromarray((light * 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "wallpaper-light.png"), optimize=True)
    print("wallpaper-light.png")
    # Lock: scurito e leggermente sfocato, velo navy: orologio e campo
    # password del greeter Plasma restano leggibili ovunque.
    lock = base.filter(ImageFilter.GaussianBlur(6))
    arr = np.asarray(lock).astype(np.float32) / 255.0
    lock = arr * 0.55 + _rgb(C["navyDeep"]) * 0.45
    Image.fromarray((np.clip(lock, 0, 1) * 255).astype(np.uint8)).save(
        os.path.join(ASSETS, "wallpaper-lock.png"), optimize=True)
    print("wallpaper-lock.png")


if __name__ == "__main__":
    main()
