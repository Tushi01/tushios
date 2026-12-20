#!/usr/bin/env python3
"""Test del reset desktop (tushios_kde_reset): HOME temporanea e
skel finto, niente GUI/root/Plasma veri.
    python3 -m unittest discover -s packages/tushios-recovery/tests -v
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 20, 21, 30, 0)
USER = 1000  # l'host di sviluppo è root: l'euid si inietta


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


kde = load_module("tushios_kde_reset", ROOT / "tushios_kde_reset.py")


class DesktopReset(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.skel = base / "skel" / ".config"
        (self.home / ".config").mkdir(parents=True)
        self.skel.mkdir(parents=True)
        # Skel Win11 finto: solo una parte dell'elenco, come quello vero.
        for rel in ("plasma-org.kde.plasma.desktop-appletsrc",
                    "kdeglobals", "kwinrc", "plasmashellrc"):
            (self.skel / rel).write_text(f"skel:{rel}\n")
        (self.skel / "gtk-3.0").mkdir()
        (self.skel / "gtk-3.0/settings.ini").write_text("skel:gtk\n")
        # Desktop utente incasinato + file personali + altra app.
        cfg = self.home / ".config"
        (cfg / "plasma-org.kde.plasma.desktop-appletsrc").write_text(
            "utente:pannello-rotto\n")
        (cfg / "kdeglobals").write_text("utente:tema\n")
        (cfg / "kwinrulesrc").write_text("utente:regole\n")  # non in skel
        (cfg / "kdedefaults").mkdir()
        (cfg / "kdedefaults" / "kdeglobals").write_text("utente:defaults\n")
        (cfg / "altra-app.conf").write_text("non toccare\n")
        (self.home / "Documenti").mkdir()
        (self.home / "Documenti" / "tesi.txt").write_text("mia\n")

    def tearDown(self):
        self.tmp.cleanup()

    def reset(self, now=NOW):
        return kde.reset_desktop(self.home, self.skel, now=now, euid=USER)

    def cfg(self, rel: str) -> Path:
        return self.home / ".config" / rel

    def test_reset_copia_skel_e_salva_backup(self):
        result = self.reset()
        self.assertEqual(
            self.cfg("plasma-org.kde.plasma.desktop-appletsrc")
            .read_text(), "skel:plasma-org.kde.plasma.desktop-appletsrc\n")
        self.assertEqual(self.cfg("gtk-3.0/settings.ini").read_text(),
                         "skel:gtk\n")
        # Assente nello skel = torna il predefinito (rimosso), ma salvato.
        self.assertFalse(self.cfg("kwinrulesrc").exists())
        self.assertFalse(self.cfg("kdedefaults").exists())
        self.assertIn("kwinrulesrc", result.removed)
        backup = result.backup.path
        self.assertEqual(backup.parent, kde.backups_dir(self.home))
        self.assertIn("2026-12-20_21-30-00", backup.name)
        self.assertEqual(
            (backup / "config/kwinrulesrc").read_text(), "utente:regole\n")
        self.assertEqual(
            (backup / "config/kdedefaults/kdeglobals").read_text(),
            "utente:defaults\n")
        manifest = json.loads((backup / "manifest.json").read_text())
        self.assertTrue(manifest["entries"]["kwinrulesrc"]["present"])
        self.assertFalse(manifest["entries"]["powerdevilrc"]["present"])

    def test_file_personali_e_altre_app_intatti(self):
        self.reset()
        self.assertEqual(
            (self.home / "Documenti/tesi.txt").read_text(), "mia\n")
        self.assertEqual(self.cfg("altra-app.conf").read_text(),
                         "non toccare\n")

    def test_recupero_backup_rimette_tutto_e_salva_stato_attuale(self):
        result = self.reset()
        restored = kde.restore_desktop_backup(
            self.home, result.backup.path,
            now=datetime(2026, 12, 20, 22, 0, 0), euid=USER)
        self.assertEqual(
            self.cfg("plasma-org.kde.plasma.desktop-appletsrc")
            .read_text(), "utente:pannello-rotto\n")
        self.assertEqual(self.cfg("kwinrulesrc").read_text(),
                         "utente:regole\n")
        self.assertTrue(self.cfg("kdedefaults/kdeglobals").exists())
        # gtk-3.0 non c'era prima del reset: il recupero lo rimuove.
        self.assertFalse(self.cfg("gtk-3.0/settings.ini").exists())
        # Anche il recupero è reversibile: copia pre-restore presente.
        self.assertEqual(restored.backup.kind, "pre-restore")
        self.assertEqual(
            (restored.backup.path
             / "config/plasma-org.kde.plasma.desktop-appletsrc")
            .read_text(), "skel:plasma-org.kde.plasma.desktop-appletsrc\n")
        backups = kde.list_desktop_backups(self.home)
        self.assertEqual([b.kind for b in backups],
                         ["pre-restore", "reset"])

    def test_skel_mancante_non_tocca_nulla(self):
        (self.skel / "kwinrc").unlink()
        with self.assertRaises(kde.DesktopResetError) as ctx:
            self.reset()
        self.assertEqual(ctx.exception.code, "skel-missing")
        self.assertEqual(self.cfg("kdeglobals").read_text(), "utente:tema\n")
        self.assertEqual(kde.list_desktop_backups(self.home), [])

    def test_mai_root(self):
        with self.assertRaises(kde.DesktopResetError) as ctx:
            kde.reset_desktop(self.home, self.skel, now=NOW, euid=0)
        self.assertEqual(ctx.exception.code, "root")
        self.assertEqual(self.cfg("kdeglobals").read_text(), "utente:tema\n")
        self.assertFalse(kde.backups_dir(self.home).exists())

    def test_backup_fuori_cartella_o_invalido_rifiutato(self):
        fuori = Path(self.tmp.name) / "fuori"
        fuori.mkdir()
        for bad in (fuori, kde.backups_dir(self.home) / "inesistente"):
            with self.assertRaises(kde.DesktopResetError) as ctx:
                kde.restore_desktop_backup(self.home, bad, euid=USER)
            self.assertEqual(ctx.exception.code, "backup-invalid")
        self.assertEqual(self.cfg("kdeglobals").read_text(), "utente:tema\n")

    def test_manifest_manomesso_rifiutato(self):
        result = self.reset()
        manifest_path = result.backup.path / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["entries"]["../../evil"] = {"present": True}
        manifest_path.write_text(json.dumps(manifest))
        self.assertEqual(kde.list_desktop_backups(self.home), [])
        with self.assertRaises(kde.DesktopResetError):
            kde.restore_desktop_backup(self.home, result.backup.path,
                                       euid=USER)

    def test_collisione_timestamp_e_lista_ignora_estranei(self):
        self.reset()
        self.reset()  # stesso istante: suffisso, niente sovrascrittura
        junk = kde.backups_dir(self.home) / "cartella-estranea"
        junk.mkdir()
        backups = kde.list_desktop_backups(self.home)
        self.assertEqual(len(backups), 2)
        self.assertTrue(any(b.path.name.endswith("-2") for b in backups))

    def test_symlink_salvato_e_ripristinato_come_link(self):
        target = self.home / "tema-mio"
        target.write_text("target\n")
        self.cfg("kdeglobals").unlink()
        self.cfg("kdeglobals").symlink_to(target)
        result = self.reset()
        self.assertFalse(self.cfg("kdeglobals").is_symlink())
        self.assertEqual(target.read_text(), "target\n")  # mai seguito
        kde.restore_desktop_backup(self.home, result.backup.path,
                                   now=datetime(2026, 12, 20, 22, 0),
                                   euid=USER)
        self.assertTrue(self.cfg("kdeglobals").is_symlink())
        self.assertEqual(os.readlink(self.cfg("kdeglobals")), str(target))


class ShellControl(unittest.TestCase):
    """Stop/start plasmashell con runner finto: niente Plasma vero."""

    def fake_runner(self, running: list[bool], calls: list):
        def runner(cmd, **kw):
            calls.append(cmd)
            if cmd[0] == "pgrep":
                return subprocess.CompletedProcess(
                    cmd, 0 if running[0] else 1)
            if "kquitapp" in cmd[0]:
                running[0] = False
            return subprocess.CompletedProcess(cmd, 0)
        return runner

    def test_shell_spenta_niente_kquit(self):
        calls = []
        ok = kde.stop_plasmashell(
            runner=self.fake_runner([False], calls),
            which=lambda n: f"/usr/bin/{n}", sleep=lambda s: None)
        self.assertTrue(ok)
        self.assertFalse(any("kquitapp" in c[0] for c in calls))

    def test_shell_accesa_chiusa_con_kquitapp6(self):
        calls = []
        ok = kde.stop_plasmashell(
            runner=self.fake_runner([True], calls),
            which=lambda n: f"/usr/bin/{n}", sleep=lambda s: None)
        self.assertTrue(ok)
        self.assertIn(["/usr/bin/kquitapp6", "plasmashell"], calls)

    def test_shell_che_non_si_chiude_blocca_il_reset(self):
        calls = []
        # pgrep dice sempre «accesa»: kquit non ha effetto.
        def runner(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)
        ok = kde.stop_plasmashell(runner=runner,
                                  which=lambda n: f"/usr/bin/{n}",
                                  sleep=lambda s: None, attempts=3)
        self.assertFalse(ok)

    def test_start_shell_e_kwin_reconfigure(self):
        launched, calls = [], []
        ok = kde.start_plasmashell(
            popen=lambda cmd, **kw: launched.append(cmd),
            which=lambda n: f"/usr/bin/{n}",
            runner=lambda cmd, **kw: calls.append(cmd) or
            subprocess.CompletedProcess(cmd, 0))
        self.assertTrue(ok)
        self.assertEqual(launched, [["/usr/bin/plasmashell"]])
        self.assertIn("reconfigure", calls[0])
        self.assertFalse(kde.start_plasmashell(
            popen=lambda *a, **k: None, which=lambda n: None))


class TextsAndPackaging(unittest.TestCase):
    def test_conferme_dicono_file_intatti_e_reversibile(self):
        text = kde.confirm_reset_text()
        for pezzo in ("file personali", "NON", "copia del desktop",
                      "Recupera il desktop precedente", "Windows 11"):
            self.assertIn(pezzo, text)
        backup = kde.BackupInfo(path=Path("/x"), created=NOW)
        self.assertIn("20/12/2026", kde.confirm_restore_text(backup))

    def test_errori_umani(self):
        for code in ("root", "skel-missing", "backup-failed",
                     "reset-failed", "backup-invalid", "shell-stuck",
                     "shell-restart-failed", "sconosciuto"):
            titolo, testo = kde.desktop_error_text(code)
            self.assertTrue(titolo and testo)

    def test_gui_pulsante_desktop_senza_pkexec_per_questo_flusso(self):
        text = (ROOT / "tushios-recovery.py").read_text()
        self.assertIn('QPushButton("Ripristina il desktop")', text)
        self.assertIn('QPushButton("Recupera il desktop precedente")', text)
        self.assertIn("kde_reset.reset_desktop(Path.home())", text)
        self.assertIn("stop_plasmashell", text)
        self.assertNotIn("shell=True", text)
        modulo = (ROOT / "tushios_kde_reset.py").read_text()
        self.assertNotIn("pkexec", modulo.replace("niente pkexec", ""))

    def test_pkgbuild_installa_il_modulo(self):
        text = (ROOT / "PKGBUILD").read_text()
        self.assertIn("'tushios_kde_reset.py'", text)
        self.assertIn("/usr/lib/tushios-recovery/tushios_kde_reset.py",
                      text)


if __name__ == "__main__":
    unittest.main()
