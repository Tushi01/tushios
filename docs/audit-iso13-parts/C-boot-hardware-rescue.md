# Audit ISO13 — Area C: Boot / ISO / hardware + Rescue

Data: 2026-12-20. Solo audit, nessuna modifica al codice, nessuna build.
Snapshot: HEAD `511cb39` (workstream J), con ISO12 in corso in altro
workstream (greeter Wayland `815ecc5`, nomodeset→greeter X11 `d2a998d`,
ldconfig live `4b3d2e1`, fallback TTY umano `511cb39`). Questo audit
fotografa quello stato senza interferire: dove ISO12 non è ancora
validata su hardware è detto esplicitamente.

## Verdetto in una riga

La catena di fallback è diventata seria (4 voci live in primo piano,
Plymouth che cede sempre, watchdog sessione a 3 livelli, bootlog su
USB, getty tty2/tty3, emergency da live), ma **"errore grafico →
console testuale, mai schermo nero" non è ancora garantito**: il
messaggio di soccorso finale viene scritto su tty2/tty3 senza mai
commutare il VT (l'utente resta sullo schermo nero/grigio del VT
grafico), non esiste una voce di boot "console senza grafica", il
watchdog confonde il kwin del greeter con quello della sessione, e
sull'installato i fallback grafici della live non esistono affatto.
Questi quattro punti sono i P0 di ISO13.

## Evidenze

### Caso guida ASUS X541U (ibrido Intel + NVIDIA 920MX/nouveau)

- ISO10 live: menu GRUB ok, blu ~25 s, Plymouth ~70 s, poi nero,
  desktop mai visto (`docs/HARDWARE-ASUS-X541U.md`, forense con
  ipotesi H1–H6 e protocollo di discriminazione; journal/`lspci`
  del boot reale mai recuperati).
- Evidenza successiva (foto, riportata in
  `iso/airootfs/etc/sddm.conf.d/20-tushios-theme.conf`): SDDM
  active ma greeter Xorg (`/usr/bin/X -nolisten tcp -seat seat0
  vt2`) dumped core, "Attempt 2/3: Display server vt2 failed" —
  nel task di questo audit: core dump Xorg 3×, e
  `startplasma-wayland` lanciato a mano **funziona**. Lettura: la
  sessione Wayland sul percorso i915 è sana; il colpevole dimostrato
  è il greeter Xorg su ibrido PRIME, non kwin/sessione. Questo
  rafforza la scelta ISO12 (greeter Wayland) e ridimensiona H4.
- Grigio vuoto post-home con Ctrl+Alt+F inerte e tty2 raggiungibile
  prima (`docs/BOOT-CHAIN-AUDIT.md` Appendice I): pila grafica che
  ha preso il VT e non cede; ldconfig a ogni boot live (~37 s su
  X541U) è un gate seriale rimosso da ISO12, ma non dichiara di
  curare il grigio.
- **Non ancora provato su hardware**: greeter Wayland ISO12, voce
  nomodeset con greeter X11, watchdog con tempi 90/300/900 s,
  fallback TTY workstream J, skip ldconfig. Tutta la validazione
  X541U è ancora da fare sulla prossima ISO; finché manca, ogni
  "fix" sopra è statico + test host/mock.

### Test esistenti (host/mock, nessuna VM in questo audit)

- `scripts/autotest/test-session-fallback.sh`: 41 PASS / 1 FAIL /
  1 WARN allo snapshot del workstream F; il FAIL (watchdog non
  eseguibile in ISO, mancava `file_permissions` 755) è stato chiuso
  in `e86a99f` — verificare che il test ora passi intero.
- Watchdog selftest interno: 8 PASS (workstream J).
- Emergency: 22 test host (21 PASS, 1 skip), logica pura + helper
  con mock; GUI e operazioni vere non provate
  (`docs/EMERGENCY-MODE.md`, gate VM/hardware aperto).
- Matrice VM grafica G1–G8 definita in `docs/BOOT-CHAIN-AUDIT.md`
  ma non eseguita per intero (in particolare G4 BIOS+nomodeset e
  G7 watchdog in ISO vera).

## 1. Menu di boot attuale

Bootmodes (`iso/profiledef.sh`): `bios.syslinux` + `uefi.grub`.
Niente `efiboot/`/systemd-boot, niente PXE, niente UEFI IA32
(tablet 32-bit UEFI restano fuori), niente ARM. Kernel unico
`linux-lts`, nessun secondo kernel di riserva.

