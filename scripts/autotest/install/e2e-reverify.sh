#!/usr/bin/env bash
# e2e-reverify.sh — compagno di docs/E2E-REVERIFY-ISO-NEXT.md.
# NON guida la GUI alla cieca: gate pre-volo, lancio VM (via
# run-install.sh/run-disk.sh esistenti), watch con screenshot durante
# le exec lunghe, checkpoint PASS/FAIL/NOT-TESTED dichiarati da chi
# guarda gli shot, raccolta evidenze. Calamares si guida a mano/agent
# con monitor.py shot/key/type/click, un passo per screenshot.
#
# Uso:
#   e2e-reverify.sh preflight --iso out/<iso> --run-dir out/qemu-runs/install-<n>
#   e2e-reverify.sh install   --iso out/<iso> --run-dir out/qemu-runs/install-<n>
#   e2e-reverify.sh watch     --run-dir <dir> [--minutes 180] [--every 300]
#   e2e-reverify.sh checkpoint --run-dir <dir> <nome> PASS|FAIL|NOT-TESTED "nota"
#   e2e-reverify.sh disk      --run-dir <dir>
#   e2e-reverify.sh collect   --run-dir <dir>
# Env: RAM=3072 SMP=4 VGA=std TB_SIZE=512 DISK_CACHE=unsafe (dichiarare!)
# Gate: rifiuta con altro QEMU vivo o build mkarchiso in corso.
set -u
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CMD="${1:-}"; [ $# -gt 0 ] && shift
ISO=""; RUN_DIR=""; MINUTES=180; EVERY=300; POS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --iso) ISO="$2"; shift 2;;
    --run-dir) RUN_DIR="$2"; shift 2;;
    --minutes) MINUTES="$2"; shift 2;;
    --every) EVERY="$2"; shift 2;;
    *) POS+=("$1"); shift;;
  esac
done
die() { echo "ERRORE: $*" >&2; exit 1; }
[ -n "$RUN_DIR" ] || die "--run-dir obbligatorio"
DISK="$RUN_DIR/disk.qcow2"

gate_no_contention() {
  pgrep -x qemu-system-x86_64 >/dev/null && die "altro QEMU vivo: contesa TCG, aspetta (pgrep -a qemu-system-x86_64)"
  pgrep -f 'mkarchiso|scripts/build\.sh' >/dev/null && die "build ISO in corso: aspetta che finisca"
  return 0
}

case "$CMD" in
preflight)
  [ -n "$ISO" ] && [ -f "$ISO" ] || die "--iso <file esistente> obbligatorio"
  gate_no_contention
  command -v qemu-system-x86_64 >/dev/null || die "qemu-system-x86_64 assente (docs/QEMU-HOST.md §2)"
  ls /usr/share/OVMF/OVMF_CODE_4M.fd >/dev/null 2>&1 || die "OVMF 4M assente"
  [ -e "$DISK" ] && die "disco gia' presente in $RUN_DIR: usa una run-dir nuova"
  mkdir -p "$RUN_DIR/shots"
  sha256sum "$ISO" | tee "$RUN_DIR/iso.sha256"
  stat -c 'iso_bytes=%s' "$ISO" >> "$RUN_DIR/iso.sha256"
  { date -Is; free -m; df -h "$RUN_DIR"; } > "$RUN_DIR/host-preflight.txt"
  avail_gb=$(df -Pk "$RUN_DIR" | awk 'NR==2{print int($4/1048576)}')
  [ "$avail_gb" -ge 25 ] || echo "ATTENZIONE: solo ${avail_gb} GiB liberi (<25)" >&2
  # Avviso statico: la verita' e' il mount.conf IN GUEST prima di Installa.
  mc=$(find "$SCRIPT_DIR/../../../packages/tushios-calamares-config" -name mount.conf 2>/dev/null | head -1)
  if [ -n "$mc" ] && ! grep -q extraMounts "$mc"; then
    echo "ATTENZIONE: $mc senza extraMounts (bug run22 /proc): verifica in guest prima dell'exec" >&2
  fi
  cat > "$RUN_DIR/verdict.md" <<'EOF'
# Verdetto riverifica E2E (compilare solo da evidenze)
ISO/SHA256/commit:
Binario: A prodotto | B livello2 (dichiarare)
T-INS-01: NOT TESTED
Live desktop VM: NOT TESTED
Boot da disco+login: NOT TESTED
Autotest installed: NOT TESTED
ASUS X541U / BIOS / LUKS / dual-boot: NOT TESTED (fuori run)
Deviazioni (cache, seriale, config): 
EOF
  echo "preflight OK. Prossimo: $0 install --iso $ISO --run-dir $RUN_DIR"
  echo "Poi guida Calamares con monitor.py; gate mount.conf extraMounts PRIMA di Installa."
  ;;
