#!/usr/bin/env python3
"""Test di tushios-recovery: logica pura + helper con mock.

Gira ovunque (niente PyQt6, niente root, niente snapper vero):
    python3 -m unittest discover -s packages/tushios-recovery/tests -v
I test GUI veri (finestra, click) richiedono PyQt6+display e sono un
gate VM/hardware, come per la welcome.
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
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 20, 19, 0)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rec = load_module("tushios_recovery", ROOT / "tushios-recovery.py")
HELPER = ROOT / "files" / "tushios-recovery-helper"


def snap(number, type_, desc, date="2026-12-20 18:30:00", cleanup="number"):
    return {"number": number, "type": type_, "description": desc,
            "date": date, "cleanup": cleanup, "pre_number": 0}


class HumanTitle(unittest.TestCase):
    def test_prima_aggiornamento_updater(self):
        s = snap(42, "pre", "TushiOS: prima aggiornamento 2026-12-20 18:30")
        self.assertEqual(rec.human_title(s, NOW),
                         "Prima dell'aggiornamento di oggi")

    def test_prima_aggiornamento_altro_giorno(self):
        s = snap(42, "pre", "TushiOS: prima aggiornamento 2026-12-15 21:03",
                 date="2026-12-15 21:03:00")
        self.assertEqual(rec.human_title(s, NOW),
                         "Prima dell'aggiornamento del 15 dicembre")

    def test_dopo_riuscito_e_fallito(self):
        ok = snap(43, "post", "TushiOS: dopo aggiornamento riuscito x")
        ko = snap(44, "post", "TushiOS: dopo aggiornamento fallito x")
        self.assertIn("riuscito", rec.human_title(ok, NOW))
        self.assertIn("non riuscito", rec.human_title(ko, NOW))

    def test_prima_del_rollback(self):
        s = snap(50, "single", "TushiOS: prima del rollback allo snapshot 42")
        self.assertEqual(rec.human_title(s, NOW),
                         "Prima di un ripristino precedente di oggi")

    def test_snap_pac_comandi(self):
        self.assertIn("aggiornamento", rec.human_title(
            snap(1, "pre", "pacman -Syu"), NOW))
        self.assertIn("installare", rec.human_title(
            snap(1, "pre", "pacman -S firefox"), NOW))
        self.assertIn("rimuovere", rec.human_title(
            snap(1, "pre", "pacman -R firefox"), NOW))

    def test_timeline_e_generiche(self):
        self.assertIn("giornaliera", rec.human_title(
            snap(1, "single", "timeline", cleanup="timeline"), NOW))
        self.assertEqual(rec.human_title(snap(1, "single", ""), NOW),
                         "Copia di sicurezza del sistema di oggi")
        self.assertEqual(
            rec.human_title(snap(1, "single", "Prima del trasloco"), NOW),
            "Prima del trasloco")


class Dates(unittest.TestCase):
    def test_formati(self):
        self.assertEqual(rec.parse_date("2026-12-20 18:30:00"),
                         datetime(2026, 12, 20, 18, 30))
        self.assertEqual(rec.parse_date("2026-12-20T18:30:00+01:00"),
                         datetime(2026, 12, 20, 18, 30))
        self.assertIsNotNone(rec.parse_date(1766251800))
        self.assertIsNone(rec.parse_date(""))
        self.assertIsNone(rec.parse_date("boh"))

    def test_human_date(self):
        self.assertEqual(rec.human_date(datetime(2026, 12, 20, 9, 5), NOW),
                         "oggi, ore 09:05")
        self.assertEqual(rec.human_date(datetime(2026, 12, 19, 9, 5), NOW),
                         "ieri, ore 09:05")
        self.assertEqual(rec.human_date(datetime(2025, 1, 2, 9, 5), NOW),
                         "2 gennaio 2025, ore 09:05")
        self.assertEqual(rec.human_date(None, NOW), "data non nota")


class ListLogic(unittest.TestCase):
    def test_restorable_esclude_zero_e_ordina(self):
        snaps = [snap(0, "single", "current"), snap(41, "single", "timeline"),
                 snap(43, "post", "x"), snap(42, "pre", "x")]
        self.assertEqual([s["number"] for s in rec.restorable(snaps)],
                         [43, 42, 41])

    def test_consigliata_solo_pre_piu_recente(self):
        snaps = rec.restorable(rec.DEMO_SNAPSHOTS)
        consigliate = [s["number"] for s in snaps
                       if rec.is_recommended(s, snaps)]
        self.assertEqual(consigliate, [42])

    def test_restorable_scarta_numeri_non_validi(self):
        snaps = [snap(True, "pre", "x"), snap(1000000, "pre", "x"),
                 snap("42", "pre", "x"), snap(-3, "pre", "x"),
                 snap(42, "pre", "x")]
        self.assertEqual([s["number"] for s in rec.restorable(snaps)],
                         [42])

    def test_parse_helper_list(self):
        snaps, err = rec.parse_helper_list(json.dumps(
            {"snapshots": rec.DEMO_SNAPSHOTS}))
        self.assertIsNone(err)
        self.assertEqual(len(snaps), len(rec.DEMO_SNAPSHOTS))
        _, err = rec.parse_helper_list('{"error":"no-config","message":"x"}')
        self.assertEqual(err["error"], "no-config")
        _, err = rec.parse_helper_list("non json")
        self.assertEqual(err["error"], "bad-output")


class ConfirmAndErrors(unittest.TestCase):
    def test_conferma_dice_tutto(self):
        text = rec.confirm_text(
            snap(42, "pre", "TushiOS: prima aggiornamento x"), NOW)
        for pezzo in ("Prima dell'aggiornamento", "file personali",
                      "NON vengono toccati", "copia di com'è",
                      "riavviare", "Salva il lavoro"):
            self.assertIn(pezzo, text)

    def test_conferma_avvisa_copia_dopo_fallimento(self):
        text = rec.confirm_text(
            snap(44, "post", "TushiOS: dopo aggiornamento fallito x"),
            NOW)
        self.assertIn("Attenzione", text)
        self.assertIn("non riuscito", text)
        ok = rec.confirm_text(
            snap(42, "pre", "TushiOS: prima aggiornamento x"), NOW)
        self.assertNotIn("Attenzione", ok)

    def test_errori_umani(self):
        for code in ("no-config", "no-snapper", "snapper-failed",
                     "auth-cancelled", "restore-failed", "not-btrfs",
                     "home-not-separate", "sconosciuto"):
            titolo, testo = rec.error_text(code)
            self.assertTrue(titolo and testo)
            self.assertNotIn("rc=", testo)

    def test_restore_failed_non_rassicura_a_vuoto(self):
        # Il caso peggiore dell'updater dice NON riavviare nei
        # dettagli: la GUI non deve promettere "non a metà".
        _, testo = rec.error_text("restore-failed")
        self.assertNotIn("non è stato lasciato a metà", testo)
        self.assertIn("NON riavviare", testo)

    def test_restore_error_code(self):
        self.assertEqual(rec.restore_error_code(126), "auth-cancelled")
        self.assertEqual(rec.restore_error_code(127), "auth-cancelled")
        self.assertEqual(rec.restore_error_code(3), "restore-locked")
        self.assertEqual(rec.restore_error_code(4), "restore-unsupported")
        self.assertEqual(rec.restore_error_code(5), "home-not-separate")
        self.assertEqual(rec.restore_error_code(1), "restore-failed")

    def test_process_rc_crash_non_e_successo(self):
        self.assertEqual(rec.process_rc(0, crashed=False), 0)
        self.assertEqual(rec.process_rc(0, crashed=True), 1)
        self.assertEqual(rec.process_rc(126, crashed=False), 126)
        self.assertEqual(rec.process_rc(3, crashed=True), 3)


class HelperMock(unittest.TestCase):
    """Helper vero, snapper/tushios-update finti (script in tmp)."""

    # Layout TushiOS: @ su /, @home su /home, entrambi Btrfs.
    MOUNTS_OK = (
        "/dev/vda2 / btrfs rw,relatime,subvolid=256,subvol=/@ 0 0\n"
        "/dev/vda2 /home btrfs rw,relatime,subvolid=257,subvol=/@home 0 0\n"
        "/dev/vda2 /.snapshots btrfs rw,subvol=/@snapshots 0 0\n")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.config = self.dir / "root"
        self.config.write_text('SUBVOLUME="/"\n')
        self.mounts = self.dir / "mounts"
        self.mounts.write_text(self.MOUNTS_OK)
        self.calls = self.dir / "calls.log"

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, name: str, body: str) -> str:
        path = self.dir / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        return str(path)

    def run_helper(self, args, snapper=None, update=None, extra_env=None):
        env = dict(os.environ, TUSHIOS_RECOVERY_TEST="1",
                   TUSHIOS_RECOVERY_SNAPPER_CONFIG=str(self.config),
                   TUSHIOS_RECOVERY_MOUNTS=str(self.mounts))
        env.pop("PKEXEC_UID", None)
        env.pop("SUDO_UID", None)
        if snapper:
            env["TUSHIOS_RECOVERY_SNAPPER"] = snapper
        if update:
            env["TUSHIOS_RECOVERY_UPDATE"] = update
        if extra_env:
            env.update(extra_env)
        return subprocess.run([sys.executable, str(HELPER), *args],
                              capture_output=True, text=True, env=env)

    def test_list_jsonout(self):
        payload = json.dumps({"root": [
            {"number": 0, "type": "single", "description": "current"},
            {"number": 42, "type": "pre", "pre-number": 0,
             "date": "2026-12-20 18:30:00", "cleanup": "number",
             "description": "TushiOS: prima aggiornamento 2026-12-20"}]})
        snapper = self.fake("snapper", f"cat <<'EOF'\n{payload}\nEOF\n")
        proc = self.run_helper(["list"], snapper=snapper)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual([s["number"] for s in data["snapshots"]], [0, 42])
        self.assertEqual(data["snapshots"][1]["pre_number"], 0)

    def test_list_csv_fallback(self):
        # --jsonout fallisce (snapper vecchio), CSV riesce; la virgola
        # nella descrizione non deve rompere il parsing.
        snapper = self.fake("snapper", """
