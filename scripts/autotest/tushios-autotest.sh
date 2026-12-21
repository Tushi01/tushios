#!/usr/bin/env bash
# tushios-autotest.sh — autotest TushiOS da eseguire DENTRO la VM
# (sessione live da ISO oppure sistema installato).
#
# Workstream E2. Metodo di iniezione, criteri e interpretazione:
# scripts/autotest/README.md. Report da compilare: docs/TEST-REPORT.md.
#
# Proprieta' garantite:
#   - SOLA LETTURA sul sistema: non installa, non abilita servizi, non
#     modifica configurazioni. Scrive solo il proprio log (--out) e,
#     se richiesto, la seriale (--serial).
#   - Niente rete richiesta: un run offline deve completare (la rete
#     assente e' WARN, non FAIL; vedi SVC-02).
#   - Output macchina-leggibile, una riga per controllo:
#       [PASS|FAIL|WARN|SKIP] <ID> <descrizione> :: <evidenza>
#     racchiuso tra TUSHIOS-AUTOTEST-BEGIN / TUSHIOS-AUTOTEST-END, cosi'
#     il log seriale dell'host (serial.log di QEMU) si puo' parsare con
#     scripts/autotest/parse-autotest-log.py anche se interleaved con
#     i messaggi del kernel (console=ttyS0).
#   - Codice di uscita: 0 = nessun FAIL (WARN ammessi), 1 = almeno un
#     FAIL, 2 = uso errato. Con --strict anche i WARN danno uscita 1.
#
# Esecuzione consigliata: da root (servizio systemd di test o
# `sudo ./tushios-autotest.sh`). Da utente normale alcuni controlli
# (regole ufw, subvolumi Btrfs, snapper, stato root) degradano a WARN
# "privilegi insufficienti" invece di chiedere la password: sudo viene
# usato solo in forma non interattiva (sudo -n).
#
# Attenzione TCG: su host senza KVM il boot puo' richiedere 5-20+ minuti
# (docs/QEMU-HOST.md). Per questo --wait ha default generoso e lo script
# aspetta graphical.target + sessione utente prima di giudicare i
# servizi: un FAIL "sddm non attivo" dopo 30 s in TCG non significa nulla.

set -u

VERSION="1"
MODE="auto"            # auto | live | installed
TARGET_USER=""         # default: tushios in live, primo utente reale se installato
WAIT_SECS=600          # attesa massima boot/sessione prima dei controlli
OUT_FILE=""            # default: /tmp/tushios-autotest-<data>.log
SERIAL_DEV=""          # es. /dev/ttyS0; vuoto = auto (solo se console=ttyS0 in cmdline)
NO_SERIAL=0
STRICT=0
ONLY=""                # prefisso ID da eseguire (es. BOOT, SVC, INST); vuoto = tutti
CMD_TIMEOUT="${AUTOTEST_CMD_TIMEOUT:-30}"   # timeout per singolo comando esterno
# Unita' systemd fallite tollerate (separate da spazio): se systemctl
# --failed elenca SOLO queste, BOOT-04 e' WARN invece di FAIL.
ALLOW_FAILED="${AUTOTEST_ALLOW_FAILED:-}"
# Soglie RAM a riposo in MiB (docs/TEST-PLAN.md T-PERF-02: desktop ben
# sotto 2 GiB su macchina da 4 GiB). Sopra WARN, oltre il limite FAIL.
RAM_WARN_MIB="${AUTOTEST_RAM_WARN_MIB:-2048}"
RAM_FAIL_MIB="${AUTOTEST_RAM_FAIL_MIB:-3200}"

usage() {
    cat <<'EOF'
Uso: tushios-autotest.sh [opzioni]

Autotest TushiOS dentro la VM (live o installato). Sola lettura.
Stampa [PASS|FAIL|WARN|SKIP] per controllo su stdout, su file e,
se attivo, sulla seriale. Uscita 0 = nessun FAIL, 1 = FAIL presenti.

Opzioni:
  --mode auto|live|installed  Modalita' (default auto: /run/archiso o
                               cmdline archiso = live, altrimenti installato)
  --user NOME                  Utente da verificare (default: tushios in
                               live; primo utente uid>=1000 se installato)
  --wait SECONDI               Attesa max per graphical.target + sessione
                               utente (default 600; in TCG il boot e' lento.
                               0 = nessun attesa, giudica subito)
  --out FILE                   Log su file (default /tmp/tushios-autotest-*.log;
                               "-" = nessun file)
  --serial DEV                 Scrivi anche su seriale (es. /dev/ttyS0).
                               Default: /dev/ttyS0 solo se console=ttyS0
                               e' nei parametri del kernel
  --no-serial                  Mai scrivere sulla seriale
  --only PREFISSO              Esegui solo i controlli con ID che inizia
                               cosi' (BOOT, SYS, SVC, USER, SKEL, APP,
                               LIVE, INST, PERF)
  --strict                     Anche i WARN fanno uscire con codice 1
  -h, --help                   Questo aiuto

Variabili d'ambiente:
  AUTOTEST_ALLOW_FAILED="unit1.service ..."  unita' fallite tollerate (WARN)
  AUTOTEST_CMD_TIMEOUT=30                    timeout per comando esterno
  AUTOTEST_RAM_WARN_MIB / AUTOTEST_RAM_FAIL_MIB  soglie RAM a riposo
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --mode)      [ $# -ge 2 ] || { echo "--mode richiede un valore" >&2; exit 2; }
                     MODE="$2"; shift 2 ;;
        --user)      [ $# -ge 2 ] || { echo "--user richiede un valore" >&2; exit 2; }
                     TARGET_USER="$2"; shift 2 ;;
        --wait)      [ $# -ge 2 ] || { echo "--wait richiede un valore" >&2; exit 2; }
                     WAIT_SECS="$2"; shift 2 ;;
        --out)       [ $# -ge 2 ] || { echo "--out richiede un valore" >&2; exit 2; }
                     OUT_FILE="$2"; shift 2 ;;
        --serial)    [ $# -ge 2 ] || { echo "--serial richiede un valore" >&2; exit 2; }
                     SERIAL_DEV="$2"; shift 2 ;;
        --no-serial) NO_SERIAL=1; shift ;;
        --only)      [ $# -ge 2 ] || { echo "--only richiede un valore" >&2; exit 2; }
                     ONLY="$2"; shift 2 ;;
        --strict)    STRICT=1; shift ;;
        -h|--help)   usage; exit 0 ;;
        *)           echo "opzione sconosciuta: $1" >&2; usage >&2; exit 2 ;;
    esac
done

case "$MODE" in auto|live|installed) ;; *) echo "--mode deve essere auto|live|installed" >&2; exit 2 ;; esac
case "$WAIT_SECS" in ''|*[!0-9]*) echo "--wait deve essere un numero di secondi" >&2; exit 2 ;; esac

# Locale originale conservata per i programmi che stampano in italiano
# (tushios-welcome --check, tushios-update --dry-run); per il parsing
# degli output di sistema si usa LC_ALL=C in modo deterministico.
ORIG_LANG="${LANG:-C.UTF-8}"
export LC_ALL=C

# ---------------------------------------------------------------- output
PASS_N=0; FAIL_N=0; WARN_N=0; SKIP_N=0
FAILED_IDS=""

if [ -z "$OUT_FILE" ]; then
    OUT_FILE="/tmp/tushios-autotest-$(date +%Y%m%d-%H%M%S).log"
fi
[ "$OUT_FILE" = "-" ] && OUT_FILE=""
if [ -n "$OUT_FILE" ]; then
    # Se il file non e' scrivibile si prosegue senza: il log su stdout /
    # seriale resta l'evidenza principale, specie in live (tmpfs).
    if ! ( >>"$OUT_FILE" ) 2>/dev/null; then
        echo "ATTENZIONE: log $OUT_FILE non scrivibile, proseguo senza file" >&2
        OUT_FILE=""
    fi
fi

CMDLINE="$(cat /proc/cmdline 2>/dev/null || true)"
if [ "$NO_SERIAL" = 1 ]; then
    SERIAL_DEV=""
elif [ -z "$SERIAL_DEV" ]; then
    case " $CMDLINE " in
        *" console=ttyS0"*) SERIAL_DEV="/dev/ttyS0" ;;
    esac
fi
if [ -n "$SERIAL_DEV" ]; then
    if [ -w "$SERIAL_DEV" ]; then
        # 115200 8n1 raw: coerente con console=ttyS0,115200n8.
        stty -F "$SERIAL_DEV" 115200 raw -echo 2>/dev/null || true
    else
        echo "ATTENZIONE: seriale $SERIAL_DEV non scrivibile, proseguo senza" >&2
        SERIAL_DEV=""
    fi
fi

emit() {  # emit <riga>: stdout + file + seriale, mai fatale
    printf '%s\n' "$1"
    [ -n "$OUT_FILE" ] && printf '%s\n' "$1" >>"$OUT_FILE" 2>/dev/null
    [ -n "$SERIAL_DEV" ] && printf '%s\r\n' "$1" >>"$SERIAL_DEV" 2>/dev/null
    return 0
}

emit_block() {  # emit_block <titolo> <testo multiriga>: evidenza grezza
    emit "--- $1 ---"
    if [ -n "$2" ]; then
        printf '%s\n' "$2" | while IFS= read -r line; do emit "    $line"; done
    else
        emit "    (vuoto)"
    fi
}

# should_run <ID>: rispetta --only (prefisso)
should_run() {
    [ -z "$ONLY" ] && return 0
    case "$1" in "$ONLY"*) return 0 ;; *) return 1 ;; esac
}

pass() { should_run "$1" || return 0; PASS_N=$((PASS_N+1)); emit "[PASS] $1 $2 :: $3"; }
fail() { should_run "$1" || return 0; FAIL_N=$((FAIL_N+1)); FAILED_IDS="$FAILED_IDS $1"; emit "[FAIL] $1 $2 :: $3"; }
warn() { should_run "$1" || return 0; WARN_N=$((WARN_N+1)); emit "[WARN] $1 $2 :: $3"; }
skip() { should_run "$1" || return 0; SKIP_N=$((SKIP_N+1)); emit "[SKIP] $1 $2 :: $3"; }
info() { emit "[INFO] $1"; }

# ------------------------------------------------------------ esecuzione
have() { command -v "$1" >/dev/null 2>&1; }

# run <cmd...>: esegue con timeout, cattura stdout+stderr in $RUN_OUT,
# codice in $RUN_RC. Non stampa nulla.
RUN_OUT=""; RUN_RC=0
run() {
    if have timeout; then
        RUN_OUT="$(timeout "$CMD_TIMEOUT" "$@" 2>&1)"; RUN_RC=$?
    else
        RUN_OUT="$("$@" 2>&1)"; RUN_RC=$?
    fi
}

# run_priv <cmd...>: come run, ma con privilegi se servono: root diretto,
# altrimenti sudo -n (mai interattivo). RUN_RC=126 se non possibile.
run_priv() {
    if [ "$(id -u)" = 0 ]; then
        run "$@"
    elif have sudo && sudo -n true 2>/dev/null; then
        run sudo -n "$@"
    else
        RUN_OUT="privilegi insufficienti (non root, sudo -n non disponibile)"
        RUN_RC=126
    fi
}

# run_as_user <cmd...>: esegue come utente target con ambiente di
# sessione (runtime dir + bus), per systemctl --user / pactl.
run_as_user() {
    local uid home
    uid="$(id -u "$TARGET_USER" 2>/dev/null || echo "")"
    home="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6)"
    [ -n "$home" ] || home="/home/$TARGET_USER"
    if [ "$(id -u)" = 0 ] && have runuser; then
        run runuser -u "$TARGET_USER" -- env \
            HOME="$home" XDG_RUNTIME_DIR="/run/user/$uid" \
            DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
            LANG="$ORIG_LANG" "$@"
    elif [ "$(id -un)" = "$TARGET_USER" ]; then
        run env XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$uid}" \
            LANG="$ORIG_LANG" "$@"
    elif have sudo && sudo -n true 2>/dev/null; then
        run sudo -n -u "$TARGET_USER" env \
            HOME="$home" XDG_RUNTIME_DIR="/run/user/$uid" \
            DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
            LANG="$ORIG_LANG" "$@"
    else
        RUN_OUT="impossibile eseguire come $TARGET_USER (servono root o sudo -n)"
        RUN_RC=126
    fi
}

