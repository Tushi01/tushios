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


LSPCI_NVIDIA_BROADCOM = (
    "00:02.0 VGA compatible controller: Intel Corporation UHD Graphics\n"
    "01:00.0 3D controller: NVIDIA Corporation GA107M [GeForce RTX 3050]\n"
    "01:00.1 Audio device: NVIDIA Corporation GA107 HD Audio\n"
    "02:00.0 Network controller: Broadcom Inc. BCM4360 802.11ac\n"
    "03:00.0 Ethernet controller: Realtek RTL8111\n")
LSPCI_AMD_INTEL_WIFI = (
    "05:00.0 VGA compatible controller: Advanced Micro Devices, Inc. "
    "[AMD/ATI] Renoir\n"
    "06:00.0 Network controller: Intel Corporation Wi-Fi 6 AX200\n")
LSUSB = (
    "Bus 001 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub\n"
    "Bus 001 Device 002: ID 046d:c52b Logitech, Inc. Unifying Receiver\n"
    "Bus 001 Device 003: ID 04f2:b6d9 Chicony Electronics Webcam\n")
LPSTAT_OK = "printer HP_LaserJet is idle.  enabled since Mon 01 Jan\n"
LPSTAT_VUOTO = "lpstat: No destinations added.\n"


def _hw(lspci=LSPCI_NVIDIA_BROADCOM, lsusb=LSUSB, lpstat=(0, LPSTAT_OK, "")):
    esiti = {"lspci": (0, lspci, ""), "lsusb": (0, lsusb, ""),
             "lpstat": lpstat}

    def run(argv, **kw):
        assert kw.get("timeout", 99) <= 2
        rc, out, err = esiti[argv[0].rsplit("/", 1)[-1]]
        return mock.Mock(returncode=rc, stdout=out, stderr=err)

    return welcome.detect_hardware(
        which=lambda n: f"/usr/bin/{n}", run=run)


class TestAssistantParse(unittest.TestCase):
    def test_lspci_gpu_e_wifi_non_ethernet_ne_audio(self):
        hw = _hw()
        self.assertEqual([g["vendor"] for g in hw["gpu"]],
                         ["intel", "nvidia"])
        self.assertEqual([w["vendor"] for w in hw["wifi"]], ["broadcom"])
        self.assertEqual(hw["gpu_stato"], "ok")
        self.assertEqual(hw["stampanti"], ["HP_LaserJet"])
        self.assertEqual(hw["usb"], ["Logitech, Inc. Unifying Receiver",
                                     "Chicony Electronics Webcam"])

    def test_lpstat_nessuna_stampante(self):
        hw = _hw(lpstat=(1, "", LPSTAT_VUOTO))
        self.assertEqual(hw["stampanti_stato"], "nessuna")
        self.assertEqual(hw["stampanti"], [])

    def test_strumenti_assenti_sconosciuto_non_assente(self):
        hw = welcome.detect_hardware(which=lambda n: None)
        for chiave in ("gpu_stato", "wifi_stato", "stampanti_stato",
                       "usb_stato"):
            self.assertEqual(hw[chiave], "sconosciuto", chiave)

    def test_timeout_e_errore_sconosciuto(self):
        import subprocess as sp
        lento = mock.Mock(side_effect=sp.TimeoutExpired("lspci", 2))
        hw = welcome.detect_hardware(
            which=lambda n: f"/usr/bin/{n}", run=lento)
        self.assertEqual(hw["gpu_stato"], "sconosciuto")
        hw = _hw(lspci="", lpstat=(1, "", "lpstat: server error"))
        # lspci ok ma vuoto = nessuna; lpstat in errore = sconosciuto.
        self.assertEqual(hw["gpu_stato"], "nessuna")
        self.assertEqual(hw["stampanti_stato"], "sconosciuto")

    def test_run_readonly_mai_shell(self):
        src = SRC.read_text(encoding="utf-8")
        self.assertNotIn("shell=True", src)