Voci live identiche in GRUB UEFI (`iso/grub/grub.cfg`) e syslinux
BIOS (`iso/syslinux/archiso_sys.cfg`), timeout 5 s, fallback in
primo piano senza submenu (scelta giusta, nata dal bug X541U):

| # | Voce | Parametri chiave | Splash |
|---|---|---|---|
| 1 | Avvia TushiOS - prova e installa | `quiet splash loglevel=3 systemd.show_status=false vt.global_cursor_default=0 fsck.mode=skip copytoram=no cow_spacesize=2G` | sì |
| 2 | Senza NVIDIA - solo Intel | come 1 + `nouveau.modeset=0 modprobe.blacklist=nouveau rd.driver.blacklist=nouveau` | sì |
| 3 | Grafica sicura (nomodeset) | `nomodeset plymouth.enable=0 tushios.greeter=x11`, niente splash | no |
| 4 | Avvio dettagliato (no Plymouth) | `loglevel=7 systemd.show_status=true plymouth.enable=0` | no |
| submenu | Memtest86+ (UEFI/BIOS), firmware UEFI, riavvia, spegni; syslinux anche "Avvia sistema esistente" | | |

Punti forti: parità BIOS/UEFI verificata da test; `gfxmode=auto` +
`gfxpayload=keep` (niente cambio modo GRUB→kernel); tema GRUB
alzato a 5 voci visibili (`iso/grub/themes/tushios/theme.txt`,
altezza 262 px, `scrollbar=false`); microcode incorporato
nell'initramfs, niente initrd ucode separati (bug prima ISO già
chiuso); memtest presente in entrambe le modalità.

Gap del menu live:

1. **Nessuna voce console/emergenza testuale.** Tutte e 4 le voci
   puntano a `graphical.target` con autologin: se la pila grafica
   muore in un modo che il watchdog non copre (o il VT è
   incastrato), l'utente non ha una strada dichiarata per arrivare
   a una console — deve sapere da solo Ctrl+Alt+F3, che nel caso
   grigio X541U non ha funzionato. Manca una voce tipo "Console di
   soccorso (senza grafica)" con
   `systemd.unit=multi-user.target plymouth.enable=0` (+ eventuale
   `nomodeset`), da cui lanciare `tushios-emergency` CLI o riparare
   a mano. È anche l'unica via per usare Emergency quando è la
   live stessa a non dare desktop: oggi Emergency è una GUI che
   dipende dallo stesso stack grafico che potrebbe essere rotto.
2. **Combinazioni diagnostiche non offerte**: "solo-Intel senza
   Plymouth" (le due variabili più probabili sul X541U) e
   `i915.enable_psr=0` (H3) si ottengono solo editando la voce con
   `e` su tastiera mappata US. Vanno bene in un submenu "Diagnosi
   avanzata", non in primo piano.
3. **Etichetta "solo Intel" fuorviante su ibridi AMD+NVIDIA**: la
   blacklist funziona uguale e il desktop va sulla AMD; è un
   problema di nome ("Senza NVIDIA" da solo basterebbe), ma un
   utente AMD può scartare la voce giusta.
4. **Nessuna memoria del fallimento**: timeout 5 s → parte la voce
   1, cioè quella nera sul suo hardware; in live la non-persistenza
   è strutturale, ma sull'installato (vedi sotto) un meccanismo
   tipo recordfail/savedefault è possibile e assente.
5. GRUB live non offre chainload del sistema installato/Windows
   (syslinux sì, "sistema esistente"): asimmetria minore.
6. Secure Boot: ISO e GRUB installato non firmati, niente shim
   (`docs/SECURE-BOOT.md`, guida onesta con sbctl non testata).
   È il nero più precoce: nessuna voce può curarlo, va disattivato
   da firmware. Scelta dichiarata, resta il primo muro per utenti
   Windows 11 con SB attivo di fabbrica.

### Menu del sistema installato: il buco più grande

