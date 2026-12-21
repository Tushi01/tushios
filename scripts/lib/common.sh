# shellcheck shell=bash
# common.sh — funzioni condivise degli script TushiOS.
#
# Questo file va "sourciato" dagli altri script, non eseguito:
#   source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"
# Se eseguito direttamente stampa solo un breve aiuto.
#
# Convenzioni di progetto (vedi scripts/README.md):
#   <repo>/iso/        profilo archiso
#   <repo>/packages/   PKGBUILD dei pacchetti TushiOS (una dir per pacchetto)
#   <repo>/repo/       repository pacman locale [tushios]
#   <repo>/out/        ISO prodotte e artefatti di rilascio
#   <repo>/workdir/    directory di lavoro di mkarchiso (solo su Arch nativa)
#   <repo>/.vm/        disco e variabili UEFI della VM di test
#   <repo>/.build-env/archroot/
#                      rootfs Arch (chroot) usato su host non-Arch (es. Ubuntu)
#                      quando mkarchiso/makepkg non sono disponibili sull'host.
#
# Layout DENTRO il chroot (identico a .build-env/enter-chroot.sh e
# .build-env/build-iso.sh, che sono di un altro workstream: qui ci
# allineiamo, non li modifichiamo):
#   /mnt/tushios/{iso,packages,repo,scripts,docs,out}  bind dal repo host
#       (.build-env NON è bindata: contiene il chroot stesso, ricorsione)
#   /repo                 bind di <repo>/repo: è il Server=file:///repo
#                         dichiarato in iso/pacman.conf per il repo [tushios]
#   /root/work            workdir mkarchiso (fuori dal repo: niente file di
#                         root nel working tree, niente ricorsione)
#   /mnt/tushios/out      output ISO (bindato, visibile sull'host in out/)

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    cat <<'EOF'
common.sh — libreria condivisa degli script TushiOS (non eseguibile da sola).

Uso negli script:
  source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

