#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test di regressione per tushios-welcome.

Eseguire con:  python3 -m unittest discover -s tests -v
I test GUI girano solo se PyQt6 è disponibile (offscreen, niente
display): verificano schede presenti per modalità, doppio clic e
avvio automatico una-tantum.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC = Path(__file__).resolve().parent.parent / "tushios-welcome.py"
spec = importlib.util.spec_from_file_location("tushios_welcome", SRC)
welcome = importlib.util.module_from_spec(spec)
spec.loader.exec_module(welcome)


class TestIsLive(unittest.TestCase):
    def test_mount_archiso(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d) / "archiso"
            run.mkdir()
            self.assertTrue(welcome.is_live(run, Path(d) / "cmdline"))

    def test_cmdline_live(self):
        with tempfile.TemporaryDirectory() as d:
            cmd = Path(d) / "cmdline"
            cmd.write_text("archisobasedir=tushios archisolabel=TUSHIOS quiet")
            self.assertTrue(welcome.is_live(Path(d) / "nope", cmd))

    def test_installato(self):
        # Regressione: un utente installato chiamato "tushios" NON è la
        # live. is_live non deve guardare il nome utente.
        with tempfile.TemporaryDirectory() as d:
            cmd = Path(d) / "cmdline"
            cmd.write_text("root=UUID=abc rw quiet splash")
            self.assertFalse(welcome.is_live(Path(d) / "nope", cmd))

    def test_cmdline_illeggibile(self):
        self.assertFalse(welcome.is_live(Path("/nonexistent-archiso"),
                                         Path("/nonexistent-cmdline")))


class TestConfigDir(unittest.TestCase):
    def test_xdg_assoluto(self):
        self.assertEqual(
            welcome.resolve_config_dir({"XDG_CONFIG_HOME": "/home/u/.cfg"},
                                       Path("/home/u")),
            Path("/home/u/.cfg/tushios"))

    def test_xdg_relativo_ignorato(self):
        # Specifica XDG: i percorsi relativi vanno ignorati, altrimenti
        # welcome-done cambia posto a ogni avvio.
        self.assertEqual(
            welcome.resolve_config_dir({"XDG_CONFIG_HOME": "relativo"},
                                       Path("/home/u")),
            Path("/home/u/.config/tushios"))

    def test_xdg_assente(self):
        self.assertEqual(welcome.resolve_config_dir({}, Path("/home/u")),
                         Path("/home/u/.config/tushios"))


class TestNvidia(unittest.TestCase):
    def test_gpu_3d_controller(self):
        out = ("00:02.0 VGA compatible controller: Intel Corporation UHD\n"
               "01:00.0 3D controller: NVIDIA Corporation GA107M\n")
        self.assertEqual(welcome.parse_lspci_nvidia(out),
                         "NVIDIA Corporation GA107M")

    def test_gpu_display_controller(self):
        out = "01:00.0 Display controller: NVIDIA Corporation AD106\n"
        self.assertEqual(welcome.parse_lspci_nvidia(out),
                         "NVIDIA Corporation AD106")

    def test_nessuna_gpu(self):
        out = "00:02.0 VGA compatible controller: Intel Corporation UHD\n"
        self.assertIsNone(welcome.parse_lspci_nvidia(out))

    def test_audio_nvidia_non_e_gpu(self):
        out = "01:00.1 Audio device: NVIDIA Corporation GA107 HD Audio\n"
        self.assertIsNone(welcome.parse_lspci_nvidia(out))

    def test_lspci_assente_e_sconosciuto_non_assente(self):
        with mock.patch.object(welcome.shutil, "which", return_value=None):
            self.assertEqual(welcome.nvidia_status(), ("sconosciuto", None))


class TestProcessRunning(unittest.TestCase):
    def test_trova_e_non_trova(self):
        with tempfile.TemporaryDirectory() as d:
            proc = Path(d)
            (proc / "123").mkdir()
            (proc / "123" / "comm").write_text("calamares\n")
            (proc / "self").mkdir()
            self.assertTrue(welcome.process_running("calamares", proc))
            self.assertFalse(welcome.process_running("discover", proc))