L'installato ha solo: voce normale (`quiet splash …`,
`iso/airootfs/etc/default/grub` + `grubcfg.conf` Calamares), voce
recovery `single plymouth.enable=0 systemd.show_status=true`
(sottomenu avanzate), submenu snapshot grub-btrfs, Windows via
os-prober. **Non esistono** le voci "Senza NVIDIA", "Grafica sicura
(nomodeset)", "Dettagliato", "Console": chi installa da una live
che partiva solo con un fallback si ritrova al primo boot su disco
con la sola voce normale — proprio quella che sul suo hardware è
nera — e deve editare la cmdline a mano (il commento in
`etc/default/grub` lo ammette e spiega i parametri da aggiungere:
è documentazione per noi, non una strada per l'utente ex-Windows).
Inoltre drift già presente: la recovery in `grubcfg.conf` manca di
`loglevel=7` rispetto a `etc/default/grub`, e il tema GRUB live
non viene installato (menu navy testuale, dichiarato).

Proposta (P0): generare le voci fallback anche sull'installato con
uno script `/etc/grub.d/41_tushios_fallback` (sopravvive a
`grub-mkconfig`, quindi anche alla riparazione GRUB di Emergency e
agli aggiornamenti kernel), con le stesse 4 voci live adattate
(niente parametri archiso; nomodeset con `tushios.greeter=x11`;
console con `systemd.unit=multi-user.target`). In più, se in live
l'utente ha dovuto usare una voce fallback per arrivare al
desktop, Calamares dovrebbe poterla proporre come default
installato (almeno registrarla e avvisare in welcome): oggi
l'informazione "su questo PC serve Senza NVIDIA" si perde tra live
e installato.

## 2. Plymouth → grafica

Catena: hook `plymouth` dopo `udev` e prima di `kms`
(`iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf`), tema tushios,
`ShowDelay=0`, `DeviceTimeout=8`
(`iso/airootfs/etc/plymouth/plymouthd.conf`), splash solo sulle
voci 1–2. Handoff difeso bene: `plymouth-quit` cap 10 s,
`plymouth-quit-wait` cap 20 s (upstream infinito), SDDM
`After=plymouth-quit` + `ExecStartPre=-pkill -9 plymouthd`
(`sddm.service.d/20-tushios-plymouth-yield.conf`): Plymouth cede
sempre, al massimo dopo ~10 s. Firstboot cappato a 30 s e non più
davanti a SDDM in modo illimitato; ldconfig saltato in live da
ISO12. Non esiste più un'attesa infinita di ordering davanti al
greeter: nel caso peggiore SDDM viene avviato entro ~1 min dal
sysinit.

Gap:

- **L'installato perde ShowDelay/DeviceTimeout**: `postinstall.sh`
  riscrive `plymouthd.conf` con solo `Theme=tushios`. Il
  `DeviceTimeout=8` che evita attese eterne su GPU che non fa
  modeset vale solo in live. Fix di due righe, P1.
- Splash lungo senza spiegazione: se a valle qualcosa aspetta,
  l'utente vede Plymouth per minuti senza sapere cosa (limite del
  tema; mitigato da voce dettagliata e bootlog, non risolto).
- Il blu pre-Plymouth (~25 s X541U) è lettura kernel+initramfs
  ~211 MiB da USB lenta + probe KMS: strutturale finché resta
  l'hook `kms` (vedi §5).

## 3. Wayland / X11

Sessione Plasma Wayland-only (Plasma 6.8 su Arch, niente
`plasma-x11-session`): se kwin DRM non presenta, non esiste una
sessione grafica di riserva; l'unica grafica alternativa è il
greeter. Questo rende il greeter un anello critico, ed è lì che
il X541U si è rotto.

Stato ISO12 (in corso, da validare):

- Greeter SDDM **Wayland di default**: `DisplayServer=wayland`,
  `CompositorCommand=/bin/sh /etc/sddm/tushios-greeter-compositor`
  che lancia `kwin_wayland --drm --no-lockscreen
  --no-global-shortcuts --locale1` con `KWIN_DRM_DEVICES`
  ristretto alle schede con display connesso (nouveau render-only
  esclusa del tutto) e layout XKB dalla stessa fonte del fallback
  X11. Rendering QtQuick software (`QT_QUICK_BACKEND=software` +
  layer-shell): niente GL nel greeter.
