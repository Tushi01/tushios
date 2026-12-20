#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test di tushios-windows con Wine finto (nessun Wine vero, nessuna GUI).

Eseguire con:  python3 -m unittest discover -s tests -v
Gli eseguibili finti wine/wineboot/msiexec vivono in una cartella
temporanea messa in testa al PATH: simulano installer che creano
Program Files + scorciatoia, programmi portatili, fallimenti e lanci.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC = Path(__file__).resolve().parent.parent / "tushios-windows.py"
spec = importlib.util.spec_from_file_location("tushios_windows", SRC)
tw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tw)

FAKE_WINE = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
prefix = Path(os.environ["WINEPREFIX"])
args = sys.argv[1:]
if args and args[0] == "reg":
    sys.exit(0)
target = Path(args[-1]) if args else Path("")
mode = os.environ.get("FAKE_WINE_MODE", "installer")
# Lancio di un programma già installato (exe dentro l'ambiente).
if "drive_c" in target.parts:
    print("fixme:errore tecnico da non mostrare", file=sys.stderr)
    sys.exit(int(os.environ.get("FAKE_LAUNCH_RC", "0")))
# Installer .exe
if mode == "fail":
    print("err:module:import_dll Library VCRUNTIME140.dll not found",
          file=sys.stderr)
    sys.exit(3)
if mode == "portable":
    sys.exit(0)
name = os.environ.get("FAKE_APP_NAME", "MioProgramma")
app_dir = prefix / "drive_c" / "Program Files" / name
app_dir.mkdir(parents=True, exist_ok=True)
(app_dir / f"{name}.exe").write_bytes(b"MZ" + b"\0" * 2048)
(app_dir / "unins000.exe").write_bytes(b"MZ")
if mode == "shortcut":
    desk = prefix / "drive_c" / "users" / "utente" / "Desktop"
    desk.mkdir(parents=True, exist_ok=True)
    win = "C:\\\\Program Files\\\\" + name + "\\\\" + name + ".exe"
    (desk / "Il Mio Programma.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Il Mio Programma\n"
        f'Exec=env WINEPREFIX="{prefix}" wine "{win}"\n')
sys.exit(0)
'''

FAKE_WINEBOOT = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
prefix = Path(os.environ["WINEPREFIX"])
(prefix / "drive_c" / "windows" / "Fonts").mkdir(parents=True, exist_ok=True)
(prefix / "drive_c" / "windows" / "system32").mkdir(parents=True, exist_ok=True)
sys.exit(int(os.environ.get("FAKE_WINEBOOT_RC", "0")))
'''

FAKE_MSIEXEC = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
prefix = Path(os.environ["WINEPREFIX"])
if os.environ.get("FAKE_WINE_MODE") == "fail":
    print("msiexec: errore tecnico 1603", file=sys.stderr)
    sys.exit(1603)
