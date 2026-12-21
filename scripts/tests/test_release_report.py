#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit test per scripts/release-report.py.

Eseguire con: python3 -m unittest discover -s scripts/tests -v
Niente ISO vera: file finto + --pkglist, e parsing matrice TEST-PLAN.
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "release-report.py"
spec = importlib.util.spec_from_file_location("release_report", SCRIPT)
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)


class Parse(unittest.TestCase):
    def test_pkglist(self):
        self.assertEqual(rr.parse_pkglist("a 1-1\ntushios-welcome 0.3.0-3\n"),
                         {"a": "1-1", "tushios-welcome": "0.3.0-3"})

    def test_test_plan_matrix(self):
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d) / "TEST-PLAN.md"
            plan.write_text(
                "| ID | Esito | Note |\n|---|---|---|\n"
                "| T-LIVE-01 | NOT TESTED | VM smoke mai eseguita |\n"
                "| T-BUILD-01 | PASS | contenuto 11/11 |\n"
                "| T-INS-01 | da fare | non un esito: ignorata |\n")
            self.assertEqual(rr.parse_test_plan(plan), [
                ("T-LIVE-01", "NOT TESTED", "VM smoke mai eseguita"),
                ("T-BUILD-01", "PASS", "contenuto 11/11"),
            ])


class EndToEnd(unittest.TestCase):
    def test_report_from_fake_iso(self):
        with tempfile.TemporaryDirectory() as d:
            iso = Path(d) / "tushios-2026.12.20-120000-abc1234-x86_64.iso"
            iso.write_bytes(b"fake-iso" * 100)
            pkglist = Path(d) / "pkglist.txt"
            pkglist.write_text("linux-lts 6.18-1\ntushios-updater 0.2.0-1\n")
            out = subprocess.run(
                [sys.executable, str(SCRIPT), "--iso", str(iso),
                 "--pkglist", str(pkglist), "--no-test-plan",
                 "--hardware", "PC prova|GPU|FAIL|greeter core"],
                capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("**Build-id:** `2026.12.20-120000-abc1234`", out.stdout)
            self.assertIn("800 byte", out.stdout)
            self.assertIn("| tushios-updater | 0.2.0-1 |", out.stdout)
            self.assertIn("| PC prova | GPU | FAIL | greeter core |", out.stdout)
            self.assertIn("NOT TESTED", out.stdout)  # test assenti dichiarati

    def test_bad_hardware_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            iso = Path(d) / "x.iso"
            iso.write_bytes(b"x")
            out = subprocess.run(
                [sys.executable, str(SCRIPT), "--iso", str(iso),
                 "--hardware", "senza-esito"],
                capture_output=True, text=True)
            self.assertEqual(out.returncode, 2)


if __name__ == "__main__":
    unittest.main()
