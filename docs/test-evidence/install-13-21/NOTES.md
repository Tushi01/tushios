# ISO13 Calamares E2E run install-13-21 (2026-12-21)

- Run precedente install-13-20 interrotta da reboot host a 49%
  unpackfs (vedi ../install-13-20/NOTES.md), disco scartato.
- Host fresco uptime 2 min alle 10:29 UTC; QEMU/OVMF reinstallati
  dai .deb in cache apt (dpkg -i, niente update).
- Stessa config: UEFI OVMF, RAM 2560 MiB file-backed, smp4,
  TCG tb-size=512, vga std, disco virtio 20 GiB cache=unsafe,
  NAT, -no-reboot. Aggiunto -device usb-kbd: senza, i tasti
  sendkey non raggiungevano GRUB in questa finestra.
- Boot: voce prodotto Console di soccorso selezionata in GRUB
  (4x Down), editata solo con console=ttyS0 per login seriale
  affidabile; login live tushios su ttyS0. Desktop live default
  confermato nero/instabile nella run 20 (FAIL TCG, non ritestato
  a lungo qui per finestra host ~2h).
- Calamares GUI stock sotto Xorg manuale vt2 da rescue, config
  livello2 (exec identica stock), input helper Xlib/XTest.
  Benvenuto IT PASS, Partizioni PASS (vda 20GiB, Cancella disco,
  No swap, btrfs, Criptare OFF, ESP 512MiB FAT32 + 19,50GiB
  Btrfs), Utenti Utente Test/tester/tushios-pc, password forte
  accettata, autologin OFF.
- Exec avviata click Installa: vedi orari progressi sotto.
- Exec 10:49:09 UTC: 6% mount +0,7m; 17% +4,7m; 19% +8,7m;
  21% +13,5m; 22% +17m; 25% +21m; 28% +25m; 30% +29m;
  31% +33m. Host load 3-5, uptime 54m a +33m exec.
- 33% +37m; 36% +41m; 39% +45m; 46% +49m; 52% +53m.
  Host uptime 1:15 a +53m exec (reboot pattern ~2h).
- 56% +57m; 60% +61m; 64% +65m; 66% +69m; 67% +73m.
  Seriale: rsync unpackfs ancora attivo a +73m, subvolumi
  @/@home/@snapshots/@var_log creati. Host uptime 1:35.
- 69% +77m; 70% +81m; 71% +85m. Host uptime 1:47, load ~5.
- 74% +89m; 78% +93m; 79% +95m. Host uptime 1:58.
- 80% +97m; 81% +99-104m; 82% +106m; 83% +110m.
  Host uptime 2:13 (oltre pattern 2h), load ~5.
- 12:41 UTC prima fase exec completata: pagina Posizione
  Europe/Rome, lingua italiano (Italia) PASS; click Installa.
  Pagina Tastiera: Italian/Default, Generic 105-key PC PASS;
  click Installa finale 12:43 UTC circa.
