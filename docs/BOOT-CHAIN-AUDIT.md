# Audit catena di boot live: firmware → desktop (schermo nero muto)

Workstream F, 2026-12-20 notte. Solo audit + test: nessun codice
distro modificato qui. Caso guida: ASUS X541U (i915 + NVIDIA 920MX
Optimus/nouveau), ISO10 live: menu GRUB ok, blu ~25 s, Plymouth
~70 s, poi nero, desktop mai visto, TTY non raggiunto
(`docs/HARDWARE-ASUS-X541U.md`). Snapshot auditato: HEAD con i
workstream A–E già committati (fallback bootloader in primo piano,
firstboot non bloccante + bootlog, tema GRUB 5 voci + Plymouth che
cede + getty tty3, ordine GPU ibrido + watchdog sessione +
vulkan-nouveau, welcome NVIDIA per generazione). Dove un fix è
arrivato durante l'audit è detto esplicitamente: l'audit fotografa
lo stato, non lo insegue.

Test eseguibile associato: `scripts/autotest/test-session-fallback.sh`
(catena statica + wiring watchdog + simulazione sessione morta con
mock, nessuna VM). Esito allo snapshot: **41 PASS, 1 FAIL, 1 WARN**
— il FAIL è reale e va letto per primo (§Anelli deboli, n. 1).

## La catena in una riga

```
firmware UEFI/BIOS → GRUB/syslinux (5 s, 4 voci live)
→ kernel linux-lts + initramfs (early KMS: i915/nouveau/amdgpu/…)
→ Plymouth (splash, DRM) → switch_root → systemd graphical.target
→ firstboot (cap 30 s) → plymouth-quit (cap 10 s) → SDDM
→ greeter Xorg (modesetting, QtQuick software) → autologin tushios
→ sessione Plasma Wayland: kwin_wayland (DRM/EGL) + plasmashell
→ welcome (autostart, +25 s)
In parallelo: watchdog sessione (osserva, escala 1→2→3),
bootlog su USB (45 s/2/5/10 min), getty tty3.
```

Tre proprietari DRM in sequenza sullo stesso pannello (Plymouth →
Xorg greeter → kwin), sessione Wayland-only senza fallback X11
(`iso/packages.x86_64:166-171`: `plasma-x11-session` non esiste più
su Arch), boot volutamente muto (`quiet splash loglevel=3
systemd.show_status=false vt.global_cursor_default=0` in ogni voce
principale): **quando qualcosa si ferma, per costruzione non c'è
niente a schermo che lo dica**. Tutta la resilienza sta quindi in
tre cose: voci di fallback scelte a mano al menu, watchdog
automatico, TTY/bootlog per la diagnosi. L'audit verifica anello
per anello se reggono.

## Anello 1 — Firmware (UEFI/BIOS)

- **Cosa fa**: GOP/framebuffer, carica GRUB (UEFI) o syslinux
  (BIOS): `bootmodes=('bios.syslinux' 'uefi.grub')`
  (`iso/profiledef.sh:24-25`).
- **Nero muto possibile**: Secure Boot attivo → il firmware rifiuta
  GRUB non firmato e torna al menu firmware o resta nero: TushiOS
  v0.1-alpha non è firmata, niente shim (`docs/SECURE-BOOT.md`).
  È il nero più precoce e l'unico che nessuna voce di fallback può
  curare. Sul X541U è escluso (menu visto). Altro: GOP a risoluzione
  nativa con pannello eDP che poi i915 rimodesetta (lampo/nero
  transitorio, non permanente).
- **Fallback esistente**: guida Secure Boot onesta con recovery;
  voce "Impostazioni firmware UEFI" nel submenu GRUB.
- **Mancante**: firma/shim (scelta dichiarata, non dimenticanza);
  nessun messaggio possibile lato ISO se il firmware non la avvia.

## Anello 2 — Bootloader (GRUB UEFI / syslinux BIOS)

- **Cosa fa**: timeout 5 s (`iso/grub/grub.cfg:74`), `gfxmode=auto`
  + `gfxpayload=keep` in ogni voce (niente cambio modo
  GRUB→kernel), 4 voci live in primo piano identiche in GRUB e
  syslinux: principale, "Senza NVIDIA - solo Intel"
  (`nouveau.modeset=0 modprobe.blacklist=nouveau
  rd.driver.blacklist=nouveau`, `iso/grub/grub.cfg:115-117`,
  `iso/syslinux/archiso_sys.cfg:22-30`), "Grafica sicura
  (nomodeset)" (`nomodeset plymouth.enable=0`, grub.cfg:122-124),
  "Avvio dettagliato (no Plymouth)" (`loglevel=7
  systemd.show_status=true plymouth.enable=0`, grub.cfg:131-133).
  Tema GRUB alzato a 5 voci visibili (workstream E): i fallback si
  vedono senza scroll.