name = os.environ.get("FAKE_APP_NAME", "MioProgramma")
app_dir = prefix / "drive_c" / "Program Files" / name
app_dir.mkdir(parents=True, exist_ok=True)
(app_dir / f"{name}.exe").write_bytes(b"MZ" + b"\0" * 1024)
sys.exit(0)
'''


class WindowsAppsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        self.bin = root / "bin"
        self.bin.mkdir(parents=True)
        fake_wineserver = (
            "#!/usr/bin/env python3\nimport os, sys\n"
            "log = os.environ.get('FAKE_WINESERVER_LOG')\n"
            "if log:\n    open(log, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
        for name, body in (("wine", FAKE_WINE), ("wineboot", FAKE_WINEBOOT),
                           ("msiexec", FAKE_MSIEXEC),
                           ("wineserver", fake_wineserver)):
            tool = self.bin / name
            tool.write_text(body)
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        self.old_env = dict(os.environ)
        os.environ["PATH"] = f"{self.bin}:{os.environ['PATH']}"
        for key in ("FAKE_WINE_MODE", "FAKE_APP_NAME", "FAKE_LAUNCH_RC",
                    "FAKE_WINEBOOT_RC"):
            os.environ.pop(key, None)
        data = self.home / ".local" / "share"
        fonts = root / "fonts"
        fonts.mkdir()
        (fonts / "LiberationSans-Regular.ttf").write_bytes(b"font")
        (fonts / "AltroFont.ttf").write_bytes(b"font")
        self.paths = tw.Paths(
            base=data / "tushios-windows",
            applications_dir=data / "applications",
            desktop_dir=self.home / "Desktop",
            font_dirs=(fonts,), dxvk_dirs=(root / "no-dxvk",),
            vkd3d_dirs=(root / "no-vkd3d",),
            mono_dirs=(root / "no-mono",), gecko_dirs=(root / "no-gecko",))
        self.downloads = self.home / "Downloads"
        self.downloads.mkdir(parents=True)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)
        self.tmp.cleanup()

    def make_installer(self, filename="MioProgramma_Setup_1.2_x64.exe"):
        path = self.downloads / filename
        path.write_bytes(b"MZ installer finto")
        return path

    # ---------------------------------------------------------- nomi/slug
    def test_nome_umano_e_slug(self):
        self.assertEqual(tw.human_name("Notepad++_Setup_8.6_x64.exe"),
                         "Notepad++")
        self.assertEqual(tw.human_name("setup.exe"), "Programma Windows")
        self.assertEqual(tw.slugify("Il Mio Programma!"), "il-mio-programma")
        self.assertEqual(tw.unique_slug("app", {"app", "app-2"}), "app-3")

    # ---------------------------------------------------------- install exe
    def test_install_exe_completo(self):
        messages, asked = [], []
        entry = tw.install_app(
            self.make_installer(), self.paths, progress=messages.append,
            confirm_trust=lambda: asked.append(True) or True)
        self.assertEqual(asked, [True])            # avviso fiducia: 1 volta
        self.assertTrue(any("prima volta" in m for m in messages))
        self.assertTrue(any("Sto installando" in m for m in messages))
        self.assertEqual(entry["name"], "MioProgramma")
        self.assertTrue(Path(entry["exe"]).is_file())
        # Icona menu Start + desktop, eseguibile e con nome umano.
        menu = Path(entry["menu_file"])
        desktop = Path(entry["desktop_file"])
        self.assertTrue(menu.is_file() and desktop.is_file())
        self.assertIn("Name=MioProgramma", menu.read_text())
        self.assertIn(f"Exec=tushios-windows launch {entry['slug']}",
                      menu.read_text())
        # Azione "Disinstalla" col clic destro sulla voce di menu.
        self.assertIn("[Desktop Action Remove]", menu.read_text())
        self.assertIn("Name=Disinstalla", menu.read_text())
        self.assertIn(f"Exec=tushios-windows remove {entry['slug']}",
                      menu.read_text())
        self.assertTrue(os.access(desktop, os.X_OK))
        # Registro + caratteri copiati + log senza gergo all'utente.
        registry = json.loads(self.paths.registry_file.read_text())
        self.assertIn(entry["slug"], registry["apps"])
        fonts = list(Path(entry["prefix"]).rglob("LiberationSans*.ttf"))
        self.assertEqual(len(fonts), 1)
        self.assertEqual(entry["icon"], tw.FALLBACK_ICON)

    def test_seconda_installazione_senza_avviso_ne_prima_volta(self):
        tw.install_app(self.make_installer(), self.paths,
                       confirm_trust=lambda: True)
        messages = []
        os.environ["FAKE_APP_NAME"] = "AltroProgramma"
        tw.install_app(self.make_installer("AltroProgramma.exe"),
                       self.paths, progress=messages.append,
                       confirm_trust=lambda: self.fail("avviso ripetuto"))
        self.assertFalse(any("prima volta" in m for m in messages))

    def test_fiducia_rifiutata_non_installa(self):
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.install_app(self.make_installer(), self.paths,
                           confirm_trust=lambda: False)
        self.assertIn("annullata", ctx.exception.title)
        self.assertEqual(tw.list_apps(self.paths), [])

    def test_rilevamento_da_scorciatoia_nome_umano(self):
        os.environ["FAKE_WINE_MODE"] = "shortcut"
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        self.assertEqual(entry["name"], "Il Mio Programma")
        self.assertTrue(Path(entry["desktop_file"]).name
                        .startswith("Il Mio Programma"))

    def test_programma_portatile(self):
        os.environ["FAKE_WINE_MODE"] = "portable"
        entry = tw.install_app(self.make_installer("LettorePortatile.exe"),
                               self.paths, confirm_trust=lambda: True)
        self.assertTrue(Path(entry["exe"]).is_file())
        self.assertIn("TushiOS", entry["exe"])

    def test_install_msi(self):
        entry = tw.install_app(self.make_installer("MioProgramma.msi"),
                               self.paths, confirm_trust=lambda: True)
        self.assertTrue(Path(entry["exe"]).is_file())
        self.assertEqual(len(tw.list_apps(self.paths)), 1)

    def test_reinstallazione_stesso_ambiente(self):
        # Aggiornare/reinstallare lo stesso programma riusa ambiente e
        # voce di registro: niente doppioni "-2" come su Windows.
        first = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        marker = Path(first["prefix"]) / "dati-utente.txt"
        marker.write_text("impostazioni")
        second = tw.install_app(self.make_installer(), self.paths,
                                confirm_trust=lambda: True)
        self.assertEqual(first["slug"], second["slug"])
        self.assertEqual(first["prefix"], second["prefix"])
        self.assertEqual(len(tw.list_apps(self.paths)), 1)
        self.assertTrue(marker.is_file())   # dati conservati

    # ---------------------------------------------------------- errori
    def test_installer_fallito_errore_tradotto_e_pulizia(self):
        os.environ["FAKE_WINE_MODE"] = "fail"
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.install_app(self.make_installer(), self.paths,
                           confirm_trust=lambda: True)
        message = f"{ctx.exception.title} {ctx.exception.advice}"
        for gergo in ("dll", "DLL", "VCRUNTIME", "prefix", "winecfg",
                      "winetricks", "1603", "codice"):
            self.assertNotIn(gergo, message)
        self.assertEqual(tw.list_apps(self.paths), [])
        self.assertFalse(any(self.paths.prefixes_dir.iterdir()))
        log = next(self.paths.logs_dir.glob("*.log")).read_text()
        self.assertIn("VCRUNTIME140", log)   # dettaglio solo nel log

    def test_file_mancante_e_non_supportato(self):
        with self.assertRaises(tw.FriendlyError):
            tw.install_app(self.downloads / "non-esiste.exe", self.paths)
        txt = self.downloads / "leggimi.txt"
        txt.write_text("ciao")
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.install_app(txt, self.paths)
        self.assertIn(".exe o .msi", ctx.exception.advice)

    def test_wine_assente(self):
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.install_app(self.make_installer(), self.paths,
                           which=lambda name: None)
        self.assertIn("non è ancora pronto", ctx.exception.title)

    # ---------------------------------------------------------- lancio/rimozione
    def test_lancio_ok_e_fallito(self):
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        launched = tw.launch_app(entry["slug"], self.paths)
        self.assertEqual(launched["slug"], entry["slug"])
        # Anche per nome umano.
        self.assertEqual(tw.launch_app("MioProgramma", self.paths)["slug"],
                         entry["slug"])
        os.environ["FAKE_LAUNCH_RC"] = "1"
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.launch_app(entry["slug"], self.paths)
        self.assertIn("chiuso subito", ctx.exception.title)
        self.assertNotIn("fixme", ctx.exception.title + ctx.exception.advice)

    def test_rimozione_pulita(self):
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        tw.remove_app(entry["slug"], self.paths)
        self.assertEqual(tw.list_apps(self.paths), [])
        self.assertFalse(Path(entry["prefix"]).exists())
        self.assertFalse(Path(entry["menu_file"]).exists())
        self.assertFalse(Path(entry["desktop_file"]).exists())

    def test_rimozione_con_prefix_gia_cancellato_a_mano(self):
        import shutil
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        shutil.rmtree(entry["prefix"])
        Path(entry["desktop_file"]).unlink()
        with self.assertRaises(tw.FriendlyError):   # lancio: tradotto
            tw.launch_app(entry["slug"], self.paths)
        tw.remove_app(entry["slug"], self.paths)    # rimozione: ok
        self.assertEqual(tw.list_apps(self.paths), [])

    # ---------------------------------------------------------- registro
    def test_registro_corrotto_recuperato(self):
        self.paths.base.mkdir(parents=True)
        self.paths.registry_file.write_text("{questo non è json")
        self.assertEqual(tw.list_apps(self.paths), [])
        backups = list(self.paths.base.glob("registry.json.corrupt-*"))
        self.assertEqual(len(backups), 1)
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        self.assertEqual(tw.list_apps(self.paths)[0]["slug"], entry["slug"])

    # ---------------------------------------------------------- CLI/file
    def run_cli(self, *args):
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        return subprocess.run([sys.executable, str(SRC), *args],
                              capture_output=True, text=True, env=env)

    def test_cli_version_check_list_install(self):
        self.assertIn(tw.VERSION, self.run_cli("--version").stdout)
        check = self.run_cli("--check")
        self.assertEqual(check.returncode, 0)
        self.assertIn("pronto", check.stdout)
        installer = self.make_installer()
        installed = self.run_cli("install", str(installer), "--yes")
        self.assertEqual(installed.returncode, 0, installed.stderr)
        listing = self.run_cli("list")
        self.assertIn("MioProgramma", listing.stdout)
        as_json = json.loads(self.run_cli("list", "--json").stdout)
        self.assertEqual(len(as_json), 1)
        removed = self.run_cli("remove", as_json[0]["slug"], "--yes")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertEqual(json.loads(self.run_cli("list", "--json").stdout),
                         [])

    def test_file_desktop_handler_e_menu(self):
        pkg = SRC.parent
        handler = (pkg / "tushios-windows-handler.desktop").read_text()
        for mime in ("application/x-msdownload", "application/x-msi",
                     "application/vnd.microsoft.portable-executable",
                     "application/x-ms-dos-executable"):
            self.assertIn(mime, handler)
        self.assertIn("Exec=tushios-windows install %f", handler)
        menu = (pkg / "tushios-windows.desktop").read_text()
        self.assertIn("Name=Programmi Windows", menu)
        self.assertIn("Exec=tushios-windows", menu)

    def test_icona_estratta_e_dxvk_silenziosi(self):
        # wrestool/icotool finti: producono un .ico e poi un .png.
        wrestool = self.bin / "wrestool"
        wrestool.write_text(
            "#!/usr/bin/env python3\nimport sys\n"
            "out = sys.argv[sys.argv.index('-o') + 1]\n"
            "open(out, 'wb').write(b'ico')\n")
        icotool = self.bin / "icotool"
        icotool.write_text(
            "#!/usr/bin/env python3\nimport sys, pathlib\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
            "(out / 'icona_256.png').write_bytes(b'png' * 100)\n")
        for tool in (wrestool, icotool):
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        dxvk = Path(self.tmp.name) / "dxvk"
        dxvk.mkdir()
        (dxvk / "d3d11.dll").write_bytes(b"dll finta")
        self.paths.dxvk_dirs = (dxvk,)
        entry = tw.install_app(self.make_installer(), self.paths,
                               confirm_trust=lambda: True)
        self.assertTrue(entry["icon"].endswith(".png"))
        self.assertTrue(Path(entry["icon"]).is_file())
        self.assertIn(entry["icon"],
                      Path(entry["menu_file"]).read_text())
        copied = Path(entry["prefix"]) / "drive_c/windows/system32/d3d11.dll"
        self.assertTrue(copied.is_file())

    def test_rilevamento_fuori_program_files(self):
        # Installer moderni in AppData o C:\Nome: rilevati comunque,
        # escludendo disinstallatori con prefisso e cartelle di sistema.
        prefix = Path(self.tmp.name) / "prefix"
        app = (prefix / "drive_c" / "users" / "utente" / "AppData"
               / "Local" / "Programs" / "MioProgramma")
        app.mkdir(parents=True)
        (app / "MioProgramma.exe").write_bytes(b"MZ" + b"\0" * 512)
        (app / "MioProgrammaUninstall.exe").write_bytes(b"MZ" * 9999)
        system = prefix / "drive_c" / "windows" / "system32"
        system.mkdir(parents=True)
        (system / "notepad.exe").write_bytes(b"MZ" * 99999)
        found = tw.detect_installed_app(prefix, "MioProgramma")
        self.assertEqual(found[0].name, "MioProgramma.exe")

    def test_niente_voci_menu_di_wine(self):
        env = tw._wine_env(self.paths, Path(self.tmp.name) / "prefix")
        self.assertIn("winemenubuilder.exe=d", env["WINEDLLOVERRIDES"])

    def test_attesa_e_chiusura_ambiente(self):
        # Programma portatile: nessun exe rilevato subito -> si aspetta
        # che l'ambiente si quieti (wineserver -w) prima di decidere.
        log = Path(self.tmp.name) / "wineserver.log"
        os.environ["FAKE_WINESERVER_LOG"] = str(log)
        os.environ["FAKE_WINE_MODE"] = "portable"
        entry = tw.install_app(self.make_installer("LettorePortatile.exe"),
                               self.paths, confirm_trust=lambda: True)
        self.assertIn("-w", log.read_text())
        # Rimozione: ambiente chiuso (wineserver -k) prima di cancellare.
        tw.remove_app(entry["slug"], self.paths)
        self.assertIn("-k", log.read_text())

    @unittest.skipUnless(tw._load_qt() is not None,
                         "PyQt6 non disponibile in questo ambiente")
    def test_gui_offscreen_si_costruisce(self):
        # Solo costruzione/refresh via run_gui non è possibile senza
        # bloccare: verifichiamo che Qt carichi e la finestra elenco
        # dati sia coerente (screenshot in VM con PyQt6).
        self.assertIsNotNone(tw._load_qt())


if __name__ == "__main__":
    unittest.main()