# first_line <testo>: prima riga, troncata per l'evidenza su una riga.
first_line() {
    printf '%s' "$1" | head -n 1 | cut -c1-200
}

# contains <testo> <sottostringa>
contains() {
    case "$1" in *"$2"*) return 0 ;; *) return 1 ;; esac
}

# --- helper puri INST (niente stato globale: testabili con fixture) ---
# has_param <riga-cmdline> <parametro>: vero se il parametro e' un
# token della riga, nudo (quiet) o con valore (loglevel=3). Il match
# per token evita falsi positivi da sottostringa (es. "quiet" dentro
# un altro parametro, o subvol=/@ dentro subvol=/@home).
has_param() {
    local tok
    for tok in $1; do
        case "$tok" in "$2"|"$2="*) return 0 ;; esac
    done
    return 1
}

# has_root_subvol <riga-cmdline>: rootflags=subvol=/@ (o subvol=@,
# anche dentro una lista rootflags=a,subvol=/@,b). NON matcha
# subvol=/@home: il token deve finire li' o proseguire con virgola.
has_root_subvol() {
    local tok
    for tok in $1; do
        case "$tok" in
            rootflags=subvol=/@|rootflags=subvol=@|\
            rootflags=subvol=/@,*|rootflags=subvol=@,*|\
            rootflags=*,subvol=/@|rootflags=*,subvol=@|\
            rootflags=*,subvol=/@,*|rootflags=*,subvol=@,*)
                return 0 ;;
        esac
    done
    return 1
}

# grub_linux_lines <grub.cfg>: righe linux/linuxefi (voci reali, non
# commenti ne' riferimenti configfile a grub-btrfs.cfg).
grub_linux_lines() {
    grep -E '^[[:space:]]*(linux|linuxefi)[[:space:]]' "$1" 2>/dev/null || true
}

# fstab_options <fstab> <mountpoint>: opzioni (campo 4) della prima
# entry non commentata per quel mountpoint; vuoto se assente.
fstab_options() {
    awk -v mp="$2" '$1 !~ /^#/ && $2 == mp {print $4; exit}' "$1" 2>/dev/null
}

# opt_has <opzioni-csv> <opzione>: match per elemento della lista
# separata da virgole (compress=zstd:1 esatto, non prefisso).
opt_has() {
    case ",$1," in *",$2,"*) return 0 ;; *) return 1 ;; esac
}

# mimeapps_default <mimeapps.list> <mime>: valore in
# [Default Applications] per quel tipo; vuoto se assente.
mimeapps_default() {
    awk -v mime="$2" '
        /^\[Default Applications\]/ {sec=1; next}
        /^\[/ {sec=0}
        sec && index($0, mime "=") == 1 {print substr($0, length(mime)+2); exit}
    ' "$1" 2>/dev/null
}

# ini_key <file> <sezione> <chiave>: valore chiave= nella sezione
# [sezione] di un file INI/KDE; vuoto se assente.
ini_key() {
    awk -v sec="[$2]" -v key="$3" '
        $0 == sec {insec=1; next}
        /^\[/ {insec=0}
        insec && index($0, key "=") == 1 {print substr($0, length(key)+2); exit}
    ' "$1" 2>/dev/null
}
# --- fine helper puri INST ---

# ------------------------------------------------------- modo e utente
MODE_REASON=""
if [ "$MODE" = auto ]; then
    if [ -d /run/archiso ]; then
        MODE="live"; MODE_REASON="/run/archiso presente"
    elif contains "$CMDLINE" "archisolabel=" || contains "$CMDLINE" "archisobasedir="; then
        MODE="live"; MODE_REASON="parametri archiso in cmdline"
    else
        MODE="installed"; MODE_REASON="nessun marcatore archiso"
    fi
else
    MODE_REASON="forzato con --mode"
fi

if [ -z "$TARGET_USER" ]; then
    if [ "$MODE" = live ]; then
        TARGET_USER="tushios"
    elif [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then
        TARGET_USER="$SUDO_USER"
    else
        # Primo utente reale (uid 1000-60000, shell di login), preferendo
        # un nome diverso dall'utente live residuo.
        TARGET_USER="$(getent passwd | awk -F: '$3>=1000 && $3<=60000 && $7 !~ /(nologin|false)$/ && $1!="tushios" {print $1; exit}')"
        [ -n "$TARGET_USER" ] || TARGET_USER="$(getent passwd | awk -F: '$3>=1000 && $3<=60000 && $7 !~ /(nologin|false)$/ {print $1; exit}')"
        [ -n "$TARGET_USER" ] || TARGET_USER="tushios"
    fi
fi
TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || echo "")"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6)"
[ -n "$TARGET_HOME" ] || TARGET_HOME="/home/$TARGET_USER"

# ------------------------------------------------------------ intestazione
START_EPOCH="$(date +%s)"
emit "TUSHIOS-AUTOTEST-BEGIN v$VERSION mode=$MODE user=$TARGET_USER date=$(date -Is 2>/dev/null || date) kernel=$(uname -r) host=$(hostname 2>/dev/null || echo '?')"
info "modo=$MODE ($MODE_REASON) utente=$TARGET_USER uid=${TARGET_UID:-?} home=$TARGET_HOME esecutore=$(id -un) wait=${WAIT_SECS}s only=${ONLY:-tutti}"
info "cmdline: $CMDLINE"
[ -n "$OUT_FILE" ] && info "log su file: $OUT_FILE"
[ -n "$SERIAL_DEV" ] && info "log su seriale: $SERIAL_DEV"

# ------------------------------------------------------------ attesa boot
# In TCG graphical.target e la sessione Plasma possono arrivare molti
# minuti dopo l'avvio del servizio di autotest. Si aspetta, stampando
# un segno di vita ogni ~60 s sulla seriale, poi si giudica comunque:
# scaduto il timeout i controlli producono FAIL con l'evidenza vera.
if [ "$WAIT_SECS" -gt 0 ]; then
    waited=0
    while [ "$waited" -lt "$WAIT_SECS" ]; do
        graphical="$(systemctl is-active graphical.target 2>/dev/null || true)"
        flathub_state="$(systemctl is-active tushios-flathub.service 2>/dev/null || true)"
        session_ok=0
        [ -n "$TARGET_UID" ] && [ -d "/run/user/$TARGET_UID" ] && session_ok=1
        # tushios-flathub (oneshot, rete) puo' essere ancora in corso:
        # aspettarlo evita un FAIL spurio sul remote Flathub, ma solo
        # finche' e' "activating", mai oltre il timeout globale.
        if [ "$graphical" = active ] && [ "$session_ok" = 1 ] && [ "$flathub_state" != activating ]; then
            break
        fi
        if [ $((waited % 60)) = 0 ]; then
            info "attesa boot/sessione: ${waited}s/${WAIT_SECS}s graphical=${graphical:-?} sessione_utente=$session_ok flathub=${flathub_state:-n/d}"
        fi
        sleep 5
        waited=$((waited + 5))
    done
    info "attesa terminata dopo ${waited}s (limite ${WAIT_SECS}s)"
fi

# ================================================================= BOOT
# BOOT-01: target di default grafico (desktop, non solo console).
run systemctl get-default
if [ "$RUN_RC" = 0 ] && [ "$(first_line "$RUN_OUT")" = "graphical.target" ]; then
    pass BOOT-01 "target di default" "get-default=graphical.target"
else
    fail BOOT-01 "target di default" "get-default=$(first_line "$RUN_OUT") rc=$RUN_RC (atteso graphical.target)"
fi

# BOOT-02: graphical.target effettivamente raggiunto.
run systemctl is-active graphical.target
if [ "$(first_line "$RUN_OUT")" = active ]; then
    pass BOOT-02 "graphical.target raggiunto" "is-active=active"
else
    fail BOOT-02 "graphical.target raggiunto" "is-active=$(first_line "$RUN_OUT") (in TCG verificare prima di aver atteso abbastanza: --wait)"
fi

# BOOT-03: desktop Plasma davvero in esecuzione per l'utente target
# (sddm attivo da solo non prova che la sessione sia partita).
if [ -z "$TARGET_UID" ]; then
    skip BOOT-03 "sessione Plasma utente" "utente $TARGET_USER inesistente"
elif have pgrep && pgrep -u "$TARGET_UID" -x plasmashell >/dev/null 2>&1; then
    kwin="$(pgrep -u "$TARGET_UID" -x kwin_wayland >/dev/null 2>&1 && echo kwin_wayland || echo 'kwin_wayland assente')"
    pass BOOT-03 "sessione Plasma utente" "plasmashell attivo per $TARGET_USER, $kwin"
elif [ "$MODE" = live ]; then
    fail BOOT-03 "sessione Plasma utente" "plasmashell non in esecuzione per $TARGET_USER (autologin live atteso)"
else
    warn BOOT-03 "sessione Plasma utente" "plasmashell non in esecuzione per $TARGET_USER (autotest prima del login? rieseguire dopo l'accesso)"
fi

# BOOT-04: nessuna unita' systemd fallita (allowlist tollerata = WARN).
run systemctl --failed --no-legend --no-pager
# Prima colonna = nome unita' (tollerando un eventuale bullet iniziale).
failed_units="$(printf '%s\n' "$RUN_OUT" | sed 's/^[^A-Za-z0-9_@.:-]*//' | awk 'NF {print $1}' \
    | grep -E '\.(service|socket|timer|target|mount|path|slice|scope|device)$' || true)"
if [ "$RUN_RC" != 0 ] && [ -z "$failed_units" ]; then
    fail BOOT-04 "nessuna unita' systemd fallita" "systemctl --failed rc=$RUN_RC: $(first_line "$RUN_OUT")"
elif [ -z "$failed_units" ]; then
    pass BOOT-04 "nessuna unita' systemd fallita" "systemctl --failed: 0 unita'"
else
    unexpected=""
    for unit in $failed_units; do
        case " $ALLOW_FAILED " in
            *" $unit "*) ;;
            *) unexpected="$unexpected $unit" ;;
        esac
    done
    if [ -z "$unexpected" ]; then
        warn BOOT-04 "nessuna unita' systemd fallita" "solo unita' tollerate (AUTOTEST_ALLOW_FAILED): $(printf '%s' "$failed_units" | tr '\n' ' ')"
    else
        fail BOOT-04 "nessuna unita' systemd fallita" "fallite:$(printf '%s' "$failed_units" | tr '\n' ' ')"
    fi
fi

# BOOT-05: kernel LTS di default (spec: linux-lts).
kernel_rel="$(uname -r)"
if contains "$kernel_rel" "-lts"; then
    pass BOOT-05 "kernel linux-lts" "uname -r=$kernel_rel"
else
    fail BOOT-05 "kernel linux-lts" "uname -r=$kernel_rel (atteso suffisso -lts)"
fi

# BOOT-06: tempo di boot registrato (systemd-analyze). Nessuna soglia:
# in TCG i tempi non sono confrontabili con KVM/nativo (QEMU-HOST.md);
# il criterio e' registrare il valore e confrontare solo run omogenee.
run systemd-analyze time
if [ "$RUN_RC" = 0 ]; then
    pass BOOT-06 "tempo boot registrato" "$(first_line "$RUN_OUT")"
else
    warn BOOT-06 "tempo boot registrato" "systemd-analyze rc=$RUN_RC: $(first_line "$RUN_OUT") (boot forse non ancora concluso)"
fi
run systemd-analyze blame --no-pager
blame_top="$(printf '%s\n' "$RUN_OUT" | head -n 10)"

# ================================================================== SYS
# SYS-01: identita' TushiOS in os-release.
osr=""
[ -r /etc/os-release ] && osr="$(cat /etc/os-release)"
osr_id="$(printf '%s\n' "$osr" | sed -n 's/^ID=//p' | head -n1 | tr -d '"')"
osr_pretty="$(printf '%s\n' "$osr" | sed -n 's/^PRETTY_NAME=//p' | head -n1 | tr -d '"')"
if [ "$osr_id" = tushios ]; then
    pass SYS-01 "os-release TushiOS" "ID=tushios PRETTY_NAME=$osr_pretty"
else
    fail SYS-01 "os-release TushiOS" "ID=${osr_id:-assente} PRETTY_NAME=${osr_pretty:-assente} (atteso ID=tushios)"
fi

