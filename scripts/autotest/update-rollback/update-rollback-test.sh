#!/usr/bin/env bash
# update-rollback-test.sh — test REALE update+rollback su TushiOS installata.
#
# Gira DENTRO la VM installata (root Btrfs, utente tester), senza rete:
# costruisce un pacchetto dummy locale 1.0 -> 1.1, lo aggiorna con
# tushios-update --apply (repo locale file://, unico repo attivo durante
# il test: -Syu completo ma offline e deterministico), verifica snapshot
# pre/post snap-pac e voci GRUB, esegue il rollback con
# tushios-update --rollback e, dopo il riavvio, verifica che il sistema
# sia tornato alla 1.0, sano, con /home intatta e aggiornamenti di nuovo
# disponibili (il rollback non deve bloccare il futuro).
#
# Fasi (stato in ~/tushios-ur-test/state, su @home: sopravvive al rollback):
#   preflight   controlli in sola lettura (layout, snapper, GRUB, hook)
#   setup       dummy 1.0 installato, repo locale con 1.1, pacman.conf di test
#   update      --check (rc5) + --apply --yes, snapshot pre/post, voci GRUB
#   rollback    tushios-update --rollback <pre> --yes (poi riavviare a mano)
#   verify      DOPO il riavvio: dummy 1.0, sistema sano, check rc5 di nuovo
#   cleanup     rimuove dummy/conf di test; con --yes cancella @.pre-rollback-*
#   gate-snapper  SOLO su clone: prova che "snapper rollback" da solo NON
#                 basta con subvol=@ pinnato (poi gate-verify dopo reboot)
#   run-all     preflight+setup+update+rollback, si ferma prima del reboot
#
# Uso tipico:
#   sudo bash update-rollback-test.sh run-all
#   sudo reboot
#   sudo bash update-rollback-test.sh verify
#   sudo bash update-rollback-test.sh cleanup --yes
#
# Opzioni: --dry-run (stampa le azioni mutanti senza eseguirle),
#          --selftest (costruisce i dummy in tmp e li valida; nessun root,
#                      funziona anche fuori da Arch), --yes (cleanup/gate),
#          --i-understand-clone (obbligatoria per gate-snapper).
# Env: UR_HOME (default: home di $SUDO_USER, else /home/tester),
#      UR_GRUB_WAIT (secondi attesa voci GRUB, default 180).
set -uo pipefail

PHASE="${1:-}"; shift || true
DRY=0; YES=0; CLONE_OK=0
for a in "$@"; do
    case "$a" in
        --dry-run) DRY=1 ;;
        --yes) YES=1 ;;
        --i-understand-clone) CLONE_OK=1 ;;
        *) echo "opzione sconosciuta: $a" >&2; exit 2 ;;
    esac
done

if [ -n "${UR_HOME:-}" ]; then BASE_HOME="$UR_HOME"
elif [ -n "${SUDO_USER:-}" ] && [ -d "/home/$SUDO_USER" ]; then BASE_HOME="/home/$SUDO_USER"
elif [ -d /home/tester ]; then BASE_HOME=/home/tester
else BASE_HOME="$HOME"; fi
TEST_DIR="$BASE_HOME/tushios-ur-test"
REPO_DIR="$TEST_DIR/repo"
PKG_DIR="$TEST_DIR/pkgs"
STATE_FILE="$TEST_DIR/state"
LOG_FILE="$TEST_DIR/test.log"
DUMMY=tushios-dummy-test
MARKER=/etc/tushios-dummy-version
GRUB_WAIT="${UR_GRUB_WAIT:-180}"

PASS=0; FAIL=0; WARN=0
log()  { printf '%s\n' "$*" | tee -a "$LOG_FILE" 2>/dev/null || printf '%s\n' "$*"; }
pass() { PASS=$((PASS+1)); log "[PASS] $1 :: $2"; }
fail() { FAIL=$((FAIL+1)); log "[FAIL] $1 :: $2"; }
warn() { WARN=$((WARN+1)); log "[WARN] $1 :: $2"; }
info() { log "[INFO] $*"; }
die()  { log "[FAIL] $*"; summary; exit 1; }
summary() { log "== update-rollback-test ($PHASE): PASS=$PASS FAIL=$FAIL WARN=$WARN log=$LOG_FILE"; }

