#!/usr/bin/env bash
# repo.sh — costruisce i pacchetti TushiOS (packages/*/) e rigenera il
# database del repository pacman locale repo/tushios.db.tar.gz.
#
# Funziona in tre ambienti:
#   - Arch nativa, utente normale: makepkg diretto.
#   - Host senza strumenti Arch (es. Ubuntu): si rilancia nel chroot
#     .build-env/archroot (repo in /mnt/tushios, vedi lib/common.sh);
#     dentro il chroot si è root, quindi makepkg gira come utente
#     non-root "builder" (creato da .build-env/setup-archiso.sh;
#     sovrascrivibile con TUSHIOS_BUILD_USER) in una copia temporanea
#     del pacchetto: il working tree non viene sporcato da src/ pkg/
#     di proprietà di builder/root.
#   - Dentro il chroot (TUSHIOS_IN_CHROOT=1): come sopra, senza rilancio.
#
# La chiave GPG di firma NON sta mai nel repository né nel chroot: si
# passa solo il suo identificativo tramite TUSHIOS_GPG_KEY e la chiave
# privata resta nel keyring personale (~/.gnupg) o offline. Perciò
# --sign è possibile solo su un host Arch con makepkg/repo-add.
# Vedi scripts/gen-gpg-key.sh e scripts/README.md.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