# SYS-02: locale italiano di sistema.
locale_conf=""
[ -r /etc/locale.conf ] && locale_conf="$(cat /etc/locale.conf)"
lang_conf="$(printf '%s\n' "$locale_conf" | sed -n 's/^LANG=//p' | head -n1)"
run locale -a
if contains "$RUN_OUT" "it_IT.utf8" || contains "$RUN_OUT" "it_IT.UTF-8"; then
    locale_gen="it_IT.UTF-8 generata"
else
    locale_gen="it_IT.UTF-8 NON in locale -a"
fi
if [ "$lang_conf" = "it_IT.UTF-8" ] && [ "$locale_gen" != "it_IT.UTF-8 NON in locale -a" ]; then
    pass SYS-02 "locale italiano" "LANG=$lang_conf, $locale_gen"
elif [ "$lang_conf" = "it_IT.UTF-8" ]; then
    fail SYS-02 "locale italiano" "LANG=$lang_conf ma $locale_gen"
else
    fail SYS-02 "locale italiano" "LANG=${lang_conf:-assente} in /etc/locale.conf, $locale_gen (atteso it_IT.UTF-8)"
fi

# SYS-03: tastiera console italiana e fuso orario (default attesi;
# su installato l'utente puo' averli cambiati: WARN, non FAIL).
keymap="$(sed -n 's/^KEYMAP=//p' /etc/vconsole.conf 2>/dev/null | head -n1)"
tz="$(readlink /etc/localtime 2>/dev/null | sed 's|.*/zoneinfo/||')"
if [ "$keymap" = it ] && [ "$tz" = "Europe/Rome" ]; then
    pass SYS-03 "tastiera IT e fuso Europe/Rome" "KEYMAP=it TZ=Europe/Rome"
else
    warn SYS-03 "tastiera IT e fuso Europe/Rome" "KEYMAP=${keymap:-?} TZ=${tz:-?} (default attesi it / Europe/Rome)"
fi

# ================================================================= PERF
mem_total_kib="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
mem_total_mib=$(( ${mem_total_kib:-0} / 1024 ))

# PERF-01: RAM a riposo (free). Soglie da TEST-PLAN T-PERF-02.
run free -m
free_mem_line="$(printf '%s\n' "$RUN_OUT" | awk '/^Mem:/ {print}')"
ram_used_mib="$(printf '%s\n' "$free_mem_line" | awk '{print $3}')"
ram_avail_mib="$(printf '%s\n' "$free_mem_line" | awk '{print $7}')"
case "$ram_used_mib" in ''|*[!0-9]*) ram_used_mib="" ;; esac
if [ -z "$ram_used_mib" ]; then
    warn PERF-01 "RAM a riposo" "free non interpretabile: $(first_line "$RUN_OUT")"
elif [ "$ram_used_mib" -gt "$RAM_FAIL_MIB" ]; then
    fail PERF-01 "RAM a riposo" "usata=${ram_used_mib}MiB disponibile=${ram_avail_mib:-?}MiB totale=${mem_total_mib}MiB (soglia FAIL ${RAM_FAIL_MIB}MiB; chiudere le app e rieseguire)"
elif [ "$ram_used_mib" -gt "$RAM_WARN_MIB" ]; then
    warn PERF-01 "RAM a riposo" "usata=${ram_used_mib}MiB disponibile=${ram_avail_mib:-?}MiB totale=${mem_total_mib}MiB (soglia WARN ${RAM_WARN_MIB}MiB)"
else
    pass PERF-01 "RAM a riposo" "usata=${ram_used_mib}MiB disponibile=${ram_avail_mib:-?}MiB totale=${mem_total_mib}MiB"
fi

# PERF-02: zram attiva, dimensione attesa min(RAM/2, 4GiB), zstd.
# Config: /etc/systemd/zram-generator.conf (zram-size = min(ram/2, 4096)).
expected_zram_mib=$(( mem_total_mib / 2 ))
[ "$expected_zram_mib" -gt 4096 ] && expected_zram_mib=4096
if ! have zramctl; then
    fail PERF-02 "zram attiva e dimensionata" "zramctl assente (pacchetto util-linux/zram-generator?)"
else
    run zramctl --bytes --noheadings --output NAME,DISKSIZE,ALGORITHM
    zram_line="$(printf '%s\n' "$RUN_OUT" | grep -E 'zram0' | head -n1)"
    zram_bytes="$(printf '%s\n' "$zram_line" | awk '{print $2}')"
    zram_algo="$(printf '%s\n' "$zram_line" | awk '{print $3}')"
    case "$zram_bytes" in ''|*[!0-9]*) zram_bytes=0 ;; esac
    zram_mib=$(( zram_bytes / 1048576 ))
    run swapon --show=NAME,TYPE,SIZE,PRIO --noheadings
    swap_evidence="$(printf '%s\n' "$RUN_OUT" | grep zram | head -n1)"
    if [ "$zram_bytes" = 0 ]; then
        fail PERF-02 "zram attiva e dimensionata" "nessun /dev/zram0 in zramctl (attesi ~${expected_zram_mib}MiB)"
    elif [ -z "$swap_evidence" ]; then
        fail PERF-02 "zram attiva e dimensionata" "zram0=${zram_mib}MiB algo=${zram_algo:-?} ma non attiva come swap (swapon senza zram)"
    else
        # Tolleranza +-15% sull'atteso: arrotondamenti del generatore e
        # RAM vista dal kernel (riservata firmware) spostano il valore.
        low=$(( expected_zram_mib * 85 / 100 ))
        high=$(( expected_zram_mib * 115 / 100 + 64 ))
        if [ "$zram_mib" -ge "$low" ] && [ "$zram_mib" -le "$high" ] && [ "$zram_algo" = zstd ]; then
            pass PERF-02 "zram attiva e dimensionata" "zram0=${zram_mib}MiB attesi~${expected_zram_mib}MiB algo=zstd swap: $swap_evidence"
        elif [ "$zram_algo" != zstd ]; then
            warn PERF-02 "zram attiva e dimensionata" "zram0=${zram_mib}MiB attesi~${expected_zram_mib}MiB ma algoritmo=${zram_algo:-?} (atteso zstd)"
        else
            warn PERF-02 "zram attiva e dimensionata" "zram0=${zram_mib}MiB fuori tolleranza rispetto ad attesi~${expected_zram_mib}MiB (RAM totale ${mem_total_mib}MiB)"
        fi
    fi
fi

# ================================================================== SVC
# check_service <ID> <unita'> <descrizione>: attivo + abilitato.
check_service() {
    local id="$1" unit="$2" desc="$3" active enabled
    run systemctl is-active "$unit";  active="$(first_line "$RUN_OUT")"
    run systemctl is-enabled "$unit"; enabled="$(first_line "$RUN_OUT")"
    if [ "$active" = active ] && { [ "$enabled" = enabled ] || [ "$enabled" = alias ] || [ "$enabled" = static ]; }; then
        pass "$id" "$desc" "$unit active/enabled"
    elif [ "$active" = active ]; then
        warn "$id" "$desc" "$unit active ma is-enabled=$enabled (al riavvio potrebbe non partire)"
    else
        fail "$id" "$desc" "$unit is-active=$active is-enabled=$enabled"
    fi
}

# SVC-01: SDDM (display manager).
dm_link="$(readlink /etc/systemd/system/display-manager.service 2>/dev/null || true)"
check_service SVC-01 sddm.service "servizio SDDM"
info "display-manager.service -> ${dm_link:-assente}"
sddm_theme="$(grep -Rhs '^Current=' /etc/sddm.conf.d/ 2>/dev/null | tail -n1 | cut -d= -f2)"
if [ "$sddm_theme" = tushios ]; then
    pass SVC-01b "tema SDDM TushiOS" "Current=tushios in /etc/sddm.conf.d"
else
    warn SVC-01b "tema SDDM TushiOS" "Current=${sddm_theme:-non impostato} (atteso tushios)"
fi

# SVC-02: NetworkManager. Connettivita' assente = WARN (run offline
# legittimo, TEST-PLAN T-INS-08), servizio giu' = FAIL.
check_service SVC-02 NetworkManager.service "servizio NetworkManager"
if have nmcli; then
    run nmcli -t -f STATE,CONNECTIVITY general status
    nm_state="$(first_line "$RUN_OUT")"
    run ip -brief address
    ip_evidence="$(printf '%s\n' "$RUN_OUT" | grep -v '^lo ' | head -n2 | tr '\n' ';')"
    case "$nm_state" in
        *":full"*|*":limited"*)
            pass SVC-02b "rete connessa" "nmcli=$nm_state indirizzi: $ip_evidence" ;;
        *)
            warn SVC-02b "rete connessa" "nmcli=${nm_state:-?} indirizzi: ${ip_evidence:-nessuno} (offline? in QEMU NAT atteso 10.0.2.15)" ;;
    esac
else
    warn SVC-02b "rete connessa" "nmcli assente"
fi

# SVC-03: ufw attivo con policy deny-in / allow-out.
check_service SVC-03 ufw.service "servizio ufw"
run_priv ufw status verbose
if [ "$RUN_RC" = 126 ]; then
    warn SVC-03b "regole ufw" "$RUN_OUT: impossibile leggere 'ufw status verbose' (rieseguire da root)"
elif contains "$RUN_OUT" "Status: active" \
     && contains "$RUN_OUT" "deny (incoming)" \
     && contains "$RUN_OUT" "allow (outgoing)"; then
    ufw_default="$(printf '%s\n' "$RUN_OUT" | grep '^Default:' | head -n1)"
    pass SVC-03b "regole ufw" "Status: active; $ufw_default"
elif contains "$RUN_OUT" "Status: inactive"; then
    fail SVC-03b "regole ufw" "ufw Status: inactive (atteso active, deny incoming / allow outgoing)"
else
    fail SVC-03b "regole ufw" "output inatteso rc=$RUN_RC: $(first_line "$RUN_OUT")"
fi

# SVC-04: Bluetooth. In QEMU senza device BT l'adattatore non esiste:
# servizio abilitato ma inattivo senza hci = WARN documentato, non FAIL.
run systemctl is-enabled bluetooth.service; bt_enabled="$(first_line "$RUN_OUT")"
run systemctl is-active bluetooth.service;  bt_active="$(first_line "$RUN_OUT")"
bt_hci="$(ls /sys/class/bluetooth 2>/dev/null | head -n1)"
if [ "$bt_active" = active ]; then
    pass SVC-04 "servizio Bluetooth" "bluetooth active/enabled=$bt_enabled adattatore=${bt_hci:-nessuno}"
elif [ -z "$bt_hci" ] && [ "$bt_enabled" = enabled ]; then
    warn SVC-04 "servizio Bluetooth" "bluetooth enabled ma is-active=$bt_active e nessun adattatore hci (normale in QEMU senza device BT; verificare su hardware)"
else
    fail SVC-04 "servizio Bluetooth" "bluetooth is-active=$bt_active is-enabled=$bt_enabled adattatore=${bt_hci:-nessuno}"
fi

# SVC-05: PipeWire + WirePlumber nella sessione dell'utente target.
if [ -z "$TARGET_UID" ]; then
    skip SVC-05 "PipeWire/WirePlumber utente" "utente $TARGET_USER inesistente"
elif [ ! -d "/run/user/$TARGET_UID" ]; then
    if [ "$MODE" = live ]; then
        fail SVC-05 "PipeWire/WirePlumber utente" "nessuna sessione per $TARGET_USER (/run/user/$TARGET_UID assente, autologin atteso)"
    else
        warn SVC-05 "PipeWire/WirePlumber utente" "nessuna sessione per $TARGET_USER (autotest prima del login? rieseguire dopo l'accesso)"
    fi
else
    run_as_user systemctl --user is-active pipewire.service wireplumber.service pipewire-pulse.service
    pw_states="$(printf '%s\n' "$RUN_OUT" | tr '\n' ' ')"
    case "$pw_states" in
        "active active active "*)
            pass SVC-05 "PipeWire/WirePlumber utente" "pipewire/wireplumber/pipewire-pulse active per $TARGET_USER" ;;
        "active active "*)
            warn SVC-05 "PipeWire/WirePlumber utente" "pipewire+wireplumber active, pipewire-pulse no: $pw_states" ;;
        *)
            fail SVC-05 "PipeWire/WirePlumber utente" "stati pipewire/wireplumber/pipewire-pulse: ${pw_states:-?} rc=$RUN_RC" ;;
    esac
    if have pactl; then
        run_as_user pactl info
        pactl_server="$(printf '%s\n' "$RUN_OUT" | grep '^Server Name:' | head -n1)"
        if contains "$pactl_server" "PipeWire"; then
            pass SVC-05b "server audio PipeWire" "$pactl_server"
        else
            warn SVC-05b "server audio PipeWire" "pactl: ${pactl_server:-$(first_line "$RUN_OUT")}"
        fi
    fi
