#!/usr/bin/env python3
"""Test revamp DE vetro calmo: token, contrasti, budget prestazioni,
icone 24/32, cursori, desktoptheme, config DE, app sui componenti.
Statici (host, niente VM): RAM idle e resa reale restano gate VM.
"""
import json
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
PALETTE = json.loads((ROOT / "branding" / "palette.json")
                     .read_text(encoding="utf-8"))


def luminance(hexcolor):
    h = hexcolor.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
           for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


class Tokens(unittest.TestCase):
    def test_sections_present(self):
        for key in ("surface", "semantic", "spacing", "radius",
                    "elevation", "glass", "motion", "focus",
                    "iconTints", "cursor"):
            self.assertIn(key, PALETTE, key)
        self.assertEqual(PALETTE["surface"]["dark"]["bg"], "#0D1226")
        self.assertEqual(PALETTE["surface"]["light"]["bg"], "#EEF2FB")
        self.assertEqual(PALETTE["radius"],
                         {"small": 8, "control": 12, "card": 18,
                          "panel": 26, "window": 16, "pill": 999})
        self.assertGreaterEqual(PALETTE["typography"]["scale"]["minimum"],
                                12)

    def test_contrast_aa(self):
        for mode in ("light", "dark"):
            surf = PALETTE["surface"][mode]
            for level in ("bg", "s1", "s2"):
                self.assertGreaterEqual(
                    contrast(surf["text"], surf[level]), 7.0,
                    f"{mode} text/{level}")
                self.assertGreaterEqual(
                    contrast(surf["muted"], surf[level]), 4.5,
                    f"{mode} muted/{level}")
            sem = PALETTE["semantic"][mode]
            for kind in ("ok", "warn", "error", "info"):
                self.assertGreaterEqual(
                    contrast(sem[kind], sem[kind + "Bg"]), 4.5,
                    f"{mode} pill {kind}")

    def test_motion_and_glass_budget(self):
        motion = PALETTE["motion"]
        self.assertLessEqual(motion["slowMs"], 240)
        self.assertLessEqual(motion["baseMs"], 180)
        self.assertLessEqual(PALETTE["glass"]["blurRadiusMax"], 24)
        kwinrc = (REPO / "iso/airootfs/etc/skel/.config/kwinrc").read_text()
        self.assertIn(
            f"BlurStrength={PALETTE['glass']['kwinBlurStrength']}", kwinrc)
        # Effetti costosi spenti: budget animazioni/RAM.
        for effect in ("wobblywindows", "magiclamp", "translucency",
                       "squash", "diminactive"):
            self.assertIn(f"{effect}Enabled=false", kwinrc, effect)
        for effect in ("blur", "overview", "fade", "slidingpopups"):
            self.assertIn(f"{effect}Enabled=true", kwinrc, effect)


