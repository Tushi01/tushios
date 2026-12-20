# NOTE installato host-side ISO6 (install-hostside-06, 2026-12-20)

ISO6 `b15e649f…` (1073 pkg, HEAD `d627072`). **NON è
un'installazione Calamares end-to-end**: disco costruito host-side
replicando il metodo `../install-hostside/NOTES.md` (extract
squashfs+kernel via archroot, overlay+ownership bind, chroot con
`inner-config.sh` adattata: niente service autotest oneshot,
autotest manuale post-boot da seriale; postinstall reale con shim
findmnt; mkfs.btrfs --rootdir @/@home/@snapshots/@var_log; ESP
512MiB mtools; GPT Python; qcow2 24G). Deviazioni identiche a
ISO5 (xattr/capability perse, dbus-helper 4510, /home/tushios
nascosta in @, GRUB mkimage+cfg manuale poi rigenerato da
grub-btrfsd in guest, harness serial-getty root). Utente `tester`
(password di test nota al team), hostname tushios-pc, it_IT, it,
Europe/Rome, niente autologin. Boot QEMU UEFI TCG 3072 MiB, no ISO.

## Esiti boot 1 (09:21 UTC)
- Plymouth PASS; SDDM/Xorg partiti ma **greeter segfault**
  (`sddm-helper exited with 11`, ~25 s dopo Connect): schermo
  nero, login GUI impossibile, welcome installato/scheda backup/
  banner Flathub/kup KCM GUI/update UX password NON verificabili
  in GUI. Stessa regressione della live ISO6 (controllo ISO5
  desktop PASS stesso host). Triage: disabilitato
  `DisplayCommand=/etc/sddm/Xsetup-tushios` nel guest + restart
  sddm → greeter segfault identico: **Xsetup non è la causa**
  (deviazione guest dichiarata, disco di test).
- `systemctl --failed` primo boot: systemd-oomd.service/.socket +
  systemd-timesyncd (transitorio noto ISO5, BOOT-04 FAIL).
- Firstboot PASS: tushios-firstboot completato, Flathub pronto,
  stamp `firstboot-done`+`flathub-done`, remote system flathub.

## Autotest installed (seriale, pre-login GUI impossibile)
- Come tester: 40 PASS 4 FAIL 10 WARN 3 SKIP (FAIL da permessi
  /boot/grub+snapper config).
- Come root (HOME=/home/tester): **46 PASS, 1 FAIL, 7 WARN,
  3 SKIP**. FAIL solo BOOT-04 (oomd/timesyncd primo boot).
  WARN: BOOT-03/SVC-05 pre-login, SVC-04 bluetooth VM, SKEL-03,
  INST-04 pre-snapshot, INST-14 kxkbrc, INST-16 heic.
- **INST-01..13,15,17 PASS** inclusi: INST-03/11 snapper senza
  workaround (`SNAPPER_CONFIGS="root"`, `snapper -c root list`
  ok), INST-12 cups.socket enabled / cups.service+cups.path
  disabled, INST-15 updater 0.1.3, INST-17 Orca binding
  pre-login (post-primo-login GUI non verificabile: greeter KO).

## Check seriali mirati (checks-serial.txt, snapshot-serial.txt)
- Snapshot snapper 1 `hostside06-primo` creato; grub-btrfsd ha
  rigenerato grub.cfg con submenu `TushiOS snapshots`,
  grub-btrfs.cfg 2 menuentry. PASS.
- `tushios-update --version` = 0.1.3; `--check` senza shim:
  fakeroot presente (2:1.37.2-1), checkupdates eseguito, esito
  rc=7 rete/mirror irraggiungibile in NAT senza proxy (messaggio
  italiano leggibile, niente falso errore fakeroot).
- kup 6.8.4-1 installato; `/usr/share/applications/kcm_kup.desktop`
  presente, `Name[it]=Copie di sicurezza` (etichetta IT reale,
  non "Backup"). Apertura GUI non verificata (greeter KO).
- Feedback off PASS installato: tester PlasmaUserFeedback
  FeedbackLevel=0. Resolved masked, ss vuoto, ufw
  deny/allow/disabled(routed).

## NON dimostrato
Login GUI/welcome installato (scheda Proteggi i tuoi file, banner
Flathub), kup GUI/backup/ripristino, update UX password annullata,
Orca post-login/Meta+Alt+S, SDDM indicatore IT, autotest 0 FAIL
post-login, update/rollback ISO6, exec Calamares, LUKS, BIOS.
Blocco principale: regressione sessione/greeter ISO6 da isolare
(delta in ../boot-uefi-06/NOTES-iso6-live.md) e fixare prima di
qualsiasi release; poi riverifica GUI completa.
