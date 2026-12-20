# TushiOS: documentazione di progetto e piano operativo

Fonte: Notion, versione 1.0, 19 dicembre 2026.
https://app.notion.com/p/43bf1086011881ecb026c9aa717c3dff

Versione 1.0, 19 dicembre 2026. Vista come Senior Linux System Engineer e Project Manager.

Base: Arch Linux + archiso. Desktop: KDE Plasma con layout Windows 11. Target: chi passa da Windows 11 a Linux, anche su PC con 4 GB di RAM.

1. Panoramica e visione

## Cos'è TushiOS

TushiOS è una distribuzione Linux derivata da Arch Linux, costruita con lo strumento ufficiale `archiso`. Offre un desktop KDE Plasma configurato per somigliare a Windows 11, un installer grafico e un sistema già pronto all'uso: si accende, si riconosce il desktop, si lavora.

Missione: rendere il passaggio da Windows 11 a Linux semplice e senza terminale. Chi arriva da Windows deve ritrovare barra delle applicazioni, menu Start, icone e finestre nel posto in cui se le aspetta.

## Obiettivi concreti

- Desktop familiare: KDE Plasma con barra centrata in basso, angoli arrotondati, menu Start moderno, tema e icon pack puliti.
- Zero terminale: aggiornamenti, installazione di app e impostazioni di base si fanno da interfaccia grafica.
- Hardware trasversale: dallo stesso su PC vecchi con 4 GB di RAM e su macchine recenti con GPU dedicata.
- Software pronto: Firefox, LibreOffice (default `.docx`, `.xlsx`, `.pptx`), VLC, GIMP, Flatpak con Flathub integrato in Discover.
- Rete, audio e sicurezza: NetworkManager, PipeWire, firewall `ufw` attivo di serie.
- Memoria: `zram-generator` attivo, così 4 GB di RAM bastano per navigare, scrivere e guardare video.
- Installazione: Calamares con scelta di lingua, disco, utente e password.
- Stabilità: kernel `linux-lts` come default, con `linux` disponibile per chi vuole l'ultimissimo kernel.

## Punti di forza

- Base Arch: pacchetti aggiornati, AUR, ecosistema enorme e documentazione ottima (Arch Wiki).
- KDE Plasma: moderno, leggero il giusto, personalizzabile al millimetro, ottimo supporto Wayland.
- Flatpak: app sempre aggiornate e isolate dal sistema, senza toccare i pacchetti di base.
- Esperienza pronta: tema, layout, programmi e impostazioni sono già impostati. L'utente nuovo non deve configurare nulla.

## Cosa la distingue da una normale Arch Linux

- Arch normale: installazione manuale, configurazione da riga di comando, nessun tema, nessun programma preinstallato, utente che deve leggere la wiki per ogni passo.
- TushiOS: ISO live avviabile e installabile, layout Windows 11 già pronto, programmi scelti e configurati, aggiornamenti guidati con snapshot e ripristino, benvenuto per i nuovi utenti.
- TushiOS resta Arch sotto il cofano: chi vuole imparare può usare `pacman`, l'AUR e la Arch Wiki come su qualsiasi Arch.

## Principi guida

- Stabilità prima della novità: kernel LTS, snapshot prima di ogni aggiornamento, rollback facile.
- Tutto quello che si può fare col terminale deve avere un equivalente grafico in TushiOS.
- Niente loghi o risorse Microsoft: l'aspetto si ispira a Windows 11 con tema, icone e widget liberi.
- Ogni personalizzazione vive in file versionati nel repository, così la ISO è riproducibile.

## Non obiettivi della versione 1

- Gaming competitivo con anti-cheat che rifiuta Linux.
- Supporto aziendale o certificazioni.
- Ambienti desktop alternativi (GNOME, Xfce) o altri bootloader oltre a GRUB e systemd-boot.

1. Architettura del progetto su archiso

## Struttura del repository

Un solo repository git, con la ISO in `iso/` e i pacchetti TushiOS in `packages/`.

`tushios/` → `iso/` (profilo archiso: `profiledef.sh`, `packages.x86_64`, `pacman.conf`, `airootfs/`, `efiboot/`, `syslinux/`), `packages/` (PKGBUILD: `tushios-branding`, `tushios-welcome`, `tushios-updater`, `tushios-calamares-config`), `repo/` (repo locale dei pacchetti TushiOS), `scripts/` (`build.sh`, `test-vm.sh`, `release.sh`), `docs/` (questa documentazione).