case "$*" in *--jsonout*) echo "unknown option" >&2; exit 1;; esac
cat <<'EOF'
number,type,pre-number,date,description,cleanup
42,pre,0,2026-12-20 18:30:00,"prima, aggiornamento",number
EOF
""")
        proc = self.run_helper(["list"], snapper=snapper)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        snaps = json.loads(proc.stdout)["snapshots"]
        self.assertEqual(snaps[0]["description"], "prima, aggiornamento")

    def test_list_senza_config(self):
        self.config.unlink()
        proc = self.run_helper(["list"], snapper="/bin/true")
        self.assertEqual(proc.returncode, 4)
        self.assertEqual(json.loads(proc.stdout)["error"], "no-config")

    def test_list_snapper_rotto(self):
        snapper = self.fake("snapper", "echo guasto >&2\nexit 1\n")
        proc = self.run_helper(["list"], snapper=snapper)
        self.assertEqual(proc.returncode, 1)
        err = json.loads(proc.stdout)
        self.assertEqual(err["error"], "snapper-failed")
        self.assertIn("guasto", err["message"])

    def test_restore_delega_a_tushios_update(self):
        update = self.fake(
            "tushios-update",
            f'echo "$@" >> {self.calls}\necho fatto\nexit 0\n')
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("fatto", proc.stdout)
        self.assertEqual(self.calls.read_text().strip(),
                         "--rollback 42 --yes")

    def test_restore_numero_invalido_mai_eseguito(self):
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        for bad in ("0", "-1", "42;rm", "abc", "1000000", ""):
            proc = self.run_helper(["restore", bad], update=update)
            self.assertEqual(proc.returncode, 2, bad)
        self.assertFalse(self.calls.exists())

    def test_restore_rc_propagato(self):
        update = self.fake("tushios-update", "exit 3\n")
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 3)

    def test_override_ignorati_sotto_pkexec(self):
        # Con PKEXEC_UID gli override di test non devono valere: qui
        # siamo root nell'host di sviluppo, quindi l'helper userebbe i
        # percorsi veri; verifichiamo che NON usi il mock (niente
        # chiamata registrata) qualunque sia l'esito reale.
        if Path("/usr/bin/tushios-update").exists():
            self.skipTest("tushios-update vero presente: non lo invoco")
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        proc = self.run_helper(["restore", "42"], update=update,
                               extra_env={"PKEXEC_UID": "1000"})
        self.assertFalse(self.calls.exists())
        self.assertNotEqual(proc.returncode, 0)  # binario vero assente qui

    def test_restore_cifre_unicode_o_enormi_rc2_senza_crash(self):
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        for bad in ("²", "٤٢", "４２", "9" * 5000, "42\n", " 42", "+42"):
            proc = self.run_helper(["restore", bad], update=update)
            self.assertEqual(proc.returncode, 2, repr(bad))
            self.assertNotIn("Traceback", proc.stderr)
        self.assertFalse(self.calls.exists())

    def test_override_ignorati_sotto_sudo(self):
        # sudo -E / env_keep: SUDO_UID presente -> override ignorati,
        # come già fa l'updater con TUSHIOS_UPDATE_*.
        if Path("/usr/bin/tushios-update").exists():
            self.skipTest("tushios-update vero presente: non lo invoco")
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        proc = self.run_helper(["restore", "42"], update=update,
                               extra_env={"SUDO_UID": "1000"})
        self.assertFalse(self.calls.exists())
        self.assertNotEqual(proc.returncode, 0)

    def test_restore_home_dentro_radice_rifiutato(self):
        # /home dentro @ (niente @home): sostituire @ toccherebbe i
        # file personali, contro la promessa della GUI. rc 5, mai
        # delegare all'updater.
        self.mounts.write_text(
            "/dev/vda2 / btrfs rw,subvol=/@ 0 0\n")
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 5)
        self.assertIn("/home", proc.stderr)
        self.assertFalse(self.calls.exists())

    def test_restore_home_bind_stesso_subvolume_rifiutato(self):
        self.mounts.write_text(
            "/dev/vda2 / btrfs rw,subvol=/@ 0 0\n"
            "/dev/vda2 /home btrfs rw,subvol=/@ 0 0\n")
        update = self.fake("tushios-update",
                           f'echo chiamato >> {self.calls}\n')
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 5)
        self.assertFalse(self.calls.exists())

    def test_restore_home_partizione_separata_ok(self):
        self.mounts.write_text(
            "/dev/vda2 / btrfs rw,subvol=/@ 0 0\n"
            "/dev/vda3 /home ext4 rw,relatime 0 0\n")
        update = self.fake("tushios-update", "exit 0\n")
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_list_radice_ext4_not_btrfs(self):
        # Config snapper residua ma radice ext4: errore onesto rc 4,
        # snapper nemmeno chiamato.
        self.mounts.write_text("/dev/vda2 / ext4 rw,relatime 0 0\n")
        snapper = self.fake("snapper",
                            f'echo chiamato >> {self.calls}\n')
        proc = self.run_helper(["list"], snapper=snapper)
        self.assertEqual(proc.returncode, 4)
        self.assertEqual(json.loads(proc.stdout)["error"], "not-btrfs")
        self.assertFalse(self.calls.exists())

    def test_list_json_rotto_ripiega_su_csv(self):
        snapper = self.fake("snapper", """
