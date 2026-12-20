#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test ricette/semaforo/analisi statica PE/auto-guarigione.

PE sintetici costruiti qui (header + import fabbricati), Wine e
winetricks finti: nessun download, nessuna GUI.
Eseguire con: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import struct
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "tushios-windows.py"
spec = importlib.util.spec_from_file_location("tushios_windows", SRC)
tw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tw)


def make_pe(imports=(), dotnet=False, marker=b"", is64=True) -> bytes:
    """PE minimo ma valido per il parser: 1 sezione .rdata con la
    tabella import (descrittori + nomi DLL) e header CLR opzionale."""
    pe_off = 0x80
    opt_size = 240 if is64 else 224
    sec_off = pe_off + 4 + 20 + opt_size
    raw_ptr = 0x200
    vaddr = 0x1000
    # Contenuto sezione: descrittori import (20B cad. + terminatore),
    # poi i nomi DLL.
    names_off = (len(imports) + 1) * 20
    section = bytearray()
    name_rvas = []
    cursor = names_off
    blobs = []
    for dll in imports:
        encoded = dll.encode() + b"\0"
        name_rvas.append(vaddr + cursor)
        blobs.append(encoded)
        cursor += len(encoded)
    for rva in name_rvas:
        section += struct.pack("<IIIII", 0, 0, 0, rva, 0)
    section += b"\0" * 20
    for blob in blobs:
        section += blob
    section += marker
    data = bytearray(raw_ptr + len(section))
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, pe_off)
    data[pe_off:pe_off + 4] = b"PE\0\0"
    coff = pe_off + 4
    struct.pack_into("<HHIIIHH", data, coff, 0x8664 if is64 else 0x14C,
                     1, 0, 0, 0, opt_size, 0)
    opt = coff + 20
    struct.pack_into("<H", data, opt, 0x20B if is64 else 0x10B)
    dirs = opt + (112 if is64 else 96)
    if imports:
        struct.pack_into("<II", data, dirs + 1 * 8, vaddr, names_off)
    if dotnet:
        struct.pack_into("<II", data, dirs + 14 * 8, vaddr, 72)
    data[sec_off:sec_off + 8] = b".rdata\0\0"
    struct.pack_into("<IIII", data, sec_off + 8, len(section), vaddr,
                     len(section), raw_ptr)
    data[raw_ptr:raw_ptr + len(section)] = section
    return bytes(data)


class RecipesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.bin = root / "bin"
        self.bin.mkdir()
        self.wt_log = root / "winetricks.log"
        fake_wt = ("#!/usr/bin/env python3\nimport os, sys\n"
                   f"open({str(self.wt_log)!r}, 'a')"
                   ".write(' '.join(sys.argv[1:]) + '\\n')\n")
        for name, body in (("winetricks", fake_wt),):
            tool = self.bin / name
            tool.write_text(body)
            tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
        self.old_env = dict(os.environ)
        os.environ["PATH"] = f"{self.bin}:{os.environ['PATH']}"
        data = root / "home" / ".local" / "share"
        self.paths = tw.Paths(
            base=data / "tushios-windows",
            applications_dir=data / "applications",
            desktop_dir=root / "home" / "Desktop",
            font_dirs=(root / "no-fonts",), dxvk_dirs=(root / "no-dxvk",),
            vkd3d_dirs=(root / "no-vkd3d",), mono_dirs=(root / "no-mono",),
            gecko_dirs=(root / "no-gecko",))
        self.downloads = root / "Downloads"
        self.downloads.mkdir(parents=True)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)
        self.tmp.cleanup()

    def installer(self, name, content=b"MZ finto"):
        path = self.downloads / name
        path.write_bytes(content)
        return path

    # ------------------------------------------------------ semaforo
    def test_ricetta_verde_non_testata_declassata_gialla(self):
        a = tw.assess_compatibility(
            self.installer("7z2409-x64.exe"), self.paths)
        self.assertEqual(a["recipe"]["id"], "7zip")
        self.assertEqual(a["light"], "yellow")   # tested=false: niente verde
        self.assertFalse(a["tested"])

    def test_rosso_noto_e_alternativa(self):
        a = tw.assess_compatibility(
            self.installer("OfficeSetup.exe"), self.paths)
        self.assertEqual(a["light"], "red")
        self.assertIn("LibreOffice", a["alternative_it"])
        title, text = tw.compat_dialog_text("Office", a)
        self.assertIn("quasi certamente", title)
        for gergo in ("dll", "DLL", "prefix", "winecfg", "kernel"):
            self.assertNotIn(gergo, title + text)

    def test_segnali_nome_rosso_giallo_sconosciuto(self):
        red = tw.assess_compatibility(
            self.installer("AvastAntivirusSetup.exe"), self.paths)
        self.assertEqual(red["light"], "red")
        arm = tw.assess_compatibility(
            self.installer("MioProgramma-arm64.exe"), self.paths)
        self.assertEqual(arm["light"], "red")
        yellow = tw.assess_compatibility(
            self.installer("OpenVPN-Setup.exe"), self.paths)
        self.assertEqual(yellow["light"], "yellow")
        unknown = tw.assess_compatibility(
            self.installer("GestionaleAziendale.exe"), self.paths)
        self.assertEqual(unknown["light"], "yellow")
        self.assertFalse(unknown["specific"])    # nessun dialogo modale

    def test_match_hash_sha256(self):
        content = make_pe(["kernel32.dll"])
        digest = hashlib.sha256(content).hexdigest()
        recipes = [{"id": "hash", "traffic_light": "yellow",
                    "match": {"patterns": ["programma.*\\.exe$"],
                              "sha256": [digest]}}]
        path = self.installer("Programma.exe", content)
        self.assertEqual(tw.match_recipe(path, recipes)["id"], "hash")
        other = self.installer("Programma2.exe", b"altro")
        self.assertIsNone(tw.match_recipe(other, recipes))

    def test_seed_valido_e_onesto(self):
        recipes = tw.load_recipes(self.paths)
        self.assertGreaterEqual(len(recipes), 20)
        for recipe in recipes:
            self.assertFalse(recipe.get("tested"),
                             f"{recipe['id']}: tested senza verifica VM")
            self.assertTrue(recipe.get("note_it"))
            self.assertTrue(recipe.get("source"))
            for action in recipe.get("actions", []):
                if action["type"] == "winetricks":
                    self.assertIn(action["verb"],
                                  tw.WINETRICKS_ALLOWLIST)

    # ------------------------------------------------------ analisi PE
    def test_parse_pe_import_dotnet_installer(self):
        path = self.installer(
            "GiocoSetup.exe",
            make_pe(["d3d11.dll", "VCRUNTIME140.dll", "kernel32.dll"],
                    marker=b"Nullsoft.NSIS"))
        analysis = tw.parse_pe(path)
        self.assertTrue(analysis["is64"])
        self.assertFalse(analysis["is_dotnet"])
        self.assertEqual(analysis["installer_type"], "nsis")
        self.assertIn("d3d11.dll", analysis["imports"])
        actions = tw.analysis_actions(analysis)
        self.assertIn({"type": "runtime", "name": "dxvk"}, actions)
        self.assertIn({"type": "winetricks", "verb": "vcrun2022",
                       "requires_network": True}, actions)

    def test_parse_pe_dotnet_e_msi_e_garbage(self):
        path = self.installer("AppDotNet.exe",
                              make_pe(["mscoree.dll"], dotnet=True))
        analysis = tw.parse_pe(path)
        self.assertTrue(analysis["is_dotnet"])
        self.assertIn({"type": "runtime", "name": "mono"},
                      tw.analysis_actions(analysis))
        msi = self.installer("App.msi", b"\xd0\xcf\x11\xe0" + b"\0" * 100)
        self.assertEqual(tw.parse_pe(msi)["installer_type"], "msi")
        junk = self.installer("Rotto.exe", b"non un pe")
        self.assertIsNone(tw.parse_pe(junk))     # fallback, niente crash
        self.assertEqual(tw.analysis_actions(None), [])

    def test_azioni_da_import_noti(self):
        analysis = {"imports": ["d3d12.dll", "msvcr120.dll",
                                "d3dx9_43.dll", "mfplat.dll"],
                    "is_dotnet": False}
        verbs = {a["verb"] for a in tw.analysis_actions(analysis)
                 if a["type"] == "winetricks"}
        self.assertEqual(verbs, {"vcrun2013", "d3dx9", "mf"})
        self.assertIn({"type": "runtime", "name": "vkd3d"},
                      tw.analysis_actions(analysis))

    # ------------------------------------------------------ azioni ricetta
    def test_apply_recipe_consenso_rete_e_allowlist(self):
        prefix = Path(self.tmp.name) / "prefix"
        prefix.mkdir()
        env = tw._wine_env(self.paths, prefix)
        recipe = {"id": "test", "actions": [
            {"type": "env", "vars": {"MIO_FLAG": "1", "bad-name": "x"}},
            {"type": "winetricks", "verb": "vcrun2022",
             "requires_network": True},
            {"type": "winetricks", "verb": "verbo-malevolo",
             "requires_network": True}]}
        # Senza consenso: niente download.
        got = tw.apply_recipe(self.paths, prefix, "test", recipe, env,
                              allow_network=False)
        self.assertEqual(got, {"MIO_FLAG": "1"})
        self.assertFalse(self.wt_log.exists())
        # Con consenso: solo il verbo consentito.
        tw.apply_recipe(self.paths, prefix, "test", recipe, env,
                        allow_network=True)
        self.assertEqual(self.wt_log.read_text().strip(), "-q vcrun2022")

    # ------------------------------------------------------ auto-guarigione
    def test_diagnosi_log_wine(self):
        text = ("err:module:import_dll Library VCRUNTIME140.dll "
                "(which is needed by L\"C:\\\\app.exe\") not found")
        self.assertEqual(tw.diagnose_wine_output(text),
                         [{"type": "winetricks", "verb": "vcrun2022",
                           "requires_network": True}])
        self.assertEqual(tw.diagnose_wine_output("tutto bene"), [])
        self.assertEqual(
            tw.diagnose_wine_output("unimplemented function foo"), [])

    def test_auto_guarigione_riprova_e_anti_loop(self):
        prefix = Path(self.tmp.name) / "prefix"
        prefix.mkdir()
        env = tw._wine_env(self.paths, prefix)
        calls = []

        class Result:
            def __init__(self, rc, err=""):
                self.returncode, self.stdout, self.stderr = rc, "", err

        def flaky_run(cmd, env=None, **kwargs):
            if "winetricks" in cmd[0]:
                return Result(0)
            calls.append(cmd)
            if len(calls) < 2:
                return Result(1, "Library VCRUNTIME140.dll not found")
            return Result(0)

        messages = []
        result, applied = tw.run_with_self_healing(
            self.paths, prefix, "app", ["wine", "app.exe"], env,
            allow_network=True, progress=messages.append, run=flaky_run)
        self.assertEqual(result.returncode, 0)
        # Stesso fix mai due volte: 1 correzione, poi si arrende al 3°.
        self.assertEqual(len(applied), 1)
        self.assertEqual(len(calls), 2)
        self.assertTrue(any("sistemando" in m for m in messages))

    def test_auto_guarigione_max_tentativi(self):
        prefix = Path(self.tmp.name) / "prefix"
        prefix.mkdir()
        env = tw._wine_env(self.paths, prefix)
        errors = iter([
            "Library VCRUNTIME140.dll not found",
            "Library MSVCR120.dll not found",
            "Library D3DX9_43.dll not found",
            "Library MFPLAT.dll not found"])

        class Result:
            def __init__(self, rc, err=""):
                self.returncode, self.stdout, self.stderr = rc, "", err

        def always_fail(cmd, env=None, **kwargs):
            if "winetricks" in cmd[0]:
                return Result(0)
            return Result(1, next(errors))

        result, applied = tw.run_with_self_healing(
            self.paths, prefix, "app", ["wine", "app.exe"], env,
            allow_network=True, run=always_fail)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(applied), 2)        # 3 tentativi totali


if __name__ == "__main__":
    unittest.main()
