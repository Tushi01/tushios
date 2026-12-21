#!/usr/bin/env bash
# release.sh — prepara gli artefatti di rilascio dell'ISO TushiOS:
# SHA256SUMS (+ <iso>.sha256), firma GPG detached di ISO e SHA256SUMS,
# chiave pubblica, note di rilascio, audit delle firme del repo pacchetti.
#
# NON pubblica nulla online, NON crea tag git, NON fa push: stampa solo
# i comandi suggeriti e la checklist. La pubblicazione è una decisione
# umana separata (vedi docs/RELEASE-PROCESS.md).
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

usage() {
    cat <<EOF
Uso: scripts/release.sh [opzioni]

Prepara, accanto all'ISO (o in --out-dir), gli artefatti di rilascio:
  SHA256SUMS                    checksum dell'ISO (sha256sum -c SHA256SUMS)
  <iso>.sha256                  stesso checksum, file singolo
  <iso>.sig                     firma GPG detached dell'ISO (se firmata)
  SHA256SUMS.sig                firma GPG detached di SHA256SUMS (se firmata)
  tushios-signing-key.asc       chiave PUBBLICA di firma (se firmata)
  RELEASE-NOTES-vMAJOR.MINOR[.PATCH].md
                  note di rilascio (template da completare; il suffisso
                  di pre-release non entra nel nome file: v0.1-alpha
                  produce RELEASE-NOTES-v0.1.md, come docs/)

Opzioni:
  --iso PATH      ISO da rilasciare (default: la più recente in out/).
  --version V     Versione del rilascio (default: v0.1-alpha).
                  Forme accettate: vMAJOR.MINOR[.PATCH] con eventuale
                  suffisso -alpha/-beta/-rc, anche numerato
                  (v0.1-alpha, v0.1-alpha.1, v0.2-beta, v1.0, v0.1.0-rc1).
  --out-dir DIR   Dove scrivere gli artefatti
                  (default: stessa directory dell'ISO).
  --repo-dir DIR  Repository pacchetti [tushios] da auditare
                  (default: <repo>/repo).
  --sign          Firma obbligatoriamente con la chiave in TUSHIOS_GPG_KEY
                  (errore se la variabile non è impostata, se la chiave
                  segreta non è nel keyring, o se il repo pacchetti ha
                  pacchetti/database senza firma .sig).
  --no-sign       Non firmare, anche se TUSHIOS_GPG_KEY è impostata.
  --allow-unsigned-repo
                  Con --sign, non bloccare se il repo pacchetti non è
                  (ancora) firmato: solo avviso. Da usare consapevolmente,
                  mai per un rilascio di produzione.
  --no-public-key Non esportare la chiave pubblica accanto agli artefatti.
  --force         Sovrascrive le note di rilascio se esistono già e
                  prosegue anche se il tag git della versione esiste.
  --dry-run       Valida gli input e stampa cosa farebbe, senza scrivere
                  né firmare nulla.
  -h, --help      Mostra questo aiuto.

Senza --sign/--no-sign: firma solo se TUSHIOS_GPG_KEY è impostata.
La chiave privata resta fuori dal repository (~/.gnupg o offline);
qui serve solo il suo fingerprint. I pacchetti si firmano prima, con
scripts/repo.sh --sign su host Arch (la chiave non entra nel chroot).
Nessuna pubblicazione automatica: tag e upload sono manuali.
EOF
}

ISO_PATH=""
VERSION="v0.1-alpha"
OUT_DIR=""
REPO_DIR="$REPO_ROOT/repo"
SIGN_MODE="auto"   # auto | yes | no
ALLOW_UNSIGNED_REPO=0
EXPORT_PUBLIC=1
FORCE=0
DRY_RUN=0

while (( $# > 0 )); do
    case "$1" in
        --sign)    SIGN_MODE="yes"; shift ;;
        --no-sign) SIGN_MODE="no"; shift ;;
        --allow-unsigned-repo) ALLOW_UNSIGNED_REPO=1; shift ;;
        --no-public-key) EXPORT_PUBLIC=0; shift ;;
        --force)   FORCE=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        --iso)     [[ $# -ge 2 ]] || die "--iso richiede un percorso." 2
                   ISO_PATH="$2"; shift 2 ;;
        --version) [[ $# -ge 2 ]] || die "--version richiede una versione (es. v0.1-alpha)." 2
                   VERSION="$2"; shift 2 ;;
        --out-dir) [[ $# -ge 2 ]] || die "--out-dir richiede una directory." 2
                   OUT_DIR="$2"; shift 2 ;;
        --repo-dir) [[ $# -ge 2 ]] || die "--repo-dir richiede una directory." 2
                   REPO_DIR="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *)         err "opzione sconosciuta: $1"; usage >&2; exit 2 ;;
    esac
done

# Versione (schema docs/RELEASE-GATES.md §8 e RELEASE-PROCESS.md §4):
# vMAJOR.MINOR con eventuale suffisso di pre-release -alpha/-beta/-rc,
# anche numerato (v0.1-alpha, v0.1-alpha.1, v0.2-beta, v1.0); la forma
# semver piena vMAJOR.MINOR.PATCH[-suffisso] resta accettata (v0.1.0-rc1).
# Niente zeri leading, niente suffissi liberi: una sola versione, uguale
# ovunque (tag, note, sito, artefatti). Il tag git suggerito è
# esattamente questa stringa.
if [[ ! "$VERSION" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*))?(-(alpha|beta|rc)((0|[1-9][0-9]*)|\.(0|[1-9][0-9]*))?)?$ ]]; then
    die "versione '$VERSION' non valida: atteso vMAJOR.MINOR[.PATCH][-alpha|-beta|-rc[N|.N]], es. v0.1-alpha, v0.1-alpha.1, v0.2-beta, v1.0 o v0.1.0-rc1." 2
fi
# Nome file delle note: senza suffisso di pre-release, come il file
# esistente docs/RELEASE-NOTES-v0.1.md (titolo v0.1-alpha). Le
# pre-release della stessa base condividono le note: v0.1-alpha.1 non
# crea un secondo file, aggiorna RELEASE-NOTES-v0.1.md.
NOTES_VERSION="${VERSION%%-*}"
NOTES_NAME="RELEASE-NOTES-$NOTES_VERSION.md"

if [[ -z "$ISO_PATH" ]]; then
    ISO_PATH="$(latest_iso "$REPO_ROOT/out")"
    [[ -n "$ISO_PATH" ]] || die "nessuna ISO trovata in $REPO_ROOT/out: costruiscila prima con scripts/build.sh oppure indica --iso PATH."
fi
[[ -f "$ISO_PATH" ]] || die "ISO non trovata: $ISO_PATH"
[[ -s "$ISO_PATH" ]] || die "ISO vuota (0 byte): $ISO_PATH"

ISO_NAME="$(basename -- "$ISO_PATH")"
case "$ISO_NAME" in
    *.iso) ;;
    *) warn "il file non ha estensione .iso: $ISO_NAME (proseguo comunque)." ;;
esac
[[ -n "$OUT_DIR" ]] || OUT_DIR="$(dirname -- "$ISO_PATH")"

check_cmd sha256sum "È parte di GNU coreutils: dovrebbe esserci su qualsiasi Linux."

# --- Decisione firma -----------------------------------------------------------
DO_SIGN=0
case "$SIGN_MODE" in
    yes)
        [[ -n "${TUSHIOS_GPG_KEY:-}" ]] \
            || die "--sign richiede TUSHIOS_GPG_KEY (fingerprint della chiave). Generala con scripts/gen-gpg-key.sh; la chiave privata resta fuori dal repository."
        DO_SIGN=1 ;;
    auto)
        if [[ -n "${TUSHIOS_GPG_KEY:-}" ]]; then
            DO_SIGN=1
        else
            warn "TUSHIOS_GPG_KEY non impostata: ISO non firmata. Per firmare: export TUSHIOS_GPG_KEY=<fingerprint> (vedi scripts/gen-gpg-key.sh)."
        fi ;;
    no)
        warn "Firma saltata (--no-sign): rilascio con solo checksum, non di produzione." ;;
