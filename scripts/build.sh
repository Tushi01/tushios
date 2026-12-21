#!/usr/bin/env bash
# build.sh — costruisce la ISO TushiOS con mkarchiso.
#
# Ambienti supportati:
#   - Arch nativa: mkarchiso dell'host, workdir <repo>/workdir, out <repo>/out.
#   - Host senza mkarchiso (es. Ubuntu): si rilancia nel chroot Arch
#     .build-env/archroot con lo stesso layout di .build-env/build-iso.sh:
#     profilo /mnt/tushios/iso, output /mnt/tushios/out, workdir /root/work
#     (fuori dal repo bindato: niente file di root nel working tree).
#     Il repo locale [tushios] è bindato sia in /mnt/tushios/repo sia in
#     /repo, così il Server=file://... di iso/pacman.conf è raggiungibile
#     in entrambe le varianti (vedi lib/common.sh).
#
# Prima di mkarchiso verifica il repo locale: se packages.x86_64 chiede
# pacchetti locali (calamares, tushios-*) ma repo/tushios.db.tar.gz o i
# *.pkg.tar.* mancano, li costruisce con scripts/repo.sh (calamares per
# primo) oppure si ferma con un errore chiaro — mai un mkarchiso destinato
# a fallire a metà sync. Vedi scripts/README.md.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

usage() {
    cat <<EOF
Uso: scripts/build.sh [opzioni]

Costruisce la ISO TushiOS dal profilo archiso in iso/ tramite:
  mkarchiso -v -w <workdir> -o <out> iso/
Prima verifica (e se serve costruisce, con scripts/repo.sh) i pacchetti
locali del repo [tushios] richiesti da iso/packages.x86_64.

Opzioni:
  --clean           Cancella la workdir prima della build (build pulita).
  --out DIR         Directory di output della ISO (default: out/;
                    nel chroot: /mnt/tushios/out).
  --workdir DIR     Directory di lavoro di mkarchiso (default: workdir/;
                    nel chroot: /root/work, fuori dal repo bindato).
  --profile DIR     Profilo archiso da usare (default: iso/).
  --low-priority    Build a bassa priorità (nice -n 19, ionice idle se
                    disponibile): utile se la macchina sta facendo altro.
  --skip-repo-build Non costruire i pacchetti locali mancanti: se il repo
                    [tushios] è incompleto, errore immediato e chiaro.
  --no-chroot       Non rilanciarsi nel chroot .build-env/archroot anche
                    se mkarchiso manca sull'host (errore immediato).
  --build-id ID     Identita' univoca di build (default:
                    YYYY.MM.DD-HHMMSS-<commit git breve>[-dirty]).
                    Diventa iso_version: la ISO si chiama
                    tushios-<ID>-x86_64.iso e accanto nasce
                    <iso>.manifest.txt (commit/byte/SHA256).
                    Anche via variabile TUSHIOS_BUILD_ID.
  --dry-run         Mostra cosa verrebbe eseguito (repo locale, eventuale
                    rilancio in chroot con mount, mkarchiso), senza
                    costruire nulla.
  -h, --help        Mostra questo aiuto.

Note:
  - mkarchiso richiede root: se non sei root viene usato sudo (nel chroot
    si è già root).
  - Su host senza mkarchiso serve il chroot .build-env/archroot con
    archiso installato (.build-env/setup-archiso.sh).
  - A fine build vengono elencate le ISO in out/ con il loro SHA256.
    Per checksum/firma/note di rilascio usa scripts/release.sh.
EOF
}

CLEAN=0
LOW_PRIORITY=0
NO_CHROOT=0
DRY_RUN=0
SKIP_REPO_BUILD=0
OUT_DIR="$REPO_ROOT/out"
PROFILE_DIR="$REPO_ROOT/iso"
if in_chroot_layout; then
    WORK_DIR="/root/work"
else
    WORK_DIR="$REPO_ROOT/workdir"
fi
WORK_DIR_SET=0

