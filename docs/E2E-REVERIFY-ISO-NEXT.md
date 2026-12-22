# Riverifica E2E Calamares sulla prossima ISO — piano operativo

> Scritto 2026-12-21 dopo run `install-13-22` (ISO13, FAIL postinstall
> `/proc`). **Non avviare finché la nuova ISO non è pronta e nessun
> altro QEMU/build è in corso** (host TCG 4 vCPU: contesa = tempi e
> possibile OOM). Script compagno:
> `scripts/autotest/install/e2e-reverify.sh` (checkpoint + watch +
> raccolta evidenze; la GUI resta guidata da screenshot, mai cieca).
> Procedura base e criteri storici: `docs/INSTALL-TEST-PLAN.md`.

## 1. Cosa ha fatto davvero run22 (riferimento, non da copiare alla cieca)

Evidenze: `docs/test-evidence/install-13-22/` (NOTES, command,
mount-log, session-tail, target-state{,2}, screenshot chiave);
run-dir `out/qemu-runs/install-13-22/` (shot ogni ~5 min).

- QEMU manuale (non i default di `run-install.sh`): q35, RAM
  **3072 MiB file-backed** (`guest-ram.bin`, share=on), TCG
  `thread=multi,tb-size=512`, `-cpu max -smp 4`, `nice -n 0`,
  `-vga std`, usb-tablet **+ usb-kbd**, NAT con hostfwd
  `127.0.0.1:2222-:22`, OVMF pflash 4M (VARS per-run), ISO cdrom IDE
  index=2, disco virtio-blk 20 GiB qcow2 `cache=unsafe,aio=threads`
  con iothread dedicato `num-queues=4`, `-boot order=d -no-reboot`,
  monitor **e seriale su socket unix** (non file).
- Automazione GUI: **bypass del desktop live**. Voce GRUB rescue +
  `console=ttyS0 audit=0` (solo test), login seriale, Xorg manuale
  su vt2, Calamares **livello 2** (welcome→partition→users, niente
  locale/keyboard/summary nella prima sequenza), input Xlib/XTest.
  Guest alleggerito: stop `sddm`/bootlog/reflector, `swappiness=10`.
  Quindi run22 **non prova** SDDM/greeter/desktop live ISO13.
- Tempi (UTC): start 12:45, welcome-ready ~12:51, exec avviata
  12:53:34; 18% +5m, 33% +33m, 53% +45m, 70% +69m, 83% +97m;
  ~14:33 pagine Posizione (Europe/Rome) e Tastiera (Italian) PASS;
  exec finale 14:35, **FAIL 14:36**. Totale ~111 min, di cui ~100 la
  prima exec (unpackfs). La sequenza è **exec → locale/keyboard →
  exec finale**: non aspettarsi "finished" dopo la prima exec.