esac

if (( DO_SIGN )); then
    check_cmd gpg "Su Arch: sudo pacman -S gnupg. Su Ubuntu/Debian: sudo apt install gnupg."
    # Fingerprint completo (40 hex): un key-id corto è ambiguo/spoofabile.
    if [[ ! "$TUSHIOS_GPG_KEY" =~ ^[0-9A-Fa-f]{40}$ ]]; then
        warn "TUSHIOS_GPG_KEY non sembra un fingerprint completo (40 caratteri hex): usa il fingerprint intero, non un key-id corto."
    fi
    # La chiave privata non deve stare nel repository, nemmeno via GNUPGHOME.
    if [[ -n "${GNUPGHOME:-}" ]] && is_inside_repo "$GNUPGHOME"; then
        die "GNUPGHOME ($GNUPGHOME) è dentro il repository: la chiave privata deve stare fuori dal repo (~/.gnupg o supporto offline)."
    fi
    # La chiave segreta deve essere presente ORA: meglio fallire prima di
    # scrivere artefatti a metà.
    if ! gpg --batch --list-secret-keys "$TUSHIOS_GPG_KEY" >/dev/null 2>&1; then
        die "nessuna chiave segreta per '$TUSHIOS_GPG_KEY' nel keyring (${GNUPGHOME:-~/.gnupg}). Importa la (sotto)chiave di firma o correggi TUSHIOS_GPG_KEY."
    fi
