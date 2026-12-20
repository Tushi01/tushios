#!/usr/bin/env bash
# mock-test.sh — test con mock di tushios-update (nessuna VM, nessun Btrfs vero).
#
# Copre il percorso aggiunto in 0.1.2 (rollback con sostituzione di @ e
# attesa rigenerazione voci GRUB) più un controllo di regressione minimo
# su --apply/--check. La suite storica completa (34 casi, audit H2) viveva
# in /tmp/h2mock sul host di sviluppo; questa è la versione in repo,
# autocontenuta: crea i mock in una dir temporanea e li rimuove alla fine.
#
# Uso:  bash scripts/autotest/update-rollback/mock-test.sh
# Richiede: bash, coreutils. Il caso --rollback vero richiede EUID 0
# (come in produzione): da utente normale viene saltato con SKIP.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
UPDATER="${TUSHIOS_UPDATE_BIN:-$REPO_ROOT/packages/tushios-updater/files/tushios-update}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tushios-ur-mock.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
BIN="$WORK/bin"; TOP="$WORK/toplevel"; STATE="$WORK/state"
mkdir -p "$BIN" "$STATE" "$TOP/@/etc" "$TOP/@home" \
         "$TOP/@snapshots/42/snapshot/etc" "$TOP/@snapshots/43/snapshot/etc"
echo "sistema-rotto"  > "$TOP/@/etc/marker"
echo "sistema-buono"  > "$TOP/@snapshots/42/snapshot/etc/marker"
echo "dopo-update"    > "$TOP/@snapshots/43/snapshot/etc/marker"
# /.snapshots finto per i controlli di esistenza di tushios-update:
# riusa il top-level mock così i due punti di vista coincidono.
ln -s "$TOP/@snapshots" "$WORK/dot-snapshots"
touch "$STATE/snapper-config"
CALLS="$STATE/calls.log"; : > "$CALLS"

# --- Mock -----------------------------------------------------------------
cat > "$BIN/findmnt" <<EOF
#!/usr/bin/env bash
echo "findmnt \$*" >> "$CALLS"
case "\$*" in
  *FSTYPE*)  echo "\${MOCK_FSTYPE:-btrfs}" ;;
  *SOURCE*)  echo "/dev/vda2[/@]" ;;
  *OPTIONS*) echo "rw,noatime,compress=zstd:1,subvol=/\${MOCK_CUR_SUBVOL:-@}" ;;
  *) echo "?" ;;
esac
EOF
cat > "$BIN/btrfs" <<EOF
#!/usr/bin/env bash
echo "btrfs \$*" >> "$CALLS"
# btrfs subvolume show <path> | btrfs subvolume snapshot <src> <dst>
if [ "\$1 \$2" = "subvolume show" ]; then [ -d "\$3" ]; exit \$?; fi
if [ "\$1 \$2" = "subvolume snapshot" ]; then
  [ "\${MOCK_BTRFS_SNAPSHOT_RC:-0}" = 0 ] || { echo "mock: snapshot fallito" >&2; exit 1; }
  [ ! -e "\$4" ] || { echo "mock: dst esiste" >&2; exit 1; }
  cp -a "\$3" "\$4"; exit \$?
fi
exit 0
EOF
cat > "$BIN/mount" <<EOF
#!/usr/bin/env bash
echo "mount \$*" >> "$CALLS"
# mount -o subvolid=5 <dev> <mnt>: sostituisce la dir vuota con un
# symlink al top-level finto (umount lo rimette a posto).
mnt="\${@: -1}"
rmdir "\$mnt" && ln -s "$TOP" "\$mnt"
EOF
cat > "$BIN/umount" <<EOF
#!/usr/bin/env bash
echo "umount \$*" >> "$CALLS"
mnt="\${@: -1}"
if [ -L "\$mnt" ]; then rm -f "\$mnt"; mkdir -p "\$mnt"; fi
exit 0
EOF
cat > "$BIN/snapper" <<EOF
#!/usr/bin/env bash
echo "snapper \$*" >> "$CALLS"
case "\$*" in
  *list*)   echo "42 | pre | | data | root | number | mock"; exit "\${MOCK_SNAPPER_LIST_RC:-0}" ;;
  *create*) [ "\${MOCK_SNAP_CREATE_RC:-0}" = 0 ] || { echo "mock: No space left" >&2; exit 1; }
            echo 99; exit 0 ;;
  *) exit 0 ;;