- Fallimento: job finale `shellprocess@postinstall` exit 1,
  `mkinitcpio -P` → `ERROR: /proc must be mounted!`. Causa nel log
  mount: `No extra mounts defined. Does mount.conf exist?` —
  `mount.conf` stock senza `extraMounts`, nessun bind
  proc/sys/dev nel chroot target. Saltati fixhooks/grubcfg/
  bootloader/packages/umount: ESP vuota, niente initramfs/GRUB,
  launcher installer e account live `tushios` residui, snapper
  assente. Inoltre fstab con sole righe ESP+root senza
  `subvol=/@` né righe `@home/@snapshots/@var_log` (da riverificare:
  potrebbe essere secondo bug o conseguenza dell'abort).
  Esito onesto run22: **T-INS-01 FAIL**; boot da disco/login/desktop
  installato **NOT TESTED** (disco non avviabile).

## 2. Gate pre-volo (tutti, prima di accendere la VM)

1. ISO nuova identificata: path + SHA256 + commit/build dichiarati
   da chi l'ha buildata. Niente ISO "in scrittura".
2. `pgrep -a qemu-system-x86_64` vuoto; nessuna build mkarchiso in
   corso; ≥25 GiB liberi; registrare `free -m`.
3. Run-dir **nuova** (mai riusare `install-13-22`: disco e VARS
   inquinati dal FAIL; `cache=unsafe` = disco da buttare se host cade).
4. `e2e-reverify.sh preflight --iso <ISO> --run-dir <dir>`:
   registra sha256/dimensione, controlla QEMU/OVMF/spazio/contesa,
   crea checklist+verdetto. Non avvia nulla.

## 3. Due binari, verdetti separati (mai fonderli)

**Binario A — prodotto (primario).** Boot stock, niente rescue/
seriale/Xorg manuale: GRUB → Plymouth → SDDM/autologin → desktop
live a screenshot → Calamares dal desktop, pagine livello 1
(welcome, locale, keyboard, partition, users, summary, exec,
locale/keyboard se la sequenza le ripropone, exec finale, finished).
Solo A può dare PASS a "live desktop in VM" e T-INS-01 pieno.

**Binario B — regressione installer (solo se A è bloccato da
desktop/GUI).** Replica run22: rescue+`console=ttyS0`, Xorg vt2,
livello 2, XTest. Può dare PASS solo a "exec Calamares completata
(livello 2)"; live desktop resta FAIL/NOT TESTED dichiarato a parte.
B non maschera un fallimento di A.

In entrambi: **controllo anti-100-minuti-sprecati** prima del click
Installa — in guest leggere `/etc/calamares/modules/mount.conf` e
salvare l'output: devono esserci `extraMounts` con almeno `proc`
(attesi anche sys/dev/run; efivars se previsto dal fix). Se mancano:
STOP, FAIL immediato documentato, niente exec.

## 4. Parametri VM per la riverifica

Come run22 per confrontabilità, via script esistenti dove possibile:
UEFI OVMF, RAM 3072 MiB file-backed, smp 4, TCG tb-size=512,
`-vga std`, disco nuovo 20 GiB, NAT, `-no-reboot` in fase install.
Deviazioni note se si usa `run-install.sh`+`e2e-reverify.sh`:
seriale su file (non socket), niente usb-kbd/iothread/num-queues,
`DISK_CACHE=unsafe` opzionale e da dichiarare (flush ignorati).
Nessuna di queste cambia il prodotto testato; vanno scritte nel report.
Utente `tester`, hostname default `tushios-pc`, autologin OFF,
cancella disco intero, btrfs, swap none (piano §3).

## 5. Sequenza e checkpoint (screenshot obbligatorio a ognuno)

Usare `e2e-reverify.sh checkpoint <nome> PASS|FAIL|NOT-TESTED "nota"`
dopo aver guardato lo shot; `watch` durante le exec (shot ~5 min,
timeline con dimensione qcow2 e CPU QEMU).

| # | Checkpoint | Shot | PASS se |
|---|---|---|---|
| 1 | grub | `00-grub` | menu tema, voci fallback presenti |
| 2 | live-desktop (solo A) | `01-live-desktop` | pannello/wallpaper/icone, niente nero/applet-error |
| 3 | calamares-welcome | `02-welcome-ready` | requisiti verdi, disco 20 GiB visto |
| 4 | mount-conf-extraMounts | log testuale | `extraMounts` con proc (gate §3) |
| 5 | partition | `03-partition` | ESP 512 MiB + btrfs, swap none |
| 6 | users | `05-users-filled` | tester, autologin deselezionato, nessun rosso |
| 7 | exec1-progress | `07-install-<min>m` | % avanza; % ferma >20 min **e** qcow2 fermo = indagine, non attesa cieca |
| 8 | locale-keyboard | `08-posizione`,`09-tastiera` | Europe/Rome, Italian/Default |
| 9 | exec-finale | `10-final-exec` | postinstall+fixhooks+grubcfg+bootloader+packages+umount senza errori |
| 10 | finished | `11-finished` | pagina finale; QEMU esce al riavvio (`-no-reboot`) |
| 11 | grub-disco | `20-grub-disk` | boot **senza ISO**, stessa OVMF_VARS, menu TushiOS |
| 12 | sddm-login | `21-sddm` | greeter chiede password, niente autologin |
| 13 | desktop-installato | `22-desktop-installed` | login tester → desktop, niente icona installer |
| 14 | autotest-installed | log+summary | `--mode installed` senza FAIL (INST-01..17) |
| 15 | snapshot-grub | `23-grub-snapshot` | snapshot creato e voce GRUB al riavvio |

Budget TCG (da run22, host scarico): boot+setup 10–20 min,
exec totale ~100–120 min, boot disco+login 10–20 min, autotest
5–10 min. Riservare **~3 h**; host reboot/contesa a metà =
run **non conclusiva** (né PASS né FAIL prodotto), disco scartato
se `cache=unsafe`.

## 6. Criteri onesti

- **PASS T-INS-01**: binario A completo 1→13, nessun errore exec,
  nessun intervento correttivo non previsto.
- **PASS exec (livello 2)**: binario B 3→13; dicitura esatta nel
  report, live desktop non incluso.
- **FAIL**: errore exec (incluso ancora `/proc`), desktop live
  rotto in A, requisiti rossi con disco corretto, boot da disco
  impossibile/solo via menu OVMF manuale, autologin attivo, sudo
  senza password, residui live (account `tushios`, launcher,
  calamares installato), ESP/initramfs/GRUB assenti, fstab senza
  subvolumi corretti, autotest FAIL inspiegato.
- **NOT TESTED** (scriverlo, non ometterlo): tutto ciò che la run
  non ha raggiunto; in particolare hardware ASUS, BIOS, LUKS,
  dual-boot restano fuori da questa run UEFI/20 GiB.
- **Non conclusiva**: timeout solo-TCG, abort per tempi, contesa
  host scoperta dopo, drift config livello 2 vs stock.

## 7. Evidenze da raccogliere

In run-dir: `command-*.txt`, `started-*.txt`, `serial-*.log`,
`qemu-*.log`, `shots/*.png`, `timeline.tsv`, `checkpoints.tsv`,
`iso.sha256`, `mount-conf.txt` (guest), `session.log` Calamares
completo (non solo tail), `target-state.txt` (lsblk/fstab/subvolumi/
`ls /boot /boot/efi`/snapper/passwd/sudoers.d), autotest
`summary.md`, `verdict.md`. Copiare shot chiave+log in
`docs/test-evidence/install-<n>/` e aggiornare `docs/TEST-REPORT.md`
solo con esiti reali. A fine run: `monitor.py quit`, rimuovere
`guest-ram.bin`, conservare qcow2 finché il report non è chiuso.

## 8. ASUS X541U / ISO13 live "non funziona" (sintomo ignoto)

Nessuna dichiarazione di desktop funzionante su hardware: ISO13
live su ASUS è **NOT TESTED/FAIL da sintomo ignoto** finché Tushi
non riporta fase esatta (GRUB? blu? Plymouth? nero? TTY?) e foto.
Controllo statico repo (2026-12-21) — cosa è già in sorgente e
cosa può ancora rompersi:

- Greeter Wayland ISO12/13: `20-tushios-theme.conf`
  `DisplayServer=wayland`, compositor wrapper
  `tushios-greeter-compositor` (KWIN_DRM_DEVICES solo schede con
  display connesso → nouveau render-only esclusa; XKB da
  00-keyboard; env fallback watchdog con allowlist),
  `QT_QUICK_BACKEND=software`+layer-shell. Rischi: kwin greeter
  crasha su i915 Skylake/PSR, layer-shell-qt assente/rotto,
  rilevamento "connected" che esclude anche Intel (eDP non
  `connected` in sysfs → KWIN_DRM_DEVICES vuoto o sbagliato),
  autologin che parte prima che greeter rilasci DRM.
- Fallback greeter: `tushios.greeter=x11` via
  `tushios-greeter-select` (override 90-), voce "Grafica sicura"
  lo imposta con nomodeset. Rischio: su X541U Xorg greeter è
  proprio quello che crashava ISO10 (foto 2026-12-20) — il
  fallback può ripresentare il crash originale.
- Watchdog ISO13 G1: distingue greeter (uid sddm) da sessione,
  flip Wayland↔X11 una volta, livelli solo-Intel→software→
  no-autologin, poi stop SDDM+chvt3 con messaggio. Validato in
  simulazione (66 PASS), **gate VM/hardware aperti**
  (`docs/ISO13-G1-BOOT-SICURO.md`). Rischi: frame nero con
  processi vivi (present/PSR) non rilevabile — WARN noto;
  tempi FAST_FAIL/L3 su hardware lento; flip che consuma
  l'unico tentativo verso il server già noto rotto.
- Plymouth: hook dopo udev, prima di kms; `ShowDelay=0`,
  `DeviceTimeout=8`; quit con timeout 10 s + `pkill -9 plymouthd`
  prima di SDDM. Rischi: handoff Plymouth→kwin greeter su ibrido,
  early KMS nouveau in initramfs (hook `kms` resta) che si
  incastra prima ancora di SDDM, blu lungo da lettura USB
  initramfs ~211 MiB.
- Voci GRUB fallback in primo piano: Senza NVIDIA
  (`nouveau.modeset=0`+blacklist), Grafica sicura (nomodeset+
  greeter x11), Avvio dettagliato (no Plymouth, loglevel=7),
  Console di soccorso (multi-user, niente SDDM/watchdog).
  Protocollo discriminante già in `docs/HARDWARE-ASUS-X541U.md`
  (una variabile per boot, foto+tempi, log da TTY prima del
  riavvio): resta quello, aggiornato col sintomo nuovo.