## File principali di archiso

- `profiledef.sh`: nome e etichetta ISO (`iso_name`, `iso_label` tipo `TUSHIOS_2026_01`), publisher, `install_dir=arch`, `bootmodes` (uefi.grub + bios.syslinux), `airootfs_image_type=squashfs`, compressione (`airootfs_image_tool_options` con `zstd`), permessi speciali.
- `packages.x86_64`: elenco esatto dei pacchetti da installare nella live e nel sistema installato.
- `pacman.conf`: repo `core`, `extra`, `multilib` (solo se serve), repo locale `[tushios]` con `SigLevel = Required` e `Server = file:///repo`.
- `airootfs/`: è la radice del sistema live. Tutto quello che metti qui finisce nell'ISO. Esempio: `airootfs/etc/skel/`, `airootfs/etc/systemd/system/`, `airootfs/usr/local/bin/tushios-update`.
- `efiboot/` e `syslinux/`: voci di avvio, timeout, logo, parametri kernel (`quiet splash` o `quiet loglevel=3`).

## Pacchetti della ISO (base consigliata)

- Base: `base`, `linux-lts`, `linux-lts-headers`, `linux-firmware`, `intel-ucode`, `amd-ucode`, `mkinitcpio`, `grub`, `efibootmgr`, `os-prober`, `btrfs-progs`, `dosfstools`, `exfatprogs`, `ntfs-3g`.
- Grafica: `plasma-meta` (o gruppo essenziale: `plasma-desktop`, `plasma-workspace`, `kwin`, `sddm`, `systemsettings`, `dolphin`, `konsole`, `kde-cli-tools`, `breeze`, `breeze-gtk`), `sddm-kcm`, `kde-gtk-config`, `qt6-wayland`, `xorg-xwayland`.
- Tema: `kvantum`, `sweet-kde` o tema scelto (es. `win11os-kde` da AUR, pacchettizzato in locale), icon pack (es. `papirus-icon-theme` o `win11-icon-theme` da AUR), font (`noto-fonts`, `ttf-liberation`, `ttf-dejavu`, `ttf-inter`).
- Programmi: `firefox`, `libreoffice-fresh`, `libreoffice-qt6` o `libreoffice-still`, `vlc`, `gimp`, `gwenview`, `okular`, `ark`, `spectacle`, `kate`, `pavucontrol`, `print-manager`, `system-config-printer`.
- Sistema: `networkmanager`, `network-manager-applet`, `pipewire`, `pipewire-pulse`, `pipewire-alsa`, `wireplumber`, `zram-generator`, `ufw`, `gufw`, `flatpak`, `discover`, `discover-flatpak-backend` (o `plasma-discover` con backend), `packagekit-qt6`, `baobab` o `filelight`, `gnome-disk-utility` (opzionale).
- Multimedia/codec: `ffmpeg`, `gst-plugins-good`, `gst-plugins-bad`, `gst-plugins-ugly`, `gst-libav`, `alsa-utils`.
- Installer: `calamares`, `calamares-branding` (può essere la ISO stessa), `squashfs-tools`, `arch-install-scripts`.
- Servizi live: `reflector`, `bluez`, `bluez-utils`, `openssh`, `sudo`, `polkit-kde-agent`.

## Gestione di /etc/skel

`/etc/skel` è la cartella modello copiata al nuovo utente (la usa Calamares). Per un look Windows 11 perfetto si prepara un utente di prova in una VM, si configura il desktop a mano, poi si copiano i file in `airootfs/etc/skel/`.

- `.config/plasma-org.kde.plasma.desktop-appletsrc`: contiene il layout della barra (pannello in basso, allineamento centrale, widget: menu Start, Task Manager a icone, tray, orologio).
- `.config/kdeglobals`, `.config/kwinrc`, `.config/kglobalshortcutsrc`, `.config/plasmarc`, `.config/kdecustomcolors`: tema colori, angoli arrotondati, effetti finestre (blur, ombre).
- `.config/gtk-3.0/settings.ini` e `.config/gtk-4.0/settings.ini`: tema per app GTK (Firefox, GIMP) coerente con KDE.
- `.config/libreoffice/4/user/registrymodifications.xcu`: formato predefinito dei documenti impostato su Office Open XML (docx/xlsx/pptx).
- `.config/autostart/`: avvio automatico di benvenuto/aggiornamento al primo login.
- `.bashrc`, `.profile`: alias utili, prompt neutro, niente comandi che spaventano.

