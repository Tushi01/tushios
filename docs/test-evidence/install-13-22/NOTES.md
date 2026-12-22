# ISO13 Calamares E2E run install-13-22 (2026-12-21)
- Run21: prima fase exec completata (Posizione Europe/Rome e
  Tastiera Italian PASS), host reboot 12:44 UTC in exec finale
  7% localizzazione; disco cache=unsafe scartato.
- Run22 finestra fresca: QEMU dai .deb cache, RAM 3072 MiB
  file-backed, smp4 TCG tb512, vga std, usb-kbd, disco virtio
  20GiB cache=unsafe aio=threads iothread num-queues=4.
- Rescue GRUB + console=ttyS0 audit=0 (solo test), login
  seriale, Xorg manuale vt2, Calamares livello2, Xlib/XTest.
  Guest: stop sddm/bootlog/reflector, swappiness=10.
- Benvenuto/Partizioni/Utenti come run21 PASS a schermo.
- Exec avviata click Installa: orari sotto.
- Exec 12:53:34 UTC: 18% +5m; 19% +9m; 22% +17m; 25% +21m;
  27% +25m; 30% +29m; progressi a +33m nello shot 40m.
- 33% +33m; 37% +37m; 46% +41m; 53% +45m; shot 60m a +49m.
- 57% +49m; 63% +53m; 66% +57m; 67% +61m; 68% +65m.
- 70% +69m; 71% +73m; 73% +77m; 77% +81m.
- 79% +85m; 80% +89m; 81% +93m; shot 120m a +97m.
- 83% +97m; 14:33 UTC Posizione Europe/Rome italiano PASS;
  Tastiera Italian/Default PASS; click Installa finale.
- 14:35 UTC exec finale: locale/keyboard/users/displaymanager/
  networkcfg/hwclock/services OK (session-tail.txt), poi
  shellprocess@postinstall FAIL exit 1: mkinitcpio -P
  "ERROR: /proc must be mounted!". Job successivi saltati
  (fixhooks/grubcfg/bootloader/packages/umount): ESP vuota,
  niente initramfs in /boot, niente GRUB, launcher installer e
  account live tushios ancora presenti, snapper non creato.
- Causa: mount.conf stock definisce btrfsSubvolumes/mountOptions
  ma NON extraMounts; log mount: "No extra mounts defined.
  Does mount.conf exist?" Target montato solo subvolumi+ESP,
  nessun bind proc/sys/dev nel chroot. Config stock, non
  artefatto livello2 (exec e mount.conf identici stock).
- Target parziale: ESP 512MiB FAT32 umask0077, root Btrfs
  subvol @/@home/@snapshots/@var_log compress=zstd:1,noatime,
  fstab solo ESP+root (niente subvol=/@ ne' righe home/
  snapshots/var_log: da verificare/fixare), hostname tushios-pc,
  locale it_IT.UTF-8, KEYMAP=it, utente tester uid1001,
  root bloccato, autologin unset (displaymanager log).
- Esito: T-INS-01 FAIL (bug prodotto ISO13), primo boot da
  disco/login/desktop NOT TESTED (disco non avviabile).
