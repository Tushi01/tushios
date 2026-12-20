# Audit statico config Calamares 3.4.3 (2026-12-20)

Audit profondo di `packages/tushios-calamares-config/` contro il
Calamares **reale** in ISO4: sorgenti Python dei moduli, schemi YAML
e stringhe dei moduli C++ letti dall'albero di build
(`.build-env/.../airootfs/usr/lib/calamares/modules/`), più elenco
contenuto di `airootfs.sfs` di ISO4 (SHA256 `9dcc5f7f…3e19`) parsato
direttamente. Confronto con `docs/INSTALL-TEST-PLAN.md`,
`docs/LUKS.md`, `iso/airootfs`. `postinstall.sh` letto, non
modificato (workstream update/rollback): segnalazioni in §5.

Fix applicati nel commit `4388686` (pkgrel 10). **Ogni fix richiede
rebuild** del pacchetto config + ISO: ISO4 in test VM contiene
ancora tutti i bug qui sotto, quindi il suo esito va letto con
questa lista in mano (in particolare B1: l'installazione ISO4 è
attesa FALLIRE a postinstall, o consegnare un sistema senza kernel).

## 1. Bug trovati e fixati (tutti "richiede rebuild")

### B1 — CRITICO: nessun kernel nel sistema installato
`/boot` nello squashfs ISO4 è **vuota** (verificato elencando
`airootfs.sfs`): mkarchiso sposta `vmlinuz-linux-lts` e initramfs
fuori dall'airootfs prima di creare lo squashfs. `unpackfs`
copiava solo lo squashfs → installato senza kernel →
`postinstall.sh` `mkinitcpio -P` fallisce (preset
`ALL_kver=/boot/vmlinuz-linux-lts` inesistente) → shellprocess
fallisce → installazione FAIL; e comunque `grub-mkconfig` non
troverebbe voci kernel.
**Fix**: seconda entry `unpackfs.conf` `sourcefs: file` che copia
`/run/archiso/bootmnt/arch/boot/x86_64/vmlinuz-linux-lts` in
`/boot/` (initramfs rigenerato da postinstall, microcode dai
pacchetti). Pesi progress: squashfs 20, kernel 1.

### B2 — CRITICO (LUKS): sintassi cmdline sbagliata, root mai sbloccata
`grubcfg` 3.4.3 decide `cryptdevice=` vs `rd.luks.uuid=` greppando
**solo** `/etc/mkinitcpio.conf` per `^HOOKS.*systemd`. Quel file
nel sistema installato è quello del pacchetto mkinitcpio con
`HOOKS=(base systemd … sd-vconsole …)`, mentre gli HOOKS veri
(udev + `encrypt`) stanno nel drop-in scritto da postinstall.
Risultato: cmdline `rd.luks.uuid=… rd.luks.key=/crypto_keyfile.bin`
(keyfile inesistente), hook `encrypt` che ignora `rd.luks.*` →
root LUKS mai sbloccata, boot impossibile cifrato.
**Fix config-side**: nuovo `shellprocess@fixhooks` dopo postinstall
e prima di grubcfg (`scripts/fix-mkinitcpio-conf.sh`): commenta la
riga HOOKS principale, drop-in unica fonte, grep negativo →
`cryptdevice=UUID=…:<mapper> root=/dev/mapper/<mapper>` +
`GRUB_ENABLE_CRYPTODISK=y`. Idempotente, non fatale. Se postinstall
allineerà anche il file principale, il guard resta innocuo.

### B3 — GRAVE: subvolumi/opzioni Btrfs mai applicati (mount.conf assente)
`btrfsSubvolumes` in `partition.conf` e
`mountOptions`/`ssdExtraMountOptions` in `fstab.conf` **non sono
chiavi** di quei moduli in 3.4.3: ignorate in silenzio. Senza
`mount.conf` il modulo mount creava solo `/@` e `/@home` con
opzioni `defaults`: niente `@snapshots`/`@var_log`, niente
`compress=zstd:1,noatime`/discard, ESP senza `umask=0077`, fstab
ereditava `defaults`. Snapper finiva con `/.snapshots` directory
ordinaria dentro `@` (snapshot annidati, rollback sporco).
**Fix**: nuovo `modules/mount.conf` (subvolumi `/@ /@home
/@snapshots /@var_log`, opzioni per filesystem incl. `efi`
umask=0077 e `btrfs_swap`); chiavi morte rimosse da
partition/fstab.conf; `tmpOptions` esplicito in fstab.conf
(/tmp tmpfs solo root SSD, comportamento preesistente).

