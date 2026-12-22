#!/usr/bin/env python3
"""Test Smart Update (I1) di tushios-update con mock eseguibili su host.

Nessun pacman/snapper/systemd vero viene toccato: tutti gli strumenti
esterni sono script finti in una directory temporanea messa davanti nel
PATH, lo stato vive in file dentro la stessa directory. Il mock di
pacman registra ogni invocazione, cosi' i test possono provare la
regola d'oro: mai un aggiornamento parziale (mai `-Sy` senza `-u`).

Esecuzione:
    python3 -m unittest discover -s packages/tushios-updater/tests -v
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files" / "tushios-update"

VERSIONS = """\
linux 6.12.1-1
linux-lts 6.6.1-1
systemd 257-1
plasma-desktop {plasma}
plasma-workspace {plasma}
kwin {plasma}
kwin-x11 {plasma}
sddm 0.21.0-1
grub 2.12-1
firefox 133.0-1
"""

MOCKS = {
    # pacman: -Q <pkg> da versions.txt, -Dk, -Syu (applica lo stato
    # "after" e registra), -Qu vuoto. Ogni chiamata va in pacman.log.
    "pacman": """\
#!/usr/bin/env bash
echo "pacman $*" >> "$MOCK_DIR/pacman.log"
if [[ -e /proc/self/fd/9 ]]; then echo "FD9-APERTO" >> "$MOCK_DIR/pacman.log"; else echo "FD9-CHIUSO" >> "$MOCK_DIR/pacman.log"; fi
case "$1" in
  -Q)
    ver="$(awk -v p="$2" '$1==p {print $2}' "$MOCK_DIR/versions.txt")"
    [[ -n "$ver" ]] || exit 1
    echo "$2 $ver" ;;
  -Qu) exit 0 ;;
  -Dk)
    if [[ -e "$MOCK_DIR/dbk_fail" ]]; then
      echo "error: missing dependency" ; exit 1
    fi
    echo "No database errors have been found." ;;
  -Syu|-Syu*)
    [[ -e "$MOCK_DIR/hup_during_pacman" ]] && kill -HUP "$PPID"
    [[ -e "$MOCK_DIR/pacman_fail" ]] && { echo "error: transaction failed"; exit 1; }
    for f in versions failed services; do
      [[ -e "$MOCK_DIR/${f}_after.txt" ]] && cp "$MOCK_DIR/${f}_after.txt" "$MOCK_DIR/${f}.txt"
    done
    if [[ -e "$MOCK_DIR/snappac_creates" ]]; then
      n=0
      for d in "$TUSHIOS_UPDATE_SNAPSHOTS_DIR"/*/; do
        b="$(basename "$d")"; [[ "$b" =~ ^[0-9]+$ && "$b" -gt "$n" ]] && n="$b"
      done
      mkdir -p "$TUSHIOS_UPDATE_SNAPSHOTS_DIR/$((n+1))/snapshot"
    fi
    echo "aggiornamento mock completato" ;;
  *) echo "pacman mock: args inattesi: $*" >&2; exit 99 ;;
esac
""",
    "checkupdates": """\
#!/usr/bin/env bash
echo "checkupdates $*" >> "$MOCK_DIR/checkupdates.log"
if [[ -e "$MOCK_DIR/checkupdates_rc" ]]; then
  cat "$MOCK_DIR/updates.txt" 2>/dev/null
  exit "$(cat "$MOCK_DIR/checkupdates_rc")"
fi
if [[ -s "$MOCK_DIR/updates.txt" ]]; then cat "$MOCK_DIR/updates.txt"; exit 0; fi
exit 2
""",
    "flatpak": """\
#!/usr/bin/env bash
echo "flatpak $*" >> "$MOCK_DIR/flatpak.log"
case "$1" in
  remote-ls) cat "$MOCK_DIR/flatpak_updates.txt" 2>/dev/null; exit 0 ;;
  update) [[ -e "$MOCK_DIR/flatpak_fail" ]] && exit 1; exit 0 ;;
  *) exit 0 ;;
esac
""",
    "snapper": """\
#!/usr/bin/env bash
echo "snapper $*" >> "$MOCK_DIR/snapper.log"
# args: -c root <cmd> ...
cmd="$3"
case "$cmd" in
  list)
    [[ -e "$MOCK_DIR/snapper_list_fail" ]] && { echo "snapper rotto" >&2; exit 1; }
    echo " # | Type | Pre # | Date | User | Cleanup | Description"
    for d in "$TUSHIOS_UPDATE_SNAPSHOTS_DIR"/*/; do
      b="$(basename "$d")"
      [[ "$b" =~ ^[0-9]+$ ]] && echo "$b | single | | 2026-12-20 | root | number | mock"
    done
    exit 0 ;;
  create)
    [[ -e "$MOCK_DIR/snapper_create_fail" ]] && { echo "create fallito" >&2; exit 1; }
    n=0
    for d in "$TUSHIOS_UPDATE_SNAPSHOTS_DIR"/*/; do
      b="$(basename "$d")"; [[ "$b" =~ ^[0-9]+$ && "$b" -gt "$n" ]] && n="$b"
    done
    n=$((n+1))
    mkdir -p "$TUSHIOS_UPDATE_SNAPSHOTS_DIR/$n/snapshot"
    echo "$n"; exit 0 ;;
  *) exit 0 ;;
esac
""",
    "findmnt": """\
#!/usr/bin/env bash
case "$*" in
  *SOURCE*) echo "/dev/mock0[/@]" ;;
  *OPTIONS*) echo "rw,relatime,subvol=/@" ;;
  *TARGET*) echo "/" ;;
  *) cat "$MOCK_DIR/fstype.txt" 2>/dev/null || echo btrfs ;;
esac
""",
    "btrfs": """\
#!/usr/bin/env bash
echo "btrfs $*" >> "$MOCK_DIR/btrfs.log"
case "$1 $2" in
  "subvolume show") exit 0 ;;
  "subvolume snapshot") mkdir -p "$4"; exit 0 ;;
  "subvolume delete") rm -rf "$3"; exit 0 ;;
  *) exit 0 ;;
esac
""",
    "mount": """\
#!/usr/bin/env bash
echo "mount $*" >> "$MOCK_DIR/mount.log"
mnt="${@: -1}"
mkdir -p "$mnt/@"
for d in "$TUSHIOS_UPDATE_SNAPSHOTS_DIR"/*/; do
  b="$(basename "$d")"
  [[ "$b" =~ ^[0-9]+$ ]] && mkdir -p "$mnt/@snapshots/$b/snapshot"
