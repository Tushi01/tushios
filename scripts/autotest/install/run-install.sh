#!/usr/bin/env bash
# run-install.sh — fase 1 del test installazione: avvia la ISO live in QEMU
# UEFI con disco qcow2 vuoto attaccato, per installare con Calamares.
# Procedura screenshot-by-screenshot: docs/INSTALL-TEST-PLAN.md §4-§5.
#
# Uso:
#   run-install.sh --iso out/tushios-<data>-x86_64.iso \
#                  --disk out/qemu-runs/install-20/disk.qcow2 \
#                  --run-dir out/qemu-runs/install-20
#
# Default guest (verificati nelle run boot-uefi-01/02): 3072 MB RAM
# file-backed, smp 2, TCG tb-size=256, vga virtio, NAT + hostfwd ssh.
# -no-reboot e' attivo di default: quando Calamares a fine installazione
# riavvia (restartNowChecked), QEMU esce invece di ribootare la ISO:
# l'uscita di QEMU e' il segnale "installazione finita", poi si passa a
# run-disk.sh con la stessa run-dir (stessa OVMF_VARS.fd/boot entry).
set -u

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../../.." && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ISO=""; DISK=""; RUN_DIR=""; RAM=3072; SMP=2; SSH_PORT=2222
SHARE=0; ALLOW_REBOOT=0; ALLOW_CONCURRENT=0; RESET_VARS=0; DRY_RUN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --iso)     ISO="$2"; shift 2;;
    --disk)    DISK="$2"; shift 2;;
    --run-dir) RUN_DIR="$2"; shift 2;;
    --ram)     RAM="$2"; shift 2;;
    --smp)     SMP="$2"; shift 2;;
    --ssh-port) SSH_PORT="$2"; shift 2;;
    --share-autotest) SHARE=1; shift;;
    --allow-reboot) ALLOW_REBOOT=1; shift;;
    --allow-concurrent) ALLOW_CONCURRENT=1; shift;;
    --reset-vars) RESET_VARS=1; shift;;
    --dry-run) DRY_RUN=1; shift;;
    -h|--help) sed -n '2,17p' "$0"; exit 0;;
    *) echo "argomento sconosciuto: $1" >&2; exit 2;;
  esac
done

[ -n "$ISO" ]     || die "--iso obbligatorio" 2
[ -n "$DISK" ]    || die "--disk obbligatorio (crealo con make-disk.sh)" 2
[ -n "$RUN_DIR" ] || die "--run-dir obbligatorio (es. out/qemu-runs/install-20)" 2
[ -f "$ISO" ]  || die "ISO non trovata: $ISO"
[ -f "$DISK" ] || die "disco non trovato: $DISK (crealo con make-disk.sh --size 20 --out $DISK)"
case "$RAM" in *[!0-9]*|"") die "--ram deve essere MB interi (default 3072)" 2;; esac
case "$SMP" in *[!0-9]*|"") die "--smp deve essere un intero (default 2)" 2;; esac

# Path assoluti: QEMU gira in background, la cwd di chi lo lancia non conta.
ISO="$(cd -- "$(dirname -- "$ISO")" && pwd)/$(basename -- "$ISO")"
DISK="$(cd -- "$(dirname -- "$DISK")" && pwd)/$(basename -- "$DISK")"
mkdir -p "$RUN_DIR"
RUN_DIR="$(cd -- "$RUN_DIR" && pwd)"

if [ "$DRY_RUN" = 0 ]; then check_no_other_qemu "$ALLOW_CONCURRENT"; fi
mem_warn "$RAM"
find_ovmf
prepare_vars "$RUN_DIR" "$RESET_VARS"
build_common_args "$RUN_DIR" "$RAM" "$SMP" "$SSH_PORT" "$SHARE" "$REPO_ROOT"
QEMU_ARGS+=(
    -drive "file=$ISO,format=raw,media=cdrom,readonly=on,if=ide,index=2"
    # DISK_CACHE: default writeback (QEMU); unsafe solo per run TCG
    # dichiarate (flush guest ignorati: disco da buttare se host cade).
    -drive "file=$DISK,format=qcow2,if=virtio,cache=${DISK_CACHE:-writeback}"
    -boot "order=d,menu=on"
)
[ "$ALLOW_REBOOT" = 1 ] || QEMU_ARGS+=(-no-reboot)

if [ "$DRY_RUN" = 1 ]; then
    echo "nice -n 10 qemu-system-x86_64 ${QEMU_ARGS[*]} -serial file:$RUN_DIR/serial-install.log"
    echo "[dry-run] niente avviato. SHA256 ISO da registrare nel report: sha256sum $ISO"
    exit 0
fi

log "ISO: $ISO"
log "disco: $DISK (Calamares lo vedra' come /dev/vda, cancellazione intero disco)"
launch_qemu "$RUN_DIR" "install" "$RUN_DIR/serial-install.log"
log "atteso desktop live in TCG: ~6-10 min (run precedenti: welcome a 360-540 s). Shot a 60/240/420/600 s, poi §5 del piano."
