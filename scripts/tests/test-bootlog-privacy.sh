#!/usr/bin/env bash
# Test statici bootlog privacy (ISO13 G5, audit E S4): permessi,
# opt-out, redazione, niente USB su installato, dichiarazione docs.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BOOTLOG="$ROOT/iso/airootfs/usr/local/bin/tushios-bootlog"
fail=0
check() { # check <desc> <grep-args...>
    local desc="$1"; shift
    if grep -qs "$@"; then echo "PASS $desc"; else
        echo "FAIL $desc"; fail=1; fi
}
check "opt-out cmdline" 'tushios.nobootlog' "$BOOTLOG"
check "opt-out file" '/etc/tushios/no-bootlog' "$BOOTLOG"
check "run dir 0700" 'install -d -m 0700 "$RUN_DIR"' "$BOOTLOG"
check "dump 0600" 'chmod 0600 "$DUMP"' "$BOOTLOG"
check "mai dump world-readable" -v 'chmod 0644 "$DUMP"' "$BOOTLOG" || true
if grep -qs 'chmod 0644' "$BOOTLOG"; then
    echo "FAIL chmod 0644 residuo"; fail=1; else
    echo "PASS nessun chmod 0644"; fi
check "installato sano nessun dump" 'sistema installato sano' "$BOOTLOG"
check "installato niente USB" 'nessuna copia su USB' "$BOOTLOG"
check "avviso privacy nel dump" 'ATTENZIONE PRIVACY' "$BOOTLOG"
check "dichiarato in PRIVACY" 'bootlog' "$ROOT/docs/PRIVACY.md"
check "opt-out in PRIVACY" 'tushios.nobootlog' "$ROOT/docs/PRIVACY.md"
# Redazione: estrai la funzione e provala su righe finte.
redact_src=$(sed -n '/^redact()/,/^}/p' "$BOOTLOG")
out=$(printf 'host %s mac aa:bb:cc:dd:ee:ff SSID=CasaMia serial=XYZ123\n' \
        "$(hostname)" | bash -c "$redact_src; redact")
case "$out" in
    *"<hostname>"*"<mac>"*"<redatto>"*) echo "PASS redazione" ;;
    *) echo "FAIL redazione: $out"; fail=1 ;;
esac
case "$out" in
    *CasaMia*|*XYZ123*|*aa:bb*) echo "FAIL redazione incompleta: $out"; fail=1 ;;
    *) echo "PASS nessun dato in chiaro" ;;
esac
exit $fail