done
exit 0
""",
    "umount": """\
#!/usr/bin/env bash
echo "umount $*" >> "$MOCK_DIR/mount.log"
ls -A "$1" >> "$MOCK_DIR/rollback_ls.log" 2>/dev/null || true
exit 0
""",
    "df": """\
#!/usr/bin/env bash
free="$(cat "$MOCK_DIR/free_kb.txt" 2>/dev/null || echo 52428800)"
case "$2" in *boot*) [[ -e "$MOCK_DIR/boot_free_kb.txt" ]] && free="$(cat "$MOCK_DIR/boot_free_kb.txt")" ;; esac
echo "Filesystem 1024-blocks Used Available Capacity Mounted on"
echo "/dev/mock 104857600 1 $free 1% /"
""",
    "systemctl": """\
#!/usr/bin/env bash
echo "systemctl $*" >> "$MOCK_DIR/systemctl.log"
case "$1" in
  --failed)
    [[ -e "$MOCK_DIR/failed_cmd_fail" ]] && exit 1
    while IFS= read -r u; do
      [[ -n "$u" ]] && echo "$u loaded failed failed Mock"
    done < "$MOCK_DIR/failed.txt"
    exit 0 ;;
  is-active)
    state="$(awk -v s="$2" '$1==s {print $2}' "$MOCK_DIR/services.txt")"
    echo "${state:-inactive}"
    [[ "${state:-inactive}" == "active" ]] && exit 0 || exit 3 ;;
  is-enabled)
    if grep -qx "$2" "$MOCK_DIR/notfound.txt" 2>/dev/null; then
      echo "not-found"; exit 1
    fi
    echo "enabled"; exit 0 ;;
  *) exit 0 ;;
