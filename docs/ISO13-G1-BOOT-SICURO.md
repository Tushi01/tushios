# TushiOS ISO13 G1 — Boot sicuro (audit C P0)

> Base: ISO12 chiusa (greeter SDDM Wayland). Fonte: `docs/AUDIT-ISO13.md`,
> `docs/ROADMAP-ISO13.md` gruppo G1, `docs/audit-iso13-parts/C-boot-hardware-rescue.md`
> proposte P0 1–4 + P1-7 (Plymouth installato). Stato: **implementato in
> sorgente, validato con test host/simulazione; gate VM e hardware aperti**
> (vedi sotto). Nessuna build ISO in questo gruppo.

## Problema → miglioramento

La rete anti-schermo-nero esisteva, ma l'ultimo metro mancava: il
messaggio di soccorso veniva scritto su tty2/tty3 senza commutare il VT,
non esisteva una voce console senza grafica, l'installato non aveva le
voci fallback della live, il watchdog confondeva il kwin del greeter con
quello della sessione (FAST_FAIL e L3_WAIT mai reali, crash-loop
inquinato dal pid del greeter, nessuna escalation del greeter) e
l'installato perdeva `DeviceTimeout` di Plymouth.

## Cosa è cambiato

### 1. Fallback TTY che commuta davvero (P0-1)

`tushios-session-watchdog`, a livelli 1–3 esauriti e una sola volta per
boot: ricontrolla che una sessione sana non sia arrivata nel frattempo
(login manuale lento), poi `systemctl stop sddm.service` (timeout 20 s,
rilascia DRM/VT), `systemctl start getty@tty3`, messaggio di soccorso su
tty2/tty3, `chvt 3` (fallback `chvt 2`, poi istruzione Ctrl+Alt+F2/F3 nel
journal). Ogni passo è nel journal. Niente `isolate multi-user.target`:
ucciderebbe anche il watchdog stesso a metà sequenza; stop sddm + chvt è
la sequenza minima sicura. Testo aggiornato con `tushios-emergency scan`,
voce Console e submenu installato; stesse istruzioni in `/etc/issue` e
`/etc/motd`.

### 2. Voce "Console di soccorso (senza grafica)" (P0-2)