usage() {
    cat <<EOF
Uso: scripts/repo.sh [opzioni]

1. Costruisce con makepkg ogni pacchetto in packages/*/ (directory con
   PKGBUILD), in una copia temporanea: da utente normale su Arch, oppure
   come utente "builder" nel chroot .build-env/archroot su host Ubuntu.
2. Copia i *.pkg.tar.* risultanti in repo/, rimuovendo le versioni
   precedenti dello stesso pacchetto.
3. Rigenera da zero il database con:
     repo-add repo/tushios.db.tar.gz repo/*.pkg.tar.zst

Opzioni:
  --sign            Firma pacchetti e database (makepkg --sign +
                    repo-add --sign) con la chiave indicata da --key o
                    da TUSHIOS_GPG_KEY: fingerprint completo (40 hex),
                    mai un key-id corto, nessun default implicito.
                    Solo su host Arch: la chiave privata non entra nel
                    chroot e non deve mai stare nel repository
                    (anche GNUPGHOME dentro il repo viene rifiutato).
                    Fail-closed: chiave segreta assente, pacchetto
                    senza .sig valida (anche preesistente in repo/ con
                    --only/--no-build) o database senza .sig valida
                    fanno fallire lo script.
  --key FPR         Fingerprint completo della chiave di firma;
                    implica --sign. Se anche TUSHIOS_GPG_KEY è
                    impostata deve coincidere.
  --packages-dir D  Directory dei PKGBUILD (default: packages/).
  --repo-dir D      Directory del repository locale (default: repo/).
  --only NOME       Costruisci solo il pacchetto NOME (ripetibile o
                    separato da virgole). Gli altri pacchetti gia' in
                    repo/ restano e finiscono nel database rigenerato.
                    Utile per non ricompilare calamares a ogni giro.
  --no-build        Salta makepkg: rigenera solo il database dai
                    pacchetti già presenti in repo/.
  --dry-run         Mostra cosa verrebbe eseguito, senza modificare nulla
                    (incluso l'eventuale rilancio in chroot).
  -h, --help        Mostra questo aiuto.

Se non c'è nessun pacchetto (nessun PKGBUILD, repo/ vuota) avvisa e
termina con successo senza database. Se invece i PKGBUILD ci sono ma la
build non produce pacchetti, termina con errore: un repo [tushios]
vuoto farebbe fallire mkarchiso più tardi e in modo meno chiaro.
EOF
}

SIGN=0
SIGN_KEY_ARG=""
NO_BUILD=0
DRY_RUN=0
ONLY_PKGS=()
PACKAGES_DIR="$REPO_ROOT/packages"
REPO_DIR="$REPO_ROOT/repo"
BUILD_USER="${TUSHIOS_BUILD_USER:-builder}"

while (( $# > 0 )); do
    case "$1" in
        --sign)         SIGN=1; shift ;;
        --key)          [[ $# -ge 2 ]] || die "--key richiede un fingerprint GPG completo." 2
                        SIGN=1; SIGN_KEY_ARG="$2"; shift 2 ;;
        --no-build)     NO_BUILD=1; shift ;;
        --only)         [[ $# -ge 2 ]] || die "--only richiede un nome pacchetto." 2
                        IFS=',' read -ra _only <<< "$2"; ONLY_PKGS+=("${_only[@]}"); shift 2 ;;
        --dry-run)      DRY_RUN=1; shift ;;
        --packages-dir) [[ $# -ge 2 ]] || die "--packages-dir richiede una directory." 2
                        PACKAGES_DIR="$2"; shift 2 ;;
        --repo-dir)     [[ $# -ge 2 ]] || die "--repo-dir richiede una directory." 2
                        REPO_DIR="$2"; shift 2 ;;
        -h|--help)      usage; exit 0 ;;
        *)              err "opzione sconosciuta: $1"; usage >&2; exit 2 ;;
    esac
done

# Percorsi relativi interpretati rispetto alla root del repo.
case "$PACKAGES_DIR" in /*) ;; *) PACKAGES_DIR="$REPO_ROOT/$PACKAGES_DIR" ;; esac
case "$REPO_DIR" in /*) ;; *) REPO_DIR="$REPO_ROOT/$REPO_DIR" ;; esac

# Chiave di firma: solo da --key o TUSHIOS_GPG_KEY, nessun default.
if (( SIGN )); then
    if [[ -n "$SIGN_KEY_ARG" && -n "${TUSHIOS_GPG_KEY:-}" \
          && "${SIGN_KEY_ARG//[[:space:]]/}" != "${TUSHIOS_GPG_KEY//[[:space:]]/}" ]]; then
        die "--key e TUSHIOS_GPG_KEY indicano chiavi diverse: lascia una sola indicazione esplicita."
    fi
    TUSHIOS_GPG_KEY="${SIGN_KEY_ARG:-${TUSHIOS_GPG_KEY:-}}"
    TUSHIOS_GPG_KEY="${TUSHIOS_GPG_KEY//[[:space:]]/}"
    TUSHIOS_GPG_KEY="${TUSHIOS_GPG_KEY^^}"
    if [[ -z "$TUSHIOS_GPG_KEY" ]]; then
        die "--sign richiede --key <fingerprint> oppure TUSHIOS_GPG_KEY (fingerprint completo della chiave). Generala con scripts/gen-gpg-key.sh; la chiave privata resta fuori dal repository."
    fi
    if [[ ! "$TUSHIOS_GPG_KEY" =~ ^[0-9A-F]{40}$ ]]; then
        die "fingerprint non valido: '$TUSHIOS_GPG_KEY'. Serve il fingerprint completo (40 caratteri esadecimali), mai un key-id corto (spoofabile)."
    fi
    if [[ -n "${GNUPGHOME:-}" ]] && is_inside_repo "$GNUPGHOME"; then
        die "GNUPGHOME ($GNUPGHOME) è dentro il repository: la chiave privata non deve mai stare nel repo. Usa ~/.gnupg o una directory offline fuori dal repo."
    fi
    export TUSHIOS_GPG_KEY
    # Fail-fast: la chiave segreta deve esistere PRIMA di buildare.
    if have_cmd gpg; then
        if ! gpg --batch --list-secret-keys "$TUSHIOS_GPG_KEY" >/dev/null 2>&1; then
            if (( DRY_RUN )); then
                warn "[dry-run] chiave segreta $TUSHIOS_GPG_KEY non trovata nel keyring GPG corrente (GNUPGHOME=${GNUPGHOME:-~/.gnupg}): in una esecuzione vera --sign fallirebbe qui."
            else
                die "chiave segreta $TUSHIOS_GPG_KEY non trovata nel keyring GPG corrente (GNUPGHOME=${GNUPGHOME:-~/.gnupg}). Importa la sottochiave di firma sulla macchina di firma (docs/RELEASE-PROCESS.md §1) o correggi --key/TUSHIOS_GPG_KEY."
            fi
        fi
    elif (( ! DRY_RUN )); then
        die "--sign richiede gpg per firmare e verificare le firme: installa gnupg."
    fi
fi
if (( SIGN )) && in_chroot_layout; then
    die "--sign dentro il chroot non è possibile: la chiave privata GPG non deve entrare nel chroot. Firma su un host Arch con makepkg/repo-add, oppure builda senza firma per i test locali."
fi

# Elenco dei pacchetti da costruire (directory con PKGBUILD).
shopt -s nullglob
PKGBUILD_DIRS=()
for d in "$PACKAGES_DIR"/*/; do
    [[ -f "${d}PKGBUILD" ]] && PKGBUILD_DIRS+=("${d%/}")
done
EXISTING_PKGS=("$REPO_DIR"/*.pkg.tar.zst "$REPO_DIR"/*.pkg.tar.xz "$REPO_DIR"/*.pkg.tar.gz)
shopt -u nullglob

# Ordine di build: calamares PRIMA degli altri (tushios-calamares-config
# dipende da calamares, che non è nei repo ufficiali Arch: lo pacchettizziamo
# noi in packages/calamares/ e finisce nel repo locale [tushios]).
# Il resto in ordine alfabetico (glob già ordinata).
ORDERED_DIRS=()
for d in "${PKGBUILD_DIRS[@]}"; do
    [[ "$(basename -- "$d")" == "calamares" ]] && ORDERED_DIRS+=("$d")
done
for d in "${PKGBUILD_DIRS[@]}"; do
    [[ "$(basename -- "$d")" == "calamares" ]] || ORDERED_DIRS+=("$d")
done
PKGBUILD_DIRS=("${ORDERED_DIRS[@]}")

# --only: tieni solo i pacchetti richiesti (per nome directory/pkgname).
if (( ${#ONLY_PKGS[@]} > 0 )); then
    FILTERED_DIRS=()
    for d in "${PKGBUILD_DIRS[@]}"; do
        for want in "${ONLY_PKGS[@]}"; do
            if [[ "$(basename -- "$d")" == "$want" || "$(pkgname_of "$d")" == "$want" ]]; then
                FILTERED_DIRS+=("$d")
            fi
        done
    done
    (( ${#FILTERED_DIRS[@]} > 0 )) || die "--only: nessun pacchetto corrisponde a: ${ONLY_PKGS[*]}"
    PKGBUILD_DIRS=("${FILTERED_DIRS[@]}")
fi

# Progetto vuoto: niente da costruire e niente già pronto -> avviso, exit 0.
if (( ${#PKGBUILD_DIRS[@]} == 0 && ${#EXISTING_PKGS[@]} == 0 )); then
    warn "nessun pacchetto trovato: $PACKAGES_DIR è vuota (o senza PKGBUILD) e $REPO_DIR non contiene *.pkg.tar.*."
    warn "Repository [tushios] vuoto: nessun database generato."
    if (( ! DRY_RUN )); then
        mkdir -p "$REPO_DIR"
    fi
    exit 0
fi

# --- Strumenti Arch: host oppure chroot -------------------------------------
if ! have_cmd makepkg || ! have_cmd repo-add; then
    if in_chroot_layout; then
        die "makepkg/repo-add assenti anche dentro il chroot: installa base-devel+pacman nel rootfs .build-env/archroot (vedi .build-env/setup-archiso.sh)."
    fi
    if (( SIGN && ! DRY_RUN )); then
        die "--sign richiede makepkg e repo-add sull'host (Arch): la chiave privata non entra nel chroot. Su Arch: sudo pacman -S base-devel pacman. In alternativa builda senza firma nel chroot per i test."
    fi
    if (( SIGN && DRY_RUN )); then
        warn "[dry-run] makepkg/repo-add assenti sull'host: in una esecuzione vera --sign richiederebbe un host Arch (la chiave non entra nel chroot). Mostro comunque il piano."
    fi
    # Argomenti tradotti nei path del chroot (solo path dentro il repo:
    # fuori dal repo nel chroot non sarebbero visibili).
    CHROOT_ARGS=()
    (( NO_BUILD )) && CHROOT_ARGS+=(--no-build)
    for want in "${ONLY_PKGS[@]}"; do CHROOT_ARGS+=(--only "$want"); done
    if [[ "$PACKAGES_DIR" != "$REPO_ROOT/packages" ]]; then
        p="$(chroot_path_for "$PACKAGES_DIR")" \
            || die "--packages-dir fuori dal repo ($PACKAGES_DIR): nel chroot non è visibile. Usa un path dentro il repo o un host Arch."
        CHROOT_ARGS+=(--packages-dir "$p")
    fi
    if [[ "$REPO_DIR" != "$REPO_ROOT/repo" ]]; then
        p="$(chroot_path_for "$REPO_DIR")" \
            || die "--repo-dir fuori dal repo ($REPO_DIR): nel chroot non è visibile. Usa un path dentro il repo o un host Arch."
        CHROOT_ARGS+=(--repo-dir "$p")
    fi
    if (( DRY_RUN && ! SIGN )); then
        warn "makepkg/repo-add assenti sull'host: in una esecuzione vera mi rilancerei nel chroot."
        describe_chroot_plan "repo.sh" "${CHROOT_ARGS[@]}"
        log "[dry-run] dentro il chroot eseguirei i passi qui sotto (makepkg come utente '$BUILD_USER')."
    elif (( ! DRY_RUN )) && chroot_has_makepkg; then
        reexec_in_chroot "repo.sh" "${CHROOT_ARGS[@]}"
    elif (( DRY_RUN )); then
        : # dry-run: mostra il piano qui sotto senza strumenti Arch
    else
        die "makepkg/repo-add assenti sull'host e chroot non pronto in $ARCHROOT. Su Arch: sudo pacman -S base-devel pacman. Su Ubuntu/altri host prepara il chroot: .build-env/setup-archiso.sh (vedi scripts/README.md)."
    fi
fi

# --- 1+2. Build dei pacchetti e copia in repo/ -------------------------------
BUILD_TMP=""
cleanup_build_tmp() {
    if [[ -n "$BUILD_TMP" && -d "$BUILD_TMP" ]]; then
        rm -rf -- "$BUILD_TMP" 2>/dev/null || true
    fi
}
trap cleanup_build_tmp EXIT

if (( NO_BUILD )); then
    log "--no-build: salto makepkg, uso i pacchetti già presenti in $REPO_DIR."
elif (( ${#PKGBUILD_DIRS[@]} == 0 )); then
    log "Nessun PKGBUILD in $PACKAGES_DIR: salto makepkg."
else
    # makepkg rifiuta di girare da root: da root serve l'utente builder
    # (nel chroot lo crea setup-archiso.sh, con sudo senza password).
    BUILD_HOME=""
    if (( EUID == 0 )); then
        if ! id "$BUILD_USER" >/dev/null 2>&1; then
            if (( DRY_RUN )); then
                warn "utente di build '$BUILD_USER' assente: in una esecuzione vera servirebbe (nel chroot lo crea .build-env/setup-archiso.sh; oppure TUSHIOS_BUILD_USER=<utente>)."
            else
                die "makepkg non può girare da root e l'utente di build '$BUILD_USER' non esiste. Nel chroot lo crea .build-env/setup-archiso.sh; su Arch riesegui come utente normale o imposta TUSHIOS_BUILD_USER=<utente non-root>."
            fi
        else
            BUILD_HOME="$(getent passwd "$BUILD_USER" | cut -d: -f6)"
            [[ -n "$BUILD_HOME" ]] || BUILD_HOME="/home/$BUILD_USER"
        fi
    fi

    # Argomenti makepkg per pacchetto (decisi nel loop):
    # - pacchetti CON makedepends (calamares: cmake, extra-cmake-modules,
    #   ninja, qt6-tools, polkit-qt6...): su Arch nativa makepkg -s
    #   --noconfirm (sudo pacman installa le makedepends). Nel chroot di
    #   build su questo host -s NON funziona: sudo non puo' elevarsi
    #   (NoNewPrivs + workspace nosuid, docs/BUILD-ENV.md) e i binari Arch
    #   non hanno rete. Li' le makedepends+depends vanno PREINSTALLATE da
    #   root, offline da cache prefetched (.build-env/prefetch-packages.sh
    #   + pacman -S senza -y), poi makepkg senza -s verifica che ci siano.
    # - pacchetti SENZA makedepends (tushios-*: arch=('any'), soli
    #   file/script): makepkg --nodeps, così le dipendenze runtime
    #   (python-pyqt6, flatpak, calamares...) NON vengono installate nel
    #   chroot di build — calamares in particolare non è in nessun repo
    #   pacman del chroot finché non è nel repo locale, e -s sul suo
    #   config fallirebbe. La dipendenza runtime resta dichiarata nel
    #   pacchetto e la risolve pacman in fase di installazione ISO.

    if (( ! DRY_RUN )); then
        mkdir -p "$REPO_DIR"
        BUILD_TMP="$(mktemp -d "${TMPDIR:-/tmp}/tushios-pkgbuild.XXXXXX")"
        # La copia temporanea deve essere attraversabile da builder.
        chmod 0755 "$BUILD_TMP"
    fi

    for pkg_dir in "${PKGBUILD_DIRS[@]}"; do
        pkg_name="$(pkgname_of "$pkg_dir")"
        if grep -q '^makedepends=' "$pkg_dir/PKGBUILD"; then
            if in_chroot_layout; then
                # Niente -s nel chroot (sudo non eleva, niente rete):
                # deps preinstallate da root offline, vedi commento sopra.
                MAKEPKG_ARGS=(-f --noconfirm)
            else
                MAKEPKG_ARGS=(-f -s --noconfirm)
            fi
        else
            MAKEPKG_ARGS=(-f --noconfirm --nodeps)
        fi
        (( SIGN )) && MAKEPKG_ARGS+=(--sign)
        log "Costruisco $pkg_name (da $pkg_dir, makepkg ${MAKEPKG_ARGS[*]})..."
        if [[ -d "$pkg_dir/src" ]]; then
            warn "$pkg_name ha ancora sorgenti in src/: è la \$srcdir di makepkg e verrà svuotata alla build. Rinomina in files/ ed elenca i file in source=() con sha256 (vedi docs/AUDIT-A3.md)."
        fi
        if (( DRY_RUN )); then
            if (( EUID == 0 )); then
                log "[dry-run] copierei $pkg_dir in una dir temporanea e: runuser -u $BUILD_USER -- makepkg ${MAKEPKG_ARGS[*]}"
            else
                log "[dry-run] copierei $pkg_dir in una dir temporanea e: makepkg ${MAKEPKG_ARGS[*]}"
            fi
            log "[dry-run] copierei il *.pkg.tar.* risultante in $REPO_DIR/ (rimuovendo versioni precedenti di $pkg_name)"
            continue
        fi

        work="$BUILD_TMP/$pkg_name"
        mkdir -p "$work"
        cp -a "$pkg_dir/." "$work/"
        # Artefatti di build precedenti non devono rientrare nel pacchetto.
        # (src/ NON la cancelliamo noi: se un PKGBUILD la usa ancora come
        # sorgenti, è makepkg a svuotarla — l'avviso qui sopra lo segnala.)
        rm -rf -- "$work/pkg"
        rm -f -- "$work"/*.pkg.tar.zst "$work"/*.pkg.tar.xz "$work"/*.pkg.tar.gz \
                 "$work"/*.pkg.tar.zst.sig "$work"/*.pkg.tar.xz.sig "$work"/*.pkg.tar.gz.sig

        if (( EUID == 0 )); then
            chown -R "$BUILD_USER" "$work"
            # GPGKEY solo con --sign (mai vuoto: makepkg lo interpreterebbe
            # come chiave da usare). Qui SIGN=0 di sicuro da root/chroot,
            # ma il ramo resta corretto anche su Arch da root con builder.
            if (( SIGN )); then
                runuser -u "$BUILD_USER" -- /usr/bin/env \
                    HOME="$BUILD_HOME" GPGKEY="$TUSHIOS_GPG_KEY" ${GNUPGHOME:+GNUPGHOME="$GNUPGHOME"} \
                    MAKEFLAGS="${MAKEFLAGS:--j2}" CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-2}" \
                    PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/sbin:/sbin:/bin \
                    /bin/bash -c 'cd "$1" && shift && exec "$@"' _ "$work" \
                    nice -n 19 makepkg "${MAKEPKG_ARGS[@]}" \
                    || die "build di $pkg_name fallita (makepkg come $BUILD_USER). Vedi output qui sopra."
            else
                runuser -u "$BUILD_USER" -- /usr/bin/env \
                    HOME="$BUILD_HOME" MAKEFLAGS="${MAKEFLAGS:--j2}" CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-2}" \
                    PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/sbin:/sbin:/bin \
                    /bin/bash -c 'cd "$1" && shift && exec "$@"' _ "$work" \
                    nice -n 19 makepkg "${MAKEPKG_ARGS[@]}" \
                    || die "build di $pkg_name fallita (makepkg come $BUILD_USER). Vedi output qui sopra."
            fi
        elif (( SIGN )); then
            ( cd "$work" && GPGKEY="$TUSHIOS_GPG_KEY" makepkg "${MAKEPKG_ARGS[@]}" ) \
                || die "build di $pkg_name fallita (makepkg). Vedi output qui sopra."
        else
            ( cd "$work" && makepkg "${MAKEPKG_ARGS[@]}" ) \
                || die "build di $pkg_name fallita (makepkg). Vedi output qui sopra."
        fi

        shopt -s nullglob
        built=("$work"/*.pkg.tar.zst "$work"/*.pkg.tar.xz "$work"/*.pkg.tar.gz)
        shopt -u nullglob
        (( ${#built[@]} > 0 )) \
            || die "build di $pkg_name terminata senza produrre *.pkg.tar.* in $work."

        for pkg in "${built[@]}"; do
            base="$(basename -- "$pkg")"
            # Rimuovi versioni precedenti dello stesso pacchetto, così in
            # repo/ resta una sola versione per nome e il db rigenerato
            # non elenca file vecchi. Il pattern -[0-9] evita di colpire
            # pacchetti con prefisso comune (tushios-welcome vs -extra).
            shopt -s nullglob
            olds=("$REPO_DIR/$pkg_name"-[0-9]*.pkg.tar.zst \
                  "$REPO_DIR/$pkg_name"-[0-9]*.pkg.tar.xz \
                  "$REPO_DIR/$pkg_name"-[0-9]*.pkg.tar.gz)
            shopt -u nullglob
            for old in "${olds[@]}"; do
                if [[ "$(basename -- "$old")" != "$base" ]]; then
                    log "Rimuovo versione precedente: $(basename -- "$old")"
                    rm -f -- "$old" "$old.sig"
                fi
            done
            if (( SIGN )) && [[ ! -s "$pkg.sig" ]]; then
                die "makepkg ha buildato $base senza firma ($pkg.sig assente/vuota): --sign è fail-closed, pacchetto NON copiato in repo/."
            fi
            cp -f -- "$pkg" "$REPO_DIR/"
            [[ -f "$pkg.sig" ]] && cp -f -- "$pkg.sig" "$REPO_DIR/"
            log "Copiato in repo/: $base"
        done
    done
fi

# --- 3. Database del repository (rigenerato da zero) -------------------------
shopt -s nullglob
REPO_PKGS=("$REPO_DIR"/*.pkg.tar.zst "$REPO_DIR"/*.pkg.tar.xz "$REPO_DIR"/*.pkg.tar.gz)
shopt -u nullglob

if (( ${#REPO_PKGS[@]} == 0 )); then
    if (( DRY_RUN )); then
        log "[dry-run] repo/ è vuota ora: dopo la build rigenererei il database con repo-add."
        exit 0
    fi
    die "nessun pacchetto in $REPO_DIR: database non generato. Se hai usato --no-build, prima costruisci i pacchetti (scripts/repo.sh senza --no-build); un repo [tushios] vuoto farebbe fallire mkarchiso."
fi

if (( SIGN )); then
    # Fail-closed su TUTTI i pacchetti che finiranno nel db, inclusi
    # quelli preesistenti non rebuildati (--only/--no-build): un db
    # firmato che elenca pacchetti non firmati romperebbe (giustamente)
    # SigLevel=Required lato client, ma in modo opaco.
    MISSING_SIGS=()
    for pkg in "${REPO_PKGS[@]}"; do
        if [[ ! -s "$pkg.sig" ]]; then
            MISSING_SIGS+=("$(basename -- "$pkg")")
        elif (( ! DRY_RUN )) && ! gpg --batch --verify "$pkg.sig" "$pkg" >/dev/null 2>&1; then
            die "firma non valida per $(basename -- "$pkg") (gpg --verify fallita: pacchetto alterato o firmato con altra chiave). Database NON rigenerato."
        fi
    done
    if (( ${#MISSING_SIGS[@]} > 0 && DRY_RUN )); then
        warn "[dry-run] pacchetti attualmente senza .sig in $REPO_DIR: ${MISSING_SIGS[*]} (in una esecuzione vera vanno rebuildati firmati o rimossi, altrimenti --sign fallisce)."
    elif (( ${#MISSING_SIGS[@]} > 0 )); then
        die "--sign: pacchetti senza .sig in $REPO_DIR: ${MISSING_SIGS[*]}. Rebuildali firmati (repo.sh --sign senza --only/--no-build) o rimuovili; database NON rigenerato."
    fi
    (( DRY_RUN )) || log "Firme pacchetti verificate (${#REPO_PKGS[@]} pacchetti, chiave $TUSHIOS_GPG_KEY)."
fi

REPO_ADD_ARGS=()
if (( SIGN )); then
    REPO_ADD_ARGS+=(--sign --key "$TUSHIOS_GPG_KEY")
fi
REPO_ADD_CMD=(repo-add "${REPO_ADD_ARGS[@]}" "$REPO_DIR/tushios.db.tar.gz" "${REPO_PKGS[@]}")

if (( DRY_RUN )); then
    log "[dry-run] cancellerei $REPO_DIR/tushios.{db,files}.tar.gz* e rigenererei: ${REPO_ADD_CMD[*]}"
    if (( SIGN )); then
        log "[dry-run] verificherei tushios.db.tar.gz.sig con gpg --verify e creerei i symlink tushios.db.sig/tushios.files.sig (pacman con SigLevel=Required scarica <repo>.db.sig)."
    fi
    exit 0
fi

# repo-add sta nel pacchetto 'pacman' (non pacman-contrib).
check_cmd repo-add "Su Arch: sudo pacman -S pacman. Su altri host prepara il chroot .build-env/archroot (scripts/README.md)."
log "Rigenero il database del repository (${#REPO_PKGS[@]} pacchetti)..."
# Da zero: niente voci residue di pacchetti rimossi o versioni vecchie.
rm -f -- "$REPO_DIR"/tushios.db.tar.gz "$REPO_DIR"/tushios.db.tar.gz.sig \
         "$REPO_DIR"/tushios.files.tar.gz "$REPO_DIR"/tushios.files.tar.gz.sig \
         "$REPO_DIR"/tushios.db "$REPO_DIR"/tushios.files \
         "$REPO_DIR"/tushios.db.sig "$REPO_DIR"/tushios.files.sig
"${REPO_ADD_CMD[@]}" || die "repo-add fallito: database non rigenerato (vedi output qui sopra)."
[[ -f "$REPO_DIR/tushios.db.tar.gz" ]] \
    || die "repo-add terminato ma $REPO_DIR/tushios.db.tar.gz non esiste."
if (( SIGN )); then
    [[ -s "$REPO_DIR/tushios.db.tar.gz.sig" ]] \
        || die "repo-add --sign terminato ma $REPO_DIR/tushios.db.tar.gz.sig manca/è vuota: SigLevel=Required rifiuterebbe il database."
    gpg --batch --verify "$REPO_DIR/tushios.db.tar.gz.sig" "$REPO_DIR/tushios.db.tar.gz" >/dev/null 2>&1 \
        || die "firma del database non valida (gpg --verify su tushios.db.tar.gz.sig fallita)."
    # pacman scarica <repo>.db e <repo>.db.sig (nomi symlink creati da
    # repo-add per il db, ma NON per la firma): senza questi symlink
    # SigLevel=Required fallisce con 404 sulla firma del database.
    ln -sf tushios.db.tar.gz.sig "$REPO_DIR/tushios.db.sig"
    if [[ -s "$REPO_DIR/tushios.files.tar.gz.sig" ]]; then
        gpg --batch --verify "$REPO_DIR/tushios.files.tar.gz.sig" "$REPO_DIR/tushios.files.tar.gz" >/dev/null 2>&1 \
            || die "firma del database files non valida (gpg --verify su tushios.files.tar.gz.sig fallita)."
        ln -sf tushios.files.tar.gz.sig "$REPO_DIR/tushios.files.sig"
    fi
    ok "Database firmato e verificato: tushios.db.tar.gz.sig (+ symlink tushios.db.sig)."
fi

ok "Repository [tushios] aggiornato: $REPO_DIR/tushios.db.tar.gz"
for pkg in "${REPO_PKGS[@]}"; do
    printf '  %s\n' "$(basename -- "$pkg")" >&2
done
if (( ! SIGN )); then
    warn "Pacchetti/database NON firmati: per la ISO definitiva usa --sign su host Arch con TUSHIOS_GPG_KEY e SigLevel = Required nel pacman.conf del profilo."
fi