### B4 — GRAVE: services-systemd no-op silenzioso
Config usava `services:` + `enabled:`; 3.4.3 legge `units:` con
`name/action/mandatory`. Nessun servizio abilitato dal modulo,
`mandatory` mai applicati: sddm/NM/ufw partivano solo per i
symlink wants copiati da airootfs + enable in postinstall.
**Fix**: `units:` con action enable; aggiunto `reflector.timer`
(esplicito, oltre al symlink airootfs).

### B5 — MEDIO: cmdline installata ridotta a "quiet splash"
`grubcfg` sovrascrive `GRUB_CMDLINE_LINUX_DEFAULT` dai defaults con
`kernel_params` (default `["quiet"]`) + `splash` se plymouth
presente: persi `loglevel=3 rd.udev.log_level=3
systemd.show_status=false vt.global_cursor_default=0`. Anche il
commento in grubcfg.conf/LUKS.md sulla "seconda riga appesa" è
sbagliato per 3.4.3: assegnazione unica.
**Fix**: `kernel_params:` in grubcfg.conf (splash escluso, lo
aggiunge il modulo); aggiunti `GRUB_COLOR_NORMAL/HIGHLIGHT` ai
defaults (persi con overwrite:true).

### B6 — MEDIO: checkbox autologin inefficace
Nessun modulo `displaymanager` in sequenza: la checkbox autologin
di users aggiungeva il gruppo ma nessuno scriveva `[Autologin]`
SDDM (e postinstall rimuove il file live). Default OFF corretto,
ma l'attivazione consapevole promessa in users.conf non funzionava.
**Fix**: `displaymanager` in exec dopo users + `displaymanager.conf`
(sddm, sessione `plasma`): scrive `/etc/sddm.conf` con
`Session=plasma` sempre, `User=` solo se autologin scelto.
**Run05**: la checkbox non era proprio visibile in pagina Utenti.
Causa (sorgenti 3.4.3): `displayAutologin` default false e chiave
`setAutoLogin` inesistente in users.conf. Fix pkgrel 12:
`displayAutologin: true` + `doAutologin: false` (default OFF resta);
rimosse anche `requireStrongPasswords`/`userShell` (chiavi morte,
→ `user.shell`) e `hostname.location: EtcMachineId` → `EtcFile`.

### B7 — BASSO: chiavi morte/renominate rimosse
Verificate assenti da sorgenti/stringhe 3.4.3, ignorate in silenzio:
`keyboard.conf` xOrgLayout/xOrgModel/xOrgVariant/convertedKeymap
(sostituiti da `guessLayout: true`: layout dal locale, it_IT→it;
prima il default italiano non era pinnato da nessuna chiave viva);
`partition.conf` efiSystemPartitionMountPoint (default /boot/efi),
defaultSwapChoice; `users.conf` doFullName; `welcome.conf`
recommendedRam; `localecfg.conf` localeGenPath; `networkcfg.conf`
backend; `hwclock.conf` utc (hardcoded --utc); `branding.desc`
welcomeAtSidebar. File senza chiavi valide lasciati con `{}`.

## 2. Verdetti modulo per modulo (post-fix)