Attenzione: non mettere credenziali o chiavi in skel. I file in skel diventano proprietà dell'utente al primo login.

## Script di build e hook

`customize_airootfs.sh` è deprecato in archiso recente: meglio evitare lavoro pesante in quel file. Le configurazioni stanno già in `airootfs/`. I servizi si abilitano creando i link in `airootfs/etc/systemd/system/multi-user.target.wants/` (per esempio `ufw.service`, `NetworkManager.service`, `sddm.service`, `flatpak-system-helper.service`).

- `scripts/build.sh`: controlla dipendenze (`archiso`), pulisce `workdir`, lancia `mkarchiso -v -w workdir -o out/ iso/`.
- `scripts/repo.sh`: rigenera il database del repo locale con `repo-add repo/tushios.db.tar.gz repo/*.pkg.tar.zst`.
- `scripts/test-vm.sh`: avvia QEMU con la ISO e 4 GB di RAM (`qemu-system-x86_64 -m 4096 -enable-kvm -cdrom out/tushios-*.iso`).
- `etc/calamares/`: configurazione installer in `airootfs/etc/calamares/` (modules, settings, branding), con bootloader GRUB, partizionamento consigliato Btrfs con subvolumi e swap via zram.

1. To-Do list e roadmap per fasi

Ogni task ha un risultato verificabile. Spuntare solo quando il risultato è visibile.

## Fase 0: preparazione dell'ambiente

- [ ] Installare Arch Linux (o usare una VM Arch) come macchina di sviluppo e build.
- [ ] Installare i pacchetti `archiso`, `git`, `base-devel`, `qemu-full`, `edk2-ovmf`, `libvirt` (o GNOME Boxes/VirtualBox).
- [ ] Creare il repository `tushios` con `git init`, `.gitignore` per `workdir/`, `out/` e `repo/*.pkg.tar.zst`.
- [ ] Generare una coppia di chiavi GPG per firmare i pacchetti TushiOS (`tushios@progetto`).
- [ ] Scrivere `README.md` con i comandi di build e test e `scripts/build.sh`.

## Fase 1: base e pacchetti

- [ ] Copiare il profilo `releng` di archiso come base e rinominarlo `tushios`.
- [ ] Modificare `profiledef.sh`: `iso_name=tushios`, `iso_label=TUSHIOS_YYYY_MM`, `iso_publisher`, bootmodes UEFI + BIOS, `install_dir=arch`.
- [ ] Scrivere `packages.x86_64` con base, kernel LTS, firmware, Plasma, programmi e installer (vedi sezione 2).
- [ ] Configurare `pacman.conf` con i repo Arch, `[tushios]` locale e `Color`/`ILoveCandy` opzionali.
- [ ] Creare un utente live `tushios` con password vuota, sudo senza password per l'utente live (`/etc/sudoers.d/` solo nell'airootfs).
- [ ] Prima build con `mkarchiso`: la ISO si avvia in QEMU con 4 GB di RAM e arriva al desktop.
- [ ] Verificare audio (PipeWire), rete (NetworkManager), Discover con Flatpak, ufw attivo (`systemctl status ufw`).

## Fase 2: aspetto Windows 11 e /etc/skel

- [ ] Scegliere tema Plasma, tema Kvantum, icon pack e font, verificando le licenze.
- [ ] Scegliere un menu Start stile Windows 11 (widget Plasma affidabile o pacchetto da AUR pacchettizzato nel repo locale).
- [ ] Configurare in VM la barra in basso centrata, trasparenza, angoli arrotondati, orologio, tray, sfondo predefinito TushiOS.
- [ ] Impostare il tema di SDDM (schermata di login) coerente con il desktop.
- [ ] Copiare `.config/plasma-org.kde.plasma.desktop-appletsrc`, `kdeglobals`, `kwinrc`, `plasmarc`, `gtk-3.0/settings.ini` in `airootfs/etc/skel/.config/`.
- [ ] Impostare LibreOffice sui formati Office Open XML in `registrymodifications.xcu` dentro skel.
- [ ] Impostare il locale italiano di default (o chiesto in Calamares) e i fusi orari.
- [ ] Creare la pagina di benvenuto TushiOS con scorciatoie: aggiorna, installa app, aiuto.