Fornisce: log, warn, err, die, check_cmd, have_cmd, rilevamento della root
del repository (REPO_ROOT), wrapper nice/ionice (set_nice_prefix),
controlli RAM/disco, ricerca dell'ISO più recente e rilancio in chroot
(.build-env/archroot) per host senza strumenti Arch: dentro il chroot il
repo è in /mnt/tushios, il repository pacman locale anche in /repo
(Server=file:///repo di iso/pacman.conf), workdir mkarchiso /root/work.
Vedi scripts/README.md per il flusso completo.
EOF
    exit 0
fi

# --- Root del repository ---------------------------------------------------
# scripts/lib/common.sh -> la root è due livelli sopra lib/.
_TUSHIOS_LIB_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCRIPTS_DIR="$(dirname -- "$_TUSHIOS_LIB_DIR")"
# TUSHIOS_REPO_ROOT permette di forzare la root (test, layout particolari).
REPO_ROOT="${TUSHIOS_REPO_ROOT:-$(dirname -- "$SCRIPTS_DIR")}"
export SCRIPTS_DIR REPO_ROOT

# Path convenzionale del chroot Arch su host non-Arch (sovrascrivibile).
ARCHROOT="${TUSHIOS_ARCHROOT:-$REPO_ROOT/.build-env/archroot}"
export ARCHROOT

# Vero se stiamo già girando dentro il chroot di build (rilancio nostro,
# oppure sessione .build-env/enter-chroot.sh dove la root è /mnt/tushios).
in_chroot_layout() {
    [[ "${TUSHIOS_IN_CHROOT:-0}" == "1" || "$REPO_ROOT" == "/mnt/tushios" ]]
}

# --- Log -------------------------------------------------------------------
# Colori solo se stderr è un terminale.
if [[ -t 2 ]]; then
    _C_INFO=$'\033[1;34m'; _C_OK=$'\033[1;32m'
    _C_WARN=$'\033[1;33m'; _C_ERR=$'\033[1;31m'; _C_OFF=$'\033[0m'
else
    _C_INFO=''; _C_OK=''; _C_WARN=''; _C_ERR=''; _C_OFF=''
fi

log()  { printf '%s==>%s %s\n' "$_C_INFO" "$_C_OFF" "$*" >&2; }
ok()   { printf '%s[ok]%s %s\n' "$_C_OK" "$_C_OFF" "$*" >&2; }
warn() { printf '%s[avviso]%s %s\n' "$_C_WARN" "$_C_OFF" "$*" >&2; }
err()  { printf '%s[errore]%s %s\n' "$_C_ERR" "$_C_OFF" "$*" >&2; }

# die MESSAGGIO [CODICE_USCITA]
die() {
    local msg="$1" code="${2:-1}"
    err "$msg"
    exit "$code"
}

# --- Comandi ---------------------------------------------------------------
have_cmd() { command -v "$1" >/dev/null 2>&1; }

# check_cmd COMANDO [SUGGERIMENTO] — termina con errore chiaro se manca.
check_cmd() {
    local cmd="$1" hint="${2:-}"
    if ! have_cmd "$cmd"; then
        if [[ -n "$hint" ]]; then
            die "comando '$cmd' non trovato. $hint"
        else
            die "comando '$cmd' non trovato: installalo e riprova."
        fi
    fi
}

# --- Wrapper nice/ionice ---------------------------------------------------
# set_nice_prefix 1  -> imposta l'array globale NICE_PREFIX (nice -n 19,
#                       più ionice -c3 se disponibile)
# set_nice_prefix 0  -> NICE_PREFIX vuoto
# Uso:  "${NICE_PREFIX[@]}" comando argomenti...
declare -a NICE_PREFIX=()
set_nice_prefix() {
    NICE_PREFIX=()
    if [[ "${1:-0}" == "1" ]]; then
        if have_cmd nice; then
            NICE_PREFIX+=(nice -n 19)
        else
            warn "'nice' non disponibile: procedo a priorità normale."
        fi
        if have_cmd ionice; then
            NICE_PREFIX+=(ionice -c 3)
        fi
    fi
}

# --- Risorse di sistema ----------------------------------------------------
# RAM disponibile in MiB (MemAvailable di /proc/meminfo); 0 se sconosciuta.
mem_available_mb() {
    local kb
    kb="$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null || true)"
    if [[ "$kb" =~ ^[0-9]+$ ]]; then
        echo $(( kb / 1024 ))
    else
        echo 0
    fi
}

# Spazio libero in GiB sul filesystem che contiene PATH (o il suo genitore
# esistente più vicino); 0 se sconosciuto.
disk_free_gb() {
    local path="$1"
    while [[ ! -e "$path" && "$path" != "/" ]]; do
        path="$(dirname -- "$path")"
    done
    local kb
    kb="$(df -Pk "$path" 2>/dev/null | awk 'NR==2 {print $4}' || true)"
    if [[ "$kb" =~ ^[0-9]+$ ]]; then
        echo $(( kb / 1024 / 1024 ))
    else
        echo 0
    fi
}

# --- ISO -------------------------------------------------------------------
# latest_iso DIR — stampa il path dell'ISO più recente in DIR, o niente.
latest_iso() {
    local dir="$1" f newest=""
    [[ -d "$dir" ]] || return 0
    shopt -s nullglob
    local -a isos=("$dir"/*.iso)
    shopt -u nullglob
    for f in "${isos[@]}"; do
        if [[ -z "$newest" || "$f" -nt "$newest" ]]; then
            newest="$f"
        fi
    done
    [[ -n "$newest" ]] && printf '%s\n' "$newest"
    return 0
}

# --- Percorsi --------------------------------------------------------------
# is_inside_repo PATH — vero se PATH (anche non esistente) è dentro REPO_ROOT.
# Risolve symlink e ../ con realpath -m quando disponibile (coreutils, sia
# su Ubuntu sia su Arch): un symlink che punta dentro il repo conta come
# "dentro" (rilevante per gen-gpg-key.sh: la chiave privata non deve
# finire nel repo nemmeno tramite symlink).
is_inside_repo() {
    local path="$1" abs root
    case "$path" in
        /*) abs="$path" ;;
        *)  abs="$PWD/$path" ;;
    esac
    if have_cmd realpath; then
        abs="$(realpath -m -- "$abs" 2>/dev/null || printf '%s' "$abs")"
        root="$(realpath -m -- "$REPO_ROOT" 2>/dev/null || printf '%s' "$REPO_ROOT")"
    else
        root="$REPO_ROOT"
        abs="$(printf '%s' "$abs" | sed -e ':a' -e 's|/[^/]*/\.\./|/|;ta' -e 's|/\./|/|g')"
    fi
    [[ "$abs" == "$root" || "$abs" == "$root"/* ]]
}

# pkgname_of DIR — pkgname dichiarato nel PKGBUILD in DIR (senza
# eseguirlo: grep della prima assegnazione), fallback nome della dir.
pkgname_of() {
    local dir="$1" name=""
    name="$(sed -n 's/^pkgname=//p' "$dir/PKGBUILD" 2>/dev/null | head -n 1 \
        | tr -d "'\"()" | awk '{print $1}')"
    if [[ -n "$name" ]]; then
        printf '%s\n' "$name"
    else
        basename -- "$dir"
    fi
}

# --- Chroot .build-env/archroot --------------------------------------------
# Vero se esiste un rootfs Arch con mkarchiso / makepkg dentro.
chroot_has_mkarchiso() {
    [[ -x "$ARCHROOT/usr/bin/mkarchiso" || -x "$ARCHROOT/bin/mkarchiso" ]]
}
chroot_has_makepkg() {
    [[ -x "$ARCHROOT/usr/bin/makepkg" && -x "$ARCHROOT/usr/bin/repo-add" ]]
}

# chroot_path_for PATH_HOST — traduce un path host dentro il repo nel
# path equivalente dentro il chroot (/mnt/tushios/<relativo>). Ritorna
# non-zero se PATH è fuori dal repo (nel chroot non sarebbe visibile:
# sono bindate solo le sottocartelle iso/packages/repo/scripts/docs/out).
chroot_path_for() {
    local p="$1"
    case "$p" in
        "$REPO_ROOT")    printf '/mnt/tushios\n' ;;
        "$REPO_ROOT"/*)  printf '/mnt/tushios/%s\n' "${p#"$REPO_ROOT"/}" ;;
        *) return 1 ;;
    esac
}

# Piano di mount del rilancio in chroot, per i --dry-run degli script.
describe_chroot_plan() {
    local script_rel="$1"; shift
    log "[dry-run] rilancerei in chroot: $ARCHROOT (serve root o sudo)"
    log "[dry-run]   lock: $(dirname -- "$ARCHROOT")/.chroot.lock (condiviso con .build-env/enter-chroot.sh)"
    log "[dry-run]   bind: $REPO_ROOT/{iso,packages,repo,scripts,docs,out} -> /mnt/tushios/"
    log "[dry-run]   bind: $REPO_ROOT/repo -> /repo  (Server=file:///repo di iso/pacman.conf)"
    log "[dry-run]   mount: proc, sys, dev, dev/pts, dev/shm, run; resolv.conf copiato"
    log "[dry-run]   exec: cd /mnt/tushios && ./scripts/$script_rel $*"
}

# Stato globale per la trap di cleanup: le variabili locali di
# reexec_in_chroot possono non essere più in scope quando la trap scatta
# (uscita via die), quindi mount/sudo vivono in array globali.
declare -a _TUSHIOS_MOUNTED=()
declare -a _TUSHIOS_SUDO=()

_tushios_umount_all() {
    local i m
    # Smonta in ordine inverso rispetto al montaggio; -R poi -l (lazy)
    # come rete di sicurezza, come .build-env/enter-chroot.sh.
    for (( i=${#_TUSHIOS_MOUNTED[@]}-1; i>=0; i-- )); do
        m="${_TUSHIOS_MOUNTED[i]}"
        if mountpoint -q "$m" 2>/dev/null; then
            "${_TUSHIOS_SUDO[@]}" umount "$m" 2>/dev/null \
                || "${_TUSHIOS_SUDO[@]}" umount -R "$m" 2>/dev/null \
                || "${_TUSHIOS_SUDO[@]}" umount -l "$m" 2>/dev/null \
                || warn "impossibile smontare $m: fallo a mano (sudo umount -R '$m')."
        fi
    done
    _TUSHIOS_MOUNTED=()
}

_tushios_chroot_cleanup() {
    local rc=$? p
    trap - EXIT INT TERM
    # Uccidi i processi residui radicati nel chroot (es. gpg-agent):
    # tengono /dev occupato e fanno fallire lo smontaggio. Il lock
    # garantisce una sola sessione, quindi sono tutti nostri.
    # (Stesso fix di .build-env/enter-chroot.sh.)
    if [[ -n "${ARCHROOT:-}" ]]; then
        for p in /proc/[0-9]*; do
            if [[ "$(readlink "$p/root" 2>/dev/null)" == "$ARCHROOT" ]]; then
                "${_TUSHIOS_SUDO[@]}" kill "${p#/proc/}" 2>/dev/null || true
            fi
        done
        sleep 0.3
    fi
    _tushios_umount_all
    exit "$rc"
}

# _tushios_mount DESCRIZIONE [args di mount...] TARGET
# Esegue il mount, lo rende rprivate e lo registra per lo smontaggio.
# Ritorna non-zero se il mount fallisce (decide il chiamante se è fatale).
_tushios_mount() {
    local desc="$1"; shift
    local target="${@: -1}"
    if ! "${_TUSHIOS_SUDO[@]}" mount "$@"; then
        warn "mount fallito ($desc): mount $*"
        return 1
    fi
    # Non propagare i mount all'host né ad altri namespace.
    "${_TUSHIOS_SUDO[@]}" mount --make-rprivate "$target" 2>/dev/null || true
    _TUSHIOS_MOUNTED+=("$target")
}

# reexec_in_chroot SCRIPT_RELATIVO [ARG...]
# Rilancia uno script del repo dentro il chroot Arch (.build-env/archroot)
# con lo stesso layout di .build-env/enter-chroot.sh (repo in
# /mnt/tushios, sottocartelle bindate, mai .build-env stessa) più il bind
# repo/ -> /repo richiesto da iso/pacman.conf (Server=file:///repo).
# Gli ARG vanno già tradotti nei path del chroot dal chiamante.
# Richiede root o sudo. Non ritorna: esce col codice dello script interno.
# TUSHIOS_IN_CHROOT=1 impedisce rilanci infiniti.
reexec_in_chroot() {
    local script_rel="$1"; shift
    [[ -d "$ARCHROOT" ]] || die "chroot di build non trovato: $ARCHROOT (preparalo con .build-env/setup-archiso.sh; vedi scripts/README.md)."
    [[ -x "$ARCHROOT/usr/bin/pacman" ]] || die "chroot non pronto: $ARCHROOT/usr/bin/pacman manca. Prima: .build-env/setup-archiso.sh"

    _TUSHIOS_SUDO=()
    if (( EUID != 0 )); then
        have_cmd sudo || die "servono privilegi di root per mount+chroot e 'sudo' non è disponibile."
        _TUSHIOS_SUDO=(sudo)
    fi

    # Una sola sessione chroot alla volta: stesso lock di enter-chroot.sh,
    # così build.sh/repo.sh e build-iso.sh non si incrociano i mount.
    local lock_file
    lock_file="$(dirname -- "$ARCHROOT")/.chroot.lock"
    exec 9>"$lock_file" || die "impossibile aprire il lock chroot: $lock_file"
    if have_cmd flock && ! flock -n 9; then
        die "un'altra sessione chroot è già attiva (lock: $lock_file). Aspetta che finisca (build ISO in corso?)."
    fi
    if mountpoint -q "$ARCHROOT/proc" 2>/dev/null; then
        die "$ARCHROOT/proc è già montato: sessione chroot precedente non ripulita? Smonta a mano (sudo umount -R '$ARCHROOT/proc' ecc.) o vedi docs/BUILD-ENV.md."
    fi

    log "Strumenti Arch assenti sull'host: rilancio dentro il chroot ($ARCHROOT)."
    log "Layout chroot: repo in /mnt/tushios, repository locale anche in /repo (file:///repo), workdir /root/work."

    _TUSHIOS_MOUNTED=()
    trap _tushios_chroot_cleanup EXIT INT TERM

    "${_TUSHIOS_SUDO[@]}" mkdir -p "$ARCHROOT"/{proc,sys,dev,run,mnt/tushios,repo}

    # DNS: il chroot condivide la rete dell'host, copia il resolv.conf corrente.
    if [[ -r /etc/resolv.conf ]]; then
        "${_TUSHIOS_SUDO[@]}" cp -L /etc/resolv.conf "$ARCHROOT/etc/resolv.conf" 2>/dev/null \
            || warn "copia di /etc/resolv.conf nel chroot fallita: la rete potrebbe non funzionare."
    fi

    # Filesystem virtuali (come enter-chroot.sh): proc/sys/dev sono
    # indispensabili a pacman/mkarchiso, gli altri sono best-effort.
    _tushios_mount "proc" -t proc proc "$ARCHROOT/proc" \
        || die "mount di proc nel chroot fallito."
    # Schema di .build-env/enter-chroot.sh (fix B5, docs/BUILD-ENV.md):
    # niente --rbind di /sys e /dev (submount host, smontaggio rotto;
    # bind semplice di /dev e mknod vietati su questo host). /sys bind
    # non ricorsivo, /dev tmpfs con bind dei singoli device.
    _tushios_mount "sys" --bind /sys "$ARCHROOT/sys" \
        || die "mount di /sys nel chroot fallito."
    _tushios_mount "dev" -t tmpfs -o mode=755,nosuid,noexec tmpfs "$ARCHROOT/dev" \
        || die "mount tmpfs di /dev nel chroot fallito."
    local devnode
    for devnode in null zero full random urandom tty; do
        if [[ -e "/dev/$devnode" ]]; then
            "${_TUSHIOS_SUDO[@]}" touch "$ARCHROOT/dev/$devnode"
            _tushios_mount "dev/$devnode" --bind "/dev/$devnode" "$ARCHROOT/dev/$devnode" \
                || warn "bind di /dev/$devnode fallito."
        fi
    done
    "${_TUSHIOS_SUDO[@]}" mkdir -p "$ARCHROOT/dev/pts" "$ARCHROOT/dev/shm"
    _tushios_mount "dev/pts" -t devpts -o gid=5,mode=620 devpts "$ARCHROOT/dev/pts" \
        || warn "mount di dev/pts fallito: alcuni strumenti potrebbero lamentarsi."
    _tushios_mount "dev/shm" -t tmpfs -o mode=1777,nosuid,nodev tmpfs "$ARCHROOT/dev/shm" \
        || warn "mount di dev/shm fallito."
    "${_TUSHIOS_SUDO[@]}" ln -sf pts/ptmx "$ARCHROOT/dev/ptmx"
    "${_TUSHIOS_SUDO[@]}" ln -sf tty "$ARCHROOT/dev/console"
    "${_TUSHIOS_SUDO[@]}" ln -sf /proc/self/fd "$ARCHROOT/dev/fd"
    "${_TUSHIOS_SUDO[@]}" ln -sf /proc/self/fd/0 "$ARCHROOT/dev/stdin"
    "${_TUSHIOS_SUDO[@]}" ln -sf /proc/self/fd/1 "$ARCHROOT/dev/stdout"
    "${_TUSHIOS_SUDO[@]}" ln -sf /proc/self/fd/2 "$ARCHROOT/dev/stderr"
    _tushios_mount "run" -t tmpfs tmpfs "$ARCHROOT/run" -o mode=755,nosuid,nodev \
        || warn "mount di /run fallito: mkarchiso potrebbe non funzionare."

    # Bind selettivo delle cartelle di lavoro (mai .build-env: ricorsione).
    local d
    for d in iso packages repo scripts docs out; do
        if [[ "$d" == "out" || "$d" == "repo" ]]; then
            mkdir -p "$REPO_ROOT/$d" 2>/dev/null \
                || "${_TUSHIOS_SUDO[@]}" mkdir -p "$REPO_ROOT/$d"
        fi
        if [[ -d "$REPO_ROOT/$d" ]]; then
            "${_TUSHIOS_SUDO[@]}" mkdir -p "$ARCHROOT/mnt/tushios/$d"
            _tushios_mount "bind $d" --bind "$REPO_ROOT/$d" "$ARCHROOT/mnt/tushios/$d" \
                || die "bind-mount di $REPO_ROOT/$d in /mnt/tushios/$d fallito."
        fi
    done

    # Il repo pacman locale [tushios] deve essere raggiungibile dove
    # iso/pacman.conf lo dichiara: Server = file:///repo.
    _tushios_mount "bind repo su /repo" --bind "$REPO_ROOT/repo" "$ARCHROOT/repo" \
        || die "bind-mount di $REPO_ROOT/repo su /repo fallito: mkarchiso non troverebbe il repo [tushios] (file:///repo)."

    # Quoting sicuro degli argomenti (già tradotti nei path del chroot).
    local quoted_args="" a
    for a in "$@"; do
        printf -v quoted_args '%s %q' "$quoted_args" "$a"
    done

    # TUSHIOS_GPG_KEY è solo un identificativo di chiave (non un segreto):
    # la chiave privata resta fuori dal chroot, quindi --sign dentro il
    # chroot viene rifiutato da repo.sh con un messaggio chiaro.
    local -a env_cmd=(/usr/bin/env
        "TUSHIOS_IN_CHROOT=1" "HOME=/root"
        "TERM=${TERM:-xterm-256color}" "LANG=${LANG:-C.UTF-8}"
        "PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/sbin:/sbin:/bin")
    if [[ -n "${TUSHIOS_GPG_KEY:-}" ]]; then
        env_cmd+=("TUSHIOS_GPG_KEY=$TUSHIOS_GPG_KEY")
    fi
    if [[ -n "${TUSHIOS_BUILD_USER:-}" ]]; then
        env_cmd+=("TUSHIOS_BUILD_USER=$TUSHIOS_BUILD_USER")
    fi
    # Identita' di build calcolata sull'host (nel chroot .git non e'
    # bindato): senza passarla, la ISO del chroot tornerebbe al nome
    # con sola data e colliderebbe con le altre build del giorno.
    if [[ -n "${TUSHIOS_BUILD_ID:-}" ]]; then
        env_cmd+=("TUSHIOS_BUILD_ID=$TUSHIOS_BUILD_ID")
    fi
    if [[ -n "${TUSHIOS_BUILD_COMMIT:-}" ]]; then
        env_cmd+=("TUSHIOS_BUILD_COMMIT=$TUSHIOS_BUILD_COMMIT")
    fi

    local rc=0
    "${_TUSHIOS_SUDO[@]}" chroot "$ARCHROOT" "${env_cmd[@]}" \
        /bin/bash -lc "cd /mnt/tushios && exec ./scripts/$script_rel$quoted_args" || rc=$?

    # La trap EXIT smonta tutto e preserva il codice di uscita.
    exit "$rc"
}
