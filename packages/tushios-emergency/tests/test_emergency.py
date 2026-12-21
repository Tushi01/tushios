#!/usr/bin/env python3
"""Test di TushiOS Emergenza: logica pura + helper con mock su host.

Nessun disco vero viene toccato: lsblk/mount/umount/arch-chroot/
cryptsetup sono script mock generati in una directory temporanea;
mount "monta" copiando una fixture, arch-chroot registra gli argv.
Così si verificano rilevamento, costruzione comandi, conferme e
injection safety senza hardware. Il gate vero (boot rotto, LUKS,
dual-boot) resta da fare su VM/hardware: docs/EMERGENCY-MODE.md.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG))
import emergency_core as core  # noqa: E402

HELPER = PKG / "files" / "tushios-emergency-helper"
MOUNT_BASE = Path("/tmp/tushios-emergency-test")

LSBLK = {"blockdevices": [
    {"name": "sda", "path": "/dev/sda", "type": "disk", "fstype": None,
     "label": None, "uuid": None, "size": "256G", "mountpoints": [None],
     "pkname": None, "children": [
         {"name": "sda1", "path": "/dev/sda1", "type": "part",
          "fstype": "vfat", "label": "ESP", "uuid": "1234-ABCD",
          "size": "512M", "mountpoints": [None], "pkname": "sda"},
         {"name": "sda2", "path": "/dev/sda2", "type": "part",
          "fstype": "btrfs", "label": None, "uuid": "root-uuid-1",
          "size": "200G", "mountpoints": [None], "pkname": "sda"},
         {"name": "sda3", "path": "/dev/sda3", "type": "part",
          "fstype": "ntfs", "label": "Windows", "uuid": "win-uuid",
          "size": "50G", "mountpoints": [None], "pkname": "sda"},
     ]},
    {"name": "sdb1", "path": "/dev/sdb1", "type": "part",
     "fstype": "ext4", "label": None, "uuid": "arch-uuid",
     "size": "100G", "mountpoints": [None], "pkname": "sdb"},
    {"name": "sdc1", "path": "/dev/sdc1", "type": "part",
     "fstype": "crypto_LUKS", "label": None,
     "uuid": "luks-uuid-1234", "size": "500G",
     "mountpoints": [None], "pkname": "sdc"},
    {"name": "sdd1", "path": "/dev/sdd1", "type": "part",
     "fstype": "btrfs", "label": None, "uuid": "live-uuid",
     "size": "8G", "mountpoints": [None], "pkname": "sdd"},
]}

MOCK_MOUNT = """#!/usr/bin/env python3
import json, os, shutil, sys
args = sys.argv[1:]
with open(os.environ["MOCK_LOG"], "a") as fh:
    fh.write(json.dumps({"bin": "mount", "argv": args}) + "\\n")
opts = args[args.index("-o") + 1] if "-o" in args else ""
device, target = args[-2], args[-1]
subvol = ""
for opt in opts.split(","):
    if opt.startswith("subvol="):
        subvol = opt[len("subvol="):].lstrip("/")
fixtures = json.load(open(os.environ["MOCK_FIXTURES"]))
src = fixtures.get(device + "|" + subvol) or fixtures.get(device + "|")
os.makedirs(target, exist_ok=True)
if src and os.path.isdir(src):
    shutil.copytree(src, target, dirs_exist_ok=True, symlinks=True)
"""

MOCK_RECORD = """#!/usr/bin/env python3
import json, os, sys
data = sys.stdin.read() if os.environ.get("MOCK_READ_STDIN") else ""
with open(os.environ["MOCK_LOG"], "a") as fh:
    fh.write(json.dumps({"bin": os.path.basename(sys.argv[0]),
                         "argv": sys.argv[1:], "stdin": data}) + "\\n")