Live GRUB UEFI + syslinux BIOS, in primo piano prima di "Opzioni
avanzate": `loglevel=7 systemd.show_status=true plymouth.enable=0
systemd.unit=multi-user.target` (niente quiet/splash, cursore VT
visibile). KMS resta attivo di proposito (niente `nomodeset`): dalla
console si può ancora provare `sudo systemctl restart sddm` o
`startplasma-wayland`; se è il KMS a incastrarsi, la voce è "Grafica
sicura". Il watchdog non parte in multi-user (WantedBy graphical), le
getty tty2/tty3 sono già abilitate, `tushios-emergency` CLI è
raggiungibile dopo il login live. Tema GRUB alzato a 6 voci visibili
(box 308 px, top 32%, progress bar ancorata di conseguenza; layout
verificato a calcolo per 800×600/1024×768/1920×1080).

### 3. Voci fallback sull'installato (P0-3)

Nuovo `/etc/grub.d/41_tushios_fallback` (in airootfs: unpackfs lo copia
nell'installato prima di grubcfg/bootloader; resta sul disco per
aggiornamenti kernel, grub-btrfsd e riparazione GRUB di Emergenza).
Genera a ogni `grub-mkconfig` il submenu **"TushiOS: avvio di soccorso"**
con Senza NVIDIA / Grafica sicura (nomodeset + `tushios.greeter=x11`) /
Avvio dettagliato / Console di soccorso. Root, kernel, initrd e cmdline
di base sono derivati come fa `10_linux` (variabili `GRUB_DEVICE*` di
grub-mkconfig, `grub-mkconfig_lib`): LUKS (`cryptdevice=`/`root=` in
`GRUB_CMDLINE_LINUX_DEFAULT`), Btrfs (`rootflags=subvol`), /boot
separata restano quelli della voce normale; dalla cmdline vengono tolti
solo i token che ogni voce ridefinisce. Best-effort: exit sempre 0,
senza kernel/initrd nessuna voce (uno script grub.d che fallisce
romperebbe grub-mkconfig). Eseguibilità: 755 in `iso/profiledef.sh` +
chmod riasserito in `postinstall.sh` prima di grubcfg. Drift recovery
chiuso: `loglevel=7` anche in `grubcfg.conf` (c'era solo in
`etc/default/grub`).

Non implementato di P0-3 (valutazione): registrare la voce live che ha
funzionato e proporla come default installato. Richiede un canale
live→Calamares→welcome che oggi non esiste; le voci installate rendono
il caso recuperabile senza editare cmdline. Da ridiscutere se il gate
hardware mostra che serve.

### 4. Watchdog: greeter ≠ sessione + escalation greeter (P0-4)

- Classificazione per uid da `/proc/<pid>/status`: greeter = utente
  `sddm` (kwin_wayland, Xorg/X, sddm-helper), sessione = kwin con uid
  diverso + plasmashell. Uid greeter non risolvibile → degrado al
  comportamento storico, niente indovinelli.
- Salute solo su sessione: greeter vivo + autologin senza sessione =
  FAST_FAIL (90 s), non HARD_DEADLINE; L3_WAIT (120 s) reale col greeter
  vivo; crash-loop sessione e greeter contati separatamente.
- Greeter fallito (mai visto entro FAST_FAIL, crash-loop display
  server, display mai visto con helper presente, o sparito senza
  sessione dopo grazia 30 s — anche senza
  autologin: non è "idle") → **flip Wayland↔X11 una volta per boot**
  (override `95-tushios-greeter-fallback.conf`, dopo il 90- da cmdline;
  marker in /run; reset lo rimuove solo a boot nuovo) + restart SDDM,
  senza consumare un livello sessione. Niente flip verso Wayland con
  `nomodeset` (senza DRM è impossibile): si va ai livelli/TTY.
- Env livelli 1–2 (`KWIN_DRM_DEVICES`, renderer software) ora letta
  anche dal wrapper compositor del greeter, con allowlist (mai source).
- Tetto totale invariato in spirito: flip (max 1) + livelli 1–3, poi
  console di soccorso commutata. Mai loop infinito.

### 5. Plymouth installato (P1-7)

`postinstall.sh` riscrive `plymouthd.conf` con `Theme=tushios`,
`ShowDelay=0`, `DeviceTimeout=8` come la live (prima perdeva gli ultimi
due). `tushios-calamares-config` sha256 aggiornati (pkgrel 17 col drift
recovery; la parte postinstall è entrata col commit G3 che ha
toccato lo stesso file).

## Rischi / impatti

- Stop SDDM al fallback TTY: se l'utente stava ancora tentando il login
  manuale oltre L3_WAIT (120 s) viene interrotto — ma a quel punto i
  livelli sono dichiarati esauriti e la console è la strada dichiarata;
  il ricontrollo sessione-sana protegge il login riuscito nel frattempo.
- Flip greeter: un restart SDDM in più solo quando il display server è
  morto; override 95- deve vincere sul 90- da cmdline (ordine alfabetico
  conf.d, da verificare in VM: journal SDDM / processo greeter reale).
- `41_tushios_fallback` replica la logica root di `10_linux`: se GRUB
  cambia variabili/libreria, le voci possono degradare (mai rompere
  grub-mkconfig: exit 0). Una sola serie di voci (kernel linux-lts o
  primo vmlinuz-*): kernel aggiuntivi restano sulla voce normale/avanzate.
- Prestazioni: nessuna a regime; watchdog aggiunge solo letture
  `/proc/<pid>/status` ai poll esistenti.

## Test (host/simulazione, eseguiti)

- `tushios-session-watchdog selftest`: **17 PASS** (sana, nouveau→L1,
  greeter vivo/sessione morta L1–3 + stop/chvt/messaggio, anti-spam,
  reset, nofallback, L3 sano, idle, flip, reset flip meta-boot/boot
  nuovo, greeter crash-loop, installato greeter morto, X11 vivo,
  nomodeset senza flip Wayland, display sparito, helper senza display).
- `scripts/autotest/test-session-fallback.sh`: sezione A statica
  (console GRUB/syslinux, tema 6 voci, 41 script+755, postinstall
  Plymouth/chmod, recovery loglevel), simulazione `41_tushios_fallback`
  con mock grub-mkconfig_lib (LUKS+Btrfs: 4 voci, cryptdevice
  preservata, root UUID+subvol, senza kernel exit 0 vuoto), wrapper
  greeter env fallback, sezione C C1–C14 (inclusi flip, crash-loop
  greeter, tetto flip+L1–3=4 restart poi chvt). Esito esecuzione
  finale gruppo: **66 PASS, 0 FAIL, 1 WARN**; WARN noto invariato:
  kwin+shell
  vivi ma nessun frame (present/PSR) non rilevabile a processi.

## Gate aperti (NOT TESTED)

- **VM**: boot voce Console UEFI+BIOS (login testuale,
  `tushios-emergency scan` da lì); installato con submenu soccorso e
  boot di ogni voce (incl. LUKS e Btrfs); fault-injection sessione
  morta → screenshot console commutata senza tasti; greeter Wayland
  ucciso → flip X11 effettivo (e viceversa senza nomodeset);
  grub-repair da live conserva le voci; tema GRUB 6 voci a video.
- **Hardware ASUS X541U** (gate finale di Tushi, P0-5 audit C): voci
  1–5 live, greeter Wayland ISO12, tempi, foto, bootlog USB. Finché
  manca, "mai schermo nero" è dimostrato in simulazione, non sul
  campo: hang early-KMS e pannello senza modeset restano fuori portata
  (bootlog su USB + voce fallback al riavvio sono l'evidenza/strada).
