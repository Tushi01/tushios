# NOTE installazione host-side (disco costruito fuori da Calamares)

Data: 2026-12-20. ISO5 `tushios-2026.12.19-x86_64.iso` SHA256
`c97b456a20e6429810bac104821f95eb5aceb8a668b642bad57034341c105613`
(verificata). Utente test `tester` / password di test nota al team,
hostname `tushios-pc`, locale it_IT, tastiera it, Europe/Rome.

**Questa NON è un'installazione Calamares end-to-end.** L'exec Calamares
in QEMU TCG (>150 min stimati) è stata uccisa 4 volte dai reboot host
~ogni 2h (vedi `install-20-1/NOTES-iso5.md`). Qui il disco installato è
costruito host-side a velocità nativa replicando la configurazione reale
`packages/tushios-calamares-config/`, poi avviato in QEMU UEFI senza ISO.
Valida: sistema installato (boot da disco, SDDM, welcome, autotest
installed, snapshot GRUB, update/rollback). NON valida: exec Calamares
(partition/mount/unpackfs/bootloader/packages come li esegue Calamares),
che resta da chiudere su KVM/hardware/finestra host stabile.

## Metodo (script in out/qemu-runs/hostside/, fuori git)

1. `airootfs.sfs` + `vmlinuz-linux-lts` estratti dall'ISO con xorriso
   (chroot Arch `.build-env`); `unsquashfs -no-xattrs` su workspace
   (7,1 GiB, 369309 inode). Host senza loop device (mknod EPERM):
   niente mount di immagini.
2. Overlayfs: lower = rootfs estratta (workspace), upper/work = tmpfs.
   Ownership/mode non-root (51 path da metadata squashfs
   `unsquashfs -lls`): i file nel lower hanno gid `nogroup` (65534) e
   copy-up/chown in overlay falliscono (EPERM/EOVERFLOW); ripristinati
   con copie tmpfs owner/mode corretti bind-montate sopra i path
   (38 bind topmost). Setuid root-owned già preservati dall'estrazione.