| Modulo | Verdetto | Note |
|---|---|---|
| settings/sequenza | OK | show welcome→locale→keyboard→partition→users→summary; exec partition→mount→unpackfs→machineid→fstab→locale→keyboard→localecfg→users→displaymanager→networkcfg→hwclock→services-systemd→postinstall→fixhooks→grubcfg→bootloader→packages→umount; finished. Tutti i moduli presenti nel pacchetto calamares buildato. `disable-cancel-during-exec: true`, prompt-install true. |
| welcome | OK | storage 12 GiB, RAM req 2.0, check storage/ram/power/root, required senza power (VM senza batteria non bloccata), niente internet check, URL nascosti. |
| locale | OK | Europe/Rome, geoip none. |
| keyboard | OK post-fix | guessLayout dal locale; convertedKeymapPath per KEYMAP vconsole. Da verificare in VM che proponga `it` e scriva KEYMAP=it. |
| partition | OK | ESP 512MiB FAT32 /boot/efi, GPT default, btrfs default, ext4/xfs alternativi, swap none iniziale (zram), scelte none/small/suspend/file, initialPartitioningChoice none, LUKS automatico luks1 pinnato. Run05: `ensureSuspendToDisk` legacy con `userSwapChoices` → ERROR stderr old/new-style; rimossa in pkgrel 12, ESP migrata a forma `efi:` new-style. BIOS+GPT manuale senza bios_grub: grub-install può fallire (vedi §4). |
| mount | OK post-fix | subvolumi/opzioni come B3. Swapfile: subvolume /@swap aggiunto dal modulo. |
| unpackfs | OK post-fix | squashfs + kernel (B1); exclude home live/cache/log pattern rsync ancorati; rsync rc 23 (xattr su FAT ESP) tollerato dal modulo. |
| machineid | OK | /etc/machine-id nello squashfs è `uninitialized`, modulo lo rigenera: niente duplicati tra installazioni. |
| fstab | OK post-fix | UUID (o /dev/mapper se LUKS), subvol=/@…, pass 0 su btrfs, crypttab scritto con opzioni `luks`, /tmp tmpfs solo SSD. |
| localecfg | OK | locale.conf da scelta utente (+en_US sempre in locale.gen), locale-gen in chroot. Niente riga LANGUAGE= (SDDM la fissa via drop-in). |
| users | OK post-fix run05 | wheel+gruppi desktop, sudoersGroup wheel, setRootPassword false, password forte obbligatoria, checkbox autologin visibile OFF (displayAutologin/doAutologin, pkgrel 12), shell bash via `user.shell`, hostname `EtcFile` template tushios-pc — da verificare in VM ISO6 (checkbox + hostname/hosts). Utente live uid 1000 → nuovo utente 1001, nome `tushios` non selezionabile (noto). |
| displaymanager | OK post-fix | B6. /etc/sddm.conf vs sddm.conf.d: tema 20 resta, autologin live 10 rimosso da postinstall. |
| networkcfg | OK | copia NM system-connections + resolv.conf live (NM lo riscrive). Password Wi-Fi copiate: voluto, documentato. |
| hwclock | OK | UTC hardcoded. Dual-boot Windows: RealTimeIsUniversal da documentare. |
| services-systemd | OK post-fix | B4. sddm/NM/ufw mandatory; bluetooth/cups/fstrim/reflector/snapper timer/oomd non mandatory. Servizi live-only: reflector-live condizionato a cmdline archisolabel (inerte da installato), firstboot/flathub voluti anche installato, coredump drop-in condizionati a !/run/archiso. networkd mascherato anche installato (voluto, NM). |
| shellprocess postinstall | non toccato | §5. Timeout 3600 ok. |
| shellprocess fixhooks | nuovo | B2. |
| grubcfg | OK post-fix | B2/B5. os-prober attivo, timeout 5, distributor TushiOS. resume= aggiunto se swap partizione scelta, ma nessun hook resume: ibernazione non promessa (LUKS.md). |
| bootloader | OK | GRUB EFI x86_64-efi id TushiOS + fallback EFI/BOOT/BOOTX64.EFI, BIOS i386-pc su disco scelto, grub-mkconfig dopo grubcfg. Kernel linux-lts trovato in /boot post-B1; rootflags=subvol=/@ lo aggiunge grub-mkconfig (10_linux) — verificare in VM. Niente parametri live residui (archisobasedir/cowspace solo in grub ISO/syslinux, non in /etc/default/grub). Secure Boot fuori scope. |
| packages | OK | backend pacman, niente update rete, remove calamares+config, try_remove archiso/mkinitcpio-archiso/arch-install-scripts/syslinux/squashfs-tools (try_remove supportato in 3.4.3, verificato). `pacman -Rs`: rimuove anche dipendenze esclusive di calamares (kpmcore ecc.), atteso. Gira dopo bootloader: rimozione mkinitcpio-archiso non tocca initramfs già rigenerato. |
| finished | OK | restart preselezionato, systemctl -i reboot, niente notify. |
| branding | OK | v0.1-alpha coerente ovunque, sidebar PascalCase, slideshowAPI 1 con 3 SVG, URL example.invalid ma nascosti (show*Url false). |

Residui live cercati: utente live (rimosso da postinstall se
esiste altro utente; home esclusa da unpackfs), sudoers NOPASSWD
(rimosso), polkit 49 live (rimosso), autologin SDDM live
(rimosso), hook archiso initramfs (drop-in riscritto), hostname/
machine-id (users/machineid), fstab/crypttab (moduli), GRUB
kernel/initramfs (B1), hook btrfs (filesystems include btrfs;
nessun hook `btrfs` separato serve), encrypt condizionale
(postinstall), plymouth (hook+tema postinstall), /.snapshots
(B3), permessi home (useradd -m da skel + chown postinstall).

## 3. Validazione fatta

- Parse YAML di tutte le 21 config/branding: OK.
- Chiavi top-level contro gli schemi YAML 3.4.3 per bootloader,
  displaymanager, fstab, grubcfg, mount, packages,
  services-systemd, unpackfs: nessuna chiave fuori schema.
- Coerenza sequenza: ogni modulo esiste nel pacchetto calamares
  buildato; istanze shellprocess risolvono a config esistenti;
  nessuna config orfana.
- PKGBUILD: 30 source, sha256 ricalcolati e verificati contro i
  file, package() installa ogni sorgente, pkgrel 10, `bash -n` OK.