# Esegue un comando mutante (o lo stampa in dry-run), loggandolo.
run() {
    log "+ $*"
    [ "$DRY" -eq 1 ] && return 0
    "$@" 2>&1 | tee -a "$LOG_FILE"
    return "${PIPESTATUS[0]}"
}
state_get() { [ -f "$STATE_FILE" ] && sed -n "s/^$1=//p" "$STATE_FILE" | tail -n1; }
state_set() {
    [ "$DRY" -eq 1 ] && { info "[dry-run] state $1=$2"; return 0; }
    mkdir -p "$TEST_DIR"
    touch "$STATE_FILE"
    grep -v "^$1=" "$STATE_FILE" > "$STATE_FILE.tmp" || true
    printf '%s=%s\n' "$1" "$2" >> "$STATE_FILE.tmp"
    mv "$STATE_FILE.tmp" "$STATE_FILE"
}
dummy_version() { pacman -Q "$DUMMY" 2>/dev/null | awk '{print $2}'; }
marker_value()  { cat "$MARKER" 2>/dev/null || echo assente; }
# snapper stampa la tabella con separatore unicode "│" (non "|"):
# normalizzarlo prima di awk, altrimenti ids vuoti e UR-33 falso FAIL
# (bug host-side ISO5). sed, non tr: tr e' byte-wise e "│" (3 byte)
# diventerebbe "|||", rompendo il campo Tipo di snapper_pre_ids.
snapper_ids()   { snapper -c root list 2>/dev/null | sed 's/│/|/g' | awk -F'|' '$1 ~ /^[[:space:]]*[0-9]+[[:space:]]*$/ {gsub(/[[:space:]]/,"",$1); print $1}'; }
snapper_pre_ids() {
    snapper -c root list 2>/dev/null | sed 's/│/|/g' | awk -F'|' '
        $1 ~ /^[[:space:]]*[0-9]+[[:space:]]*$/ {
            id=$1; type=$2; gsub(/[[:space:]]/,"",id); gsub(/[[:space:]]/,"",type)
            if (type=="pre") print id }'
}

build_dummy() { # versione marker outfile — pacchetto pacman senza makepkg
    local ver="$1" marker="$2" out="$3" stage
    stage="$(mktemp -d)"
    mkdir -p "$stage/etc" "$stage/usr/share/$DUMMY"
    printf '%s\n' "$marker" > "$stage/etc/tushios-dummy-version"
    printf '%s\n' "$ver" > "$stage/usr/share/$DUMMY/version"
    cat > "$stage/.PKGINFO" <<EOF
pkgname = $DUMMY
pkgbase = $DUMMY
pkgver = $ver-1
pkgdesc = Pacchetto dummy per test update/rollback TushiOS (non installare fuori dai test)
builddate = 1766188800
packager = TushiOS test
size = 1024
arch = any
license = GPL-3.0-or-later
EOF
    tar -czf "$out" -C "$stage" .PKGINFO etc usr
    rm -rf "$stage"
}

