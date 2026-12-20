# Run09 live UEFI ISO9 — sessione viva, desktop visibile NON raggiunto

QEMU TCG smp2, guest 3072 MiB file-backed, virtio-vga, disco
qcow2 20 GiB, ISO9 SHA `175a911b…abaf0`. Contesa host dichiarata:
VM parallele installato/BIOS, host 8 GiB, load guest 5,6-8,0.
Comando in `command.txt`.

## Boot1 (17:12-17:32 CET, interrotto da reboot host)
- GRUB IT PASS (`shot-01`), Plymouth PASS (`shot-03` ~4 min).
- Nero post-Plymouth 8-11 min (`shot-05`).
- tty3 login `tushios` senza password PASS. Autologin SDDM in
  cmdline sddm-helper (`--autologin`, shot-12).
- Processi vivi ~13 min: kwin_wayland pid 1067, plasmashell
  1194, kded6 1039 (`shot-12`). Nessun crash osservato.
- Leva applicata: envfile
  `/run/user/1000/tushios/kwin-software-renderer.env` =
  `KWIN_DRM_FORCE_GL_FINISH_PRESENT=1` +
  `KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1` (`shot-13`).
  Environ kwin/journal renderer: NON raccolti (digitazione tty
  perde caratteri sotto carico; journalctl comando corrotto).
- VT switch ctrl-alt-f1: framebuffer congelato su tty3.
  Host reboot 17:33 CET ha ucciso QEMU (signal 15).

## Boot2 (17:36-17:56 CET)
- Plymouth fino ~8 min, nero+cursore 12-18 min
  (`shot-24`, `shot-27`): desktop/welcome/Start MAI visibili.
- tty3: up 16 min, plasmashell pid 1173, kded6 932 vivi
  (`shot-29`); envfile leva identico (`shot-30`).
- VT switch ctrl-alt-f2: nessun passaggio al desktop.

## Verdetto live
PASS: GRUB, Plymouth, autologin, login senza password, leva
glfinish+triple scritta dal renderer condizionale, processi
sessione vivi in 2/2 boot senza crash kwin osservato.
FAIL/NON dimostrato: desktop visibile, welcome, Start,
autotest live. Schermo nero con sessione viva sotto TCG
conteso: non distinguibile in questa finestra tra rendering
lentissimo e desktop nero live (installato ISO8 stessa leva
aveva desktop visibile). Calamares GUI bloccata dal desktop
(vedi `../calamares-09/notes.md`).
