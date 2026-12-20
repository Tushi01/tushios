# AUDIT A1 — Profilo archiso + airootfs (escluso skel/firefox)

Workstream A1, 2026-12-19. Perimetro di scrittura rispettato:
`iso/profiledef.sh`, `iso/pacman.conf`, `iso/bootstrap_packages.x86_64`,
`iso/grub/**`, `iso/syslinux/**`, `iso/airootfs/**` escluso
`etc/skel/**` e `etc/firefox/**`, più questo report.
`iso/packages.x86_64`, Calamares, branding, skel: solo letti.
Nessuna build, nessun commit. Riferimenti: spec Notion, QA-NOTES,
README-profile, documentazione archiso/mkinitcpio-archiso corrente
(README.profile, README.bootparams), ArchWiki archiso/SDDM.

Fatto strutturale che governa metà dei finding: **mkarchiso copia
`airootfs/` prima di pacstrap, senza preservare owner/modi** (file 644,
directory 755, tutto root; eccezioni solo via `file_permissions`), e i
file airootfs che coincidono con file di pacchetto sopravvivono solo se
sono *backup file* del pacchetto, altrimenti vengono sovrascritti.
Inoltre **`iso/pacman.conf` è solo di build e non finisce nella live**.

## Problemi trovati e fix applicati

### Critici / bloccanti

1. **Repo locale [tushios] irraggiungibile in build.**
   `iso/pacman.conf` aveva `Server = file:///repo`, ma nel chroot di
   build il repo è bindato in `/mnt/tushios/` (sottocartelle `iso`,
   `packages`, `repo`, …: vedi `docs/BUILD-ENV.md`), quindi `/repo`
   non esiste e mkarchiso fallirebbe sul blocco calamares/tushios-*.
   Fix: `Server = file:///mnt/tushios/repo`, commenti aggiornati con
   il percorso nel chroot e l'avvertenza per build fuori chroot.
   `SigLevel = Optional TrustAll` resta, solo in build (QA R3).

2. **`pkexec calamares` chiedeva una password inesistente (finding A4).**
   Nessuna regola polkit in live: icona desktop (skel) e welcome
   lanciano `pkexec calamares`, azione di default `auth_admin`, ma
   l'utente live ha password vuota → installer irraggiungibile da GUI.
   Fix: nuovo `airootfs/etc/polkit-1/rules.d/49-tushios-live.rules`,
   live-only, concede `YES` senza password solo per l'azione
   `com.github.calamares.calamares.pkexec.run` (id verificato sulla
   policy upstream Calamares) a utente `tushios`/gruppo `wheel`, con
   fallback ristretto a `org.freedesktop.policykit.exec` +
   programma `/usr/bin/calamares` per build Calamares senza propria
   azione. Niente pkexec generico. Il postinstall Calamares rimuove
   già `49-tushios-live.rules` dall'installato (verificato nel file).
   Sintassi JS verificata con `node --check`.

3. **Gruppo `autologin` referenziato ma inesistente (finding A4).**
   `users.conf` Calamares dichiara `autologinGroup: autologin`, ma
   `airootfs/etc/group` non lo aveva. Fix: aggiunto
   `autologin:x:1001:tushios` in `etc/group` e riga corrispondente in
   `etc/gshadow`. L'autologin SDDM live non richiede il gruppo (è
   configurazione SDDM), ma ora riferimento Calamares, gruppo e
   appartenenza dell'utente live sono coerenti; nell'installato il
   gruppo esiste già se l'utente sceglie l'autologin
   (`setAutoLogin: false` resta il default). GID 1001: primo libero
   dopo `tushios` 1000, nessun duplicato (verificato).

