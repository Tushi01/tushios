# lib.sh — funzioni comuni per il test di installazione TushiOS in QEMU.
# Da includere (source) da run-install.sh / run-disk.sh. Non eseguire diretto.
# Contesto host: docs/QEMU-HOST.md (niente KVM, TCG, RAM file-backed 3072 MB)
# e docs/INSTALL-TEST-PLAN.md (procedura completa).

# die <messaggio> [codice]
die() { echo "ERRORE: $1" >&2; exit "${2:-1}"; }
warn() { echo "ATTENZIONE: $1" >&2; }
log() { echo "[install-test] $*"; }

# Rifiuta di partire se un altro QEMU e' gia' in esecuzione: su questo host
# (4 vCPU, niente KVM) due guest TCG insieme rendono i tempi inutilizzabili
# e rischiano OOM. --allow-concurrent negli script chiamanti lo scavalca.
check_no_other_qemu() {
    local allow="$1"
    if pgrep -x qemu-system-x86_64 >/dev/null 2>&1; then
        if [ "$allow" = 1 ]; then
            warn "altro qemu-system-x86_64 in esecuzione: procedo (--allow-concurrent), tempi TCG non affidabili"
        else
            die "un altro qemu-system-x86_64 e' gia' in esecuzione (pgrep -a qemu-system-x86_64). Aspetta che finisca o usa --allow-concurrent."
        fi
    fi
}

# Avviso (non blocco) se la RAM guest supera la MemAvailable host: con RAM
# file-backed il guest parte comunque, ma l'host paginera' su disco.
mem_warn() {
    local ram_mb="$1" avail_mb
    avail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
    log "host MemAvailable=${avail_mb}MB, guest RAM=${ram_mb}MB (file-backed)"
    if [ "$avail_mb" -gt 0 ] && [ "$ram_mb" -gt "$avail_mb" ]; then
        warn "RAM guest > MemAvailable: atteso paging su file guest-ram.bin, tempi piu' lunghi (vedi INSTALL-TEST-PLAN §1)"
    fi
}

# Trova CODE/VARS OVMF split (forma pflash verificata in QEMU-HOST §2).
# Imposta OVMF_CODE e OVMF_VARS_SRC, oppure esce con errore.
find_ovmf() {
    # Override esplicito (host con percorsi diversi, o dry-run senza ovmf).
    if [ -n "${OVMF_CODE:-}" ] && [ -n "${OVMF_VARS_SRC:-}" ]; then
        log "OVMF da env: CODE=$OVMF_CODE VARS=$OVMF_VARS_SRC"
        return 0
    fi
    local pair c v
    for pair in "/usr/share/OVMF/OVMF_CODE_4M.fd:/usr/share/OVMF/OVMF_VARS_4M.fd" \
                "/usr/share/edk2/x64/OVMF_CODE.4m.fd:/usr/share/edk2/x64/OVMF_VARS.4m.fd" \
                "/usr/share/OVMF/OVMF_CODE.fd:/usr/share/OVMF/OVMF_VARS.fd"; do
        c="${pair%%:*}"; v="${pair##*:}"
        if [ -f "$c" ] && [ -f "$v" ]; then
            OVMF_CODE="$c"; OVMF_VARS_SRC="$v"; return 0
        fi
    done
    die "OVMF split (CODE+VARS) non trovato: serve il pacchetto ovmf/edk2-ovmf (docs/QEMU-HOST.md §2)"
}

# prepare_vars <run-dir> <reset:0|1>
# La copia VARS vive nella run-dir e va RIUSATA tra fase installazione e
# fase boot-da-disco: contiene la boot entry EFI creata da grub-install.
# Viene ricopiata dal template solo se assente o con --reset-vars.
prepare_vars() {
    local run_dir="$1" reset="$2"
    if [ "$reset" = 1 ] || [ ! -f "$run_dir/OVMF_VARS.fd" ]; then
        cp "$OVMF_VARS_SRC" "$run_dir/OVMF_VARS.fd"
        log "OVMF_VARS.fd (ri)creata da template in $run_dir"
    else
        log "OVMF_VARS.fd esistente riusata (boot entry EFI conservata)"
    fi
}

