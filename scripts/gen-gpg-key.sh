#!/usr/bin/env bash
# gen-gpg-key.sh — genera la chiave GPG di firma TushiOS (pacchetti + ISO).
#
# Struttura: chiave primaria Ed25519 di sola certificazione (cert) +
# sottochiave Ed25519 di firma (sign). La primaria può restare offline;
# per firmare pacchetti/ISO basta la sottochiave (makepkg, repo-add e
# gpg la scelgono da soli indicando il fingerprint della primaria).
#
# La chiave privata viene creata FUORI dal repository (~/.gnupg o la
# directory indicata con --gnupg-home) e non deve MAI essere committata.
# Questo script va eseguito a mano, una volta, dalla persona che custodisce
# la chiave di rilascio — idealmente offline (vedi
# docs/RELEASE-PROCESS.md) — non da CI e non in automatico.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

usage() {
    cat <<EOF
Uso: scripts/gen-gpg-key.sh [opzioni]

Genera la chiave GPG TushiOS: primaria Ed25519 di certificazione +
sottochiave Ed25519 di firma, nel keyring personale (fuori dal
repository). GPG chiederà una passphrase tramite pinentry: scegline una
forte e conservala separatamente dalla chiave.

Generazione consigliata OFFLINE: macchina scollegata dalla rete (o live
USB), poi backup cifrato della primaria e del certificato di revoca su
supporto scollegato. Dettagli in docs/RELEASE-PROCESS.md.

Opzioni:
  --name NOME         Nome sulla chiave (default: "TushiOS Release").
  --email EMAIL       Email sulla chiave (default: tushios@progetto,
                      placeholder: per la chiave vera usa un indirizzo
                      che controlli davvero).
  --gnupg-home DIR    Directory del keyring (default: ~/.gnupg).
                      Deve stare FUORI dal repository: in caso contrario
                      lo script si rifiuta di proseguire.
  --expire DURATA     Scadenza primaria e sottochiave (default: 2y;
                      es. 1y, 5y, 0 = mai, sconsigliato).
  --export-public F   Esporta anche la chiave PUBBLICA nel file F
                      (la pubblica si può distribuire, la privata mai).
  --yes               Salta la conferma interattiva.
  --force             Genera anche se esiste già una chiave per l'email
                      (e consente --no-passphrase fuori da /tmp).
  --no-passphrase     Chiave senza passphrase: SOLO per test usa-e-getta
                      con --gnupg-home in /tmp, mai per la chiave vera.
  --dry-run           Stampa cosa farebbe, senza generare nulla.
  -h, --help          Mostra questo aiuto.

Dopo la generazione: backup offline della chiave privata e del
certificato di revoca, poi export TUSHIOS_GPG_KEY=<fingerprint> per
scripts/repo.sh --sign e scripts/release.sh --sign.
EOF
}

KEY_NAME="TushiOS Release"
KEY_EMAIL="tushios@progetto"
GNUPG_HOME_DIR="${GNUPGHOME:-$HOME/.gnupg}"
EXPIRE="2y"
EXPORT_PUBLIC=""
ASSUME_YES=0
FORCE=0
NO_PASSPHRASE=0
DRY_RUN=0

