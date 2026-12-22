#!/usr/bin/env bash
# TushiOS post-install: eseguito da Calamares (shellprocess) nel chroot del
# sistema installato, PRIMA della rimozione di calamares/config (packages).
# Idempotente; i passi opzionali non devono far fallire l'installazione.
set -u
log() { echo "[tushios-postinstall] $*"; }

# --- 1. Via il sudo senza password della live; sudo solo per wheel ---------
# Nomi candidati del file live (airootfs) + qualsiasi *live* in sudoers.d.
for f in /etc/sudoers.d/10-tushios-live /etc/sudoers.d/10-live \
         /etc/sudoers.d/live /etc/sudoers.d/calamares \
         /etc/sudoers.d/*live*; do
  [ -e "$f" ] || continue
  log "rimuovo sudoers live: $f"
  rm -f "$f"
done
# airootfs fornisce già 05-tushios-wheel (%wheel con password): scrivere
# 10-wheel solo se nessuna regola wheel esiste, per non duplicare.
if ! grep -qs '^%wheel' /etc/sudoers.d/* 2>/dev/null; then
  printf '%%wheel ALL=(ALL:ALL) ALL\n' > /etc/sudoers.d/10-wheel
  chmod 0440 /etc/sudoers.d/10-wheel
  command -v visudo >/dev/null 2>&1 && visudo -cf /etc/sudoers.d/10-wheel || true
fi

# --- 1b. Via config solo-live: autologin SDDM e hook archiso ---------------
# Senza questo l'installato partirebbe in autologin come utente live e
# rigenererebbe l'initramfs con gli hook archiso della live.
rm -f /etc/sddm.conf.d/10-tushios-live.conf \
      /etc/polkit-1/rules.d/49-tushios-live.rules \
      /etc/polkit-1/rules.d/10-tushios-live.rules 2>/dev/null || true
log "rimosse config live-only (autologin sddm, polkit live)"

# --- 1c. Initramfs del sistema installato (CRITICO) --------------------------
# La live usa /etc/mkinitcpio.conf.d/tushios.conf con hook archiso*: se
# restasse (o se l'initramfs non venisse rigenerato) il sistema installato
# cercherebbe il supporto ISO e non partirebbe dal disco. Si sostituisce il
# drop-in con gli hook da disco e si rigenera. Gira PRIMA di grubcfg/
# bootloader/packages: mkinitcpio-archiso viene rimosso dopo, a initramfs
# già pronto. Se mkinitcpio fallisce, meglio far fallire l'installazione
# in modo visibile che consegnare un sistema non avviabile.
# LUKS (SEC-01, docs/LUKS.md): se la root installata e' cifrata serve
# l'hook "encrypt" (hook udev-based, coerente con "udev" qui sotto:
# NON sd-encrypt, che richiede l'hook systemd), dopo block e dopo
# keyboard/keymap (layout giusto per la passphrase), prima di
# filesystems. Senza, cryptdevice= in cmdline (grubcfg) non sblocca
# nulla e il sistema non parte. Rilevamento nel chroot: root su
# /dev/mapper/* oppure entry attive in /etc/crypttab (scritto dal
# modulo fstab, che gira prima di questo script). Solo se cifrata:
# su root in chiaro l'hook sarebbe inerte ma gonfierebbe l'initramfs
# con cryptsetup e le sue librerie. Il drop-in resta sul sistema
# installato, quindi gli aggiornamenti kernel rigenerano l'initramfs
# con encrypt anche in futuro.
hooks="base udev plymouth microcode modconf kms keyboard keymap consolefont block"
root_src=$(findmnt -no SOURCE / 2>/dev/null || echo "")
if [ "${root_src#/dev/mapper/}" != "$root_src" ] \
   || grep -qs '^[^#[:space:]]' /etc/crypttab 2>/dev/null; then
  hooks="$hooks encrypt"
  log "root cifrata (LUKS): hook encrypt nell'initramfs"
fi
# Swap presente (partizione o file, fstab scritto dal modulo fstab):
# grubcfg aggiunge resume=UUID=... per la partizione swap, ma senza
# l'hook "resume" l'ibernazione (scelta "suspend" in partition.conf)
# non riprende mai (audit 2026-12-21). Ordine: dopo encrypt (swap
# cifrata sbloccata), PRIMA di filesystems (la root non va montata
# prima del resume, rischio corruzione). Senza resume= in cmdline
# (swapfile: grubcfg non aggiunge resume_offset) l'hook e' inerte.
if grep -qsE '^[^#].*[[:space:]]swap[[:space:]]' /etc/fstab 2>/dev/null; then
  hooks="$hooks resume"
  log "swap in fstab: hook resume nell'initramfs (ibernazione)"
fi
hooks="$hooks filesystems fsck"
mkdir -p /etc/mkinitcpio.conf.d
cat > /etc/mkinitcpio.conf.d/tushios.conf <<EOF
# TushiOS installato: hook da disco (niente archiso*, solo live).
# plymouth dopo udev (docs Arch; con hook systemd andrebbe dopo
# systemd), prima di kms/filesystems e di encrypt:
# splash tema tushios, cmdline "quiet splash" da grubcfg/default/grub.
# Fallback: plymouth.enable=0 disablehooks=plymouth.
HOOKS=($hooks)
COMPRESSION="zstd"
EOF
# Tema Plymouth di default PRIMA di mkinitcpio: l'hook include tema e
# plugin in base a /etc/plymouth/plymouthd.conf. Riscritto qui (non
# fidarsi della copia live) solo se tema e pacchetto sono presenti;
# se mancano, warn e boot senza splash invece di initramfs rotto.
if [ -d /usr/share/plymouth/themes/tushios ] && command -v plymouthd >/dev/null 2>&1; then
  mkdir -p /etc/plymouth
  # ShowDelay/DeviceTimeout come in live (airootfs plymouthd.conf):
  # prima l'installato li perdeva in questa riscrittura e plymouthd
  # poteva aspettare in eterno una GPU che non fa modeset (ISO13 G1).
  printf '[Daemon]\nTheme=tushios\nShowDelay=0\nDeviceTimeout=8\n' > /etc/plymouth/plymouthd.conf
  log "plymouth: Theme=tushios ShowDelay=0 DeviceTimeout=8 in /etc/plymouth/plymouthd.conf"
else
  log "WARN: plymouth/tema tushios assenti, splash non configurato"
fi
if command -v mkinitcpio >/dev/null 2>&1; then
  if ! mkinitcpio -P; then
    log "ERRORE: mkinitcpio -P fallito, initramfs non rigenerato"
    exit 1
  fi
  log "initramfs rigenerato senza hook archiso"
else
  log "ERRORE: mkinitcpio non trovato nel sistema installato"
  exit 1
fi

# --- 1d-bis. Voci GRUB di soccorso sull'installato (ISO13 G1) ---------------
# /etc/grub.d/41_tushios_fallback arriva da airootfs via unpackfs e
# genera il submenu "TushiOS: avvio di soccorso" a ogni grub-mkconfig
# (grubcfg/bootloader girano DOPO questo script, quindi gia' alla
# prima generazione). grub-mkconfig esegue solo script eseguibili:
# il 755 in profiledef puo' perdersi nella copia, qui si riasserisce.
if [ -e /etc/grub.d/41_tushios_fallback ]; then
  chmod 0755 /etc/grub.d/41_tushios_fallback 2>/dev/null \
    && log "grub: 41_tushios_fallback eseguibile (voci di soccorso)" \
    || log "WARN: chmod 41_tushios_fallback fallito, voci di soccorso assenti"
else
  log "WARN: /etc/grub.d/41_tushios_fallback assente, voci di soccorso assenti"
fi

# --- 1d. Identità sistema: os-release/lsb-release TushiOS ------------------
# tushios-branding installa le copie canoniche in /usr/share/tushios/: non
# può installare /usr/lib/os-release (di 'filesystem') né /etc/lsb-release
# (di 'lsb-release'), pacman rifiuterebbe il pacchetto per conflitto file.
# Qui nel chroot le copiamo in /etc/: per os-release(5) /etc/os-release ha
# precedenza su /usr/lib/os-release, e GRUB (grubcfg/bootloader, che girano
# dopo) legge NAME da qui per la voce di menu. rm prima della copia:
# /etc/os-release può essere un symlink a ../usr/lib/os-release e copiarci
# sopra sovrascriverebbe il file di 'filesystem'.
for name in os-release lsb-release; do
  if [ -e "/usr/share/tushios/$name" ]; then
    rm -f "/etc/$name"
    install -m 0644 "/usr/share/tushios/$name" "/etc/$name" \
      && log "identita': /etc/$name da tushios-branding" \
      || log "WARN: copia /etc/$name fallita"
  else
    log "WARN: /usr/share/tushios/$name assente (tushios-branding non installato?)"
  fi
done

# --- 2. Root bloccato: niente login root, amministrazione via sudo --------
passwd -l root >/dev/null 2>&1 || true

# --- 3. Account live residuo ------------------------------------------------
# NOTA: l'utente live occupa uid 1000 in /etc/passwd copiato da unpackfs,
# quindi l'utente creato da Calamares avrà tipicamente uid 1001 (cosmetico).
# Il nome "tushios" e' vietato in users.conf (forbidden_names): prima
# dell'audit 2026-12-21 sceglierlo faceva fallire useradd in fase exec,
# a disco gia' partizionato. Qui l'account live va sempre rimosso.
if id tushios >/dev/null 2>&1; then
  others=$(awk -F: '$3>=1000 && $3<60000 && $1!="tushios" {c++} END {print c+0}' /etc/passwd)
  if [ "$others" -ge 1 ]; then
    log "rimuovo account live tushios"
    userdel -r tushios 2>/dev/null || userdel tushios 2>/dev/null || true
  fi
  # Rete di sicurezza (audit 2026-12-21): l'account live ha password
  # VUOTA ed e' in wheel/autologin. Il nome e' vietato in users.conf
  # (forbidden_names), quindi qui deve sparire; se userdel fallisce
  # non deve restare un login senza password con sudo: bloccalo e
  # toglilo dai gruppi privilegiati.
  if id tushios >/dev/null 2>&1; then
    log "WARN: account live tushios non rimosso, lo blocco e lo deprivilegio"
    passwd -l tushios >/dev/null 2>&1 || true
    for grp in wheel autologin sudo; do
      gpasswd -d tushios "$grp" >/dev/null 2>&1 || true
    done
    usermod -s /usr/bin/nologin tushios >/dev/null 2>&1 || true
  fi
fi
# Nessun account con password vuota deve sopravvivere all'installazione
# (l'utente creato da Calamares ha sempre una password forte: un campo
# vuoto in shadow e' un residuo live). passwd -l mette "!" davanti.
if [ -r /etc/shadow ]; then
  awk -F: '$2=="" {print $1}' /etc/shadow | while read -r acct; do
    [ -n "$acct" ] || continue
    log "WARN: account $acct con password vuota, lo blocco"
    passwd -l "$acct" >/dev/null 2>&1 || true
  done
fi

# --- 4. Servizi base (rete di sicurezza oltre services-systemd) ------------
for svc in sddm NetworkManager ufw; do
  systemctl enable "$svc" >/dev/null 2>&1 || log "WARN: enable $svc fallito"
done
# Profili energetici (ISO13 G3, audit A1): ppd abilitato (graphical.target),
# non solo D-Bus on-demand mai verificato. Diagnostica alpha (audit A4):
# bootlog timer solo-live (ConditionKernelCommandLine=archisolabel nella
# unit) e qui disabilitato nell'installato; il servizio resta manuale.
systemctl enable power-profiles-daemon.service >/dev/null 2>&1 \
  || log "WARN: enable power-profiles-daemon fallito"
systemctl disable tushios-bootlog.timer >/dev/null 2>&1 || true
# Firewall: deny in ingresso, allow in uscita (spec Fase 3).
if command -v ufw >/dev/null 2>&1; then
  ufw default deny incoming >/dev/null 2>&1 || true
  ufw default allow outgoing >/dev/null 2>&1 || true
  # Forward/routed: deny esplicito (DEFAULT_FORWARD_POLICY=DROP in
  # etc/default/ufw). Nota run05: `ufw status verbose` stampa
  # "disabled (routed)" quando ip_forward è spento (backend.py
  # _get_default_policy check_forward): è lo stato atteso e più
  # restrittivo di deny, non uno scarto.
  ufw default deny routed >/dev/null 2>&1 || true
  ufw --force enable >/dev/null 2>&1 || true
fi

# --- 5. zram invece di partizione swap --------------------------------------
if [ ! -e /etc/systemd/zram-generator.conf ]; then
  mkdir -p /etc/systemd
  cat > /etc/systemd/zram-generator.conf <<'EOF'
[zram0]
zram-size = min(ram / 2, 4096)
compression-algorithm = zstd
EOF
  log "creata config zram-generator"
fi

# --- 6. Skel nelle home reali + taratura PowerDevil/lock installato -----
# Launcher installer e config solo-live kscreenlockerrc/powerdevilrc (F3,
# B-05: niente autolock/blank/sospensione in live) NON devono restare
# nell'installato. Ma cancellarli e basta lasciava i default upstream mai
# scelti (audit A2/M2): qui li SOSTITUIAMO con la taratura TushiOS
# installata, in skel (nuovi utenti) e in ogni home reale.
# PowerDevil (chiavi Plasma 6 come nel file live): AC dim 10min/off 15min/
# niente sospensione automatica; batteria dim 3/off 5/sospensione 15;
# batteria scarica dim 1/off 2/sospensione 5. Coperchio/pulsante/critica:
# default Plasma, non toccati. Lock: autolock 10min, lock al risveglio.
# Tutto modificabile in Impostazioni > Risparmio energetico.
write_installed_power() { # $1 = dir .config destinazione
  mkdir -p "$1"
  cat > "$1/powerdevilrc" <<'EOF'
# TushiOS installato (ISO13 G3): taratura PowerDevil, vedi postinstall.sh.
[AC][Display]
DimDisplayWhenIdle=true
DimDisplayIdleTimeoutSec=600
TurnOffDisplayWhenIdle=true
TurnOffDisplayIdleTimeoutSec=900

[AC][SuspendAndShutdown]
AutoSuspendAction=0
AutoSuspendIdleTimeoutSec=-1

[Battery][Display]
DimDisplayWhenIdle=true
DimDisplayIdleTimeoutSec=180
TurnOffDisplayWhenIdle=true
TurnOffDisplayIdleTimeoutSec=300

[Battery][SuspendAndShutdown]
AutoSuspendIdleTimeoutSec=900

[LowBattery][Display]
DimDisplayWhenIdle=true
DimDisplayIdleTimeoutSec=60
TurnOffDisplayWhenIdle=true
TurnOffDisplayIdleTimeoutSec=120

[LowBattery][SuspendAndShutdown]
AutoSuspendIdleTimeoutSec=300
EOF
  cat > "$1/kscreenlockerrc" <<'EOF'
# TushiOS installato (ISO13 G3+G2): lock automatico dopo 10 min e al
# risveglio, sfondo blocco schermo bloom scurito (identita' I5: il
# greeter Plasma resta quello provato, brandizzato via wallpaper).
[Daemon]
Autolock=true
LockOnResume=true
Timeout=10

[Greeter][Wallpaper][org.kde.image][General]
FillMode=2
Image=file:///usr/share/backgrounds/tushios/lock.png
PreviewImage=file:///usr/share/backgrounds/tushios/lock.png
EOF
}
rm -f /etc/skel/.config/autostart/installa-tushios.desktop \
      /etc/skel/Desktop/installa-tushios.desktop 2>/dev/null || true
write_installed_power /etc/skel/.config
while IFS=: read -r user _ uid _ _ home _; do
  [ "$uid" -ge 1000 ] 2>/dev/null && [ "$uid" -lt 60000 ] || continue
  [ -d "$home" ] || continue
  if [ -d /etc/skel ]; then
    # No-clobber: completa cio' che useradd -m potrebbe non aver copiato.
    cp -rn /etc/skel/. "$home"/ 2>/dev/null || true
  fi
  rm -f "$home/.config/autostart/installa-tushios.desktop" \
        "$home/Desktop/installa-tushios.desktop" 2>/dev/null || true
  # Sovrascrive la copia solo-live arrivata da skel/useradd (marker
  # "SOLO LIVE" in testa ai file skel), ma NON la configurazione di
  # una home riusata in partizionamento manuale: li' powerdevilrc e
  # kscreenlockerrc sono dell'utente (audit 2026-12-21).
  if { [ ! -e "$home/.config/powerdevilrc" ] \
       || grep -qs 'SOLO LIVE' "$home/.config/powerdevilrc"; } \
     && { [ ! -e "$home/.config/kscreenlockerrc" ] \
       || grep -qs 'SOLO LIVE' "$home/.config/kscreenlockerrc"; }; then
    write_installed_power "$home/.config"
  else
    log "home riusata $home: config energia/lock utente preservata"
  fi
  chown -R "$user:" "$home" 2>/dev/null || true
done < /etc/passwd
log "taratura installato: PowerDevil AC/batteria + lock 10min (skel e home)"

# --- 6b. Tema GRUB installato (ISO13 I4) -----------------------------------
# La superficie piu' vista non deve essere GRUB stock: copia il tema
# canonico di tushios-branding in /boot/grub/themes/tushios PRIMA di
# grubcfg/bootloader (GRUB_THEME in /etc/default/grub lo attiva alla
# generazione del menu). Aggiornamenti futuri: hook pacman del branding
# (sync-grub-theme). Se il tema manca, menu navy di fallback dai colori
# GRUB_COLOR_* e installazione non bloccata.
if [ -d /usr/share/grub/themes/tushios ]; then
  mkdir -p /boot/grub/themes/tushios
  cp -f /usr/share/grub/themes/tushios/theme.txt \
        /usr/share/grub/themes/tushios/background.png \
        /usr/share/grub/themes/tushios/menu_c.png \
        /usr/share/grub/themes/tushios/select_c.png \
        /usr/share/grub/themes/tushios/*.pf2 \
        /boot/grub/themes/tushios/ 2>/dev/null \
    && log "grub: tema TushiOS copiato in /boot/grub/themes/tushios" \
    || log "WARN: copia tema GRUB in /boot fallita, menu di fallback"
else
  log "WARN: tema GRUB TushiOS assente (tushios-branding?), menu stock"
fi

# --- 7. Flatpak: remote Flathub (Discover) ----------------------------------
if command -v flatpak >/dev/null 2>&1; then
  timeout 60 flatpak remote-add --if-not-exists flathub \
    https://dl.flathub.org/repo/flathub.flatpakrepo >/dev/null 2>&1 \
    || log "WARN: remote Flathub non aggiunto (rete?)"
fi

# --- 8. Snapper se root Btrfs ------------------------------------------------
# Niente "snapper create-config" nel chroot: /.snapshots è già un
# subvolume montato (@snapshots) e create-config fallirebbe. Si scrive la
# config dal template; verificare al primo avvio con: snapper -c root list
# Taratura 4 GB / disco lento (docs/PERF-4GB.md par.6, workstream I2):
# limiti timeline bassi e cadenza GIORNALIERA invece dell'oraria upstream.
# Ogni snapshot timeline innesca anche grub-btrfsd -> rigenerazione menu
# GRUB: orario = raffiche I/O/CPU ogni ora su HDD, per sempre. Il rollback
# che conta per il neofita è pre/post aggiornamento (snap-pac, intatto:
# NUMBER_LIMIT* sotto lascia 10 snapshot numerici, 5 importanti) piu' un
# giornaliero; "un'ora fa" è un lusso che non ripaga il costo.
# set_kv: imposta KEY="value" in un file shell-style (snapper, grub-btrfs),
# sostituendo la riga esistente anche se commentata, o aggiungendola.
set_kv() {
  _f=$1 _k=$2 _v=$3
  if grep -qs "^#\\?$_k=" "$_f"; then
    sed -i "s|^#\\?$_k=.*|$_k=\"$_v\"|" "$_f"
  else
    printf '%s="%s"\n' "$_k" "$_v" >> "$_f"
  fi
}
rootfs=$(findmnt -no FSTYPE / 2>/dev/null || echo "")
if [ "$rootfs" = "btrfs" ] && command -v snapper >/dev/null 2>&1; then
  mkdir -p /etc/snapper/configs /.snapshots
  chmod 0750 /.snapshots 2>/dev/null || true
  if [ ! -e /etc/snapper/configs/root ]; then
    tmpl=/usr/share/snapper/config-templates/default
    if [ -e "$tmpl" ]; then
      sed 's|^SUBVOLUME=.*|SUBVOLUME="/"|' "$tmpl" > /etc/snapper/configs/root
    else
      printf 'SUBVOLUME="/"\nFSTYPE="btrfs"\n' > /etc/snapper/configs/root
    fi
    log "creata config snapper root"
  fi
  # Limiti bassi applicati sempre (anche se la config esisteva già dalla
  # live): è la policy TushiOS, non una scelta utente da preservare in
  # fase di installazione. Valori da PERF-4GB.md par.6.
  snapcfg=/etc/snapper/configs/root
  set_kv "$snapcfg" TIMELINE_CREATE yes
  set_kv "$snapcfg" TIMELINE_CLEANUP yes
  set_kv "$snapcfg" TIMELINE_LIMIT_HOURLY 5
  set_kv "$snapcfg" TIMELINE_LIMIT_DAILY 7
  set_kv "$snapcfg" TIMELINE_LIMIT_WEEKLY 2
  set_kv "$snapcfg" TIMELINE_LIMIT_MONTHLY 0
  set_kv "$snapcfg" TIMELINE_LIMIT_YEARLY 0
  set_kv "$snapcfg" NUMBER_CLEANUP yes
  set_kv "$snapcfg" NUMBER_LIMIT 10
  set_kv "$snapcfg" NUMBER_LIMIT_IMPORTANT 5
  set_kv "$snapcfg" EMPTY_PRE_POST_CLEANUP yes
  mkdir -p /etc/conf.d
  # SNAPPER_CONFIGS: il pacchetto snapper installa gia' la riga vuota
  # SNAPPER_CONFIGS="" in /etc/conf.d/snapper, quindi un semplice
  # "aggiungi se manca" non aggiunge mai root e snapper resta
  # inutilizzabile ("config 'root' does not exist", bug host-side
  # ISO5 INST-03/11). Qui si unisce: root aggiunto se assente,
  # eventuali altre config preservate, idempotente.
  touch /etc/conf.d/snapper
  snapper_configs=$(sed -n 's/^SNAPPER_CONFIGS="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' \
    /etc/conf.d/snapper | head -n1)
  case " $snapper_configs " in
    *" root "*) ;;
    *) set_kv /etc/conf.d/snapper SNAPPER_CONFIGS \
         "${snapper_configs:+$snapper_configs }root" ;;
  esac
  # Cadenza giornaliera: drop-in sul timer (l'upstream è orario). Le
  # assegnazioni vuote azzerano eventuali OnBootSec/OnUnitActiveSec
  # upstream, così resta solo OnCalendar. Persistent + RandomizedDelay:
  # se il PC era spento a mezzanotte lo snapshot parte dopo l'avvio, ma
  # spalmato entro 30 min, non in faccia al login. In live il timer è
  # comunque condizionato all'esistenza della config (drop-in airootfs).
  mkdir -p /etc/systemd/system/snapper-timeline.timer.d \
           /etc/systemd/system/snapper-cleanup.timer.d \
           /etc/systemd/system/snapper-timeline.service.d \
           /etc/systemd/system/snapper-cleanup.service.d
  cat > /etc/systemd/system/snapper-timeline.timer.d/10-tushios-daily.conf <<'EOF'
# TushiOS (I2/PERF-4GB): timeline giornaliera, non oraria upstream.
[Timer]
OnCalendar=
OnBootSec=
OnStartupSec=
OnUnitActiveSec=
OnUnitInactiveSec=
OnCalendar=daily
RandomizedDelaySec=30min
Persistent=true
EOF
  # Cleanup: resta la cadenza upstream (giornaliera), solo ritardo casuale
  # per non sommarlo a timeline/login; il servizio gira a bassa priorita'.
  cat > /etc/systemd/system/snapper-cleanup.timer.d/10-tushios-perf.conf <<'EOF'
# TushiOS (I2/PERF-4GB): cleanup spalmato, non a ridosso del boot.
[Timer]
RandomizedDelaySec=30min
EOF
  for unit in snapper-timeline snapper-cleanup; do
    cat > "/etc/systemd/system/$unit.service.d/20-tushios-perf.conf" <<'EOF'
# TushiOS (I2/PERF-4GB): snapshot/cleanup cedono CPU e I/O all'utente.
[Service]
Nice=10
IOSchedulingClass=idle
EOF
  done
  # grub-btrfs: rigenerazione ragionevole. Niente opzione di debounce
  # upstream in grub-btrfsd: la frequenza la governa chi crea snapshot,
  # quindi timeline giornaliera (sopra) = al massimo una rigenerazione
  # al giorno da timeline; quelle da snap-pac pre/post aggiornamento
  # restano immediate di proposito (il menu deve essere pronto se
  # l'aggiornamento rompe il boot). Qui: menu limitato a 15 voci (i
  # limiti sopra ne tengono ~9 timeline + pre/post recenti) e demone a
  # bassa priorita' (il grub-mkconfig figlio eredita nice/ionice).
  if [ -e /etc/grub.d/41_snapshots-btrfs ] \
     || command -v grub-btrfsd >/dev/null 2>&1; then
    mkdir -p /etc/default/grub-btrfs \
             /etc/systemd/system/grub-btrfsd.service.d
    touch /etc/default/grub-btrfs/config
    set_kv /etc/default/grub-btrfs/config GRUB_BTRFS_LIMIT 15
    cat > /etc/systemd/system/grub-btrfsd.service.d/20-tushios-perf.conf <<'EOF'
# TushiOS (I2/PERF-4GB): rigenerazione menu GRUB a bassa priorita'.
[Service]
Nice=10
IOSchedulingClass=idle
EOF
  fi
  systemctl enable snapper-timeline.timer snapper-cleanup.timer \
    >/dev/null 2>&1 || true
  # grub-btrfsd: non dipendere solo dal symlink wants copiato da
  # airootfs (audit 2026-12-21); la unit resta condizionata a
  # /.snapshots dal drop-in, quindi su ext4/xfs non parte comunque.
  systemctl enable grub-btrfsd.service >/dev/null 2>&1 \
    || log "WARN: enable grub-btrfsd fallito (menu snapshot GRUB statico)"
  # Snapshot iniziale (install-14-03): senza snapshot grub-btrfs
  # faceva fallire grub-mkconfig alla prima installazione. Qui la
  # config esiste e /.snapshots e' montato (@snapshots): crea il
  # punto di ripristino "appena installato" prima di grubcfg/
  # bootloader, cosi' la voce snapshot c'e' gia' al primo boot.
  # Best-effort: se fallisce, il wrapper qui sotto (8b) impedisce
  # comunque che grub-mkconfig muoia per "No snapshots found".
  if ls /.snapshots/*/info.xml >/dev/null 2>&1; then
    log "snapper: snapshot gia' presente, niente snapshot iniziale"
  elif snapper -c root create --cleanup-algorithm number \
       --description "Sistema appena installato" >/dev/null 2>&1; then
    log "snapper: snapshot iniziale creato"
  else
    log "WARN: snapshot iniziale snapper fallito (wrapper grub-btrfs attivo)"
  fi
  log "snapper: limiti timeline bassi, cadenza giornaliera, grub-btrfs tarato"