class TestAssistantSuggestions(unittest.TestCase):
    def _by_id(self, hw, **kw):
        kw.setdefault("live", False)
        kw.setdefault("kup", True)
        kw.setdefault("discover", True)
        return {s["id"]: s for s in welcome.assistant_suggestions(hw, **kw)}

    def test_nvidia_e_broadcom_solo_opt_in(self):
        s = self._by_id(_hw())
        self.assertEqual(s["gpu"]["stato"], "attenzione")
        self.assertTrue(s["gpu"]["opt_in"])
        self.assertEqual(s["gpu"]["azione"], "nvidia")
        self.assertIn("snapshot", s["gpu"]["testo"])
        self.assertTrue(s["wifi"]["opt_in"])
        self.assertEqual(s["wifi"]["azione"], "broadcom")
        self.assertIn("non fare nulla", s["wifi"]["testo"])
        self.assertEqual(s["stampanti"]["stato"], "ok")
        for voce in s.values():
            if voce["azione"] in ("nvidia", "broadcom"):
                self.assertTrue(voce["opt_in"])

    def test_amd_intel_nessun_driver_da_installare(self):
        s = self._by_id(_hw(lspci=LSPCI_AMD_INTEL_WIFI,
                            lpstat=(1, "", LPSTAT_VUOTO)))
        self.assertEqual(s["gpu"]["stato"], "ok")
        self.assertIsNone(s["gpu"]["azione"])
        self.assertEqual(s["wifi"]["stato"], "ok")
        self.assertEqual(s["stampanti"]["azione"], "stampanti")

    def test_live_niente_driver_backup_aggiornamenti(self):
        s = self._by_id(_hw(), live=True)
        self.assertIsNone(s["gpu"]["azione"])
        self.assertIn("dopo l'installazione", s["gpu"]["testo"])
        self.assertNotIn("aggiornamenti", s)
        self.assertIsNone(s["backup"]["azione"])
        # In live Broadcom non propone il driver proprietario.
        self.assertFalse(s["wifi"]["opt_in"])

    def test_maxwell_920mx_niente_nvidia_open(self):
        # ASUS X541U: GeForce 920MX (Maxwell GM108) NON è supportata
        # da nvidia-open (solo Turing+): suggerimento = nouveau
        # resta, legacy AUR solo nominato con avvisi, niente opt-in
        # verso il comando open. Anche in live.
        lspci = ("00:02.0 VGA compatible controller: Intel Corporation "
                 "HD Graphics 620\n"
                 "01:00.0 3D controller: NVIDIA Corporation GM108M "
                 "[GeForce 920MX]\n")
        for live in (False, True):
            s = self._by_id(_hw(lspci=lspci), live=live)
            self.assertEqual(s["gpu"]["stato"], "ok")
            self.assertFalse(s["gpu"]["opt_in"])
            self.assertIn("nouveau", s["gpu"]["testo"])
            self.assertIn("nvidia-580xx-dkms", s["gpu"]["testo"])
            self.assertIn("non la supporta", s["gpu"]["testo"])
            self.assertNotIn("nvidia-open-lts", s["gpu"]["testo"])

    def test_nvidia_generazione_sconosciuta_niente_open(self):
        lspci = ("01:00.0 VGA compatible controller: NVIDIA "
                 "Corporation Quadro K620\n")
        s = self._by_id(_hw(lspci=lspci))
        self.assertFalse(s["gpu"]["opt_in"])
        self.assertIn("nouveau", s["gpu"]["testo"])
        self.assertNotIn("nvidia-open-lts", s["gpu"]["testo"])

    def test_sconosciuto_nessun_suggerimento_rischioso(self):
        hw = welcome.detect_hardware(which=lambda n: None)
        s = self._by_id(hw, kup=False, discover=False)
        self.assertFalse(any(v["opt_in"] for v in s.values()))
        self.assertEqual(s["backup"]["stato"], "attenzione")
        self.assertIn("aggiornamenti", s)
        self.assertIn("app", s)

    def test_driver_guidati_mai_sudo_incollato(self):
        # G4: niente più comandi sudo da copiare/incollare. I driver
        # passano dall'helper pkexec con allowlist (id chiuso), mai
        # nomi pacchetto o shell dalla GUI.
        src = SRC.read_text(encoding="utf-8")
        self.assertNotIn("sudo pacman", src)
        self.assertNotIn("clipboard", src)
        self.assertIn("DRIVER_HELPER", src)
        self.assertIn('"install", driver_id, "--pause"', src)
        for riga in src.splitlines():
            if "launch(" in riga or "Popen" in riga or "avvia(" in riga:
                self.assertNotIn("pacman", riga)
                self.assertNotIn("sudo", riga)



