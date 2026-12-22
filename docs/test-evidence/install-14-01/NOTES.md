# Riverifica E2E install-14-01 (ISO e86aca7, 2026-12-21)
- ISO tushios-2026.12.21-163231-e86aca7-dirty-x86_64.iso
  SHA256 2486101357ef990a86a079163ac317c6808a0650ddbc219adb5a425e79cba61f
  3246342144 byte, 1188 pkg. Contiene 6afafb8 (greeter driver-aware)
  + 9e786a5 (extraMounts) + fix diagnostica ASUS (pacman-init,
  reflector/flathub dopo graphical, pci=noaer). Squashfs verificato.
  Build: pre-seed DB core/extra/multilib/tushios, build.sh senza
  --clean; restart host durante xorriso, resume senza --clean/re-seed
  stesso build-id. Dirty = docs altri agenti in tree, airootfs e86aca7.
- Binario A stock: Plymouth PASS, desktop nero, watchdog fallback
  esauriti -> TTY soccorso a ~15 min. Live desktop VM FAIL (TCG,
  come ISO9-13); watchdog messaggio/login PASS.
- Binario B (dichiarato, A bloccato): stessa VM da TTY soccorso,
  SSH guest (password+ufw+PasswordAuthentication solo-test in live),
  sddm/watchdog/reflector fermati, Xorg vt2, Calamares livello2
  (exec identica stock, diff solo commenti), input XTest guest
  (scripts/autotest/xtest.py). Gate mount.conf extraMounts PASS
  prima di Installa (mount-conf.txt).
- Welcome/Partitions/Users PASS a schermo; exec avviata
  17:26:53 UTC, utente tester, hostname tushios-pc, autologin OFF,
  erase vda 20GiB btrfs ESP512 swap none. cache=unsafe dichiarato.
- Exec: 18% +5m, 21% +20m, 31% +45m, 66% +70m; host reboot
  ~18:42 UTC uccide QEMU in exec (~+75m). Run NON CONCLUSIVA,
  disco cache=unsafe scartato. Si ripete binario B in install-14-02.