esac
EOF
cat > "$BIN/pacman" <<EOF
#!/usr/bin/env bash
echo "pacman \$*" >> "$CALLS"
case "\$*" in
  "-Q "*) echo "\${2} 1.0-1"; exit 0 ;;
  "-Syu"*) exit "\${MOCK_PACMAN_RC:-0}" ;;
  *) exit 0 ;;
esac
EOF
cat > "$BIN/checkupdates" <<EOF
#!/usr/bin/env bash
echo "checkupdates" >> "$CALLS"
[ -n "\${MOCK_CHECKUPDATES_OUT:-}" ] && printf '%s\n' "\$MOCK_CHECKUPDATES_OUT"
exit "\${MOCK_CHECKUPDATES_RC:-2}"
EOF
cat > "$BIN/flatpak" <<EOF
#!/usr/bin/env bash
echo "flatpak \$*" >> "$CALLS"
exit 0
EOF
cat > "$BIN/systemctl" <<EOF
#!/usr/bin/env bash
echo "systemctl \$*" >> "$CALLS"
case "\$*" in *is-active*) echo "\${MOCK_GRUB_BTRFSD:-active}" ;; esac
exit 0
EOF
cat > "$BIN/df" <<EOF
#!/usr/bin/env bash
echo "Filesystem 1024-blocks Used Available Capacity Mounted on"
echo "/dev/vda2 20000000 5000000 \${MOCK_FREE_KB:-15000000} 25% /"
EOF
printf '#!/usr/bin/env bash\nexit 0\n' > "$BIN/notify-send"
chmod +x "$BIN"/*

export PATH="$BIN:$PATH"
export TUSHIOS_UPDATE_LOG="$STATE/updater.log"
export TUSHIOS_UPDATE_LOCK="$STATE/updater.lock"
export TUSHIOS_UPDATE_SNAPPER_CONFIG="$STATE/snapper-config"
export TUSHIOS_UPDATE_SNAP_PAC_HOOK="$STATE/no-hook"
export TUSHIOS_UPDATE_PACMAN_LOCK="$STATE/no-db.lck"
export TUSHIOS_UPDATE_STATE_DIR="$STATE/notify"
export TUSHIOS_UPDATE_SNAPSHOTS_DIR="$WORK/dot-snapshots"
export TUSHIOS_UPDATE_GRUB_BTRFS_CFG="$STATE/grub-btrfs.cfg"
export TUSHIOS_UPDATE_GRUB_WAIT=0
export TMPDIR="$WORK"

PASS=0; FAIL=0; SKIP=0
check() { # nome condizione(0/1) dettaglio
    if [ "$2" -eq 0 ]; then PASS=$((PASS+1)); echo "PASS $1";
    else FAIL=$((FAIL+1)); echo "FAIL $1 :: $3"; fi
}
run_upd() { # imposta OUT e RC
    OUT="$(bash "$UPDATER" "$@" </dev/null 2>&1)"; RC=$?
}

# --- Casi d'uso errato / dry-run (nessun privilegio) ----------------------
run_upd --rollback;            [ "$RC" -eq 2 ]; check "rollback-senza-numero rc2" $? "rc=$RC"
run_upd --rollback abc;        [ "$RC" -eq 2 ]; check "rollback-non-numerico rc2" $? "rc=$RC"
run_upd --rollback 0;          [ "$RC" -eq 2 ]; check "rollback-zero rc2" $? "rc=$RC"
run_upd --rollback 42 --dry-run
[ "$RC" -eq 0 ] && printf '%s' "$OUT" | grep -q 'pre-rollback'
check "rollback dry-run" $? "rc=$RC out=$OUT"
run_upd --check --yes;         [ "$RC" -eq 2 ]; check "yes-con-check rc2" $? "rc=$RC"
run_upd --rollback-info
[ "$RC" -eq 0 ] && printf '%s' "$OUT" | grep -q -- '--rollback <numero>' \
  && printf '%s' "$OUT" | grep -q 'NON usare "snapper rollback"'
check "rollback-info strada vera + avviso snapper" $? "rc=$RC"

# --- Regressione minima apply/check ---------------------------------------
touch "$STATE/grub-btrfs.cfg"   # voci GRUB fresche: nessuna attesa
MOCK_CHECKUPDATES_RC=0 MOCK_CHECKUPDATES_OUT='tushios-dummy-test 1.0-1 -> 1.1-1' \
    run_upd --apply --yes
[ "$RC" -eq 0 ] && grep -q 'pacman -Syu' "$CALLS" \
  && printf '%s' "$OUT" | grep -q 'Voci snapshot nel menu GRUB aggiornate'
check "apply ok + voci GRUB verificate" $? "rc=$RC out=$OUT"
# grub-btrfs.cfg stantio + attesa 0 => avviso, non silenzio
touch -d '2020-01-01' "$STATE/grub-btrfs.cfg"
MOCK_CHECKUPDATES_RC=0 MOCK_CHECKUPDATES_OUT='x 1 -> 2' run_upd --apply --yes
[ "$RC" -eq 0 ] && printf '%s' "$OUT" | grep -q 'non risultano ancora rigenerate'
check "apply voci GRUB stantie => avviso" $? "rc=$RC out=$OUT"
MOCK_CHECKUPDATES_RC=0 MOCK_CHECKUPDATES_OUT='x 1 -> 2' run_upd --check
[ "$RC" -eq 5 ]; check "check rc5" $? "rc=$RC"

# --- Rollback vero (mock) --------------------------------------------------
if [ "$EUID" -ne 0 ]; then
    SKIP=$((SKIP+1)); echo "SKIP rollback-vero: serve EUID 0 (sudo bash $0)"
else
    : > "$CALLS"
    run_upd --rollback 42 --yes
    ok=1
    [ "$RC" -eq 0 ] || ok=0
    [ "$(cat "$TOP/@/etc/marker" 2>/dev/null)" = "sistema-buono" ] || ok=0
    ls -d "$TOP"/@.pre-rollback-* >/dev/null 2>&1 || ok=0
    [ "$(cat "$TOP"/@.pre-rollback-*/etc/marker 2>/dev/null)" = "sistema-rotto" ] || ok=0
    grep -q 'mount -o subvolid=5 /dev/vda2' "$CALLS" || ok=0
    grep -q 'prima del rollback allo snapshot 42' "$CALLS" || ok=0
    [ "$ok" -eq 1 ]; check "rollback sostituisce @, backup conservato" $? "rc=$RC out=$OUT calls=$(cat "$CALLS")"

    # Snapshot inesistente: nessun tocco a @
    before="$(cat "$TOP/@/etc/marker")"
    run_upd --rollback 777 --yes
    [ "$RC" -eq 1 ] && [ "$(cat "$TOP/@/etc/marker")" = "$before" ]
    check "rollback snapshot assente: intatto" $? "rc=$RC out=$OUT"

    # Copia snapshot fallita: @ rimesso a posto
    MOCK_BTRFS_SNAPSHOT_RC=1 run_upd --rollback 43 --yes
    [ "$RC" -eq 1 ] && [ "$(cat "$TOP/@/etc/marker")" = "sistema-buono" ] \
      && printf '%s' "$OUT" | grep -q 'Sistema attuale ripristinato'
    check "rollback copia fallita: @ ripristinato" $? "rc=$RC out=$OUT"

    # Avviato da snapshot GRUB (sola lettura): niente snapshot di sicurezza,
    # sostituzione comunque riuscita.
    : > "$CALLS"
    MOCK_CUR_SUBVOL='@snapshots/42/snapshot' run_upd --rollback 43 --yes
    [ "$RC" -eq 0 ] && [ "$(cat "$TOP/@/etc/marker")" = "dopo-update" ] \
      && ! grep -q 'prima del rollback' "$CALLS"
    check "rollback da snapshot GRUB ro" $? "rc=$RC out=$OUT"

    # ext4: rifiuto pulito
    MOCK_FSTYPE=ext4 run_upd --rollback 42 --yes
    [ "$RC" -eq 4 ]; check "rollback ext4 rc4" $? "rc=$RC out=$OUT"
fi

echo "== mock-test: PASS=$PASS FAIL=$FAIL SKIP=$SKIP"
[ "$FAIL" -eq 0 ]