fi

# SVC-06: remote Flatpak Flathub di sistema (Discover).
if ! have flatpak; then
    fail SVC-06 "remote Flathub" "flatpak assente"
else
    run flatpak remotes --system --columns=name,url
    flathub_line="$(printf '%s\n' "$RUN_OUT" | grep -i '^flathub' | head -n1)"
    if [ -n "$flathub_line" ] && contains "$flathub_line" "flathub.org"; then
        pass SVC-06 "remote Flathub" "system: $flathub_line"
    elif [ -n "$flathub_line" ]; then
        warn SVC-06 "remote Flathub" "remote flathub presente ma URL inatteso: $flathub_line"
    else
        run flatpak remotes --user --columns=name,url
        if contains "$RUN_OUT" "flathub"; then
            warn SVC-06 "remote Flathub" "flathub solo come remote utente, atteso di sistema (tushios-flathub.service / postinstall)"
        else
            fail SVC-06 "remote Flathub" "nessun remote flathub (servizio tushios-flathub fallito o rete assente al primo avvio?)"
        fi
    fi
fi


# SVC-07: firstboot non deve poter tenere SDDM fermo per minuti
# (bug ASUS X541U ISO10): cap TimeoutStartSec stretto nella unit e
# locale-gen delegato in background, non inline prima del DM.
fb_timeout="$(sed -n 's/^TimeoutStartSec=//p' /etc/systemd/system/tushios-firstboot.service 2>/dev/null | head -n1)"
case "$fb_timeout" in ''|*[!0-9]*) fb_timeout="" ;; esac
if [ -n "$fb_timeout" ] && [ "$fb_timeout" -le 45 ] \
        && grep -qs 'tushios-firstboot locale' /usr/local/bin/tushios-firstboot; then
    pass SVC-07 "firstboot non bloccante per SDDM" "TimeoutStartSec=${fb_timeout}s, locale-gen in background"
else
    fail SVC-07 "firstboot non bloccante per SDDM" "TimeoutStartSec=${fb_timeout:-assente} (atteso <=45) o delega locale assente nello script"
fi

# SVC-08: bootlog diagnostico + privacy (ISO13 G5): automatico solo
# in live, dump 0600 mai world-readable; su installato sano nessun
# dump automatico atteso (timer condizionato alla live / gate nello
# script), presente solo se generato a mano o per un problema.
run systemctl is-enabled tushios-bootlog.timer; bl_enabled="$(first_line "$RUN_OUT")"
bl_perms="$(stat -c%a /run/tushios/bootlog.txt 2>/dev/null)"
if [ -s /run/tushios/bootlog.txt ] && [ "$bl_perms" != "600" ]; then
    fail SVC-08 "bootlog diagnostico" "dump presente ma permessi $bl_perms (atteso 600: contiene log di sistema)"
elif [ "$MODE" = "live" ] && [ "$bl_enabled" = enabled ] && [ -s /run/tushios/bootlog.txt ]; then
    pass SVC-08 "bootlog diagnostico" "live: timer enabled, dump 0600 presente ($(stat -c%s /run/tushios/bootlog.txt 2>/dev/null) byte)"
elif [ "$MODE" = "live" ] && [ "$bl_enabled" = enabled ]; then
    warn SVC-08 "bootlog diagnostico" "live: timer enabled ma dump assente (uptime <45s o opt-out tushios.nobootlog?)"
elif [ "$MODE" != "live" ]; then
    pass SVC-08 "bootlog diagnostico" "installato: nessun dump automatico atteso (presente=$([ -s /run/tushios/bootlog.txt ] && echo si-0600 || echo no))"
else
    fail SVC-08 "bootlog diagnostico" "tushios-bootlog.timer is-enabled=$bl_enabled (atteso enabled in live)"
fi

# SVC-09: flathub/reflector mai ordinati prima del display manager
# (lavoro di rete/disco pesante: parallelo e ritardato, non davanti
# al login).
if grep -qs '^Before=.*display-manager' /etc/systemd/system/tushios-flathub.service \
        || grep -qs '^Before=.*display-manager' /etc/systemd/system/tushios-reflector-live.service; then
    fail SVC-09 "flathub/reflector non davanti a SDDM" "Before=display-manager presente in una delle due unit"
else
    pass SVC-09 "flathub/reflector non davanti a SDDM" "nessun Before=display-manager nelle due unit"
fi

# ================================================================= USER
# USER-01: utente target esiste, uid e shell sensati, home presente.
if [ -z "$TARGET_UID" ]; then
    fail USER-01 "utente $TARGET_USER" "utente inesistente"
else
    target_shell="$(getent passwd "$TARGET_USER" | cut -d: -f7)"
    if [ "$MODE" = live ] && [ "$TARGET_USER" = tushios ] && [ "$TARGET_UID" != 1000 ]; then
        warn USER-01 "utente $TARGET_USER" "uid=$TARGET_UID (atteso 1000 in live) shell=$target_shell home=$TARGET_HOME"
    elif [ -d "$TARGET_HOME" ]; then
        pass USER-01 "utente $TARGET_USER" "uid=$TARGET_UID shell=$target_shell home=$TARGET_HOME"
    else
        fail USER-01 "utente $TARGET_USER" "uid=$TARGET_UID shell=$target_shell ma home $TARGET_HOME assente"
    fi
fi

# USER-02: gruppi. Live: wheel+desktop da airootfs/etc/group.
# Installato: wheel obbligatorio, gli altri raccomandati (WARN).
if [ -z "$TARGET_UID" ]; then
    skip USER-02 "gruppi utente" "utente $TARGET_USER inesistente"
else
    user_groups=" $(id -nG "$TARGET_USER" 2>/dev/null) "
    missing_groups=""
    if [ "$MODE" = live ]; then
        required_groups="wheel video audio storage network power autologin"
    else
        required_groups="wheel"
    fi
    for grp in $required_groups; do
        contains "$user_groups" " $grp " || missing_groups="$missing_groups $grp"
    done
    if [ -z "$missing_groups" ]; then
        pass USER-02 "gruppi utente" "$TARGET_USER in:$user_groups"
    elif [ "$MODE" = live ]; then
        fail USER-02 "gruppi utente" "$TARGET_USER manca gruppi:$missing_groups (ha:$user_groups)"
    else
        fail USER-02 "gruppi utente" "$TARGET_USER non in wheel (ha:$user_groups): sudo impossibile"
    fi
fi

# USER-03: sudo. Live: NOPASSWD atteso (installer, TEST-PLAN T-LIVE-10).
# Installato: sudo DEVE chiedere la password (NOPASSWD residuo = FAIL
# di sicurezza) e il file sudoers live deve essere sparito.
if [ -z "$TARGET_UID" ]; then
    skip USER-03 "sudo utente" "utente $TARGET_USER inesistente"
elif [ "$(id -u)" != 0 ] && [ "$(id -un)" != "$TARGET_USER" ]; then
    warn USER-03 "sudo utente" "esecutore $(id -un) diverso da $TARGET_USER e non root: rieseguire da root o come $TARGET_USER"
else
    if [ "$(id -u)" = 0 ]; then
        run runuser -u "$TARGET_USER" -- sudo -n true
    else
        run sudo -n true
    fi
    sudo_nopass_rc="$RUN_RC"
    if [ "$MODE" = live ]; then
        if [ "$sudo_nopass_rc" = 0 ]; then
            pass USER-03 "sudo utente (live NOPASSWD)" "sudo -n true come $TARGET_USER: ok"
        else
            fail USER-03 "sudo utente (live NOPASSWD)" "sudo -n true come $TARGET_USER rc=$sudo_nopass_rc: $(first_line "$RUN_OUT")"
        fi
    else
        if [ "$sudo_nopass_rc" != 0 ] && [ ! -e /etc/sudoers.d/10-tushios-live ]; then
            pass USER-03 "sudo utente (password richiesta)" "sudo -n rifiutato come atteso, nessun sudoers live residuo"
        elif [ "$sudo_nopass_rc" = 0 ]; then
            fail USER-03 "sudo utente (password richiesta)" "sudo NOPASSWD attivo per $TARGET_USER su sistema installato (sudoers live non rimosso?)"
        else
            fail USER-03 "sudo utente (password richiesta)" "/etc/sudoers.d/10-tushios-live ancora presente su sistema installato"
        fi
    fi
fi

# ================================================================= SKEL
# SKEL-01: file chiave dello skel applicati nella home utente.
skel_files=".config/plasma-org.kde.plasma.desktop-appletsrc .config/kdeglobals .config/baloofilerc .config/mimeapps.list .config/user-dirs.dirs .config/autostart/tushios-welcome.desktop"
missing_skel=""
for rel in $skel_files; do
    [ -f "$TARGET_HOME/$rel" ] || missing_skel="$missing_skel $rel"
done
if [ -z "$missing_skel" ]; then
    pass SKEL-01 "skel applicato (file chiave)" "presenti in $TARGET_HOME: $skel_files"
else
    fail SKEL-01 "skel applicato (file chiave)" "mancanti in $TARGET_HOME:$missing_skel (firstboot/skel non applicati?)"
fi

appletsrc="$TARGET_HOME/.config/plasma-org.kde.plasma.desktop-appletsrc"
appletsrc_text=""
[ -r "$appletsrc" ] && appletsrc_text="$(cat "$appletsrc")"

# SKEL-02: wallpaper TushiOS puntato dall'appletsrc ed esistente.
# ISO13 I8: Image puo' essere il pacchetto Plasma /usr/share/wallpapers/
# TushiOS (directory, risoluzione automatica) o un file backgrounds/.
wallpaper_ref="$(printf '%s\n' "$appletsrc_text" | sed -n 's/^Image=//p' | head -n1)"
wallpaper_path="${wallpaper_ref#file://}"
if [ -n "$wallpaper_path" ] && { contains "$wallpaper_path" "tushios" || contains "$wallpaper_path" "TushiOS"; } && [ -e "$wallpaper_path" ]; then
    pass SKEL-02 "wallpaper TushiOS" "Image=$wallpaper_ref (presente)"
elif [ -n "$wallpaper_path" ] && { contains "$wallpaper_path" "tushios" || contains "$wallpaper_path" "TushiOS"; }; then
    fail SKEL-02 "wallpaper TushiOS" "Image=$wallpaper_ref ma il file non esiste (tushios-branding assente?)"
elif [ -f /usr/share/backgrounds/tushios/default.png ] || [ -f /usr/share/backgrounds/tushios/default.svg ]; then
    warn SKEL-02 "wallpaper TushiOS" "asset branding presenti ma appletsrc Image=${wallpaper_ref:-assente} (Plasma puo' aver riscritto la config)"
else
    fail SKEL-02 "wallpaper TushiOS" "Image=${wallpaper_ref:-assente} e nessun asset in /usr/share/backgrounds/tushios/"
fi

# SKEL-02b: identita' visiva ISO13 (I2-I5): tema globale/schemi/icone
# famiglia/ksplash presenti, GRUB installato brandizzato se su disco.
identity_missing=""
for f in /usr/share/color-schemes/TushiOSLight.colors \
         /usr/share/color-schemes/TushiOSDark.colors \
         /usr/share/plasma/look-and-feel/org.tushios.desktop/metadata.json \
         /usr/share/plasma/look-and-feel/org.tushios.dark.desktop/metadata.json \
         /usr/share/plasma/look-and-feel/org.tushios.desktop/contents/splash/Splash.qml \
         /usr/share/icons/hicolor/scalable/apps/tushios-gaming.svg \
         /usr/share/icons/hicolor/scalable/apps/tushios-recovery.svg \
         /usr/share/icons/hicolor/scalable/apps/tushios-updater.svg \
         /usr/share/tushios/ui/tushios_ui.py \
         /usr/share/backgrounds/tushios/lock.png; do
    [ -f "$f" ] || identity_missing="$identity_missing $f"
done
if [ -z "$identity_missing" ]; then
    pass SKEL-02b "identita' TushiOS (tema/icone/splash)" "asset branding presenti"
else
    fail SKEL-02b "identita' TushiOS (tema/icone/splash)" "mancanti:$identity_missing"
