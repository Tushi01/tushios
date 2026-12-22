# Riverifica E2E install-14-02 (ISO e86aca7, 2026-12-21)
Ripetizione binario B dopo install-14-01 non conclusiva (host reboot
in exec). Binario A gia' dichiarato FAIL desktop TCG in run01.
- GRUB menu tema + fallback PASS (00-grub-1), voce Console di
  soccorso selezionata a mano, boot multi-user, login TTY, SSH guest
  (password+ufw+PasswordAuthentication solo-test live), servizi
  concorrenti fermati (pacman-init/reflector/flathub/bootlog/timer),
  swappiness=10, Xorg vt2, Calamares livello2 exec identica stock,
  gate mount.conf extraMounts PASS prima exec, XTest guest.
- Welcome/Partitions/Users PASS; exec avviata 19:07:34 UTC,
  tester/tushios-pc/autologin OFF, erase vda20 btrfs ESP512 no swap,
  cache=unsafe dichiarato, RAM3072 smp4 TCG tb512 vga std nice0.
- Exec: 24% +20m, 65% +50m, 79% +75m, prima fase completata,
  pagina Location Europe/Rome a +85m (07-install-85m). Host reboot
  ~20:37 UTC uccide QEMU prima di Keyboard/exec finale: run NON
  CONCLUSIVA, disco cache=unsafe scartato. Exec finale/boot da
  disco/login/desktop installato NOT TESTED.
