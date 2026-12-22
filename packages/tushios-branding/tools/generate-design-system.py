#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Design system TushiOS: palette.json e' la sorgente unica (ISO13 I1).

Genera (file versionati, da rigenerare e committare insieme):
  branding/palette.css          variabili CSS
  ui/tushios_tokens.py          costanti Python per tushios_ui/app
  kde/TushiOSLight.colors       schema colore KDE chiaro
  kde/TushiOSDark.colors        schema colore KDE scuro
  kde/TushiOS.colorscheme       schema Konsole (navy, entrambe le modalita')
  kde/desktoptheme/*/widgets/*.svg  vetro pannello/Start/notifiche
  ../tushios-calamares-config/.../stylesheet.qss  installer coerente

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
    "packages/tushios-recovery/tushios-recovery.py",
    "packages/tushios-emergency/tushios-emergency.py",
    "packages/tushios-windows-apps/tushios-windows.py",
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
    ]
    for mode in ("light", "dark"):
        for name, value in p["surface"][mode].items():
            lines.append(f"  --tushios-surface-{mode}-{kebab(name)}: "
                         f"{value.lower()};")
        for name, value in p["semantic"][mode].items():
            lines.append(f"  --tushios-{mode}-{kebab(name)}: "
                         f"{value.lower()};")
    for name, value in p["radius"].items():
        lines.append(f"  --tushios-radius-{kebab(name)}: {value}px;")
    for i, value in enumerate(p["spacing"]["grid"]):
        lines.append(f"  --tushios-space-{i + 1}: {value}px;")
    lines += [
        f"  --tushios-card-padding: {p['spacing']['cardPadding']}px;",
        f"  --tushios-card-gap: {p['spacing']['cardGap']}px;",
        f"  --tushios-window-margin: {p['spacing']['windowMargin']}px;",
        f"  --tushios-shadow-card: {p['elevation']['card']};",
        f"  --tushios-shadow-window: {p['elevation']['window']};",
        f"  --tushios-shadow-panel: {p['elevation']['panel']};",
        f"  --tushios-motion-fast: {p['motion']['fastMs']}ms;",
        f"  --tushios-motion-base: {p['motion']['baseMs']}ms;",
        f"  --tushios-motion-slow: {p['motion']['slowMs']}ms;",
        f"  --tushios-motion-easing: {p['motion']['easing']};",
        f"  --tushios-focus: {p['focus']['widthPx']}px solid "
        f"{p['focus']['color'].lower()};",
        f"  --tushios-focus-offset: {p['focus']['offsetPx']}px;",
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
    for const, key in (("SURFACE", "surface"), ("SEMANTIC", "semantic"),
                       ("SPACING", "spacing"), ("RADIUS", "radius"),
                       ("ELEVATION", "elevation"), ("GLASS", "glass"),
                       ("MOTION", "motion"), ("FOCUS", "focus"),
                       ("TYPE_SCALE", None), ("ICON_TINTS", "iconTints"),
                       ("CURSOR", "cursor")):
        value = (p["typography"]["scale"] if key is None else
                 {k: v for k, v in p[key].items() if k != "comment"})
        lines.append(f"{const} = {value!r}")
    lines.append("")
    return "\n".join(lines)


def _section(title: str, pairs: list) -> str:
    return f"[{title}]\n" + "\n".join(f"{k}={v}" for k, v in pairs) + "\n"


def gen_kde_scheme(p: dict, dark: bool) -> str:
    c = p["colors"]
    name = "TushiOS Dark" if dark else "TushiOS Light"
    scheme = "TushiOSDark" if dark else "TushiOSLight"
    if dark:
        surf = p["surface"]["dark"]
        win, view, view_alt = surf["bg"], surf["s1"], surf["s2"]
        btn, btn_alt = surf["s2"], surf["s1"]
        fg, fg_inactive = c["textLight"], c["textMutedOnDark"]
        header, header_fg = surf["s1"], c["textLight"]
        tooltip, tooltip_fg = surf["s3"], c["textLight"]
        link, neg, pos, neu = (c["cyanPale"], c["errorOnDark"],
                               c["successOnDark"], c["warningOnDark"])
        comp, comp_fg = c["navyDeep"], c["textLight"]
        wm_active, wm_inactive = surf["s1"], surf["bg"]
        wm_fg, wm_fg_inactive = c["textLight"], c["textMutedOnDark"]
    else:
        surf = p["surface"]["light"]
        win, view, view_alt = surf["bg"], surf["s1"], surf["s2"]
        btn, btn_alt = surf["s1"], surf["s2"]
        fg, fg_inactive = c["textDark"], c["textMutedOnLight"]
        header, header_fg = surf["s2"], c["navy"]
        tooltip, tooltip_fg = c["navy"], c["textLight"]
        link, neg, pos, neu = (c["blueDarkText"], c["error"],
                               c["success"], c["warningText"])
        comp, comp_fg = c["navy"], c["textLight"]
        wm_active = wm_inactive = surf["s2"]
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



# --- Desktoptheme vetro (revamp): frame SVG Plasma dai token surface ---
# FrameSvg Plasma: 9 elementi (center/bordi/angoli) + hint-*-margin
# (rettangoli invisibili la cui dimensione e' il margine di contenuto).
# Un solo livello di blur per volta lo decide KWin (budget in kwinrc);
# qui solo tinta+bordo luminoso: il vetro regge anche opaco (fallback
# renderer software, blur off) perche' la tinta e' quasi opaca.

def _frame(prefix, x, y, w, h, fill, opacity, stroke, radius):
    """Un frame 9-patch con angoli arrotondati (bordo r su tutti i lati)."""
    r = radius
    parts = [f'<g id="{prefix}">']
    # center + bordi rettilinei
    parts.append(f'<rect id="{prefix}-center" x="{x + r}" y="{y + r}" '
                 f'width="{w - 2 * r}" height="{h - 2 * r}" fill="{fill}" '
                 f'fill-opacity="{opacity}"/>')
    for name, rx, ry, rw, rh in (
            ("top", x + r, y, w - 2 * r, r),
            ("bottom", x + r, y + h - r, w - 2 * r, r),
            ("left", x, y + r, r, h - 2 * r),
            ("right", x + w - r, y + r, r, h - 2 * r)):
        parts.append(f'<rect id="{prefix}-{name}" x="{rx}" y="{ry}" '
                     f'width="{rw}" height="{rh}" fill="{fill}" '
                     f'fill-opacity="{opacity}"/>')
    # angoli: quarto di cerchio (path) con bordo luminoso 1px
    for name, cx, cy, dx, dy in (
            ("topleft", x + r, y + r, -1, -1),
            ("topright", x + w - r, y + r, 1, -1),
            ("bottomleft", x + r, y + h - r, -1, 1),
            ("bottomright", x + w - r, y + h - r, 1, 1)):
        x0, y0 = cx + dx * r, cy
        x1, y1 = cx, cy + dy * r
        parts.append(
            f'<path id="{prefix}-{name}" d="M {x0} {y0} '
            f'A {r} {r} 0 0 {1 if dx * dy > 0 else 0} {x1} {y1} '
            f'L {cx} {cy} Z" fill="{fill}" fill-opacity="{opacity}"/>')
    parts.append(f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" '
                 f'height="{h - 1}" rx="{r}" fill="none" '
                 f'stroke="{stroke}" stroke-opacity="0.55"/>')
    parts.append("</g>")
    return parts


def _hints(margin):
    return [f'<rect id="hint-{side}-margin" x="0" y="0" '
            f'width="{margin if side in ("left", "right") else 1}" '
            f'height="{margin if side in ("top", "bottom") else 1}" '
            f'fill="none"/>'
            for side in ("top", "bottom", "left", "right")]


def gen_plasma_svg(p: dict, dark: bool, kind: str) -> str:
    surf = p["surface"]["dark" if dark else "light"]
    opacity = p["glass"]["darkOpacity" if dark else "lightOpacity"]
    fill, line = surf["s1"], surf["line"]
    radius = {"panel-background": p["radius"]["panel"],
              "background": p["radius"]["card"],
              "tooltip": p["radius"]["control"]}.get(kind, 12)
    w = h = 96
    body = []
    if kind in ("panel-background", "background", "tooltip"):
        body += _frame("", 0, 0, w, h, fill, opacity, line, radius)
        # Plasma cerca anche gli id senza prefisso: _frame("") li emette
        # come "-center" ecc.; rinomina nel formato atteso.
        body = [b.replace('id="-', 'id="').replace('<g id="">', "<g>")
                for b in body]
        body += _hints(10 if kind != "tooltip" else 6)
    elif kind == "button":
        states = [("normal", surf["s2"], opacity),
                  ("hover", surf["s3"], opacity),
                  ("pressed", surf["s3"], 1),
                  ("focus", surf["s2"], opacity)]
        for i, (name, f_, o_) in enumerate(states):
            body += _frame(name, i * w, 0, w, h, f_, o_,
                           p["focus"]["color"] if name == "focus" else line,
                           p["radius"]["control"])
        w *= len(states)
        body += _hints(6)
    elif kind == "viewitem":
        states = [("normal", fill, 0), ("hover", surf["s2"], opacity),
                  ("selected", p["colors"]["blue"], 1)]
        for i, (name, f_, o_) in enumerate(states):
            body += _frame(name, i * w, 0, w, h, f_, o_, line,
                           p["radius"]["control"])
        w *= len(states)
        body += _hints(4)
    elif kind == "tasks":
        # Indicatore app attiva = gradiente firma (sottile, in basso):
        # focus ha bordo ciano, normal quasi trasparente sul pannello.
        states = [("normal", fill, 0), ("hover", surf["s2"], opacity),
                  ("focus", surf["s3"], opacity),
                  ("minimized", fill, 0), ("attention", surf["s3"], opacity)]
        for i, (name, f_, o_) in enumerate(states):
            stroke = (p["focus"]["color"] if name in ("focus", "attention")
                      else line)
            body += _frame(name, i * w, 0, w, h, f_, o_, stroke,
                           p["radius"]["control"])
            if name == "focus":
                body.append(
                    f'<rect x="{i * w + 18}" y="{h - 7}" width="{w - 36}" '
                    f'height="3" rx="1.5" fill="url(#tushios-signature)"/>')
        w *= len(states)
        body += _hints(4)
    stops = "".join(
        f'<stop offset="{st["offset"]}" stop-color="{st["color"]}"/>'
        for st in p["gradient"]["stops"])
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<!-- TushiOS desktoptheme vetro — GENERATO da palette.json "
            "con tools/generate-design-system.py: non modificare. -->\n"
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
            f'height="{h}" viewBox="0 0 {w} {h}">\n'
            f'<defs><linearGradient id="tushios-signature" x1="0" y1="0" '
            f'x2="1" y2="0">{stops}</linearGradient></defs>\n'
            + "\n".join(body) + "\n</svg>\n")


def gen_calamares_qss(p: dict) -> str:
    """Installer coerente col desktop: perla, card 18, sidebar navy
    calma, primario/progresso gradiente firma, focus ciano 2px."""
    li, da, c = p["surface"]["light"], p["surface"]["dark"], p["colors"]
    sem = p["semantic"]["light"]
    r_card, r_ctl = p["radius"]["card"], p["radius"]["control"]
    grad = (f"qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 {c['cyan']}, stop:0.45 {c['blue']}, "
            f"stop:1 {c['violet']})")
    grad_primary = (f"qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                    f"stop:0 {c['blue']}, stop:1 {c['violet']})")
    return f"""/* TushiOS Calamares — GENERATO da palette.json con
   packages/tushios-branding/tools/generate-design-system.py.
   Non modificare a mano: cambia i token. Revamp vetro calmo:
   sidebar navy, contenuto perla a card, gradiente solo su
   azione primaria/progresso/selezione, focus ciano. */
QWidget {{ background-color: {li['bg']}; color: {li['text']};
    font-family: "Inter", "Noto Sans", sans-serif; font-size: 14px; }}
QLabel {{ background-color: transparent; }}
#sidebarApp {{ background-color: {da['bg']}; color: {da['muted']}; }}
#sidebarApp QLabel {{ background-color: transparent; color: {da['muted']}; }}
#sidebarApp QListView {{ background-color: transparent; border: none;
    outline: none; }}