fi
if [ "$MODE" = "installed" ]; then
    if [ -f /boot/grub/themes/tushios/theme.txt ] && grep -qs '^GRUB_THEME=.*tushios' /etc/default/grub; then
        pass SKEL-02c "GRUB installato brandizzato" "tema in /boot + GRUB_THEME"
    else
        fail SKEL-02c "GRUB installato brandizzato" "tema/GRUB_THEME assenti (menu stock)"
    fi
fi

# SKEL-03: pannello stile Windows 11 (basso, kickoff, icontasks,
# systemtray, orologio). La resa visiva va comunque confermata con
# screenshot: questo controllo prova la configurazione, non i pixel.
panel_missing=""
for plugin in org.kde.plasma.panel org.kde.plasma.kickoff org.kde.plasma.icontasks org.kde.plasma.systemtray org.kde.plasma.digitalclock; do
    contains "$appletsrc_text" "plugin=$plugin" || panel_missing="$panel_missing $plugin"
done
panel_location="$(printf '%s\n' "$appletsrc_text" | grep -A4 'plugin=org.kde.plasma.panel$' | sed -n 's/^location=//p' | head -n1)"
# location e' prima di plugin nel file reale: cerca anche a ritroso.
[ -n "$panel_location" ] || panel_location="$(printf '%s\n' "$appletsrc_text" | awk '/^location=/{loc=$0} /plugin=org.kde.plasma.panel$/{print loc; exit}' | cut -d= -f2)"
if [ -z "$appletsrc_text" ]; then
    fail SKEL-03 "pannello Windows 11 (config)" "appletsrc assente o illeggibile: $appletsrc"
elif [ -n "$panel_missing" ]; then
    fail SKEL-03 "pannello Windows 11 (config)" "widget mancanti:$panel_missing"
elif [ "$panel_location" = 4 ]; then
    pass SKEL-03 "pannello Windows 11 (config)" "panel+kickoff+icontasks+systemtray+digitalclock, location=4 (basso)"
else
    warn SKEL-03 "pannello Windows 11 (config)" "widget presenti ma location=${panel_location:-?} (atteso 4=basso; utente puo' averlo spostato)"
fi

# SKEL-04: tema/icone/font da kdeglobals.
kdeglobals_text=""
[ -r "$TARGET_HOME/.config/kdeglobals" ] && kdeglobals_text="$(cat "$TARGET_HOME/.config/kdeglobals")"
if contains "$kdeglobals_text" "Theme=Papirus" && contains "$kdeglobals_text" "ColorScheme=BreezeLight"; then
    pass SKEL-04 "tema BreezeLight + icone Papirus" "kdeglobals coerente con skel"
else
    warn SKEL-04 "tema BreezeLight + icone Papirus" "kdeglobals senza Theme=Papirus/ColorScheme=BreezeLight (skel non applicato o tema cambiato)"
fi

# ================================================================== APP
# check_app <ID> <descrizione> <binario> <desktop-file...>
# Solo presenza (binario + launcher): avviare le GUI in TCG per prova
# costerebbe minuti e creerebbe profili; l'apertura vera e' T-LIVE-08
# con screenshot. Le versioni pacchetto finiscono nelle evidenze.
check_app() {
    local id="$1" desc="$2" bin="$3"; shift 3
    local bin_path="" desktop_found="" d
    bin_path="$(command -v "$bin" 2>/dev/null || true)"
    for d in "$@"; do
        if [ -f "/usr/share/applications/$d" ]; then desktop_found="$d"; break; fi
    done
    if [ -n "$bin_path" ] && [ -n "$desktop_found" ]; then
        pass "$id" "$desc" "binario=$bin_path launcher=$desktop_found"
    elif [ -n "$bin_path" ]; then
        warn "$id" "$desc" "binario=$bin_path ma nessun launcher tra: $*"
    else
        fail "$id" "$desc" "binario $bin assente"
    fi
}

check_app APP-01 "Firefox presente" firefox firefox.desktop org.mozilla.firefox.desktop
check_app APP-02 "LibreOffice presente" soffice libreoffice-startcenter.desktop org.libreoffice.LibreOffice.desktop
check_app APP-03 "VLC presente" vlc vlc.desktop org.videolan.VLC.desktop
check_app APP-04 "GIMP presente" gimp gimp.desktop org.gimp.GIMP.desktop
check_app APP-05 "Discover presente" plasma-discover org.kde.discover.desktop

# APP-06: Calamares solo in live; su installato deve essere rimosso
# (packages.conf del config Calamares lo elimina a fine installazione).
if [ "$MODE" = live ]; then
    check_app APP-06 "Calamares presente (live)" calamares io.calamares.calamares.desktop calamares.desktop
else
    if have calamares; then
        warn APP-06 "Calamares assente (installato)" "calamares ancora presente su sistema installato (rimozione pacchetti live non avvenuta?)"
    else
        pass APP-06 "Calamares assente (installato)" "calamares non presente, come atteso"
    fi
fi

# APP-07: tushios-welcome --check (diagnostica senza GUI).
if ! have tushios-welcome; then
    fail APP-07 "tushios-welcome --check" "binario tushios-welcome assente"
else
    run env LANG="$ORIG_LANG" tushios-welcome --check
    if [ "$RUN_RC" = 0 ]; then
        pass APP-07 "tushios-welcome --check" "rc=0: $(first_line "$RUN_OUT")"
    else
        fail APP-07 "tushios-welcome --check" "rc=$RUN_RC: $(first_line "$RUN_OUT")"
    fi
    welcome_check_out="$RUN_OUT"
fi

# APP-08: tushios-update --dry-run (piano senza modifiche ne' privilegi).
if ! have tushios-update; then
    fail APP-08 "tushios-update --dry-run" "binario tushios-update assente"
else
    run env LANG="$ORIG_LANG" tushios-update --dry-run
    if [ "$RUN_RC" = 0 ]; then
        pass APP-08 "tushios-update --dry-run" "rc=0: $(first_line "$RUN_OUT")"
    else
        fail APP-08 "tushios-update --dry-run" "rc=$RUN_RC: $(first_line "$RUN_OUT")"
    fi
    update_dryrun_out="$RUN_OUT"
fi

# APP-09: superfici tushios-* ISO10+ presenti come binari (presenza,
# non apertura GUI: l'e2e resta nei casi T-WIN/T-GAME/T-EMERG/T-REC
# di TEST-PLAN). Prima di ISO13 nessun controllo le copriva.
missing_surfaces=""
for bin in tushios-windows tushios-gaming tushios-recovery tushios-emergency; do
    have "$bin" || missing_surfaces="$missing_surfaces $bin"
done
if [ -z "$missing_surfaces" ]; then
    pass APP-09 "superfici tushios-* presenti" "tushios-windows/gaming/recovery/emergency in PATH"
else
    fail APP-09 "superfici tushios-* presenti" "binari assenti:$missing_surfaces"
fi

# APP-10: greeter SDDM Wayland (fix ISO12, foto X541U: greeter Xorg
# core dump su ibrido). Il fallback tushios.greeter=x11 e' per-boot:
# se la cmdline lo chiede, X11 e' l'atteso, non un FAIL.
greeter_conf="$(grep -Rhs '^DisplayServer=' /etc/sddm.conf.d/ 2>/dev/null | tail -n 1)"
case " $CMDLINE " in
    *" tushios.greeter=x11 "*)
        pass APP-10 "greeter SDDM" "fallback tushios.greeter=x11 richiesto da cmdline" ;;
    *)
        if [ "$greeter_conf" = "DisplayServer=wayland" ]; then
            pass APP-10 "greeter SDDM Wayland" "DisplayServer=wayland in /etc/sddm.conf.d"
        else
            fail APP-10 "greeter SDDM Wayland" "DisplayServer='${greeter_conf:-assente}' (atteso wayland; Xorg core dump su X541U ISO10)"
        fi ;;
esac

# Versioni pacchetti chiave (evidenza, non giudizio).
if have pacman; then
    run pacman -Q firefox libreoffice-fresh vlc gimp discover calamares tushios-branding tushios-welcome tushios-updater tushios-windows-apps tushios-gaming tushios-recovery tushios-emergency linux-lts 2>/dev/null
    pkg_versions="$RUN_OUT"
else
    pkg_versions="pacman assente"
fi

# ================================================================= LIVE
if [ "$MODE" != live ]; then
    skip LIVE-01 "marcatore sessione live" "modalita' installed"
    skip LIVE-02 "autologin live SDDM" "modalita' installed (vedi INST-06)"
    skip LIVE-03 "launcher installer sul desktop" "modalita' installed (vedi INST-06)"
else
    # LIVE-01: ambiente archiso riconoscibile.
    if [ -d /run/archiso ]; then
        pass LIVE-01 "marcatore sessione live" "/run/archiso presente"
    else
        warn LIVE-01 "marcatore sessione live" "/run/archiso assente ma modo live forzato/rilevato da cmdline"
    fi
    # LIVE-02: autologin utente live, sessione Plasma Wayland.
    autologin_conf="$(grep -Rhs -A2 '^\[Autologin\]' /etc/sddm.conf.d/ 2>/dev/null)"
    if contains "$autologin_conf" "User=tushios" && contains "$autologin_conf" "Session=plasma"; then
        pass LIVE-02 "autologin live SDDM" "User=tushios Session=plasma"
    else
        fail LIVE-02 "autologin live SDDM" "config [Autologin] inattesa: $(first_line "$autologin_conf")"
    fi
    # LIVE-03: launcher installer (skel Desktop) che punta a Calamares.
    launcher="$TARGET_HOME/Desktop/installa-tushios.desktop"
    if [ -f "$launcher" ] && grep -qi 'calamares' "$launcher"; then
        pass LIVE-03 "launcher installer sul desktop" "$launcher presente, Exec verso calamares"
    elif [ -f /etc/skel/Desktop/installa-tushios.desktop ]; then
        warn LIVE-03 "launcher installer sul desktop" "presente in /etc/skel ma non in $launcher (home live non popolata?)"
    else
        fail LIVE-03 "launcher installer sul desktop" "installa-tushios.desktop assente in home e skel"
    fi
fi

# ================================================================= INST
if [ "$MODE" != installed ]; then
    skip INST-01 "filesystem radice installato" "modalita' live"
    skip INST-02 "subvolumi Btrfs" "modalita' live"
    skip INST-03 "config snapper root" "modalita' live"
    skip INST-04 "GRUB e voci snapshot" "modalita' live"
    skip INST-05 "fstab e partizioni" "modalita' live"
    skip INST-06 "niente autologin / residui live" "modalita' live"
    skip INST-07 "kernel e initramfs in /boot" "modalita' live"
    skip INST-08 "cmdline GRUB installata" "modalita' live"
    skip INST-09 "fstab subvolumi/opzioni/ESP" "modalita' live"
    skip INST-10 "mount reali subvolumi" "modalita' live"
    skip INST-11 "snapper config e snapshot" "modalita' live"
    skip INST-12 "servizi enabled installato" "modalita' live"
    skip INST-13 "hostname/machine-id/residui live" "modalita' live"
    skip INST-14 "locale/tastiera/fuso installato" "modalita' live"
    skip INST-15 "tushios-update versione/rollback" "modalita' live"
    skip INST-16 "app predefinite mime" "modalita' live"
    skip INST-17 "scorciatoia Orca" "modalita' live"