- Simulato il sed di fixhooks sul vero /etc/mkinitcpio.conf
  dell'airootfs: grep grubcfg `^HOOKS.*systemd` diventa negativo.

## 4. Punti da verificare in VM (agente VM/coordinatore)

Su ISO4 (pre-fix) atteso: installazione che fallisce a
postinstall/mkinitcpio o sistema senza kernel (B1); se arriva in
fondo, fstab senza @snapshots/compress (B3), cmdline "quiet
splash" (B5). Non è un FAIL nuovo: è B1/B3/B5. La verifica vera
richiede ISO rebuildata con pkgrel 10. Su quella:

1. `/boot/vmlinuz-linux-lts` presente da installato, initramfs
   rigenerato senza hook archiso, grub.cfg con root=UUID=… e
   rootflags=subvol=/@ (o subvol=@), niente archisobasedir/
   cowspace/copytoram in cmdline.
2. `btrfs subvolume list /` = @ @home @snapshots @var_log;
   findmnt opzioni compress=zstd:1,noatime (+discard=async se SSD);
   ESP umask=0077 in fstab; /.snapshots montato da @snapshots,
   snapper -c root list funzionante, snapshot+voce GRUB.
3. hostname = tushios-pc, /etc/hosts coerente, machine-id diverso
   dalla live e da un'altra installazione.
4. Keyboard page propone italiano; installato KEYMAP=it in
   vconsole.conf, layout it in sessione e greeter; locale it_IT,
   Europe/Rome.
5. Autologin: default OFF → SDDM chiede password; ripetere con
   checkbox ON → login automatico sessione plasma (B6).
6. Servizi: systemctl is-enabled sddm NetworkManager ufw
   bluetooth cups fstrim.timer reflector.timer snapper-*.timer
   systemd-oomd; nessun servizio live-only attivo; sudo chiede
   password, root bloccato, id tushios assente, calamares assente.
7. LUKS (matrice docs/LUKS.md): cmdline con cryptdevice= (NON
   rd.luks.*), GRUB_ENABLE_CRYPTODISK=y, HOOKS drop-in con
   encrypt, /etc/crypttab presente, doppia passphrase GRUB+
   initramfs (layout tastiera IT con simboli!), boot da snapshot
   con LUKS, regressione non cifrata senza prompt.
8. BIOS legacy: installazione GPT e MBR; manuale GPT senza
   bios_grub (grub-install i386-pc può fallire: comportamento da
   registrare); dual-boot affianca con Windows + voce os-prober.
9. Swap scelte alternative: file (subvolume /@swap, swapfile in
   fstab), small/suspend (partizione, resume= in cmdline ma
   ibernazione non supportata: nessun hang al boot).
10. ext4/xfs: fstab pass 1/2, opzioni noatime (+discard SSD),
    niente snapper, grub-btrfsd inerte (ConditionPathExists).

## 5. Segnalazioni postinstall.sh (non modificato, altro agente)

- Il guard fixhooks (B2) è config-side perché postinstall è in
  carico ad update/rollback: valutare di allineare lì anche
  /etc/mkinitcpio.conf (o rimuovere il guard se lo fa postinstall).
- Passo 8 snapper: con B3 fixato /.snapshots è subvolume montato
  come il commento assumeva; su ISO4 era directory in @.
- Passo 1c: rilevamento LUKS via findmnt /dev/mapper o crypttab
  attivo — con root LUKS crypttab è scritto da fstab prima,
  coerente. Hook encrypt dopo block/keyboard: ok.
- Passo 3: se l'utente sceglie username `tushios` non può (esiste
  già): il ramo "unico utente" è di fatto irraggiungibile da GUI.
- Passo 7 flatpak: remote-add con rete NAT lenta può consumare i
  60 s di timeout a ogni installazione offline: non fatale.

## 6. Rischi residui installazione/LUKS

- LUKS resta sperimentale finché la matrice LUKS.md non gira su
  ISO con B1+B2 fixati: doppia passphrase, layout GRUB (US) vs
  initramfs (it) con simboli, snapshot cifrati, affianca cifrato.
- ~~`hostname.location: EtcMachineId`~~ risolto pkgrel 12
  (`EtcFile`): resta da confermare hostname installato in VM.
- Manuale BIOS/GPT senza bios_grub e manuale con /boot separata:
  percorsi non coperti da config, solo da test.
- Rimozione pacchetti `-Rs` dopo bootloader: se una dipendenza
  esclusiva di calamares servisse ad altro (kpmcore/parted per
  KDE Partition Manager non installato) sparisce: atteso, ma da
  confermare che Discover/Impostazioni non ne risentano.
- unpackfs rsync su ESP FAT: rc 23 tollerato; file in /boot/efi
  preesistenti nello squashfs (vuota) nessun conflitto atteso.
