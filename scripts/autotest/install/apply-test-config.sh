#!/usr/bin/env bash
# apply-test-config.sh — da eseguire DENTRO la live (root), PRIMA di lanciare
# Calamares, per applicare la variante di test della config (livello 2 in
# docs/INSTALL-TEST-PLAN.md §2): sequenza ridotta, "cancella disco"
# preselezionato, timeout postinstall alzato per TCG.
#
# Come portarlo nella live (metodo provato nelle run boot-uefi-02):
#   host:  cd scripts/autotest && python3 -m http.server 18080
#   guest: curl -O http://10.0.2.2:18080/install/apply-test-config.sh
#          curl -O http://10.0.2.2:18080/install/test-config/settings.conf
#          sudo bash apply-test-config.sh ./settings.conf
# Poi lanciare l'installer dall'icona desktop (pkexec legge /etc/calamares).
#
# Sicurezza: rifiuta di girare fuori dalla live archiso, fa backup .stock
# di ogni file toccato, non tocca nient'altro. La config modificata vive
# solo nella live: nel sistema installato il pacchetto
# tushios-calamares-config viene rimosso dal modulo packages comunque.
set -u

SETTINGS_SRC="${1:-$(dirname "$0")/test-config/settings.conf}"
CALA=/etc/calamares

[ "$(id -u)" = 0 ] || { echo "serve root: sudo bash $0 [settings.conf]" >&2; exit 1; }
[ -d /run/archiso ] || { echo "non sembra la live archiso (/run/archiso assente): rifiuto di modificare $CALA" >&2; exit 1; }
[ -f "$SETTINGS_SRC" ] || { echo "settings.conf di test non trovato: $SETTINGS_SRC" >&2; exit 1; }
[ -f "$CALA/settings.conf" ] || { echo "$CALA/settings.conf assente: calamares-config non installato in live?" >&2; exit 1; }
grep -q "VARIANTE DI TEST" "$SETTINGS_SRC" || { echo "$SETTINGS_SRC non e' la variante di test H1 (header assente): rifiuto" >&2; exit 1; }

backup() { [ -f "$1.stock" ] || cp -a "$1" "$1.stock"; }

# 1. Sequenza ridotta + prompt-install false (file intero, exec identico).
backup "$CALA/settings.conf"
cp "$SETTINGS_SRC" "$CALA/settings.conf"
echo "settings.conf: variante di test applicata (backup .stock)"

# 2. "Cancella disco" preselezionato: resta da verificare a schermo che
#    il filesystem sia btrfs e lo swap "nessuno" prima di Avanti.
#    Se la chiave/valore non fosse supportata dalla versione Calamares,
#    la pagina partition si presenta come stock (nessuna scelta): in quel
#    caso selezionare a mano e annotarlo nel report (piano §5 passo P7).
PART="$CALA/modules/partition.conf"
if grep -q '^initialPartitioningChoice:' "$PART"; then
    backup "$PART"
    sed -i 's/^initialPartitioningChoice:.*/initialPartitioningChoice: erase/' "$PART"
    echo "partition.conf: $(grep '^initialPartitioningChoice:' "$PART")"
else
    echo "ATTENZIONE: initialPartitioningChoice assente in $PART: scelta disco da fare a mano" >&2
fi

# 3. Timeout shellprocess postinstall 900 -> 3600 s, SOLO per TCG:
#    mkinitcpio -P emulato puo' superare 900 s e far fallire
#    l'installazione per un limite dell'ambiente di test, non del
#    prodotto (su hardware reale mkinitcpio sta in ~1-2 min).
#    Annotare la deviazione nel report; la run stock (livello 1) tiene 900.
SP="$CALA/modules/shellprocess-postinstall.conf"
if grep -q '^timeout:' "$SP"; then
    backup "$SP"
    sed -i 's/^timeout:.*/timeout: 3600/' "$SP"
    echo "shellprocess-postinstall.conf: $(grep '^timeout:' "$SP") (deviazione TCG da registrare)"
fi

echo "fatto. Ora lancia l'installer dall'icona desktop e segui docs/INSTALL-TEST-PLAN.md §5 (variante livello 2: niente pagine locale/keyboard/summary)."