fi

# --- 8b. fstab subvolumi + wrapper grub-btrfs (install-14-03) ---------------
# Target reale run03: fstab senza subvol=/@ e senza righe
# @home/@snapshots/@var_log, e grub-mkconfig exit 1 per grub-btrfs
# "No snapshots found" (grub.cfg mai scritto, disco in GRUB shell).
# Lo script (airootfs, resta nell'installato + hook libalpm su
# upgrade grub-btrfs) ripara fstab dai mount reali e wrappa
# 41_snapshots-btrfs. Gira qui, prima di grubcfg/bootloader.
if [ "$rootfs" = "btrfs" ]; then
  if [ -x /usr/local/bin/tushios-fix-btrfs-boot ]; then
    /usr/local/bin/tushios-fix-btrfs-boot \
      || log "WARN: tushios-fix-btrfs-boot fallito"
  else
    log "WARN: tushios-fix-btrfs-boot assente, fstab/grub-btrfs non riparati"
  fi
fi

# --- 9. systemd-oomd: OOM killer proattivo per 4 GB --------------------------
# Su Arch oomd NON è attivo di default: il preset upstream
# 90-systemd.preset non lo elenca e 99-default.preset di Arch è
# "disable *", e Arch non applica i preset all'installazione. Va quindi
# abilitato esplicitamente (qui + symlink/preset in airootfs per la live).
# Da solo il demone non monitora nulla: servono gli opt-in ManagedOOM*
# sulle slice (modello Fedora/Ubuntu). Config tarata 4 GB + zram (2 GB):
# soglie un po' piu' precoci dei default (SwapUsedLimit 90% ->
# 85%, pressione 60%/30s -> 50%/20s): a zram quasi piena o PSI "some"
# sopra il 50% sostenuto per 20s il desktop è già inutilizzabile,
# meglio uccidere il cgroup peggiore (di solito il browser) che
# congelare tutto fino all'OOM killer del kernel. Non piu' aggressivo:
# picchi brevi da apertura app non devono uccidere nulla.
if [ -e /usr/lib/systemd/system/systemd-oomd.service ]; then
  mkdir -p /etc/systemd/oomd.conf.d \
           /etc/systemd/system/-.slice.d \
           /etc/systemd/system/user.slice.d \
           /etc/systemd/system.conf.d
  cat > /etc/systemd/oomd.conf.d/10-tushios.conf <<'EOF'