while (( $# > 0 )); do
    case "$1" in
        --yes)           ASSUME_YES=1; shift ;;
        --force)         FORCE=1; shift ;;
        --no-passphrase) NO_PASSPHRASE=1; shift ;;
        --dry-run)       DRY_RUN=1; shift ;;
        --name)          [[ $# -ge 2 ]] || die "--name richiede un valore." 2
                         KEY_NAME="$2"; shift 2 ;;
        --email)         [[ $# -ge 2 ]] || die "--email richiede un valore." 2
                         KEY_EMAIL="$2"; shift 2 ;;
        --gnupg-home)    [[ $# -ge 2 ]] || die "--gnupg-home richiede una directory." 2
                         GNUPG_HOME_DIR="$2"; shift 2 ;;
        --expire)        [[ $# -ge 2 ]] || die "--expire richiede una durata (es. 2y)." 2
                         EXPIRE="$2"; shift 2 ;;
        --export-public) [[ $# -ge 2 ]] || die "--export-public richiede un file." 2
                         EXPORT_PUBLIC="$2"; shift 2 ;;
        -h|--help)       usage; exit 0 ;;
        *)               err "opzione sconosciuta: $1"; usage >&2; exit 2 ;;
    esac
done

check_cmd gpg "Su Arch: sudo pacman -S gnupg. Su Ubuntu/Debian: sudo apt install gnupg."

# La chiave privata non deve mai finire nel repository.
if is_inside_repo "$GNUPG_HOME_DIR"; then
    die "rifiuto: --gnupg-home '$GNUPG_HOME_DIR' è dentro il repository ($REPO_ROOT). La chiave privata deve stare fuori dal repo (default: ~/.gnupg) e con backup offline."
fi

# Una chiave senza passphrase è una chiave rubabile da chiunque legga il
# disco: consentita solo per test usa-e-getta in /tmp (o con --force
# esplicito, assumendosene la responsabilità).
if (( NO_PASSPHRASE && ! FORCE )); then
    case "$GNUPG_HOME_DIR" in
        /tmp/*|"${TMPDIR:-/tmp}"/*) ;;
        *) die "rifiuto: --no-passphrase con --gnupg-home fuori da /tmp ('$GNUPG_HOME_DIR'). Per i test usa --gnupg-home /tmp/...; per la chiave vera serve una passphrase forte." ;;
    esac
fi

if [[ "$KEY_EMAIL" == "tushios@progetto" && ! NO_PASSPHRASE ]]; then
    warn "email di default 'tushios@progetto' è un placeholder: per la chiave vera usa --email con un indirizzo che controlli (finirà nella chiave pubblica distribuita agli utenti)."
fi
if [[ "$EXPIRE" == "0" ]]; then
    warn "scadenza '0' = chiave che non scade mai: sconsigliato, una scadenza (default 2y) limita i danni in caso di compromissione e si può prorogare con la primaria offline."
fi

# Fingerprint già presenti per questa email (per rilevare la nuova chiave
# anche con --force, quando ne esistono già altre).
list_fprs() {
    gpg --homedir "$GNUPG_HOME_DIR" --batch --with-colons \
        --list-keys "$KEY_EMAIL" 2>/dev/null \
        | awk -F: '$1=="fpr" {print $10}' || true
}

EXISTING_FPRS=""
if [[ -d "$GNUPG_HOME_DIR" ]]; then
    EXISTING_FPRS="$(list_fprs)"
fi
if [[ -n "$EXISTING_FPRS" && $FORCE -eq 0 ]]; then
    die "esiste già una chiave per $KEY_EMAIL in $GNUPG_HOME_DIR (fingerprint: $(echo "$EXISTING_FPRS" | head -n 1)). Usala con: export TUSHIOS_GPG_KEY=<fingerprint> — oppure --force per generarne un'altra."
fi

if (( DRY_RUN )); then
    log "[dry-run] Genererei in $GNUPG_HOME_DIR (fuori dal repository):"
    log "[dry-run]   primaria Ed25519 cert + sottochiave Ed25519 sign"
    log "[dry-run]   identità: $KEY_NAME <$KEY_EMAIL>, scadenza: $EXPIRE"
    log "[dry-run]   passphrase: $( (( NO_PASSPHRASE )) && echo 'NESSUNA (solo test)' || echo 'chiesta da pinentry')"
    [[ -n "$EXPORT_PUBLIC" ]] && log "[dry-run]   chiave pubblica esportata in: $EXPORT_PUBLIC"
    log "[dry-run] Nessuna chiave generata."
    exit 0
fi

mkdir -p "$GNUPG_HOME_DIR"
chmod 700 "$GNUPG_HOME_DIR"

warn "Stai per generare la chiave di firma TushiOS:"
warn "  identità : $KEY_NAME <$KEY_EMAIL>"
warn "  keyring  : $GNUPG_HOME_DIR (fuori dal repository)"
warn "  struttura: primaria Ed25519 cert + sottochiave Ed25519 sign"
warn "  scadenza : $EXPIRE"
if (( NO_PASSPHRASE )); then
    warn "--no-passphrase attivo: chiave SENZA passphrase. Solo per test usa-e-getta, mai per rilasci veri."
else
    warn "Per la chiave vera: scollega la rete prima di generarla e prepara un supporto offline cifrato per il backup (docs/RELEASE-PROCESS.md)."
fi
if (( ! ASSUME_YES )); then
    [[ -t 0 ]] || die "input non interattivo: aggiungi --yes se vuoi davvero generare la chiave."
    read -r -p "Procedo? [s/N] " answer
    case "$answer" in
        s|S|si|SI|y|Y) ;;
        *) die "annullato dall'utente." ;;
    esac
fi

# Argomenti gpg comuni: in test senza passphrase si usa loopback; per la
# chiave vera la passphrase la chiede pinentry (mai passata da CLI/env).
GPG_ARGS=(--homedir "$GNUPG_HOME_DIR")
if (( NO_PASSPHRASE )); then
    GPG_ARGS+=(--batch --pinentry-mode loopback --passphrase '')
fi

log "Generazione primaria Ed25519 di certificazione (GPG potrebbe chiedere la passphrase)..."
gpg "${GPG_ARGS[@]}" --quick-generate-key "$KEY_NAME <$KEY_EMAIL>" ed25519 cert "$EXPIRE"

# La nuova chiave è il fingerprint che prima non c'era.
FPR=""
while IFS= read -r f; do
    [[ -n "$f" ]] || continue
    if ! grep -qx "$f" <<<"$EXISTING_FPRS"; then
        FPR="$f"
        break
    fi
done <<<"$(list_fprs)"
[[ -n "$FPR" ]] || die "chiave generata ma fingerprint non leggibile: controlla con gpg --homedir $GNUPG_HOME_DIR --list-keys"

log "Aggiungo la sottochiave Ed25519 di firma..."
gpg "${GPG_ARGS[@]}" --quick-add-key "$FPR" ed25519 sign "$EXPIRE"

# Verifica struttura: deve esserci una sottochiave con capability sign.
if ! gpg --homedir "$GNUPG_HOME_DIR" --batch --with-colons --list-keys "$FPR" \
        | awk -F: '$1=="sub" && $12 ~ /s/ {found=1} END {exit !found}'; then
    die "sottochiave di firma non trovata per $FPR: controlla con gpg --homedir $GNUPG_HOME_DIR --list-keys $FPR"
fi

ok "Chiave generata. Fingerprint (primaria): $FPR"
gpg --homedir "$GNUPG_HOME_DIR" --list-keys "$KEY_EMAIL" >&2

REVOCATION_CERT="$GNUPG_HOME_DIR/openpgp-revocs.d/$FPR.rev"
if [[ -f "$REVOCATION_CERT" ]]; then
    ok "Certificato di revoca (generato da GPG): $REVOCATION_CERT"
else
    warn "Certificato di revoca non trovato in $REVOCATION_CERT: generalo con: gpg --homedir $GNUPG_HOME_DIR --gen-revoke $FPR"
fi

if [[ -n "$EXPORT_PUBLIC" ]]; then
    gpg --homedir "$GNUPG_HOME_DIR" --batch --yes --armor \
        --export "$FPR" > "$EXPORT_PUBLIC"
    ok "Chiave pubblica esportata in: $EXPORT_PUBLIC (questa si può distribuire; la privata no)."
    if is_inside_repo "$EXPORT_PUBLIC"; then
        warn "nota: .gitignore ignora *.asc/*.gpg (pensato per le chiavi private): per committare la chiave PUBBLICA serve 'git add -f' o un'eccezione mirata in .gitignore."
    fi
fi

cat >&2 <<EOF

Prossimi passi (importanti):
  1. Backup OFFLINE, su supporto cifrato scollegato dalla rete, di:
       - chiave primaria completa:
           gpg --homedir "$GNUPG_HOME_DIR" --export-secret-keys --armor $FPR > tushios-primary-key.asc
       - certificato di revoca: $REVOCATION_CERT
     Conserva i file solo offline; non committarli MAI nel repository
     (.gitignore blocca *.asc/*.key, ma è una rete di sicurezza, non
     una garanzia: controlla sempre 'git status' prima di committare).
  2. Sulla macchina di firma quotidiana importa solo la SOTTOCHIAVE:
       gpg --homedir "$GNUPG_HOME_DIR" --export-secret-subkeys --armor $FPR > tushios-signing-subkey.asc
     La primaria resta offline: serve per prorogare la scadenza,
     ruotare la sottochiave o revocare in caso di compromissione.
  3. Distribuisci la chiave pubblica (sito + repo): serve per pacman
     [tushios] SigLevel = Required e per verificare la firma ISO.
     Pubblica anche il fingerprint per intero, così gli utenti possono
     confrontarlo: $FPR
  4. Per firmare pacchetti e ISO:
       export TUSHIOS_GPG_KEY=$FPR
       scripts/repo.sh --sign
       scripts/release.sh --sign
EOF
