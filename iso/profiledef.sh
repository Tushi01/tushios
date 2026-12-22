#!/usr/bin/env bash
# shellcheck disable=SC2034
# TushiOS — profilo archiso core (workstream 2/12).
# Riferimento: profilo releng di archiso recente.
# Niente asset Microsoft: solo nome/testi originali TushiOS.

iso_name="tushios"
# Formato spec: TUSHIOS_YYYY_MM (es. TUSHIOS_2026_12). Max 32 caratteri,
# deve coincidere con archisolabel nei bootloader: mkarchiso sostituisce
# il placeholder %ARCHISO_LABEL% con questo valore, quindi non duplicarlo
# a mano in grub.cfg/syslinux.
iso_label="TUSHIOS_$(date +%Y_%m)"
iso_publisher="TushiOS Project"
iso_application="TushiOS Live/Install Medium"
# Identita' di build univoca (audit ISO13 area F, P0-6): build.sh
# esporta TUSHIOS_BUILD_ID=YYYY.MM.DD-HHMMSS-<commit>[-dirty] e il
# nome ISO diventa tushios-<build-id>-x86_64.iso, mai omonimo di
# un'altra build dello stesso giorno. Senza la variabile (mkarchiso
# lanciato a mano) resta il comportamento storico: solo la data.
iso_version="${TUSHIOS_BUILD_ID:-$(date +%Y.%m.%d)}"
install_dir="arch"
buildmodes=('iso')
# Nomi correnti archiso (verificati su releng master / mkarchiso recente):
#   bios.syslinux = BIOS legacy via Syslinux (MBR + El Torito)
#   uefi.grub     = UEFI x64 via GRUB (ESP + El Torito)
# I vecchi nomi granulari (bios.syslinux.mbr, uefi-x64.grub.esp, ...) non
# vanno usati con archiso recente. Richiedono in packages.x86_64:
# syslinux, grub, efibootmgr (e memtest86+ / memtest86+-efi per il RAM test).
bootmodes=('bios.syslinux'
           'uefi.grub')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
# zstd livello 15: buon compromesso dimensione/tempo di build e boot
# (spec: target ISO 2,5-3,5 GB, boot fluido anche su PC con 4 GB di RAM).
# Blocco 1M migliora il rapporto di compressione; niente -Xbcj (spec:
# evitarlo se rallenta il boot). Livelli >15 allungano molto la build.
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '15' '-b' '1M')
# Permessi forzati da mkarchiso (formato uid:gid:modo). Servono perche'
# mkarchiso copia airootfs/ PRIMA di pacstrap senza preservare owner/modi:
# file 644, directory 755, tutto root (README.profile archiso). Quindi
# eseguibili, segreti e home utente vanno dichiarati qui; i modi dei
# file nel repo git sono irrilevanti. I file airootfs che coincidono con
# file di pacchetto sopravvivono solo se sono backup file del pacchetto
# (passwd/group/shadow/gshadow/hosts, locale.gen, default/grub,
# ufw.conf/user*.rules, pacman.conf, mirrorlist, lsb-release): gli
# altri vengono sovrascritti dai pacchetti.
# ATTENZIONE: ogni percorso elencato deve esistere nel filesystem finale
# (airootfs o pacchetti: /root arriva da filesystem), altrimenti
# mkarchiso fallisce. tushios-update NON sta in airootfs: lo installa il
# pacchetto tushios-updater in /usr/bin con permessi propri.
# NIENTE 'declare -A file_permissions' qui: profiledef.sh viene sourciato
# dentro la funzione _read_profile() di mkarchiso, declare renderebbe
# l'array locale a quella funzione e i permessi non verrebbero applicati
# (verificato sulla prima ISO 2026-12-19: shadow 644, firstboot 644).
# mkarchiso dichiara gia' file_permissions globale associativo; qui si
# assegna e basta, come nel profilo releng.
file_permissions=(
  # shadow/gshadow 600 (releng usa 400): 600 permette a root/passwd di
  # scrivere le password nella live; a utenti normali resta illeggibile.
  ["/etc/shadow"]="0:0:600"
  ["/etc/gshadow"]="0:0:600"
  ["/etc/sudoers.d"]="0:0:750"
  ["/etc/sudoers.d/05-tushios-wheel"]="0:0:440"
  ["/etc/sudoers.d/10-tushios-live"]="0:0:440"
  # Regole ufw: modo pacchetto 640, non world-readable.
  ["/etc/ufw/user.rules"]="0:0:640"
  ["/etc/ufw/user6.rules"]="0:0:640"
  ["/root"]="0:0:750"
  ["/home/tushios"]="1000:1000:750"
  ["/usr/local/bin/tushios-firstboot"]="0:0:755"
  # Dispatcher NM: eseguito solo se root, eseguibile e non scrivibile
  # da gruppo/altri; senza 755 qui mkarchiso lo copierebbe 644 e
  # NetworkManager lo ignorerebbe in silenzio (retry Flathub/reflector
  # a connessione attiva, audit firstboot 2026-12-20).
  ["/etc/NetworkManager/dispatcher.d/99-tushios-firstboot"]="0:0:755"
  # Oneshot utente leva kwin renderer-software: senza 755 mkarchiso
  # lo copierebbe 644 e l'unit fallirebbe a ogni login.
  ["/usr/local/bin/tushios-kwin-renderer"]="0:0:755"
  # Watchdog fallback sessione + bootlog (ASUS X541U): ExecStart
  # diretto nelle unit, senza 755 mkarchiso li copierebbe 644 e la
  # rete di fallback non partirebbe mai (audit BOOT-CHAIN 2026-12-20).
  ["/usr/local/bin/tushios-session-watchdog"]="0:0:755"
  # Voci fallback GRUB installato (ISO13 G1): grub-mkconfig esegue
  # solo gli script eseguibili di /etc/grub.d; a 644 il submenu
  # "TushiOS: avvio di soccorso" non verrebbe mai generato.
  ["/etc/grub.d/41_tushios_fallback"]="0:0:755"
  ["/usr/local/bin/tushios-bootlog"]="0:0:755"
  # Fix fstab subvolumi + wrapper grub-btrfs no-snapshot: chiamato da
  # postinstall Calamares e hook libalpm, senza 755 non parte
  # (install-14-03: grub-mkconfig exit 1, disco non avviabile).
  ["/usr/local/bin/tushios-fix-btrfs-boot"]="0:0:755"
  # Selettore profili prestazioni (ISO13 G3): lanciato dal .desktop in
  # /usr/share/applications, senza 755 mkarchiso lo copierebbe 644.
  ["/usr/local/bin/tushios-profile"]="0:0:755"
  # DisplayCommand SDDM (layout greeter): eseguibile, altrimenti SDDM
  # non lo lancia e l'indicatore resta US al primo boot installato.
  ["/etc/sddm/Xsetup-tushios"]="0:0:755"
  # B-08: launcher installer eseguibile gia' in skel, altrimenti KDE lo
  # mostra con badge "!" (desktop file non autorizzato). mkarchiso copia
  # airootfs a 644 ignorando il modo git; firstboot fa cp -a + chown,
  # quindi il 755 qui arriva in ~/Desktop. Doppia rete: chmod +x in
  # tushios-firstboot dopo la copia skel.
  ["/etc/skel/Desktop/installa-tushios.desktop"]="0:0:755"
  # B-10: regola polkit live leggibile da polkitd in modo deterministico
  # (in guest era gia' 644 root:root e caricata; qui lo fissiamo).
  ["/etc/polkit-1/rules.d/49-tushios-live.rules"]="0:0:644"
)