esac
""",
    "notify-send": """\
#!/usr/bin/env bash
echo "notify-send $*" >> "$MOCK_DIR/notify.log"
for a in "$@"; do
  if [[ "$a" == --action=* && -e "$MOCK_DIR/notify_action" ]]; then
    cat "$MOCK_DIR/notify_action"
  fi
done
exit 0
""",
    "tushios-recovery": """\
#!/usr/bin/env bash
{
  echo "recovery lanciata: $*"
  if [[ -e /proc/self/fd/9 ]]; then echo "FD9-APERTO"; else echo "FD9-CHIUSO"; fi
} >> "$MOCK_DIR/recovery.log"
exit 0
""",
    "uname": """\
#!/usr/bin/env bash
echo testkernel
""",
}


class SmartUpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mock = self.dir / "mock"
        self.bin = self.dir / "bin"
        self.snaps = self.dir / "snapshots"
        for d in (self.mock, self.bin, self.snaps, self.dir / "modules" / "testkernel",
                  self.dir / "pacnew", self.dir / "home", self.dir / "boot" / "grub"):
            d.mkdir(parents=True, exist_ok=True)
        for k in ("linux", "linux-lts"):
            (self.dir / "boot" / f"vmlinuz-{k}").write_text("kernel")
            (self.dir / "boot" / f"initramfs-{k}.img").write_text("initramfs")
        (self.dir / "boot" / "grub" / "grub.cfg").write_text("menuentry TushiOS")
        for name, body in MOCKS.items():
            f = self.bin / name
            f.write_text(body)
            f.chmod(0o755)
        # Stato di partenza: sistema sano, Plasma allineato, spazio ok.
        self.write("versions.txt", VERSIONS.format(plasma="6.3.5-1"))
        self.write("updates.txt",
                   "linux 6.12.1-1 -> 6.12.2-1\n"
                   "plasma-desktop 6.3.5-1 -> 6.3.6-1\n"
                   "systemd 257-1 -> 257-2\n"
                   "firefox 133.0-1 -> 134.0-1\n")
        self.write("failed.txt", "")
        self.write("services.txt",
                   "sddm.service active\nNetworkManager.service active\n"
                   "polkit.service active\nsystemd-logind.service active\n"
                   "grub-btrfsd.service inactive\n")
        self.write("notfound.txt", "")
        self.write("fstype.txt", "btrfs\n")
        self.write("free_kb.txt", "52428800\n")  # 50 GiB
        self.write("flatpak_updates.txt", "")
        (self.dir / "snapper-root").write_text("SUBVOLUME=/\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.mock / name).write_text(text)

    def touch(self, name):
        (self.mock / name).touch()

    def log(self, name):
        f = self.mock / name
        return f.read_text() if f.exists() else ""

    def run_script(self, *args, stdin="", extra_env=None, recovery=True):
        env = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.dir / "home"),
            "MOCK_DIR": str(self.mock),
            "TUSHIOS_UPDATE_LOG": str(self.dir / "update.log"),
            "TUSHIOS_UPDATE_LOCK": str(self.dir / "update.lock"),
            "TUSHIOS_UPDATE_STATE_DIR": str(self.dir / "state"),
            "TUSHIOS_UPDATE_SNAPPER_CONFIG": str(self.dir / "snapper-root"),
            "TUSHIOS_UPDATE_SNAP_PAC_HOOK": str(self.dir / "no-hook"),
            "TUSHIOS_UPDATE_PACMAN_LOCK": str(self.dir / "no-db.lck"),
            "TUSHIOS_UPDATE_SNAPSHOTS_DIR": str(self.snaps),
            "TUSHIOS_UPDATE_GRUB_BTRFS_CFG": str(self.dir / "grub-btrfs.cfg"),
            "TUSHIOS_UPDATE_GRUB_WAIT": "0",
            "TUSHIOS_UPDATE_PACNEW_DIR": str(self.dir / "pacnew"),
            "TUSHIOS_UPDATE_MODULES_DIR": str(self.dir / "modules"),
            "TUSHIOS_UPDATE_BOOT_DIR": str(self.dir / "boot"),
            "TUSHIOS_UPDATE_ROLLBACK_MARKER": str(self.dir / "rollback-pending"),
            "TUSHIOS_UPDATE_NOTIFY_DIRECT": "1",
            "TUSHIOS_UPDATE_INTERACTIVE": "0",
        }
        if recovery:
            env["TUSHIOS_UPDATE_RECOVERY_BIN"] = str(self.bin / "tushios-recovery")
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            ["bash", str(SCRIPT), *args], input=stdin, text=True,
            capture_output=True, env=env, timeout=60)
        return proc.returncode, proc.stdout + proc.stderr

    def wait_recovery(self, timeout=5.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if "recovery lanciata" in self.log("recovery.log"):
                return True
            time.sleep(0.05)
        return False

    def assert_no_partial(self):
        for line in self.log("pacman.log").splitlines():
            args = line.split()[1:]
            for a in args:
                self.assertNotRegex(
                    a, r"^-Sy(?!u)",
                    f"aggiornamento parziale vietato: {line}")

    # ---------------------------------------------------------- --check
    def test_check_segnala_critici_e_preventiva(self):
        rc, out = self.run_script("--check", "--notify")
        self.assertEqual(rc, 5)
        self.assertIn("Verifica preventiva", out)
        self.assertIn("Aggiornamenti importanti: 3", out)  # linux, plasma, systemd
        self.assertIn("linux 6.12.1-1 -> 6.12.2-1", out)
        self.assertIn("Connessione ai repository: raggiunti", out)
        self.assertIn("Nessun altro gestore di pacchetti in corso", out)
        self.assertIn("Spazio libero sul disco", out)
        self.assertIn("Copia di sicurezza del sistema (snapshot): pronta", out)
        self.assertIn("aggiornamenti importanti", self.log("notify.log"))
        self.assert_no_partial()

    def test_check_avvisa_spazio_lock_snapshot_assente_senza_bloccare(self):
        self.write("free_kb.txt", "524288\n")  # 512 MiB
        self.write("fstype.txt", "ext4\n")
        rc, out = self.run_script(
            "--check",
            extra_env={"TUSHIOS_UPDATE_PACMAN_LOCK": str(self.mock / "versions.txt")})
        self.assertEqual(rc, 5)  # codici storici invariati
        self.assertIn("Spazio libero sul disco insufficiente", out)
        self.assertIn("lock pacman presente", out)
        self.assertIn("snapshot): non disponibile", out)

    def test_check_rete_giu_non_dice_aggiornato(self):
        self.write("updates.txt", "")
        self.write("checkupdates_rc", "1\n")
        rc, out = self.run_script("--check")
        self.assertEqual(rc, 7)
        self.assertIn("Controllo non riuscito", out)

    # ---------------------------------------------------------- --apply
    def test_apply_felice_snapshot_verifica_post(self):
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("Aggiornamenti importanti: 3", out)
        self.assertIn("Copia di sicurezza creata (snapshot numero 1)", out)
        self.assertIn("Verifica dopo l'aggiornamento", out)
        self.assertIn("Nessun nuovo servizio in errore", out)
        self.assertIn("Servizi importanti", out)
        self.assertIn("Ambiente grafico coerente (Plasma 6.3.5)", out)
        self.assertIn("Coerenza dei pacchetti installati: a posto", out)
        self.assertIn("Copia di sicurezza di prima dell'aggiornamento presente (snapshot 1)", out)
        self.assertIn("Aggiornamento completato", out)
        # snapshot pre (1) e post (2) creati davvero
        self.assertTrue((self.snaps / "1" / "snapshot").is_dir())
        self.assertTrue((self.snaps / "2" / "snapshot").is_dir())
        # un solo -Syu completo, mai parziale
        self.assertEqual(self.log("pacman.log").count("-Syu"), 1)
        self.assert_no_partial()

    def test_apply_servizio_gia_rotto_prima_non_allarma(self):
        self.write("failed.txt", "vecchio.service\n")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("già in errore prima dell'aggiornamento", out)
        self.assertIn("Nessun nuovo servizio in errore", out)

    def test_apply_problemi_post_prompt_ripristina(self):
        # Dopo pacman: nuovo servizio in errore, sddm fermo, Plasma disallineato.
        self.write("failed_after.txt", "nuovo.service\n")
        self.write("services_after.txt",
                   "sddm.service inactive\nNetworkManager.service active\n"
                   "polkit.service active\nsystemd-logind.service active\n"
                   "grub-btrfsd.service inactive\n")
        self.write("versions_after.txt",
                   VERSIONS.format(plasma="6.3.6-1").replace(
                       "kwin 6.3.6-1", "kwin 6.3.5-1"))
        rc, out = self.run_script(
            "--apply", stdin="R\n",
            extra_env={"TUSHIOS_UPDATE_INTERACTIVE": "1"})
        self.assertEqual(rc, 8, out)
        self.assertIn("verifica finale ha trovato problemi", out)
        self.assertIn("Servizi entrati in errore", out)
        self.assertIn("schermata di accesso (sddm)", out)
        self.assertIn("non allineati", out)
        self.assertIn("Azione consigliata: «Ripristina»", out)
        self.assertTrue(self.wait_recovery(), self.log("recovery.log"))
        # la GUI non deve ereditare il flock (fd 9), o il suo rollback
        # troverebbe il lock occupato da noi
        self.assertIn("FD9-CHIUSO", self.log("recovery.log"))
        self.assert_no_partial()

    def test_apply_problemi_post_notifica_con_pulsante_ripristina(self):
        self.write("failed_after.txt", "nuovo.service\n")
        self.write("notify_action", "ripristina\n")
        rc, out = self.run_script("--apply", "--yes")  # non interattivo
        self.assertEqual(rc, 8, out)
        self.assertIn("pulsante «Ripristina»", out)
        self.assertIn("--action=ripristina=Ripristina", self.log("notify.log"))
        self.assertTrue(self.wait_recovery(), self.log("recovery.log"))
        self.assertIn("FD9-CHIUSO", self.log("recovery.log"))

    def test_apply_problemi_post_senza_recovery_istruzioni(self):
        self.write("failed_after.txt", "nuovo.service\n")
        # recovery assente: niente override e binario fuori dal PATH mock
        (self.bin / "tushios-recovery").unlink()
        rc, out = self.run_script("--apply", "--yes", recovery=False)
        self.assertEqual(rc, 8, out)
        self.assertIn("«Ripristina TushiOS» non è installato", out)
        self.assertIn("--rollback-info", out)

    def test_apply_pacman_fallito_offre_ripristina(self):
        self.touch("pacman_fail")
        rc, out = self.run_script(
            "--apply", stdin="R\n",
            extra_env={"TUSHIOS_UPDATE_INTERACTIVE": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("NON è riuscito", out)
        self.assertIn("Azione consigliata: «Ripristina»", out)
        self.assertTrue(self.wait_recovery())
        self.assert_no_partial()

    # ------------------------------------------------ cancelli preventivi
    def test_apply_spazio_insufficiente_blocca_prima(self):
        self.write("free_kb.txt", "524288\n")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("annullato prima di iniziare", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))
        # snapper list (sola lettura, validazione) si', snapshot creati no
        self.assertNotIn("create", self.log("snapper.log"))
        self.assertEqual(list(self.snaps.iterdir()), [])

    def test_apply_rete_giu_blocca_prima(self):
        self.write("checkupdates_rc", "1\n")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 7, out)
        self.assertIn("sistema non è stato toccato", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_lock_pacman_blocca(self):
        rc, out = self.run_script(
            "--apply", "--yes",
            extra_env={"TUSHIOS_UPDATE_PACMAN_LOCK": str(self.mock / "versions.txt")})
        self.assertEqual(rc, 3, out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_snapshot_configurato_ma_rotto_blocca(self):
        self.touch("snapper_list_fail")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("snapper non risponde", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_senza_snapshot_avvisa_ma_prosegue(self):
        self.write("fstype.txt", "ext4\n")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("snapshot): non disponibile", out)
        self.assertIn("Nessuna copia di sicurezza disponibile", out)

    def test_apply_snappac_pre_creato_dallo_script(self):
        # L'hook da solo non prova che lo snapshot pre esista (puo' essere
        # disattivato in snap-pac.conf): lo script crea il suo PRIMA.
        hook = self.dir / "hook"
        hook.touch()
        (self.snaps / "5" / "snapshot").mkdir(parents=True)
        rc, out = self.run_script(
            "--apply", "--yes",
            extra_env={"TUSHIOS_UPDATE_SNAP_PAC_HOOK": str(hook)})
        self.assertEqual(rc, 0, out)
        self.assertIn("creo comunque io lo snapshot pre", out)
        self.assertIn("Copia di sicurezza creata (snapshot numero 6)", out)
        self.assertIn("Copia di sicurezza di prima dell'aggiornamento presente (snapshot 6)", out)

    def test_apply_snappac_pre_fallito_blocca_prima_di_pacman(self):
        hook = self.dir / "hook"
        hook.touch()
        self.touch("snapper_create_fail")
        rc, out = self.run_script(
            "--apply", "--yes",
            extra_env={"TUSHIOS_UPDATE_SNAP_PAC_HOOK": str(hook)})
        self.assertEqual(rc, 1, out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_gia_aggiornato_niente_snapshot(self):
        self.write("updates.txt", "")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("Sistema già aggiornato", out)
        self.assertEqual(list(self.snaps.iterdir()), [])

    # --------------------------------------- report/cronologia (G4)
    def _report(self):
        f = self.dir / "state" / "last-report.json"
        return json.loads(f.read_text())

    def test_report_check_e_cronologia(self):
        rc, out = self.run_script("--check")
        self.assertEqual(rc, 5, out)
        r = self._report()
        self.assertEqual(r["schema"], 1)
        self.assertEqual((r["mode"], r["outcome"], r["rc"]),
                         ("check", "aggiornamenti-disponibili", 5))
        self.assertEqual(r["pacman_count"], 4)
        self.assertGreaterEqual(r["critical_count"], 1)
        self.assertIsNone(r["pre_snapshot"])
        hist = (self.dir / "state" / "history.jsonl").read_text().splitlines()
        self.assertEqual(len(hist), 1)
        self.assertEqual(json.loads(hist[0])["outcome"], r["outcome"])
        # --report umano e JSON leggono lo stesso stato, sola lettura.
        rc, out = self.run_script("--report")
        self.assertEqual(rc, 0, out)
        self.assertIn("aggiornamenti disponibili", out)
        rc, out = self.run_script("--report-json")
        self.assertEqual(json.loads(out)["outcome"],
                         "aggiornamenti-disponibili")
        # Il report non aggiunge eventi alla cronologia.
        hist = (self.dir / "state" / "history.jsonl").read_text().splitlines()
        self.assertEqual(len(hist), 1)

    def test_report_apply_successo_e_problemi(self):
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        r = self._report()
        self.assertEqual((r["mode"], r["outcome"]), ("apply", "riuscito"))
        self.assertIsInstance(r["pre_snapshot"], int)
        self.assertIsInstance(r["post_snapshot"], int)
        self.assertEqual(r["problems"], [])
        self.assert_no_partial()

    def test_report_assente_e_sconosciuto(self):
        rc, out = self.run_script("--report")
        self.assertEqual(rc, 0, out)
        self.assertIn("sconosciuto", out)
        rc, out = self.run_script("--report-json")
        self.assertEqual(json.loads(out)["outcome"], "sconosciuto")

    def test_report_dry_run_non_scrive(self):
        rc, _ = self.run_script("--apply", "--dry-run")
        self.assertEqual(rc, 0)
        self.assertFalse((self.dir / "state" / "last-report.json").exists())

    def test_guardia_pkexec_ignora_override(self):
        # Audit B §3.1: sotto pkexec gli override TUSHIOS_UPDATE_* non
        # devono dirottare i percorsi root. Log/stato "cattivi" ignorati:
        # il report finisce nella posizione di default sotto HOME.
        evil = self.dir / "evil"
        rc, out = self.run_script(
            "--check",
            extra_env={"PKEXEC_UID": "59999",
                       "TUSHIOS_UPDATE_LOG": str(evil / "log"),
                       "TUSHIOS_UPDATE_STATE_DIR": str(evil / "state")})
        self.assertIn(rc, (0, 5, 7), out)
        self.assertFalse(evil.exists())
        default = (self.dir / "home" / ".local" / "state"
                   / "tushios-update" / "last-report.json")
        self.assertTrue(default.exists(), out)

    def test_cronologia_non_segue_symlink(self):
        state = self.dir / "state"
        state.mkdir()
        target = self.dir / "target.jsonl"
        target.write_text("intatto\n")
        (state / "history.jsonl").symlink_to(target)
        rc, out = self.run_script("--check")
        self.assertEqual(rc, 5, out)
        self.assertEqual(target.read_text(), "intatto\n")
        self.assertTrue((state / "last-report.json").exists())
        # rename, non append: il symlink viene sostituito, non seguito
        self.assertFalse((state / "history.jsonl").is_symlink())
        self.assertEqual(len((state / "history.jsonl").read_text().splitlines()), 1)


    # --------------------------------------- audit: cancelli e rollback
    def test_apply_btrfs_senza_snapper_blocca(self):
        # Layout TushiOS (Btrfs) ma snapper non configurato = guasto, non
        # scelta: senza rete di sicurezza non si aggiorna. (ext4 prosegue:
        # test_apply_senza_snapshot_avvisa_ma_prosegue.)
        (self.dir / "snapper-root").unlink()
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("non configurata su disco Btrfs", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_spazio_boot_insufficiente_blocca(self):
        self.write("boot_free_kb.txt", "51200\n")  # 50 MiB in /boot
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("Spazio libero in", out)
        self.assertIn("insufficiente", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_apply_initramfs_mancante_e_problema_post(self):
        (self.dir / "boot" / "initramfs-linux.img").unlink()
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 8, out)
        self.assertIn("senza vmlinuz/initramfs validi", out)

    def test_lock_conteso_rc3_e_report(self):
        # Prima acquire_lock faceva exit 3: niente report, niente --pause.
        lock = open(self.dir / "update.lock", "w")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            rc, out = self.run_script("--check")
            self.assertEqual(rc, 3, out)
            self.assertEqual(self._report()["outcome"], "annullato-lock")
            rc, out = self.run_script("--apply", "--yes")
            self.assertEqual(rc, 3, out)
            self.assertEqual(self._report()["outcome"], "annullato-lock")
            self.assertNotIn("-Syu", self.log("pacman.log"))
        finally:
            lock.close()

    def test_hup_durante_pacman_non_uccide_transazione(self):
        # Chiusura finestra a meta' pacman: HUP ignorato durante la
        # transazione, aggiornamento completato, fd lock non ereditato.
        self.touch("hup_during_pacman")
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("Aggiornamento completato", out)
        # la transazione vera (-Syu, hook/demoni figli) non eredita il flock
        lines = self.log("pacman.log").splitlines()
        syu = next(i for i, l in enumerate(lines) if "-Syu" in l)
        self.assertEqual(lines[syu + 1], "FD9-CHIUSO")

    def _prepara_snapshot(self, num=5):
        snap = self.snaps / str(num) / "snapshot" / "etc"
        snap.mkdir(parents=True)
        (snap / "os-release").write_text("NAME=TushiOS\n")

    def test_rollback_mock_swap_e_marcatore(self):
        self._prepara_snapshot()
        rc, out = self.run_script("--rollback", "5", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("RIAVVIA ORA", out)
        entries = self.log("rollback_ls.log").splitlines()
        self.assertIn("@", entries)
        self.assertTrue(any(e.startswith("@.pre-rollback-") for e in entries), entries)
        self.assertFalse(any(e.startswith("@.rollback-new-") for e in entries), entries)
        # copia creata in nome temporaneo PRIMA delle rinomine
        self.assertIn("@.rollback-new-", self.log("btrfs.log"))
        # marcatore: apply rifiuta finche' non si riavvia
        self.assertTrue((self.dir / "rollback-pending").exists())
        rc, out = self.run_script("--apply", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("aspetta il riavvio", out)
        self.assertNotIn("-Syu", self.log("pacman.log"))

    def test_rollback_rifiuta_con_pacman_in_corso(self):
        self._prepara_snapshot()
        rc, out = self.run_script(
            "--rollback", "5", "--yes",
            extra_env={"TUSHIOS_UPDATE_PACMAN_LOCK": str(self.mock / "versions.txt")})
        self.assertEqual(rc, 3, out)
        self.assertEqual(self.log("mount.log"), "")

    def test_rollback_snapshot_senza_sistema_rifiuta(self):
        (self.snaps / "5" / "snapshot").mkdir(parents=True)  # niente os-release
        rc, out = self.run_script("--rollback", "5", "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("non contiene un sistema riconoscibile", out)
        self.assertEqual(self.log("mount.log"), "")

    def test_policy_polkit_senza_cache_auth(self):
        policy = (ROOT / "files" / "org.tushios.update.policy").read_text()
        self.assertNotIn("<allow_active>auth_admin_keep</allow_active>", policy)
        self.assertIn("<allow_active>auth_admin</allow_active>", policy)

    # ------------------------------------------------ compatibilita' CLI
    def test_cli_compatibile(self):
        rc, out = self.run_script("--version")
        self.assertEqual((rc, out.strip()), (0, "tushios-update 0.3.1"))
        rc, out = self.run_script("--help")
        self.assertEqual(rc, 0)
        for mode in ("--check", "--apply", "--rollback"):
            self.assertIn(mode, out)
        rc, out = self.run_script("--rollback", "42", "--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("Rollback allo snapshot 42", out)
        rc, out = self.run_script("--rollback-info")
        self.assertEqual(rc, 0, out)
        self.assertIn("Come tornare indietro", out)
        rc, _ = self.run_script("--check", "--dry-run")
        self.assertEqual(rc, 0)
        rc, _ = self.run_script("--apply", "--dry-run")
        self.assertEqual(rc, 0)
        rc, _ = self.run_script("--sconosciuta")
        self.assertEqual(rc, 2)
        rc, _ = self.run_script("--check", "--yes")
        self.assertEqual(rc, 2)
        rc, _ = self.run_script("--rollback")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