# TushiOS (I2/PERF-4GB): oomd per PC 4 GB + zram, soglie precoci ma
# non a grilletto facile (default upstream: 90% / 60% / 30s).
[OOM]
SwapUsedLimit=85%
DefaultMemoryPressureLimit=50%
DefaultMemoryPressureDurationSec=20s
EOF
  cat > /etc/systemd/system/-.slice.d/10-tushios-oomd.conf <<'EOF'
# TushiOS: trigger swap (zram) sulla root slice, candidati = discendenti.
[Slice]
ManagedOOMSwap=kill
EOF
  cat > /etc/systemd/system/user.slice.d/10-tushios-oomd.conf <<'EOF'
# TushiOS: trigger pressione PSI sulle sessioni utente; oomd sceglie il
# cgroup foglia con piu' reclaim (tipicamente il browser), non la slice.
[Slice]
ManagedOOMMemoryPressure=kill
ManagedOOMMemoryPressureLimit=50%
EOF
  cat > /etc/systemd/system.conf.d/10-tushios-oomd.conf <<'EOF'
# TushiOS: accounting memoria richiesto da systemd-oomd per monitorare.
[Manager]
DefaultMemoryAccounting=true
EOF
  systemctl enable systemd-oomd.service >/dev/null 2>&1 \
    || log "WARN: enable systemd-oomd fallito"
  log "systemd-oomd abilitato con config 4 GB"
else
  log "WARN: systemd-oomd.service assente, salto config oomd"
fi

log "post-install completato"
exit 0