while (( $# > 0 )); do
    case "$1" in
        --clean)          CLEAN=1; shift ;;
        --low-priority)   LOW_PRIORITY=1; shift ;;
        --no-chroot)      NO_CHROOT=1; shift ;;
        --dry-run)        DRY_RUN=1; shift ;;
        --skip-repo-build) SKIP_REPO_BUILD=1; shift ;;
        --build-id) [[ $# -ge 2 ]] || die "--build-id richiede un valore." 2
                    TUSHIOS_BUILD_ID="$2"; shift 2 ;;
        --out)            [[ $# -ge 2 ]] || die "--out richiede una directory." 2
                          OUT_DIR="$2"; shift 2 ;;
        --workdir)        [[ $# -ge 2 ]] || die "--workdir richiede una directory." 2
                          WORK_DIR="$2"; WORK_DIR_SET=1; shift 2 ;;
        --profile)        [[ $# -ge 2 ]] || die "--profile richiede una directory." 2
                          PROFILE_DIR="$2"; shift 2 ;;
        -h|--help)        usage; exit 0 ;;
        *)                err "opzione sconosciuta: $1"; usage >&2; exit 2 ;;
    esac
done

# --- Identita' univoca di build ---------------------------------------------
# Due ISO dello stesso giorno non devono mai avere lo stesso nome
# (successo ISO5..ISO12: tushios-2026.12.20-x86_64.iso con SHA diversi
# e .bak a mano). Il build-id finisce in iso_version via profiledef.sh
# e nel manifest accanto alla ISO. Calcolato qui, sull'host: nel
# chroot .git non e' bindato, lib/common.sh lo passa nell'env.
if [[ -z "${TUSHIOS_BUILD_ID:-}" ]]; then
    BUILD_COMMIT=""
    BUILD_DIRTY=""
    if have_cmd git && git -C "$REPO_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        BUILD_COMMIT="$(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || true)"
        [[ -n "$(git -C "$REPO_ROOT" status --porcelain 2>/dev/null)" ]] && BUILD_DIRTY="-dirty"
    fi
    TUSHIOS_BUILD_ID="$(date +%Y.%m.%d-%H%M%S)${BUILD_COMMIT:+-$BUILD_COMMIT}$BUILD_DIRTY"
    TUSHIOS_BUILD_COMMIT="${BUILD_COMMIT:-sconosciuto}"
fi
[[ "$TUSHIOS_BUILD_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] \
    || die "build-id '$TUSHIOS_BUILD_ID' non valido: solo lettere/cifre/./_/- (finisce nel nome file ISO)." 2
export TUSHIOS_BUILD_ID
export TUSHIOS_BUILD_COMMIT="${TUSHIOS_BUILD_COMMIT:-sconosciuto}"
log "Build-id: $TUSHIOS_BUILD_ID (ISO: tushios-$TUSHIOS_BUILD_ID-x86_64.iso)"

# Percorsi relativi interpretati rispetto alla root del repo.
case "$OUT_DIR" in /*) ;; *) OUT_DIR="$REPO_ROOT/$OUT_DIR" ;; esac
case "$WORK_DIR" in /*) ;; *) WORK_DIR="$REPO_ROOT/$WORK_DIR" ;; esac
case "$PROFILE_DIR" in /*) ;; *) PROFILE_DIR="$REPO_ROOT/$PROFILE_DIR" ;; esac

# --- Controllo risorse (solo avvisi: la build può comunque riuscire) -------
RAM_MB="$(mem_available_mb)"
if (( RAM_MB > 0 && RAM_MB < 4096 )); then
    warn "RAM libera bassa: ${RAM_MB} MiB disponibili (consigliati almeno 4096 MiB)."
    warn "La compressione squashfs potrebbe usare swap o fallire; chiudi altre applicazioni o usa --low-priority."
else
    log "RAM disponibile: ${RAM_MB} MiB."
fi
FREE_GB="$(disk_free_gb "$REPO_ROOT")"
if (( FREE_GB > 0 && FREE_GB < 15 )); then
    warn "Spazio disco libero basso: ${FREE_GB} GiB (consigliati almeno 15 GiB per workdir + ISO)."
fi

# --- Profilo archiso ---------------------------------------------------------
if [[ ! -f "$PROFILE_DIR/profiledef.sh" ]]; then
    if (( DRY_RUN )); then
        warn "profilo archiso non trovato: $PROFILE_DIR/profiledef.sh (in una build vera sarebbe un errore)."
    else
        die "profilo archiso non trovato: manca $PROFILE_DIR/profiledef.sh. Controlla --profile o lo stato del workstream iso/."
    fi
fi

# --- Pre-flight repo locale [tushios] ---------------------------------------
# Pacchetti locali richiesti: quelli elencati in packages.x86_64 per cui
# esiste un PKGBUILD in packages/ (calamares, tushios-branding, ...).
# Devono esistere come *.pkg.tar.* in repo/ insieme al database, altrimenti
# mkarchiso fallisce in sync del repo [tushios].
LOCAL_REPO_DIR="$REPO_ROOT/repo"
required_local_pkgs() {
    local list="$PROFILE_DIR/packages.x86_64" d name
    [[ -f "$list" ]] || return 0
    shopt -s nullglob
    local -a dirs=("$REPO_ROOT"/packages/*/)
    shopt -u nullglob
    for d in "${dirs[@]}"; do
        [[ -f "${d}PKGBUILD" ]] || continue
        name="$(pkgname_of "${d%/}")"
        if sed -e 's/#.*//' -e 's/[[:space:]]//g' "$list" | grep -qx "$name"; then
            printf '%s\n' "$name"
        fi
    done
}

# missing_local_pkgs — stampa i pacchetti locali richiesti ma assenti da
# repo/ (o "tushios.db.tar.gz" se manca il database).
missing_local_pkgs() {
    local name
    while IFS= read -r name; do
        [[ -n "$name" ]] || continue
        shopt -s nullglob
        local -a found=("$LOCAL_REPO_DIR/$name"-[0-9]*.pkg.tar.zst \
                        "$LOCAL_REPO_DIR/$name"-[0-9]*.pkg.tar.xz \
                        "$LOCAL_REPO_DIR/$name"-[0-9]*.pkg.tar.gz)
        shopt -u nullglob
        (( ${#found[@]} > 0 )) || printf '%s\n' "$name"
    done < <(required_local_pkgs)
    [[ -f "$LOCAL_REPO_DIR/tushios.db.tar.gz" ]] \
        || printf '%s\n' "tushios.db.tar.gz (database repo)"
}

mapfile -t REQUIRED_PKGS < <(required_local_pkgs)
if (( ${#REQUIRED_PKGS[@]} > 0 )); then
    log "Pacchetti locali richiesti dal profilo: ${REQUIRED_PKGS[*]}"
    mapfile -t MISSING_PKGS < <(missing_local_pkgs)
    if (( ${#MISSING_PKGS[@]} > 0 )); then
        warn "Repo locale [tushios] incompleto in $LOCAL_REPO_DIR: mancano: ${MISSING_PKGS[*]}"
        if (( DRY_RUN )); then
            if (( SKIP_REPO_BUILD )); then
                log "[dry-run] con --skip-repo-build mi fermerei qui con errore."
            else
                log "[dry-run] costruirei prima i pacchetti locali: $SCRIPT_DIR/repo.sh"
                log "[dry-run] (su host senza makepkg, repo.sh si rilancia nel chroot e builda come utente builder; calamares per primo con makepkg -s)"
            fi
        elif (( SKIP_REPO_BUILD )); then
            die "repo locale [tushios] incompleto (mancano: ${MISSING_PKGS[*]}) e --skip-repo-build attivo. Costruisci i pacchetti con scripts/repo.sh, poi riprova."
        else
            log "Costruisco i pacchetti locali con scripts/repo.sh..."
            "$SCRIPT_DIR/repo.sh" \
                || die "scripts/repo.sh fallito: repo locale [tushios] non pronto, build ISO annullata. Vedi output qui sopra."
            mapfile -t MISSING_PKGS < <(missing_local_pkgs)
            if (( ${#MISSING_PKGS[@]} > 0 )); then
                die "repo locale [tushios] ancora incompleto dopo repo.sh: mancano: ${MISSING_PKGS[*]}. Controlla packages/ e repo/."
            fi
            ok "Repo locale [tushios] pronto: $LOCAL_REPO_DIR/tushios.db.tar.gz"
        fi
    else
        ok "Repo locale [tushios] pronto: database e pacchetti presenti in $LOCAL_REPO_DIR."
    fi
fi

# --- mkarchiso: host oppure chroot -------------------------------------------
if ! have_cmd mkarchiso; then
    if in_chroot_layout; then
        if (( DRY_RUN )); then
            warn "mkarchiso assente anche nel chroot: in una build vera sarebbe un errore (installa archiso nel rootfs)."
        else
            die "mkarchiso non trovato nemmeno dentro il chroot: installa archiso nel rootfs .build-env/archroot (pacman -S archiso, o .build-env/setup-archiso.sh)."
        fi
    elif (( NO_CHROOT )); then
        if (( DRY_RUN )); then
            warn "mkarchiso assente e --no-chroot attivo: in una build vera mi fermerei qui."
        else
            die "mkarchiso non trovato e --no-chroot attivo. Su Arch: sudo pacman -S archiso. Su altri host prepara il chroot .build-env/archroot (.build-env/setup-archiso.sh)."
        fi
    else
        # Argomenti tradotti nei path del chroot (layout build-iso.sh):
        # profilo/out dentro il repo -> /mnt/tushios/...; workdir sempre
        # /root/work (fuori dal bind: niente file di root nel repo).
        CHROOT_OUT="$(chroot_path_for "$OUT_DIR")" \
            || die "--out fuori dal repo ($OUT_DIR): nel chroot non è visibile. Usa un path dentro il repo (default out/) o un host Arch."
        CHROOT_PROFILE="$(chroot_path_for "$PROFILE_DIR")" \
            || die "--profile fuori dal repo ($PROFILE_DIR): nel chroot non è visibile. Usa un path dentro il repo (default iso/) o un host Arch."
        if (( WORK_DIR_SET )) && [[ "$WORK_DIR" != "/root/work" ]]; then
            warn "Nel chroot la workdir è sempre /root/work (fuori dal repo bindato): ignoro --workdir $WORK_DIR."
        fi
        CHROOT_ARGS=(--out "$CHROOT_OUT" --workdir /root/work --profile "$CHROOT_PROFILE")
        (( CLEAN )) && CHROOT_ARGS+=(--clean)
        (( LOW_PRIORITY )) && CHROOT_ARGS+=(--low-priority)
        # Il repo locale è già stato verificato/costruito qui sopra:
        # dentro il chroot basta riverificare, senza rebuild a sorpresa.
        CHROOT_ARGS+=(--skip-repo-build)
        if (( DRY_RUN )); then
            warn "mkarchiso assente sull'host: in una build vera mi rilancerei nel chroot Arch."
            describe_chroot_plan "build.sh" "${CHROOT_ARGS[@]}"
            log "[dry-run] dentro il chroot: mkarchiso -v -w /root/work -o $CHROOT_OUT $CHROOT_PROFILE"
            log "[dry-run] nessuna build avviata."
            exit 0
        elif chroot_has_mkarchiso; then
            reexec_in_chroot "build.sh" "${CHROOT_ARGS[@]}"
        else
            die "mkarchiso non trovato sull'host e chroot non pronto in $ARCHROOT. Su Arch: sudo pacman -S archiso. Su Ubuntu/altri host prepara il chroot: .build-env/setup-archiso.sh (vedi scripts/README.md)."
        fi
    fi
elif ! have_cmd pacman; then
    warn "mkarchiso presente ma 'pacman' non trovato: la build quasi certamente fallirà."
fi

# --- Server del repo [tushios] raggiungibile da mkarchiso --------------------
# Legge il Server=file://... della sezione [tushios] in pacman.conf del
# profilo e garantisce che quel path esista nell'ambiente di build:
# nel chroot lo garantiscono i bind di lib/common.sh (/mnt/tushios/repo
# e /repo); su Arch nativa, se manca, crea un symlink con sudo.
if (( ${#REQUIRED_PKGS[@]} > 0 )) && [[ -f "$PROFILE_DIR/pacman.conf" ]]; then
    SERVER_PATH="$(awk '
        /^\[tushios\]/ { inrepo=1; next }
        /^\[/          { inrepo=0 }
        inrepo && /^[[:space:]]*Server[[:space:]]*=/ {
            sub(/^[^=]*=[[:space:]]*file:\/\//, "")
            sub(/[[:space:]]*$/, "")
            print; exit
        }' "$PROFILE_DIR/pacman.conf")"
    if [[ -z "$SERVER_PATH" ]]; then
        warn "nessun Server=file:// per [tushios] in $PROFILE_DIR/pacman.conf: mkarchiso potrebbe non trovare i pacchetti locali."
    elif [[ -f "$SERVER_PATH/tushios.db.tar.gz" ]]; then
        ok "Repo [tushios] raggiungibile da mkarchiso: file://$SERVER_PATH"
    elif (( DRY_RUN )); then
        warn "[dry-run] Server=file://$SERVER_PATH non contiene ancora tushios.db.tar.gz: in una build vera lo garantirei (bind nel chroot o symlink su Arch nativa) o mi fermerei con errore."
    elif in_chroot_layout; then
        die "Server=file://$SERVER_PATH (iso/pacman.conf) non è montato nel chroot: i bind di scripts/lib/common.sh garantiscono /mnt/tushios/repo e /repo. Allinea iso/pacman.conf a uno di questi path oppure aggiungi il bind in common.sh."
    elif [[ "$SERVER_PATH" == "/repo" || "$SERVER_PATH" == "/mnt/tushios/repo" ]]; then
        # Arch nativa: symlink di sistema verso repo/ del progetto.
        if [[ -e "$SERVER_PATH" || -L "$SERVER_PATH" ]]; then
            die "$SERVER_PATH esiste ma non contiene tushios.db.tar.gz (non punta a $LOCAL_REPO_DIR?). Controllalo a mano: ls -la $SERVER_PATH"
        fi
        log "Creo il symlink $SERVER_PATH -> $LOCAL_REPO_DIR (Server=file://$SERVER_PATH in iso/pacman.conf)..."
        SUDO_LINK=()
        (( EUID != 0 )) && SUDO_LINK=(sudo)
        "${SUDO_LINK[@]}" mkdir -p "$(dirname -- "$SERVER_PATH")" \
            && "${SUDO_LINK[@]}" ln -s "$LOCAL_REPO_DIR" "$SERVER_PATH" \
            || die "impossibile creare $SERVER_PATH -> $LOCAL_REPO_DIR. Fallo a mano: sudo mkdir -p $(dirname -- "$SERVER_PATH") && sudo ln -s $LOCAL_REPO_DIR $SERVER_PATH"
        [[ -f "$SERVER_PATH/tushios.db.tar.gz" ]] \
            || die "symlink $SERVER_PATH creato ma tushios.db.tar.gz non raggiungibile: controlla $LOCAL_REPO_DIR."
        ok "Repo [tushios] raggiungibile: file://$SERVER_PATH -> $LOCAL_REPO_DIR"
    else
        die "Server=file://$SERVER_PATH (iso/pacman.conf) non contiene tushios.db.tar.gz e non è un path che gli script possono garantire (/mnt/tushios/repo o /repo nel chroot, symlink su Arch nativa). Allinea iso/pacman.conf o crea a mano il link: sudo ln -s $LOCAL_REPO_DIR $SERVER_PATH"
    fi
fi

set_nice_prefix "$LOW_PRIORITY"

# mkarchiso richiede root.
SUDO_CMD=()
if (( EUID != 0 )); then
    if have_cmd sudo; then
        SUDO_CMD=(sudo)
    elif (( ! DRY_RUN )); then
        die "mkarchiso richiede root e 'sudo' non è disponibile: riesegui come root."
    fi
fi

# --- Pulizia workdir (con protezioni anti-disastro) --------------------------
if (( CLEAN )); then
    case "$WORK_DIR" in
        /|/root|/mnt|/mnt/tushios|/repo|"$REPO_ROOT"|"$HOME"|"$PROFILE_DIR"|"$OUT_DIR"|"$LOCAL_REPO_DIR")
            die "rifiuto di cancellare '$WORK_DIR': percorso troppo generico o critico." ;;
    esac
    case "$PROFILE_DIR" in "$WORK_DIR"/*)
        die "rifiuto di cancellare '$WORK_DIR': contiene il profilo $PROFILE_DIR." ;;
    esac
    case "$OUT_DIR" in "$WORK_DIR"/*)
        die "rifiuto di cancellare '$WORK_DIR': contiene l'output $OUT_DIR." ;;
    esac
    if (( DRY_RUN )); then
        log "[dry-run] cancellerei la workdir: $WORK_DIR"
    elif [[ -d "$WORK_DIR" ]]; then
        log "Pulizia workdir: $WORK_DIR"
        # I file creati da mkarchiso sono di root: prova senza, poi con sudo.
        rm -rf -- "$WORK_DIR" 2>/dev/null || "${SUDO_CMD[@]}" rm -rf -- "$WORK_DIR"
    fi
fi

MKARCHISO_CMD=("${NICE_PREFIX[@]}" "${SUDO_CMD[@]}" mkarchiso -v -w "$WORK_DIR" -o "$OUT_DIR" "$PROFILE_DIR")

if (( DRY_RUN )); then
    log "[dry-run] eseguirei: ${MKARCHISO_CMD[*]}"
    log "[dry-run] nessuna build avviata."
    exit 0
fi

mkdir -p "$OUT_DIR" "$WORK_DIR"
log "Avvio build ISO TushiOS (profilo: $PROFILE_DIR)"
log "Comando: ${MKARCHISO_CMD[*]}"
"${MKARCHISO_CMD[@]}"

# --- Esito: ISO prodotte + SHA256 --------------------------------------------
shopt -s nullglob
ISOS=("$OUT_DIR"/*.iso)
shopt -u nullglob
if (( ${#ISOS[@]} == 0 )); then
    die "build terminata ma nessuna ISO trovata in $OUT_DIR: controlla l'output di mkarchiso qui sopra."
fi

ok "Build completata. ISO in $OUT_DIR:"
for iso in "${ISOS[@]}"; do
    size="$(du -h -- "$iso" | awk '{print $1}')"
    printf '  %s (%s)\n' "$iso" "$size" >&2
    if have_cmd sha256sum; then
        printf '    SHA256: %s\n' "$(sha256sum -- "$iso" | awk '{print $1}')" >&2
    fi
done

# Manifest di build accanto alla ISO di QUESTA build: da SHA/nome si
# risale a commit e build-id senza leggere la prosa (P0-6). Chiavi
# semplici chiave=valore, leggibili da scripts/release-report.py.
BUILT_ISO="$OUT_DIR/tushios-$TUSHIOS_BUILD_ID-x86_64.iso"
if [[ -f "$BUILT_ISO" ]]; then
    {
        printf 'build_id=%s\n' "$TUSHIOS_BUILD_ID"
        printf 'commit=%s\n' "$TUSHIOS_BUILD_COMMIT"
        printf 'date_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        printf 'iso=%s\n' "$(basename -- "$BUILT_ISO")"
        printf 'bytes=%s\n' "$(stat -c %s -- "$BUILT_ISO")"
        if have_cmd sha256sum; then
            printf 'sha256=%s\n' "$(sha256sum -- "$BUILT_ISO" | awk '{print $1}')"
        fi
    } > "$BUILT_ISO.manifest.txt"
    ok "Manifest di build: $BUILT_ISO.manifest.txt"
else
    warn "ISO attesa $BUILT_ISO non trovata (nome diverso da mkarchiso?): manifest non scritto."
fi
log "Prossimi passi: scripts/test-vm.sh per provarla in QEMU, scripts/release.sh per checksum/firma/note."
