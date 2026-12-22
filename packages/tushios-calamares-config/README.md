# tushios-calamares-config

Configurazione dell'installer grafico **Calamares** per TushiOS (spec Notion
v1.0, Fase 4 + criticità Calamares). Pacchetto `arch=('any')`,
`depends=('calamares' 'tushios-branding' 'bash')`, installa in `/etc/calamares`. Va incluso nella ISO
live (profilo archiso, altro workstream): **non** scrivere questa config a
mano in `iso/airootfs`.

## Struttura

```
PKGBUILD
files/etc/calamares/
  settings.conf                 sequenza pagine + exec, branding tushios
  modules/
    welcome.conf                requisiti: 16 GiB disco, 2 GiB RAM min (4 cons.), rete non obbligatoria
    locale.conf                 default Europe/Rome -> it_IT, niente geoip
    keyboard.conf               layout it, pc105
    partition.conf              ESP 512 MiB /boot/efi, Btrfs default (subvolumi in mount.conf),
                                ext4/xfs alternativi, niente swap (zram), nessuna scelta preselezionata
    mount.conf                  subvolumi Btrfs @ @home @snapshots @var_log + opzioni mount
                                (compress=zstd:1,noatime; TRIM unico fstrim.timer, niente discard; ESP umask=0077)
    displaymanager.conf         SDDM + sessione plasma (autologin solo se scelto in users)
    users.conf                  password vera obbligatoria e forte, no autologin default,
                                no password root, gruppi wheel+desktop, skel via useradd -m
    unpackfs.conf               copia squashfs archiso + kernel dal supporto boot
                                (/boot nello squashfs è vuota: mkarchiso lo sposta fuori)
    fstab.conf                  crypttab LUKS + /tmp tmpfs su SSD (opzioni mount in mount.conf)
    localecfg.conf  networkcfg.conf  hwclock.conf (UTC)
    services-systemd.conf       sddm/NetworkManager/ufw mandatory; bluetooth/cups.socket/fstrim/snapper/power-profiles-daemon
    grubcfg.conf                GRUB_DISABLE_OS_PROBER=false, timeout 5
    bootloader.conf             GRUB UEFI+BIOS, id TushiOS, fallback EFI
    shellprocess-postinstall.conf
    shellprocess-fixhooks.conf  guard pre-grubcfg: HOOKS mkinitcpio.conf vs sintassi LUKS
    packages.conf               rimuove calamares, tushios-calamares-config, pacchetti solo-live
    finished.conf               riavvio proposto
  scripts/postinstall.sh        post-install nel chroot (vedi sotto)
  branding/tushios/             branding.desc (versione 0.1-alpha, sidebar navy), stylesheet.qss
                                (pulsanti/focus/progress in palette), logo corrente
                                tushios-branding, welcome + slide1-3 SVG in palette
```

`machineid.conf` è obbligatorio: senza, il modulo è un no-op (default
3.4.3 `systemd: false`) e l'installato eredita il machine-id dello
squashfs. Solo `summary`/`umount` girano senza `.conf`. `mount` invece DEVE avere la sua config: senza mount.conf
Calamares crea solo /@ e /@home con opzioni `defaults` (audit
2026-12-20, docs/CALAMARES-AUDIT.md: subvolumi/opzioni in
partition.conf/fstab.conf erano chiavi inesistenti in 3.4.3).

## Flusso di installazione

Pagine: welcome → locale → keyboard → partition → users → summary →
install → finished (riavvio).

Exec: `partition, mount, unpackfs, machineid, fstab, locale, keyboard,
localecfg, users, displaymanager, networkcfg, hwclock, services-systemd,
shellprocess@postinstall, shellprocess@fixhooks, grubcfg, bootloader,
packages, umount`.

Ordine chiave: **postinstall prima di packages** — lo script vive in questo
pacchetto (`/etc/calamares/scripts/postinstall.sh` nel chroot) e `packages`
rimuove il pacchetto dal sistema installato. `packages` gira dopo
`bootloader` e prima di `umount`.

`postinstall.sh` (idempotente, passi opzionali non fatali): copia
`/usr/share/tushios/os-release` e `lsb-release` (copie canoniche di
`tushios-branding`, che non può installare i path di `filesystem`/
`lsb-release`) in `/etc/os-release` e `/etc/lsb-release` del sistema
installato (rimuovendo prima l'eventuale symlink `/etc/os-release` →
`../usr/lib/os-release`); rimuove sudoers
live NOPASSWD e scrive `/etc/sudoers.d/10-wheel`; blocca root (`passwd -l`);
rimuove l'account live `tushios` se esiste un altro utente reale; abilita
sddm/NetworkManager/ufw e imposta ufw deny-in/allow-out; crea config
zram-generator se assente (`min(ram/2,4096)`, zstd); completa `/etc/skel`
nelle home (no-clobber) e rimuove il launcher installer; aggiunge il remote
Flatpak Flathub; se root Btrfs scrive la config snapper `root` dal template
(niente `snapper create-config` nel chroot: `/.snapshots` è già il subvolume
`@snapshots` montato), applica limiti timeline bassi (5/7/2/0/0,
`NUMBER_LIMIT` 10/5) con cadenza giornaliera invece che oraria e servizi
snapper/grub-btrfsd a bassa priorità CPU/I/O (`GRUB_BTRFS_LIMIT=15`), e
abilita i timer snapper; abilita `systemd-oomd` (su Arch non è attivo di
default) con opt-in `ManagedOOM*` sulle slice root/utente e soglie per
4 GB + zram (`SwapUsedLimit=85%`, pressione 50%/20s). Dettagli e razionale
in `docs/PERF-4GB.md` §3/§6 (workstream I2).