- Fallback per-boot `tushios.greeter=x11` (override 90- generato
  da `tushios-greeter-select` in ExecStartPre, rimosso al boot
  senza parametro: non diventa default silenzioso sull'installato).
  La voce nomodeset lo imposta già, correttamente: senza DRM il
  greeter Wayland è impossibile.
- `xorg-server`/`xorg-xauth` espliciti in ISO, `layer-shell-qt`
  esplicito: il fallback sopravvive a cambi upstream.

Gap:

1. **Il watchdog non sa distinguere greeter e sessione.** Sia il
   greeter Wayland sia la sessione girano un processo
   `kwin_wayland`; `wait_healthy()` in
   `tushios-session-watchdog` conta "visto qualcosa" se esiste un
   kwin qualsiasi. Con greeter vivo ma autologin/sessione mai
   partiti, `seen=1` e il `FAST_FAIL=90s` non scatta mai: si
   aspetta l'`HARD_DEADLINE=300s` a ogni livello. Peggio al
   livello 3: il commento promette `L3_WAIT=120s` per il greeter
   manuale, ma con il kwin del greeter vivo il ramo idle
   (`seen=0`) non viene mai preso e l'attesa reale è 300 s.
   Inoltre il conteggio crash-loop (≥3 pid kwin distinti) include
   il pid del greeter. Fix: distinguere per utente/cgroup (greeter
   = utente `sddm`, sessione = utente reale / scope
   `session-*.scope`), e trattare "greeter vivo, nessuna
   plasmashell" come fallimento rapido in autologin.
2. **Nessuna escalation automatica del greeter.** Se il greeter
   Wayland muore su qualche hardware (SDDM lo dichiara
   sperimentale), i livelli 1–2 del watchdog agiscono solo
   sull'env di kwin *sessione* (via `tushios-kwin-renderer`) e il
   livello 3 riavvia lo stesso greeter: nessuno prova
   `tushios.greeter=x11` in automatico, e viceversa sulla voce
   nomodeset. Simmetricamente, l'env di fallback L2
   (`LIBGL_ALWAYS_SOFTWARE` ecc.) non arriva al kwin del greeter:
   il wrapper greeter legge solo i display connessi. Proposta:
   livello greeter nel watchdog (dopo N morti del display server
   o FAST_FAIL con greeter assente, alterna DisplayServer via
   override 90- e riavvia SDDM, una volta per boot) + wrapper
   greeter che consuma `/run/tushios/session-fallback.env`
   (`KWIN_DRM_DEVICES`, software GL) come fa la sessione.
3. **BIOS + nomodeset probabilmente senza device grafico**: niente
   `xf86-video-fbdev`/`vesa` in ISO; su BIOS senza KMS, Xorg
   modesetting e kwin DRM possono restare entrambi senza device.
   La voce "Grafica sicura" è promessa anche su BIOS: va chiusa
   con il test G4 (o passa, o si aggiunge `xf86-video-fbdev`, o la
   voce su BIOS cambia nome/promessa). Su UEFI nomodeset resta
   simpledrm/efifb, percorso plausibile ma anch'esso da provare
   (G3) con greeter X11 nuovo.
4. Leve software kwin: `glfinish,triple` attiva solo su renderer
   software classificato da sysfs
   (`etc/tushios/kwin-software-renderer.conf`,
   `docs/KWIN-SOFTWARE-RENDERER.md` è indietro: dice gate chiuso,
   il conf dice gate aperto 2026-12-20 — allineare il doc).
   `LP_NUM_THREADS=1` incondizionato ma letto solo da llvmpipe.
   Su GPU vera tutto l'armamentario è inerte per costruzione:
   corretto, ma va ricordato che sul X541U non protegge nulla.

## 4. Driver e firmware (`iso/packages.x86_64`)

Presenti e coerenti: `mesa`, `vulkan-intel`, `vulkan-radeon`,
`vulkan-nouveau` (NVK, aggiunto per la 920MX), `vulkan-swrast`
(lavapipe), `intel-media-driver` (VA-API Intel; AMD via mesa),
`switcheroo-control`, `power-profiles-daemon`, `pciutils`,
`usbutils`, `linux-firmware` completo, `intel-ucode`/`amd-ucode`,
`sof-firmware`, `fwupd`. Nessun `xf86-video-*` (Xorg modesetting),
nessun driver NVIDIA proprietario in ISO (scelta: opt-in da
welcome, per generazione — `nvidia-open-lts` solo Turing+, su
Maxwell/Pascal niente open, nouveau o legacy AUR dichiarato;
corretto e importante: prima proponeva nvidia-open anche alla
920MX).

Gap:

- **Proprietario NVIDIA mai provato e non configurato**: welcome
  mostra il comando, ma nessuno scrive `nvidia_drm.modeset=1` né
  aggiunge i moduli nvidia all'initramfs (early KMS) né verifica
  il boot successivo. Sul percorso Turing+ ci si affida ai default
  del driver corrente. Serve almeno: config modeset + MODULES in
  mkinitcpio drop-in quando il driver viene installato, e il
  watchdog come rete dichiarata (livello persistito presuppone
  che il watchdog giri sull'installato: gira, è in airootfs, ma
  va verificato in un installato vero).
- **Livello 1 del watchdog è solo-Intel**: su ibrido AMD+NVIDIA o
  NVIDIA-only viene saltato e il livello 2 (software) non imposta
  `KWIN_DRM_DEVICES`, quindi kwin può restare sulla GPU
  render-only anche in software. Generalizzare L1/L2 a "GPU con
  display connesso" (la logica esiste già nel wrapper greeter e
  in `hybrid_order_line` di kwin-renderer).
