#!/usr/bin/env bash
# test-vm.sh — avvia l'ISO TushiOS in QEMU per il test (matrice spec:
# UEFI/BIOS, 4/8 GiB RAM, disco 20/60 GiB).
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

usage() {
    cat <<EOF
Uso: scripts/test-vm.sh [opzioni]

Avvia in QEMU l'ISO più recente in out/ (o quella indicata con --iso).

Opzioni:
  --uefi          Avvio UEFI con OVMF (default).
  --bios          Avvio BIOS legacy (SeaBIOS).
  --ram GIB       RAM della VM in GiB: 4 (default, PC minimo da spec) o 8.
  --disk GIB      Disco virtuale qcow2 in GiB: 20 (default) o 60.
                  Creato in .vm/ se assente; se esiste viene riusato
                  (mai cancellato automaticamente).
  --no-disk       Nessun disco: solo sessione live.
  --iso PATH      ISO da avviare (default: la più recente in out/).
  --vm-dir DIR    Directory per disco/variabili UEFI (default: .vm/).
  --no-kvm        Disabilita KVM anche se /dev/kvm è disponibile.
  --dry-run       Mostra il comando QEMU senza avviare nulla.
  -h, --help      Mostra questo aiuto.

KVM viene usato automaticamente se /dev/kvm è accessibile; senza KVM
l'emulazione è molto più lenta (avviso a video). Serve qemu-system-x86_64:
su Arch 'sudo pacman -S qemu-full edk2-ovmf', su Ubuntu/Debian
'sudo apt install qemu-system-x86 qemu-utils ovmf'.
EOF
}

FIRMWARE="uefi"
RAM_GB=4
DISK_GB=20
NO_DISK=0
NO_KVM=0
DRY_RUN=0
ISO_PATH=""
VM_DIR="$REPO_ROOT/.vm"