## Dual-boot Windows

- Nessuna opzione di partizionamento preselezionata: l'utente sceglie
  consapevolmente affianca/cancella/manuale. **"Cancella disco" elimina
  Windows e tutti i dati.**
- Prima, da Windows: backup, disattivare Avvio rapido (Fast Startup),
  ridurre la partizione NTFS da Gestione disco.
- `os-prober` deve essere nella ISO e nel sistema installato;
  `GRUB_DISABLE_OS_PROBER=false` in `grubcfg.conf` lo attiva in GRUB.
- Orologio hardware in UTC: su Windows impostare `RealTimeIsUniversal=1`
  (da documentare in quickstart) per evitare l'ora sbagliata al cambio OS.
- Secure Boot fuori scope v1 (spec: `sbctl` documentato a parte).

## Assunzioni critiche da verificare in VM

1. **Path squashfs**: `unpackfs.conf` usa
   `/run/archiso/bootmnt/arch/x86_64/airootfs.sfs`, valido con
   `install_dir=arch` e `arch=x86_64` in `profiledef.sh`. In live:
   `ls /run/archiso/bootmnt/arch/x86_64/`. Se `install_dir` cambia,
   aggiornare `unpackfs.conf`.
2. **Nomi/chiavi moduli Calamares correnti** sulla versione pacchettizzata
   in ISO (Arch extra): in particolare `try_remove` in `packages.conf`,
   `btrfsSubvolumes`/`efiSystemPartitionSize` in `partition.conf`,
   `hostname.template` e `requireStrongPasswords` in `users.conf`,
   slideshow API 1 (lista immagini) in `branding.desc`, pattern `exclude`
   di `unpackfs` (`home/tushios/*`). Controllo: `calamares -d` in live e
   log `/root/.cache/calamares/session.log`.
3. **Utente live** chiamato `tushios` (verificato in airootfs: uid 1000,
   sudoers `10-tushios-live`, autologin `10-tushios-live.conf`): l'utente
   creato da Calamares avrà uid 1001 e il nome `tushios` è vietato in
   `users.conf` (`forbidden_names`, audit 2026-12-21: prima useradd
   falliva in fase exec, a disco già partizionato). **CRITICO**: in live non c'è nessuna
   regola polkit, quindi `pkexec calamares` (icona desktop + welcome)
   chiede una password che l'utente live non ha. Serve una regola
   live-only `/etc/polkit-1/rules.d/49-tushios-live.rules` in airootfs
   (workstream airootfs); `postinstall.sh` la rimuove già dal sistema
   installato. Verificare anche se il pacchetto calamares fornisce una
   propria azione polkit permissiva.
3b. **Initramfs installato**: `postinstall.sh` sostituisce il drop-in
   mkinitcpio live (hook archiso) con hook da disco e lancia
   `mkinitcpio -P` nel chroot; se fallisce, l'installazione fallisce in
   modo visibile. Verificare in VM che `/boot/initramfs-linux-lts.img`
   venga rigenerato e che `grub.cfg` contenga `root=UUID=...` e, su
   Btrfs, `rootflags=subvol=@`.
4. Pacchetti presenti in ISO/sistema installato: `calamares`, `grub`,
   `efibootmgr`, `os-prober`, `btrfs-progs`, `dosfstools`, `snapper`,
   `flatpak`, `ufw`, `sddm`, `networkmanager`, `zram-generator`,
   `squashfs-tools`. Estendere `packages.conf` (rimozione solo-live) quando
   `packages.x86_64` è congelato.
5. Build PKGBUILD: sorgenti in `./files/` (mai `./src/`: è la `$srcdir`
   di makepkg, svuotata a ogni build), elencati in `source=()` con sha256
   reali; `package()` installa solo da `$srcdir`, quindi il pacchetto si
   builda anche copiando questa sola cartella fuori dal monorepo.
   Verificare con `makepkg -f` e `pacman -Qlp` del pacchetto risultante.
6. Matrice spec Fase 5: QEMU UEFI/BIOS, dischi 20/60 GB, Btrfs ed ext4,
   dual-boot con Windows, 4 GB RAM; dopo il riavvio: login SDDM, password
   richiesta, `sudo` funzionante, root bloccato, `snapper -c root list`,
   `flatpak remotes`, `ufw status`, `zramctl`, voce Windows in GRUB.

## Note

- Grafica branding in palette ufficiale (navy `#0B1533`, ciano `#22D3EE`,
  blu `#2563EB`, viola `#7C3AED`), nessuna risorsa Microsoft: `logo.svg` è
  una copia del logo corrente di `tushios-branding` (gradiente + punto
  ciano) — se cambia lì, ricopiarlo qui. Sidebar navy in `branding.desc`
  (`style:` PascalCase) e accenti corpo/pulsante primario in
  `stylesheet.qss` (caricato automaticamente da Calamares): tenere i
  colori dei due file in sync. Versione `0.1-alpha` coerente con
  os-release/welcome.
- Il typo "E' richiesto almeno 16 GiB" visto in run uefi-02 è nella
  traduzione italiana upstream di Calamares (modulo welcome), non in
  questo pacchetto: qui i testi sono già con "È". Correggerlo richiede
  una patch nel pacchetto `calamares` o upstream, fuori da questo scope.
- Nessun URL in branding.desc (ISO13 I6): il progetto non ha ancora un
  sito e i placeholder non devono mai essere visibili all'utente; le
  chiavi `*Url` si aggiungono solo con pagine reali (come `url=` nei
  PKGBUILD tushios-*).
- `networkcfg` copia le connessioni NM della live (incluse password Wi-Fi
  salvate): comportamento voluto, come altre distro Arch-based.
