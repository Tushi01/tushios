# install-15 (2026-12-22) — note oneste

ISO 4b43b79 `tushios-2026.12.21-231755-4b43b79-x86_64.iso`
SHA256 `e153121dc4633da503f9c768a146b58d0f9487f4c201612158cddf40df4f3399`.
Contiene merge revamp-de, fix grub-btrfs no-snapshots + fstab subvolumi
(b3199ed). Verifica squashfs PASS (extraMounts, greeter solo-Intel,
keyring/reflector/flathub dopo graphical, pci=noaer, desktoptheme/
icone/cursori revamp).

## install-15-01 / install-15-02 (Calamares binario B dichiarato)
- Binario A stock: desktop live FAIL in TCG (schermo nero 5/10 min),
  coerente ISO9-14. Non è evidenza su hardware.
- Binario B (rescue, Xorg vt2, test-config livello 2, SSH guest):
  GRUB PASS, gate extraMounts PASS, Welcome/Partitions
  (vda 20GiB erase, No swap, btrfs, ESP 512MiB)/Users
  (tester/tushios-pc, autologin OFF) PASS in entrambe le run.
- Exec NON CONCLUSIVA in entrambe: restart host/runtime a ~60 min
  (run01, 54%+) e ~55 min (run02, ~30%), QEMU morto, dischi
  cache=unsafe scartati. T-INS-01 completo resta NOT TESTED su
  questa ISO: nessun PASS dichiarato per l'exec Calamares.

## install-15-03-replica (livello 3 dichiarato)
VM muore sotto carico rsync: albero target da airootfs host-side,
postinstall VERO in chroot con findmnt/blkid stub dei mount Calamares
e fstab in forma rotta install-14-03 in ingresso, immagine btrfs con
subvolumi veri, boot disco in QEMU.
- postinstall RC0: fstab riparata (subvol=/@, righe @home/@snapshots/
  @var_log aggiunte), wrapper 41_snapshots-btrfs installato,
  snapshot iniziale WARN atteso host (non btrfs).
- Boot disco: Plymouth, SDDM revamp, no autologin, IT — PASS.
  Login tester tty3 PASS; sessione Plasma Wayland ritorna a SDDM in
  TCG (desktop installato FAIL in TCG, come live).
- **Bug nuovo trovato**: `41_tushios_fallback` con `set -u` moriva
  nel source di grub-mkconfig_lib (`grub_probe` unbound) e faceva
  fallire grub-mkconfig senza scrivere grub.cfg. Fix 6e88285 +
  regressione in test-session-fallback (66 PASS). ISO ricostruita
  con il fix (vedi TEST-REPORT).
- Dopo fix nel guest: grub-mkconfig RC0 senza snapshot (wrapper
  grub-btrfs: "No snapshots found" inoltrato, exit 0), 21 voci,
  submenu soccorso + snapshots. Snapshot snapper "Sistema appena
  installato" creato, grub-mkconfig RC0 con voce snapshot in
  grub-btrfs.cfg. Reboot da grub.cfg generato PASS (tema TushiOS).
- Autotest installed: 51 PASS, 4 FAIL, 7 WARN, 3 SKIP.
  BOOT-04 drkonqi (crash Plasma TCG), APP-10 greeter X11 in VM senza
  Intel eDP (fallback dichiarato, SDDM renderizzato), INST-15
  version parse, INST-17 shortcut Orca assente in home replica.

## Hardware / non testato
Acer ISO13 PASS (non ritestato su questa ISO), ASUS sessione via
sddm manuale PASS, boot normale ASUS NOT TESTED. BIOS, LUKS,
dual-boot NOT TESTED in questa run.