else
    # INST-01: radice Btrfs con subvol=@ (ext4/xfs = alternativa spec:
    # WARN e subvolumi non applicabili, non FAIL automatico).
    run findmnt -no FSTYPE,OPTIONS,SOURCE /
    root_mount="$(first_line "$RUN_OUT")"
    root_fstype="$(printf '%s\n' "$root_mount" | awk '{print $1}')"
    if [ "$root_fstype" = btrfs ] && { contains "$root_mount" "subvol=/@" || contains "$root_mount" "subvol=@," || contains "$root_mount" "subvol=@ "; }; then
        pass INST-01 "filesystem radice installato" "btrfs subvol=@ ($root_mount)"
    elif [ "$root_fstype" = btrfs ]; then
        warn INST-01 "filesystem radice installato" "btrfs ma subvol=@ non evidente nelle opzioni: $root_mount"
    elif [ "$root_fstype" = ext4 ] || [ "$root_fstype" = xfs ]; then
        warn INST-01 "filesystem radice installato" "radice $root_fstype (alternativa spec: snapshot Btrfs non disponibili)"
    else
        fail INST-01 "filesystem radice installato" "findmnt /: ${root_mount:-?} rc=$RUN_RC"
    fi

    # INST-02: subvolumi @ @home @snapshots (+ @var_log raccomandato)
    # e mount coerenti di /home e /.snapshots.
    if [ "$root_fstype" != btrfs ]; then
        skip INST-02 "subvolumi Btrfs" "radice non Btrfs ($root_fstype)"
    else
        run_priv btrfs subvolume list /
        if [ "$RUN_RC" = 126 ]; then
            warn INST-02 "subvolumi Btrfs" "$RUN_OUT: rieseguire da root"
        elif [ "$RUN_RC" != 0 ]; then
            fail INST-02 "subvolumi Btrfs" "btrfs subvolume list rc=$RUN_RC: $(first_line "$RUN_OUT")"
        else
            subvols="$RUN_OUT"
            missing_sub=""
            # @var_log obbligatorio da mount.conf (audit B3): prima
            # era solo un INFO, ora la sua assenza e' FAIL come gli
            # altri subvolumi di spec.
            for sv in @ @home @snapshots @var_log; do
                printf '%s\n' "$subvols" | grep -Eq "path ${sv}\$" || missing_sub="$missing_sub $sv"
            done
            run findmnt -no OPTIONS /home
            home_opts="$(first_line "$RUN_OUT")"
            run findmnt -no OPTIONS /.snapshots
            snap_opts="$(first_line "$RUN_OUT")"
            if [ -n "$missing_sub" ]; then
                fail INST-02 "subvolumi Btrfs" "mancanti:$missing_sub (mount /home: ${home_opts:-?}; /.snapshots: ${snap_opts:-?})"
            elif contains "$home_opts" "subvol=/@home" && contains "$snap_opts" "subvol=/@snapshots"; then
                pass INST-02 "subvolumi Btrfs" "@ @home @snapshots @var_log presenti; /home e /.snapshots montati dai subvolumi giusti"
            else
                warn INST-02 "subvolumi Btrfs" "@ @home @snapshots @var_log presenti ma mount da verificare (/home: ${home_opts:-non montata}; /.snapshots: ${snap_opts:-non montata})"
            fi
        fi
    fi

    # INST-03: snapper config "root" funzionante (snapshot/rollback).
    if [ "$root_fstype" != btrfs ]; then
        skip INST-03 "config snapper root" "radice non Btrfs ($root_fstype)"
    elif [ ! -f /etc/snapper/configs/root ]; then
        fail INST-03 "config snapper root" "/etc/snapper/configs/root assente (postinstall non ha creato la config)"
    else
        run_priv snapper -c root list
        if [ "$RUN_RC" = 0 ]; then
            snap_count="$(printf '%s\n' "$RUN_OUT" | grep -Ec '^[[:space:]]*[0-9]+' || true)"
            pass INST-03 "config snapper root" "snapper -c root list ok, snapshot elencati: $snap_count"
        elif [ "$RUN_RC" = 126 ]; then
            warn INST-03 "config snapper root" "config presente ma $RUN_OUT"
        else
            fail INST-03 "config snapper root" "snapper -c root list rc=$RUN_RC: $(first_line "$RUN_OUT")"
        fi
    fi

    # INST-04: grub.cfg TushiOS + meccanismo snapshot (grub-btrfs).
    # Le voci snapshot esistono solo dopo il primo snapshot: assenza
    # voci = WARN con istruzione, assenza grub.cfg = FAIL.
    grub_cfg="/boot/grub/grub.cfg"
    if [ ! -r "$grub_cfg" ]; then
        fail INST-04 "GRUB e voci snapshot" "$grub_cfg assente/illeggibile"
    else
        grub_text="$(cat "$grub_cfg")"
        grub_ok=1; grub_notes=""
        contains "$grub_text" "menuentry" || { grub_ok=0; grub_notes="$grub_notes nessuna-menuentry"; }
        contains "$grub_text" "root=UUID=" || contains "$grub_text" "root=/dev/" || { grub_ok=0; grub_notes="$grub_notes nessun-root="; }
        if [ "$root_fstype" = btrfs ]; then
            contains "$grub_text" "subvol=@" || contains "$grub_text" "rootflags=subvol" \
                || { grub_ok=0; grub_notes="$grub_notes nessun-subvol=@"; }
        fi
        snapshot_entries=0
        if [ -r /boot/grub/grub-btrfs.cfg ]; then
            snapshot_entries="$(grep -c 'menuentry' /boot/grub/grub-btrfs.cfg 2>/dev/null || echo 0)"
        fi
        # NON contare il riferimento "grub-btrfs" in grub.cfg (riga
        # configfile/sottomenu) come voce snapshot: con zero snapshot
        # INST-04 deve restare WARN, non diventare PASS a vuoto.
        grub_btrfs_ref=0
        contains "$grub_text" "grub-btrfs" && grub_btrfs_ref=1
        run systemctl is-enabled grub-btrfsd.service
        grub_btrfsd="$(first_line "$RUN_OUT")"
        if [ "$grub_ok" != 1 ]; then
            fail INST-04 "GRUB e voci snapshot" "grub.cfg presente ma problemi:$grub_notes"
        elif [ "$root_fstype" = btrfs ] && [ "$snapshot_entries" = 0 ]; then
            warn INST-04 "GRUB e voci snapshot" "grub.cfg ok ma nessuna voce snapshot ancora (grub-btrfsd=$grub_btrfsd, rif. grub-btrfs in grub.cfg=$grub_btrfs_ref): creare uno snapshot (tushios-update o snapper create) e rieseguire"
        else
            pass INST-04 "GRUB e voci snapshot" "grub.cfg ok, voci snapshot=$snapshot_entries, grub-btrfsd=$grub_btrfsd"
        fi
    fi
    # ESP su UEFI (informativo se BIOS).
    if [ -d /sys/firmware/efi ]; then
        run findmnt -no FSTYPE,SOURCE /boot/efi
        if contains "$RUN_OUT" "vfat"; then
            pass INST-04b "partizione ESP montata" "/boot/efi: $(first_line "$RUN_OUT")"
        else
            warn INST-04b "partizione ESP montata" "boot UEFI ma /boot/efi: ${RUN_OUT:-non montata}"
        fi
    else
        info "boot BIOS (nessuna /sys/firmware/efi): controllo ESP non applicabile"
    fi

    # INST-05: fstab coerente coi subvolumi.
    fstab_text=""
    [ -r /etc/fstab ] && fstab_text="$(cat /etc/fstab)"
    if [ "$root_fstype" != btrfs ]; then
        if [ -n "$fstab_text" ]; then
            pass INST-05 "fstab e partizioni" "fstab presente (radice $root_fstype)"
        else
            fail INST-05 "fstab e partizioni" "/etc/fstab assente/vuoto"
        fi
    else
        missing_fstab=""
        for sv in "subvol=/@" "subvol=/@home" "subvol=/@snapshots"; do
            contains "$fstab_text" "$sv" || contains "$fstab_text" "${sv#subvol=/}" \
                || missing_fstab="$missing_fstab $sv"
        done
        if [ -z "$missing_fstab" ]; then
            pass INST-05 "fstab e partizioni" "fstab con @ @home @snapshots"
        else
            fail INST-05 "fstab e partizioni" "in fstab mancano:$missing_fstab"
        fi
    fi

    # INST-06: niente autologin, niente residui live (launcher
    # installer, account live se esiste un altro utente, root bloccato).
    autologin_user="$(grep -Rhs -A2 '^\[Autologin\]' /etc/sddm.conf.d/ /etc/sddm.conf 2>/dev/null | sed -n 's/^User=//p' | head -n1)"
    launcher_residue=""
    [ -e "$TARGET_HOME/Desktop/installa-tushios.desktop" ] && launcher_residue="home"
    [ -e /etc/skel/Desktop/installa-tushios.desktop ] && launcher_residue="$launcher_residue skel"
    live_account=""
    if [ "$TARGET_USER" != tushios ] && id tushios >/dev/null 2>&1; then
        live_account="account live tushios ancora presente"
    fi
    if [ -n "$autologin_user" ]; then
        fail INST-06 "niente autologin / residui live" "autologin SDDM attivo per User=$autologin_user su sistema installato"
    elif [ -n "$launcher_residue" ] || [ -n "$live_account" ]; then
        warn INST-06 "niente autologin / residui live" "nessun autologin ma residui: launcher in:$launcher_residue $live_account"
    else
        pass INST-06 "niente autologin / residui live" "nessun autologin, nessun launcher installer, nessun account live residuo"
    fi
    run_priv passwd -S root
    if [ "$RUN_RC" = 126 ]; then
        warn INST-06b "root bloccato" "$RUN_OUT"
    elif contains "$RUN_OUT" " L " || contains "$RUN_OUT" " LK "; then
        pass INST-06b "root bloccato" "passwd -S root: $(first_line "$RUN_OUT")"
    else
        warn INST-06b "root bloccato" "passwd -S root: $(first_line "$RUN_OUT") (atteso stato L)"
    fi

    # INST-07 (audit B1): kernel e initramfs linux-lts davvero in
    # /boot dell'installato, preset mkinitcpio coerente. In ISO4
    # /boot nello squashfs era vuota e unpackfs non copiava il
    # kernel: questo controllo e' la prova diretta del fix.
    boot_problems=""
    for boot_file in /boot/vmlinuz-linux-lts /boot/initramfs-linux-lts.img; do
        boot_size="$(stat -c%s "$boot_file" 2>/dev/null || echo 0)"
        case "$boot_size" in ''|*[!0-9]*) boot_size=0 ;; esac
        if [ "$boot_size" -lt 1048576 ]; then
            boot_problems="$boot_problems $boot_file(size=${boot_size}B)"
        fi
    done
    preset_file="/etc/mkinitcpio.d/linux-lts.preset"
    preset_kver=""; preset_image=""
    if [ -r "$preset_file" ]; then
        preset_kver="$(sed -n 's/^ALL_kver=//p' "$preset_file" | head -n1 | tr -d '"')"
        preset_image="$(sed -n 's/^default_image=//p' "$preset_file" | head -n1 | tr -d '"')"
    fi
    [ "$preset_kver" = "/boot/vmlinuz-linux-lts" ] \
        || boot_problems="$boot_problems preset-ALL_kver=${preset_kver:-assente}"
    [ "$preset_image" = "/boot/initramfs-linux-lts.img" ] \
        || boot_problems="$boot_problems preset-default_image=${preset_image:-assente}"
    if [ -z "$boot_problems" ]; then
        pass INST-07 "kernel e initramfs in /boot" "vmlinuz-linux-lts e initramfs-linux-lts.img presenti (>1MiB), preset ALL_kver/default_image coerenti"
    else
        fail INST-07 "kernel e initramfs in /boot" "problemi:$boot_problems (B1: kernel non copiato da unpackfs o mkinitcpio fallito in postinstall?)"
    fi

    # INST-08 (audit B2/B5): cmdline della voce GRUB di default.
    # kernel_params attesi da grubcfg.conf + splash (plymouth);
    # niente parametri live; cryptdevice= solo con root LUKS e mai
    # rd.luks.* (hook encrypt udev li ignora: root mai sbloccata).
    # Si giudica la prima voce linux-lts (quella di default); i
    # parametri vietati si cercano in TUTTE le voci linux.
    run findmnt -no SOURCE /
    root_source="$(first_line "$RUN_OUT")"
    luks_root=0
    case "$root_source" in /dev/mapper/*) luks_root=1 ;; esac
    if [ ! -r "$grub_cfg" ]; then
        fail INST-08 "cmdline GRUB installata" "$grub_cfg assente/illeggibile"
    else
        grub_lines="$(grub_linux_lines "$grub_cfg")"
        default_line="$(printf '%s\n' "$grub_lines" | grep 'vmlinuz-linux-lts' | head -n1)"
        cmd_problems=""; cmd_warns=""
        if [ -z "$default_line" ]; then
            cmd_problems="$cmd_problems nessuna-voce-linux-con-vmlinuz-linux-lts"
        else
            has_param "$default_line" root \
                || cmd_problems="$cmd_problems root=-assente"
            if [ "$root_fstype" = btrfs ] && ! has_root_subvol "$default_line"; then
                cmd_problems="$cmd_problems rootflags=subvol=/@-assente"
            fi
            for param in quiet splash loglevel=3 rd.udev.log_level=3 \
                         systemd.show_status=false vt.global_cursor_default=0; do
                has_param "$default_line" "$param" \
                    || cmd_problems="$cmd_problems manca-$param"
            done
            case "$default_line" in
                *"root=/dev/mapper/"*) luks_root=1 ;;
            esac
            if [ "$luks_root" = 1 ]; then
                has_param "$default_line" cryptdevice \
                    || cmd_problems="$cmd_problems LUKS-senza-cryptdevice="
                grub_cryptodisk="$(sed -n 's/^GRUB_ENABLE_CRYPTODISK=//p' /etc/default/grub 2>/dev/null | head -n1 | tr -d '"')"
                [ "$grub_cryptodisk" = y ] \
                    || cmd_problems="$cmd_problems GRUB_ENABLE_CRYPTODISK=${grub_cryptodisk:-assente}"
            elif has_param "$default_line" cryptdevice; then
                cmd_problems="$cmd_problems cryptdevice=-senza-root-LUKS"
            fi
        fi
        for live_param in archisobasedir archisolabel cowspace \
                          cow_spacesize copytoram rd.luks.uuid rd.luks.key; do
            if printf '%s\n' "$grub_lines" | grep -Eq "(^|[[:space:]])${live_param}(=|[[:space:]]|$)"; then
                cmd_problems="$cmd_problems parametro-vietato-$live_param"
            fi
        done
        # /etc/default/grub e' la sorgente di rigenerazione: se li'
        # mancano i parametri, il prossimo grub-mkconfig li perde.
        default_grub_line="$(sed -n 's/^GRUB_CMDLINE_LINUX_DEFAULT=//p' /etc/default/grub 2>/dev/null | head -n1 | tr -d '"')"
        if [ -z "$default_grub_line" ]; then
            cmd_warns="$cmd_warns GRUB_CMDLINE_LINUX_DEFAULT-assente-in-/etc/default/grub"
        else
            for param in quiet splash loglevel=3 systemd.show_status=false; do
                has_param "$default_grub_line" "$param" \
                    || cmd_warns="$cmd_warns default/grub-manca-$param"
            done
        fi
        if [ -n "$cmd_problems" ]; then
            fail INST-08 "cmdline GRUB installata" "problemi:$cmd_problems (LUKS=$luks_root root=$root_source; voce: $(printf '%s' "$default_line" | cut -c1-160))"
        elif [ -n "$cmd_warns" ]; then
            warn INST-08 "cmdline GRUB installata" "grub.cfg ok ma:$cmd_warns"
        else
            pass INST-08 "cmdline GRUB installata" "voce default con kernel_params attesi, niente parametri live/rd.luks (LUKS=$luks_root)"
        fi
    fi

    # INST-09 (audit B3): fstab dettagliato. Entry per mountpoint
    # con subvolume esatto, compress=zstd:1 e noatime su Btrfs,
    # umask=0077 sulla ESP. Il match e' per elemento CSV: un
    # "subvol=/@home" sulla riga di / non conta come subvol=/@.
    if [ ! -r /etc/fstab ]; then
        fail INST-09 "fstab subvolumi/opzioni/ESP" "/etc/fstab assente/illeggibile"
    else
        fstab_problems=""; fstab_warns=""
        if [ "$root_fstype" = btrfs ]; then
            for mp_sv in "/:/@" "/home:/@home" "/.snapshots:/@snapshots" "/var/log:/@var_log"; do
                mp="${mp_sv%%:*}"; sv="${mp_sv##*:}"
                mp_opts="$(fstab_options /etc/fstab "$mp")"
                if [ -z "$mp_opts" ]; then
                    fstab_problems="$fstab_problems $mp-senza-entry"
                    continue
                fi
                opt_has "$mp_opts" "subvol=$sv" \
                    || fstab_problems="$fstab_problems $mp-subvol!=$sv($mp_opts)"
                if opt_has "$mp_opts" "compress=zstd:1"; then
                    :
                elif contains "$mp_opts" "compress="; then
                    fstab_warns="$fstab_warns $mp-compress-diverso-da-zstd:1($mp_opts)"
                else
                    fstab_problems="$fstab_problems $mp-senza-compress($mp_opts)"
                fi
                opt_has "$mp_opts" noatime \
                    || fstab_problems="$fstab_problems $mp-senza-noatime"
            done
        else
            root_opts="$(fstab_options /etc/fstab /)"
            if [ -z "$root_opts" ]; then
                fstab_problems="$fstab_problems /-senza-entry"
            elif ! opt_has "$root_opts" noatime; then
                fstab_warns="$fstab_warns /-senza-noatime($root_opts)"
            fi
        fi
        esp_opts="$(fstab_options /etc/fstab /boot/efi)"
        if [ -d /sys/firmware/efi ] && [ -z "$esp_opts" ]; then
            fstab_problems="$fstab_problems ESP-/boot/efi-senza-entry"
        elif [ -n "$esp_opts" ] && ! opt_has "$esp_opts" "umask=0077"; then
            fstab_problems="$fstab_problems ESP-senza-umask=0077($esp_opts)"
        fi
        if [ -n "$fstab_problems" ]; then
            fail INST-09 "fstab subvolumi/opzioni/ESP" "problemi:$fstab_problems"
        elif [ -n "$fstab_warns" ]; then
            warn INST-09 "fstab subvolumi/opzioni/ESP" "entry presenti ma:$fstab_warns"
        else
            pass INST-09 "fstab subvolumi/opzioni/ESP" "subvolumi @/@home/@snapshots/@var_log con compress=zstd:1,noatime, ESP umask=0077 (o BIOS senza ESP)"
        fi
    fi

    # INST-10 (audit B3): mount REALI, non solo fstab dichiarato.
    # /.snapshots deve essere il subvolume @snapshots montato, non
    # una directory dentro @ (snapshot annidati, rollback sporco).
    if [ "$root_fstype" != btrfs ]; then
        skip INST-10 "mount reali subvolumi" "radice non Btrfs ($root_fstype)"
    else
        mount_problems=""
        for mp_sv in "/:/@" "/home:/@home" "/.snapshots:/@snapshots" "/var/log:/@var_log"; do
            mp="${mp_sv%%:*}"; sv="${mp_sv##*:}"
            run findmnt -no OPTIONS "$mp"
            mp_opts="$(first_line "$RUN_OUT")"
            if [ "$RUN_RC" != 0 ] || [ -z "$mp_opts" ]; then
                mount_problems="$mount_problems $mp-non-montato"
                continue
            fi
            opt_has "$mp_opts" "subvol=$sv" \
                || mount_problems="$mount_problems $mp-subvol!=$sv($mp_opts)"
            contains "$mp_opts" "compress=zstd" \
                || mount_problems="$mount_problems $mp-senza-compress"
            opt_has "$mp_opts" noatime \
                || mount_problems="$mount_problems $mp-senza-noatime"
        done
        if [ -z "$mount_problems" ]; then
            pass INST-10 "mount reali subvolumi" "/ /home /.snapshots /var/log montati dai subvolumi attesi con compress/noatime"
        else
            fail INST-10 "mount reali subvolumi" "problemi:$mount_problems"
        fi
    fi

    # INST-11: snapper config root coerente (SUBVOLUME/FSTYPE) e
    # lista snapshot leggibile. Zero snapshot e' legittimo appena
    # installato (INST-04 resta WARN finche' non ne esiste uno):
    # qui si prova che snapper funzioni, non che abbia gia' scattato.
    if [ "$root_fstype" != btrfs ]; then
        skip INST-11 "snapper config e snapshot" "radice non Btrfs ($root_fstype)"
    elif [ ! -r /etc/snapper/configs/root ]; then
        fail INST-11 "snapper config e snapshot" "/etc/snapper/configs/root assente/illeggibile"
    else
        snap_subvol="$(sed -n 's/^SUBVOLUME=//p' /etc/snapper/configs/root | head -n1 | tr -d '"')"
        snap_fstype="$(sed -n 's/^FSTYPE=//p' /etc/snapper/configs/root | head -n1 | tr -d '"')"
        run_priv snapper -c root list
        if [ "$snap_subvol" != "/" ] || [ "$snap_fstype" != btrfs ]; then
            fail INST-11 "snapper config e snapshot" "config root SUBVOLUME=${snap_subvol:-?} FSTYPE=${snap_fstype:-?} (attesi / e btrfs)"
        elif [ "$RUN_RC" = 126 ]; then
            warn INST-11 "snapper config e snapshot" "config coerente ma $RUN_OUT"
        elif [ "$RUN_RC" != 0 ]; then
            fail INST-11 "snapper config e snapshot" "snapper -c root list rc=$RUN_RC: $(first_line "$RUN_OUT")"
        else
            snap_count="$(printf '%s\n' "$RUN_OUT" | grep -Ec '^[[:space:]]*[0-9]+' || true)"
            pass INST-11 "snapper config e snapshot" "config root SUBVOLUME=/ FSTYPE=btrfs, snapper list ok, snapshot elencati: $snap_count"
        fi
    fi

    # INST-12 (audit B4 + perf): servizi abilitati per il prossimo
    # boot (is-enabled, non solo attivi ora: SVC-01..03 coprono
    # l'attivita'). Da ISO6 (NET-04, cups.socket-only) cups.service
    # o cups.path enabled = FAIL, non piu' WARN.
    # flatpak-system-helper in multi-user.wants = FAIL (unit puro
    # D-Bus, symlink rimosso dall'audit perf: non deve tornare).
    svc_problems=""; svc_warns=""; svc_states=""
    for unit in NetworkManager.service sddm.service ufw.service \
                grub-btrfsd.service snapper-timeline.timer \
                snapper-cleanup.timer reflector.timer fstrim.timer \
                systemd-oomd.service bluetooth.service cups.socket; do
        run systemctl is-enabled "$unit"
        unit_state="$(first_line "$RUN_OUT")"
        svc_states="$svc_states $unit=$unit_state"
        case "$unit_state" in
            enabled|alias) ;;
            *) svc_problems="$svc_problems $unit=$unit_state" ;;
        esac
    done
    for cups_unit in cups.service cups.path; do
        run systemctl is-enabled "$cups_unit"
        cups_state="$(first_line "$RUN_OUT")"
        svc_states="$svc_states $cups_unit=$cups_state"
        if [ "$cups_state" = enabled ]; then
            svc_problems="$svc_problems $cups_unit-enabled(atteso solo cups.socket, NET-04/ISO6)"
        fi
    done
    if [ -e /etc/systemd/system/multi-user.target.wants/flatpak-system-helper.service ]; then
        svc_problems="$svc_problems flatpak-system-helper-in-multi-user.wants"
    fi
    if [ -n "$svc_problems" ]; then
        fail INST-12 "servizi enabled installato" "non abilitati/problemi:$svc_problems (stati:$svc_states)"
    elif [ -n "$svc_warns" ]; then
        warn INST-12 "servizi enabled installato" "tutti enabled ma:$svc_warns"
    else
        pass INST-12 "servizi enabled installato" "NM/sddm/ufw/grub-btrfsd/snapper-timer/reflector/fstrim/oomd/bluetooth/cups.socket enabled, cups.service/path non enabled, niente flatpak-system-helper in wants"
    fi

    # INST-13: identita' installato e residui live critici.
    # hostname atteso dal template users.conf (installazione con
    # default: se l'operatore l'ha cambiato in Calamares, questo
    # FAIL va triagato come scostamento consapevole, non bug).
    # machine-id: non confrontabile con la live da qui (nessun
    # riferimento), si prova che sia rigenerato e ben formato.
    id_problems=""; id_warns=""
    host_name="$(cat /etc/hostname 2>/dev/null | head -n1)"
    [ -n "$host_name" ] || host_name="$(hostname 2>/dev/null || true)"
    if [ "$host_name" != "tushios-pc" ]; then
        id_problems="$id_problems hostname=${host_name:-assente}(atteso-tushios-pc)"
    elif ! grep -qw 'tushios-pc' /etc/hosts 2>/dev/null; then
        id_warns="$id_warns tushios-pc-assente-in-/etc/hosts"
    fi
    machine_id="$(cat /etc/machine-id 2>/dev/null | head -n1 | tr -d ' \n')"
    case "$machine_id" in
        ""|uninitialized)
            id_problems="$id_problems machine-id=${machine_id:-vuoto}" ;;
        *[!0-9a-f]*)
            id_problems="$id_problems machine-id-non-esadecimale($machine_id)" ;;
        *)
            [ "${#machine_id}" = 32 ] \
                || id_problems="$id_problems machine-id-lunghezza-${#machine_id}" ;;
    esac
    if [ -r /var/lib/dbus/machine-id ]; then
        dbus_id="$(cat /var/lib/dbus/machine-id | head -n1 | tr -d ' \n')"
        [ "$dbus_id" = "$machine_id" ] \
            || id_warns="$id_warns dbus-machine-id-diverso-da-/etc/machine-id"
    fi
    if id tushios >/dev/null 2>&1; then
        id_problems="$id_problems utente-live-tushios-ancora-presente"
    fi
    if [ -e /etc/polkit-1/rules.d/49-tushios-live.rules ]; then
        id_problems="$id_problems polkit-live-49-tushios-live.rules-presente"
    fi
    if [ -n "$id_problems" ]; then
        fail INST-13 "hostname/machine-id/residui live" "problemi:$id_problems"
    elif [ -n "$id_warns" ]; then
        warn INST-13 "hostname/machine-id/residui live" "hostname=tushios-pc machine-id rigenerato, ma:$id_warns"
    else
        pass INST-13 "hostname/machine-id/residui live" "hostname=tushios-pc, machine-id 32-hex rigenerato, niente utente live ne' polkit live"
    fi

    # INST-14: locale/tastiera/fuso dell'installazione default
    # (SYS-02/03 sono generici e in parte WARN: qui, su installato
    # con default Calamares, KEYMAP/TZ sbagliati sono FAIL; il
    # layout di sessione Plasma resta WARN perche' dipende da cosa
    # scrive Calamares, da confermare in VM: docs/I18N-A11Y.md 4.3).
    loc_problems=""; loc_warns=""
    [ "$lang_conf" = "it_IT.UTF-8" ] \
        || loc_problems="$loc_problems LANG=${lang_conf:-assente}"
    [ "$keymap" = it ] \
        || loc_problems="$loc_problems KEYMAP=${keymap:-assente}"
    [ "$tz" = "Europe/Rome" ] \
        || loc_problems="$loc_problems TZ=${tz:-assente}"
    kxk_layout="$(ini_key "$TARGET_HOME/.config/kxkbrc" Layout LayoutList)"
    case ",$kxk_layout," in
        *,it,*) ;;
        *) loc_warns="$loc_warns kxkbrc-LayoutList=${kxk_layout:-assente}(layout-sessione-da-verificare)" ;;
    esac
    # Formato reale Xorg: Option "XkbLayout" "it" (grep senza Option
    # dava falso WARN host-side ISO5).
    if ! grep -qs 'Option[[:space:]]*"XkbLayout"[[:space:]]*"it"' /etc/X11/xorg.conf.d/00-keyboard.conf; then
        loc_warns="$loc_warns X11-XkbLayout-it-non-evidente"
    fi
    if [ -n "$loc_problems" ]; then
        fail INST-14 "locale/tastiera/fuso installato" "problemi:$loc_problems (attesi it_IT.UTF-8, KEYMAP=it, Europe/Rome)"
    elif [ -n "$loc_warns" ]; then
        warn INST-14 "locale/tastiera/fuso installato" "LANG/KEYMAP/TZ ok ma:$loc_warns"
    else
        pass INST-14 "locale/tastiera/fuso installato" "LANG=it_IT.UTF-8 KEYMAP=it TZ=Europe/Rome layout sessione it"
    fi

    # INST-15: updater presente, versione coerente col pacchetto
    # installato e rollback documentato in help (mai eseguire
    # --rollback in autotest). Niente versione hardcodata: fino a
    # ISO12 qui c'era '0.1.3' e con updater 0.2.0 era un FAIL falso
    # garantito (audit ISO13 area F). La verita' e' pacman -Q.
    if ! have tushios-update; then
        fail INST-15 "tushios-update versione/rollback" "binario tushios-update assente"
    else
        run tushios-update --version
        updater_version="$(first_line "$RUN_OUT")"
        updater_ver="${updater_version#tushios-update }"
        run tushios-update --help
        updater_help="$RUN_OUT"
        pkg_ver=""
        if have pacman; then
            run pacman -Q tushios-updater
            # "tushios-updater 0.2.0-1" -> pkgver "0.2.0" (senza pkgrel)
            pkg_ver="$(first_line "$RUN_OUT")"
            pkg_ver="${pkg_ver##* }"; pkg_ver="${pkg_ver%-*}"
        fi
        case "$updater_version" in
            "tushios-update "[0-9]*.[0-9]*.[0-9]*) ;;
            *) updater_ver="" ;;
        esac
        if [ -z "$updater_ver" ]; then
            fail INST-15 "tushios-update versione/rollback" "--version='$updater_version' (atteso formato 'tushios-update X.Y.Z')"
        elif [ -n "$pkg_ver" ] && [ "$updater_ver" != "$pkg_ver" ]; then
            fail INST-15 "tushios-update versione/rollback" "--version $updater_ver != pacchetto tushios-updater $pkg_ver (binario e pacchetto disallineati)"
        elif ! contains "$updater_help" "--rollback"; then
            fail INST-15 "tushios-update versione/rollback" "versione ok ma --rollback assente in --help"
        else
            pass INST-15 "tushios-update versione/rollback" "--version $updater_ver coerente con pacman, --rollback presente in --help"
        fi
    fi

    # INST-16 (docs/DEFAULT-APPS.md): app predefinite reali.
    # Si legge mimeapps.list dell'utente E si prova che il desktop
    # file dichiarato esista (il bug vlc: org.videolan.VLC era
    # dichiarato ma inesistente su Arch). xdg-mime come utente e'
    # evidenza incrociata: se non concorda col file, WARN.
    mime_file="$TARGET_HOME/.config/mimeapps.list"
    if [ ! -r "$mime_file" ]; then
        fail INST-16 "app predefinite mime" "$mime_file assente/illeggibile"
    else
        mime_problems=""; mime_warns=""
        for mime_pair in \
            "application/pdf:org.kde.okular.desktop" \
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document:libreoffice-writer.desktop" \
            "video/mp4:vlc.desktop" \
            "application/zip:org.kde.ark.desktop" \
            "image/heif:org.kde.gwenview.desktop"; do
            mime_type="${mime_pair%%:*}"; mime_want="${mime_pair##*:}"
            mime_got="$(mimeapps_default "$mime_file" "$mime_type")"
            # mimeapps puo' elencare piu' candidati separati da ';':
            # conta il primo, che e' il default effettivo.
            mime_got="${mime_got%%;*}"
            if [ "$mime_got" != "$mime_want" ]; then
                mime_problems="$mime_problems $mime_type=${mime_got:-assente}(atteso-$mime_want)"
            elif [ ! -f "/usr/share/applications/$mime_want" ] \
                 && [ ! -f "$TARGET_HOME/.local/share/applications/$mime_want" ]; then
                mime_problems="$mime_problems $mime_want-dichiarato-ma-desktop-file-assente"
            fi
        done
        if have xdg-mime; then
            for mime_type in application/pdf video/mp4 image/heic; do
                run_as_user xdg-mime query default "$mime_type"
                xdg_got="$(first_line "$RUN_OUT")"
                case "$mime_type" in
                    application/pdf) xdg_want="org.kde.okular.desktop" ;;
                    video/mp4)       xdg_want="vlc.desktop" ;;
                    image/heic)      xdg_want="org.kde.gwenview.desktop" ;;
                esac
                if [ "$RUN_RC" = 126 ]; then
                    mime_warns="$mime_warns xdg-mime-non-eseguibile-come-$TARGET_USER"
                    break
                elif [ "$xdg_got" != "$xdg_want" ]; then
                    # image/heic e' alias di image/heif: se xdg-mime
                    # non lo risolve ma heif e' a posto, e' WARN
                    # (handler dichiarato presente), non FAIL.
                    mime_warns="$mime_warns xdg-mime-$mime_type=${xdg_got:-vuoto}(atteso-$xdg_want)"
                fi
            done
        fi
        if [ -n "$mime_problems" ]; then
            fail INST-16 "app predefinite mime" "problemi:$mime_problems"
        elif [ -n "$mime_warns" ]; then
            warn INST-16 "app predefinite mime" "mimeapps.list coerente (pdf/docx/mp4/zip/heif) ma:$mime_warns"
        else
            pass INST-16 "app predefinite mime" "pdf=okular docx=libreoffice-writer mp4=vlc.desktop zip=ark heif=gwenview, desktop file presenti, xdg-mime concorda"
        fi
    fi

    # INST-17 (docs/I18N-A11Y.md 4.2/4.3): Orca raggiungibile da
    # tastiera. Binding su tushios-orca.desktop (launcher visibile
    # nostro): [orca.desktop] diretto viene scartato da kglobalaccel
    # al primo login perche' orca.desktop e' NoDisplay=true (FAIL
    # host-side ISO5). Qui si prova binding + launcher visibile;
    # che kglobalaccel lo attivi e Orca parli italiano resta
    # verifica VM/screenshot (Meta+Alt+S a mano).
    orca_launch="$(ini_key "$TARGET_HOME/.config/kglobalshortcutsrc" tushios-orca.desktop _launch)"
    orca_key="${orca_launch%%,*}"
    if [ "$orca_key" != "Meta+Alt+S" ]; then
        fail INST-17 "scorciatoia Orca" "[tushios-orca.desktop] _launch=${orca_launch:-assente} in kglobalshortcutsrc (atteso Meta+Alt+S)"
    elif [ ! -f /usr/share/applications/tushios-orca.desktop ]; then
        fail INST-17 "scorciatoia Orca" "binding presente ma /usr/share/applications/tushios-orca.desktop assente"
    elif grep -qs '^NoDisplay=true' /usr/share/applications/tushios-orca.desktop; then
        fail INST-17 "scorciatoia Orca" "tushios-orca.desktop e' NoDisplay=true: kglobalaccel scarterebbe il binding"
    elif ! have orca && [ ! -f /usr/share/applications/orca.desktop ]; then
        fail INST-17 "scorciatoia Orca" "binding Meta+Alt+S presente ma orca non installato"
    else
        pass INST-17 "scorciatoia Orca" "_launch=Meta+Alt+S per tushios-orca.desktop visibile, orca presente"
    fi
fi

# ------------------------------------------------------------ evidenze
# Blocco grezzo per il report: valori veri, non giudizi. Dimensioni
# contenute per non intasare la seriale in TCG.
info "raccolta evidenze grezze"
run free -h;                ev_free="$RUN_OUT"
run zramctl;                ev_zram="$RUN_OUT"
run lsblk -f;               ev_lsblk="$RUN_OUT"
run findmnt -no TARGET,SOURCE,FSTYPE,OPTIONS / /home /.snapshots /boot/efi; ev_mounts="$RUN_OUT"
run df -h / "$TARGET_HOME"; ev_df="$RUN_OUT"
run systemctl --failed --no-pager; ev_failed="$RUN_OUT"
run loginctl list-sessions --no-pager; ev_sessions="$RUN_OUT"

emit_block "os-release" "$osr"
emit_block "pacchetti chiave (pacman -Q)" "$pkg_versions"
emit_block "free -h" "$ev_free"
emit_block "zramctl" "$ev_zram"
emit_block "systemd-analyze blame (prime 10)" "$blame_top"
emit_block "systemctl --failed" "$ev_failed"
emit_block "loginctl list-sessions" "$ev_sessions"
emit_block "lsblk -f" "$ev_lsblk"
emit_block "mount chiave" "$ev_mounts"
emit_block "df -h" "$ev_df"
[ -n "${welcome_check_out:-}" ] && emit_block "tushios-welcome --check" "$welcome_check_out"
[ -n "${update_dryrun_out:-}" ] && emit_block "tushios-update --dry-run" "$update_dryrun_out"

# ------------------------------------------------------------ riepilogo
DURATION=$(( $(date +%s) - START_EPOCH ))
if [ "$FAIL_N" = 0 ]; then RESULT="PASS"; else RESULT="FAIL"; fi
emit "TUSHIOS-AUTOTEST-SUMMARY mode=$MODE pass=$PASS_N fail=$FAIL_N warn=$WARN_N skip=$SKIP_N duration=${DURATION}s result=$RESULT"
[ -n "$FAILED_IDS" ] && emit "TUSHIOS-AUTOTEST-FAILED-IDS:$FAILED_IDS"
emit "TUSHIOS-AUTOTEST-END result=$RESULT"

if [ "$FAIL_N" -gt 0 ]; then
    exit 1
fi
if [ "$STRICT" = 1 ] && [ "$WARN_N" -gt 0 ]; then
    exit 1
fi
exit 0