- **Nero muto possibile**: (a) i 5 s scadono mentre l'utente non
  guarda → parte la voce principale, cioè proprio quella che sul
  suo hardware è nera; al riavvio successivo deve essere lui a
  scegliere il fallback, senza nessun ricordo automatico del
  fallimento precedente (live: niente persistenza tra boot, è
  strutturale). (b) Lettura kernel+initramfs ~211 MiB da USB lenta:
  il "blu ~25 s" del X541U è questo anello, non un crash — ma per
  l'utente è indistinguibile da un blocco. (c) Voce "Senza NVIDIA"
  tiene `splash`: se il colpevole fosse l'handoff Plymouth, anche
  il fallback principale resta esposto (resta la voce dettagliata).
- **Fallback esistente**: i tre livelli manuali sopra, in ordine di
  escalation, speculari BIOS/UEFI (parità verificata dal test §A).
- **Mancante**: nessuna voce "solo-Intel senza Plymouth" (le due
  variabili sono combinabili solo editando a mano con `e`); nome
  "solo Intel" fuorviante su ibridi AMD+NVIDIA (la blacklist
  funziona uguale, il desktop va sulla AMD: è un problema di
  etichetta, non di funzione); nessun secondo kernel di riserva
  (solo linux-lts).

## Anello 3 — Kernel + initramfs (early KMS)

- **Cosa fa**: `HOOKS=(base udev plymouth microcode modconf kms
  keyboard keymap consolefont memdisk archiso archiso_loop_mnt
  block filesystems)` (`iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf:51`):
  niente `autodetect` (live su hardware arbitrario), hook `kms`
  carica presto **tutti** i driver DRM — i915, xe, nouveau, amdgpu,
  radeon, virtio-gpu, bochs — con firmware allegato: ~151 MiB dei
  211 dell'initramfs, di cui 105,5 MiB di firmware GSP NVIDIA che
  su Maxwell (920MX) non viene nemmeno usato
  (`docs/INITRAMFS.md`). Microcode Intel+AMD incorporato.
  Installato: stessa lista meno archiso, più fsck/encrypt
  (`packages/tushios-calamares-config/files/etc/calamares/scripts/postinstall.sh:53-60`).
- **Nero muto possibile**: è il primo punto in cui nouveau tocca la
  dGPU Optimus senza display (probe, runtime-PM che la spegne,
  switcheroo): un hang qui è nero/blu senza messaggi (`quiet`) e
  senza TTY, perché systemd non è ancora partito. Idem un modeset
  i915 che fallisce su eDP (link training, PSR Skylake): Plymouth
  poi disegna su simpledrm o non disegna. La lentezza USB (anello
  2) si somma: initramfs grande = più secondi di schermo fermo.
- **Fallback esistente**: le voci bootloader aggirano l'anello
  (blacklist nouveau anche in initramfs via `rd.driver.blacklist`,
  `nomodeset` spegne tutto il KMS). Decisione documentata di tenere
  `kms` (toglierlo è gated su test dedicato, mkinitcpio.conf.d:33-42).
- **Mancante**: preset initramfs senza immagine `fallback`
  (`iso/airootfs/etc/mkinitcpio.d/linux-lts.preset:10`, scelta
  motivata: +211 MiB); nessuna mitigazione PSR/FBC mirata
  Skylake/Kaby Lake (`i915.enable_psr=0` resta un test manuale del
  protocollo hardware, non una voce o un default); nessun
  `modprobe.d` di serie (tutta la policy driver è cmdline).

## Anello 4 — Plymouth

- **Cosa fa**: splash tema tushios da initramfs (hook dopo udev,
  prima di kms) fino a `plymouth-quit` davanti a SDDM;
  `ShowDelay=0`, `DeviceTimeout=8`
  (`iso/airootfs/etc/plymouth/plymouthd.conf:11-24`): aspetta al
  massimo 8 s un device grafico, poi ripiega.
- **Nero muto possibile**: plymouthd incastrato sulla GPU ibrida
  tiene DRM master/VT: `plymouth-quit` upstream non ha timeout
  effettivo e SDDM è `After=plymouth-quit.service` → greeter mai
  partito, nero permanente, TTY irraggiungibile perché il VT è
  suo. Era un anello debole vero; **chiuso dal workstream E**:
  `TimeoutStartSec=10s` su plymouth-quit e `20s` su
  plymouth-quit-wait (drop-in in
  `iso/airootfs/etc/systemd/system/plymouth-quit{,-wait}.service.d/10-tushios-timeout.conf`),
  più `ExecStartPre=-pkill -9 plymouthd` in SDDM
  (`sddm.service.d/20-tushios-plymouth-yield.conf`): Plymouth cede
  sempre, al massimo dopo ~10 s. Resta il caso splash visibile a
  lungo perché *a valle* qualcosa aspetta (Plymouth è il sintomo,
  non la causa: 70 s sul X541U).