sys.exit(int(os.environ.get("MOCK_RC_" + os.path.basename(sys.argv[0])
                            .upper().replace("-", "_"), "0")))
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CoreTest(unittest.TestCase):
    def test_os_release_and_tushios(self):
        osr = core.parse_os_release(
            'NAME="TushiOS"\nID=tushios\nPRETTY_NAME="TushiOS 0.1"\n'
            'EVIL=$(rm -rf /)\nbad line\n')
        self.assertTrue(core.is_tushios(osr))
        self.assertEqual(osr["PRETTY_NAME"], "TushiOS 0.1")
        self.assertFalse(core.is_tushios({"ID": "arch"}))

    def test_lsblk_candidates_exclude_live_and_windows(self):
        devices = core.parse_lsblk_json(json.dumps(LSBLK))
        cands = [d["path"] for d in core.candidate_roots(
            devices, {"/dev/sdd1"})]
        self.assertEqual(cands, ["/dev/sda2", "/dev/sdb1"])
        self.assertEqual(
            [d["path"] for d in core.locked_volumes(devices)],
            ["/dev/sdc1"])
        self.assertEqual(core.parent_disk("/dev/sda2", devices),
                         "/dev/sda")

    def test_device_validation_injection(self):
        for bad in ("/dev/sda2; rm -rf /", "/dev/sda2 && id",
                    "/dev/../etc/passwd", "sda2", "/dev/sda2\nid",
                    "/dev/$(id)", "", None, "/dev/sda2|cat"):
            self.assertFalse(core.valid_device_path(bad), bad)
        for good in ("/dev/sda2", "/dev/nvme0n1p2",
                     "/dev/mapper/tushios-emergency-abc123"):
            self.assertTrue(core.valid_device_path(good), good)

    def test_snapshot_and_user_validation(self):
        self.assertEqual(core.valid_snapshot_number("42"), 42)
        for bad in ("0", "-1", "1;id", "1.5", "", None, True, 1000000):
            self.assertIsNone(core.valid_snapshot_number(bad), bad)
        self.assertTrue(core.valid_username("tushi"))
        for bad in ("root", "../tushi", "Tushi", "a b", "a;id", ""):
            self.assertFalse(core.valid_username(bad), bad)

    def test_fstab_and_plan_mounts_btrfs(self):
        entries = core.parse_fstab(
            "UUID=root-uuid-1 / btrfs subvol=/@,compress=zstd:1 0 0\n"
            "UUID=root-uuid-1 /home btrfs subvol=/@home 0 0\n"
            "UUID=root-uuid-1 /.snapshots btrfs subvol=/@snapshots 0 0\n"
            "UUID=1234-ABCD /boot/efi vfat umask=0077 0 2\n")
        devices = core.parse_lsblk_json(json.dumps(LSBLK))
        install = {"device": "/dev/sda2", "fstype": "btrfs",
                   "fstab": entries}
        steps = core.plan_mounts(install, devices, writable=True)
        self.assertEqual([s["role"] for s in steps],
                         ["root", "home", "snapshots", "esp"])
        self.assertIn("subvol=@", steps[0]["options"])
        self.assertIn("rw", steps[0]["options"])
        ro = core.plan_mounts(install, devices, writable=False)
        self.assertIn("ro", ro[0]["options"])
        self.assertNotIn("rw", ro[0]["options"])

    def test_plan_mounts_ext4_separate_home(self):
        entries = core.parse_fstab(
            "UUID=a / ext4 defaults 0 1\n"
            "UUID=root-uuid-1 /home ext4 defaults 0 2\n")
        devices = core.parse_lsblk_json(json.dumps(LSBLK))
        install = {"device": "/dev/sdb1", "fstype": "ext4",
                   "fstab": entries}
        steps = core.plan_mounts(install, devices, writable=True)
        self.assertEqual([(s["role"], s["device"]) for s in steps],
                         [("root", "/dev/sdb1"), ("home", "/dev/sda2")])

    def test_passwd_users(self):
        users = core.parse_passwd_users(
            "root:x:0:0::/root:/bin/bash\n"
            "tushi:x:1000:1000::/home/tushi:/bin/bash\n"
            "svc:x:999:999::/home/svc:/usr/bin/nologin\n"
            "fuori:x:1001:1001::/srv/fuori:/bin/bash\n")
        self.assertEqual([u["name"] for u in users], ["tushi"])

    def test_snapper_info(self):
        info = core.parse_snapper_info(
            "<snapshot><type>pre</type><num>42</num>"
            "<date>2026-12-20 18:30:00</date>"
            "<description>prima &amp; dopo</description></snapshot>")
        self.assertEqual(info["number"], 42)
        self.assertEqual(info["description"], "prima & dopo")
        self.assertIsNone(core.parse_snapper_info("<snapshot/>"))

    def test_build_commands_exact_and_safe(self):
        mp = "/run/tushios-emergency/target-123"
        self.assertEqual(
            core.build_rollback_command(mp, 42),
            ["arch-chroot", mp, "/usr/bin/tushios-update",
             "--rollback", "42", "--yes"])
        uefi = core.build_grub_repair_commands(mp, uefi=True)
        self.assertEqual(uefi[0][2:], [
            "grub-install", "--target=x86_64-efi",
            "--efi-directory=/boot/efi", "--bootloader-id=TushiOS",
            "--recheck"])
        self.assertEqual(uefi[1][2:], ["grub-mkconfig", "-o",
                                       "/boot/grub/grub.cfg"])
        bios = core.build_grub_repair_commands(
            mp, uefi=False, bios_disk="/dev/sda")
        self.assertEqual(bios[0][-1], "/dev/sda")
        for bad_call in (
                lambda: core.build_rollback_command(mp, "1;id"),
                lambda: core.build_rollback_command("/etc", 1),
                lambda: core.build_rollback_command(
                    "/run/tushios-emergency/../etc", 1),
                lambda: core.build_grub_repair_commands(
                    mp, uefi=False, bios_disk="/dev/sda;id"),
                lambda: core.build_grub_repair_commands(
                    mp, uefi=True, esp_dir="/etc"),
                lambda: core.build_unlock_command(
                    "/dev/sdc1;id", "tushios-emergency-abc123abc123")):
            with self.assertRaises(core.EmergencyError):
                bad_call()
        unlock = core.build_unlock_command(
            "/dev/sdc1", core.mapper_name_for_uuid("luks-uuid-1234"))
        self.assertEqual(unlock[:4],
                         ["cryptsetup", "open", "--key-file", "-"])

    def test_confirm_tokens(self):
        for action, token in core.CONFIRM_TOKENS.items():
            core.require_confirm(action, token)
            with self.assertRaises(core.EmergencyError):
                core.require_confirm(action, "si")
            with self.assertRaises(core.EmergencyError):
                core.require_confirm(action, "")

    def test_kde_reset_plan_closed_list(self):
        plan = core.plan_kde_reset(
            ["kdeglobals", "kwinrc", "../evil", "documenti.txt"],
            ["kdeglobals", "../evil"])
        self.assertEqual(plan["move"], ["kdeglobals", "kwinrc"])
        self.assertEqual(plan["restore_from_skel"], ["kdeglobals"])

    def test_confirm_texts_human(self):
        install = {"device": "/dev/sda2", "fstype": "btrfs",
                   "pretty_name": "TushiOS", "hostname": "pc"}
        self.assertIn("file personali non vengono",
                      core.confirm_text("rollback", install, "n. 1"))
        self.assertIn("Windows in dual boot",
                      core.confirm_text("grub-repair", install))
        self.assertIn("backup",
                      core.confirm_text("kde-reset", install, "«tushi»"))


class HelperMockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="emergency-test-"))
        shutil.rmtree(MOUNT_BASE, ignore_errors=True)
        self._fixtures()
        self._mocks()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(MOUNT_BASE, ignore_errors=True)

    def _fixtures(self):
        root = self.tmp / "rootfs"
        write(root / "etc/os-release",
              'NAME="TushiOS"\nID=tushios\n'
              'PRETTY_NAME="TushiOS 0.1-alpha"\nVERSION_ID=0.1-alpha\n')
        write(root / "etc/hostname", "pc-di-tushi\n")
        write(root / "etc/fstab",
              "UUID=root-uuid-1 / btrfs subvol=/@,compress=zstd:1 0 0\n"
              "UUID=root-uuid-1 /home btrfs subvol=/@home 0 0\n"
              "UUID=root-uuid-1 /.snapshots btrfs "
              "subvol=/@snapshots 0 0\n"
              "UUID=root-uuid-1 /var/log btrfs subvol=/@var_log 0 0\n"
              "UUID=1234-ABCD /boot/efi vfat umask=0077 0 2\n")
        write(root / "etc/passwd",
              "root:x:0:0::/root:/bin/bash\n"
              "tushi:x:1000:1000::/home/tushi:/bin/bash\n")
        write(root / "usr/bin/tushios-update", "#!/bin/sh\n")
        write(root / "etc/skel/.config/kdeglobals", "skel-nuovo\n")
        write(root / "etc/skel/.config/plasma-org.kde.plasma"
              ".desktop-appletsrc", "layout-win11\n")

        home = self.tmp / "home"
        write(home / "tushi/.config/kdeglobals", "utente-vecchio\n")
        write(home / "tushi/.config/plasma-org.kde.plasma"
              ".desktop-appletsrc", "layout-rotto\n")
        write(home / "tushi/.config/kwinrc", "kwin-utente\n")
        write(home / "tushi/.config/altra-app.conf", "non-toccare\n")
        write(home / "tushi/Documenti/tesi.txt", "importante\n")
        os.symlink("/etc/passwd",
                   home / "tushi/.config/kscreenlockerrc")

        snaps = self.tmp / "snapshots"
        for num, desc in ((1, "prima aggiornamento"), (2, "timeline")):
            write(snaps / f"{num}/info.xml",
                  f"<snapshot><type>pre</type><num>{num}</num>"
                  f"<date>2026-12-20 18:30:00</date>"
                  f"<description>{desc}</description></snapshot>")
            (snaps / f"{num}/snapshot").mkdir(parents=True)

        arch = self.tmp / "arch"
        write(arch / "etc/os-release", 'NAME="Arch"\nID=arch\n')

        esp = self.tmp / "esp"
        write(esp / "EFI/TushiOS/grubx64.efi", "efi")

        self.fixtures = {
            "/dev/sda2|@": str(root), "/dev/sda2|@home": str(home),
            "/dev/sda2|@snapshots": str(snaps),
            "/dev/sda2|": str(root),
            "/dev/sda1|": str(esp), "/dev/sdb1|": str(arch),
        }
        write(self.tmp / "fixtures.json", json.dumps(self.fixtures))
        write(self.tmp / "lsblk.json", json.dumps(LSBLK))

    def _mocks(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        write(bindir / "mount", MOCK_MOUNT)
        for name in ("umount", "arch-chroot", "cryptsetup"):
            write(bindir / name, MOCK_RECORD)
        write(bindir / "lsblk",
              "#!/bin/sh\ncat \"$MOCK_LSBLK_JSON\"\n")
        for path in bindir.iterdir():
            path.chmod(0o755)
        self.log = self.tmp / "mock.log"
        self.env = dict(os.environ)
        self.env.update({
            "TUSHIOS_EMERGENCY_TEST": "1",
            "TUSHIOS_EMERGENCY_LSBLK": str(bindir / "lsblk"),
            "TUSHIOS_EMERGENCY_MOUNT": str(bindir / "mount"),
            "TUSHIOS_EMERGENCY_UMOUNT": str(bindir / "umount"),
            "TUSHIOS_EMERGENCY_ARCH_CHROOT": str(bindir / "arch-chroot"),
            "TUSHIOS_EMERGENCY_CRYPTSETUP": str(bindir / "cryptsetup"),
            "TUSHIOS_EMERGENCY_ROOT_DEVICE": "/dev/sdd1",
            "TUSHIOS_EMERGENCY_EFI_DIR": str(self.tmp),  # esiste: UEFI
            "TUSHIOS_EMERGENCY_MOUNT_BASE": str(MOUNT_BASE),
            "MOCK_LOG": str(self.log),
            "MOCK_FIXTURES": str(self.tmp / "fixtures.json"),
            "MOCK_LSBLK_JSON": str(self.tmp / "lsblk.json"),
        })
        self.env.pop("PKEXEC_UID", None)

    def run_helper(self, *args, stdin="", env_extra=None):
        env = dict(self.env)
        env.update(env_extra or {})
        return subprocess.run(
            [sys.executable, str(HELPER), *args], input=stdin,
            capture_output=True, text=True, env=env, timeout=60)

    def mock_calls(self, binary=None):
        if not self.log.exists():
            return []
        calls = [json.loads(line)
                 for line in self.log.read_text().splitlines()]
        return [c for c in calls
                if binary is None or c["bin"] == binary]

    def test_scan_finds_only_tushios_and_locked(self):
        proc = self.run_helper("scan")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual([i["device"] for i in data["installs"]],
                         ["/dev/sda2"])
        install = data["installs"][0]
        self.assertEqual(install["hostname"], "pc-di-tushi")
        self.assertEqual([u["name"] for u in install["users"]],
                         ["tushi"])
        self.assertNotIn("fstab", install)
        self.assertEqual([d["device"] for d in data["locked"]],
                         ["/dev/sdc1"])

    def test_snapshots_list(self):
        proc = self.run_helper("snapshots", "/dev/sda2")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        snaps = json.loads(proc.stdout)["snapshots"]
        self.assertEqual([s["number"] for s in snaps], [1, 2])

    def test_rollback_requires_confirm_and_delegates(self):
        proc = self.run_helper("rollback", "/dev/sda2", "1")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(self.mock_calls("arch-chroot"), [])

        proc = self.run_helper("rollback", "/dev/sda2", "1",
                               "--confirm", "RIPRISTINA")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        calls = self.mock_calls("arch-chroot")
        self.assertEqual(len(calls), 1)
        argv = calls[0]["argv"]
        self.assertTrue(argv[0].startswith(
            "/tmp/tushios-emergency-test/target-"))
        self.assertEqual(argv[1:], ["/usr/bin/tushios-update",
                                    "--rollback", "1", "--yes"])
        mounts = [c["argv"] for c in self.mock_calls("mount")]
        self.assertTrue(any("subvol=@snapshots" in " ".join(m)
                            and "rw" in " ".join(m) for m in mounts))

    def test_rollback_dry_run_no_writes(self):
        proc = self.run_helper("rollback", "/dev/sda2", "1", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["dry_run"])
        self.assertEqual(data["commands"][0][2:],
                         ["/usr/bin/tushios-update", "--rollback",
                          "1", "--yes"])
        self.assertEqual(self.mock_calls("arch-chroot"), [])
        for call in self.mock_calls("mount"):
            self.assertNotIn("rw", ",".join(call["argv"]).split(","))

    def test_grub_repair_uefi_and_bios(self):
        proc = self.run_helper("grub-repair", "/dev/sda2",
                               "--confirm", "RIPARA")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        calls = [c["argv"][1:] for c in self.mock_calls("arch-chroot")]
        self.assertEqual(calls[0][:2], ["grub-install",
                                        "--target=x86_64-efi"])
        self.assertIn("--efi-directory=/boot/efi", calls[0])
        self.assertEqual(calls[1], ["grub-mkconfig", "-o",
                                    "/boot/grub/grub.cfg"])

        self.log.unlink()
        proc = self.run_helper(
            "grub-repair", "/dev/sda2", "--confirm", "RIPARA",
            env_extra={"TUSHIOS_EMERGENCY_EFI_DIR":
                       str(self.tmp / "no-efi")})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        calls = [c["argv"][1:] for c in self.mock_calls("arch-chroot")]
        self.assertEqual(calls[0], ["grub-install", "--target=i386-pc",
                                    "--recheck", "/dev/sda"])

    def test_injection_and_unknown_device_refused(self):
        for device in ("/dev/sda2; rm -rf /", "/dev/sdz9",
                       "/dev/sda3", "/dev/sdb1"):
            proc = self.run_helper("grub-repair", device,
                                   "--confirm", "RIPARA")
            self.assertNotEqual(proc.returncode, 0, device)
        self.assertEqual(self.mock_calls("arch-chroot"), [])
        proc = self.run_helper("rollback", "/dev/sda2", "1;id",
                               "--confirm", "RIPRISTINA")
        self.assertEqual(proc.returncode, 2)

    def test_kde_reset_backup_and_skel(self):
        proc = self.run_helper("kde-reset", "/dev/sda2", "tushi",
                               "--confirm", "REIMPOSTA")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        targets = list(MOUNT_BASE.glob("target-*/home/tushi/.config"))
        self.assertEqual(len(targets), 1)
        config = targets[0]
        backups = list(config.glob("tushios-emergency-backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "kdeglobals").read_text(),
                         "utente-vecchio\n")
        self.assertEqual((config / "kdeglobals").read_text(),
                         "skel-nuovo\n")
        # kwinrc spostato, non in skel: assente finché KDE lo ricrea.
        self.assertTrue((backups[0] / "kwinrc").exists())
        self.assertFalse((config / "kwinrc").exists())
        # Non-KDE e documenti intatti; symlink mai seguito/spostato.
        self.assertEqual((config / "altra-app.conf").read_text(),
                         "non-toccare\n")
        self.assertTrue((config.parent / "Documenti/tesi.txt").exists())
        self.assertTrue((config / "kscreenlockerrc").is_symlink())

    def test_kde_reset_bad_user(self):
        for user in ("../root", "root", "inesistente"):
            proc = self.run_helper("kde-reset", "/dev/sda2", user,
                                   "--confirm", "REIMPOSTA")
            self.assertNotEqual(proc.returncode, 0, user)

    def test_unlock_passphrase_only_on_stdin(self):
        proc = self.run_helper("unlock", "/dev/sdc1",
                               stdin="segreta-123\n",
                               env_extra={"MOCK_READ_STDIN": "1"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        calls = self.mock_calls("cryptsetup")
        self.assertEqual(len(calls), 1)
        self.assertNotIn("segreta-123", " ".join(calls[0]["argv"]))
        self.assertEqual(calls[0]["stdin"], "segreta-123\n")
        self.assertEqual(calls[0]["argv"][:3],
                         ["open", "--key-file", "-"])

    def test_test_overrides_ignored_under_pkexec(self):
        # Con PKEXEC_UID presente gli override mock non devono valere:
        # l'helper userebbe lsblk vero. Qui verifichiamo solo che non
        # legga la fixture (scan vero su host root: saltiamo se root,
        # perché monterebbe davvero i candidati in sola lettura).
        if os.geteuid() == 0:
            self.skipTest("host root: scan vero non eseguibile in test")
        proc = self.run_helper("scan", env_extra={"PKEXEC_UID": "1000"})
        self.assertNotIn("pc-di-tushi", proc.stdout)


class TestIconaPropria(unittest.TestCase):
    """ISO13 G5: icona propria scopribile, non generica di sistema."""

    def test_desktop_icona_tushios_emergency(self):
        root = Path(__file__).resolve().parent.parent
        desktop = (root / "tushios-emergency.desktop").read_text()
        self.assertIn("Icon=tushios-emergency", desktop)
        # L'icona la installa tushios-branding (famiglia ISO13):
        # installarla anche qui = conflitto file in pacstrap.
        pkgbuild = (root / "PKGBUILD").read_text()
        self.assertIn("'tushios-branding'", pkgbuild)
        self.assertNotIn("hicolor/scalable/apps/tushios-emergency.svg",
                         pkgbuild)


if __name__ == "__main__":
    unittest.main()