## Fase 3: automazioni e sicurezza

- [ ] Attivare `ufw` di default (deny incoming, allow outgoing) e aggiungere `gufw` per la gestione grafica.
- [ ] Configurare `zram-generator`: `/etc/systemd/zram-generator.conf` con `zram-size = min(ram / 2, 4096)`, `compression-algorithm = zstd`.
- [ ] Configurare snapshot Btrfs automatici prima di ogni aggiornamento (`snapper`, `snap-pac`, `grub-btrfs`).
- [ ] Creare `tushios-update`: controlla aggiornamenti, crea snapshot, esegue `pacman -Syu`, aggiorna Flatpak, mostra esito in finestra grafica.
- [ ] Aggiungere notifiche di aggiornamento e un widget/pulsante nel menu Start.
- [ ] Abilitare Flathub al primo avvio (`flatpak remote-add --if-not-exists flathub`) e verificarne la comparsa in Discover.
- [ ] Impostare `ufw` e `NetworkManager` abilitati in `multi-user.target.wants`, `sddm` in `graphical.target.wants`.

## Fase 4: installer grafico

- [ ] Pacchettizzare Calamares con branding TushiOS (logo, sfondo, colori).
- [ ] Configurare `settings.conf`: sequenza welcome, locale, keyboard, partition, users, summary, install, finished.
- [ ] Configurare partizionamento: Btrfs con subvolumi `@`, `@home`, `@snapshots`, `@var_log`; ext4 come alternativa.
- [ ] Configurare bootloader GRUB su UEFI e BIOS, con `os-prober` per rilevare Windows.
- [ ] Far copiare a Calamares `/etc/skel` nel nuovo utente e abilitare i servizi nel sistema installato.
- [ ] Aggiungere un'icona solo sulla live, e un launcher che avvia Calamares dopo il login live.

## Fase 5: test in VM e rilascio ISO

- [ ] Matrice di test: QEMU UEFI, QEMU BIOS, VirtualBox, 4 GB RAM, 8 GB RAM, disco 20 GB e 60 GB.
- [ ] Test di installazione completa: live, Calamares, riavvio, login, desktop, audio, Wi-Fi, Firefox, LibreOffice, VLC, Discover.
- [ ] Test upgrade: snapshot creato, `tushios-update` riuscito, rollback funzionante.
- [ ] Test su hardware fisico (laptop e un PC con 4 GB di RAM e scheda Wi-Fi reale).
- [ ] Ridurre e controllare il peso ISO; rimuovere cache, log e pacchetti inutili.
- [ ] Generare SHA256 e firma GPG della ISO; scrivere note di rilascio e guida rapida `docs/quickstart.md`.
- [ ] Pubblicare ISO, checksum e sorgenti; etichettare la versione (es. `v0.1-alpha`).

1. Criticità e soluzioni

## Aggiornamenti rolling su un sistema per neofiti

Rischio: un aggiornamento parziale o un pacchetto rotto può lasciare il desktop inutilizzabile, e un utente Windows non sa ripararlo da terminale.

- Mai aggiornamenti parziali: `tushios-update` esegue prima `pacman -Syu` completo e poi `flatpak update`, mai `-Sy` da solo.
- Btrfs con `snapper` + `snap-pac`: ogni `pacman -Syu` crea uno snapshot pre e post. Se il sistema non parte, il menu GRUB (con `grub-btrfs`) mostra gli snapshot e si ripristina in due click.
- Kernel `linux-lts` come default: meno regressioni, e l'utente può scegliere `linux` dalle Opzioni avanzate se vuole.
- Aggiornamenti consigliati, mai forzati: notifica periodica, l'utente decide quando. Mostrare changelog leggibile e avvisi importanti (es. riavvio richiesto dopo aggiornamento kernel o KDE).
- Evitare AUR e `pamac`: riskosi su Arch. Per i pochi pacchetti TushiOS usare il repo `[tushios]` firmato e aggiornato da noi.
- Testare ogni aggiornamento KDE/Plasma prima del rilascio in VM con 4 GB di RAM e snapshots abilitati.