class IconsCursors(unittest.TestCase):
    def test_icon_tints_distinct_at_32(self):
        from PIL import Image
        avgs = {}
        for app in ("recovery", "emergency", "gaming", "windows",
                    "updater", "installer"):
            for size in (24, 32):
                path = ROOT / "assets" / "icons" / f"tushios-{app}-{size}.png"
                im = Image.open(path).convert("RGBA")
                self.assertEqual(im.size, (size, size))
                px = [p for p in im.getdata() if p[3] > 200]
                self.assertGreater(len(px), size * size // 2)
                if size == 32:
                    avgs[app] = tuple(
                        sum(c[i] for c in px) // len(px) for i in range(3))
            svg = (ROOT / "assets" / "icons-svg"
                   / f"tushios-{app}.svg").read_text()
            tint = PALETTE["iconTints"][app]
            self.assertIn(tint[0].lower(), svg, app)
            self.assertIn(tint[1].lower(), svg, app)
        apps = list(avgs)
        for i, a in enumerate(apps):
            for b in apps[i + 1:]:
                dist = sum((x - y) ** 2 for x, y in zip(avgs[a], avgs[b]))
                self.assertGreater(dist, 900, f"{a} vs {b}: {avgs}")

    def test_cursor_theme_xcursor(self):
        base = ROOT / "assets" / "cursors" / "tushios-cursors"
        self.assertIn("Inherits=breeze_cursors",
                      (base / "index.theme").read_text())
        for name in ("left_ptr", "pointer", "text", "wait", "progress",
                     "not-allowed", "move", "ew-resize", "ns-resize",
                     "nwse-resize", "nesw-resize", "help", "crosshair",
                     "grab"):
            data = (base / "cursors" / name).read_bytes()
            magic, _hs, _ver, ntoc = struct.unpack("<4sIII", data[:16])
            self.assertEqual(magic, b"Xcur", name)
            sizes = [struct.unpack(
                "<III", data[16 + 12 * i:28 + 12 * i])[1]
                for i in range(ntoc)]
            self.assertEqual(sizes, [24, 32, 48], name)


class DesktopThemeAndConfig(unittest.TestCase):
    def test_desktoptheme_glass_svg(self):
        for theme in ("tushios", "tushios-dark"):
            for kind in ("panel-background", "background", "tooltip",
                         "button", "viewitem", "tasks"):
                path = (ROOT / "kde" / "desktoptheme" / theme
                        / "widgets" / f"{kind}.svg")
                self.assertTrue(path.exists(), path)
                root = ET.parse(path).getroot()
                ids = {el.get("id") for el in root.iter() if el.get("id")}
                self.assertTrue(
                    any(i and i.endswith("center") for i in ids),
                    f"{theme}/{kind}: {ids}")
                self.assertIn("hint-top-margin", ids)

    def test_panel_start_overview_snap(self):
        skel = REPO / "iso/airootfs/etc/skel/.config"
        applets = (skel / "plasma-org.kde.plasma.desktop-appletsrc") \
            .read_text()
        for fav in ("tushios-control", "tushios-windows",
                    "tushios-gaming", "tushios-recovery"):
            self.assertIn(f"applications:{fav}.desktop", applets)
        self.assertIn("plugin=org.kde.plasma.digitalclock", applets)
        # Niente meteo attivo di serie (RAM/rete a riposo): solo noto.
        self.assertNotIn("plugin=org.kde.plasma.weather", applets)
        shellrc = (skel / "plasmashellrc").read_text()
        self.assertIn("floating=1", shellrc)
        self.assertIn("thickness=56", shellrc)
        kwinrc = (skel / "kwinrc").read_text()
        self.assertIn("[Effect-overview]\n", kwinrc)
        self.assertIn("BorderActivate=7", kwinrc)
        shortcuts = (skel / "kglobalshortcutsrc").read_text()
        for action in ("Window Quick Tile Top Left",
                       "Window Quick Tile Bottom Right", "Overview="):
            self.assertIn(action, shortcuts)
        self.assertIn("cursorTheme=tushios-cursors",
                      (skel / "kcminputrc").read_text())
        # Gate RAM statico: nessun nuovo autostart dal revamp.
        autostart = sorted(p.name for p in
                           (skel / "autostart").iterdir())
        self.assertEqual(autostart, [
            "org.kde.discover.notifier.desktop",
            "org.kde.kdeconnect.daemon.desktop",
            "tushios-welcome.desktop"])

    def test_blur_gate_software_renderer(self):
        script = (REPO / "iso/airootfs/usr/local/bin"
                  / "tushios-kwin-renderer").read_text()
        self.assertIn("apply_blur_gate", script)
        self.assertIn("blurEnabled false", script)
        self.assertIn("LIBGL_ALWAYS_SOFTWARE=1", script)


class AppsAndInstaller(unittest.TestCase):
    def test_apps_use_shared_components(self):
        checks = {
            "packages/tushios-welcome/tushios-welcome.py":
                ("sidebar", "status_pill", "navAttiva"),
            "packages/tushios-recovery/tushios-recovery.py":
                ("ui.timeline", "Consigliata", "ui.header"),
            "packages/tushios-windows-apps/tushios-windows.py":
                ("ui.drop_zone", "ui.header", "ui.toggle"),
            "packages/tushios-gaming/tushios-gaming.py":
                ("ui.hero", "ui.toggle"),
            "packages/tushios-emergency/tushios-emergency.py":
                ("ui.header", "senza conferma"),
        }
        for rel, needles in checks.items():
            text = (REPO / rel).read_text()
            for needle in needles:
                self.assertIn(needle, text, f"{rel}: {needle}")
            # Niente stylesheet locale duplicato nelle app migrate
            # (welcome ha il suo foglio token-based con sidebar).
            if "welcome" not in rel:
                self.assertNotIn("win.setStyleSheet(f", text, rel)
                self.assertNotIn("window.setStyleSheet(", text, rel)

    def test_calamares_generated_stylesheet(self):
        qss = (REPO / "packages/tushios-calamares-config/files/etc"
               / "calamares/branding/tushios/stylesheet.qss").read_text()
        self.assertIn("GENERATO da palette.json", qss)
        self.assertIn(PALETTE["surface"]["light"]["bg"], qss)
        self.assertIn(PALETTE["surface"]["dark"]["bg"], qss)
        self.assertIn("border-radius: 18px", qss)
        desc = (REPO / "packages/tushios-calamares-config/files/etc"
                / "calamares/branding/tushios/branding.desc").read_text()
        self.assertIn('SidebarBackground: "#0D1226"', desc)


if __name__ == "__main__":
    unittest.main()
