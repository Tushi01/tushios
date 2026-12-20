# NOTE run ISO6 live (boot-uefi-06, 2026-12-20)

ISO `tushios-2026.12.20-x86_64.iso` SHA256
`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`
(verificata), 1073 pkg, HEAD buildato `d627072`. QEMU UEFI OVMF,
TCG senza KVM, smp2, vga virtio, disco qcow2 24G vuoto, RAM
file-backed. Host reboot ~ogni 2h (osservato 08:27 UTC, QEMU ucciso
a metà runlive; QEMU/OVMF ripristinati da cache dpkg).

## Boot 1 (2560 MiB, 08:04 UTC) e boot 2 (3072 MiB, 08:29 UTC)
- GRUB italiano PASS (shot-00-boot-0008s), Plymouth TushiOS PASS
  (shot-00-boot-0180s / shot-02f-desktop).
- **Desktop/welcome/Start MAI raggiunti in ISO6**: schermo nero
  (Display output is not active) da ~7 min in poi, entrambe le RAM.
- Da tty3 (login `tushios` senza password): sessione Plasma
  autologin partita (sddm 09:33 CET boot2) e terminata da sola
  dopo ~6 min (`sddm-helper exited successfully` 09:39:30);
  ksplashqml coredump, kded6/portal failed, kwin
  `Couldn't start kglobalaccel ... ServiceUnknown`, plasmashell
  `no Qt platform plugin could be initialized`. Greeter SDDM
  successivo: segfault `sddm-helper exited with 11` ~25-40 s dopo
  Connect, in entrambi i boot. Restart sddm a mano: stesso esito.
- Evidenze: diag06.txt (2560), diag06-3072.txt, journal-live.txt,
  shot-01f-tty3, shot-01h-diag.

## Controllo ISO5 (stesso host/config, 3072 MiB, 08:58 UTC)
- ISO5 `c97b456a…` (.bak): desktop + welcome LIVE raggiunti a
  ~8 min (shot-04d-iso5). **La regressione è nel delta ISO6**,
  non nell'ambiente. Delta contenuto: firstboot dispatcher/timer,
  kup+libgit2+llhttp, welcome 0.2.0-7, updater 0.1.3-2,
  calamares-config 0.1.0-13, fakeroot, feedback KDE off, resolved
  masked, Orca launcher, Xsetup DisplayCommand. Causa non isolata
  in questa finestra (Xsetup escluso sul disco installato, vedi
  install-hostside-06/NOTES.md).

## Autotest/vmchecks live (boot2, da tty3 via NAT)
- Autotest live: **33 PASS, 3 FAIL, 3 WARN, 17 SKIP** result=FAIL.
  FAIL: BOOT-03 (plasmashell assente), BOOT-04 (8x
  drkonqi-coredump-processor failed), SVC-05 (PipeWire inactive).
  WARN noti: SVC-04, SKEL-03, SKEL-04.
- Sicurezza PASS: `ss -tulnp` solo cupsd 127.0.0.1/[::1]:631;
  ufw active deny(in)/allow(out)/disabled(routed), regole KDE
  Connect solo LAN private; sshd/avahi/cups disabled,
  cups.socket+bluetooth enabled, **systemd-resolved masked**,
  networkd masked. Niente listen 53/5353/5355.
- Feedback KDE off PASS in live: `~/.config/PlasmaUserFeedback`
  con `FeedbackLevel=0`.
- vmchecks: bluetoothctl appeso >7 min senza controller (noto),
  interrotto con Ctrl-C, resto raccolto (vmchecks-live.txt).

## NON dimostrato in live ISO6
Desktop/Start/welcome screenshot, pagine Calamares (Utenti checkbox
autologin OFF, Partizioni senza ERROR swap, requisiti): bloccate
dal crash sessione/greeter. Da rifare dopo fix regressione.