## Driver NVIDIA, Wi-Fi e firmware

- Wi-Fi: `linux-firmware` include quasi tutto (Intel, Realtek, Broadcom recenti). Per schede problematiche includere anche `linux-firmware-nvidia`, `broadcom-wl` solo come fallback etichettato.
- NVIDIA: non installarlo di default. Offrire `nvidia-open` (o `nvidia-open-lts`) dal benvenuto/struttura nel repo TushiOS, oppure in Calamares come opzione. In caso di adeguato hardware: `nvidia-dkms` non serve con kernel LTS fisso.
- NVIDIA con Wayland: mantenere X11 come sessione pronta nel menu di SDDM (Plasma X11) come rete di sicurezza.
- Firmware mancante: mostrare nella pagina di benvenuto un link alla pagina Arch Wiki sui firmware e un comando grafico `journalctl -b | grep firmware` per capire cosa manca.
- Secure Boot: non necessario per la v1. Documentare come firmare con `sbctl` per chi lo vuole.

## Peso della ISO

- Target realistico: 2,5–3,5 GB. Oltre, l'ISO è lenta da scaricare e da masterizzare.
- Usare `plasma-meta` solo con i pacchetti essenziali, non l'intero gruppo `kde-applications`. Evitare `calligra`, `kdenlive`, `krita` e simili.
- niente app Flatpak preinstallate: solo Flatpak e Flathub pronti all'uso, le app si scaricano dopo.
- Squashfs con `zstd` livello che bilancia dimensione e velocità di avvio (es. `zstd -Xcompression-level 15`). Evitare `-Xbcj x86` se il tempo di boot aumenta troppo.
- Pulire `/var/cache/pacman/pkg` e i log nel profilo, non includere traduzioni inutili (tenere almeno it, en).

## Somiglianza a Windows 11 senza dipendere da widget esterni

- Usare applet e temi inclusi in Plasma e quelli pacchettizzati nel repo TushiOS, non pacchetti da AUR a runtime.
- Dopo ogni nuova versione di Plasma testare il layout: i file in `/etc/skel` possono cambiare formato. Tenere uno script che ripristina il layout se il widget si rompe.
- Nessuna risorsa Microsoft protetta (font Segoe, loghi, sfondi): usare font liberi simili (Inter, Noto, Liberation) e grafica originale TushiOS.

## Sicurezza e gestione dei privilegi

- Non usare `firewalld` se si sceglie `ufw`: conflitti. Ufw attivo con profilo `default deny incoming`, `allow outgoing`.
- Niente password per l'utente live, ma password vera per il sistema installato: Calamares deve impedire utenti senza password e non loggare come root.

Firmare pacchetti e ISO, pubblicare SHA256. Conservare la chiave privata GPG fuori dal CI, in backup offline.

## 4 GB di RAM e prestazioni

- `zram-generator` attivo con zstd: `zram-size = min(ram / 2, 4096)`; verificarne il funzionamento con `zramctl`.
- Spegnere l'indicizzazione Baloo su PC lenti: installare solo `baloo-widgets` senza il servizio, o impostare la ricerca file solo per la cartella Home.
- Effetti KDE: blur e trasparenze moderati; predefiniti leggeri su 4 GB, con uno script che rileva la RAM e propone il profilo.
- Evitare snapd, servizi di telemetria e aggiornamenti continui in background.

## Calamares e installazione

- Problemi comuni: bootloader UEFI con /boot/efi da 300 MB, partizionamento Btrfs con subvolumi che Calamares non smonta. Preparare un file di layout e testare su dischi virtuali da 20 e 60 GB.
- Se il disco ha Windows: `os-prober` attivo in `/etc/default/grub`, e avviso di non cancellarlo durante il partizionamento.
- Hardware troppo vecchio per Wayland o GPU antiche: offrire la sessione X11 di Plasma nel menu di login.

## Rischi di progetto

- Obiettivo troppo ampio: la v1 deve uscire con pochi elementi fatti bene (live, Plasma, Calamares, repo TushiOS, aggiornamenti con snapshot). Il resto viene dopo.
- Documentazione separata dal codice: tenere questa pagina e `docs/` nel repo aggiornati a ogni versione.
- Nessun team: automatizzare tutto con `build.sh` e test VM ripetibili, così una build nuova costa un comando.
