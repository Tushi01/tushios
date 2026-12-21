#!/usr/bin/env bash
# check-pkglist.sh — controllo pkglist ISO (ISO13 G3, audit D1/F-P0-2).
# Il bug che deve rendere impossibile: provider virtuali Vulkan scelti
# dal default pacman (nvidia-utils + lib32-nvidia-utils in ISO senza
# dirlo, ICD lib32 Intel/AMD/nouveau assenti). Controlla, senza build:
#   1. lista esplicita (iso/packages.x86_64): ICD 64+32 bit e
#      vulkan-tools presenti come voci esplicite, niente duplicati,
#      niente nvidia-utils/lib32-nvidia-utils espliciti;
#   2. pkglist di build (formato "nome versione", come
#      docs/test-evidence/build/rebuild-*/pkglist.x86_64.txt o pacman -Q):
#      ICD 64+32 presenti, nvidia-utils/lib32-nvidia-utils ASSENTI
#      (il driver NVIDIA resta opt-in post-install: se un giorno lo si
#      vuole in ISO va dichiarato e questo controllo aggiornato con
#      --allow-nvidia, non aggirato in silenzio).
# Uso:
#   scripts/check-pkglist.sh [--packages FILE] [PKGLIST...]
# Senza argomenti: solo la lista esplicita di default.
# Exit: 0 ok, 1 violazioni, 2 uso/file mancante.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
PACKAGES="$REPO/iso/packages.x86_64"
ALLOW_NVIDIA=0
PKGLISTS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --packages) PACKAGES=${2:?--packages vuole un file}; shift 2 ;;
    --allow-nvidia) ALLOW_NVIDIA=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) PKGLISTS+=("$1"); shift ;;
  esac
done

REQUIRED=(vulkan-intel vulkan-radeon vulkan-nouveau vulkan-swrast
          lib32-vulkan-intel lib32-vulkan-radeon lib32-vulkan-nouveau
          lib32-vulkan-swrast vulkan-tools power-profiles-daemon)
FORBIDDEN=(nvidia-utils lib32-nvidia-utils)
FAIL=0
bad() { echo "FAIL $*"; FAIL=1; }
ok()  { echo "ok   $*"; }

# nomi da un file: prima colonna, via commenti/righe vuote
names_of() { awk 'NF && $1 !~ /^#/ {print $1}' "$1"; }

check_list() { # <etichetta> <file> <controlla-duplicati 0|1>
  local label=$1 file=$2 dup=$3 names p
  [ -f "$file" ] || { echo "check-pkglist: file assente: $file" >&2; exit 2; }
  names=$(names_of "$file")
  for p in "${REQUIRED[@]}"; do
    grep -qx "$p" <<<"$names" || bad "$label: manca $p"
  done
  if [ "$ALLOW_NVIDIA" = 0 ]; then
    for p in "${FORBIDDEN[@]}"; do
      grep -qx "$p" <<<"$names" && bad "$label: $p presente (provider implicito? driver NVIDIA deve restare opt-in)"
    done
  fi
  if [ "$dup" = 1 ]; then
    local d
    d=$(sort <<<"$names" | uniq -d)
    [ -n "$d" ] && bad "$label: duplicati: $(tr '\n' ' ' <<<"$d")"
  fi
  [ "$FAIL" = 0 ] && ok "$label: ICD Vulkan 64+32 espliciti, niente nvidia-utils"
}

check_list "packages.x86_64" "$PACKAGES" 1
for f in "${PKGLISTS[@]}"; do
  check_list "pkglist $f" "$f" 0
done
exit $FAIL
