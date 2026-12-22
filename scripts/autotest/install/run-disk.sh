#!/usr/bin/env bash
# run-disk.sh — fase 2 del test installazione: avvia il sistema INSTALLATO
# dal disco qcow2, senza ISO, stessa run-dir della fase 1 (stessa
# OVMF_VARS.fd con la boot entry EFI creata da grub-install, stessa RAM
# file-backed). Verifiche post-install: docs/INSTALL-TEST-PLAN.md §7.
#
# Uso:
#   run-disk.sh --disk out/qemu-runs/install-20/disk.qcow2 \
#               --run-dir out/qemu-runs/install-20
#
# Niente -no-reboot di default: i riavvii interni servono (menu GRUB,
# voci snapshot grub-btrfs, secondo giro autotest). --no-reboot per
# far uscire QEMU al primo reboot del guest.
set -u

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../../.." && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

DISK=""; RUN_DIR=""; RAM=3072; SMP=2; SSH_PORT=2222
SHARE=0; NO_REBOOT=0; ALLOW_CONCURRENT=0; DRY_RUN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --disk)    DISK="$2"; shift 2;;
    --run-dir) RUN_DIR="$2"; shift 2;;
    --ram)     RAM="$2"; shift 2;;
    --smp)     SMP="$2"; shift 2;;
    --ssh-port) SSH_PORT="$2"; shift 2;;
    --share-autotest) SHARE=1; shift;;
    --no-reboot) NO_REBOOT=1; shift;;
    --allow-concurrent) ALLOW_CONCURRENT=1; shift;;
    --dry-run) DRY_RUN=1; shift;;
    -h|--help) sed -n '2,15p' "$0"; exit 0;;
    *) echo "argomento sconosciuto: $1" >&2; exit 2;;
  esac
done

[ -n "$DISK" ]    || die "--disk obbligatorio" 2
[ -n "$RUN_DIR" ] || die "--run-dir obbligatorio (la stessa della fase installazione)" 2
[ -f "$DISK" ] || die "disco non trovato: $DISK"
case "$RAM" in *[!0-9]*|"") die "--ram deve essere MB interi (default 3072)" 2;; esac
case "$SMP" in *[!0-9]*|"") die "--smp deve essere un intero (default 2)" 2;; esac

DISK="$(cd -- "$(dirname -- "$DISK")" && pwd)/$(basename -- "$DISK")"
mkdir -p "$RUN_DIR"
RUN_DIR="$(cd -- "$RUN_DIR" && pwd)"
if [ ! -f "$RUN_DIR/OVMF_VARS.fd" ]; then
    warn "OVMF_VARS.fd assente in run-dir: verra' creata da template, ma la boot entry EFI dell'installazione NON ci sara'."
    warn "Se la fase 1 ha usato un'altra run-dir, usa quella. Fallback atteso: EFI fallback /EFI/BOOT/BOOTX64.EFI (installEFIFallback: true) o menu OVMF."
fi

if [ "$DRY_RUN" = 0 ]; then check_no_other_qemu "$ALLOW_CONCURRENT"; fi
mem_warn "$RAM"
find_ovmf
prepare_vars "$RUN_DIR" 0
build_common_args "$RUN_DIR" "$RAM" "$SMP" "$SSH_PORT" "$SHARE" "$REPO_ROOT"
QEMU_ARGS+=(
    # DISK_CACHE: default writeback (QEMU); unsafe solo per run TCG
    # dichiarate (flush guest ignorati: disco da buttare se host cade).
    -drive "file=$DISK,format=qcow2,if=virtio,cache=${DISK_CACHE:-writeback}"
    -boot "order=c,menu=on"
)
[ "$NO_REBOOT" = 1 ] && QEMU_ARGS+=(-no-reboot)

if [ "$DRY_RUN" = 1 ]; then
    echo "nice -n 10 qemu-system-x86_64 ${QEMU_ARGS[*]} -serial file:$RUN_DIR/serial-disk.log"
    echo "[dry-run] niente avviato."
    exit 0
fi

log "boot da disco installato (nessuna ISO attaccata: se parte la live, e' un FAIL di procedura)"
launch_qemu "$RUN_DIR" "disk" "$RUN_DIR/serial-disk.log"
log "atteso: GRUB (timeout 5 s) -> SDDM con login (niente autologin) in ~4-9 min TCG. Shot ravvicinati all'inizio per il menu GRUB (§7)."
