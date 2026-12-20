#!/usr/bin/env python3
"""Test di tushios-gaming: logica pura + helper con mock.

Gira ovunque (niente PyQt6, niente root, niente pacman/flatpak veri,
niente rete): ogni comando esterno è iniettato come mock.
    python3 -m unittest discover -s packages/tushios-gaming/tests -v
La GUI vera e l'installazione vera su GPU Vulkan sono un gate
hardware (docs/GAMING.md), non dimostrabili qui.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import unittest.mock
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_module(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


g = load_module("tushios_gaming", ROOT / "tushios-gaming.py")
helper = load_module("tushios_gaming_helper",
                     ROOT / "files" / "tushios-gaming-helper")


def proc(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


SI = {
    "steam": """Repository      : multilib
Name            : steam
Version         : 1.0.0.87-3
Download Size   : 19.43 MiB
Installed Size  : 19.53 MiB
Depends On      : lib32-glibc>=2.38  vulkan-driver  curl
""",
    "lib32-glibc": """Repository      : multilib
Name            : lib32-glibc
Version         : 2.42-1
Download Size   : 5.00 MiB
Installed Size  : 20.00 MiB
Depends On      : None
""",
    "curl": """Repository      : core
Name            : curl
Version         : 8.0-1
Download Size   : 1.00 MiB
Installed Size  : 2.00 MiB
Depends On      : None
""",
    "lutris": """Repository      : extra
Name            : lutris
Version         : 0.5.23-2
Download Size   : 2.46 MiB
Installed Size  : 14.18 MiB
Depends On      : curl
""",
    "gamemode": """Repository      : extra
Name            : gamemode
Version         : 1.8.2-3
Download Size   : 78.81 KiB
Installed Size  : 284.34 KiB
Depends On      : None
""",
    "lib32-gamemode": """Repository      : multilib
