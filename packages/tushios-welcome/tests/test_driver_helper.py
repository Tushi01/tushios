#!/usr/bin/env python3
"""Test helper driver guidati (ISO13 G4): allowlist, snapshot, guardie.

Nessun pacman/snapper vero: mock eseguibili in directory temporanea,
come i test Smart Update. Esecuzione:
    python3 -m unittest discover -s packages/tushios-welcome/tests -v
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "tushios-driver-helper"

PACMAN_MOCK = """\
#!/usr/bin/env bash
echo "pacman $*" >> "$MOCK_DIR/pacman.log"
case "$1" in
  -Syu) [[ -e "$MOCK_DIR/pacman_fail" ]] && exit 1; echo ok ;;
  -Q) [[ -e "$MOCK_DIR/verify_fail" ]] && exit 1; echo "$2 1.0-1" ;;
  *) exit 99 ;;
esac
"""
SNAPPER_MOCK = """\
#!/usr/bin/env bash
echo "snapper $*" >> "$MOCK_DIR/snapper.log"
[[ -e "$MOCK_DIR/snapper_fail" ]] && exit 1
n=7
if [[ ! -e "$MOCK_DIR/snapper_ghost" ]]; then
  mkdir -p "$TUSHIOS_DRIVERS_SNAPSHOTS_DIR/$n/snapshot"
fi
echo "$n"
"""


class DriverHelperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        for name, body in (("pacman", PACMAN_MOCK),
                           ("snapper", SNAPPER_MOCK)):
            f = self.bin / name
            f.write_text(body)
            f.chmod(0o755)
        (self.dir / "snapper-root").write_text("SUBVOLUME=/\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_helper(self, *args, extra_env=None, snapper_config=True):
        env = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "MOCK_DIR": str(self.dir),
            "TUSHIOS_DRIVERS_TEST": "1",
            "TUSHIOS_DRIVERS_PACMAN": str(self.bin / "pacman"),
            "TUSHIOS_DRIVERS_SNAPPER": str(self.bin / "snapper"),
            "TUSHIOS_DRIVERS_SNAPPER_CONFIG": str(
                self.dir / "snapper-root" if snapper_config
                else self.dir / "assente"),
            "TUSHIOS_DRIVERS_SNAPSHOTS_DIR": str(self.dir / "snapshots"),
        }
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(["python3", str(HELPER), *args], text=True,
                              capture_output=True, env=env, timeout=30)
        return proc.returncode, proc.stdout + proc.stderr

    def log(self, name):
        f = self.dir / name
        return f.read_text() if f.exists() else ""

    def test_install_nvidia_snapshot_e_verifica(self):
        rc, out = self.run_helper("install", "nvidia")
        self.assertEqual(rc, 0, out)
        self.assertIn("snapshot numero 7", out)
        self.assertIn("Riavvia", out)
        pacman = self.log("pacman.log")
        self.assertIn("-Syu --needed --noconfirm -- "
                      "nvidia-open-lts nvidia-utils", pacman)
        self.assertIn("-Q nvidia-open-lts nvidia-utils", pacman)
        # Snapshot PRIMA di pacman: l'ordine nei log non basta, ma lo
        # snapshot esiste e pacman è partito una sola volta in -Syu.
        self.assertEqual(pacman.count("-Syu"), 1)
        self.assertIn("create --type pre", self.log("snapper.log"))

    def test_install_broadcom_allowlist(self):
        rc, out = self.run_helper("install", "broadcom")
        self.assertEqual(rc, 0, out)
        self.assertIn("broadcom-wl-dkms linux-lts-headers",
                      self.log("pacman.log"))

    def test_id_fuori_allowlist_rifiutato(self):
        for args in (("install", "nvidia-utils"), ("install", "rm"),
                     ("remove", "nvidia"), ("install",),
                     ("install", "nvidia", "extra")):
            rc, _ = self.run_helper(*args)
            self.assertEqual(rc, 2, args)
        self.assertEqual(self.log("pacman.log"), "")

    def test_snapshot_fallito_ferma_tutto(self):
        (self.dir / "snapper_fail").touch()
        rc, out = self.run_helper("install", "nvidia")
        self.assertEqual(rc, 8, out)
        self.assertIn("non è stato toccato", out)
        self.assertEqual(self.log("pacman.log"), "")

    def test_snapshot_fantasma_ferma_tutto(self):
        # snapper dichiara un numero ma lo snapshot non esiste:
        # non è una via di ritorno, ci si ferma.
        (self.dir / "snapper_ghost").touch()
        rc, out = self.run_helper("install", "nvidia")
        self.assertEqual(rc, 8, out)
        self.assertEqual(self.log("pacman.log"), "")

    def test_senza_snapper_avvisa_e_prosegue(self):
        rc, out = self.run_helper("install", "nvidia",
                                  snapper_config=False)
        self.assertEqual(rc, 0, out)
        self.assertIn("non è configurata la copia", out)

    def test_pacman_fallito_strada_ritorno(self):
        (self.dir / "pacman_fail").touch()
        rc, out = self.run_helper("install", "nvidia")
        self.assertEqual(rc, 1, out)
        self.assertIn("snapshot numero 7", out)
        self.assertIn("Non riavviare subito", out)

    def test_verifica_post_fallita_non_dichiara_successo(self):
        (self.dir / "verify_fail").touch()
        rc, out = self.run_helper("install", "nvidia")
        self.assertEqual(rc, 1, out)
        self.assertIn("verifica finale non conferma", out)

    def test_override_ignorati_sotto_pkexec(self):
        # Con PKEXEC_UID gli override test non valgono: niente mock,
        # e da non-root (o root senza allowlist valida) non installa.
        if os.geteuid() == 0 and Path("/usr/bin/pacman").exists():
            self.skipTest("root su host Arch: non rischio un -Syu vero")
        rc, out = self.run_helper(
            "install", "nvidia",
            extra_env={"PKEXEC_UID": "1000",
                       "TUSHIOS_DRIVERS_DRY_RUN": "1"})
        if os.geteuid() == 0:
            # Root vero: dry-run ignorato, snapper config reale assente
            # o presente — in ogni caso NON deve aver usato i mock.
            self.assertEqual(self.log("pacman.log"), "")
        else:
            self.assertEqual(rc, 6, out)


if __name__ == "__main__":
    unittest.main()