class TestControlCenterPuro(unittest.TestCase):
    def test_report_assente_corrotto_sconosciuto(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "last-report.json"
            self.assertIsNone(welcome.read_update_report(f))
            f.write_text("{non json")
            self.assertIsNone(welcome.read_update_report(f))
            f.write_text("[1, 2]")
            self.assertIsNone(welcome.read_update_report(f))
            self.assertIn("sconosciuto", welcome.report_summary(None))

    def test_report_summary_esiti(self):
        r = {"outcome": "aggiornamenti-disponibili",
             "timestamp": "2026-12-20T23:00:00+0100", "pacman_count": 4}
        self.assertIn("4 pacchetti", welcome.report_summary(r))
        r = {"outcome": "riuscito", "timestamp": "2026-12-20T23:00:00+0100",
             "reboot_needed": True}
        self.assertIn("riavvio consigliato", welcome.report_summary(r))

    def test_cronologia_tollera_righe_corrotte(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "history.jsonl"
            f.write_text('{"outcome": "riuscito"}\nrotto\n'
                         '{"outcome": "fallito"}\n')
            eventi = welcome.update_history(f)
            self.assertEqual([e["outcome"] for e in eventi],
                             ["riuscito", "fallito"])

    def test_sezioni_hub_complete(self):
        stato = {"report": {"outcome": "installato-con-problemi",
                            "timestamp": "2026-12-20T23:00:00+0100"},
                 "spazio_libero": 10 * 1024 ** 3, "ram_gib": 4.0}
        sezioni = welcome.control_sections(stato, {})
        self.assertEqual([s["titolo"] for s in sezioni],
                         ["Sistema", "Prestazioni", "Gaming",
                          "Manutenzione", "Aspetto", "Sicurezza",
                          "Recovery"])
        self.assertIn("da guardare", sezioni[0]["stato"])
        self.assertTrue(all(s["azioni"] for s in sezioni))

    def test_parse_sonde(self):
        self.assertEqual(
            welcome.parse_failed_units(
                "cups.service loaded failed failed CUPS\n"
                "riga strana\n"),
            ["cups.service"])
        self.assertEqual(
            welcome.parse_journal_bytes(
                "Archived and active journals take up 1.5G in /var"),
            int(1.5 * 1024 ** 3))
        mirror = welcome.parse_mirrorlist(
            "# commento\n#Server = https://vecchio.example/$repo\n"
            "Server = https://mirror.example/archlinux/$repo/os/$arch\n")
        self.assertEqual(mirror["host"], "mirror.example")
        self.assertEqual(mirror["porta"], 443)
        self.assertEqual(welcome.format_bytes(None), "sconosciuto")
        self.assertEqual(welcome.format_bytes(1536), "1.5 KiB")

    def _maintenance(self, risposte, tmp, connect=None):
        def run(argv, **kw):
            nome = Path(argv[0]).name
            chiave = nome + (" --user" if "--user" in argv else "")
            rc, out = risposte.get(chiave, (0, ""))
            return mock.Mock(returncode=rc, stdout=out, stderr="")
        cache = Path(tmp) / "cache"
        cache.mkdir(exist_ok=True)
        (cache / "pkg.tar.zst").write_bytes(b"x" * 2048)
        mirrorlist = Path(tmp) / "mirrorlist"
        mirrorlist.write_text(
            "Server = https://mirror.example/$repo/os/$arch\n")
        return welcome.maintenance_status(
            which=lambda n: f"/usr/bin/{n}", run=run,
            connect=connect or (lambda addr, timeout: _Conn()),
            paths={"pacman_cache": cache,
                   "flatpak": Path(tmp) / "assente",
                   "mirrorlist": mirrorlist},
            disk_usage=lambda p: mock.Mock(free=50 * 1024 ** 3,
                                           total=100 * 1024 ** 3))

    def test_manutenzione_misura_senza_azioni(self):
        with tempfile.TemporaryDirectory() as d:
            m = self._maintenance({
                "pacman": (0, "vecchio-pkg\n"),
                "journalctl": (0, "journals take up 100M in /var"),
                "systemctl": (0, "cups.service loaded failed failed X\n"),
                "systemctl --user": (0, ""),
            }, d)
        self.assertEqual(m["orfani"]["stato"], "attenzione")
        self.assertEqual(m["orfani"]["elementi"], ["vecchio-pkg"])
        self.assertIn("Non li rimuovo", m["orfani"]["dettaglio"])
        self.assertEqual(m["servizi"]["elementi"], ["cups.service"])
        self.assertEqual(m["cache"]["pacman"], 2048)
        self.assertEqual(m["mirror"]["stato"], "ok")
        self.assertTrue(m["mirror"]["raggiungibile"])
        self.assertEqual(m["spazio"]["stato"], "ok")

    def test_manutenzione_sconosciuto_non_tutto_bene(self):
        m = welcome.maintenance_status(
            which=lambda n: None,
            connect=lambda addr, timeout: (_ for _ in ()).throw(OSError()),
            paths={"pacman_cache": Path("/nonexistent-cache"),
                   "flatpak": Path("/nonexistent-flatpak"),
                   "mirrorlist": Path("/nonexistent-mirrorlist")},
            disk_usage=lambda p: (_ for _ in ()).throw(OSError()))
        for chiave in ("orfani", "cache", "mirror", "servizi", "spazio"):
            self.assertEqual(m[chiave]["stato"], "sconosciuto", chiave)

    def test_mirror_irraggiungibile_attenzione(self):
        with tempfile.TemporaryDirectory() as d:
            def giu(addr, timeout):
                raise OSError("rete giù")
            m = self._maintenance({}, d, connect=giu)
        self.assertEqual(m["mirror"]["stato"], "attenzione")
        self.assertFalse(m["mirror"]["raggiungibile"])
        self.assertIn("Non riscrivo", m["mirror"]["dettaglio"])


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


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
                size: tuple[int, int] | None = None,
                control: bool = False,
                dialog_clicks: list[str] | None = None):
    """Avvia davvero la GUI offscreen e clicca le schede.

    Va eseguita in un sottoprocesso dedicato: Qt ammette un solo
    QApplication per processo (il secondo segfaulta).
    """
    if True:
        from PyQt6.QtCore import QTimer
        from PyQt6.QtWidgets import (
            QDialog, QLabel, QMessageBox, QPushButton, QWidget)

        launched: list[list[str]] = []
        dialogs: list[str] = []
        dialog_labels: list[str] = []
        dialog_buttons: list[str] = []

        def fake_launch(argv):
            launched.append(argv)
            proc = mock.Mock()
            proc.poll.return_value = None
            return proc

        orig_show = QWidget.show
        state = {}

        def show(self):
            orig_show(self)
            if self.windowTitle() in (welcome.APP_NAME, welcome.CONTROL_NAME) \
                    and "win" not in state:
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

        dialog_cliccati: set[str] = set()

        def dialog_exec(self):
            dialogs.append(self.windowTitle())
            dialog_labels.extend(
                lbl.text() for lbl in self.findChildren(QLabel))
            dialog_buttons.extend(
                b.text() for b in self.findChildren(QPushButton))
            for nome in dialog_clicks or []:
                if nome in dialog_cliccati:
                    continue
                for b in self.findChildren(QPushButton):
                    if b.text() == nome:
                        dialog_cliccati.add(nome)
                        b.click()
                        break
            return 0

        tools = {"calamares": "/usr/bin/calamares", "pkexec": "/usr/bin/pkexec",
                 "tushios-update": "/usr/bin/tushios-update",
                 "konsole": "/usr/bin/konsole",
                 "plasma-discover": "/usr/bin/plasma-discover",
                 "systemsettings": "/usr/bin/systemsettings",
                 "lspci": "/usr/bin/lspci", "xdg-open": "/usr/bin/xdg-open",
                 "flatpak": "/usr/bin/flatpak",
                 "kup-daemon": "/usr/bin/kup-daemon",
                 "dolphin": "/usr/bin/dolphin",
                 "tushios-windows": "/usr/bin/tushios-windows",
                 "lsusb": "/usr/bin/lsusb", "lpstat": "/usr/bin/lpstat",
                 "system-config-printer": "/usr/bin/system-config-printer",
                 "btrfs-assistant": "/usr/bin/btrfs-assistant",
                 "tushios-recovery": "/usr/bin/tushios-recovery",
                 "tushios-gaming": "/usr/bin/tushios-gaming",
                 "tushios-emergency": "/usr/bin/tushios-emergency",
                 "plasma-systemmonitor": "/usr/bin/plasma-systemmonitor",
                 "kinfocenter": "/usr/bin/kinfocenter",
                 "filelight": "/usr/bin/filelight",
                 "gufw": "/usr/bin/gufw"}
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
                 mock.patch.object(
                     welcome, "detect_hardware",
                     return_value=_hw()), \
                 mock.patch.object(QDialog, "exec", dialog_exec), \
                 mock.patch.object(QWidget, "show", show):
                rc = welcome.run_gui(autostart=autostart, control=control)
            state["done_exists"] = done.exists()
        state.update(rc=rc, launched=launched, dialogs=dialogs,
                     dialog_labels=dialog_labels,
                     dialog_buttons=dialog_buttons)
        state.pop("win", None)
        return state


class TestAutostartDelay(unittest.TestCase):
    def test_ritardo_autostart_live_e_installato(self):
        # Mai bloccante a login (ASUS X541U nero dopo Plymouth):
        # in autostart la finestra arriva a desktop assestato, in
        # live più tardi che installato; a mano subito.
        self.assertEqual(welcome.autostart_delay_ms(True, True), 25000)
        self.assertEqual(welcome.autostart_delay_ms(True, False), 8000)
        self.assertEqual(welcome.autostart_delay_ms(False, True), 0)
        self.assertEqual(welcome.autostart_delay_ms(False, False), 0)
        src = SRC.read_text(encoding="utf-8")
        self.assertIn("vede i tuoi file", src)
        self.assertNotIn("qui non si usano", src)

    def test_main_dorme_prima_della_gui_e_antiloop(self):
        # Ordine in main(): claim sessione -> sleep -> run_gui.
        # Seconda copia nella stessa sessione: esce senza GUI.
        eventi = []
        with mock.patch.object(welcome, "is_live", return_value=True), \
             mock.patch.object(
                 welcome, "claim_autostart_session",
                 side_effect=lambda: eventi.append("claim") or True), \
             mock.patch.object(
                 welcome.time, "sleep",
                 side_effect=lambda s: eventi.append(("sleep", s))), \
             mock.patch.object(
                 welcome, "run_gui",
                 side_effect=lambda **kw: eventi.append("gui") or 0):
            self.assertEqual(welcome.main(["--autostart"]), 0)
        self.assertEqual(eventi, ["claim", ("sleep", 25.0), "gui"])
        with mock.patch.object(welcome, "is_live", return_value=True), \
             mock.patch.object(welcome, "claim_autostart_session",
                               return_value=False), \
             mock.patch.object(welcome, "run_gui") as gui:
            self.assertEqual(welcome.main(["--autostart"]), 0)
            gui.assert_not_called()

    def test_main_autostart_crash_gui_non_propaga(self):
        with mock.patch.object(welcome, "is_live", return_value=False), \
             mock.patch.object(welcome, "claim_autostart_session",
                               return_value=True), \
             mock.patch.object(welcome.time, "sleep"), \
             mock.patch.object(welcome, "run_gui",
                               side_effect=RuntimeError("boom")), \
             mock.patch.object(welcome, "DONE_FILE",
                               Path("/nonexistent-welcome-done")):
            self.assertEqual(welcome.main(["--autostart"]), 0)
            # A mano l'errore si segnala (rc 2), niente traceback.
            self.assertEqual(welcome.main([]), 2)


class TestClaimAutostartSession(unittest.TestCase):
    def test_una_sola_per_sessione(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"XDG_RUNTIME_DIR": d, "XDG_SESSION_ID": "3"}
            self.assertTrue(welcome.claim_autostart_session(env))
            # Crash + rilancio nella stessa sessione: niente loop.
            self.assertFalse(welcome.claim_autostart_session(env))
            # Nuovo login = nuova sessione: si mostra di nuovo.
            env2 = {"XDG_RUNTIME_DIR": d, "XDG_SESSION_ID": "4"}
            self.assertTrue(welcome.claim_autostart_session(env2))

    def test_senza_runtime_best_effort(self):
        # Senza XDG_RUNTIME_DIR assoluto niente stamp (uno in /tmp
        # sopravviverebbe alla sessione): si mostra comunque.
        self.assertTrue(welcome.claim_autostart_session({}))
        self.assertTrue(welcome.claim_autostart_session(
            {"XDG_RUNTIME_DIR": "relativo"}))


class TestNvidiaGeneration(unittest.TestCase):
    def test_codename_chip(self):
        casi = {
            # ASUS X541U: 920MX = Maxwell GM108, nvidia-open NO.
            "NVIDIA Corporation GM108M [GeForce 920MX]":
                "maxwell-pascal-volta",
            "NVIDIA Corporation GP107 [GeForce GTX 1050 Ti]":
                "maxwell-pascal-volta",
            "NVIDIA Corporation GV100 [TITAN V]":
                "maxwell-pascal-volta",
            "NVIDIA Corporation GK107 [GeForce GT 730]":
                "kepler-o-prima",
            "NVIDIA Corporation TU117 [GeForce GTX 1650]": "turing+",
            "NVIDIA Corporation GA107M [GeForce RTX 3050]": "turing+",
            "NVIDIA Corporation AD106 [GeForce RTX 4060]": "turing+",
            "NVIDIA Corporation GB202 [GeForce RTX 5090]": "turing+",
            "NVIDIA Corporation NV110": "maxwell-pascal-volta",
            "NVIDIA Corporation NV160": "turing+",
        }
        for nome, atteso in casi.items():
            self.assertEqual(welcome.nvidia_generation(nome), atteso, nome)

    def test_modello_senza_codename(self):
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA GeForce 920MX"),
            "maxwell-pascal-volta")
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA GeForce GTX 1060"),
            "maxwell-pascal-volta")
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA GeForce GTX 1660 Ti"),
            "turing+")
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA GeForce RTX 3060"),
            "turing+")
        # Serie ambigua/sconosciuta: mai nvidia-open alla cieca.
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA Quadro K620"),
            "sconosciuta")
        self.assertEqual(
            welcome.nvidia_generation("NVIDIA GeForce GTX 780"),
            "sconosciuta")

    def test_nvidia_status_timeout_breve(self):
        def run(argv, **kw):
            self.assertLessEqual(kw.get("timeout", 99), 2)
            return mock.Mock(stdout="01:00.0 3D controller: "
                             "NVIDIA Corporation GM108M [GeForce 920MX]\n")
        with mock.patch.object(welcome.shutil, "which",
                               return_value="/usr/bin/lspci"), \
             mock.patch.object(welcome.subprocess, "run", run):
            stato, gpu = welcome.nvidia_status()
        self.assertEqual(stato, "presente")
        self.assertEqual(welcome.nvidia_generation(gpu),
                         "maxwell-pascal-volta")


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
    "assistant": dict(live=False, clicks=["Configura il tuo PC"]),
    "assistant-live": dict(live=True, clicks=["Configura il tuo PC"]),
    "control": dict(live=False, control=True),
    "control-sistema": dict(live=False, control=True,
                            clicks=["Sistema"]),
    "control-manutenzione": dict(
        live=False, control=True, clicks=["Manutenzione"],
        dialog_clicks=["Misura lo stato (sola lettura)"],
        wait_ms=400),
    "control-800x600": dict(live=False, control=True, size=(800, 600)),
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
        self.assertIn("Configura il tuo PC", s["cards"])
        self.assertIn("Wi-Fi e rete", s["cards"])
        self.assertIn("Hai un programma Windows?", s["cards"])
        # In live niente driver NVIDIA: sparirebbe al riavvio.
        self.assertNotIn("Driver NVIDIA opzionali", s["cards"])
        # In live niente backup: i file spariscono al riavvio.
        self.assertNotIn("Proteggi i tuoi file", s["cards"])
        # In live niente scheda Gaming: installazioni effimere.
        self.assertNotIn("Giochi: Steam e altro", s["cards"])
        self.assertFalse(s["done_exists"])

    def test_schede_installato_e_autostart_una_volta(self):
        s = self.run_welcome("installed-autostart")
        self.assertNotIn("Installa TushiOS", s["cards"])
        for name in ("Configura il tuo PC",
                     "Aggiorna il sistema", "Installa app", "Wi-Fi e rete",
                     "Impostazioni", "Proteggi i tuoi file",
                     "Driver NVIDIA opzionali", "Giochi: Steam e altro",
                     "Hai un programma Windows?",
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
        self.assertEqual(len(rects), 10)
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

    def test_assistant_saltabile_niente_installazioni(self):
        s = self.run_welcome("assistant")
        self.assertIn("Configura il tuo PC", s["dialogs"])
        # Doppio clic sulla scheda: dialog una volta sola? La guardia
        # anti-doppio-clic è sulle azioni avvia(); qui il dialog è
        # modale, il secondo clic non arriva all'utente vero.
        testi = " ".join(s["dialog_labels"])
        self.assertIn("Scheda NVIDIA: driver opzionali", testi)
        self.assertIn("Wi-Fi Broadcom", testi)
        self.assertIn("Stampanti configurate", testi)
        self.assertIn("Salta per ora", s["dialog_buttons"])
        self.assertIn("Thunderbird", s["dialog_buttons"])
        # Aprire l'Assistant non installa/avvia nulla da solo.
        self.assertEqual(s["launched"], [])

    def test_assistant_live(self):
        s = self.run_welcome("assistant-live")
        self.assertIn("Configura il tuo PC", s["dialogs"])
        testi = " ".join(s["dialog_labels"])
        self.assertIn("dopo l'installazione", testi)
        self.assertEqual(s["launched"], [])

    def test_centro_di_controllo_sezioni(self):
        s = self.run_welcome("control")
        self.assertEqual(s["rc"], 0)
        for nome in ("Sistema", "Prestazioni", "Gaming", "Manutenzione",
                     "Aspetto", "Sicurezza", "Recovery"):
            self.assertIn(nome, s["cards"])
        # Aprire l'hub non lancia nulla da solo.
        self.assertEqual(s["launched"], [])
        self.assertFalse(s["done_exists"])

    def test_sezione_sistema_lancia_strumenti_esistenti(self):
        s = self.run_welcome("control-sistema")
        self.assertIn("Sistema", s["dialogs"])
        for nome in ("Configura il tuo PC", "Aggiorna il sistema",
                     "Driver NVIDIA (decidi tu)"):
            self.assertIn(nome, s["dialog_buttons"])

    def test_manutenzione_sola_lettura(self):
        s = self.run_welcome("control-manutenzione")
        self.assertIn("Manutenzione", s["dialogs"])
        self.assertIn("Manutenzione (sola lettura)", s["dialogs"])
        testi = " ".join(s["dialog_labels"])
        self.assertIn("solo lettura", testi)
        self.assertIn("non rimuovo", testi)
        # Misurare non lancia azioni.
        self.assertEqual(s["launched"], [])

    def test_centro_800x600_niente_sovrapposizioni(self):
        s = self.run_welcome("control-800x600")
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

    def test_wifi_apre_impostazioni_rete(self):
        s = self.run_welcome("wifi")
        self.assertTrue(any("kcm_networkmanagement" in a
                            for a in s["launched"]))


class TestEmergencyDiscoverability(unittest.TestCase):
    """ISO13 G5: Emergenza scopribile da welcome live, generazione
    NVIDIA condivisa con Gaming (920MX coerente)."""

    def test_tool_status_emergency(self):
        self.assertIn("tushios-emergency", welcome.tool_status())

    def test_scheda_emergenza_in_live(self):
        src = SRC.read_text()
        self.assertIn("Il PC installato non si avvia?", src)
        self.assertIn("act_emergency", src)

    def test_nvidia_generation_condivisa_920mx(self):
        self.assertEqual(
            welcome.nvidia_generation(
                "NVIDIA Corporation GM108M [GeForce 920MX]"),
            "maxwell-pascal-volta")
        self.assertEqual(
            welcome.nvidia_generation("GA106 [GeForce RTX 3060]"),
            "turing+")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--scenario":
        print(json.dumps(run_welcome(**SCENARIOS[sys.argv[2]])))
    else:
        unittest.main()
