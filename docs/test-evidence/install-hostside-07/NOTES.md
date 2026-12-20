# NOTE installato host-side ISO7 (install-hostside-07, 2026-12-20)

ISO7 `fb5fc1b9…` (1073 pkg, fix greeter/ksplash software
`ac0197e`). **NON è un'installazione Calamares end-to-end**: disco
costruito host-side replicando `../install-hostside/NOTES.md` e gli
script `out/qemu-runs/hostside06/` copiati in `hostside07/` (extract
squashfs+kernel via archroot: 371374 file; overlay+ownership bind;
chroot `inner-config.sh` identica; postinstall reale rc=0 con shim
findmnt; mkfs.btrfs --rootdir @/@home/@snapshots/@var_log; ESP
512MiB mtools; GPT Python; qcow2 24G, pristine salvata). Deviazioni
identiche a ISO5/ISO6. Utente `tester`, hostname tushios-pc, it_IT,
Europe/Rome, niente autologin. Boot QEMU UEFI TCG 3072 MiB, no ISO,
11:37:30 UTC (command.txt).

## Esiti

- **Greeter installato PASS**: IT, indicatore tastiera **IT**,
  sessione Plasma Wayland, nessun autologin, ora CET corretta
  (shot-03-4min, shot-04-greeter5min). CPU greeter **4,6%** a
  elapsed 104 s → **2,6%** a elapsed 212 s, RSS ~106–114 MiB
  (backend software; GL ISO6: 169–183%, ~340 MiB). Nessun coredump
  pre-login. Firstboot: stamp `firstboot-done`+`flathub-done`,
  remote system flathub.
- Login GUI tester accettato (shot-05-login-typed) ma **sessione
  Plasma non raggiunge il desktop**: `kwin_wayland` SIGSEGV a
  ciclo (restart count 3→10 tra 12:45 e 12:51 CET, coredump ~9 MiB
  ogni 40–100 s, checks-installed.txt), schermo nero, dopo ~12 min
  ritorno al greeter (shot-11-desktop-2, 12:55). Secondo login
  12:56: stesso ciclo kwin (SIGSEGV 12:58:49, 12:59:42).
  ksplash software: CPU **4,3%**/119 MiB primo login, **0,6%**/
  54 MiB secondo login. Welcome autostart e plasmashell partono
  (processi vivi) ma senza kwin stabile niente GUI utilizzabile:
  welcome backup/banner, Start, kup GUI, update UX password
  annullata, Orca GUI **NON verificabili** in questa finestra.
  Stesso crash-loop kwin della live ISO7 (boot-uefi-07): il fix
  greeter/ksplash software è efficace ma non basta; in bisezione
  ISO6 su disco installato la sessione aveva raggiunto il desktop
  (T0/T4), quindi crash intermittente dipendente da
  carico/timing TCG, non deterministico.
- `systemctl --failed` primo boot: systemd-oomd.service/.socket +
  systemd-timesyncd (noto da ISO5/ISO6, BOOT-04).
- Autotest installed (seriale root, HOME=/home/tester, post-login):
  **47 PASS, 2 FAIL, 6 WARN, 3 SKIP**. FAIL: BOOT-04
  (oomd/timesyncd), **INST-17 Orca** (`_launch` assente in
  kglobalshortcutsrc tester post-login: binding Meta+Alt+S non
  registrato, sessione mai stabilizzata). BOOT-03 PASS
  (plasmashell vivo al check). WARN: SVC-04, SKEL-03/04, INST-04
  (pre-snapshot), INST-14, INST-16.
- Check seriali (checks-installed.txt): snapshot snapper 1
  `hostside07-primo` creato rc=0, ma **`/boot/grub/grub-btrfs.cfg`
  assente** a ~1 min e a ~3 min dallo snapshot nonostante
  grub-btrfsd active/enabled (submenu snapshots presente in
  grub.cfg): da riverificare a regime. kup 6.8.4-1 presente,
  `tushios-update --version` 0.1.3, `--check` rc=7 rete NAT
  (messaggio IT, niente falso errore fakeroot).
  `tushios-welcome --check` rc=0: modalità installato, flathub
  pronto, kup presente. Orca 51.2-1 installata, launcher presente,
  binding assente (sopra). Feedback tester FeedbackLevel=0.
  ufw deny/allow/disabled(routed); ss: cupsd localhost:631,
  kdeconnectd 1716/5353 (regole LAN).

## NON dimostrato

Desktop/welcome installato (scheda backup, banner Flathub), Start,
kup GUI/backup/ripristino, update UX password annullata, Orca
post-login/Meta+Alt+S, autotest 0 FAIL, voci snapshot GRUB
generate, update/rollback ISO7, exec Calamares, LUKS, BIOS.
Blocco unico: crash-loop kwin_wayland su virtio/TCG in questa
finestra (live e installato). Prossimo passo: isolare kwin
(stack coredump, backend drm/GL, env sessione) o riverifica
KVM/hardware.