Name            : lib32-gamemode
Version         : 1.8.2-1
Download Size   : 10.07 KiB
Installed Size  : 31.10 KiB
Depends On      : None
""",
}


class FakeSystem:
    """Mock di pacman/flatpak/lspci/gamemoded/tushios-windows."""

    def __init__(self, installed=(), flatpak_apps=(), flathub=True,
                 heroic_on_flathub=True, gamemode_active=False):
        self.installed = set(installed)
        self.flatpak_apps = set(flatpak_apps)
        self.flathub = flathub
        self.heroic_on_flathub = heroic_on_flathub
        self.gamemode_active = gamemode_active
        self.calls = []
        self.tools = {"pacman": "/usr/bin/pacman",
                      "flatpak": "/usr/bin/flatpak",
                      "pkexec": "/usr/bin/pkexec",
                      "lspci": "/usr/bin/lspci"}

    def which(self, name):
        return self.tools.get(name)

    def run(self, argv, timeout=30):
        self.calls.append(list(argv))
        tool = Path(argv[0]).name
        if tool == "lspci":
            return proc(0, LSPCI)
        if tool == "pacman":
            if argv[1] == "-Qq":
                return proc(0, "\n".join(sorted(self.installed)))
            if argv[1] == "-Q":
                pkgs = argv[3:]
                return proc(0 if all(p in self.installed for p in pkgs)
                            else 1)
            if argv[1] == "-Si":
                pkg = argv[3]
                return proc(0, SI[pkg]) if pkg in SI else proc(1)
        if tool == "flatpak":
            if argv[1] == "remotes":
                return proc(0, "flathub\n" if self.flathub else "")
            if argv[1] == "list":
                return proc(0, "\n".join(sorted(self.flatpak_apps)))
            if argv[1] == "remote-info":
                if not self.heroic_on_flathub:
                    return proc(1, err="error: No such ref")
                return proc(0, "Heroic Games Launcher\n"
                               "        Version: 2.18.1\n"
                               "       Download: 120.5 MB\n"
                               "      Installed: 350.2 MB\n")
        if tool == "gamemoded":
            return proc(0, "gamemode is active\n"
                        if self.gamemode_active
                        else "gamemode is inactive\n")
        if tool == "tushios-windows":
            return proc(0, "Supporto giochi avanzato: GE-Proton11-19 "
                           "pronto\nCollegato a Steam: sì\n")
        return proc(1)


LSPCI = """00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-P GT2 [Iris Xe Graphics] [8086:46a6] (rev 0c)
\tSubsystem: Lenovo Device [17aa:22a0]
\tKernel driver in use: i915
01:00.0 3D controller [0302]: NVIDIA Corporation GA106M [GeForce RTX 3060 Mobile / Max-Q] [10de:2560] (rev a1)
\tKernel driver in use: nvidia
00:1f.3 Audio device [0403]: Intel Corporation Alder Lake PCH-P High Definition Audio Controller [8086:51c8] (rev 01)
\tKernel driver in use: snd_hda_intel
"""


class Gpu(unittest.TestCase):
    def test_parse_lspci_ibrida(self):
        gpus = g.parse_lspci(LSPCI)
        self.assertEqual(len(gpus), 2)          # audio escluso
        self.assertEqual(gpus[0]["vendor"], "Intel")
        self.assertEqual(gpus[0]["model"], "Iris Xe Graphics")
        self.assertEqual(gpus[0]["driver"], "i915")
        self.assertEqual(gpus[1]["vendor"], "NVIDIA")
        self.assertIn("RTX 3060", gpus[1]["model"])
        self.assertEqual(gpus[1]["driver"], "nvidia")

    def test_sys_drm_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            dev = Path(td) / "card0" / "device"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text("0x1002\n")
            (dev / "device").write_text("0x73ff\n")
            (Path(td) / "card0-HDMI-A-1").mkdir()
            gpus = g.parse_sys_drm(Path(td))
            self.assertEqual(len(gpus), 1)
            self.assertEqual(gpus[0]["vendor"], "AMD")

    def test_vulkan_hardware_vs_software(self):
        with tempfile.TemporaryDirectory() as td:
            icd = Path(td)
            (icd / "radeon_icd.x86_64.json").write_text(json.dumps(
                {"ICD": {"library_path": "/usr/lib/libvulkan_radeon.so"}}))
            (icd / "lvp_icd.x86_64.json").write_text(json.dumps(
                {"ICD": {"library_path": "/usr/lib/libvulkan_lvp.so"}}))
            st = g.vulkan_status(icd, which=lambda n: None)
            self.assertEqual(st["level"], "hardware")
            (icd / "radeon_icd.x86_64.json").unlink()
            st = g.vulkan_status(icd, which=lambda n: None)
            self.assertEqual(st["level"], "software")
            self.assertIn("macchina virtuale", st["text"])
            st = g.vulkan_status(icd / "inesistente",
                                 which=lambda n: None)
            self.assertEqual(st["level"], "assente")

    def test_nvidia_senza_vulkan_avvisa_driver(self):
        fake = FakeSystem()
        with tempfile.TemporaryDirectory() as td:
            report = g.gpu_report(fake.run, fake.which,
                                  icd_dir=Path(td))
        self.assertTrue(any("driver NVIDIA opzionale" in n
                            for n in report["notes"]))


class Availability(unittest.TestCase):
    def test_steam_disponibile_con_stima_dipendenze(self):
        fake = FakeSystem(installed={"curl"})   # curl già presente
        st = g.app_status("steam", fake.run, fake.which)
        self.assertTrue(st["available"])
        self.assertFalse(st["installed"])
        self.assertEqual(st["version"], "1.0.0.87-3")
        # steam 19.43 + lib32-glibc 5.00 MiB; curl escluso (presente),
        # vulkan-driver virtuale saltato senza crash.
        self.assertAlmostEqual(st["download_bytes"],
                               (19.43 + 5.00) * 1024**2, delta=1024)

    def test_pacchetto_assente_dai_repo_non_si_propone(self):
        fake = FakeSystem()
        orig = dict(SI)
        SI.pop("steam")
        try:
            st = g.app_status("steam", fake.run, fake.which)
        finally:
            SI.update(orig)
        self.assertFalse(st["available"])
        self.assertIn("multilib", st["problem"])
        self.assertIn("Non installo niente alla cieca", st["problem"])

    def test_heroic_da_flathub_non_da_arch(self):
        fake = FakeSystem()
        st = g.app_status("heroic", fake.run, fake.which)
        self.assertTrue(st["available"])
        self.assertEqual(st["download_bytes"], int(120.5 * 1000**2))
        self.assertIn("Flathub", st["source"])
        # mai un pacman -Si heroic: non è nei repo Arch
        self.assertFalse(any("heroic" in c for c in fake.calls
                             if Path(c[0]).name == "pacman"))

    def test_heroic_flathub_non_pronto(self):
        fake = FakeSystem(flathub=False)
        st = g.app_status("heroic", fake.run, fake.which)
        self.assertFalse(st["available"])
        self.assertIn("Flathub non è ancora pronto", st["problem"])

    def test_gia_installato(self):
        fake = FakeSystem(installed={"steam"})
        st = g.app_status("steam", fake.run, fake.which)
        self.assertTrue(st["installed"])


class Install(unittest.TestCase):
    def test_comandi_esatti_allowlist(self):
        fake = FakeSystem()
        self.assertEqual(g.install_command("steam", fake.which),
                         ["/usr/bin/pkexec", g.HELPER, "install", "steam"])
        self.assertEqual(g.install_command("heroic", fake.which),
                         ["/usr/bin/flatpak", "install", "--system",
                          "-y", "flathub", g.HEROIC_ID])

    def test_dry_run_non_esegue(self):
        fake = FakeSystem()
        streamed = []
        result = g.install_app(
            "lutris", dry_run=True, run=fake.run, which=fake.which,
            free_bytes=100 * 1024**3,
            stream=lambda c: streamed.append(c) or (0, ""))
        self.assertEqual(result["result"], "dry-run")
        self.assertEqual(streamed, [])
        self.assertIn("Download stimato", result["confirmation"])
        self.assertIn("aggiorna anche tutto il sistema",
                      result["confirmation"])
        self.assertIn("password di amministratore",
                      result["confirmation"])

    def test_conferma_negata_nessuna_modifica(self):
        fake = FakeSystem()
        result = g.install_app(
            "steam", confirm=lambda text: False, run=fake.run,
            which=fake.which, free_bytes=100 * 1024**3,
            stream=lambda c: self.fail("non deve eseguire"))
        self.assertEqual(result["result"], "cancelled")

    def test_installazione_ok_e_gia_installato(self):
        fake = FakeSystem()
        seen = []
        result = g.install_app(
            "gamemode", confirm=lambda text: True, run=fake.run,
            which=fake.which, free_bytes=100 * 1024**3,
            stream=lambda c: seen.append(c) or (0, ""))
        self.assertEqual(result["result"], "installed")
        self.assertEqual(seen[0][-1], "gamemode")
        fake2 = FakeSystem(installed={"steam"})
        result = g.install_app("steam", run=fake2.run,
                               which=fake2.which,
                               stream=lambda c: self.fail("già installato"))
        self.assertEqual(result["result"], "already-installed")

    def test_disco_insufficiente_blocca_prima(self):
        fake = FakeSystem()
        with self.assertRaises(g.FriendlyError) as ctx:
            g.install_app("steam", confirm=lambda t: True,
                          run=fake.run, which=fake.which,
                          free_bytes=10 * 1024**2,
                          stream=lambda c: self.fail("disco pieno"))
        self.assertIn("Spazio sul disco insufficiente", str(ctx.exception))

    def test_id_fuori_catalogo_rifiutato(self):
        with self.assertRaises(g.FriendlyError):
            g.install_app("pacchetto-a-caso", dry_run=True)

    def test_errori_italiani(self):
        cases = [
            (126, "", "annullata"),
            (1, "error: unable to lock database", "già in corso"),
            (1, "error: target not found: steam", "multilib"),
            (1, "error: failed retrieving file", "connessione è caduta"),
            (1, "No space left on device", "Spazio sul disco esaurito"),
            (1, "error: Remote flathub not found", "Flathub"),
            (1, "boh", "non è andata a buon fine"),
        ]
        for rc, out, needle in cases:
            self.assertIn(needle,
                          g.translate_install_error("steam", rc, out),
                          (rc, out))


class Helper(unittest.TestCase):
    def test_allowlist_e_syu_completo(self):
        self.assertEqual(
            helper.install_command("steam"),
            ["/usr/bin/pacman", "-Syu", "--needed", "--noconfirm",
             "--", "steam"])
        self.assertEqual(helper.install_command("gamemode")[-2:],
                         ["gamemode", "lib32-gamemode"])
        self.assertNotIn("heroic", helper.ALLOWLIST)  # Flatpak, non root

    def test_uso_errato_e_non_root(self):
        self.assertEqual(helper.main(["install", "rm-rf"]), 2)
        self.assertEqual(helper.main(["install"]), 2)
        self.assertEqual(helper.main(["esegui", "steam"]), 2)
        if os.geteuid() != 0:
            self.assertEqual(helper.main(["install", "steam"]), 6)

    def test_override_test_guardati_da_pkexec(self):
        env = {"TUSHIOS_GAMING_TEST": "1",
               "TUSHIOS_GAMING_PACMAN": "/bin/true"}
        with unittest.mock.patch.dict(os.environ, env):
            os.environ.pop("PKEXEC_UID", None)
            self.assertEqual(helper._test_overrides()["pacman"],
                             "/bin/true")
            with unittest.mock.patch.dict(os.environ,
                                          {"PKEXEC_UID": "1000"}):
                self.assertEqual(helper._test_overrides(), {})


class GameModeAndProton(unittest.TestCase):
    def test_wrap_con_e_senza_gamemode(self):
        argv, warn = g.wrap_launch(["steam"], which=lambda n:
                                   "/usr/bin/gamemoderun")
        self.assertEqual(argv, ["/usr/bin/gamemoderun", "steam"])
        self.assertIsNone(warn)
        argv, warn = g.wrap_launch(["steam"], which=lambda n: None)
        self.assertEqual(argv, ["steam"])       # parte lo stesso
        self.assertIn("avvio normale", warn)
        argv, _ = g.wrap_launch(["steam"], use_gamemode=False,
                                which=lambda n: "/usr/bin/gamemoderun")
        self.assertEqual(argv, ["steam"])

    def test_stato_gamemode(self):
        fake = FakeSystem(gamemode_active=True)
        fake.tools["gamemoderun"] = "/usr/bin/gamemoderun"
        fake.tools["gamemoded"] = "/usr/bin/gamemoded"
        st = g.gamemode_status(fake.run, fake.which)
        self.assertTrue(st["available"])
        self.assertTrue(st["active"])
        st = g.gamemode_status(fake.run, lambda n: None)
        self.assertFalse(st["available"])

    def test_ge_proton_da_cli_canonica(self):
        fake = FakeSystem()
        fake.tools["tushios-windows"] = "/usr/bin/tushios-windows"
        st = g.ge_proton_status(run=fake.run, which=fake.which)
        self.assertTrue(st["installed"])
        self.assertEqual(st["version"], "GE-Proton11-19")
        self.assertTrue(st["steam_linked"])

    def test_ge_proton_fallback_filesystem_sola_lettura(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            proton = (home / ".local/share/tushios-windows/proton"
                      / "GE-Proton11-19")
            proton.mkdir(parents=True)
            (proton / "proton").write_text("#!/bin/sh\n")
            st = g.ge_proton_status(home=home, which=lambda n: None)
            self.assertTrue(st["installed"])
            self.assertEqual(st["version"], "GE-Proton11-19")
            # niente creato/modificato: solo lettura
            st = g.ge_proton_status(home=home / "vuota",
                                    which=lambda n: None)
            self.assertFalse(st["installed"])
            self.assertFalse((home / "vuota").exists())


class Packaging(unittest.TestCase):
    def test_file_pacchetto_e_niente_preinstallato(self):
        for name in ("tushios-gaming.py", "tushios-gaming.desktop",
                     "PKGBUILD", "README.md",
                     "files/tushios-gaming-helper",
                     "files/org.tushios.gaming.policy"):
            self.assertTrue((ROOT / name).is_file(), name)
        pkgbuild = (ROOT / "PKGBUILD").read_text()
        # Steam/Heroic/Lutris/GameMode mai dipendenze (preinstallati):
        # al massimo optdepends informativi.
        depends = pkgbuild.split("depends=(")[1].split(")")[0]
        for pkg in ("steam", "lutris", "gamemode", "heroic"):
            self.assertNotIn(pkg, depends)
        desktop = (ROOT / "tushios-gaming.desktop").read_text()
        self.assertIn("Exec=tushios-gaming", desktop)
        self.assertIn("Categories=Game;", desktop)
        policy = (ROOT / "files/org.tushios.gaming.policy").read_text()
        self.assertIn("org.tushios.gaming", policy)
        self.assertIn("auth_admin_keep", policy)
        self.assertNotIn("<allow_active>yes</allow_active>", policy)

    def test_nessun_kill_a_sorpresa_nel_codice(self):
        src = (ROOT / "tushios-gaming.py").read_text() + \
            (ROOT / "files/tushios-gaming-helper").read_text()
        for forbidden in ("pkill", "killall", "os.kill", "SIGKILL",
                          "shell=True"):
            self.assertNotIn(forbidden, src)

    def test_cli_check_e_version(self):
        self.assertEqual(g.main(["--version"]), 0)
        self.assertEqual(g.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