case "$*" in *--jsonout*) echo null; exit 0;; esac
cat <<'EOF'
number,type,pre-number,date,description,cleanup
42,pre,0,2026-12-20 18:30:00,prima aggiornamento,number
EOF
""")
        proc = self.run_helper(["list"], snapper=snapper)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        snaps = json.loads(proc.stdout)["snapshots"]
        self.assertEqual([s["number"] for s in snaps], [42])

    def test_restore_updater_ucciso_da_segnale_rc1(self):
        update = self.fake("tushios-update", "kill -9 $$\n")
        proc = self.run_helper(["restore", "42"], update=update)
        self.assertEqual(proc.returncode, 1)

    def test_uso_errato(self):
        self.assertEqual(self.run_helper([]).returncode, 2)
        self.assertEqual(self.run_helper(["distruggi"]).returncode, 2)
        proc = self.run_helper(["--version"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("tushios-recovery-helper", proc.stdout)


class Packaging(unittest.TestCase):
    def test_desktop_italiano_senza_terminale(self):
        text = (ROOT / "tushios-recovery.desktop").read_text()
        self.assertIn("Name=Ripristina TushiOS", text)
        self.assertIn("Exec=tushios-recovery", text)
        self.assertIn("Terminal=false", text)
        self.assertIn("Categories=System;Settings;", text)

    def test_policy_auth_admin_keep(self):
        text = (ROOT / "files" / "org.tushios.recovery.policy").read_text()
        self.assertIn('id="org.tushios.recovery"', text)
        self.assertIn("<allow_active>auth_admin_keep</allow_active>", text)
        self.assertNotIn(">yes<", text)
        self.assertIn("/usr/lib/tushios-recovery/tushios-recovery-helper",
                      text)

    def test_gui_mai_root_nel_codice(self):
        text = (ROOT / "tushios-recovery.py").read_text()
        self.assertIn("os.geteuid() == 0", text)
        # pkexec/systemctl assoluti: mai ricerca nel PATH utente.
        self.assertIn('PKEXEC = "/usr/bin/pkexec"', text)
        self.assertIn("proc.start(PKEXEC, [HELPER", text)
        self.assertIn("startDetached(SYSTEMCTL", text)
        self.assertNotIn("shell=True", text)
        # Durante il ripristino la finestra non si chiude (X ignorata
        # + Chiudi disabilitato): chiuderla ucciderebbe l'updater.
        self.assertIn("installEventFilter", text)
        self.assertIn("btn_chiudi.setEnabled(False)", text)

    def test_helper_binari_assoluti_e_guardia_sudo(self):
        text = HELPER.read_text()
        self.assertIn('SNAPPER_BIN = "/usr/bin/snapper"', text)
        self.assertIn('UPDATE_BIN = "/usr/bin/tushios-update"', text)
        self.assertIn('"SUDO_UID" in os.environ', text)
        self.assertNotIn("shell=True", text)


class MainEntry(unittest.TestCase):
    def test_root_rifiutato_rc6(self):
        import contextlib
        import io
        from unittest import mock
        with mock.patch.object(rec.os, "geteuid", return_value=0), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rec.main([]), 6)

    def test_check_rc_riflette_componenti(self):
        import contextlib
        import io
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            helper = Path(tmp) / "helper"
            helper.write_text("#!/bin/sh\n")
            pkexec = Path(tmp) / "pkexec"
            pkexec.write_text("#!/bin/sh\n")
            pkexec.chmod(0o755)
            with mock.patch.object(rec, "HELPER", str(helper)), \
                    mock.patch.object(rec, "PKEXEC", str(pkexec)), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rec.main(["--check"]), 0)
            with mock.patch.object(rec, "HELPER", str(helper)), \
                    mock.patch.object(rec, "PKEXEC",
                                      str(Path(tmp) / "assente")), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rec.main(["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
