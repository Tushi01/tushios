#!/usr/bin/env bash
# make-disk.sh — crea il disco qcow2 vuoto per il test di installazione.
# Matrice (docs/INSTALL-TEST-PLAN.md §1): 20G = caso minimo (T-INS-01),
# 60G = disco ampio (snapshot/Flatpak, seconda run). UEFI, disco intero.
#
# Uso:
#   make-disk.sh --size 20 --out out/qemu-runs/install-20/disk.qcow2
#   make-disk.sh --size 60 --out out/qemu-runs/install-60/disk.qcow2
#   make-disk.sh --size 20 --out <path> --force   # ricrea da zero (distruttivo)
set -u

SIZE=""; OUT=""; FORCE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --size)  SIZE="$2"; shift 2;;
    --out)   OUT="$2"; shift 2;;
    --force) FORCE=1; shift;;
    -h|--help) sed -n '2,10p' "$0"; exit 0;;
    *) echo "argomento sconosciuto: $1" >&2; exit 2;;
  esac
done

[ -n "$SIZE" ] || { echo "--size obbligatorio (20 o 60)" >&2; exit 2; }
[ -n "$OUT" ]  || { echo "--out obbligatorio (path .qcow2)" >&2; exit 2; }
case "$SIZE" in
  20|60) ;;
  *[!0-9]*|"") echo "--size deve essere un intero di GiB (matrice: 20 o 60)" >&2; exit 2;;
  *) echo "ATTENZIONE: ${SIZE}G fuori matrice (20/60): procedo comunque" >&2;;
esac
case "$OUT" in
  *.qcow2) ;;
  *) echo "--out deve finire in .qcow2 (protezione anti-cancellazione)" >&2; exit 2;;
esac
command -v qemu-img >/dev/null 2>&1 || { echo "qemu-img non trovato (pacchetto qemu-utils)" >&2; exit 1; }

if [ -e "$OUT" ]; then
  if [ "$FORCE" = 1 ]; then
    echo "ATTENZIONE: --force, cancello il disco esistente $OUT (installazione precedente persa)" >&2
    rm -f "$OUT"
  else
    echo "disco gia' esistente: $OUT (mai sovrascritto senza --force)" >&2
    qemu-img info "$OUT" >&2
    exit 1
  fi
fi

mkdir -p "$(dirname "$OUT")"
# Spazio host: il qcow2 cresce fino alla dimensione reale dell'installato
# (stima 8-15 GiB) + guest-ram.bin 3 GiB nella run-dir. Avvisa sotto 20 GiB liberi.
AVAIL_KB=$(df -Pk "$(dirname "$OUT")" | awk 'NR==2{print $4}')
if [ "${AVAIL_KB:-0}" -lt 20971520 ]; then
  echo "ATTENZIONE: meno di 20 GiB liberi su $(dirname "$OUT"): installazione+RAM file-backed potrebbero non starci" >&2
fi

qemu-img create -f qcow2 "$OUT" "${SIZE}G" || exit 1
qemu-img info "$OUT"
echo "disco pronto: $OUT (${SIZE}G virtuali, vuoto). Prossimo passo: run-install.sh (vedi docs/INSTALL-TEST-PLAN.md §4)"