- Firmware: `linux-firmware` monolitico; verificare se su Arch
  attuale è un metapacchetto sugli split `linux-firmware-*` e se
  un sottoinsieme (intel/amdgpu/nvidia/realtek/broadcom/atheros/
  mediatek/other) taglierebbe ISO/initramfs senza perdere
  copertura Wi-Fi/GPU. Il firmware GSP NVIDIA è 105,5 MiB
  dell'initramfs e su Maxwell è peso morto, ma su Turing+ con
  nouveau serve: tagliarlo è una decisione di copertura, non un
  bug. `alsa-firmware` e `wireless-regdb` non sono espliciti
  (possono arrivare come dipendenze: verificare nel contenuto ISO,
  non dalla lista).
- Diagnostica hardware esplicita scarna: niente `mesa-utils`
  (glxinfo), `vulkan-tools` (vulkaninfo), `libva-utils` (vainfo),
  `dmidecode`, `ethtool`, `inxi`/`lshw`, `nvme-cli`, `hdparm`,
  `lm_sensors` nella lista (alcuni possono entrare come dipendenze
  di fwupd/NetworkManager: da verificare sul manifesto ISO).
  Per una distro che deve diagnosticare hardware sconosciuto da
  live, un bundle diagnostico esplicito e piccolo è P1: senza
  glxinfo/vulkaninfo il bootlog e il supporto a distanza sono
  ciechi proprio sulla GPU. `kinfocenter` e `plasma-disks`/
  `smartmontools` ci sono; welcome rileva GPU/Wi-Fi via lspci in
  sola lettura e propone driver opt-in, mai silenziosi: bene.

## 5. mkinitcpio

Live: `HOOKS=(base udev plymouth microcode modconf kms keyboard
keymap consolefont memdisk archiso archiso_loop_mnt block
filesystems)`, niente `autodetect` (corretto in live), niente
`fsck` (B-04), niente PXE. Installato: postinstall riscrive il
drop-in `base udev plymouth microcode modconf kms keyboard keymap
consolefont block [encrypt] filesystems fsck` e rigenera;
`fix-mkinitcpio-conf.sh` neutralizza gli HOOKS del file principale
per il grep di grubcfg (LUKS). Preset condiviso solo `default`,
niente `fallback` (scelta motivata: +211 MiB in build).

Gap:

- `kms` carica presto tutti i driver DRM con firmware: ~151 MiB
  dei 211 dell'initramfs (`docs/INITRAMFS.md`). Tenerlo è
  documentato e gated su test dedicato; resta il costo strutturale
  del blu da USB lenta e il primo punto in cui nouveau tocca la
  dGPU Optimus senza systemd né TTY. Non toccare senza il gate
  Intel/AMD/NVIDIA descritto in INITRAMFS.md.
- Installato senza `autodetect` + immagine `fallback`: l'initramfs
  installato è generico e grande come quello live. La coppia
  autodetect (piccolo, su misura) + fallback (generico) è la
  configurazione Arch standard e darebbe anche una voce GRUB di
  riserva vera; è una modifica coordinata preset+postinstall da
  testare in installazione, P2.
- Nessun hook `resume`: verificare se l'ibernazione è promessa da
  qualche parte (powerdevil la offre?); se sì, è rotta in
  silenzio; se no, va disabilitata/mascherata coerentemente.
- Nessuna policy `modprobe.d` di serie: tutta la policy driver è
  cmdline (blacklist nouveau solo da voce boot). Per l'installato
  con proprietario NVIDIA manca anche `options nvidia_drm
  modeset=1` (vedi §4).

