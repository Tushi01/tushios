# AUDIT A4 — Skel KDE + coerenza Calamares

Data: 2026-12-19. Scope scritto: `iso/airootfs/etc/skel/**`,
`iso/airootfs/etc/firefox/**`, `packages/tushios-calamares-config/**`,
questo file. `iso/packages.x86_64` e `iso/profiledef.sh` solo letti.
Tema reale in lista pacchetti: Breeze + breeze-gtk + breeze-cursors +
Papirus + Inter + JetBrains Mono (kvantum presente ma non usato, vedi
dubbi). `install_dir=arch`, `arch=x86_64`.

Validazioni meccaniche eseguite: JSON policies, XML
registrymodifications.xcu + SVG branding, YAML di settings.conf,
branding.desc e tutti i 15 `modules/*.conf`, parsing INI di tutti i file
skel, chiavi base dei `.desktop`, `bash -n` su postinstall.sh/.bashrc/
.profile, cross-check moduli in sequenza ↔ `.conf` presenti e pacchetti
referenziati ↔ `packages.x86_64`. Tutto OK dopo i fix.

## Problemi trovati e fix applicati

### Critici

1. **Initramfs installato con hook archiso / mai rigenerato.**
   `postinstall.sh` rimuoveva `/etc/mkinitcpio.conf.d/tushios.conf`
   (hook `archiso*` della live) ma nessuno rigenerava l'initramfs nel
   chroot e la sequenza Calamares non ha un modulo initramfs: il sistema
   installato sarebbe partito con l'initramfs live (cerca il supporto
   ISO) o con config incoerente. Fix in `postinstall.sh` (passo 1c):
   scrive drop-in con hook da disco (`base udev microcode modconf kms
   keyboard keymap consolefont block filesystems fsck`, zstd) e lancia
   `mkinitcpio -P`; in caso di fallimento esce con errore (installazione
   fallita visibile > sistema non avviabile). Gira prima di
   grubcfg/bootloader/packages, quindi `mkinitcpio-archiso` viene
   rimosso dopo, a initramfs pronto. Timeout shellprocess 600→900s.

