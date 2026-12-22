"""Validazione config Calamares TushiOS (audit 2026-12-21).

Controlli statici, niente VM: YAML parsabile, invarianti di sicurezza
(partizionamento/utenti/bootloader), coerenza PKGBUILD (source/sha256/
install) e logica critica di postinstall.sh. Le chiavi sono quelle
verificate sul sorgente Calamares 3.4.3.
"""
import hashlib
import pathlib
import re
import subprocess
import unittest

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

PKG = pathlib.Path(__file__).resolve().parent.parent
CALA = PKG / "files/etc/calamares"
MODS = CALA / "modules"


def load(name):
    return yaml.safe_load((MODS / name).read_text()) or {}


@unittest.skipUnless(yaml, "PyYAML non disponibile")
class TestYaml(unittest.TestCase):
    def test_all_conf_parse(self):
        for f in sorted(MODS.glob("*.conf")) + [CALA / "settings.conf"]:
            with self.subTest(file=f.name):
                self.assertIsInstance(yaml.safe_load(f.read_text()) or {}, dict)

    def test_settings_sequence(self):
        seq = yaml.safe_load((CALA / "settings.conf").read_text())["sequence"]
        show = seq[0]["show"]
        ex = seq[1]["exec"]
        self.assertEqual(show, ["welcome", "locale", "keyboard",
                                "partition", "users", "summary"])
        # Ordine critico: postinstall prima di grubcfg/bootloader/packages,
        # packages (rimuove calamares+config) dopo bootloader, prima di umount.
        for a, b in [("partition", "mount"), ("mount", "unpackfs"),
                     ("unpackfs", "fstab"), ("users", "displaymanager"),
                     ("shellprocess@postinstall", "shellprocess@fixhooks"),
                     ("shellprocess@fixhooks", "grubcfg"),
                     ("grubcfg", "bootloader"), ("bootloader", "packages"),
                     ("packages", "umount")]:
            self.assertLess(ex.index(a), ex.index(b), f"{a} prima di {b}")

    def test_partition_safe_defaults(self):
        c = load("partition.conf")
        self.assertEqual(c["initialPartitioningChoice"], "none")
        self.assertEqual(c["initialSwapChoice"], "none")
        self.assertEqual(c["defaultFileSystemType"], "btrfs")
        self.assertEqual(c["efi"]["mountPoint"], "/boot/efi")
        self.assertEqual(c["efi"]["recommendedSize"], "512MiB")
        self.assertTrue(c["enableLuksAutomatedPartitioning"])
        self.assertEqual(c["luksGeneration"], "luks1")  # GRUB sblocca /boot
        # LVM: lvm2 assente da ISO e hook mkinitcpio -> mai offerto.
        self.assertFalse(c["lvm"]["enable"])
        self.assertGreaterEqual(c["requiredStorage"], 16)
        w = load("welcome.conf")["requirements"]
        self.assertEqual(w["requiredStorage"], c["requiredStorage"])

    def test_btrfs_subvolumes_in_mount(self):
        subs = {s["mountPoint"]: s["subvolume"]
                for s in load("mount.conf")["btrfsSubvolumes"]}
        self.assertEqual(subs, {"/": "/@", "/home": "/@home",
                                "/.snapshots": "/@snapshots",
                                "/var/log": "/@var_log"})

    def test_users_security(self):
        c = load("users.conf")
        self.assertFalse(c["setRootPassword"])
        self.assertFalse(c["doReusePassword"])
        self.assertFalse(c["doAutologin"])
        self.assertFalse(c["allowWeakPasswords"])
        # Account live: vietato in GUI (useradd fallirebbe a disco toccato).
        self.assertIn("tushios", c["user"]["forbidden_names"])
        self.assertEqual(c["user"]["home_permissions"], "o750")
        self.assertIn("wheel", c["defaultGroups"])

    def test_machineid_not_noop(self):
        c = load("machineid.conf")
        self.assertTrue(c["systemd"])
        self.assertTrue(c["dbus"])

    def test_bootloader_grub(self):
        c = load("bootloader.conf")
        self.assertEqual(c["efiBootLoader"], "grub")
        self.assertEqual(c["efiBootloaderId"], "TushiOS")
        g = load("grubcfg.conf")
        self.assertEqual(g["defaults"]["GRUB_DISABLE_OS_PROBER"], "false")
        self.assertNotIn("splash", g["kernel_params"])  # lo aggiunge il modulo

    def test_packages_removal(self):
        ops = load("packages.conf")["operations"]
        remove = [p for op in ops for p in op.get("remove", [])]
        self.assertIn("calamares", remove)
        self.assertIn("tushios-calamares-config", remove)

    def test_unpackfs_excludes_live_secrets(self):
        excl = load("unpackfs.conf")["unpack"][0]["exclude"]
        for pat in ("home/tushios", "etc/ssh/ssh_host_*",
                    "var/lib/systemd/random-seed"):
            self.assertIn(pat, excl)