## 6. Diagnostica esistente

- **bootlog** (`tushios-bootlog`, timer 45 s/2/5/10 min): dump
  cappato 2 MiB con dati chiave prima del journal (cmdline,
  modello DMI, `lspci -nnk` GPU, moduli, `/sys/class/drm` +
  connettori/modi, processi grafici, stato unit, unit fallite,
  sessioni, blame, dischi, memoria, journal sddm/firstboot,
  dmesg, journal completo in coda). Scrittura best-effort su
  partizione `TUSHIOS-LOG`, cowspace persistente, o FAT sullo
  stesso disco della live; fallback RAM. Mai blocca il boot.
  È lo strumento giusto; limiti: sovrascrive a ogni scatto (niente
  storia), niente coredump in live (`systemd-coredumpd` condizionato
  via in live: i core SDDM/Xorg esistono solo come righe di
  journal — tradeoff dichiarato per B-04, ma sul X541U il core
  vero avrebbe aiutato), niente `lsusb`/`ip`/`rfkill`/EDID/
  `smartctl`/batteria, niente copia esplicita di `Xorg.0.log`.
- **Watchdog journal** + messaggio TTY + `/etc/issue` + `/etc/motd`
  con comandi e voci da provare in ordine: testo giusto, in
  italiano, ASCII-safe.
- **Welcome**: rilevamento hardware in sola lettura, driver per
  generazione, mai installazioni silenziose.
- Manca un **"rapporto diagnostico" azionabile dall'utente** (GUI
  o comando unico `tushios-diagnostica` che impacchetta bootlog +
  journal + lspci/lsusb in un file da inviare): oggi la strada è
  TTY + comandi da issue/motd, che presuppone già un utente
  tecnico. P1, riusa bootlog.

## 7. Rescue / Emergency: capacità reali