3. Configurazione in chroot sul target replicando la sequenza exec di
   `settings.conf`: unpackfs excludes (`home/tushios`,
   `var/cache/pacman/pkg/*`, `var/log/*`) + kernel in `/boot`;
   machine-id rigenerato; fstab (subvolumi/opzioni da `mount.conf`:
   `subvol=/@` ecc., `compress=zstd:1,noatime`, ESP `umask=0077`,
   tmpfs `/tmp`); locale/keyboard/localecfg it; utente `tester`
   uid 1001 (1000 occupato dall'utente live, come in Calamares) gruppi
   da `users.conf`; `/etc/sddm.conf` Session=plasma senza autologin;
   hwclock UTC; enable servizi da `services-systemd.conf`;
   **`postinstall.sh` reale eseguito in chroot** (mkinitcpio, snapper,
   oomd, rimozione residui live) con shim `findmnt` che emula la vista
   che avrebbe in Calamares (`/` btrfs su `/dev/vda2`: nel chroot host
   `/` non è btrfs e la sezione snapper verrebbe saltata);
   `fix-mkinitcpio-conf.sh`; `/etc/default/grub` da `grubcfg.conf`
   (kernel_params + `splash`); rimozione pacchetti da `packages.conf`
   (`pacman -R calamares tushios-calamares-config`, try_remove altri:
   `archiso` tenuto per dipendenze, gli altri rimossi).
4. Layout subvolumi `top/{@,@home,@snapshots,@var_log}` (@ = overlay
   rbind, @home/@var_log/@snapshots su tmpfs) e immagine Btrfs con
   `mkfs.btrfs --rootdir --subvol rw:@ ...` (btrfs-progs 7.3 del target,
   eseguito via loader del target; UUID fissato, usato in fstab/GRUB).
5. ESP FAT32 512 MiB (`mkfs.vfat -C`), popolata con mtools (chroot
   Arch): `EFI/TushiOS/grubx64.efi` + fallback `EFI/BOOT/BOOTX64.EFI`
   da `grub-mkimage` con early config (search UUID Btrfs,
   prefix `/@/boot/grub`); moduli in `/boot/grub/x86_64-efi`;
   `grub.cfg` scritto a mano replicando l'essenziale di grub-mkconfig
   (voce TushiOS root=UUID rootflags=subvol=/@ + kernel_params,
   submenu snapshots `configfile grub-btrfs.cfg`; niente fallback:
   preset mkinitcpio senza fallback by design). Voce known-good anche
   in `/etc/grub.d/40_custom` per la rigenerazione in guest.
6. Disco raw GPT 24 GiB (mkfs.btrfs --rootdir puo estendere il file immagine oltre la dimensione richiesta: partizione con margine e verifica total_bytes <= partizione) assemblato con dd + GPT scritta in Python
   (ESP tipo C12A7328…, root tipo 0FC63DAF…, nomi ESP/TushiOS).
   Solo file immagine in `out/qemu-runs/hostside/`, mai dischi host.

## Deviazioni da Calamares (dichiarate)

- Partizionamento/mkfs/mount/unpackfs/bootloader/packages NON eseguiti
  da Calamares: replicati host-side come sopra. In particolare
  grub-install/grub-mkconfig non girano in fase di costruzione
  (grub-mkimage + grub.cfg manuale); vengono eseguiti reali nel guest
  dopo il primo boot come verifica separata.
- Dati Btrfs scritti da mkfs.btrfs non compressi (mount a runtime con
  `compress=zstd:1` come da fstab; Calamares scriverebbe già compresso).
- Xattr persi (`unsquashfs -no-xattrs` + shim LD_PRELOAD che nasconde
  gli xattr a mkfs.btrfs, perché il workspace espone
  `user.hatch_tainted.*` non leggibili): capability (es. ping
  cap_net_raw, riapplicata ma persa nello shim) e ACL assenti.
- `dbus-daemon-launch-helper` mode 4510 invece di 4110 (illeggibile
  senza CAP_DAC_OVERRIDE; contenuto pre-estratto da squashfs).
- `/home/tushios` residua dentro @ sotto il mount @home (non
  cancellabile in overlay per gid nogroup; invisibile a runtime,
  account live rimosso da postinstall).
- Remote Flathub non aggiunto da postinstall (rete/proxy nel chroot:
  WARN identico a installazione offline).
- Harness di test aggiunto al disco (NON parte dell'installato
  Calamares): shell root autologin su seriale ttyS0, service oneshot
  autotest installed su seriale, script autotest/update-rollback in
  `/home/tester`. Solo per automazione di questa run.
- `resolv.conf` live ripristinato dopo la configurazione; nessuna
  connessione NetworkManager da copiare (networkcfg vuoto).

## Esiti

### Boot 1 (2026-12-20 06:56 UTC, QEMU UEFI TCG, guest 3072 MiB, no ISO)
- GRUB default avviato senza intervento (menu non fotografato, timeout
  5s); Plymouth TushiOS a ~45s; SDDM ~2,5 min: greeter IT, tema
  TushiOS, sessione Plasma Wayland, NESSUN autologin, ora CET corretta.
  Indicatore tastiera greeter "US" nonostante 00-keyboard.conf it
  (osservazione; password alfanumerica digitata senza problemi).
- Login tester OK; welcome installato ("Sistema installato", kernel
  6.18.68-2-lts, niente azione Installa, checkbox "Non mostrare più").
- `systemctl --failed`: systemd-oomd.service/.socket +
  systemd-timesyncd.service, tutti `200/CHDIR` + journal socket
  permission denied a boot; timesyncd avviato a mano dopo il login
  parte regolarmente. Da riverificare al secondo boot (transitorio
  primo boot vs bug). In live ISO5 `--failed` era 0.
- Autotest installed (service harness, prima del login completo):
  **pass=40 fail=7 warn=8 skip=3**. FAIL: BOOT-04 (unità sopra),
  SVC-05 (PipeWire inactive pre-login, ma SVC-05b server presente:
  timing harness), APP-08 + INST-15 (`tushios-update` line 22
  `HOME: unbound variable` con HOME non impostata nell'env del
  service: harness + robustezza updater da correggere con
  `${HOME:-...}`), INST-03 + INST-11 (snapper, vedi bug sotto),
  INST-17 (Orca, vedi sotto). WARN attesi: INST-04 pre-snapshot,
  SVC-04 bluetooth QEMU, SKEL-03/04 noti, INST-16 heic.
  INST-01/02/05/06/07/08/09/10/12/13 PASS; INST-14 WARN falso
  positivo autotest (grep `XkbLayout[[:space:]]*"it"` non matcha
  `Option "XkbLayout" "it"`; kxkbrc LayoutList assente da verificare).
- **BUG prodotto (snapper)**: `/etc/conf.d/snapper` del pacchetto ha
  già `SNAPPER_CONFIGS=""`; postinstall fa grep `^SNAPPER_CONFIGS=` e
  non aggiunge "root" → `snapper -c root list` = "config 'root' does
  not exist" nonostante `/etc/snapper/configs/root` corretta.
  Succederebbe identico in installazione Calamares. Fix suggerito:
  usare set_kv anche per SNAPPER_CONFIGS in postinstall.sh.
  Per proseguire snapshot/update-rollback si applica workaround nel
  guest (`SNAPPER_CONFIGS="root"`), dichiarato qui.
- **BUG/osservazione Orca**: skel e home pre-login contengono
  `[orca.desktop] _launch=Meta+Alt+S` (verificato creando utente
  proba), ma dopo il primo login Plasma riscrive
  kglobalshortcutsrc senza la voce orca → INST-17 FAIL a sistema
  usato. Da verificare su hardware/KVM se è kglobalaccel che scarta
  la voce.
- Dettaglio: `autotest-installed-summary.txt`, screenshot shot-01..07.

### Boot 2 + autotest pulito
- Secondo boot da disco OK; SDDM con utente ricordato, indicatore
  tastiera IT; login tester OK; welcome NON ricomparso (una volta
  sola PASS); desktop pannello centrato, nessuna icona installer.
- `systemctl --failed` boot2: **0 unità**. I fallimenti oomd/timesyncd
  200/CHDIR erano transitorio del primo boot installato (da
  segnalare comunque: BOOT-04 FAIL al primo avvio).
- Autotest installed rieseguito post-login con HOME impostata:
  **pass=46 fail=3 warn=6 skip=3**; FAIL solo INST-03/11 (bug
  SNAPPER_CONFIGS) e INST-17 (Orca). INST-04 WARN pre-snapshot come
  atteso; cups.service non enabled (solo socket, INST-12 PASS).

### Snapshot + GRUB reale (con workaround SNAPPER_CONFIGS)
- Workaround guest: `SNAPPER_CONFIGS="root"` + restart snapperd
  (cache dbus) → `snapper -c root list` OK, snapshot 1
  `hostside-primo-snapshot` creato; grub-btrfsd ha rilevato e
  rigenerato menu: `grub-btrfs.cfg` con voce snapshot, e
  `grub.cfg` reale da grub-mkconfig (voce "TushiOS Linux",
  rootflags=subvol=@, kernel_params+splash, submenu snapshots).
- `grub-install --target=x86_64-efi --bootloader-id=TushiOS`
  (+ `--removable`) nel guest: OK, entry NVRAM Boot0007 TushiOS.
- Boot 3 dal menu GRUB reale (screenshot shot-18: voci TushiOS
  Linux/Advanced/snapshots; rumore os-prober BootNext OVMF presente
  anche su installato reale in QEMU). Submenu snapshot presente a
  menu e voci verificate in grub-btrfs.cfg; screenshot interno
  submenu non catturato (selezione ha avviato la voce default @).

### Update/rollback: bug fakeroot trovato
- Primo run-all: PASS=15 FAIL=4. Setup dummy 1.0 OK (snap-pac post
  snapshot creato), ma `tushios-update --check/--apply` falliscono
  con "repository irraggiungibili" anche col repo locale di test.
- Causa: **`fakeroot` non installato** (`pacman-contrib` presente,
  checkupdates richiede il binario fakeroot: `ERROR: Cannot find
  the fakeroot binary`). Su sistema installato ISO5 l'updater senza
  `--force` è quindi rotto di default, con messaggio fuorviante
  sulla rete. Fix: aggiungere `fakeroot` a packages.x86_64 e alle
  depends di tushios-updater (o fallback in tushios-update se
  checkupdates non è utilizzabile).
- Workaround guest per validare il resto del flusso: shim
  `/usr/local/bin/fakeroot` (exec "$@"), poi setup/update/rollback.

### Update/rollback completato (con workaround dichiarati)
- Shim fakeroot + target rollback impostato a mano nello stato UR
  (bug script UR: `snapper_ids` parsa `snapper list` con separatore
  `|` ma snapper stampa `│` unicode → ids vuoti, UR-33 FAIL e
  nessun ROLLBACK_TARGET automatico; fix: separatore `[|│]` o
  `--csvout`).
- Update: dummy 1.0→1.1 via `tushios-update --apply --yes`, snapshot
  pre 4 (updater) + pre/post 5/6 (snap-pac) + post 7; voci GRUB
  aggiornate da grub-btrfsd. UR-31/32 PASS.
- Rollback allo snapshot 4: PASS (vecchio @ conservato come
  @.pre-rollback-*), reboot, dummy tornato 1.0-1 marker=1, 0 unità
  fallite, /home intatta. Verify PASS=7 FAIL=0; cleanup PASS=2
  (dummy rimosso, backup cancellato).
- Autotest finale post-rollback (workaround snapper/fakeroot attivi):
  **pass=49 fail=1 warn=5 skip=3**, unico FAIL INST-17 Orca;
  INST-03/04/11 PASS (11 snapshot, 10 voci snapshot GRUB).
- Guest spento pulito a fine run. Disco in
  `out/qemu-runs/hostside/disk.qcow2` (+ pristine pre-boot).