# build_common_args <run-dir> <ram-mb> <smp> <ssh-port> <share-autotest:0|1> <repo-root>
# Env opzionali (default = comportamento storico): VGA=virtio|std,
# TB_SIZE=256, QEMU_NICE=10. VGA=std e TB_SIZE=512 usati nella run
# ISO13 2026-12-21: desktop virtio nero in TCG (llvmpipe, ISO9-13),
# std aveva dato desktop visibile nella bisezione ISO7.
# Riempie l'array globale QEMU_ARGS con la configurazione guest verificata
# nelle run boot-uefi-01/02: q35, RAM file-backed, TCG multi-thread
# tb-size=256, cpu max, vga virtio, monitor unix, NAT con romfile= vuoto,
# usb-tablet (coordinate assolute per mouse_move), RTC UTC.
# Se /dev/kvm e' scrivibile usa KVM (host futuri), altrimenti TCG.
build_common_args() {
    local run_dir="$1" ram_mb="$2" smp="$3" ssh_port="$4" share="$5" repo_root="$6"
    local accel_args cpu netdev
    if [ -w /dev/kvm ]; then
        accel_args=(-accel kvm); cpu="host"
        log "accel=KVM (/dev/kvm scrivibile)"
    else
        # QEMU 8.2: thread=multi e' proprieta' di -accel, NON di -machine.
        accel_args=(-accel "tcg,thread=multi,tb-size=${TB_SIZE:-256}"); cpu="max"
        log "accel=TCG (niente /dev/kvm su questo host)"
    fi
    netdev="user,id=net0"
    if [ "$ssh_port" != 0 ]; then
        # Solo per diagnosi post-install se sshd e' attivo nel guest;
        # innocuo se non lo e'. Ascolta solo su localhost host.
        netdev="$netdev,hostfwd=tcp:127.0.0.1:${ssh_port}-:22"
    fi
    QEMU_ARGS=(
        -machine "q35,memory-backend=mem"
        -object "memory-backend-file,id=mem,size=${ram_mb}M,mem-path=$run_dir/guest-ram.bin,share=on"
        "${accel_args[@]}" -cpu "$cpu" -smp "$smp" -m "$ram_mb"
        -display none -vga "${VGA:-virtio}"
        -monitor "unix:$run_dir/monitor.sock,server,nowait"
        -netdev "$netdev" -device virtio-net-pci,netdev=net0,romfile=
        -device qemu-xhci -device usb-tablet
        -rtc base=utc
        -drive "if=pflash,format=raw,readonly=on,file=$OVMF_CODE"
        -drive "if=pflash,format=raw,file=$run_dir/OVMF_VARS.fd"
    )
    if [ "$share" = 1 ]; then
        # 9p/virtfs per portare autotest+overlay nel guest senza rete.
        # NON ancora verificato su questa ISO (autotest README metodo C):
        # il percorso provato e' HTTP via NAT (10.0.2.2), vedi piano §7.
        QEMU_ARGS+=(-virtfs "local,path=$repo_root/scripts/autotest,mount_tag=autotest,security_model=none")
        warn "share 9p autotest attiva ma non verificata: se il guest non la monta, usa HTTP via NAT"
    fi
}

# launch_qemu <run-dir> <etichetta> <serial-log>
# Avvia QEMU in background (nice 10), registra comando/pid/orario nella
# run-dir e aspetta che il socket monitor risponda (max ~30 s).
# La VM resta viva: si interagisce con monitor.py, si chiude con quit.
launch_qemu() {
    local run_dir="$1" label="$2" serial_log="$3"
    QEMU_ARGS+=(-serial "file:$serial_log")
    if [ -f "$run_dir/qemu.pid" ] && kill -0 "$(cat "$run_dir/qemu.pid")" 2>/dev/null; then
        die "QEMU di questa run-dir e' gia' vivo (pid $(cat "$run_dir/qemu.pid")): chiudilo prima (monitor.py quit)"
    fi
    rm -f "$run_dir/monitor.sock"
    mkdir -p "$run_dir/shots"
    printf 'nice -n %s qemu-system-x86_64 %s\n' "${QEMU_NICE:-10}" "${QEMU_ARGS[*]}" > "$run_dir/command-$label.txt"
    date '+%Y-%m-%d %H:%M:%S %Z' > "$run_dir/started-$label.txt"
    log "comando: $(cat "$run_dir/command-$label.txt")"
    nohup nice -n "${QEMU_NICE:-10}" qemu-system-x86_64 "${QEMU_ARGS[@]}" > "$run_dir/qemu-$label.log" 2>&1 &
    echo $! > "$run_dir/qemu.pid"
    log "QEMU avviato pid=$! fase=$label run-dir=$run_dir"
    local i
    for i in $(seq 1 60); do
        [ -S "$run_dir/monitor.sock" ] && break
        kill -0 "$(cat "$run_dir/qemu.pid")" 2>/dev/null || break
        sleep 0.5
    done
    if [ ! -S "$run_dir/monitor.sock" ]; then
        echo "--- qemu-$label.log ---" >&2; cat "$run_dir/qemu-$label.log" >&2
        die "socket monitor non comparso entro 30 s: QEMU non partito?"
    fi
    log "monitor: $run_dir/monitor.sock  seriale: $serial_log"
    log "screenshot: scripts/autotest/install/monitor.py --run-dir $run_dir shot <nome>"
    log "chiusura pulita a fine fase: monitor.py --run-dir $run_dir quit (poi rm $run_dir/guest-ram.bin)"
}
