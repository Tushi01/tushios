#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design system TushiOS: palette.json e' la sorgente unica (ISO13 I1).

Genera (file versionati, da rigenerare e committare insieme):
  branding/palette.css          variabili CSS
  ui/tushios_tokens.py          costanti Python per tushios_ui/app
  kde/TushiOSLight.colors       schema colore KDE chiaro
  kde/TushiOSDark.colors        schema colore KDE scuro
  kde/TushiOS.colorscheme       schema Konsole (navy, entrambe le modalita')

Uso:
  python3 tools/generate-design-system.py           # rigenera
  python3 tools/generate-design-system.py --check   # verifica: generati
      aggiornati + nessun hex fuori palette nei file UI elencati
      (commenti esclusi; tinte derivate registrate in palette.json).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent.parent
PALETTE = ROOT / "branding" / "palette.json"

# File UI in cui un hex fuori palette e' un difetto di coerenza (I1/I9).
UI_FILES = [
    "packages/tushios-branding/ui/tushios_ui.py",
    "packages/tushios-branding/sddm/Main.qml",
    "packages/tushios-gaming/tushios-gaming.py",
    "packages/tushios-welcome/tushios-welcome.py",
    "packages/tushios-calamares-config/files/etc/calamares/branding/"
    "tushios/stylesheet.qss",
    "iso/grub/themes/tushios/theme.txt",
]


def load() -> dict:
    return json.loads(PALETTE.read_text(encoding="utf-8"))


def kebab(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def rgb(hexcolor: str) -> str:
    h = hexcolor.lstrip("#")
    if len(h) == 8:  # AARRGGBB (glass): KDE vuole r,g,b
        h = h[2:]
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def gen_css(p: dict) -> str:
    lines = ["/* TushiOS palette — GENERATO da palette.json con",
             "   tools/generate-design-system.py: non modificare a mano. */",
             ":root {"]
    for name, value in p["colors"].items():
        if len(value) == 9:  # alpha: CSS vuole #RRGGBBAA
            value = "#" + value[3:] + value[1:3]
        lines.append(f"  --tushios-{kebab(name)}: {value.lower()};")
    stops = ", ".join(f"{s['color'].lower()} {int(s['offset'] * 100)}%"
                      for s in p["gradient"]["stops"])
    lines += [
        f"  --tushios-gradient: linear-gradient("
        f"{p['gradient']['angleDeg']}deg, {stops});",
        f"  --tushios-font: \"{p['typography']['fontFamily']}\", "
        f"\"{p['typography']['fallback']}\", sans-serif;",
        f"  --tushios-radius-card: {p['shape']['radiusCardPx']}px;",
        f"  --tushios-radius-control: {p['shape']['radiusControlPx']}px;",
        "}", ""]
    return "\n".join(lines)


def gen_tokens(p: dict) -> str:
    lines = ['"""Token TushiOS — GENERATO da palette.json con',
             'tools/generate-design-system.py: non modificare a mano."""', ""]
    for name, value in p["colors"].items():
        lines.append(f'{snake(name)} = "{value.upper()}"')
    lines += ["",
              f"FONT_FAMILY = {p['typography']['fontFamily']!r}",
              f"FONT_FALLBACK = {p['typography']['fallback']!r}",
              f"RADIUS_CARD = {p['shape']['radiusCardPx']}",
              f"RADIUS_CONTROL = {p['shape']['radiusControlPx']}",
              f"RADIUS_PILL = {p['shape']['radiusPillPx']}",
              "",
              "COLORS = {"]
    for name, value in p["colors"].items():
        lines.append(f'    "{name}": "{value.upper()}",')
    lines += ["}", ""]
    return "\n".join(lines)


def _section(title: str, pairs: list) -> str:
    return f"[{title}]\n" + "\n".join(f"{k}={v}" for k, v in pairs) + "\n"


def gen_kde_scheme(p: dict, dark: bool) -> str:
    c = p["colors"]
    name = "TushiOS Dark" if dark else "TushiOS Light"
    scheme = "TushiOSDark" if dark else "TushiOSLight"
    if dark:
        win, view, view_alt = c["navy"], c["ink"], c["surfaceDark"]
        btn, btn_alt = c["surfaceDark"], c["navy"]
        fg, fg_inactive = c["textLight"], c["textMutedOnDark"]
        header, header_fg = c["navyDeep"], c["textLight"]
        tooltip, tooltip_fg = c["surfaceDark"], c["textLight"]
        link, neg, pos, neu = (c["cyanPale"], c["errorOnDark"],
                               c["successOnDark"], c["warningOnDark"])
        comp, comp_fg = c["navyDeep"], c["textLight"]
        wm_active, wm_inactive = c["navy"], c["navyDeep"]
        wm_fg, wm_fg_inactive = c["textLight"], c["textMutedOnDark"]
    else:
        win, view, view_alt = c["light"], c["white"], c["light"]
        btn, btn_alt = c["white"], c["light"]
        fg, fg_inactive = c["textDark"], c["textMutedOnLight"]
        header, header_fg = c["light"], c["navy"]
        tooltip, tooltip_fg = c["navy"], c["textLight"]
        link, neg, pos, neu = (c["blueDarkText"], c["error"],
                               c["success"], c["warningText"])
        comp, comp_fg = c["navy"], c["textLight"]
        wm_active = wm_inactive = c["light"]
        wm_fg, wm_fg_inactive = c["textDark"], c["textMutedOnLight"]

    def colors(bg, bg_alt, foreground):
        return [
            ("BackgroundAlternate", rgb(bg_alt)),
            ("BackgroundNormal", rgb(bg)),
            ("DecorationFocus", rgb(c["cyan"] if dark else c["blue"])),
            ("DecorationHover", rgb(c["sky"])),
            ("ForegroundActive", rgb(c["cyan"] if dark else c["blue"])),
            ("ForegroundInactive", rgb(fg_inactive)),
            ("ForegroundLink", rgb(link)),
            ("ForegroundNegative", rgb(neg)),
            ("ForegroundNeutral", rgb(neu)),
            ("ForegroundNormal", rgb(foreground)),
            ("ForegroundPositive", rgb(pos)),
            ("ForegroundVisited", rgb(c["violetDarkText"] if not dark
                                       else c["purple"])),
        ]

    out = ["# TushiOS — GENERATO da palette.json con",
           "# tools/generate-design-system.py: non modificare a mano.", ""]
    out.append(_section("General", [
        ("AccentColor", rgb(c["blue"])),
        ("ColorScheme", scheme),
        ("Name", name),
        ("shadeSortColumn", "true"),
    ]))
    out.append(_section("ColorEffects:Disabled", [
        ("Color", rgb(c["slateMuted"])), ("ColorAmount", "0"),
        ("ColorEffect", "0"), ("ContrastAmount", "0.65"),
        ("ContrastEffect", "1"), ("IntensityAmount", "0.1"),
        ("IntensityEffect", "2"),
    ]))
    out.append(_section("ColorEffects:Inactive", [
        ("ChangeSelectionColor", "true"),
        ("Color", rgb(c["navy"] if dark else c["light"])),
        ("ColorAmount", "0.025"), ("ColorEffect", "2"),
        ("ContrastAmount", "0.1"), ("ContrastEffect", "2"),
        ("Enable", "false"), ("IntensityAmount", "0"),
        ("IntensityEffect", "0"),
    ]))
    out.append(_section("Colors:Button", colors(btn, btn_alt, fg)))
    out.append(_section("Colors:Complementary",
                        colors(comp, comp, comp_fg)))
    out.append(_section("Colors:Header", colors(header, header, header_fg)))
    out.append(_section("Colors:Header][Inactive",
                        colors(header, header, fg_inactive)))
    sel = colors(c["blue"], c["blueDeep"], c["white"])
    sel = [(k, rgb(c["white"]) if k.startswith("Foreground") else v)
           for k, v in sel]
    out.append(_section("Colors:Selection", sel))
    out.append(_section("Colors:Tooltip",
                        colors(tooltip, tooltip, tooltip_fg)))
    out.append(_section("Colors:View", colors(view, view_alt, fg)))
    out.append(_section("Colors:Window", colors(win, win, fg)))
    out.append(_section("WM", [
        ("activeBackground", rgb(wm_active)),
        ("activeBlend", rgb(wm_fg)),
        ("activeForeground", rgb(wm_fg)),
        ("inactiveBackground", rgb(wm_inactive)),
        ("inactiveBlend", rgb(wm_fg_inactive)),
        ("inactiveForeground", rgb(wm_fg_inactive)),
    ]))
    return "\n".join(out)


def gen_konsole(p: dict) -> str:
    c = p["colors"]
    ansi = [c["ink"], c["errorBright"], c["successBright"],
            c["warningOnDark"], c["sky"], c["purple"], c["cyan"],
            c["textLight"]]
    intense = [c["textMutedOnLight"], c["errorOnDark"], c["successOnDark"],
               c["warning"], c["cyanPale"], c["violet"], c["cyanPale"],
               c["white"]]
    out = ["# TushiOS Konsole — GENERATO da palette.json con",
           "# tools/generate-design-system.py: non modificare a mano.", ""]
    out.append(_section("Background", [("Color", rgb(c["navy"]))]))
    out.append(_section("BackgroundIntense",
                        [("Color", rgb(c["navyDeep"]))]))
    out.append(_section("BackgroundFaint",
                        [("Color", rgb(c["surfaceDark"]))]))
    out.append(_section("Foreground", [("Color", rgb(c["textLight"]))]))
    out.append(_section("ForegroundIntense", [("Color", rgb(c["white"]))]))
    out.append(_section("ForegroundFaint",
                        [("Color", rgb(c["textMutedOnDark"]))]))
    for i, value in enumerate(ansi):
        out.append(_section(f"Color{i}", [("Color", rgb(value))]))
    for i, value in enumerate(intense):
        out.append(_section(f"Color{i}Intense", [("Color", rgb(value))]))
    for i, value in enumerate(ansi):
        out.append(_section(f"Color{i}Faint", [("Color", rgb(value))]))
    out.append(_section("General", [
        ("Anchor", "0.5,0.5"), ("Blur", "false"),
        ("ColorRandomization", "false"), ("Description", "TushiOS"),
        ("FillStyle", "Tile"), ("Opacity", "1"),
        ("Wallpaper", ""), ("WallpaperFlipType", "NoFlip"),
        ("WallpaperOpacity", "1"),
    ]))
    return "\n".join(out)


def outputs(p: dict) -> dict:
    return {
        ROOT / "branding" / "palette.css": gen_css(p),
        ROOT / "ui" / "tushios_tokens.py": gen_tokens(p),
        ROOT / "kde" / "TushiOSLight.colors": gen_kde_scheme(p, False),
        ROOT / "kde" / "TushiOSDark.colors": gen_kde_scheme(p, True),
        ROOT / "kde" / "TushiOS.colorscheme": gen_konsole(p),
    }


def allowed_hex(p: dict) -> set:
    allowed = {v.upper() for v in p["colors"].values()}
    allowed |= {t.upper() for t in p["derivedTints"]["tints"]}
    allowed |= {s["color"].upper() for s in p["gradient"]["stops"]}
    return allowed


def check_ui_hex(p: dict) -> list:
    """Hex fuori palette nei file UI (righe di solo commento escluse)."""
    allowed = allowed_hex(p)
    problems = []
    for rel in UI_FILES:
        path = REPO / rel
        if not path.exists():
            continue
        for n, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace")
                .splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith(("#", "//", "/*", "*")):
                continue
            for hexv in re.findall(r"#[0-9A-Fa-f]{6}\b", line):
                if hexv.upper() not in allowed:
                    problems.append(f"{rel}:{n}: {hexv} fuori palette")
    return problems


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    p = load()
    outs = outputs(p)
    if "--check" in argv:
        problems = []
        for path, content in outs.items():
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                problems.append(f"{path.relative_to(REPO)}: da rigenerare")
        problems += check_ui_hex(p)
        for problem in problems:
            print("FAIL", problem)
        print(f"design-system check: {len(problems)} problemi")
        return 1 if problems else 0
    for path, content in outs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print("generato", path.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
