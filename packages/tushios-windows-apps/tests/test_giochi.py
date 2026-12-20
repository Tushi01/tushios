#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test supporto giochi GE-Proton (S1): pin, download verificato con
archivio finto piccolo, estrazione sicura, Steam, motore gioco con
umu-run finto. Nessun download vero, nessuna GUI."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parent.parent / "tushios-windows.py"
spec = importlib.util.spec_from_file_location("tushios_windows", SRC)
tw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tw)

FAKE_UMU = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
prefix = Path(os.environ["WINEPREFIX"])
target = Path(sys.argv[-1])
record = os.environ.get("FAKE_UMU_RECORD")
if record:
    Path(record).write_text(
        f"{os.environ.get('PROTONPATH')}|{os.environ.get('GAMEID')}|"
        f"{target}")
if "drive_c" in target.parts:      # avvio gioco installato
    sys.exit(int(os.environ.get("FAKE_LAUNCH_RC", "0")))
app = prefix / "pfx" / "drive_c" / "Program Files" / "SuperGame"
app.mkdir(parents=True, exist_ok=True)
(app / "SuperGame.exe").write_bytes(b"MZ" + b"\0" * 2048)
'''


def make_tar(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class GiochiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.steam = root / "Steam"
        self.steam.mkdir()
        self.paths = tw.Paths(base=root / "data",
                              applications_dir=root / "applications",
                              desktop_dir=root / "Desktop",
                              steam_dirs=(self.steam,))
        self.bin = root / "bin"
        self.bin.mkdir()
        umu = self.bin / "umu-run"
        umu.write_text(FAKE_UMU)
        umu.chmod(umu.stat().st_mode | stat.S_IEXEC)
        fake_wine = ("#!/usr/bin/env python3\nimport os,sys\n"
                     "from pathlib import Path\n"
                     "prefix=Path(os.environ['WINEPREFIX'])\n"
                     "app=prefix/'drive_c'/'Program Files'/'SuperGame'\n"
                     "app.mkdir(parents=True,exist_ok=True)\n"
                     "(app/'SuperGame.exe').write_bytes(b'MZ'+b'\\0'*2048)\n")
        for tool in ("wine", "wineboot"):
            f = self.bin / tool
            f.write_text(fake_wine)
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
        self.old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{self.bin}:{self.old_path}"

    def tearDown(self):
        os.environ["PATH"] = self.old_path
        self.tmp.cleanup()

    def fake_download(self, payload: bytes):
        """Patcha pin dimensione/sha512 sull'archivio finto e ritorna opener."""
        patchers = [
            mock.patch.object(tw, "GE_PROTON_SIZE", len(payload)),
            mock.patch.object(tw, "GE_PROTON_SHA512",
                              hashlib.sha512(payload).hexdigest()),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        return lambda request, timeout=60: io.BytesIO(payload)

    # ---------------------------------------------------------- pin
    def test_pin_e_11_18_mai_offerta(self):
        self.assertEqual(tw.GE_PROTON_VERSION, "GE-Proton11-19")
        self.assertIn("GE-Proton11-19", tw.GE_PROTON_URL)
        self.assertNotIn("11-18", tw.GE_PROTON_URL)
        self.assertIn("GE-Proton11-18", tw.GE_PROTON_BLOCKED)
        self.assertEqual(tw.GE_PROTON_SIZE, 599002993)
        self.assertEqual(len(tw.GE_PROTON_SHA512), 128)

    def test_resolve_engine(self):
        auto = {"game_mode": "auto"}
        self.assertEqual(tw.resolve_engine(
            None, None, None, "Super Game", None, auto), "gioco")
        self.assertEqual(tw.resolve_engine(
            None, None, None, "Editor", None, auto), "standard")
        self.assertEqual(tw.resolve_engine(
            None, None, {"engine": "gioco"}, "Editor", None, auto),
            "gioco")
        self.assertEqual(tw.resolve_engine(
            None, None, None, "Super Game", None,
            {"game_mode": "never"}), "standard")
        self.assertEqual(tw.resolve_engine(
            "gioco", None, None, "Editor", None,
            {"game_mode": "never"}), "gioco")
        self.assertEqual(tw.resolve_engine(
            None, {"engine": "gioco"}, None, "Editor", None, auto),
            "gioco")
        self.assertEqual(tw.resolve_engine(
            None, None, None, "Editor",
            {"imports": ["d3d12.dll"]}, auto), "gioco")

    # ------------------------------------------------------ download
    def test_download_verificato_e_collegamento_steam(self):
        payload = make_tar({f"{tw.GE_PROTON_VERSION}/proton": b"#!/bin/sh\n",
                            f"{tw.GE_PROTON_VERSION}/files/x": b"x"})
        messages = []
        result = tw.ensure_ge_proton(self.paths, progress=messages.append,
                                     opener=self.fake_download(payload))
        self.assertTrue((result / "proton").is_file())
        marker = json.loads((result / ".tushios-proton.json").read_text())
        self.assertEqual(marker["version"], "GE-Proton11-19")
        link = self.steam / "compatibilitytools.d" / "GE-Proton11-19"
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.resolve(), result.resolve())
        self.assertTrue(any("600 MB" in m for m in messages))
        # Seconda volta: nessun download.
        def boom(request, timeout=60):
            raise AssertionError("non deve scaricare di nuovo")
        self.assertEqual(tw.ensure_ge_proton(self.paths, opener=boom),
                         result)

    def test_download_corrotto_scartato(self):
        payload = make_tar({f"{tw.GE_PROTON_VERSION}/proton": b"x"})
        opener = self.fake_download(payload)
        with mock.patch.object(tw, "GE_PROTON_SHA512", "0" * 128):
            with self.assertRaises(tw.FriendlyError) as ctx:
                tw.ensure_ge_proton(self.paths, opener=opener)
        self.assertIn("non è integro", ctx.exception.title)
        self.assertFalse(self.paths.ge_proton_dir.exists())

    def test_archivio_con_traversal_o_versione_ritirata_scartato(self):
        for members in ({"../evil": b"x",
                         f"{tw.GE_PROTON_VERSION}/proton": b"x"},
                        {"GE-Proton11-18/proton": b"x"}):
            payload = make_tar(members)
            with self.assertRaises(tw.FriendlyError):
                tw.ensure_ge_proton(self.paths,
                                    opener=self.fake_download(payload))
            self.assertFalse(self.paths.ge_proton_dir.exists())
            self.assertFalse((Path(self.tmp.name) / "evil").exists())

    def test_11_18_su_disco_ignorata_e_segnalata(self):
        blocked = (self.steam / "compatibilitytools.d" / "GE-Proton11-18")
        blocked.mkdir(parents=True)
        status = tw.proton_status(self.paths)
        self.assertFalse(status["installed"])
        self.assertEqual(status["blocked_found"], ["GE-Proton11-18"])
        report = "\n".join(tw.check_report(self.paths))
        self.assertIn("ritirata", report)
        self.assertIn("non verrà usata", report)

    def test_rimozione_toglie_anche_collegamento_steam(self):
        payload = make_tar({f"{tw.GE_PROTON_VERSION}/proton": b"x"})
        tw.ensure_ge_proton(self.paths, opener=self.fake_download(payload))
        self.assertTrue(tw.remove_ge_proton(self.paths))
        self.assertFalse(self.paths.ge_proton_dir.exists())
        self.assertFalse(
            (self.steam / "compatibilitytools.d"
             / "GE-Proton11-19").exists())

    # --------------------------------------------------- motore gioco
    def install_game(self, name="Super Game Setup.exe", **kwargs):
        source = Path(self.tmp.name) / name
        source.write_bytes(b"MZ" + b"\0" * 4096)
        kwargs.setdefault("ensure_proton", lambda paths, progress=None: (
            (paths.ge_proton_dir.mkdir(parents=True, exist_ok=True),
             (paths.ge_proton_dir / "proton").write_text("x"),
             paths.ge_proton_dir)[2]))
        return tw.install_app(source, self.paths,
                              confirm_trust=lambda: True, **kwargs)

    def test_installazione_gioco_automatica_e_avvio_umu(self):
        entry = self.install_game()
        self.assertEqual(entry["engine"], "gioco")
        self.assertIn("/pfx/drive_c/", entry["exe"])
        record = Path(self.tmp.name) / "record.txt"
        os.environ["FAKE_UMU_RECORD"] = str(record)
        try:
            tw.launch_app(entry["slug"], self.paths)
        finally:
            os.environ.pop("FAKE_UMU_RECORD", None)
        protonpath, gameid, _target = record.read_text().split("|")
        self.assertTrue(protonpath.endswith("GE-Proton11-19"))
        self.assertEqual(gameid, "umu-default")

    def test_avvio_gioco_senza_supporto_scaricato_errore_umano(self):
        entry = self.install_game()
        tw.remove_ge_proton(self.paths)
        with self.assertRaises(tw.FriendlyError) as ctx:
            tw.launch_app(entry["slug"], self.paths)
        self.assertIn("supporto giochi avanzato", ctx.exception.title)
        self.assertIn("Programmi Windows", ctx.exception.advice)

    def test_preferenza_never_e_cambio_motore_bloccato(self):
        tw.save_settings(self.paths, {"game_mode": "never"})
        self.assertEqual(tw.load_settings(self.paths)["game_mode"], "never")
        entry = self.install_game(engine="gioco")   # esplicito vince
        self.assertEqual(entry["engine"], "gioco")
        with self.assertRaises(tw.FriendlyError) as ctx:
            self.install_game(engine="standard")
        self.assertIn("altra modalità", ctx.exception.title)


    def test_download_fallito_ripiega_in_modalita_normale(self):
        def broken(paths, progress=None):
            raise tw.translate_error("proton-download-failed")
        entry = self.install_game(ensure_proton=broken)
        self.assertEqual(entry["engine"], "standard")
        self.assertNotIn("/pfx/", entry["exe"])
        with self.assertRaises(tw.FriendlyError):
            self.install_game(name="Altro Game Setup.exe",
                              ensure_proton=broken, engine="gioco")


if __name__ == "__main__":
    unittest.main()
