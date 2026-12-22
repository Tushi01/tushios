#!/usr/bin/env python3
"""Test identita' visiva ISO13 (I1-I9): design system, icone famiglia,
temi Light/Dark, GRUB installato, lockscreen/ksplash, niente placeholder.
Statici (host): la prova visiva e' in docs/screenshots/iso13/.
"""
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
APPS = ["recovery", "emergency", "gaming", "windows", "updater", "installer"]
SIZES = [16, 22, 24, 32, 48, 64, 128, 256]


def load_ui():
    sys.path.insert(0, str(ROOT / "ui"))
    spec = importlib.util.spec_from_file_location(
        "tushios_ui", ROOT / "ui" / "tushios_ui.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DesignSystem(unittest.TestCase):
    def test_generator_check(self):
        proc = subprocess.run(
            [sys.executable,
             str(ROOT / "tools" / "generate-design-system.py"), "--check"],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_tokens_match_palette(self):
        palette = json.loads((ROOT / "branding" / "palette.json")
                             .read_text(encoding="utf-8"))
        ui = load_ui()
        for name, value in palette["colors"].items():
            self.assertEqual(ui.C[name], value.upper(), name)

    def test_ui_stylesheet_light_dark(self):
        ui = load_ui()
        light, dark = ui.stylesheet(False), ui.stylesheet(True)
        # Revamp vetro calmo: superfici surface, non piu' navy pieno.
        self.assertIn(ui.SURFACE["light"]["bg"], light)
        self.assertIn(ui.SURFACE["dark"]["bg"], dark)
        self.assertIn("tushiosPill-ok", light)
        self.assertIn("tushiosDropZone", dark)
        self.assertIn("tushiosSidebar", light)
        self.assertIn("tushiosPrimary", light)
        self.assertIn("tushiosHeader", dark)

    def test_is_dark_from_kdeglobals(self):
        import tempfile
        ui = load_ui()
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "kdeglobals").write_text(
                "[General]\nColorScheme=TushiOSDark\n")
            self.assertTrue(ui.is_dark(env={}, config_home=tmp))
            Path(tmp, "kdeglobals").write_text(
                "[General]\nColorScheme=TushiOSLight\n")
            self.assertFalse(ui.is_dark(env={}, config_home=tmp))
        self.assertTrue(ui.is_dark(env={"TUSHIOS_UI_THEME": "dark"}))


class Icons(unittest.TestCase):
    def test_family_icons_exist_and_svg_valid(self):
        for app in APPS:
            svg = ROOT / "assets" / "icons-svg" / f"tushios-{app}.svg"
            self.assertTrue(svg.exists(), svg)
            ET.parse(svg)
            for size in SIZES:
                png = ROOT / "assets" / "icons" / f"tushios-{app}-{size}.png"
                self.assertTrue(png.exists(), png)
                self.assertEqual(png.read_bytes()[:8],
                                 b"\x89PNG\r\n\x1a\n")

    def test_desktop_icons_are_family(self):
        expected = {
            "packages/tushios-recovery/tushios-recovery.desktop":
                "tushios-recovery",
            "packages/tushios-emergency/tushios-emergency.desktop":
                "tushios-emergency",
            "packages/tushios-gaming/tushios-gaming.desktop":
                "tushios-gaming",
            "packages/tushios-windows-apps/tushios-windows.desktop":
                "tushios-windows",
            "packages/tushios-updater/files/tushios-update.desktop":
                "tushios-updater",
            "iso/airootfs/etc/skel/Desktop/installa-tushios.desktop":
                "tushios-installer",
        }
        for rel, icon in expected.items():
            text = (REPO / rel).read_text(encoding="utf-8")
            self.assertIn(f"Icon={icon}", text, rel)


class Themes(unittest.TestCase):
    def test_global_themes_and_splash(self):
        for theme_id, scheme in [
                ("org.tushios.desktop", "TushiOSLight"),
                ("org.tushios.dark.desktop", "TushiOSDark")]:
            base = ROOT / "kde" / "look-and-feel" / theme_id
            meta = json.loads((base / "metadata.json").read_text())
            self.assertEqual(meta["KPlugin"]["Id"], theme_id)
            defaults = (base / "contents" / "defaults").read_text()
            self.assertIn(f"ColorScheme={scheme}", defaults)
            self.assertIn("Theme=org.tushios.desktop", defaults)
            self.assertIn("lock.png", defaults)
        splash = (ROOT / "kde" / "look-and-feel" / "org.tushios.desktop"
                  / "contents" / "splash" / "Splash.qml").read_text()
        self.assertIn("property int stage", splash)
        self.assertIn("images/logo.png", splash)

    def test_color_schemes_generated(self):
        for name in ["TushiOSLight", "TushiOSDark"]:
            text = (ROOT / "kde" / f"{name}.colors").read_text()
            self.assertIn(f"ColorScheme={name}", text)
            self.assertIn("[Colors:Selection]", text)
            self.assertIn("37,99,235", text)  # blu firma #2563EB

    def test_skel_and_xdg_fallback(self):
        kdeglobals = (REPO / "iso/airootfs/etc/skel/.config/kdeglobals") \
            .read_text()
        self.assertIn("ColorScheme=TushiOSLight", kdeglobals)
        self.assertIn("DefaultDarkLookAndFeel=org.tushios.dark.desktop",
                      kdeglobals)
        self.assertNotIn("org.kde.breeze", kdeglobals)
        for rel in ["iso/airootfs/etc/xdg/kdeglobals",
                    "iso/airootfs/etc/skel/.config/ksplashrc",
                    "iso/airootfs/etc/xdg/ksplashrc"]:
            self.assertTrue((REPO / rel).exists(), rel)
        lock = (REPO / "iso/airootfs/etc/skel/.config/kscreenlockerrc") \
            .read_text()
        self.assertIn("backgrounds/tushios/lock.png", lock)
        applets = (REPO / "iso/airootfs/etc/skel/.config/"
                   "plasma-org.kde.plasma.desktop-appletsrc").read_text()
        self.assertIn("Image=/usr/share/wallpapers/TushiOS", applets)


class GrubInstalled(unittest.TestCase):
    def test_theme_assets_match_live(self):
        # Stessa faccia live/installato: asset identici byte per byte.
        for name in ["background.png", "menu_c.png", "select_c.png",
                     "tushios-sans-14.pf2", "tushios-sans-16.pf2",
                     "tushios-sans-bold-16.pf2",
                     "tushios-sans-bold-32.pf2"]:
            a = hashlib.sha256((ROOT / "grub" / name).read_bytes())
            b = hashlib.sha256(
                (REPO / "iso/grub/themes/tushios" / name).read_bytes())
            self.assertEqual(a.hexdigest(), b.hexdigest(), name)

    def test_grub_theme_wired(self):
        for rel in ["iso/airootfs/etc/default/grub",
                    "packages/tushios-calamares-config/files/etc/"
                    "calamares/modules/grubcfg.conf"]:
            self.assertIn("/boot/grub/themes/tushios/theme.txt",
                          (REPO / rel).read_text(), rel)
        post = (REPO / "packages/tushios-calamares-config/files/etc/"
                "calamares/scripts/postinstall.sh").read_text()
        self.assertIn("/boot/grub/themes/tushios", post)
        self.assertIn("backgrounds/tushios/lock.png", post)
        theme = (ROOT / "grub" / "theme.txt").read_text()
        visible = [ln for ln in theme.splitlines()
                   if ln.strip().startswith("text =")]
        self.assertFalse(any("installalo" in ln for ln in visible))


class NoPlaceholders(unittest.TestCase):
    def test_no_example_invalid(self):
        for base in [REPO / "packages", REPO / "iso"]:
            for path in base.rglob("*"):
                if path.is_file() and "__pycache__" not in str(path) \
                        and path != Path(__file__) \
                        and path.suffix in (".desc", ".desktop", ".py",
                                            ".conf", ".json", ".qss",
                                            ".qml", ".md", ".txt", ""):
                    try:
                        text = path.read_text(encoding="utf-8",
                                              errors="strict")
                    except (UnicodeDecodeError, OSError):
                        continue
                    self.assertNotIn("example" + ".invalid", text, str(path))

    def test_calamares_logo_matches_branding(self):
        a = (ROOT / "assets" / "tushios.svg").read_bytes()
        b = (REPO / "packages/tushios-calamares-config/files/etc/"
             "calamares/branding/tushios/logo.svg").read_bytes()
        self.assertEqual(hashlib.sha256(a).hexdigest(),
                         hashlib.sha256(b).hexdigest())


if __name__ == "__main__":
    unittest.main()
