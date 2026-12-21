#!/usr/bin/env bash
# run-unit-tests.sh — runner unico delle unit test dei pacchetti tushios-*.
#
# Scopre packages/tushios-*/tests/test_*.py e li esegue pacchetto per
# pacchetto con `python3 -m unittest discover` (niente pytest richiesto:
# le suite sono unittest). Prima di ISO13 ogni suite girava a mano e i
# risultati finivano citati in prosa ("49/49") senza un comando unico
# riproducibile (audit ISO13 area F, P0-2).
#
# Esito per pacchetto: PASS / FAIL / SKIP (nessun test trovato).
# Uscita: 0 se nessun FAIL, 1 se almeno un pacchetto fallisce,
# 2 per errori d'uso. I test GUI PyQt6 si auto-saltano se PyQt6 manca
# (conteggiati come skipped da unittest, non come PASS silenziosi:
# il riepilogo li mostra).
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${TUSHIOS_REPO_ROOT:-$(dirname -- "$SCRIPT_DIR")}"

usage() {
    cat <<EOF
Uso: scripts/run-unit-tests.sh [opzioni] [pacchetto...]

Esegue le unit test di tutti i pacchetti packages/tushios-*/tests/
(o solo di quelli nominati, es. tushios-welcome tushios-updater).

Opzioni:
  --list       Elenca pacchetti e file di test scoperti, senza eseguirli.
  -v           Output dettagliato di unittest (default: solo riepilogo
               per pacchetto; l'output completo si stampa comunque
               per i pacchetti FAIL).
  -h, --help   Mostra questo aiuto.

Ambiente: QT_QPA_PLATFORM=offscreen di default (test GUI senza display);
PYTHONDONTWRITEBYTECODE=1 (niente __pycache__ nel working tree).
EOF
}

LIST=0
VERBOSE=0
declare -a ONLY=()
while (( $# > 0 )); do
    case "$1" in
        --list) LIST=1; shift ;;
        -v|--verbose) VERBOSE=1; shift ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "opzione sconosciuta: $1" >&2; usage >&2; exit 2 ;;
        *) ONLY+=("$1"); shift ;;
    esac
done

command -v python3 >/dev/null 2>&1 || { echo "python3 non trovato." >&2; exit 2; }

# Scoperta pacchetti: packages/tushios-*/ con tests/test_*.py.
shopt -s nullglob
declare -a PKG_DIRS=("$REPO_ROOT"/packages/tushios-*/)
shopt -u nullglob
(( ${#PKG_DIRS[@]} > 0 )) || { echo "nessun pacchetto tushios-* in $REPO_ROOT/packages" >&2; exit 2; }

if (( ${#ONLY[@]} > 0 )); then
    declare -a FILTERED=()
    for want in "${ONLY[@]}"; do
        found=0
        for d in "${PKG_DIRS[@]}"; do
            if [[ "$(basename -- "$d")" == "$want" ]]; then
                FILTERED+=("$d"); found=1
            fi
        done
        (( found )) || { echo "pacchetto sconosciuto: $want" >&2; exit 2; }
    done
    PKG_DIRS=("${FILTERED[@]}")
fi

export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
export PYTHONDONTWRITEBYTECODE=1

declare -a ROWS=()
FAILURES=0
TOTAL_RUN=0
TOTAL_SKIPPED=0

for d in "${PKG_DIRS[@]}"; do
    name="$(basename -- "$d")"
    tests_dir="${d}tests"
    shopt -s nullglob
    declare -a test_files=("$tests_dir"/test_*.py)
    shopt -u nullglob
    if (( ${#test_files[@]} == 0 )); then
        ROWS+=("SKIP  $name  (nessun tests/test_*.py)")
        continue
    fi
    if (( LIST )); then
        ROWS+=("$name: ${test_files[*]##*/}")
        continue
    fi
    out="$(cd "$REPO_ROOT" && python3 -m unittest discover -s "$tests_dir" -v 2>&1)"
    rc=$?
    # unittest stampa "Ran N tests in Xs" e "OK"/"FAILED (failures=.., skipped=..)".
    ran="$(printf '%s\n' "$out" | sed -n 's/^Ran \([0-9]*\) tests\?.*/\1/p' | tail -n1)"
    skipped="$(printf '%s\n' "$out" | sed -n 's/.*skipped=\([0-9]*\).*/\1/p' | tail -n1)"
    ran="${ran:-0}"; skipped="${skipped:-0}"
    TOTAL_RUN=$(( TOTAL_RUN + ran ))
    TOTAL_SKIPPED=$(( TOTAL_SKIPPED + skipped ))
    if (( rc == 0 )); then
        ROWS+=("PASS  $name  ($ran test, $skipped skipped)")
        (( VERBOSE )) && printf '%s\n' "$out" >&2
    else
        ROWS+=("FAIL  $name  ($ran test, $skipped skipped, rc=$rc)")
        FAILURES=$(( FAILURES + 1 ))
        printf '\n===== %s: output unittest =====\n%s\n' "$name" "$out" >&2
    fi
done

printf '\n== Unit test pacchetti tushios-* ==\n'
printf '%s\n' "${ROWS[@]}"
if (( ! LIST )); then
    printf 'Totale: %d test eseguiti, %d skipped, %d pacchetti FAIL\n' \
        "$TOTAL_RUN" "$TOTAL_SKIPPED" "$FAILURES"
fi
(( FAILURES == 0 ))