- **Fallback esistente**: voci senza splash + `plymouth.enable=0`;
  Esc mostra i messaggi; timeout di cessione sopra.
- **Mancante**: niente che dica all'utente "sto aspettando X" se
  lo splash resta oltre ~30 s (limite del tema, non risolvibile
  qui); la voce dettagliata è l'unica finestra vera.

## Anello 5 — systemd → SDDM (autologin live)

- **Cosa fa**: `default.target` → graphical.target, SDDM da
  `graphical.target.wants`, firstboot `Before=sddm` con cap duro
  `TimeoutStartSec=30` e locale-gen in background
  (`iso/airootfs/etc/systemd/system/tushios-firstboot.service:12,22`,
  workstream D: prima poteva tenere SDDM fermo minuti su USB
  lenta); flathub/reflector ritardati, mai davanti al login.
  Autologin live `User=tushios Session=plasma Relogin=false`
  (`iso/airootfs/etc/sddm.conf.d/10-tushios-live.conf:9-12`).
- **Nero muto possibile**: qualunque unità `Before=display-manager`
  senza timeout ricreerebbe il nero da attesa (oggi firstboot è
  cappato, plymouth-quit cappato: l'invariante va difesa a ogni
  nuova unità, autotest SVC-07..09 la sorveglia per firstboot/
  flathub/reflector). Autologin che fallisce (home non pronta,
  sessione che esce subito) con `Relogin=false` lascia il greeter:
  se anche il greeter è nero (anello 6), nero totale senza
  messaggi.