2. **`pkexec calamares` in live senza regola polkit (fix fuori scope).**
   In airootfs non c'è nessuna regola in `/etc/polkit-1/rules.d/`:
   l'utente live `tushios` ha sudo NOPASSWD ma password vuota/bloccata
   e root è bloccato, quindi pkexec (icona `installa-tushios.desktop` e
   pulsante nel welcome) chiede una password inesistente e l'installer
   potrebbe non partire. Nel mio scope: `postinstall.sh` rimuove già
   preventivamente `49-tushios-live.rules`/`10-tushios-live.rules` dal
   sistema installato e il README del pacchetto documenta il problema.
   **Azione richiesta al workstream airootfs**: aggiungere regola polkit
   live-only (wheel senza password per l'azione calamares/pkexec), o
   verificare che il pacchetto calamares fornisca un'azione polkit
   permissiva. Da provare in VM live prima di tutto il resto.

### Skel

3. **Autostart welcome senza `--autostart`.** Lo skel
   `.config/autostart/tushios-welcome.desktop` ha lo stesso basename di
   `/etc/xdg/autostart/tushios-welcome.desktop` del pacchetto
   tushios-welcome e lo maschera (precedenza XDG): con
   `Exec=tushios-welcome` la finestra si sarebbe riaperta a ogni login
   anche sul sistema installato, ignorando "non mostrare più". Fix:
   `Exec=tushios-welcome --autostart` (in live mostra sempre, installato
   rispetta la scelta), con commento esplicativo.
4. **Locale italiano forzato in skel.** `plasma-localerc` (LANG/LC_*=
   it_IT) e `[Translations] LANGUAGE=it` in kdeglobals avrebbero vinto
   sulla lingua scelta in Calamares. La live è già italiana via
   `/etc/locale.conf` di airootfs. Fix: rimosso `plasma-localerc`,
   rimossa la sezione Translations da kdeglobals. Restano cartelle
   utente italiane (`user-dirs.dirs`/`.locale`): scelta di target,
   segnalata nei dubbi.
5. **Font monospace non garantito.** `fixed=Noto Sans Mono` in
   kdeglobals e Konsole: `ttf-jetbrains-mono` è in lista apposta. Fix:
   JetBrains Mono in entrambi.
6. **Icona Start generica.** Kickoff `icon=start-here` → `icon=tushios`
   (logo di tushios-branding in hicolor, pacchetto in lista).
7. **Tray senza luminosità.** Aggiunto `org.kde.plasma.brightness`
   (powerdevil in lista) a `extraItems` del systemtray.
8. **App predefinite assenti.** Creato `.config/mimeapps.list` (Firefox,
   Okular, Gwenview, VLC, Ark, Kate, LibreOffice writer/calc/impress
   per OOXML+legacy, Dolphin per le cartelle): solo desktop-id di
   pacchetti in `packages.x86_64`.
9. **Launcher installer senza rete di sicurezza.** Aggiunto
   `TryExec=calamares` a `installa-tushios.desktop`: se il file
   sopravvive alla rimozione post-install, l'icona non appare.
   `Exec=pkexec calamares` confermato (coerente col welcome), vedi
   punto 2 per il prerequisito polkit.

Verificato senza modifiche: appletsrc (containment folder+panel
`location=4` basso, AppletOrder 3–9 coerente, widget reali Plasma 6:
panelspacer/kickoff/icontasks/systemtray/digitalclock/showdesktop,
launcher icontasks tutti di pacchetti in lista, wallpaper
`/usr/share/backgrounds/tushios/default.svg` fornito da
tushios-branding), kdeglobals BreezeLight/Papirus/Inter/SingleClick=
false, kwinrc effetti leggeri (blur moderato, niente wobbly/magic
lamp, tiling padding 8, decorazione Breeze IAX), gtk-3.0/4.0 Breeze+
Papirus+breeze_cursors+Inter, LibreOffice xcu (filtri OOXML corretti:
MS Word/Excel/PowerPoint 2007 XML, WarnAlienFormat=false, it-IT),
baloofilerc indexing off, kglobalshortcutsrc stile Windows
(Meta, Meta+D/E/L/V, Meta+1..5), dolphinrc/konsolerc, .bashrc/.profile
(alias `aggiorna=tushios-update`), policies.json Firefox valido
(telemetria off, it, no sponsored).

### Calamares

10. **Annullamento durante exec permesso.** `settings.conf`:
    `disable-cancel-during-exec: false` → `true` (annullare a metà
    unpackfs/bootloader lascia un disco rotto).
11. **grubcfg povero rispetto ad airootfs.** Con `overwrite: true`,
    i `defaults` sostituiscono `/etc/default/grub` di airootfs ma
    perdevano `rd.udev.log_level=3`, timeout style, gfxmode/payload,
    preload modules. Fix: defaults allineati 1:1 ad
    `iso/airootfs/etc/default/grub` (+ `GRUB_DISABLE_RECOVERY=false`).
    `GRUB_DISABLE_OS_PROBER=false` già presente: dual-boot Windows OK.
12. **unpackfs copiava cache e log live.** `exclude` ora:
    `home/tushios`, `home/tushios/*`, `var/cache/pacman/pkg/*`,
    `var/log/*`. Path squashfs confermato corretto:
    `/run/archiso/bootmnt/arch/x86_64/airootfs.sfs`
    (install_dir=arch, arch=x86_64 in profiledef.sh).
13. **Pacchetti solo-live non rimossi.** `packages.conf` try_remove
    += `syslinux` (bootloader ISO; installato usa GRUB) e
    `squashfs-tools` (dipendenza installer). Restano calamares +
    tushios-calamares-config in `remove`, mkinitcpio-archiso e
    arch-install-scripts in try_remove (`archiso` try_remove è
    innocuo ma quel pacchetto non è nella live).
14. **postinstall: file copiati da skel restavano di root.**
    `chown -R "$user" "$home/.config"` → `chown -R "$user:" "$home"`
    (.bashrc, Desktop/ ecc. ora modificabili dall'utente).
15. **postinstall: sudoers wheel duplicato.** Scriveva `10-wheel`
    anche se airootfs fornisce già `05-tushios-wheel`. Ora scrive solo
    se nessuna regola `%wheel` esiste.
16. **postinstall: flatpak senza timeout.** `timeout 60` su
    `flatpak remote-add` Flathub: senza rete non appende
    l'installazione fino al timeout shellprocess.
17. **README pacchetto aggiornato** con punti 1, 2 e nota uid (sotto).

Verificato senza modifiche: sequenza moduli reale e completa
(welcome/locale/keyboard/partition/users/summary → partition, mount,
unpackfs, machineid, fstab, locale, keyboard, localecfg, users,
networkcfg, hwclock, services-systemd, shellprocess@postinstall,
grubcfg, bootloader, packages, umount → finished); ogni modulo con
config dedicata ha il suo `.conf` (machineid/mount/summary/umount con
default Calamares, intenzionale); partition ESP 512MiB /boot/efi,
Btrfs @/@home/@snapshots/@var_log, ext4/xfs alternativi, swap none
(zram), nessuna scelta preselezionata; users password forte
obbligatoria (`allowWeakPasswords: false`,
`requireStrongPasswords: true`), `setRootPassword: false`, autologin
non preselezionato, gruppi wheel/audio/video/storage/optical/network/
lp/scanner/power tutti esistenti in airootfs `/etc/group`; bootloader
GRUB UEFI+BIOS, id TushiOS, fallback EFI; services-systemd
sddm/NetworkManager/ufw mandatory + bluetooth/cups/fstrim/snapper
timer; postinstall rimuove sudoers live NOPASSWD, autologin SDDM live,
account live (se esiste altro utente), blocca root, ufw deny-in/
allow-out, zram, skel no-clobber, rimozione launcher installer da
skel e home, Flathub, snapper su Btrfs.

## Dubbi / da verificare in VM (non risolvibili da file)

- **pkexec in live** (punto 2): prerequisito per avviare l'installer.
- **Chiavi Calamares sulla versione pacchettizzata**: `try_remove`
  (packages), `btrfsSubvolumes`/`efiSystemPartitionSize`/
  `initialPartitioningChoice: none` (partition),
  `requireStrongPasswords`/`hostname.template` (users), slideshow
  API 1 con SVG (branding), semantica `exclude` unpackfs. Controllo:
  `calamares -d` in live + session.log.
- **grub.cfg generato su Btrfs**: deve contenere `root=UUID=...` e
  `rootflags=subvol=@`; verificare dopo installazione di prova.
- **uid utente installato = 1001** (live occupa 1000) e nome
  `tushios` non selezionabile in Calamares: cosmetico, documentato in
  postinstall/README. Se si vuole uid 1000 serve rimuovere l'utente
  live prima del modulo users (cambio di sequenza, da testare).
- **Gruppo `autologin`** in users.conf non esiste in airootfs
  `/etc/group`: se l'utente spunta autologin e Calamares non crea il
  gruppo, il modulo users può fallire. SDDM non usa quel gruppo.
  Opzioni: aggiungere il gruppo in airootfs o togliere autologinGroup.
- **Pannello Plasma**: `plasmashellrc` alignment=132 (centro) +
  floating + thickness 48 con spacer espandenti: verificare in VM che
  il pannello sia a tutta larghezza con Start/task centrati e tray a
  destra (lengthMode non impostato, si assume default fill).
- **kvantum installato ma widgetStyle=Breeze**: o si configura un tema
  Kvantum in skel (`~/.config/Kvantum/kvantum.kvconfig` +
  widgetStyle=kvantum) per un look più Win11, o il pacchetto è peso
  morto. Decisione estetica fuori da questo audit; Breeze è coerente
  con breeze-gtk.
- **Cartelle utente italiane forzate** (Scaricati/Documenti/...) anche
  se in Calamares si sceglie un'altra lingua: coerente col target
  italiano, da rivedere se la distro si internazionalizza.
- **kwinrc chiavi legacy** (minimizeanimation, sheet, thumbnailaside,
  [Compositing] X11): ignorate da KWin 6/Wayland, innocue; pulizia
  possibile dopo test in VM con config rigenerata da Plasma 6.8.
  *Aggiornamento 2026-12-20*: pulizia fatta in `ebb799e` (audit
  KWin statico: chiavi Plasma 5/X11 rimosse, ID effetti corretti,
  blur 6→4, `AllowTearing=false`; leve reali in
  `docs/PERF-4GB.md` §4). Restano in kwinrc solo
  `sheetEnabled=false`/`thumbnailasideEnabled=false`.
- **dolphinrc PreviewSettings** elenca thumbnailer non tutti
  installati (blender, appimage, windows exe...): ignorati se assenti.
- **Firefox `DisablePocket`**: policy deprecata nelle versioni
  recenti, ignorata senza errori.
- **Dipendenze orfane post-rimozione calamares** (kpmcore ecc.):
  `packages` con backend pacman rimuove senza `-s` per quanto noto;
  valutare pulizia orfani in postinstall dopo test reale.
- **openssh/reflector/memtest86+ restano nell'installato**: openssh
  senza servizio abilitato; memtest utile in menu GRUB. Scelta
  consapevole, non un difetto.
- **LUKS automatico disabilitato** (`enableLuksAutomatedPartitioning:
  false`): coerente con target neofiti, cryptsetup resta per il
  manuale.

## A4b — Packaging tushios-calamares-config (2026-12-19)

Fix del problema segnalato in AUDIT-A3 (source vuoti, lettura da
`$startdir/src/` con collisione con la `$srcdir` di makepkg), stesso
modello di tushios-updater/branding. Scope: solo
`packages/tushios-calamares-config/**` + questo file.

- **Rename `src/` → `files/`** (albero `files/etc/calamares/...`
  invariato): makepkg non può più svuotare i sorgenti versionati.
- **PKGBUILD riscritto**: `source=()` completo, 24 file con sintassi
  `nome::files/...` (basename univoci) + `README.md`, `sha256sums`
  reali per tutti (niente SKIP), `package()` installa solo da
  `$srcdir` con `install -Dm644/755` nei path `/etc/calamares/...`
  (settings, 16 moduli, scripts/postinstall.sh 755, branding/tushios)
  + doc in `/usr/share/doc/$pkgname/`. Il pacchetto si builda copiando
  la sola cartella fuori dal monorepo. `pkgver=0.1.0`,
  `license=('GPL-3.0-or-later')`, rimosso `url=` placeholder
  example.invalid (come updater/branding), `backup=` e `optdepends`
  invariati.
- **depends reali**: `calamares` (pacchetto locale nostro,
  `packages/calamares/` 3.4.3, su Arch solo AUR), `tushios-branding`
  (fornisce le copie canoniche os-release/lsb-release, vedi sotto),
  `bash` (interprete di postinstall.sh).
- **postinstall.sh: mancava la copia identità, aggiunta** (passo 1d,
  prima di grubcfg/bootloader così GRUB legge `NAME=TushiOS`):
  copia `/usr/share/tushios/os-release` → `/etc/os-release` e
  `/usr/share/tushios/lsb-release` → `/etc/lsb-release` nel chroot
  (tushios-branding non può installare quei path: conflitto con
  `filesystem`/`lsb-release`). `rm -f` prima della copia: se
  `/etc/os-release` è un symlink a `../usr/lib/os-release`, copiarci
  sopra sovrascriverebbe il file di `filesystem`. Assenza sorgente =
  WARN non fatale, come gli altri passi opzionali.
- **README pacchetto aggiornato**: struttura `files/`, depends,
  passo os-release nel postinstall, punto 5 (build) riscritto, nota
  URL (placeholder restano solo in branding.desc, YAML non toccati).

Verifiche eseguite (niente build pesante, niente commit):
`bash -n` su PKGBUILD e postinstall.sh OK; sha256 ricalcolati di
tutti i 24 source = `sha256sums` OK; simulazione `package()` in dir
temporanea (srcdir popolata dai source come farebbe makepkg): 24 file
installati, modi 644 (755 postinstall.sh), contenuti identici a
`files/etc` + README (`diff -r` pulito); YAML (settings.conf, 16
moduli, branding.desc) validi e byte-identici a prima del rename
(sha256 confrontati); simulazione del blocco os-release con
`/etc/os-release` symlink: identità TushiOS in `/etc/`,
`/usr/lib/os-release` non sovrascritto.