class TestPkgbuild(unittest.TestCase):
    def test_sources_sha_install_coherent(self):
        text = (PKG / "PKGBUILD").read_text()
        block = re.search(r"^source=\(\n(.*?)^\)", text, re.S | re.M).group(1)
        entries = [l.strip().strip("\"'") for l in block.splitlines() if l.strip()]
        sums = re.findall(r"'([0-9a-f]{64})'",
                          re.search(r"^sha256sums=\('.*?\)\n", text,
                                    re.S | re.M).group(0))
        self.assertEqual(len(entries), len(sums))
        for entry, sha in zip(entries, sums):
            path = entry.split("::file://$startdir/")[1] \
                if "::file://$startdir/" in entry else entry
            with self.subTest(source=path):
                self.assertEqual(
                    hashlib.sha256((PKG / path).read_bytes()).hexdigest(), sha)
                # Ogni file di config va anche installato da package().
                if path.startswith("files/"):
                    self.assertIn(pathlib.Path(path).name, text.split("package()")[1])

    def test_every_module_conf_shipped(self):
        text = (PKG / "PKGBUILD").read_text()
        for f in MODS.glob("*.conf"):
            self.assertIn(f.name, text, f"{f.name} non in PKGBUILD")


class TestPostinstall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sh = (CALA / "scripts/postinstall.sh").read_text()

    def test_bash_syntax(self):
        for s in ("postinstall.sh", "fix-mkinitcpio-conf.sh"):
            r = subprocess.run(["bash", "-n", str(CALA / "scripts" / s)],
                               capture_output=True)
            self.assertEqual(r.returncode, 0, s)

    def test_hooks_encrypt_resume_order(self):
        # encrypt solo se root cifrata; resume dopo encrypt, prima di filesystems.
        self.assertIn('hooks="$hooks encrypt"', self.sh)
        self.assertIn('hooks="$hooks resume"', self.sh)
        self.assertLess(self.sh.index('hooks="$hooks encrypt"'),
                        self.sh.index('hooks="$hooks resume"'))
        self.assertLess(self.sh.index('hooks="$hooks resume"'),
                        self.sh.index('hooks="$hooks filesystems fsck"'))
        self.assertNotIn("archiso", re.search(r'hooks="([^"]+)"', self.sh).group(1))

    def test_live_account_and_empty_passwords_locked(self):
        self.assertIn("userdel -r tushios", self.sh)
        self.assertIn("passwd -l tushios", self.sh)  # fallback se userdel fallisce
        self.assertIn("gpasswd -d tushios", self.sh)
        self.assertIn("passwd -l root", self.sh)
        self.assertIn("password vuota", self.sh)

    def test_reused_home_config_preserved(self):
        self.assertIn("SOLO LIVE", self.sh)
        self.assertIn("config energia/lock utente preservata", self.sh)

    def test_extra_mounts_chroot(self):
        # Regressione E2E ISO13 run22: senza extraMounts mkinitcpio
        # fallisce "/proc must be mounted", disco non avviabile.
        mount = load("mount.conf")
        points = {e["mountPoint"] for e in mount["extraMounts"]}
        self.assertTrue({"/proc", "/sys", "/dev", "/run",
                         "/sys/firmware/efi/efivars"} <= points)
        efi = [e for e in mount["extraMounts"]
               if e["mountPoint"].endswith("efivars")][0]
        self.assertTrue(efi["efi"])

    def test_snapper_and_grub_btrfsd(self):
        self.assertIn("SNAPPER_CONFIGS", self.sh)
        self.assertIn("systemctl enable grub-btrfsd.service", self.sh)

    def test_grub_btrfs_no_snapshots_and_fstab(self):
        # Regressione E2E install-14-03: grub-mkconfig exit 1 per
        # grub-btrfs "No snapshots found" + fstab senza subvolumi.
        # Snapshot iniziale best-effort e fix script (airootfs)
        # prima di grubcfg/bootloader (ordine in settings.conf).
        self.assertIn("snapper -c root create", self.sh)
        self.assertIn("/usr/local/bin/tushios-fix-btrfs-boot", self.sh)
        root = PKG.parents[1]
        fix = root / "iso/airootfs/usr/local/bin/tushios-fix-btrfs-boot"
        self.assertTrue(fix.exists(), "fix script in airootfs")
        body = fix.read_text()
        self.assertIn("No snapshots found", body)
        self.assertIn("subvol=", body)
        hook = (root / "iso/airootfs/usr/share/libalpm/hooks"
                / "tushios-grub-btrfs.hook")
        self.assertIn("Target = grub-btrfs", hook.read_text())
        profile = (root / "iso/profiledef.sh").read_text()
        self.assertIn('"/usr/local/bin/tushios-fix-btrfs-boot"]="0:0:755"',
                      profile)


if __name__ == "__main__":
    unittest.main()