while (( $# > 0 )); do
    case "$1" in
        --uefi)    FIRMWARE="uefi"; shift ;;
        --bios)    FIRMWARE="bios"; shift ;;
        --no-disk) NO_DISK=1; shift ;;
        --no-kvm)  NO_KVM=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        --ram)     [[ $# -ge 2 ]] || die "--ram richiede un valore in GiB (4 o 8)." 2
                   RAM_GB="$2"; shift 2 ;;
        --disk)    [[ $# -ge 2 ]] || die "--disk richiede un valore in GiB (20 o 60)." 2
                   DISK_GB="$2"; shift 2 ;;
        --iso)     [[ $# -ge 2 ]] || die "--iso richiede un percorso." 2
                   ISO_PATH="$2"; shift 2 ;;
        --vm-dir)  [[ $# -ge 2 ]] || die "--vm-dir richiede una directory." 2
                   VM_DIR="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *)         err "opzione sconosciuta: $1"; usage >&2; exit 2 ;;
    esac
done

[[ "$RAM_GB" =~ ^[0-9]+$ ]] && (( RAM_GB >= 1 )) \
    || die "--ram deve essere un numero di GiB (matrice di test: 4 o 8)." 2
[[ "$DISK_GB" =~ ^[0-9]+$ ]] && (( DISK_GB >= 1 )) \
    || die "--disk deve essere un numero di GiB (matrice di test: 20 o 60)." 2
if [[ "$RAM_GB" != "4" && "$RAM_GB" != "8" ]]; then
    warn "RAM ${RAM_GB} GiB fuori dalla matrice di test della spec (4/8 GiB): procedo comunque."
fi
if [[ "$DISK_GB" != "20" && "$DISK_GB" != "60" ]]; then
    warn "Disco ${DISK_GB} GiB fuori dalla matrice di test della spec (20/60 GiB): procedo comunque."
fi

# --- ISO ---------------------------------------------------------------------
if [[ -z "$ISO_PATH" ]]; then
    ISO_PATH="$(latest_iso "$REPO_ROOT/out")"
    [[ -n "$ISO_PATH" ]] || die "nessuna ISO trovata in $REPO_ROOT/out: costruiscila prima con scripts/build.sh oppure indica --iso PATH."
fi
[[ -f "$ISO_PATH" ]] || die "ISO non trovata: $ISO_PATH"
log "ISO: $ISO_PATH"

# --- QEMU --------------------------------------------------------------------
QEMU_BIN="qemu-system-x86_64"
if ! have_cmd "$QEMU_BIN"; then
    if (( DRY_RUN )); then
        warn "$QEMU_BIN non trovato: in una esecuzione vera servirebbe QEMU (Arch: sudo pacman -S qemu-full edk2-ovmf; Ubuntu/Debian: sudo apt install qemu-system-x86 qemu-utils ovmf)."
    else
        die "$QEMU_BIN non trovato: installa QEMU per testare la ISO. Su Arch: sudo pacman -S qemu-full edk2-ovmf. Su Ubuntu/Debian: sudo apt install qemu-system-x86 qemu-utils ovmf."
    fi
fi

QEMU_ARGS=(
    -machine q35
    -m "$(( RAM_GB * 1024 ))"
    -smp "$(nproc 2>/dev/null | awk '{print ($1 > 4) ? 4 : $1}')"
    -cdrom "$ISO_PATH"
    -boot order=d,menu=on
    -device virtio-vga
    -device virtio-net-pci,netdev=net0
    -netdev user,id=net0
)

# KVM se disponibile.
if (( ! NO_KVM )) && [[ -r /dev/kvm && -w /dev/kvm ]]; then
    QEMU_ARGS+=(-enable-kvm -cpu host)
    log "KVM attivo."
else
    QEMU_ARGS+=(-cpu max)
    if (( NO_KVM )); then
        warn "KVM disabilitato con --no-kvm: emulazione lenta."
    else
        warn "/dev/kvm non accessibile: emulazione software, molto lenta. Controlla virtualizzazione nel BIOS e permessi su /dev/kvm."
    fi
fi

# --- Firmware UEFI (OVMF) ------------------------------------------------------
if [[ "$FIRMWARE" == "uefi" ]]; then
    OVMF_CODE=""
    OVMF_VARS_SRC=""
    for candidate in \
        /usr/share/edk2/x64/OVMF_CODE.4m.fd \
        /usr/share/edk2-ovmf/x64/OVMF_CODE.fd \
        /usr/share/edk2-ovmf/x64/OVMF_CODE.4m.fd \
        /usr/share/OVMF/OVMF_CODE_4M.fd \
        /usr/share/OVMF/OVMF_CODE.fd \
        /usr/share/qemu/OVMF.fd
    do
        if [[ -f "$candidate" ]]; then OVMF_CODE="$candidate"; break; fi
    done
    for candidate in \
        /usr/share/edk2/x64/OVMF_VARS.4m.fd \
        /usr/share/edk2-ovmf/x64/OVMF_VARS.fd \
        /usr/share/edk2-ovmf/x64/OVMF_VARS.4m.fd \
        /usr/share/OVMF/OVMF_VARS_4M.fd \
        /usr/share/OVMF/OVMF_VARS.fd
    do
        if [[ -f "$candidate" ]]; then OVMF_VARS_SRC="$candidate"; break; fi
    done

    if [[ -z "$OVMF_CODE" ]]; then
        if (( DRY_RUN )); then
            warn "firmware OVMF non trovato nei percorsi noti: in una esecuzione vera servirebbe edk2-ovmf (Arch) o ovmf (Ubuntu/Debian), oppure usa --bios."
            OVMF_CODE="<OVMF_CODE.fd>"
            OVMF_VARS_SRC="<OVMF_VARS.fd>"
        else
            die "firmware UEFI OVMF non trovato. Su Arch: sudo pacman -S edk2-ovmf. Su Ubuntu/Debian: sudo apt install ovmf. In alternativa prova --bios."
        fi
    fi

    # Le variabili UEFI devono essere scrivibili: copia personale in .vm/.
    OVMF_VARS="$VM_DIR/OVMF_VARS.fd"
    if (( DRY_RUN )); then
        log "[dry-run] copierei $OVMF_VARS_SRC in $OVMF_VARS (se assente)"
    else
        mkdir -p "$VM_DIR"
        if [[ ! -f "$OVMF_VARS" ]]; then
            [[ -n "$OVMF_VARS_SRC" ]] || die "template OVMF_VARS non trovato accanto a $OVMF_CODE."
            cp -- "$OVMF_VARS_SRC" "$OVMF_VARS"
        fi
    fi
    QEMU_ARGS+=(
        -drive "if=pflash,format=raw,readonly=on,file=$OVMF_CODE"
        -drive "if=pflash,format=raw,file=$OVMF_VARS"
    )
    log "Firmware: UEFI (OVMF: $OVMF_CODE)"
else
    log "Firmware: BIOS legacy (SeaBIOS)"
fi

# --- Disco virtuale ------------------------------------------------------------
if (( ! NO_DISK )); then
    DISK_PATH="$VM_DIR/tushios-test.qcow2"
    if [[ -f "$DISK_PATH" ]]; then
        log "Disco esistente riusato: $DISK_PATH (per ricrearlo da ${DISK_GB} GiB cancellalo a mano)."
    elif (( DRY_RUN )); then
        log "[dry-run] creerei il disco: qemu-img create -f qcow2 $DISK_PATH ${DISK_GB}G"
    elif have_cmd qemu-img; then
        mkdir -p "$VM_DIR"
        log "Creo disco virtuale da ${DISK_GB} GiB: $DISK_PATH"
        qemu-img create -f qcow2 "$DISK_PATH" "${DISK_GB}G" >/dev/null
    else
        warn "qemu-img non trovato e nessun disco esistente: avvio solo in live, senza disco. Installa qemu-utils (Ubuntu/Debian) o qemu-full (Arch) per il test di installazione."
        DISK_PATH=""
    fi
    if [[ -n "${DISK_PATH:-}" ]]; then
        QEMU_ARGS+=(-drive "file=$DISK_PATH,format=qcow2,if=virtio")
    fi
else
    log "Nessun disco (--no-disk): solo sessione live."
fi

log "RAM: ${RAM_GB} GiB — avvio QEMU (chiudi la finestra o Ctrl+C per uscire)..."
if (( DRY_RUN )); then
    log "[dry-run] eseguirei: $QEMU_BIN ${QEMU_ARGS[*]}"
    exit 0
fi
exec "$QEMU_BIN" "${QEMU_ARGS[@]}"