Tre strade dichiarate (`docs/EMERGENCY-MODE.md`): voce GRUB
recovery (installato), `tushios-recovery` "Ripristina TushiOS" da
sistema avviato (rollback snapshot via helper polkit), e
`tushios-emergency` da live USB. Quest'ultimo è in ISO da ISO11
con allowlist polkit live (`org.tushios.emergency` in
`49-tushios-live.rules`, rimossa sull'installato): GUI PyQt6 + CLI
equivalente, helper root solo via pkexec, conferme con token anche
nell'helper, niente shell, device validati contro lsblk,
`--dry-run` con piano JSON.

Capacità reali (codice, non promesse):

1. Rilevamento installazioni TushiOS (Btrfs/ext4/xfs, mount ro,
   `ID=tushios`), live esclusa, Windows/altri Linux ignorati;
   LUKS chiusi elencati e sbloccabili (passphrase solo su stdin).
2. Rollback snapshot Btrfs delegato in chroot a
   `tushios-update --rollback` (snapshot di sicurezza, `@`
   sostituito, vecchio in `@.pre-rollback-*`, home intatta).
3. Riparazione GRUB UEFI/BIOS in chroot (`grub-install` +
   `grub-mkconfig`, os-prober rimette Windows; rifiuta se ESP non
   in fstab in UEFI).
4. Reset config KDE utente (file spostati in backup, mai
   cancellati, symlink non seguiti, ripristino da skel).

Limiti reali: **gate VM/hardware mai passato** (boot rotto vero
recuperato da live senza terminale: non dimostrato; rischio
principale = rollback in chroot); niente fsck/riparazione
filesystem; niente LVM/RAID; niente reset password (deliberato);
niente rigenerazione initramfs, reinstallazione kernel, riparazione
fstab, reset config SDDM/driver (es. "blacklist nouveau" o "greeter
X11" sull'installato che non parte — proprio il caso X541U
installato), niente copia di salvataggio dati, niente snapshot
preventivo prima della riparazione GRUB. Scopribilità: icona nel
menu applicazioni (Categories System;Settings) ma **niente icona
desktop live né scheda welcome** "Il computer non si avvia?": chi
avvia la live per riparare deve sapere che lo strumento esiste e
cercarlo. E se la live non dà desktop, Emergency GUI è
irraggiungibile (vedi voce console, §1).

## 8. "Errori grafici → console testuale, mai schermo nero": stato

| Guasto | Esito oggi | Console testuale? |
|---|---|---|
| Secure Boot attivo | firmware rifiuta GRUB | no (fuori portata ISO) |
| Hang early KMS in initramfs (nouveau/i915) | blu/nero muto, niente systemd | no; solo voce fallback al riavvio |
| Plymouth incastrato | cede ≤~10 s, SDDM parte | n/a, desktop o greeter |
| Greeter Xorg morto su ibrido | era il caso X541U; ISO12 greeter Wayland + fallback x11 manuale | solo via watchdog→TTY (vedi sotto) |
| Greeter Wayland morto | watchdog L1/L2 non lo curano, L3 stesso greeter | messaggio su tty2/3 non commutato |
| kwin su GPU render-only | ordine ibrido preventivo + watchdog L1 solo-Intel | desktop, se Intel presente |
| kwin/shell crash-loop | watchdog L2 software → L3 greeter manuale | greeter o messaggio TTY |
| kwin+shell vivi, nessun frame (present/PSR/backlight) | watchdog dichiara sano | **no: nero permanente, punto cieco dichiarato** |
| Livelli 1–3 esauriti | messaggio soccorso scritto su tty2+tty3, getty attive, issue/motd | **testo presente ma VT non commutato: l'utente resta sul nero/grigio finché non preme Ctrl+Alt+F2/F3, che nel caso grigio era inerte** |
| Pannello nero da modeset i915 | anche tty3 è nera, sistema vivo | no a video; bootlog su USB è l'unica evidenza |
| Installato che non dà desktop | recovery `single` + snapshot + Emergency da live | sì via recovery, ma niente voci fallback grafiche |

Conclusione: la rete automatica esiste e i tempi sono ora tarati
per PC lenti (90/300/900 s), ma l'ultimo metro — portare
fisicamente l'utente davanti a una console leggibile — manca.
`show_tty_fallback()` scrive il messaggio e si ferma: niente
`chvt`, niente `systemctl stop sddm`, niente isolate a
multi-user. Se il VT grafico è incastrato, anche il chvt potrebbe
fallire, ma fermare SDDM (che rilascia DRM/VT) e poi commutare è
la sequenza che ha possibilità reali; oggi non viene tentata.

## Proposte prioritizzate

### P0 — ISO13, bloccanti per la promessa "mai schermo nero"

1. **Fallback TTY che commuta davvero** (watchdog, workstream J
   completato): a livelli esauriti, `systemctl stop sddm.service`
   con timeout, `chvt 3` (o 2), poi messaggio su quella TTY con
   prompt getty visibile; journal di ogni passo; una volta per
   boot come ora. Accettazione: fault-injection in VM (sessione
   che muore sempre) → screenshot con console di soccorso leggibile
   senza tasti; selftest mock aggiornato.
2. **Voce "Console di soccorso"** in live (GRUB+syslinux, tema
   GRUB a 6 voci o submenu riorganizzato) e sull'installato:
   `systemd.unit=multi-user.target plymouth.enable=0`, login
   testuale, issue/motd già pronti, `tushios-emergency` CLI
   raggiungibile. Accettazione: boot voce console in VM UEFI+BIOS,
   Emergency CLI scan funzionante da lì.
3. **Voci fallback sull'installato** via
   `/etc/grub.d/41_tushios_fallback` (Senza NVIDIA / Grafica
   sicura+greeter x11 / Dettagliato / Console), generate a ogni
   `grub-mkconfig` (quindi anche dopo Emergency grub-repair);
   allineare drift recovery `loglevel=7`. Valutare: registrare la
   voce live che ha funzionato e proporla come default installato.
   Accettazione: installato VM con le 4 voci presenti e bootabili;
   grub-repair da live le conserva.
4. **Watchdog: distinguere greeter/sessione + escalation greeter.**
   Salute basata su plasmashell + kwin dell'utente di sessione
   (uid/cgroup), FAST_FAIL vero in autologin, L3_WAIT reale;
   livello greeter che alterna Wayland↔X11 una volta per boot se
   il display server muore; wrapper greeter che consuma l'env di
   fallback L1/L2. Accettazione: mock con greeter-vivo-sessione-
   morta e greeter-morto; VM fault-injection.
5. **Validazione X541U di ISO12** prima di dichiarare chiuso il
   caso guida: protocollo `docs/HARDWARE-ASUS-X541U.md` sulle voci
   1/2/3/4, tempi, foto, bootlog USB recuperato; gate esplicito
   greeter Wayland + startplasma manuale già noto OK.
   Accettazione: journal/bootlog archiviati in test-evidence.

### P1 — robustezza hardware/rescue

6. Generalizzare L1/L2 watchdog a "GPU con display connesso"
   (AMD/NVIDIA inclusi), non solo Intel.
7. `postinstall.sh`: plymouthd.conf installato con
   `ShowDelay=0` + `DeviceTimeout=8` come la live.
8. Chiudere BIOS+nomodeset (test G4): se senza device, aggiungere
   `xf86-video-fbdev` (e valutare `vesa`) o correggere la promessa
   della voce su BIOS. Eseguire matrice G1–G8 e registrare esiti.
9. Bundle diagnostico esplicito in ISO: `mesa-utils`,
   `vulkan-tools`, `libva-utils`, `dmidecode`, `ethtool`,
   `inxi` (o `lshw`), `nvme-cli`; verificare sul manifesto cosa
   entra già come dipendenza (`wireless-regdb`, `alsa-firmware`)
   e renderlo esplicito se è un requisito. Comando/GUI
   `tushios-diagnostica` che impacchetta bootlog+journal+hw.
10. Emergency: gate VM/hardware completo (boot rotto UEFI+BIOS,
    rollback, reset KDE, LUKS, dual-boot, ext4); icona desktop
    live + scheda welcome "Il computer non si avvia?"; nuove
    operazioni guidate: rigenera initramfs, reset config
    SDDM/driver dell'installato (blacklist nouveau on/off, greeter
    x11/wayland), controllo fstab, fsck guidato con conferma,
    snapshot preventivo prima di riparazioni. Reset password:
    ridiscutere l'assenza deliberata (è la richiesta rescue più
    comune da Windows; con LUKS resta protetto dalla passphrase).
