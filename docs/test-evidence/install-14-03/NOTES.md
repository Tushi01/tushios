# install-14-03 binario B livello2 rescue, RAM2560, gate extraMounts PASS, exec avviata ~20:53 UTC. Ripetizione dopo host reboot run01/run02.
- Posizione Europe/Rome PASS (lingua it_IT corretta a mano), Tastiera
  Italian PASS. Exec finale: locale/keyboard/users/displaymanager/
  networkcfg/hwclock/services/postinstall mkinitcpio PASS (initramfs
  223MB: fix extraMounts run22 verificato), grubcfg PASS, bootloader
  FAIL: grub-mkconfig exit 1, grub-btrfs "No snapshots found" alla
  prima installazione (41_snapshots-btrfs print_error), grub.cfg mai
  scritto, packages/umount saltati. Boot disco: GRUB shell FAIL.
  Login/desktop installato/autotest/snapshot NOT TESTED.
- Target: tester/tushios-pc/locale it_IT ok, ESP EFI/TushiOS+BOOT
  fallback ok, subvolumi @/@home/@snapshots/@var_log creati ma fstab
  senza subvol=/@ e senza righe @home/@snapshots/@var_log (da fixare).