install)
  [ -n "$ISO" ] && [ -f "$ISO" ] || die "--iso obbligatorio"
  gate_no_contention
  [ -f "$RUN_DIR/iso.sha256" ] || die "preflight non eseguito per $RUN_DIR"
  grep -q "$(sha256sum "$ISO" | cut -d' ' -f1)" "$RUN_DIR/iso.sha256" || die "ISO diversa dal preflight"
  "$SCRIPT_DIR/make-disk.sh" --size 20 --out "$DISK"
  VGA="${VGA:-std}" TB_SIZE="${TB_SIZE:-512}" DISK_CACHE="${DISK_CACHE:-unsafe}" \
    "$SCRIPT_DIR/run-install.sh" --iso "$ISO" --disk "$DISK" --run-dir "$RUN_DIR" \
    --ram "${RAM:-3072}" --smp "${SMP:-4}"
  echo "VM viva. Shot: monitor.py --run-dir $RUN_DIR shot 00-grub"
  echo "Exec lunga: $0 watch --run-dir $RUN_DIR"
  ;;
watch)
  # Screenshot periodici + timeline finche' QEMU vive o scade il budget.
  # Non uccide la VM: a timeout dichiara e lascia decidere all'operatore.
  [ -f "$RUN_DIR/qemu.pid" ] || die "qemu.pid assente"
  pid=$(cat "$RUN_DIR/qemu.pid"); start=$(date +%s); deadline=$((start + MINUTES*60))
  echo -e "iso_time\telapsed_min\tdisk_bytes\tqemu_cpu_pct" >> "$RUN_DIR/timeline.tsv"
  while kill -0 "$pid" 2>/dev/null; do
    now=$(date +%s); el=$(( (now-start)/60 ))
    [ "$now" -ge "$deadline" ] && { echo "TIMEOUT ${MINUTES}m: VM ancora viva, run non conclusiva finche' non decidi"; exit 3; }
    "$SCRIPT_DIR/monitor.py" --run-dir "$RUN_DIR" shot "07-install-${el}m" || true
    printf '%s\t%s\t%s\t%s\n' "$(date -Is)" "$el" \
      "$(stat -c%s "$DISK" 2>/dev/null || echo 0)" \
      "$(ps -o %cpu= -p "$pid" 2>/dev/null | tr -d ' ')" >> "$RUN_DIR/timeline.tsv"
    sleep "$EVERY"
  done
  echo "QEMU uscito dopo $(( ($(date +%s)-start)/60 ))m (con -no-reboot: riavvio finale o crash, verifica shot/log)"
  ;;
checkpoint)
  [ "${#POS[@]}" -ge 2 ] || die "uso: checkpoint <nome> PASS|FAIL|NOT-TESTED [nota]"
  case "${POS[1]}" in PASS|FAIL|NOT-TESTED) ;; *) die "esito deve essere PASS|FAIL|NOT-TESTED";; esac
  printf '%s\t%s\t%s\t%s\n' "$(date -Is)" "${POS[0]}" "${POS[1]}" "${POS[2]:-}" >> "$RUN_DIR/checkpoints.tsv"
  tail -1 "$RUN_DIR/checkpoints.tsv"
  ;;
disk)
  gate_no_contention
  [ -f "$DISK" ] || die "disco assente: $DISK"
  VGA="${VGA:-std}" TB_SIZE="${TB_SIZE:-512}" DISK_CACHE="${DISK_CACHE:-unsafe}" \
    "$SCRIPT_DIR/run-disk.sh" --disk "$DISK" --run-dir "$RUN_DIR" \
    --ram "${RAM:-3072}" --smp "${SMP:-4}"
  echo "Boot senza ISO: shot ravvicinati GRUB, poi SDDM/login (checkpoint 11-13 del piano)"
  ;;
collect)
  mkdir -p "$RUN_DIR/evidence"
  for f in iso.sha256 host-preflight.txt command-install.txt command-disk.txt \
           started-install.txt started-disk.txt serial-install.log serial-disk.log \
           qemu-install.log qemu-disk.log timeline.tsv checkpoints.tsv verdict.md; do
    [ -f "$RUN_DIR/$f" ] && cp -a "$RUN_DIR/$f" "$RUN_DIR/evidence/"
  done
  ls "$RUN_DIR/shots" > "$RUN_DIR/evidence/shots-list.txt" 2>/dev/null || true
  echo "Evidenze in $RUN_DIR/evidence + shots/. Mancano da raccogliere in guest:"
  echo "  session.log Calamares completo, mount-conf.txt, target-state.txt, autotest summary.md"
  echo "Poi: copia shot chiave in docs/test-evidence/install-<n>/, aggiorna TEST-REPORT, rm guest-ram.bin"
  ;;
*) die "comando: preflight|install|watch|checkpoint|disk|collect (vedi header)";;
esac