11. NVIDIA proprietario: config `nvidia_drm.modeset=1` + moduli
    early KMS quando installato da welcome; verifica boot
    successivo con watchdog come rete dichiarata; test su hardware
    Turing+ o dichiarazione esplicita di non-verifica.
12. Bootlog: storia (non sovrascrivere, tenere ultimi N con
    timestamp), aggiungere `lsusb`, rete/rfkill, EDID connettori,
    `Xorg.0.log` se presente; valutare coredump in live limitato
    (solo sddm/kwin, cap piccolo) invece di spento del tutto.

### P2 — miglioramenti strutturali

13. Submenu live "Diagnosi avanzata": solo-Intel senza Plymouth,
    `i915.enable_psr=0`, `nouveau.runpm=0` (solo diagnosi),
    rinomina voce 2 in "Senza NVIDIA" senza "solo Intel".
14. Installato: initramfs autodetect + fallback con voce GRUB di
    riserva; recordfail/savedefault o `next_entry` dopo boot
    fallito (design da valutare con grub-btrfs/snapshot).
15. Initramfs: eseguire il gate `kms` di `docs/INITRAMFS.md`
    (Intel/AMD/NVIDIA) prima di qualunque taglio; valutare split
    `linux-firmware-*` per ISO/initramfs.
16. Secure Boot: shim firmato o sbctl guidato da welcome con
    recovery provata; UEFI IA32 se il target include tablet.
17. Ibernazione: hook `resume` + swap adeguata, oppure
    disabilitazione coerente in powerdevil/welcome.
18. Allineare doc indietro rispetto al codice:
    `docs/KWIN-SOFTWARE-RENDERER.md` (gate leva),
    `docs/EMERGENCY-MODE.md` (integrazione ISO fatta, sezione
    "non è ancora nella ISO" da aggiornare),
    `docs/BOOT-CHAIN-AUDIT.md` anello 6 (greeter ora Wayland).

## Rischi residui dichiarati

- Vivo-ma-nero (present stall/PSR/backlight) resta non rilevabile
  a soli processi: servirebbe evidenza di present o input utente;
  mitigazioni reali sono bootlog, voce dettagliata, protocollo
  hardware. Non promettere il contrario.
- Un hang in early KMS o un pannello che non fa modeset lasciano
  nero anche con console: l'unica evidenza è il bootlog su USB e
  la voce fallback al riavvio successivo.
- Tutta ISO12 è non validata su hardware finché il P0-5 non è
  fatto: greeter Wayland è la cura giusta per la causa dimostrata
  (Xorg core su ibrido, sessione Wayland manuale OK), ma SDDM
  dichiara il greeter Wayland sperimentale e il fallback x11
  automatico (P0-4) oggi non esiste.
