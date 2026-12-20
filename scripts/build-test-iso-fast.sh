#!/usr/bin/env bash
# build-test-iso-fast.sh — ISO di TEST a decompressione rapida.
#
# NON è la ISO di rilascio: copia il profilo iso/ in una directory
# temporanea dentro out/ (gitignored), cambia SOLO la compressione
# squashfs in profiledef.sh e il nome ISO, poi chiama scripts/build.sh
# con --profile/--out dedicati. Il profilo vero iso/ non viene toccato
# (zstd-15 resta la scelta di rilascio). Scopo: far stare l'exec
# Calamares in TCG dentro la finestra host ~2h (docs/FAST-TEST-ISO.md).
#
# ATTENZIONE build nel chroot: workdir sempre /root/work, quindi NON
# lanciare in parallelo a un'altra build ISO. Output in out-fast/
# (gitignored via *.iso; la directory resta, cancellala a mano).
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"

COMP="lz4"
DRY_RUN=0
KEEP_PROFILE=0

usage() {
    cat <<EOF
Uso: scripts/build-test-iso-fast.sh [opzioni]

Costruisce una ISO di test identica a iso/ ma con squashfs a
decompressione rapida (default lz4, blocco 256K), per i test
installazione in QEMU TCG. Vedi docs/FAST-TEST-ISO.md.

Opzioni:
  --comp NOME   Compressione squashfs di test:
                  lz4    (default) decode molto più veloce di zstd,
                         ISO più grande (~+25-35% stimato)
                  zstd3  zstd livello 3, blocco 256K: ISO quasi
                         uguale, decode quasi uguale a zstd-15
                         (il livello incide su encode/ratio, non
                         sul decode): ripiego se il kernel non ha
                         CONFIG_SQUASHFS_LZ4
                  none   niente compressione (-noI -noD -noF -noX):
                         ISO ~3x, solo se il disco host lo regge
  --keep        Non cancellare il profilo temporaneo a fine build.
  --dry-run     Mostra profilo generato e comando, senza buildare.
  -h, --help    Questo aiuto.

Note:
  - Prima di fidarsi di lz4: in live, grep SQUASHFS_LZ4
    /proc/config.gz (o config del kernel in ISO). Se manca, il boot
    live fallisce: usare --comp zstd3.
  - La ISO prodotta si chiama tushios-fasttest-*.iso in out-fast/:
    mai pubblicarla, mai confonderla con la ISO di rilascio.
EOF
}

while (( $# > 0 )); do
    case "$1" in
        --comp) [[ $# -ge 2 ]] || { echo "--comp richiede un valore" >&2; exit 2; }
                COMP="$2"; shift 2 ;;
        --keep) KEEP_PROFILE=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "opzione sconosciuta: $1" >&2; usage >&2; exit 2 ;;
    esac
done

case "$COMP" in
    lz4)   TOOL_OPTIONS="('-comp' 'lz4' '-b' '256K')" ;;
    zstd3) TOOL_OPTIONS="('-comp' 'zstd' '-Xcompression-level' '3' '-b' '256K')" ;;
    none)  TOOL_OPTIONS="('-noI' '-noD' '-noF' '-noX')" ;;
    *) echo "--comp non valida: $COMP (lz4|zstd3|none)" >&2; exit 2 ;;
esac

mkdir -p "$REPO_ROOT/out"
PROFILE_DIR="$(mktemp -d "$REPO_ROOT/out/fast-profile.XXXXXX")"
cleanup() {
    if (( ! KEEP_PROFILE )); then
        rm -rf -- "$PROFILE_DIR"
    else
        echo "Profilo di test conservato: $PROFILE_DIR" >&2
    fi
}
trap cleanup EXIT

cp -a --no-preserve=ownership "$REPO_ROOT/iso/." "$PROFILE_DIR/"

# Solo due righe cambiano rispetto al profilo di rilascio:
# nome ISO (mai confondibile) e opzioni mksquashfs.
sed -i \
    -e 's|^iso_name=.*|iso_name="tushios-fasttest"|' \
    -e "s|^airootfs_image_tool_options=.*|airootfs_image_tool_options=$TOOL_OPTIONS|" \
    "$PROFILE_DIR/profiledef.sh"

# Verifica: le due sostituzioni devono essere avvenute davvero.
grep -qx 'iso_name="tushios-fasttest"' "$PROFILE_DIR/profiledef.sh" \
    || { echo "iso_name non sostituito in profiledef.sh di test" >&2; exit 1; }
grep -q "^airootfs_image_tool_options=$TOOL_OPTIONS\$" "$PROFILE_DIR/profiledef.sh" \
    || { echo "airootfs_image_tool_options non sostituito" >&2; exit 1; }
bash -n "$PROFILE_DIR/profiledef.sh"

echo "Profilo test: $PROFILE_DIR (comp=$COMP)" >&2
grep -E '^(iso_name|airootfs_image_tool_options)=' "$PROFILE_DIR/profiledef.sh" >&2

# build.sh vuole path profilo/out dentro il repo (traduzione chroot).
PROFILE_REL="${PROFILE_DIR#"$REPO_ROOT"/}"
if (( DRY_RUN )); then
    echo "[dry-run] eseguirei: $SCRIPT_DIR/build.sh --profile $PROFILE_REL --out out-fast" >&2
    echo "[dry-run] nessuna build avviata. Differenze dal profilo vero:" >&2
    diff -r --no-dereference "$REPO_ROOT/iso" "$PROFILE_DIR" >&2 || true
    exit 0
fi

"$SCRIPT_DIR/build.sh" --profile "$PROFILE_REL" --out out-fast
echo "ISO di test in $REPO_ROOT/out-fast/ (tushios-fasttest-*.iso): NON pubblicare." >&2