fi

# --- Audit firme repo pacchetti [tushios] --------------------------------------
# I pacchetti si firmano con scripts/repo.sh --sign (makepkg --sign +
# repo-add --sign): qui verifichiamo solo che ogni pacchetto e il database
# abbiano la loro .sig accanto. Senza firme, in produzione pacman con
# SigLevel = Required rifiuterebbe il repo: bloccare il rilascio firmato.
REPO_PKG_COUNT=0
REPO_UNSIGNED=()
REPO_DB_SIGNED=0
if [[ -d "$REPO_DIR" ]]; then
    shopt -s nullglob
    for pkg in "$REPO_DIR"/*.pkg.tar.*; do
        case "$pkg" in *.sig) continue ;; esac
        REPO_PKG_COUNT=$(( REPO_PKG_COUNT + 1 ))
        [[ -f "$pkg.sig" ]] || REPO_UNSIGNED+=("$(basename -- "$pkg")")
    done
    shopt -u nullglob
    # repo-add --sign firma tushios.db.tar.gz (symlink tushios.db -> .tar.gz).
    if [[ -f "$REPO_DIR/tushios.db.tar.gz.sig" || -f "$REPO_DIR/tushios.db.sig" ]]; then
        REPO_DB_SIGNED=1
    fi
fi

REPO_STATE="assente o vuota ($REPO_DIR)"
if (( REPO_PKG_COUNT > 0 )); then
    if (( ${#REPO_UNSIGNED[@]} == 0 && REPO_DB_SIGNED )); then
        REPO_STATE="$REPO_PKG_COUNT pacchetti firmati, database firmato"
        ok "Repo pacchetti: $REPO_STATE."
    else
        REPO_STATE="$REPO_PKG_COUNT pacchetti, ${#REPO_UNSIGNED[@]} senza .sig, database $( (( REPO_DB_SIGNED )) && echo firmato || echo NON firmato)"
        warn "Repo pacchetti non completamente firmato: $REPO_STATE."
        for p in "${REPO_UNSIGNED[@]}"; do warn "  senza firma: $p"; done
        warn "Firma prima con: export TUSHIOS_GPG_KEY=<fingerprint> && scripts/repo.sh --sign (host Arch; la chiave non entra nel chroot)."
    fi
else
    warn "Repo pacchetti $REPO_STATE: nessun pacchetto da auditare."
fi

if (( DO_SIGN && ! ALLOW_UNSIGNED_REPO )); then
    if (( REPO_PKG_COUNT == 0 || ${#REPO_UNSIGNED[@]} > 0 || ! REPO_DB_SIGNED )); then
        die "rilascio firmato bloccato: repo pacchetti non firmato ($REPO_STATE). Firma con scripts/repo.sh --sign, oppure --allow-unsigned-repo se sai cosa stai facendo (mai in produzione)."
    fi
fi

# --- Stato git (solo lettura: mai tag/push da questo script) -------------------
GIT_HEAD=""
if have_cmd git && git -C "$REPO_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    GIT_HEAD="$(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || true)"
    if [[ -n "$(git -C "$REPO_ROOT" status --porcelain 2>/dev/null)" ]]; then
        warn "working tree git sporco: il tag $VERSION dovrebbe puntare a un commit pulito e riproducibile."
    fi
    if git -C "$REPO_ROOT" rev-parse -q --verify "refs/tags/$VERSION" >/dev/null 2>&1; then
        if (( FORCE )); then
            warn "il tag git $VERSION esiste già (--force: proseguo, ma non lo ricreerò)."
        else
            die "il tag git $VERSION esiste già: versione già rilasciata? Usa un'altra --version oppure --force per rigenerare solo gli artefatti."
        fi
    fi
fi

# --- Dry-run: stampa il piano e basta ------------------------------------------
if (( DRY_RUN )); then
    log "[dry-run] ISO:        $ISO_PATH"
    log "[dry-run] Versione:   $VERSION${GIT_HEAD:+ (HEAD git: $GIT_HEAD)}"
    log "[dry-run] Output:     $OUT_DIR"
    log "[dry-run] Scriverei:  SHA256SUMS, $ISO_NAME.sha256, $NOTES_NAME"
    if (( DO_SIGN )); then
        log "[dry-run] Firmerei:   $ISO_NAME.sig e SHA256SUMS.sig con $TUSHIOS_GPG_KEY (poi verifica gpg --verify)"
        (( EXPORT_PUBLIC )) && log "[dry-run] Esporterei: tushios-signing-key.asc (chiave pubblica)"
    else
        log "[dry-run] Firma:      nessuna (checksum soltanto)"
    fi
    log "[dry-run] Repo:       $REPO_STATE"
    log "[dry-run] Nessun file scritto, nessun tag, nessuna pubblicazione."
    exit 0
fi

mkdir -p "$OUT_DIR"

# --- Checksum SHA256: SHA256SUMS + <iso>.sha256 --------------------------------
log "Calcolo SHA256 di $ISO_NAME..."
SHA256="$(sha256sum -- "$ISO_PATH" | awk '{print $1}')"
printf '  SHA256: %s\n' "$SHA256" >&2

CHECKSUM_FILE="$OUT_DIR/$ISO_NAME.sha256"
printf '%s  %s\n' "$SHA256" "$ISO_NAME" > "$CHECKSUM_FILE"
ok "Checksum scritto: $CHECKSUM_FILE"

# SHA256SUMS: aggiorna in posto (build-iso.sh lo genera con prefisso ./).
# Rimuove la riga precedente di questa ISO (con o senza ./), conserva le
# righe di eventuali altri artefatti, riordina per nome file.
SUMS_FILE="$OUT_DIR/SHA256SUMS"
SUMS_TMP="$(mktemp "$OUT_DIR/.SHA256SUMS.XXXXXX")"
trap 'rm -f "$SUMS_TMP"' EXIT
if [[ -f "$SUMS_FILE" ]]; then
    # Conserva solo righe ben formate di altri artefatti (hash 64 hex):
    # righe malformate o della stessa ISO vengono scartate/riscritte.
    awk -v name="$ISO_NAME" '
        $1 ~ /^[0-9a-fA-F]{64}$/ && NF >= 2 {
            f = $2; sub(/^\.\//, "", f)
            if (f != name) print tolower($1) "  " f
        }
    ' "$SUMS_FILE" > "$SUMS_TMP" || true
fi
printf '%s  %s\n' "$SHA256" "$ISO_NAME" >> "$SUMS_TMP"
sort -k 2 -o "$SUMS_TMP" "$SUMS_TMP"
chmod 644 "$SUMS_TMP"   # mktemp crea 600: gli artefatti devono essere leggibili
mv "$SUMS_TMP" "$SUMS_FILE"
trap - EXIT
ok "SHA256SUMS aggiornato: $SUMS_FILE"

# Auto-verifica immediata: il checksum appena scritto deve tornare.
( cd "$OUT_DIR" && sha256sum -c "$ISO_NAME.sha256" >/dev/null ) \
    || die "auto-verifica checksum fallita in $OUT_DIR: artefatti incoerenti, non rilasciare."
ok "Auto-verifica sha256sum -c superata."

# --- Firma GPG detached di ISO e SHA256SUMS ------------------------------------
SIG_FILE=""
SUMS_SIG_FILE=""
PUBLIC_KEY_FILE=""
if (( DO_SIGN )); then
    SIG_FILE="$OUT_DIR/$ISO_NAME.sig"
    SUMS_SIG_FILE="$OUT_DIR/SHA256SUMS.sig"
    log "Firmo l'ISO con la chiave $TUSHIOS_GPG_KEY (firma detached)..."
    gpg --batch --yes --detach-sign \
        --local-user "$TUSHIOS_GPG_KEY" \
        --output "$SIG_FILE" "$ISO_PATH"
    log "Firmo SHA256SUMS..."
    gpg --batch --yes --detach-sign \
        --local-user "$TUSHIOS_GPG_KEY" \
        --output "$SUMS_SIG_FILE" "$SUMS_FILE"
    # Auto-verifica: una firma che non verifica ora non verificherà mai.
    gpg --batch --verify "$SIG_FILE" "$ISO_PATH" 2>/dev/null \
        || die "auto-verifica firma ISO fallita: $SIG_FILE"
    gpg --batch --verify "$SUMS_SIG_FILE" "$SUMS_FILE" 2>/dev/null \
        || die "auto-verifica firma SHA256SUMS fallita: $SUMS_SIG_FILE"
    ok "Firme scritte e verificate: $SIG_FILE, $SUMS_SIG_FILE"

    if (( EXPORT_PUBLIC )); then
        PUBLIC_KEY_FILE="$OUT_DIR/tushios-signing-key.asc"
        gpg --batch --yes --armor --export "$TUSHIOS_GPG_KEY" > "$PUBLIC_KEY_FILE"
        [[ -s "$PUBLIC_KEY_FILE" ]] || die "export chiave pubblica vuoto: $PUBLIC_KEY_FILE"
        ok "Chiave pubblica esportata: $PUBLIC_KEY_FILE (distribuibile; la privata mai)."
    fi
fi

# --- Note di rilascio (template, mai sovrascritte senza --force) ---------------
NOTES_FILE="$OUT_DIR/$NOTES_NAME"
if [[ -f "$NOTES_FILE" && $FORCE -eq 0 ]]; then
    warn "Note di rilascio già presenti, non le sovrascrivo: $NOTES_FILE (usa --force per rigenerarle)."
else
    ISO_BYTES="$(stat -c %s -- "$ISO_PATH")"
    ISO_SIZE="$ISO_BYTES byte ($(awk -v b="$ISO_BYTES" 'BEGIN { printf "%.2f GiB", b/1073741824 }'))"
    RELEASE_DATE="$(date +%F)"
    if (( DO_SIGN )); then
        SIGN_LINES="**Firma GPG ISO:** \`$ISO_NAME.sig\`
**Firma GPG checksum:** \`SHA256SUMS.sig\`
**Chiave di firma (fingerprint):** \`$TUSHIOS_GPG_KEY\`"
        (( EXPORT_PUBLIC )) && SIGN_LINES="$SIGN_LINES
**Chiave pubblica:** \`tushios-signing-key.asc\`"
    else
        SIGN_LINES="**Firma GPG:** assente in questo rilascio (solo checksum SHA256)"
    fi
    # Stato dichiarato dal suffisso: una pre-release non si presenta
    # mai come stabile nel template.
    case "$VERSION" in
        *-alpha*) STATUS_LINE="alpha — per test, non per uso quotidiano; backup prima di installare" ;;
        *-beta*)  STATUS_LINE="beta — per test su PC secondario; backup prima di installare" ;;
        *-rc*)    STATUS_LINE="release candidate — in verifica finale" ;;
        *)        STATUS_LINE="(da completare: stabile o altro, dichiarato onestamente)" ;;
    esac
    # Struttura allineata a docs/RELEASE-NOTES-v0.1.md (stesse sezioni
    # e stessi campi in testa): il template è un punto di partenza da
    # completare con fatti veri, non un testo da pubblicare così com'è.
    cat > "$NOTES_FILE" <<EOF
# TushiOS $VERSION — Note di rilascio

> ⚠️ **TEMPLATE DA COMPLETARE — non pubblicabile così com'è.**
> Ogni \`(da completare)\` e ogni casella non spuntata è un lavoro o
> una verifica reale ancora da fare. Stato complessivo in
> \`docs/STATUS.md\`, evidenze in \`docs/TEST-REPORT.md\`, criteri di
> uscita in \`docs/TEST-PLAN.md\` §8, gate in \`docs/RELEASE-GATES.md\`.

**Versione:** $VERSION
**Stato:** $STATUS_LINE
**Data di rilascio:** $RELEASE_DATE (da confermare alla pubblicazione)
**Commit git:** ${GIT_HEAD:-sconosciuto}
**ISO:** \`$ISO_NAME\` ($ISO_SIZE)
**SHA256:** \`$SHA256\`
**Checksum:** \`SHA256SUMS\` (e \`$ISO_NAME.sha256\`)
$SIGN_LINES
**Repo pacchetti [tushios]:** $REPO_STATE

## Cos'è questa release

(da completare: cosa dimostra questa versione, per chi è, cosa non è.
Distribuzione basata su Arch Linux con desktop KDE Plasma in stile
Windows 11, installer grafico Calamares, aggiornamenti guidati con
snapshot Btrfs e rollback — dichiarare qui limiti e stato veri.)

## Novità / cosa include

- (da completare: cosa cambia rispetto al rilascio precedente e cosa
  contiene la ISO, con versioni dei pacchetti \`tushios-*\`)

## Requisiti

| Componente | Minimo | Consigliato |
|---|---|---|
| Processore | x86_64 (64 bit) | x86_64 recente |
| RAM | 4 GB | 8 GB |
| Disco | 20 GB | 60 GB SSD |
| Firmware | UEFI o BIOS legacy | UEFI |
| Live | Chiavetta USB ≥ 8 GB | USB 3 |

(da completare: onestà sui minimi — cosa è dimostrato e su che
hardware/VM, cosa è solo obiettivo di progetto.)

## Come provare e installare

Verifica prima di scrivere l'ISO su USB:

\`\`\`bash
sha256sum -c SHA256SUMS
# se presenti le firme (importa prima tushios-signing-key.asc e
# confronta il fingerprint con quello pubblicato su un canale
# indipendente dalla pagina di download):
gpg --import tushios-signing-key.asc
gpg --verify $ISO_NAME.sig $ISO_NAME
gpg --verify SHA256SUMS.sig SHA256SUMS
\`\`\`

1. (da completare: link di download e verifica hash/firma)
2. Scrivi la ISO su chiavetta USB (Ventoy, balenaEtcher, o Rufus in
   modalità DD). Nota Secure Boot: (da completare, vedi
   \`docs/SECURE-BOOT.md\`).
3. Avvia dalla chiavetta e prova Wi-Fi, audio, video prima di
   installare.
4. Per installare: «Installa TushiOS» sul desktop. **Backup prima**,
   soprattutto in dual boot con Windows.

Guida ai primi passi: \`docs/QUICKSTART.md\` ·
Domande frequenti: \`docs/FAQ.md\`

## Test effettuati

(da completare con esiti veri ed evidenze in \`docs/test-evidence/\`;
elencare anche esplicitamente il **non testato**. Vocabolario unico
PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO; report completo generato da
\`scripts/release-report.py --iso <iso>\`, che legge la matrice in
\`docs/TEST-PLAN.md\` §8.1 e la pkglist dentro la ISO.)

- [ ] Avvio live QEMU UEFI, 4 GiB RAM
- [ ] Avvio live QEMU BIOS, 4 GiB RAM
- [ ] Installazione completa (Calamares) su disco 20 GiB, riavvio e login
- [ ] Installazione su disco 60 GiB, 8 GiB RAM
- [ ] Desktop: barra centrata, menu Start, audio PipeWire, rete NetworkManager
- [ ] Firefox, LibreOffice (docx/xlsx/pptx), VLC, Discover + Flathub
- [ ] Aggiornamento con snapshot Btrfs e rollback
- [ ] PC reale (gate alpha pubblica, \`docs/RELEASE-GATES.md\` G1.5)

## Hardware provato

| Ambiente | GPU/firmware | Esito | Note |
|---|---|---|---|
| VM QEMU UEFI | (firmware/RAM/accel) | NOT TESTED | (da completare con la run vera) |
| VM QEMU BIOS | (firmware/RAM/accel) | NOT TESTED | (da completare con la run vera) |
| PC reale | (modello/GPU) | NOT TESTED | (da completare: es. ASUS X541U Intel+NVIDIA) |

## Problemi noti

- (da completare)

## Cosa non c'è (rimandato)

- (da completare)

## Aggiornamento da versioni precedenti

(da completare: percorso di aggiornamento via repo \`[tushios]\`
firmato, o dichiarazione esplicita se non applicabile/usa-e-getta.)

## Licenza e crediti

GPL-3.0-or-later (vedi \`LICENSE\`); i pacchetti inclusi restano sotto
le rispettive licenze upstream. Basata su Arch Linux e archiso,
desktop KDE Plasma, installer Calamares. Windows è un marchio dei
rispettivi proprietari; TushiOS non è affiliata a Microsoft e non
contiene risorse Microsoft.
EOF
    ok "Note di rilascio scritte: $NOTES_FILE (template: completalo prima di pubblicare)."
fi

# --- Riepilogo + checklist: nessuna pubblicazione automatica -------------------
log "Artefatti pronti in $OUT_DIR. Nessuna pubblicazione eseguita."
cat >&2 <<EOF

Checklist pubblicazione (manuale, vedi docs/RELEASE-PROCESS.md):
  [ ] Note di rilascio completate e test della matrice spuntati
  [ ] sha256sum -c SHA256SUMS e gpg --verify rieseguiti sugli artefatti finali
  [ ] Repo pacchetti firmato (scripts/repo.sh --sign) e SigLevel = Required
      in produzione (TrustAll solo nel pacman.conf di build locale)
  [ ] Upload manuale di ISO, SHA256SUMS, .sig, chiave pubblica e note
  [ ] Download di prova dal sito pubblico + verifica checksum/firma
  [ ] Tag git creato e pushato a mano:
EOF
if (( DO_SIGN )); then
    printf '        git tag -s %s -m "TushiOS %s"   # tag firmato con la stessa chiave\n' "$VERSION" "$VERSION" >&2
else
    printf '        git tag -a %s -m "TushiOS %s"\n' "$VERSION" "$VERSION" >&2
fi
printf '        git push origin %s   # solo dopo upload e verifica degli artefatti\n' "$VERSION" >&2
