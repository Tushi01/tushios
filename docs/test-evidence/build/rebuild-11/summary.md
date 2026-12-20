# ISO11 rebuild — 2026-12-20 sera

- HEAD build: 8993780 (integrazione 1457d7c + fix lsb-release 0b1706e/8993780)
- ISO: out/tushios-2026.12.20-x86_64.iso, 3.795.337.216 byte (3,53 GiB,
  sopra target 2,5-3,5 GB: delta umu-launcher/lib32 + aggiornamenti repo)
- SHA256: 0eb3722cf43ee865cbe29ed5a4e9dce93dd42e5ab566649a203dcd7ae1a904b4
  (sha256sum -c OK; airootfs.sha512 OK; squashfs reale ispezionato)
- Pacchetti: 1184 (+81 vs ISO10 1103)
- Contenuto: 45 PASS / 0 FAIL (content-checks.txt)
- Pacchetti nuovi/aggiornati in ISO: tushios-gaming 0.1.0-1,
  tushios-emergency 0.1.0-1, tushios-recovery 0.2.0-1,
  tushios-updater 0.2.0-1, tushios-welcome 0.3.0-2 (Assistant+gaming),
  tushios-windows-apps 0.3.0-1 (GE-Proton S1), umu-launcher 1.4.4-1,
  tushios-branding 0.1.0-7 (fornisce lsb-release), calamares-config -14.
  Steam/Heroic/Lutris/GameMode NON preinstallati (opt-in I5).
- Test host: updater 18, recovery 43, emergency 22 (1 skip), gaming 26,
  windows-apps 45 (1 skip), welcome 49 in airootfs ISO11 (PyQt6 vero).
- Fix build: umu->zenity->lsb-release confliggeva con /etc/lsb-release
  airootfs; customize_airootfs.sh non gira su questo host (mount
  vietato); branding provides/conflicts lsb-release + shim lsb_release.
  Prefetch: abilitato [multilib] nel pacman.conf del chroot build.
- VM live TCG (boot-uefi-11/): Plymouth TushiOS a 60 s, schermo nero a
  180/300 s = limite noto llvmpipe/TCG ISO9/10, desktop NON dichiarato,
  autotest non raggiungibile. Gate KVM/hardware aperto.