class TestKup(unittest.TestCase):
    def test_binario_presente(self):
        self.assertTrue(welcome.kup_available(
            which=lambda n: "/usr/bin/kup-daemon"
            if n == "kup-daemon" else None, markers=()))

    def test_marker_desktop(self):
        with tempfile.TemporaryDirectory() as d:
            marker = Path(d) / "kcm_kup.desktop"
            marker.touch()
            self.assertTrue(welcome.kup_available(
                which=lambda n: None, markers=(str(marker),)))

    def test_assente_iso5(self):
        self.assertFalse(welcome.kup_available(
            which=lambda n: None, markers=("/nonexistent/kcm_kup.desktop",)))


class TestFlathub(unittest.TestCase):
    def _run(self, stdout="", rc=0):
        def run(argv, **kw):
            self.assertIn("remotes", argv)
            self.assertLessEqual(kw.get("timeout", 99), 3)
            return mock.Mock(stdout=stdout, returncode=rc)
        return run

    def test_stamp_presente_pronto_senza_controllo(self):
        with tempfile.TemporaryDirectory() as d:
            stamp = Path(d) / "flathub-done"
            stamp.touch()
            run = mock.Mock(side_effect=AssertionError("non deve girare"))
            self.assertEqual(
                welcome.flathub_status(stamp, "/usr/bin/flatpak", run),
                "pronto")

    def test_remote_presente_senza_stamp(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(welcome.flathub_status(
                Path(d) / "nope", "/usr/bin/flatpak",
                self._run("flathub\n")), "pronto")

    def test_remote_assente_non_pronto(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(welcome.flathub_status(
                Path(d) / "nope", "/usr/bin/flatpak",
                self._run("")), "non-pronto")

    def test_flatpak_assente_sconosciuto(self):
        # Niente falsi allarmi: senza flatpak non si promette nulla.
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(welcome.shutil, "which",
                                  return_value=None):
            self.assertEqual(welcome.flathub_status(Path(d) / "nope"),
                             "sconosciuto")

    def test_timeout_e_errore_sconosciuto(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as d:
            stamp = Path(d) / "nope"
            lento = mock.Mock(side_effect=sp.TimeoutExpired("flatpak", 3))
            self.assertEqual(welcome.flathub_status(
                stamp, "/usr/bin/flatpak", lento), "sconosciuto")
            self.assertEqual(welcome.flathub_status(
                stamp, "/usr/bin/flatpak", self._run("", rc=1)),
                "sconosciuto")


class TestStylesheet(unittest.TestCase):
    def test_scala_uno_identico(self):
        self.assertEqual(welcome.scaled_stylesheet(welcome.STYLESHEET, 1.0),
                         welcome.STYLESHEET)

    def test_scala_ingrandisce(self):
        css = welcome.scaled_stylesheet("a { font-size: 10px; }", 1.5)
        self.assertIn("15px", css)


def _pyqt6() -> bool:
    try:
        import PyQt6.QtWidgets  # noqa: F401
    except Exception:
        return False
    return True


def run_welcome(live: bool, autostart: bool = False,
                clicks: list[str] | None = None, kup: bool = True,
                flathub: str = "pronto", wait_ms: int = 50,
                size: tuple[int, int] | None = None):
    """Avvia davvero la GUI offscreen e clicca le schede.

    Va eseguita in un sottoprocesso dedicato: Qt ammette un solo
    QApplication per processo (il secondo segfaulta).
    """
    if True:
        from PyQt6.QtCore import QTimer
        from PyQt6.QtWidgets import (
            QLabel, QMessageBox, QPushButton, QWidget)

        launched: list[list[str]] = []
        dialogs: list[str] = []

        def fake_launch(argv):
            launched.append(argv)
            proc = mock.Mock()
            proc.poll.return_value = None
            return proc

        orig_show = QWidget.show
        state = {}

        def show(self):
            orig_show(self)
            if self.windowTitle() == welcome.APP_NAME and "win" not in state:
                state["win"] = self
                if size:
                    self.resize(*size)
                state["cards"] = [b.accessibleName() for b in
                                  self.findChildren(QPushButton)
                                  if b.accessibleName()]

                def interact():
                    for name in clicks or []:
                        for b in self.findChildren(QPushButton):
                            if b.accessibleName() == name:
                                b.click()
                                b.click()  # doppio clic stile Windows
                    state["labels"] = [lbl.text() for lbl in
                                       self.findChildren(QLabel)
                                       if lbl.isVisible()]
                    state["card_rects"] = [
                        [b.x(), b.y(), b.width(), b.height()]
                        for b in self.findChildren(QPushButton)
                        if b.accessibleName() and b.isVisible()]
                    QTimer.singleShot(50, self.close)

                QTimer.singleShot(wait_ms, interact)

        tools = {"calamares": "/usr/bin/calamares", "pkexec": "/usr/bin/pkexec",
                 "tushios-update": "/usr/bin/tushios-update",
                 "konsole": "/usr/bin/konsole",
                 "plasma-discover": "/usr/bin/plasma-discover",
                 "systemsettings": "/usr/bin/systemsettings",
                 "lspci": "/usr/bin/lspci", "xdg-open": "/usr/bin/xdg-open",
                 "flatpak": "/usr/bin/flatpak",
                 "kup-daemon": "/usr/bin/kup-daemon",
                 "dolphin": "/usr/bin/dolphin"}
        with tempfile.TemporaryDirectory() as d:
            done = Path(d) / "tushios" / "welcome-done"
            with mock.patch.object(welcome, "is_live", return_value=live), \
                 mock.patch.object(welcome, "tool_status", return_value=tools), \
                 mock.patch.object(welcome, "launch", side_effect=fake_launch), \
                 mock.patch.object(welcome, "process_running",
                                   return_value=False), \
                 mock.patch.object(welcome, "kup_available",
                                   return_value=kup), \
                 mock.patch.object(welcome, "flathub_status",
                                   return_value=flathub), \
                 mock.patch.object(welcome, "CONFIG_DIR", done.parent), \
                 mock.patch.object(welcome, "DONE_FILE", done), \
                 mock.patch.object(
                     QMessageBox, "warning",
                     staticmethod(lambda *a: dialogs.append(a[1]))), \
                 mock.patch.object(
                     QMessageBox, "information",
                     staticmethod(lambda *a: dialogs.append(a[1]))), \
                 mock.patch.object(
                     QMessageBox, "exec",
                     lambda self: dialogs.append(self.windowTitle()) or 0), \
                 mock.patch.object(QWidget, "show", show):
                rc = welcome.run_gui(autostart=autostart)
            state["done_exists"] = done.exists()
        state.update(rc=rc, launched=launched, dialogs=dialogs)
        state.pop("win", None)
        return state


class TestAutostartDelay(unittest.TestCase):
    def test_ritardo_solo_live_autostart(self):
        self.assertEqual(welcome.autostart_delay_ms(True, True), 25000)
        self.assertEqual(welcome.autostart_delay_ms(True, False), 0)
        self.assertEqual(welcome.autostart_delay_ms(False, True), 0)
        src = SRC.read_text(encoding="utf-8")
        self.assertIn("vede i tuoi file", src)
        self.assertNotIn("qui non si usano", src)


class TestUpdateLaunch(unittest.TestCase):
    def test_aggiorna_con_pause(self):
        # Regressione (audit UX aggiornamenti 2026-12-20): la welcome
        # lanciava "tushios-update --apply" senza --pause e Konsole si
        # chiudeva a fine lavoro. Controllo statico: gira anche senza
        # PyQt6, dove i test GUI vengono saltati.
        src = SRC.read_text(encoding="utf-8")
        self.assertIn('"tushios-update", "--apply",', src)
        self.assertIn('"--pause"]', src)


SCENARIOS = {
    "live": dict(live=True),
    "installed-autostart": dict(live=False, autostart=True),
    "double-install": dict(live=True, clicks=["Installa TushiOS"]),
    "double-update": dict(live=False, clicks=["Aggiorna il sistema"]),
    "wifi": dict(live=False, clicks=["Wi-Fi e rete"]),
    "windows": dict(live=False, clicks=["Hai un programma Windows?"]),
    "backup": dict(live=False, clicks=["Proteggi i tuoi file"]),
    "backup-assente": dict(live=False, kup=False,
                           clicks=["Proteggi i tuoi file"]),
    "flathub-ko": dict(live=False, flathub="non-pronto", wait_ms=900),
    "flathub-ok": dict(live=False, flathub="pronto", wait_ms=900),
    "flathub-live": dict(live=True, flathub="non-pronto", wait_ms=900),
    "small-800x600": dict(live=False, size=(800, 600)),
}


@unittest.skipUnless(_pyqt6(), "PyQt6 non disponibile")
class TestGui(unittest.TestCase):
    def run_welcome(self, scenario: str):
        out = subprocess.run(
            [sys.executable, __file__, "--scenario", scenario],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_schede_live(self):
        s = self.run_welcome("live")
        self.assertEqual(s["rc"], 0)
        self.assertIn("Installa TushiOS", s["cards"])
        self.assertIn("Wi-Fi e rete", s["cards"])
        self.assertIn("Hai un programma Windows?", s["cards"])
        # In live niente driver NVIDIA: sparirebbe al riavvio.
        self.assertNotIn("Driver NVIDIA opzionali", s["cards"])
        # In live niente backup: i file spariscono al riavvio.
        self.assertNotIn("Proteggi i tuoi file", s["cards"])
        self.assertFalse(s["done_exists"])

    def test_schede_installato_e_autostart_una_volta(self):
        s = self.run_welcome("installed-autostart")
        self.assertNotIn("Installa TushiOS", s["cards"])
        for name in ("Aggiorna il sistema", "Installa app", "Wi-Fi e rete",
                     "Impostazioni", "Proteggi i tuoi file",
                     "Driver NVIDIA opzionali", "Hai un programma Windows?",
                     "Aiuto e primi passi"):
            self.assertIn(name, s["cards"])
        # Primo avvio installato: segnata come mostrata.
        self.assertTrue(s["done_exists"])

    def test_doppio_clic_installa_una_volta(self):
        s = self.run_welcome("double-install")
        installs = [a for a in s["launched"] if "calamares" in a]
        self.assertEqual(len(installs), 1)

    def test_doppio_clic_aggiorna_una_volta(self):
        s = self.run_welcome("double-update")
        updates = [a for a in s["launched"] if "tushios-update" in a]
        self.assertEqual(len(updates), 1)
        # --pause: la finestra Konsole deve restare aperta a fine
        # aggiornamento, così l'esito resta leggibile.
        self.assertIn("--pause", updates[0])

    def test_backup_apre_modulo_kde_una_volta(self):
        s = self.run_welcome("backup")
        backups = [a for a in s["launched"] if welcome.KUP_KCM in a]
        self.assertEqual(len(backups), 1)
        self.assertTrue(any("systemsettings" in a[0] for a in backups))

    def test_backup_kup_assente_dialog_onesto(self):
        s = self.run_welcome("backup-assente")
        self.assertIn("Backup non ancora disponibile", s["dialogs"])
        self.assertFalse(any(welcome.KUP_KCM in a for a in s["launched"]))

    def test_flathub_non_pronto_mostra_avviso(self):
        s = self.run_welcome("flathub-ko")
        self.assertTrue(any("Le app non sono ancora pronte" in t
                            for t in s["labels"]))

    def test_flathub_pronto_nessun_avviso(self):
        s = self.run_welcome("flathub-ok")
        self.assertFalse(any("Le app non sono ancora pronte" in t
                             for t in s["labels"]))

    def test_flathub_in_live_nessun_avviso(self):
        s = self.run_welcome("flathub-live")
        self.assertFalse(any("Le app non sono ancora pronte" in t
                             for t in s["labels"]))

    def test_griglia_800x600_niente_sovrapposizioni(self):
        s = self.run_welcome("small-800x600")
        rects = s["card_rects"]
        self.assertEqual(len(rects), 8)
        for x, y, w, h in rects:
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)
        for i, (x1, y1, w1, h1) in enumerate(rects):
            for x2, y2, w2, h2 in rects[i + 1:]:
                overlap = (x1 < x2 + w2 and x2 < x1 + w1
                           and y1 < y2 + h2 and y2 < y1 + h1)
                self.assertFalse(overlap, f"{rects[i]} vs {[x2,y2,w2,h2]}")

    def test_scheda_windows_dialogo(self):
        s = self.run_welcome("windows")
        self.assertIn("Hai un programma Windows?", s["dialogs"])

    def test_wifi_apre_impostazioni_rete(self):
        s = self.run_welcome("wifi")
        self.assertTrue(any("kcm_networkmanagement" in a
                            for a in s["launched"]))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--scenario":
        print(json.dumps(run_welcome(**SCENARIOS[sys.argv[2]])))
    else:
        unittest.main()