- **Fallback esistente**: cap firstboot, getty tty3 sempre attiva
  (`multi-user.target.wants/getty@tty3.service`, workstream E:
  Ctrl+Alt+F3 non dipende più dall'autovt di logind), bootlog su
  USB a 45 s/2/5/10 min per l'evidenza post-mortem.
- **Mancante**: il getty aiuta solo se il VT è raggiungibile e il
  modeset del pannello è sano: se i915 ha lasciato l'eDP nero,
  anche tty3 è nera (il sistema è vivo, lo schermo no). Nessun
  segnale sonoro/LED: fuori portata software.

## Anello 6 — Greeter SDDM su Xorg

- **Cosa fa**: `DisplayServer=x11-server` esplicito (greeter
  Wayland valutato e scartato con motivazione in
  `iso/airootfs/etc/sddm.conf.d/20-tushios-theme.conf:22-32`),
  rendering QtQuick software (`GreeterEnvironment=QT_QUICK_BACKEND=software`,
  riga 20: niente GL nel greeter), Xorg con driver modesetting
  (nessun `xf86-video-*` in ISO), layout tastiera via
  DisplayCommand.
- **Nero muto possibile**: Xorg modesetting su ibrido PRIME può
  legarsi alla scheda sbagliata o morire probando nouveau prima
  ancora dell'autologin: con autologin il greeter non si deve
  nemmeno vedere, ma se Xorg muore/hanga, la sessione non parte e
  resta il nero post-Plymouth — esattamente una delle due cause
  candidate del X541U. **Nessuna configurazione Xorg fissa la GPU
  primaria** (in `etc/X11/xorg.conf.d/` c'è solo la tastiera):
  la scelta è interamente di Xorg. Su BIOS+`nomodeset` è peggio:
  niente KMS, niente driver fbdev/vesa in ISO → Xorg e kwin DRM
  possono entrambi restare senza device (vedi matrice GPU).
- **Fallback esistente**: greeter fuori da GL (software) elimina
  una classe di crash; watchdog livello 3 riporta al greeter senza
  autologin per diagnosi — ma è lo **stesso** Xorg con la stessa
  selezione GPU: se è Xorg a morire su nouveau, i livelli 1–2 del
  watchdog (che agiscono solo sull'env di kwin) e il livello 3
  (stesso greeter) non cambiano nulla per questo anello. La cura
  vera per "greeter muore su nouveau" resta la voce bootloader
  Senza NVIDIA.
- **Mancante**: pinning GPU del greeter (PrimaryGPU/OutputClass
  Intel) o greeter Wayland come fallback automatico; entrambi
  scartati/non fatti consapevolmente, ma il buco va nominato:
  **il watchdog non copre la morte del greeter Xorg su ibrido**,
  copre la sessione che non arriva (riavvia SDDM uguale a prima
  finché non esaurisce i livelli).

## Anello 7 — Sessione Plasma Wayland (kwin + plasmashell)

- **Cosa fa**: kwin_wayland backend DRM/OpenGL (blur attivo,
  `iso/airootfs/etc/skel/.config/kwinrc`: Backend=OpenGL,
  blurEnabled=true), plasmashell, ksplash software, timeout di
  avvio shell/splash 300 s (PC lenti). Leve anti-crash llvmpipe:
  `LP_NUM_THREADS=1` incondizionato ma letto solo da llvmpipe
  (`iso/airootfs/etc/environment.d/10-tushios-llvmpipe.conf`),
  `glfinish,triple` solo se il classificatore sysfs dice renderer
  software (`iso/airootfs/etc/tushios/kwin-software-renderer.conf:22`,
  `tushios-kwin-renderer` Before=kwin). Novità workstream B: su
  ibrido con una sola GPU con display connessi, kwin-renderer
  mette quella per prima in `KWIN_DRM_DEVICES`
  (`tushios-kwin-renderer:183` hybrid_order_line) e applica l'env
  del watchdog (`:200` fallback_file).
- **Nero muto possibile**: (a) kwin sceglie nouveau render-only
  come primaria → sessione viva, frame su una GPU senza uscite,
  pannello nero: mitigato preventivamente dall'ordine ibrido e
  reattivamente dal watchdog livello 1 (solo-Intel). (b) kwin/
  Mesa crasha o stalla su GPU vera (iris Skylake, nvc0): le leve
  llvmpipe sono inerti su hardware per costruzione; copre il
  watchdog livello 2 (renderer software) se kwin crasha in loop o
  la shell non arriva. (c) **kwIn+shell vivi ma nessun frame
  presentato** (stall present, PSR che congela il pannello,
  backlight): nessun processo muore, watchdog dichiara sano —
  punto cieco dichiarato (test C10 WARN). (d) plasmashell perde la
  corsa con kactivitymanagerd: già chiusa con Wants/After
  (`plasma-plasmashell.service.d/20-tushios-kactivitymanagerd.conf`).
- **Fallback esistente**: ordine GPU ibrido, watchdog 1→2→3,
  leve software condizionali, ksplash/greeter software.
- **Mancante**: sessione di riserva (Wayland-only: se kwin DRM non
  presenta, l'unica grafica resta il greeter Xorg del livello 3);
  rilevamento "vivo ma nero" (servirebbe evidenza di present o
  input utente, oggi solo bootlog + protocollo manuale).

## Anello 8 — Welcome

- **Cosa fa**: autostart dopo il pannello con ritardo 25 s in live
  (`iso/airootfs/etc/skel/.config/autostart/tushios-welcome.desktop`),
  mai bloccante a login (workstream welcome 0.3.0-3), rilevamento
  GPU via lspci, proposta driver NVIDIA **per generazione**:
  `nvidia-open-lts` solo Turing+, su Maxwell/Pascal (920MX) niente
  open — nouveau incluso o legacy AUR dichiarato
  (`packages/tushios-welcome/tushios-welcome.py:94-103`). Prima di
  questo fix proponeva nvidia-open anche alla 920MX: installarlo
  avrebbe lasciato il sistema installato senza grafica al riavvio.
- **Nero muto possibile**: nessuno per il boot (parte a desktop
  già visibile; se crasha, il desktop resta). Il rischio welcome
  è a valle: indurre l'utente a installare un driver che rompe il
  boot successivo. Residuo: nessuna configurazione
  `nvidia_drm.modeset=1`/early-KMS viene scritta da welcome o da
  postinstall (grep vuoto in iso/ e packages/): sul proprietario
  Turing+ ci si affida al default del driver corrente — da
  verificare su hardware, non assunto.
- **Fallback esistente**: opt-in esplicito, mai installazione
  silenziosa, in live il driver non si installa.
- **Mancante**: verifica post-installazione driver (boot di prova
  / rollback se la sessione non parte: il watchdog livello 2/3 sul
  sistema installato è la rete, ma il livello persistito in
  `/var/lib` presuppone che il watchdog giri — vedi n. 1).

## Watchdog sessione: logica e punti ciechi

`tushios-session-watchdog` (workstream B, committato 17e564e):
osserva la prima sessione dopo SDDM; sana = kwin+plasmashell vivi
per 3 poll consecutivi **e** kwin con fd aperto su una scheda con
display connesso. Escalation max una volta per livello per boot:
1 solo-Intel (`KWIN_DRM_DEVICES`), 2 renderer software, 3 greeter
senza autologin; livello vincente persistito in `/var/lib/tushios`
con fingerprint GPU; off con `tushios.nofallback`; greeter idle
senza autologin non viene toccato (installato). Simulazione
sessione morta nel test §C: sana, kwin-su-nouveau, mai-partita
(3 restart poi stop), crash-loop, kwin-senza-shell, AMD-senza-Intel
(livello 1 saltato → 2), fingerprint diversa, nofallback, greeter
idle: **tutti PASS**.

Punti ciechi e rischi, in ordine:

1. **Non eseguibile in ISO (FAIL del test §B).** Lo script è in
   airootfs e la unit lo chiama diretto
   (`tushios-session-watchdog.service:18-19` ExecStartPre/ExecStart),
   ma `iso/profiledef.sh` non ha la riga `file_permissions` 755 per
   `/usr/local/bin/tushios-session-watchdog` (ce l'hanno firstboot
   :66 e kwin-renderer :74; bootlog aggira con `/bin/bash`).
   mkarchiso copia airootfs a 644 ignorando il modo git
   (profiledef.sh:34-38): in ISO ExecStartPre fallisce Permission
   denied, la unit muore, **il watchdog non gira mai** e tutta la
   rete livelli 1–3 è carta. Fix di una riga, fuori da questo
   workstream: aggiungerla (o ExecStart via bash come bootlog).
2. **Vivo ma nero non rilevato** (anello 7c): present stall/PSR/
   backlight con processi sani = "sessione sana". Dichiarato nel
   test (C10 WARN), non risolvibile a soli processi.
3. **Greeter Xorg morto su nouveau non curato** (anello 6): i
   livelli agiscono su kwin, il restart SDDM ripete lo stesso Xorg.
4. **Falso positivo su hardware lento**: `FAST_FAIL=45` s
   (watchdog:55) da avvio unit a "nessun kwin/shell visto" con
   autologin: su live USB2/HDD meccanico con firstboot al cap
   (30 s) + SDDM + sessione, 45 s possono scadere a boot sano ma
   lento → restart SDDM in mezzo al login, livello 1 applicato
   senza bisogno (degrado, non nero; e poi persistito). Da
   tarare su evidenza hardware: il X541U impiegava ~95 s solo per
   arrivare al nero.
5. **Persistenza solo su installato**: in live `/var/lib` è overlay
   RAM, il livello buono si perde a ogni boot (strutturale nella
   live; la voce bootloader resta la memoria dell'utente).
6. Dettagli minori: `kwin_on_connected` accetta kwin se *un*
   fd è sulla scheda connessa anche se presenta sull'altra;
   livello persistito 3 da un boot precedente partirebbe già
   "esaurito" senza riapplicare il conf greeter (reset lo rimuove)
   — percorso raro, da coprire se si tocca lo script.

## Matrice GPU: dove si rompe, cosa lo salva

| GPU | Percorso normale | Nero muto tipico | Fallback esistente | Buco |
|---|---|---|---|---|
| Intel solo (i915/xe) | early KMS i915, Mesa iris, vulkan-intel | PSR/FBC Skylake, eDP link training, stall present iris | voce nomodeset, watchdog L2 software, tty3 | nessuna mitigazione PSR di serie; vivo-ma-nero non rilevato |
| Ibrida Intel+NVIDIA nouveau (X541U) | i915 pannello, nouveau render-only, Mesa nvc0/Zink+NVK (vulkan-nouveau aggiunto da B, packages:104) | kwin primaria su nouveau, Xorg PRIME, runtime-PM nouveau, handoff Plymouth | voce Senza NVIDIA, ordine GPU ibrido, watchdog L1/L2, Plymouth cede, bootlog | greeter Xorg non pinnato e non curato dal watchdog; FAST_FAIL da tarare |
| NVIDIA proprietario (solo installato, opt-in welcome) | nvidia-open-lts Turing+; Maxwell/Pascal: nouveau o legacy AUR | driver sbagliato per generazione (chiuso da welcome per-generazione), modeset non configurato, early KMS assente | watchdog L2/L3 su installato, recovery GRUB (`etc/default/grub:35`) | nessuna config modeset=1/early-KMS scritta; mai provato su hardware |
| AMD (amdgpu/radeon) | early KMS amdgpu, Mesa radeonsi, vulkan-radeon | firmware amdgpu mancante per GPU nuova, ibrido AMD+NVIDIA come sopra | voce nomodeset, watchdog L2 (L1 saltato senza Intel, test C6), tty3 | etichetta "solo Intel" fuorviante su ibrido AMD |
| VM virtio (virtio-vga, no virgl) | virtio-gpu KMS, llvmpipe | crash-loop kwin/llvmpipe (storico ISO6–9), greeter GL che satura | LP_NUM_THREADS=1, glfinish+triple condizionale, greeter/ksplash software, watchdog | tempi TCG non trasferibili a hardware; virgl mai provato qui |
| VM std (bochs-drm) / nomodeset UEFI | bochs/simpledrm KMS, llvmpipe, bassa risoluzione | sessione lentissima scambiata per morta, risoluzione fissa | classificatore software → leve, voce Grafica sicura è questo percorso | BIOS+nomodeset: niente fbdev/vesa in ISO, Xorg/kwin possono restare senza device — da provare in matrice VM |

## Matrice test grafica in VM (da eseguire)

Host: QEMU come `docs/QEMU-HOST.md` (TCG qui, KVM dove c'è;
registrare sempre accel/RAM/carico). `scripts/test-vm.sh` usa
`-device virtio-vga` (:101): per le altre varianti serve QEMU a
mano o EXTRA args degli harness autotest. Ogni run: ISO di test con
autotest metodo A (`scripts/autotest/README.md`), seriale su file,
screenshot a intervalli. **Criteri PASS comuni** (tutti, salvo nota):
desktop visibile in screenshot (non nero uniforme: pannello/
wallpaper riconoscibili), kwin+plasmashell stesso pid stabili
≥120 s dopo il login, autotest BOOT-03 e SVC-01 PASS, nessun
coredump kwin/sddm nel journal, nessun restart SDDM oltre quelli
del watchdog attesi, getty tty3 raggiungibile (Ctrl+Alt+F3 via
sendkey o `systemctl is-active getty@tty3` da seriale).

| # | Config | Come | PASS specifico | Cosa prova / non prova |
|---|---|---|---|---|
| G1 | virtio, UEFI, voce principale | test-vm.sh default | criteri comuni; journal watchdog "sessione sana al livello 0" | percorso VM di riferimento; NON prova GPU vera |
| G2 | std, UEFI, voce principale | `-vga std` al posto di virtio-vga | criteri comuni a bassa risoluzione; leva software applicata (journal kwin-renderer class=software) | bochs-drm + llvmpipe, PC senza GPU KMS |
| G3 | virtio, UEFI, Grafica sicura (nomodeset) | scegliere voce 3 al menu (sendkey) | desktop via simpledrm/llvmpipe; niente Plymouth; tempi anche lunghi ma desktop entro budget TCG | il fallback utente finale funziona davvero |
| G4 | std, BIOS, Grafica sicura (nomodeset) | `--bios` + voce nomodeset syslinux | desktop **oppure** FAIL documentato con journal (atteso rischio fbdev/vesa assenti) | chiude il buco BIOS+nomodeset della matrice GPU: o passa, o si decide (pacchetti fbdev o voce rimossa su BIOS) |
| G5 | virtio, UEFI, Senza NVIDIA | voce 2 al menu | desktop; `lsmod` senza nouveau (in VM è banale ma verifica che la voce parta e i parametri arrivino: `/proc/cmdline`) | la voce fallback è bootabile e i parametri sono quelli attesi; NON simula Optimus |
| G6 | solo-Intel simulato | **non simulabile in QEMU** (niente i915 emulata): mock host `test-session-fallback.sh` C2/C3 + protocollo hardware `docs/HARDWARE-ASUS-X541U.md` passo 2 | test mock PASS (già) e, su hardware, desktop con voce Senza NVIDIA | onestà: la prova Optimus è solo sul X541U vero |
| G7 | sessione morta in VM | ISO di test con fault injection (kwin che esce subito via wrapper in build di test) o, in mancanza, mock §C + verifica in G1 che la unit watchdog sia attiva e journalizzi | escalation L1→L2 visibile in journal, desktop o greeter entro 3 restart, mai loop | il watchdog gira in ISO vera (intercetta anche il FAIL n.1: Permission denied in journal) |
| G8 | dettagliato, virtio UEFI | voce 4 | messaggi kernel/systemd a schermo, desktop a fine boot | la finestra di diagnosi per l'utente esiste |

Ordine consigliato: G1 (riferimento) → G7 (watchdog in ISO, dopo il
fix n.1) → G3/G4 (fallback nomodeset UEFI/BIOS) → G2 → G5/G8.
In TCG non dichiarare FAIL prima dei budget di QEMU-HOST (~10 min
a macchina scarica): il nero-da-lentezza è il falso positivo
speculare del FAST_FAIL.

## Anelli deboli ordinati (verdetto)

1. **Watchdog non eseguibile in ISO** — manca `file_permissions`
   755 in `iso/profiledef.sh` per tushios-session-watchdog:
   la rete automatica anti-nero, così com'è committata, non parte.
   Una riga. Il test §B lo segnala finché non è chiusa.
2. **Greeter Xorg su ibrido senza pinning GPU** — se Xorg muore su
   nouveau prima dell'autologin, watchdog e livelli non lo curano;
   resta solo la scelta manuale "Senza NVIDIA" al riavvio.
3. **Vivo-ma-nero invisibile** — kwin+shell sani, frame mai
   presentato (present/PSR/backlight): nessun rilevamento
   automatico, solo bootlog e protocollo manuale.
4. **FAST_FAIL=45 s da tarare** — rischio escalation a boot sano
   ma lento su USB/HDD (il caso reale impiegava ~95 s pre-nero).
5. **BIOS+nomodeset probabilmente senza device grafico** — niente
   fbdev/vesa in ISO; da chiudere con G4 prima di promettere la
   voce su BIOS.
6. **Proprietario NVIDIA mai provato e senza config modeset** —
   welcome ora è corretto per generazione, ma il percorso
   installato Turing+ resta non verificato su hardware.
7. **Muto per costruzione** — quiet+show_status off+cursor off:
   ogni attesa lunga è nero/blu indistinguibile da un blocco;
   mitigato da fallback in primo piano, bootlog e voce
   dettagliata, non eliminabile senza rinunciare al boot pulito.
8. **Initramfs 211 MiB da USB lenta** — i ~25 s di blu sono
   strutturali finché `kms` resta (decisione gated e documentata);
   il firmware GSP NVIDIA è metà immagine e su Maxwell è peso morto.

Chiusi durante l'audit dai workstream paralleli (non più deboli):
plymouth-quit senza timeout (E), tema GRUB che nascondeva la 5ª
voce (E), getty tty3 (E), firstboot davanti a SDDM senza cap (D),
kwin primaria su GPU render-only senza ordine preventivo (B),
vulkan-nouveau assente (B), welcome che proponeva nvidia-open a
Maxwell (welcome 0.3.0-3).

## Evidenza test

`scripts/autotest/test-session-fallback.sh` allo snapshot:
41 PASS, 1 FAIL (n.1 sopra), 1 WARN (vivo-ma-nero, C10).
Sezione A: parità GRUB/syslinux e parametri fallback, SDDM
autologin, Plymouth timeout, hook mkinitcpio, firstboot cap,
getty tty3, welcome ritardata. Sezione B: wiring watchdog
(unit, wants, reset, consumo env, selftest interno 6/6) meno il
permesso ISO. Sezione C: simulazioni sessione morta elencate
sopra. Il test è la specifica: quando il n.1 viene chiuso deve
passare intero senza modifiche; se il watchdog cambia interfaccia
(override `TUSHIOs_WD_*`), va aggiornato insieme.

## Appendice I — ldconfig a ogni boot live + grigio post-home (X541U, 2026-12-20 notte)

Nuova evidenza hardware ASUS X541U: login tty2 raggiungibile, boot
dettagliato con servizi OK, `A start job is running for Rebuild
Dynamic Linker Cache` fino a 37 s, poi firstboot locale,
NetworkManager, home, infine **grigio vuoto**; Ctrl+Alt+F non cambia
nulla a video. Sistema vivo, sessione grafica non si presenta.
Workstream I: fix ldconfig + analisi ordering. Nessuna ISO nuova
provata: quanto segue è statico + test host, da validare in ISO.

### Perché ldconfig girava a ogni boot live (e non è la cache)

Unit upstream Arch (`/usr/lib/systemd/system/ldconfig.service`,
verificata nel chroot di build): condizioni **triggering in OR**
`ConditionNeedsUpdate=|/etc` e `ConditionFileNotEmpty=|!/etc/ld.so.cache`,
`After=local-fs.target`, `Before=sysinit.target
systemd-update-done.service`, `ExecStart=ldconfig -X`, **nessun
TimeoutStartSec**. La cache in squashfs c'è ed è valida: la genera
l'hook pacman `11-glibc-ldconfig` in post-transazione pacstrap,
quindi dopo l'installazione di tutti i pacchetti della transazione
(wine e stack lib32 inclusi, con i loro `ld.so.conf.d`, es.
`/usr/lib32`); in airootfs non c'è nessun `etc/ld.so.conf.d/` che la
renda stantia dopo. Nel chroot di build, analogo mai avviato:
`/etc/ld.so.cache` presente (50.691 byte), `/etc/.updated` assente.
È lo stamp il colpevole: `ConditionNeedsUpdate=/etc` è vera finché
`/etc/.updated` manca o è più vecchio di `/usr`; lo scrive
`systemd-update-done` al primo boot, ma in live finisce nell'overlay
tmpfs effimero → vera a **ogni** boot live. Sull'installato lo stamp
persiste: rebuild solo al primo boot (blame 19,6–35,7 s in TCG nelle
evidenze install-hostside, coerente) e dopo aggiornamenti di `/usr`.
Costo live misurato: blame 32,5–48,6 s TCG (boot-uefi-02/03/04/06/07/08/09c),
37 s su hardware X541U. Ed è un gate seriale pre-sysinit: ritarda
multi-user e quindi graphical/SDDM, oltre a contendere CPU/IO
(decompressione squashfs di ogni `.so` letta da ldconfig) proprio
nella finestra di avvio sessione.

Fix (un file): `iso/airootfs/etc/systemd/system/ldconfig.service.d/10-tushios-live.conf`
con `ExecCondition` che esce 1 (skip pulito, non failure) **solo**
se live (`archisolabel` in cmdline, stesso discriminante di
reflector/drkonqi) **e** `/etc/ld.so.cache` presente non vuota.
Scartate: mask (ucciderebbe anche il primo boot installato e i
rebuild post-aggiornamento: linker mai toccato lì), sola
`ConditionKernelCommandLine=!archisolabel` (precedente in repo, ma
se una build uscisse senza cache in squashfs non potrebbe
riattivare il rebuild e i path non-default di `ld.so.conf.d` —
lib32/wine — resterebbero fuori cache), ship di `/etc/.updated` in
airootfs (mtime non preservato da git/mkarchiso copia airootfs prima
di pacstrap: stamp più vecchio di `/usr` = condizione ancora vera,
fragile). Con ExecCondition: live normale salta (~37 s risparmiati
su X541U), live senza cache rebuilda come upstream, installato
identico a upstream in tutto (in sessione la cache la mantiene
l'hook glibc a ogni transazione pacman pertinente). Stessa radice,
fuori scope I, da valutare: `systemd-sysusers`,
`systemd-hwdb-update`, `systemd-journal-catalog-update`,
`systemd-update-done` hanno `ConditionNeedsUpdate` e in live
rigirano a ogni boot per lo stesso stamp effimero (costi minori,
ma hwdb non è gratis su USB lenta).

Test host: `systemd-analyze verify ldconfig.service` con unit
upstream Arch + drop-in in `SYSTEMD_UNIT_PATH` temporaneo: pulito
(rc 0; rc 1 senza drop-in e con drop-in è solo `man ldconfig(8)`
assente sull'host Ubuntu, preesistente). Logica ExecCondition
estratta e provata su cmdline/cache finte: live+cache→skip,
live+cache vuota/assente→gira, installato con/senza cache→gira
(5/5). **Gate per la prossima ISO** (non ancora provato): journal
live senza job ldconfig (skip da ExecCondition), `ldconfig -p |
grep -c lib32` > 0 e un binario wine che parte in live (cache di
build completa), primo boot installato con ldconfig che gira una
volta e secondo boot senza.

### Perché dopo la home arriva il grigio, non SDDM/desktop

Ordering attuale, tutti i gate davanti a SDDM sono cappati tranne
quello appena tolto: ldconfig pre-sysinit (37 s osservati, nessun
timeout upstream → ora saltato in live), firstboot `Before=sddm`
cap 30 s, plymouth-quit cap 10 s (`After=` in SDDM + drop-in),
plymouth-quit-wait cap 20 s (gata il completamento di
multi-user.target, da cui graphical.target è `After=`; SDDM è
`WantedBy=graphical.target` via symlink + alias
`display-manager.service` → sddm, e i suoi `After=` propri non
includono multi-user intero), watchdog `Before=sddm` ma
Type=simple con reset veloce (osserva in parallelo, escalation
FAST_FAIL 90 s / HARD_DEADLINE 300 s / GREETER_WAIT 900 s su PC
lenti). Quindi **non esiste un'attesa infinita di ordering** che
spieghi il grigio permanente: nel caso peggiore SDDM viene
*avviato* entro ~1 min dal sysinit. Il grigio vuoto con
Ctrl+Alt+F inerte e tty2 raggiungibile *prima* dice altro: la pila
grafica ha preso il VT (Xorg greeter con root window grigia senza
greeter reso, oppure kwin sessione senza shell/frame presentato —
anelli 6/7 sopra) e il VT-switch non viene servito perché il
proprietario DRM/VT è incastrato o non cede; un'attesa di ordering
lascerebbe console/Plymouth a schermo e VT commutabili. In boot
dettagliato Plymouth è spento (`plymouth.enable=0`): il grigio non
è splash residuo, è già territorio Xorg/kwin. Il fix ldconfig
accorcia e decongestiona la finestra pre-grafica (meno contesa
CPU/IO mentre Xorg/kwin probano l'ibrido) ma **non dichiara di
curare il grigio**: discriminanti alla prossima prova hardware,
in ordine: aspettare oltre le deadline watchdog (90/300 s, poi
greeter senza autologin) prima di dichiarare blocco; bootlog USB
con journal `sddm`/Xorg/kwin e `systemctl status
display-manager.service`; se il greeter livello 3 arriva, colpevole
sessione (anello 7), se resta grigio anche lì, colpevole Xorg su
nouveau (anello 6, cura: voce Senza NVIDIA o pinning GPU greeter).