selftest() {
    local tmp; tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' RETURN
    build_dummy 1.0 1 "$tmp/$DUMMY-1.0-1-any.pkg.tar.gz"
    build_dummy 1.1 2 "$tmp/$DUMMY-1.1-1-any.pkg.tar.gz"
    local f
    for f in "$tmp"/*.pkg.tar.gz; do
        tar -tzf "$f" | grep -qx '.PKGINFO' || { echo "FAIL selftest: .PKGINFO assente in $f"; return 1; }
        tar -tzf "$f" | grep -qx 'etc/tushios-dummy-version' || { echo "FAIL selftest: marker assente in $f"; return 1; }
        tar -xzOf "$f" .PKGINFO | grep -q '^pkgver = ' || { echo "FAIL selftest: pkgver assente in $f"; return 1; }
    done
    [ "$(tar -xzOf "$tmp/$DUMMY-1.0-1-any.pkg.tar.gz" etc/tushios-dummy-version)" = 1 ] || return 1
    [ "$(tar -xzOf "$tmp/$DUMMY-1.1-1-any.pkg.tar.gz" etc/tushios-dummy-version)" = 2 ] || return 1
    echo "PASS selftest: dummy 1.0(marker=1) e 1.1(marker=2) costruiti e validati in $tmp"
}

need_root() {
    [ "$DRY" -eq 1 ] && return 0
    [ "$EUID" -eq 0 ] || die "serve root: sudo bash $0 $PHASE"
}

# ---------------------------------------------------------------- preflight
phase_preflight() {
    info "preflight su $(hostname) — $(date '+%F %T') — tushios-update $(tushios-update --version 2>/dev/null || echo ASSENTE)"
    local fstype opts
    fstype="$(findmnt -no FSTYPE / 2>/dev/null || echo ?)"
    opts="$(findmnt -no OPTIONS / 2>/dev/null || echo ?)"
    [ "$fstype" = btrfs ] && pass UR-01 "root Btrfs" "$fstype" || fail UR-01 "root Btrfs" "fstype=$fstype (test richiede Btrfs)"
    case ",$opts," in
        *,subvol=/@,*|*,subvol=@,*) pass UR-02 "root da subvol=@" "$opts" ;;
        *) fail UR-02 "root da subvol=@" "options=$opts" ;;
    esac
    local sv
    for sv in @ @home @snapshots @var_log; do
        if btrfs subvolume list / 2>/dev/null | grep -Eq "path ${sv}\$"; then
            pass UR-03 "subvolume $sv" "presente"
        else
            fail UR-03 "subvolume $sv" "assente in btrfs subvolume list"
        fi
    done
    grep -E 'subvol=' /etc/fstab | tee -a "$LOG_FILE" >/dev/null || true
    if grep -q 'subvol=/@' /etc/fstab; then
        pass UR-04 "fstab fissa subvol=/@" "$(grep -c 'subvol=' /etc/fstab) righe subvol= (gate snapper-rollback: vedi docs)"
    else
        warn UR-04 "fstab senza subvol=/@" "layout diverso dall'atteso Calamares"
    fi
    if [ -r /boot/grub/grub.cfg ]; then
        local rootflags
        rootflags="$(grep -o 'rootflags=[^ ]*' /boot/grub/grub.cfg | sort -u | tr '\n' ' ')"
        info "grub.cfg rootflags: ${rootflags:-nessuno}"
        case "$rootflags" in
            *subvol=@*) pass UR-05 "GRUB fissa rootflags subvol=@" "$rootflags" ;;
            *) warn UR-05 "GRUB senza rootflags subvol=@" "rootflags=${rootflags:-nessuno}" ;;
        esac
    else
        fail UR-05 "grub.cfg leggibile" "/boot/grub/grub.cfg assente"
    fi
    if [ -f /etc/snapper/configs/root ] && snapper -c root list >/dev/null 2>&1; then
        pass UR-06 "snapper config root" "list ok, snapshot: $(snapper_ids | tr '\n' ' ')"
        grep -E '^(NUMBER_LIMIT|TIMELINE_LIMIT|EMPTY_PRE_POST)' /etc/snapper/configs/root | while read -r l; do info "snapper $l"; done
    else
        fail UR-06 "snapper config root" "config assente o list fallita (postinstall?)"
    fi
    local hook=/usr/share/libalpm/hooks/00_snapper-pre.hook
    if [ -e "$hook" ]; then
        if grep -qi '^AbortOnFail' "$hook"; then
            pass UR-07 "hook snap-pac con AbortOnFail" "$hook"
        else
            warn UR-07 "hook snap-pac senza AbortOnFail" "pacman potrebbe aggiornare anche se lo snapshot pre fallisce: $hook"
        fi
    else
        warn UR-07 "hook snap-pac assente" "gli snapshot li crea tushios-update (percorso senza snap-pac)"
    fi
    local gd; gd="$(systemctl is-active grub-btrfsd.service 2>/dev/null || echo ?)"
    [ "$gd" = active ] && pass UR-08 "grub-btrfsd attivo" "$gd" \
        || fail UR-08 "grub-btrfsd attivo" "stato=$gd (voci snapshot GRUB a rischio)"
    command -v btrfs-assistant >/dev/null && pass UR-09 "Btrfs Assistant presente" "$(command -v btrfs-assistant)" \
        || warn UR-09 "Btrfs Assistant assente" "strada grafica non disponibile"
    command -v repo-add >/dev/null && pass UR-10 "repo-add presente" "$(command -v repo-add)" \
        || fail UR-10 "repo-add presente" "serve per il repo locale dummy"
    local failed_now; failed_now="$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | sort | tr '\n' ' ')"
    state_set BASELINE_FAILED "$failed_now"
    info "systemctl --failed baseline: ${failed_now:-nessuna}"
    [ -z "$failed_now" ] && pass UR-11 "nessuna unit fallita" "baseline pulita" \
        || warn UR-11 "unit già fallite" "$failed_now (confrontate in verify)"
    info "spazio libero /: $(df -h / | awk 'NR==2{print $4}')"
    info "SCREENSHOT da prendere ora: desktop + 'snapper -c root list' (evidenza pre-test)"
}

# -------------------------------------------------------------------- setup
write_test_pacman_conf() {
    # Solo il repo locale: -Syu resta COMPLETO rispetto ai repo attivi,
    # ma offline e deterministico (niente aggiornamenti veri in TCG).
    if [ "$DRY" -eq 1 ]; then info "[dry-run] scriverei /etc/pacman.conf di test (solo [tushios-ur-test] file://$REPO_DIR)"; return 0; fi
    [ -f "$TEST_DIR/pacman.conf.orig" ] || cp /etc/pacman.conf "$TEST_DIR/pacman.conf.orig"
    cat > /etc/pacman.conf <<EOF
# pacman.conf TEMPORANEO del test update-rollback (originale in $TEST_DIR/pacman.conf.orig)
[options]
HoldPkg = pacman glibc
Architecture = auto
CheckSpace
SigLevel = Required DatabaseOptional
LocalFileSigLevel = Optional

[tushios-ur-test]
SigLevel = Never
Server = file://$REPO_DIR
EOF
}
restore_pacman_conf() {
    if [ -f "$TEST_DIR/pacman.conf.orig" ]; then
        run cp "$TEST_DIR/pacman.conf.orig" /etc/pacman.conf
        info "pacman.conf originale ripristinato"
    fi
}

phase_setup() {
    need_root
    if [ "$(state_get UPDATE_DONE)" = 1 ] && [ "$YES" -ne 1 ]; then
        die "update già eseguito (state UPDATE_DONE=1): setup rifiutato senza --yes"
    fi
    run mkdir -p "$REPO_DIR" "$PKG_DIR"
    [ "$DRY" -eq 1 ] || { mkdir -p "$TEST_DIR"; : >> "$LOG_FILE"; }
    # Marcatore in /home: deve sopravvivere al rollback (@home separato).
    if [ "$DRY" -eq 0 ]; then
        printf 'creato prima del rollback %s\n' "$(date '+%F %T')" > "$TEST_DIR/prima-del-rollback.txt"
        chown -R "$(stat -c %U "$BASE_HOME")" "$TEST_DIR" 2>/dev/null || true
    fi
    if [ "$DRY" -eq 0 ]; then
        build_dummy 1.0 1 "$PKG_DIR/$DUMMY-1.0-1-any.pkg.tar.gz"
        build_dummy 1.1 2 "$PKG_DIR/$DUMMY-1.1-1-any.pkg.tar.gz"
        cp "$PKG_DIR/$DUMMY-1.1-1-any.pkg.tar.gz" "$REPO_DIR/"
        ( cd "$REPO_DIR" && repo-add -q tushios-ur-test.db.tar.gz "$DUMMY-1.1-1-any.pkg.tar.gz" ) \
            || die "repo-add fallito"
        pass UR-20 "repo locale dummy" "$REPO_DIR (1.1-1), pacchetto 1.0 in $PKG_DIR"
    else
        info "[dry-run] build dummy 1.0/1.1 + repo-add in $REPO_DIR"
    fi
    # Installa la 1.0 (esercita anche snap-pac in transazione -U).
    if [ "$(dummy_version)" = "1.0-1" ]; then
        info "dummy 1.0-1 già installato: salto -U"
    else
        run pacman -U --noconfirm "$PKG_DIR/$DUMMY-1.0-1-any.pkg.tar.gz" \
            || die "installazione dummy 1.0 fallita"
    fi
    [ "$DRY" -eq 1 ] || {
        [ "$(dummy_version)" = "1.0-1" ] && [ "$(marker_value)" = 1 ] \
            && pass UR-21 "dummy 1.0 installato" "pacman -Q=$DUMMY 1.0-1 marker=1" \
            || fail UR-21 "dummy 1.0 installato" "versione=$(dummy_version) marker=$(marker_value)"
    }
    write_test_pacman_conf
    run pacman -Sy --noconfirm || die "sync repo locale fallita (pacman -Sy sul solo repo di test)"
    state_set SETUP_DONE 1
    info "setup completo: prossimo passo 'update'"
}

# ------------------------------------------------------------------- update
phase_update() {
    need_root
    [ "$(state_get SETUP_DONE)" = 1 ] || [ "$DRY" -eq 1 ] || die "setup non eseguito: prima 'setup'"
    # --check come utente tester se esiste (percorso timer/notifica).
    local check_out check_rc=0
    if id tester >/dev/null 2>&1 && [ "$DRY" -eq 0 ]; then
        check_out="$(runuser -u tester -- env HOME=/home/tester tushios-update --check 2>&1)" || check_rc=$?
    else
        check_out="$(tushios-update --check 2>&1)" || check_rc=$?
    fi
    printf '%s\n' "$check_out" | tee -a "$LOG_FILE" >/dev/null
    if [ "$DRY" -eq 1 ]; then info "[dry-run] tushios-update --check (atteso rc5, dummy elencato)"
    elif [ "$check_rc" -eq 5 ] && printf '%s' "$check_out" | grep -q "$DUMMY"; then
        pass UR-30 "--check elenca dummy" "rc=5"
    else
        fail UR-30 "--check elenca dummy" "rc=$check_rc (atteso 5) output in $LOG_FILE"
    fi

    local ids_before pre_before
    ids_before="$(snapper_ids | sort -n | tr '\n' ' ')"
    pre_before="$(snapper_pre_ids | sort -n | tr '\n' ' ')"
    info "snapshot prima dell'update: ${ids_before:-nessuno}"
    state_set IDS_BEFORE "$ids_before"

    local apply_rc=0
    run tushios-update --apply --yes || apply_rc=$?
    if [ "$DRY" -eq 1 ]; then info "[dry-run] atteso: snapshot pre, -Syu dummy 1.1, snapshot post"
    elif [ "$apply_rc" -eq 0 ]; then
        pass UR-31 "--apply riuscito" "rc=0"
    elif [ "$apply_rc" -eq 1 ] && [ "$(dummy_version)" = "1.1-1" ]; then
        # Flatpak offline può far fallire l'esito parziale: sistema ok.
        warn UR-31 "--apply esito parziale" "rc=1 ma dummy aggiornato (probabile Flatpak offline): vedi log"
    else
        fail UR-31 "--apply riuscito" "rc=$apply_rc dummy=$(dummy_version)"
    fi
    [ "$DRY" -eq 1 ] || {
        [ "$(dummy_version)" = "1.1-1" ] && [ "$(marker_value)" = 2 ] \
            && pass UR-32 "dummy aggiornato a 1.1" "marker=2" \
            || fail UR-32 "dummy aggiornato a 1.1" "versione=$(dummy_version) marker=$(marker_value)"
    }

    # Snapshot nuovi: il target di rollback è il nuovo "pre" (snap-pac o
    # tushios-update); in fallback il nuovo id più basso.
    local ids_after new_ids new_pre target=""
    ids_after="$(snapper_ids | sort -n | tr '\n' ' ')"
    new_ids="$(comm -13 <(printf '%s\n' $ids_before | sort -n) <(printf '%s\n' $ids_after | sort -n) | tr '\n' ' ')"
    new_pre="$(comm -13 <(printf '%s\n' $pre_before | sort -n) <(snapper_pre_ids | sort -n) | head -n1)"
    target="${new_pre:-$(printf '%s\n' $new_ids | head -n1)}"
    info "snapshot dopo l'update: $ids_after | nuovi: ${new_ids:-nessuno} | target rollback: ${target:-?}"
    snapper -c root list 2>/dev/null | tee -a "$LOG_FILE" >/dev/null || true
    if [ "$DRY" -eq 1 ]; then
        info "[dry-run] identificherei il nuovo snapshot pre come target di rollback"
    elif [ -n "$target" ] && [ "$(printf '%s\n' $new_ids | grep -c .)" -ge 2 ]; then
        pass UR-33 "coppia snapshot pre/post creata" "nuovi=$new_ids target=$target"
    elif [ -n "$target" ]; then
        warn UR-33 "snapshot creati" "nuovi=$new_ids (attesa coppia pre/post) target=$target"
    else
        fail UR-33 "snapshot pre creato" "nessun nuovo snapshot: rollback impossibile"
    fi
    [ -n "$target" ] && state_set ROLLBACK_TARGET "$target"

    # Voci GRUB: grub-btrfsd rigenera in asincrono; aspettiamo con timeout.
    if [ "$DRY" -eq 0 ] && [ -n "$target" ]; then
        local waited=0 found=0
        while [ "$waited" -lt "$GRUB_WAIT" ]; do
            if [ -r /boot/grub/grub-btrfs.cfg ] \
               && grep -Eq "@snapshots/$target/|snapshot[s]?[^0-9]*$target([^0-9]|$)" /boot/grub/grub-btrfs.cfg; then
                found=1; break
            fi
            sleep 5; waited=$((waited+5))
        done
        [ "$found" -eq 1 ] \
            && pass UR-34 "voce GRUB snapshot $target" "in grub-btrfs.cfg dopo ~${waited}s" \
            || fail UR-34 "voce GRUB snapshot $target" "assente dopo ${GRUB_WAIT}s: systemctl status grub-btrfsd; journalctl -u grub-btrfsd"
    fi
    # Ripristina subito la conf vera: il sistema non deve restare col solo
    # repo di test. (Lo snapshot pre contiene la conf di test: dopo il
    # rollback la ritroveremo, ed è una prova in più del ripristino.)
    restore_pacman_conf
    state_set UPDATE_DONE 1
    info "SCREENSHOT: terminale apply + snapper list; prossimo passo 'rollback' (o reboot e foto menu GRUB snapshot)"
}

# ----------------------------------------------------------------- rollback
phase_rollback() {
    need_root
    local target; target="$(state_get ROLLBACK_TARGET)"
    [ -n "$target" ] || [ "$DRY" -eq 1 ] || die "nessun ROLLBACK_TARGET nello stato: prima 'update'"
    target="${target:-42}"
    info "rollback allo snapshot $target (dummy ora: $(dummy_version) marker=$(marker_value))"
    run tushios-update --rollback "$target" --yes || die "tushios-update --rollback $target fallito"
    if [ "$DRY" -eq 0 ]; then
        local backup
        backup="$(btrfs subvolume list / 2>/dev/null | grep -o '@\.pre-rollback-[^ ]*' | tail -n1)"
        [ -n "$backup" ] && pass UR-40 "vecchio @ conservato" "$backup" \
            || warn UR-40 "vecchio @ conservato" "nessun @.pre-rollback-* in subvolume list"
        state_set BACKUP_SUBVOL "$backup"
        # Il sistema in esecuzione è ancora quello vecchio finché non si riavvia.
        [ "$(dummy_version)" = "1.1-1" ] \
            && pass UR-41 "sistema corrente intatto pre-reboot" "dummy ancora 1.1 in esecuzione" \
            || warn UR-41 "sistema corrente pre-reboot" "dummy=$(dummy_version)"
    fi
    state_set ROLLBACK_DONE 1
    log ">>> ORA RIAVVIA:  sudo reboot   (foto al menu GRUB: voce principale + sottomenu snapshot)"
    log ">>> Dopo il login: sudo bash $0 verify"
}

# ------------------------------------------------------------------- verify
phase_verify() {
    need_root
    [ "$(state_get ROLLBACK_DONE)" = 1 ] || [ "$DRY" -eq 1 ] \
        || warn UR-50 "stato rollback" "ROLLBACK_DONE non registrato: verifico comunque"
    [ "$(dummy_version)" = "1.0-1" ] && [ "$(marker_value)" = 1 ] \
        && pass UR-51 "dummy tornato a 1.0 dopo reboot" "marker=1" \
        || fail UR-51 "dummy tornato a 1.0 dopo reboot" "versione=$(dummy_version) marker=$(marker_value) — rollback NON effettivo"
    local opts; opts="$(findmnt -no OPTIONS / 2>/dev/null || echo ?)"
    case ",$opts," in
        *,subvol=/@,*|*,subvol=@,*) pass UR-52 "boot da subvol=@" "$opts" ;;
        *) fail UR-52 "boot da subvol=@" "options=$opts" ;;
    esac
    [ -f "$TEST_DIR/prima-del-rollback.txt" ] \
        && pass UR-53 "/home intatta" "marcatore pre-rollback presente" \
        || fail UR-53 "/home intatta" "marcatore assente in $TEST_DIR"
    if grep -q 'tushios-ur-test' /etc/pacman.conf 2>/dev/null; then
        pass UR-54 "pacman.conf dello snapshot" "conf di test ritrovata: prova che @ è quello pre-update"
    else
        info "pacman.conf senza repo di test (ok se snapshot preso dopo il ripristino conf)"
    fi
    local failed_now baseline new_failed
    failed_now="$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | sort | tr '\n' ' ')"
    baseline="$(state_get BASELINE_FAILED)"
    new_failed="$(comm -13 <(printf '%s\n' $baseline | sort) <(printf '%s\n' $failed_now | sort) | tr '\n' ' ')"
    [ -z "${new_failed// /}" ] \
        && pass UR-55 "nessuna nuova unit fallita" "failed ora: ${failed_now:-nessuna}" \
        || fail UR-55 "nessuna nuova unit fallita" "nuove: $new_failed"
    snapper -c root list >/dev/null 2>&1 \
        && pass UR-56 "snapper coerente post-rollback" "snapshot: $(snapper_ids | tr '\n' ' ')" \
        || fail UR-56 "snapper coerente post-rollback" "snapper list fallita"
    # Il futuro non è bloccato: il dummy 1.1 deve essere di nuovo proposto.
    write_test_pacman_conf
    local check_out check_rc=0
    check_out="$(tushios-update --check 2>&1)" || check_rc=$?
    printf '%s\n' "$check_out" | tee -a "$LOG_FILE" >/dev/null
    [ "$check_rc" -eq 5 ] && printf '%s' "$check_out" | grep -q "$DUMMY" \
        && pass UR-57 "aggiornamento riproposto post-rollback" "--check rc=5 elenca dummy 1.1" \
        || fail UR-57 "aggiornamento riproposto post-rollback" "rc=$check_rc"
    restore_pacman_conf
    state_set VERIFY_DONE 1
    info "SCREENSHOT: desktop post-rollback + snapper list + systemctl --failed"
}

# ------------------------------------------------------------------ cleanup
phase_cleanup() {
    need_root
    restore_pacman_conf
    if pacman -Q "$DUMMY" >/dev/null 2>&1; then
        run pacman -R --noconfirm "$DUMMY" || warn UR-60 "rimozione dummy" "pacman -R fallito"
    fi
    [ "$DRY" -eq 1 ] || { pacman -Q "$DUMMY" >/dev/null 2>&1 \
        && fail UR-60 "dummy rimosso" "ancora installato" \
        || pass UR-60 "dummy rimosso" "pacman -Q vuoto"; }
    if [ "$YES" -eq 1 ]; then
        # Cancella i @.pre-rollback-* dal top-level (libera spazio vero).
        local dev mnt sv
        dev="$(findmnt -no SOURCE / | sed 's/\[.*\]$//')"
        mnt="$(mktemp -d)"
        if run mount -o subvolid=5 "$dev" "$mnt"; then
            for sv in "$mnt"/@.pre-rollback-*; do
                [ -e "$sv" ] || continue
                run btrfs subvolume delete "$sv" \
                    && pass UR-61 "backup cancellato" "$(basename "$sv")" \
                    || fail UR-61 "backup cancellato" "$sv"
            done
            run umount "$mnt"
        fi
        rmdir "$mnt" 2>/dev/null || true
    else
        info "backup @.pre-rollback-* conservati (cleanup --yes per cancellarli e liberare spazio)"
    fi
    info "log e stato restano in $TEST_DIR (evidenza); rimuovili a mano se non servono"
}

# ------------------------------------------------------- gate snapper (clone)
phase_gate() {
    need_root
    [ "$CLONE_OK" -eq 1 ] || die "gate-snapper solo su CLONE usa-e-getta: aggiungi --i-understand-clone"
    local target; target="$(state_get ROLLBACK_TARGET)"
    [ -n "$target" ] || die "serve ROLLBACK_TARGET da un update precedente (dummy deve essere 1.1)"
    [ "$(dummy_version)" = "1.1-1" ] || die "dummy non è 1.1 (è $(dummy_version)): gate non significativo"
    info "default subvolume prima: $(btrfs subvolume get-default / 2>/dev/null)"
    state_set GATE_DEFAULT_BEFORE "$(btrfs subvolume get-default / 2>/dev/null | awk '{print $2}')"
    run snapper -c root rollback "$target" || die "snapper rollback fallito"
    info "default subvolume dopo snapper rollback: $(btrfs subvolume get-default / 2>/dev/null)"
    state_set GATE_PENDING 1
    log ">>> RIAVVIA e poi: sudo bash $0 gate-verify"
    log ">>> Atteso (gate confermato): dummy ANCORA 1.1, perché fstab/GRUB fissano subvol=@"
}
phase_gate_verify() {
    need_root
    if [ "$(dummy_version)" = "1.1-1" ] && [ "$(marker_value)" = 2 ]; then
        pass UR-70 "gate subvol=@ confermato" "snapper rollback da solo NON ha ripristinato (dummy ancora 1.1)"
    elif [ "$(dummy_version)" = "1.0-1" ]; then
        warn UR-70 "gate NON riprodotto" "dummy tornato a 1.0: snapper rollback ha avuto effetto su questo layout, aggiornare docs"
    else
        fail UR-70 "gate subvol=@" "dummy=$(dummy_version) marker=$(marker_value)"
    fi
    # Rimetti il default su @ per non lasciare copie orfane come default.
    local at_id; at_id="$(btrfs subvolume list / 2>/dev/null | awk '$NF=="@"{print $2}')"
    if [ -n "$at_id" ]; then
        run btrfs subvolume set-default "$at_id" / \
            && info "default subvolume rimesso su @ (id $at_id); la copia di snapper rollback resta in @snapshots: eliminala con snapper delete se vuoi"
    fi
    state_set GATE_PENDING 0
    info "per il rollback vero ora: sudo bash $0 rollback && sudo reboot && sudo bash $0 verify"
}

# --------------------------------------------------------------------- main
mkdir -p "$TEST_DIR" 2>/dev/null || true
case "$PHASE" in
    --selftest|selftest) selftest; exit $? ;;
    preflight) phase_preflight ;;
    setup)     phase_setup ;;
    update)    phase_update ;;
    rollback)  phase_rollback ;;
    verify)    phase_verify ;;
    cleanup)   phase_cleanup ;;
    gate-snapper) phase_gate ;;
    gate-verify)  phase_gate_verify ;;
    run-all)
        phase_preflight; phase_setup; phase_update; phase_rollback ;;
    ""|-h|--help)
        sed -n '2,40p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "fase sconosciuta: $PHASE (preflight|setup|update|rollback|verify|cleanup|gate-snapper|gate-verify|run-all|--selftest)" >&2; exit 2 ;;
esac
summary
[ "$FAIL" -eq 0 ]
