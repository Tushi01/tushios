#!/usr/bin/env bash
# TushiOS: neutralizza la riga HOOKS di /etc/mkinitcpio.conf nel
# sistema installato, prima che giri grubcfg.
#
# Perché: gli HOOKS veri dell'installato stanno nel drop-in
# /etc/mkinitcpio.conf.d/tushios.conf scritto da postinstall.sh
# (udev-based, con encrypt se root LUKS). Il file principale resta
# quello del pacchetto mkinitcpio, con HOOKS=(base systemd ...).
# Il modulo grubcfg di Calamares 3.4.3 decide la sintassi LUKS della
# cmdline greppando SOLO /etc/mkinitcpio.conf per "^HOOKS.*systemd":
# con la riga del pacchetto presente conclude (a torto) che
# l'initramfs è systemd-based e scrive rd.luks.uuid=... +
# rd.luks.key=/crypto_keyfile.bin invece di cryptdevice=UUID=...:root.
# L'hook encrypt (udev) ignora rd.luks.* e il keyfile non esiste:
# la root LUKS non verrebbe mai sbloccata al boot.
# Commentare la riga HOOKS principale rende il drop-in l'unica fonte
# (mkinitcpio lo sourcia dopo il file principale) e il grep di
# grubcfg torna negativo: cmdline cryptdevice= corretta.
# Se un domani postinstall allineasse anche il file principale,
# questo guard resta innocuo (idempotente). Non fatale: in caso di
# errore si logga e si prosegue, l'installazione non deve cadere qui.
set -u
log() { echo "[tushios-fixhooks] $*"; }
conf=/etc/mkinitcpio.conf
if [ -f "$conf" ] && grep -qs '^HOOKS=' "$conf"; then
  if sed -i 's|^HOOKS=|# TushiOS: HOOKS nel drop-in mkinitcpio.conf.d/tushios.conf\n#HOOKS=|' "$conf"; then
    log "riga HOOKS di $conf commentata (drop-in tushios.conf autoritativo)"
  else
    log "WARN: sed su $conf fallito, grubcfg potrebbe sbagliare sintassi LUKS"
  fi
else
  log "nessuna riga HOOKS attiva in $conf, niente da fare"
fi
exit 0