#sidebarApp QListView::item {{ background-color: transparent;
    color: {da['muted']}; border-radius: {r_ctl}px; padding: 8px 12px; }}
#sidebarApp QListView::item:selected {{ background-color: {da['s2']};
    color: {da['text']}; font-weight: bold;
    border-left: 3px solid {c['cyan']}; }}
QPushButton {{ background-color: {li['s1']}; color: {li['text']};
    border: 1px solid {li['line']}; border-radius: {r_ctl}px;
    padding: 8px 18px; font-weight: 600; }}
QPushButton:hover {{ background-color: {li['s2']};
    border-color: {c['blue']}; }}
QPushButton:pressed {{ background-color: {li['s3']}; }}
QPushButton:focus {{ border: 2px solid {p['focus']['color']};
    padding: 7px 17px; }}
QPushButton:disabled {{ background-color: {li['s2']};
    color: {li['muted']}; }}
QPushButton:default {{ background-color: {grad_primary};
    color: {c['white']}; border: none; font-weight: bold; }}
QPushButton:default:hover {{ background-color: {grad};
    color: {c['white']}; }}
QPushButton:default:pressed {{ background-color: {c['violetPressed']}; }}
QPushButton:default:disabled {{ background-color: {li['s3']};
    color: {li['muted']}; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit,
QPlainTextEdit {{ background-color: {li['s1']}; color: {li['text']};
    border: 1px solid {li['line']}; border-radius: {r_ctl}px;
    padding: 6px 10px; selection-background-color: {c['blue']};
    selection-color: {c['white']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid {p['focus']['color']}; padding: 5px 9px; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background-color: {li['s1']};
    color: {li['text']}; selection-background-color: {c['blue']};
    selection-color: {c['white']}; border: 1px solid {li['line']};
    border-radius: {r_ctl}px; outline: none; }}
QListView, QTreeView, QTableView {{ background-color: {li['s1']};
    color: {li['text']}; border: 1px solid {li['line']};
    border-radius: {r_card}px; outline: none;
    selection-background-color: {c['blue']};
    selection-color: {c['white']}; }}
QListView::item {{ padding: 8px 12px; border-radius: {r_ctl}px; }}
QListView::item:selected, QTreeView::item:selected,
QTableView::item:selected {{ background-color: {c['blue']};
    color: {c['white']}; }}
QHeaderView::section {{ background-color: {li['s2']}; color: {li['text']};
    border: none; border-bottom: 1px solid {li['line']};
    padding: 6px 8px; font-weight: bold; }}
QProgressBar {{ background-color: {li['s3']}; border: none;
    border-radius: 9px; text-align: center; color: {li['text']};
    min-height: 18px; }}
QProgressBar::chunk {{ background-color: {grad}; border-radius: 9px; }}
QGroupBox {{ background-color: {li['s1']}; border: 1px solid {li['line']};
    border-radius: {r_card}px; margin-top: 12px; padding: 14px;
    font-weight: bold; color: {li['text']}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px;
    padding: 0 4px; }}
QCheckBox, QRadioButton {{ background-color: transparent; spacing: 8px;
    color: {li['text']}; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 18px;
    height: 18px; border: 2px solid {li['line']}; border-radius: 5px;
    background: {li['s1']}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {c['blue']}; border-color: {c['blue']}; }}
QCheckBox:focus::indicator {{ border-color: {p['focus']['color']}; }}
QTabWidget::pane {{ border: 1px solid {li['line']};
    border-radius: {r_card}px; background-color: {li['s1']}; }}
QTabBar::tab {{ background-color: {li['s2']}; color: {li['text']};
    border: 1px solid {li['line']}; border-bottom: none;
    border-top-left-radius: {r_ctl}px; border-top-right-radius: {r_ctl}px;
    padding: 6px 14px; }}
QTabBar::tab:selected {{ background-color: {c['blue']};
    color: {c['white']}; font-weight: bold; }}
QScrollBar:vertical {{ background-color: transparent; width: 10px;
    margin: 2px; }}
QScrollBar::handle:vertical {{ background-color: {li['line']};
    border-radius: 5px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background-color: {c['blue']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0; }}
QToolTip {{ background-color: {da['s2']}; color: {da['text']};
    border: 1px solid {c['cyan']}; border-radius: 8px;
    padding: 6px 8px; }}
/* Stati semantici (errori/avvisi moduli): mai rosa stock. */
QLabel[styleClass="error"] {{ color: {sem['error']};
    background-color: {sem['errorBg']}; border-radius: {r_ctl}px;
    padding: 8px 12px; }}
QLabel[styleClass="warning"] {{ color: {sem['warn']};
    background-color: {sem['warnBg']}; border-radius: {r_ctl}px;
    padding: 8px 12px; }}
"""


def outputs(p: dict) -> dict:
    return {
        ROOT / "branding" / "palette.css": gen_css(p),
        ROOT / "ui" / "tushios_tokens.py": gen_tokens(p),
        ROOT / "kde" / "TushiOSLight.colors": gen_kde_scheme(p, False),
        ROOT / "kde" / "TushiOSDark.colors": gen_kde_scheme(p, True),
        ROOT / "kde" / "TushiOS.colorscheme": gen_konsole(p),
        REPO / "packages" / "tushios-calamares-config" / "files" / "etc"
        / "calamares" / "branding" / "tushios" / "stylesheet.qss":
            gen_calamares_qss(p),
        **{ROOT / "kde" / "desktoptheme" / theme / "widgets"
           / f"{kind}.svg": gen_plasma_svg(p, dark, kind)
           for theme, dark in (("tushios", False), ("tushios-dark", True))
           for kind in ("panel-background", "background", "tooltip",
                        "button", "viewitem", "tasks")},
    }


def allowed_hex(p: dict) -> set:
    """Ogni hex dichiarato in palette.json (colori, superfici, semantici,
    tinte icone, focus, cursori): la sorgente resta una."""
    found = set()

    def walk(node):
        if isinstance(node, str):
            found.update(h.upper() for h in
                         re.findall(r"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?\b",
                                    node))
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(p)
    return found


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