4. **Live/installato senza pacman.conf TushiOS e senza mirror.**
   Il pacman.conf di profilo non viene copiato nella live: senza
   intervento, live e installato avrebbero il default Arch
   (multilib commentato) e il mirrorlist del pacchetto
   `pacman-mirrorlist` con **tutti i server commentati** → nessun
   server, `tushios-update` rotto out-of-the-box. `reflector` era in
   `packages.x86_64` ma non abilitato.
   Fix: nuovi `airootfs/etc/pacman.conf` (core/extra/**multilib**,
   `SigLevel = Required DatabaseOptional`, blocco `[tushios]`
   commentato con istruzioni produzione: HTTPS + `Required`, mai
   TrustAll/file locale in un sistema distribuito),
   `airootfs/etc/pacman.d/mirrorlist` (geo mirror ufficiale Arch;
   è backup file, sopravvive a pacstrap) e
   `airootfs/etc/xdg/reflector/reflector.conf`, più symlink
   `multi-user.target.wants/reflector.service` → unit del pacchetto
   `reflector` (pattern releng). Se la rete non è pronta reflector
   fallisce senza toccare il mirrorlist geo: nessun blocco al boot.

5. **Overlay live troppo piccolo: `cow_spacesize` assente.**
   Default archiso 256M: con locale-gen, cache browser, journal e
   home, una live desktop lo riempie in minuti. Fix: aggiunto
   `cow_spacesize=2G` a entrambe le voci GRUB e Syslinux (parametri
   ora identici, verificati). 2G è un tetto tmpfs, non
   un'allocazione; scelto sotto i 4G di releng per il target 4 GB RAM.
   `copytoram=no` già presente e corretto: il default archiso `auto`
   copierebbe lo squashfs in RAM su macchine con RAM abbondante.

6. **Hook mkinitcpio PXE senza i pacchetti che richiedono.**
   `airootfs/etc/mkinitcpio.conf.d/tushios.conf` includeva
   `archiso_pxe_common/nbd/http/nfs`, ma la v1 non ha boot PXE
   (niente pxelinux, buildmodes solo `iso`) e `nbd` /
   `mkinitcpio-nfs-utils` non sono in `packages.x86_64`: mkinitcpio
   fallirebbe in build cercando `nbd-client`/`nfsmount`.
   Fix: rimossi gli hook PXE; restano `archiso`, `archiso_loop_mnt`,
   `memdisk`. Commento aggiornato anche su microcode (vedi sotto) e
   assenza deliberata di `autodetect` (live su hardware arbitrario).

7. **Firstboot: Flathub bloccava il login e dipendeva da rete non garantita.**
   `tushios-firstboot.service` era `Before=display-manager` e
   `Wants/After=network-online.target`, ma senza
   `NetworkManager-wait-online` abilitato quel target non garantisce
   connettività: il `flatpak remote-add` poteva fallire (Flathub
   assente in Discover per tutta la sessione live) o ritardare
   l'autologin fino al timeout.
   Fix: separazione in due servizi sullo stesso script.
   `tushios-firstboot` (locale + home live, `Before` SDDM, marker)
   senza dipendenze di rete; nuovo `tushios-flathub.service` +
   symlink in `multi-user.target.wants` che esegue
   `tushios-firstboot flathub` in parallelo al login: esce subito se
   il remote esiste, altrimenti aspetta una rotta di default fino a
   ~60 s e aggiunge Flathub; offline rimanda al prossimo avvio senza
   errori. `bash -n` OK su script e `profiledef.sh`.

### Coerenza / minori

8. **Branding os-release assente in airootfs.** Solo `etc/lsb-release`
   (contenuto identico a quello del branding, verificato).
   `tushios-branding` installa `/usr/lib/os-release` in conflitto col
   pacchetto `filesystem` (QA R5). Fix parziale nel mio perimetro:
   nuovo `airootfs/etc/os-release` (ha precedenza su `/usr/lib/`),
   valori allineati al branding, senza gli URL `example.org`
   placeholder. Non risolve il conflitto di pacchetto in pacstrap:
   quello resta da chiudere nel branding/build (vedi dubbi).

9. **`file_permissions` incompleti e commenti stantii in profiledef.**
   Aggiunti `/etc/ufw/user.rules` e `user6.rules` a `0:0:640` (modo
   pacchetto; con la copia airootfs 644 sarebbero world-readable).
   Riscritto il commento: copia pre-pacstrap senza modi, backup file,
   percorsi che devono esistere nel filesystem finale. `shadow`/
   `gshadow` a 600 invece dei 400 releng: scelta deliberata e ora
   documentata (root può scrivere password in live; illeggibili agli
   utenti). Sudoers 440, dir 750, home live 1000:1000:750,
   firstboot 755: già corretti.

10. **Commenti incoerenti corretti:** `grub.cfg` diceva di rimuovere
    le righe ucode "se si passa all'hook microcode" ma l'hook è già
    attivo (doppia applicazione innocua, schema releng: commento
    riscritto); `10-tushios-live.conf` citava fallback Plasma X11
    inesistente su Plasma 6.8 e dubbio su xorg-server (sddm dipende
    direttamente da `xorg-server`+`xorg-xauth` su Arch: greeter Xorg
    garantito, sessione Wayland); `etc/default/grub` citava
    `efiboot/` che non esiste (UEFI = GRUB); `iso/pacman.conf`
    chiarito build-only + mirrorlist del chroot deve avere un server
    attivo.

11. **Stampa in live:** `cups` in pacchetti ma nessuna unit abilitata
    in airootfs (nell'installato ci pensa services-systemd). Fix:
    symlink `sockets.target.wants/cups.socket` → unit del pacchetto
    `cups`, attivazione su richiesta senza demone sempre attivo.

## Fix A1b — residui airootfs (2026-12-19, secondo passaggio)

Perimetro: solo `iso/airootfs/**` escluso `etc/skel/**`, più questo
report. `packages.x86_64`, updater e postinstall Calamares solo letti.

12. **Polkit live estesa oltre Calamares (dubbio 3, risolto).**
    `49-tushios-live.rules` concede ora `YES` senza password, solo a
    utente `tushios`/wheel in sessione locale attiva, a un elenco chiuso
    di azioni amministrative note dello stack installato: Calamares
    (`com.github.calamares.calamares.pkexec.run`), Gufw
    (`com.ubuntu.pkexec.gufw`, id policy upstream), tushios-update
    (`org.tushios.update` — id reale singolare in
    `packages/tushios-updater/files/org.tushios.update.policy`, più
    prefisso `org.tushios.update.` per azioni future), e i namespace
    NetworkManager, udisks2, Flatpak, fwupd, cupspkhelper, accounts,
    timedate1, hostname1, locale1, login1, `org.kde.kcontrol.*`.
    Scelta documentata nel file: niente YES indiscriminato (anche se
    sudo NOPASSWD live rende l'utente già amministratore di fatto):
    pkexec generico resta `auth_admin`, con fallback solo per programmi
    noti (`calamares`, `gufw`, `tushios-update`, `btrfs-assistant`);
    fuori anche `org.freedesktop.systemd1.*`. Live-only verificato:
    postinstall passo 1b rimuove `49-tushios-live.rules` dall'installato,
    dove l'utente ha una password vera. Validazione: `node --check`
    (via copia `.js`, node rifiuta l'estensione `.rules`) + harness node
    con mock polkit, 13/13 casi (allowlist, pkexec arbitrario negato,
    utente non-wheel e sessione inattiva negati).

13. **grub-btrfsd abilitato con guardie (dubbio 2, risolto).**
    `grub-btrfs` è in `packages.x86_64` e `inotify-tools` ora c'è
    (aggiunto da A2 come optdepend per il demone: nessuna riserva).
    Symlink `multi-user.target.wants/grub-btrfsd.service` →
    `/usr/lib/systemd/system/grub-btrfsd.service` (nome unit upstream
    confermato; default upstream `grub-btrfsd --syslog /.snapshots`,
    layout snapper). Drop-in `grub-btrfsd.service.d/10-tushios.conf`
    con `ConditionPathExists=/.snapshots` (+ `inotifywait` come rete di
    sicurezza): in live e su installato ext4/xfs il demone viene saltato
    in silenzio invece di fallire in loop; su installato Btrfs parte e
    aggiorna il menu GRUB a ogni snapshot. Da verificare in VM:
    `systemctl cat grub-btrfsd` (ExecStart reale del pacchetto Arch).

14. **Timer snapper abilitati con guardia config (nota A2).**
    `snapper` e `snap-pac` sono in lista. Symlink in
    `timers.target.wants/` per `snapper-timeline.timer` e
    `snapper-cleanup.timer`, con drop-in sui rispettivi `.service`
    (`ConditionPathExists=/etc/snapper/configs/root`): in live e su
    ext4/xfs i servizi vengono saltati, non falliscono a ogni scadenza.
    La config `root` NON è un gap: la crea il postinstall Calamares
    (passo 8, solo root Btrfs, da template snapper con
    `SUBVOLUME="/"`, più `SNAPPER_CONFIGS="root"` in `/etc/conf.d/snapper`
    e enable dei timer; services-systemd li abilita a sua volta). I
    symlink airootfs sono ridondanza deliberata se uno dei due percorsi
    Calamares cambiasse. Da verificare al primo boot installato Btrfs:
    `snapper -c root list`.

15. **Reflector: live al boot, installato settimanale (dubbio 4, risolto).**
    Rimossa l'abilitazione di `reflector.service` a ogni boot (finiva
    anche nell'installato via unpackfs: riscrittura continua del
    mirrorlist, fallimenti silenziosi offline). Ora: nuova unit
    `tushios-reflector-live.service` (oneshot best-effort,
    `ConditionKernelCommandLine=archisolabel`, presente solo nella
    cmdline ISO GRUB/Syslinux) per la live, e symlink
    `timers.target.wants/reflector.timer` → timer settimanale del
    pacchetto reflector (Persistent + RandomizedDelaySec upstream) per
    l'installato. Unit separata perché una condizione in drop-in su
    `reflector.service` bloccherebbe anche le attivazioni da timer.
    Per utenti neofiti: mirror freschi senza churn a ogni avvio; se la
    rete non è pronta (Wi-Fi live da collegare a mano) resta il geo
    mirror, nessun blocco e nessuna unit failed (`ExecStart=-...`,
    output nel journal). Commenti aggiornati in
    `etc/xdg/reflector/reflector.conf` e `etc/pacman.d/mirrorlist`.
    `systemd-analyze verify` sulla nuova unit: nessun errore sulla unit
    (solo warning su timer dell'host di build).

16. **Cups socket verificato (nota A2).** Il symlink
    `sockets.target.wants/cups.socket` →
    `/usr/lib/systemd/system/cups.socket` esiste davvero in airootfs
    (fix 11 confermato su disco).


## Verificato OK (nessun fix)

- **profiledef.sh**: `iso_name/label` (`TUSHIOS_YYYY_MM`, ≤32 char),
  `install_dir=arch`, `buildmodes=('iso')`,
  `bootmodes=('bios.syslinux' 'uefi.grub')` nomi correnti archiso,
  squashfs zstd livello 15 `-b 1M`, `pacman_conf` coerente.
  `bootstrap_packages.x86_64` (base + arch-install-scripts) allineato
  a releng, inutilizzato finché buildmodes è solo `iso`.
- **Bootloader**: kernel `vmlinuz-linux-lts` /
  `initramfs-linux-lts.img` ovunque, placeholder
  `%ARCHISO_LABEL%/%INSTALL_DIR%/%ARCH%`, microcode intel+amd come
  initrd separati in entrambi, timeout 5 s entrambi, voci
  `nomodeset`, Memtest86+ UEFI/BIOS (pacchetti `memtest86+-efi`/
  `memtest86+` presenti), fwsetup, chain su disco esistente.
  `syslinux.cfg` diretto su `archiso_sys.cfg` senza PXE: coerente.
- **Preset mkinitcpio** `linux-lts.preset`: solo `default`, niente
  fallback in live (il fallback finirebbe nell'ISO e la appesantirebbe;
  il preset non è di proprietà di pacchetti, sopravvive a pacstrap).
  Nomi immagine coerenti coi bootloader.
- **Utente live**: `passwd` root+tushios 1000, shell bash, home
  `/home/tushios`; `shadow` root bloccato `!`, tushios password vuota
  da spec; `group`/`gshadow` allineati, tushios in wheel, network,
  video, audio, storage, power (+ autologin dopo il fix). I gruppi di
  `defaultGroups` Calamares (wheel/audio/video/storage/optical/
  network/lp/scanner/power) esistono tutti. Gli utenti di sistema dei
  pacchetti (sddm, polkit, cups…) vengono ricreati al boot da
  systemd-sysusers: è lo schema releng, `passwd` minimale è corretto.
- **Sudoers**: `05-tushios-wheel` (%wheel con password, resta
  installato) e `10-tushios-live` (NOPASSWD live-only, rimosso da
  postinstall); entrambi parsati OK con `visudo -cf`.
- **SDDM**: autologin live `User=tushios Session=plasma` (Wayland),
  tema `Current=tushios` coerente col percorso installato dal
  branding (`/usr/share/sddm/themes/tushios`), greeter Xorg con
  layout italiano `etc/X11/xorg.conf.d/00-keyboard.conf`.
- **Servizi abilitati via symlink** (unit → pacchetto in lista):
  NetworkManager→networkmanager, ufw→ufw, bluetooth→bluez,
  flatpak-system-helper→flatpak, sddm+display-manager→sddm,
  systemd-timesyncd→systemd (ridondante col preset, innocuo),
  fstrim.timer→util-linux/base, cups.socket,
  tushios-firstboot/flathub. Dopo A1b anche grub-btrfsd, timer snapper
  e reflector.timer/tushios-reflector-live, tutti con condizioni che
  li rendono inerti dove non servono (live/ext4). Correttamente
  **non** abilitato: sshd (openssh presente ma spento). PipeWire/WirePlumber sono user service da preset di
  pacchetto; ModemManager, fwupd, udisks2, power-profiles-daemon,
  switcheroo-control, polkit sono D-Bus-activated: nessuna enable
  necessaria.
- **ufw**: `ENABLED=yes`, servizio abilitato, policy default
  DROP in / ACCEPT out / DROP forward in `etc/default/ufw`, catene
  utente vuote; `before/after.rules` restano quelle del pacchetto.
- **zram**: `zram-generator.conf` esattamente da spec
  (`min(ram / 2, 4096)`, zstd, priority 100), pacchetto presente,
  nessun servizio da abilitare; sysctl swappiness/page-cluster
  coerenti con zram.
- **Locale/tempo**: `LANG=it_IT.UTF-8`, `locale.gen` it+en (backup
  glibc, sopravvive; firstboot rigenera se manca it_IT),
  `KEYMAP=it`, localtime → Europe/Rome, hostname `tushios` live
  (Calamares imposta `tushios-pc` nell'installato), hosts coerente.
- **NetworkManager**: backend wpa_supplicant di default
  (`wpa_supplicant` in lista), `dhcp=internal`, DNS default scrive
  resolv.conf; nessun conflitto con systemd-resolved (non abilitato).

## Dubbi residui per il coordinatore

1. ~~**Calamares senza modulo `initcpio`**~~ **RISOLTO da A4**:
   postinstall passo 1c sostituisce il drop-in mkinitcpio con hook da
   disco (`base udev microcode modconf kms keyboard keymap consolefont
   block filesystems fsck`, zstd) e lancia `mkinitcpio -P` nel chroot,
   prima di grubcfg/bootloader/packages (mkinitcpio-archiso rimosso
   dopo, a initramfs pronto); fallimento = installazione fallita in
   modo visibile. Residuo minore: il preset resta senza immagine
   fallback anche nell'installato (scelta da confermare, non bloccante).
2. ~~**`grub-btrfsd` non abilitato**~~ **RISOLTO in A1b** (fix 13):
   symlink in airootfs + `ConditionPathExists=/.snapshots`, quindi
   inerte in live/ext4 e attivo su installato Btrfs;
   `inotify-tools` ora in `packages.x86_64` (A2).
3. ~~**Altre azioni polkit in live**~~ **RISOLTO in A1b** (fix 12):
   allowlist chiusa (gufw, tushios-update, namespace desktop noti),
   niente YES indiscriminato, rimossa dal postinstall.
4. ~~**Reflector a ogni avvio anche nell'installato**~~ **RISOLTO in
   A1b** (fix 15): live al boot via unit condizionata alla cmdline ISO,
   installato con `reflector.timer` settimanale.
5. **Repo [tushios] nell'installato commentato**: finché non ci sono
   chiave GPG e hosting HTTPS, i pacchetti tushios-* della ISO non si
   aggiornano via pacman. È il limite noto QA R3, ora esplicito in
   `airootfs/etc/pacman.conf` invece che implicito.
6. **Doppio os-release / conflitto branding**: in lavorazione da
   altro agente (fix del conflitto `tushios-branding` ↔ `filesystem`
   su `/usr/lib/os-release`). Finché non chiude, `airootfs/etc/os-release`
   e quello del branding vanno tenuti sincronizzati (versioni, URL
   reali al posto di example.org).
7. **`archisolabel` vs `archisodevice=UUID=%ARCHISO_UUID%`** (releng
   attuale): tenuto il label da spec/README-profile, funziona anche
   copiando l'ISO su USB con la sua etichetta; rischio residuo:
   collisioni di label o supporti rinominati. Se si passa a UUID,
   cambiare insieme grub.cfg e archiso_sys.cfg.
8. **`cow_spacesize=2G`** vs 4G releng: su macchine con molta RAM la
   live ha overlay più piccolo del solito; su 4 GB è il compromesso
   giusto. Eventuale voce bootloader aggiuntiva "live con overlay
   grande" solo se serve in test.
9. **Marker firstboot copiato live→installato**: se il firstboot è
   riuscito in live, nell'installato viene saltato (locale e home già
   a posto, Flathub ha il suo servizio con controllo proprio):
   comportamento ritenuto corretto, da confermare in VM.
10. **Build chroot**: `/etc/pacman.d/mirrorlist` del chroot deve avere
    almeno un `Server` attivo o mkarchiso fallisce prima ancora del
    repo locale; e la build fuori chroot deve riscrivere
    `file:///mnt/tushios/repo`. Da verificare alla prima build (QA R1/R2).
11. Secure Boot non supportato (spec v1): con `uefi.grub` l'ISO non
    parte su macchine con Secure Boot attivo senza disattivarlo;
    documentarlo nelle note di rilascio/quickstart.
