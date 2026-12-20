# Forense kwin_wayland crash-loop ISO7 (2026-12-20)

Analisi solo su evidenze esistenti (niente QEMU/build in questo
workstream): `boot-uefi-07/` (NOTES.md, diag-live.txt,
checks-live.txt, checks-live-prelogin.txt, command.txt),
`install-hostside-07/` (NOTES.md, checks-installed.txt,
command.txt), `boot-uefi-06/FORENSIC.md`,
`boot-uefi-06/bisect/NOTES-bisect.md`, TEST-REPORT Run 05/06/07,
pkglist rebuild-6/7, skel `iso/airootfs/etc/skel/.config/kwinrc`.
Orari CET (journal guest). ISO7 `fb5fc1b9…`, 1073 pkg, QEMU UEFI
TCG smp2, 3072 MiB file-backed, `-vga virtio` senza virgl/gl=on
(command.txt identici live/installato): niente GL host, il
rendering guest è software.

## Fatto centrale: il thread che segfaulta è llvmpipe

Live, primo crash e restart, audit kernel `ANOM_ABEND sig=11
exe=/usr/bin/kwin_wayland` con `comm="llvmpipe-0"` (PID 826,
915, 960) e `comm="llvmpipe-1"` (PID 939): **il thread in fault
è un worker llvmpipe di Mesa**, non il main thread kwin, non un
client. È la stessa famiglia del crash ISO6 (SIGSEGV in
libgallium-26.3.2, frame #0 `n/a + 0x0` compatibile con JIT
llvmpipe, in `QRhi::endFrame` di ksplash/greeter,
`boot-uefi-06/FORENSIC.md`), spostata nel compositore stesso:
greeter/ksplash ora sono software (`QT_QUICK_BACKEND=software`,
CPU 2,6–4,7% vs 169–183% GL, nessun segfault greeter in ~26 min
live) e l'unico processo rimasto sul percorso OpenGL/gallium a
sessione è kwin (skel kwinrc: `[Compositing] Backend=OpenGL
Enabled=true GLCore=true GLPreferBufferSwap=a`, blur strength 6,
overview/scale/squash/morphingpopups/slidingpopups/
minimizeanimation/zoom attivi). `QT_QUICK_BACKEND` non è
applicabile a kwin: non è una scena QtQuick, è compositing GL.

**Limite evidenze (importante)**: lo stack kwin ISO7 NON è nelle
evidenze salvate. diag-live.txt dichiara `journal kwin/sddm/
session (no stack)` e `journal err first 60 lines no stack`;
checks-installed.txt ha solo `kwin journal tail` (restart
count) e `coredumps tail` (lista, ~9–10,4 MiB, SIGSEGV). Gli
stack completi salvati sono solo quelli SIGABRT a cascata dei
client (`no Qt platform plugin`, libQt6Core +0x9a51c ←
QMessageLogger::fatal +0x9b355 ← libQt6Gui +0xe9451: conseguenza
della sparizione del socket Wayland, non causa). Quindi: niente
offset gallium/kwin ISO7 da confrontare con ISO6
(+0x323997 → … → +0x87eb69); chi afferma un offset kwin da
queste evidenze inventa. Il primo test discriminante è
catturarlo (sotto).

## Timeline live (autologin, diag-live.txt)

| Ora | Evento | Lettura |
|---|---|---|
| 11:56:49–53 | autologin tushios, sessione plasma.desktop Wayland, VT1 | normale |
| 11:57:02–03 | `Starting/Started KDE Wayland Compositor` | kwin PID 826 parte |
| 11:57:08 | `No backend specified, automatically choosing drm` | backend DRM/virtio, nessuna env KWIN forzata |
| 11:57:11 e 11:57:14 | 2× `MESA: vdrm_device_connect failed`, `radv/amdgpu: failed to initialize device`, `querying vulkan devices failed: ErrorInitializationFailed` | probing Vulkan: ICD radv/intel presenti (vulkan-radeon/intel 26.3.2, **niente vulkan-swrast** in pkglist), nessun device Vulkan su virtio senza virgl; fallback OpenGL |
| 11:57:52 | **kwin SIGSEGV, comm=llvmpipe-0**, KCrash crashRecursionCounter=2 | **primo crash, 49 s dopo lo start** (38 s dopo il secondo probing Vulkan): finestra di startup sessione, shader/effetti/client in caricamento |
| 11:57:54 | kded6: Qt platform plugin wayland non caricabile | cascata: socket sparito |
| 11:57:55 → 11:58:07 | restart 1 (PID 915), stesso probing Vulkan, SIGSEGV llvmpipe-0 | vita **12 s** |
| 11:58:08 → 11:58:18 | restart 2 (PID 939), SIGSEGV llvmpipe-1 | vita **10 s** |
| 11:58:19 → 11:58:26 | restart 3 (PID 960), SIGSEGV llvmpipe-0 | vita **7 s** |
| 11:58:28 | restart 4 (PID 985), probing identico | loop |
| 11:59:36–56 | kactivitymanagerd/kded6/ksplashqml SIGABRT Qt platform, coredump 0,65–1,1 MiB | cascata, non causa |
| 12:04:55 | greeter software vivo, CPU 4,7% elapsed 296 s, load 0,15/0,99/0,88, free available 2349 MiB swap 0 | sistema sano senza sessione; OOM escluso |
| ~12:05–12:11 | secondo login GUI manuale: stesso esito, sessione muore, client SIGABRT in massa | 2/2 live |
| 12:20:54 | load 11,47/11,84/7,77, top = drkonqi-coredump-processor/systemd-coredump | load = **conseguenza** del loop coredump/drkonqi, non innesco del primo crash |

I restart muoiono più in fretta del primo (7–12 s vs 49 s):
client già in reconnect, cache shader calda, drkonqi/coredump
in parallelo sulle 2 vCPU TCG. Il primo crash avviene invece a
sistema scarico e prima di qualunque cascata: la cascata
amplifica il loop, non lo spiega.

## Timeline installato host-side (checks-installed.txt)

Login tester, niente autologin, firstboot/flathub stamp già
presenti (12:39) prima del login: firstboot escluso come causa
necessaria, come già in ISO6.

| Restart | Start (env log) | KCrash | Vita | Coredump registrato |
|---|---|---|---|---|
| ≤2 (PID 883) | n/d | 12:45:02 (timestamp metadata drkonqi) | n/d | 12:45:19, 9 MiB |
| 3 (PID 920) | 12:45:21 | 12:45:32 | 11 s | 12:45:48, 9 MiB |
| 4 (PID 956) | 12:45:51 | 12:46:34 | 43 s | 12:46:58, 10,4 MiB |
| 5 (PID 1169) | 12:47:04 | 12:48:24 | 80 s | 12:48:44, 10,6 MiB |
| 6 (PID 1407) | 12:48:50 | 12:49:07 | 17 s | 12:49:25, 9 MiB |
| 7 (PID 1492) | 12:49:31 | 12:49:48 | 17 s | 12:50:05, 9,1 MiB |
| 8 (PID 1585) | 12:50:07 | 12:50:19 | 12 s | 12:50:49, 9 MiB |
| 9 (PID 1825) | 12:50:55 | 12:51:16 | 21 s | 12:51:41, 9 MiB |
| 10 (PID 2366) | 12:51:46 | vivo al check 12:53:12 (elapsed 88 s, CPU 21,8%, RSS 328 MiB) | ≥88 s | — |

Precisazione sui "40–100 s": è la cadenza dei coredump
registrati (gap 29–106 s), che include 17–30 s di ritardo
systemd-coredump/drkonqi sotto carico TCG; la vita effettiva di
kwin è 11–80 s, variabile, e il restart 10 sopravvive ≥88 s:
**intermittente anche dentro il loop**, non un timer
deterministico. Secondo login 12:56: SIGSEGV 12:58:49 e
12:59:42, stesso ciclo. A 12:53 load 15,41/7,46/3,64 con 6+
drkonqi-coredump-gui vivi (CPU 3,6–12,6% ciascuno, RSS
66–420 MiB) più plasmashell/welcome vivi ma inutilizzabili:
anche qui load e RAM drkonqi sono amplificatore/conseguenza.
ksplash software CPU 4,3%/0,6%: il fix ksplash regge, muore di
cascata col socket.

## Env sessione e versioni

- Env kwin registrata: solo `KWIN_RESTART_COUNT=n` (il log
  `KWIN environment variables` elenca solo quella). User manager
  env dump live: solo `DBUS_SESSION_BUS_ADDRESS`. Nessuna
  `QT_QUICK_BACKEND/QSG_*/LIBGL_*/MESA_*/KWIN_*` in sorgente per
  la sessione: le uniche env grafiche sono greeter
  (`GreeterEnvironment=QT_QUICK_BACKEND=software`) e ksplash
  (drop-in software). Environ greeter non leggibile da tty3
  (permesso negato), ma CPU/RSS provano il backend software.
- Versioni (pkglist rebuild-7, **identiche a rebuild-6, diff
  vuoto**): kwin 6.8.4-2, mesa 1:26.3.2-1, qt6-base 6.12.1-2,
  plasma-workspace 6.8.4-1, libdrm 2.4.134-1, linux-lts
  6.18.68-2, llvm-libs 23.1.7-3. Delta ISO6→ISO7 in sorgente:
  solo greeter/ksplash software + maschera Discover. **Nessun
  delta tocca kwin/Mesa/effetti**: ISO7 non ha introdotto il
  crash kwin, ha rimosso i crash che lo precedevano/mascheravano
  (in ISO6 ksplash/greeter morivano prima; kwin usciva senza
  coredump nel teardown, vedi FORENSIC ISO6).

## Confronto ISO5/ISO6 PASS

- ISO5 live (Run 05 + controllo n=2 bisezione): desktop+welcome
  PASS a ~8 min, vivo a 10 min, 0 coredump, stessa config
  QEMU/virtio/TCG e stesse versioni Mesa/Qt/kwin di ISO6/7
  (FORENSIC ISO6: stack grafico identico, delta pkglist solo
  fakeroot/kup/libgit2/llhttp + config).
- ISO6 installato bisezione T0: greeter+sessione+welcome PASS
  5 min (kwin 40% CPU, plasmashell 47%); T4 con fix software:
  desktop raggiunto, osservazione interrotta da host reboot a
  ~3 min. T3: carico guest 2×`yes` + greeter GL, crash non
  riprodotto.
- ISO6 live/installato prima della bisezione: fail 4/4
  (ksplash/greeter). ISO7: greeter PASS, kwin fail 2/2 live +
  2 login installato, restart fino a 10.

Lettura: stesso stack, esiti bimodali per finestra temporale
(4/4 fail, poi 0/4 greeter GL in bisezione, poi kwin loop in
ISO7). Compatibile con crash latente llvmpipe la cui
probabilità dipende da carico/timing host TCG e da quanto
lavoro GL continuo la sessione fa nei primi minuti; non
compatibile con regressione deterministica di un file delta
(il delta ISO7 è sottrattivo sul percorso GL). Campione PASS
ISO5/ISO6 piccolo (5–10 min): non prova immunità, prova solo
che il crash non è deterministico a ogni boot.

## Ipotesi ordinate

### H1 (più probabile): SIGSEGV worker llvmpipe nel compositing OpenGL kwin su DRM virtio senza virgl, sotto TCG
Pro: faulting thread `llvmpipe-0/1` in tutti i crash live
registrati con audit; stessa libreria/famiglia del crash ISO6
gallium/QRhi con frame JIT; greeter/ksplash software (niente
gallium) stabili nella stessa finestra in cui kwin loopa;
versioni identiche ISO5/6/7 e delta ISO7 sottrattivo;
intermittenza per finestra e dentro il loop (restart 10 ≥88 s,
vite 7–80 s). Contro: manca lo stack kwin, quindi non è
dimostrato che l'offset sia quello ISO6 né quale pass GL
(blur, overview, scanout, Xwayland) lo inneschi.

### H2: un effetto/pass specifico (blur pannello in primis) innesca il path llvmpipe fragile
Pro: blur attivo strength 6 su pannello/menu traslucidi è il
pass più caro e continuo a sessione appena partita; overview/
scale/squash/morphing/sliding/minimize/zoom attivi; primo
crash a 49 s = quando plasmashell/welcome/pannello sono
caricati e composti. Contro: in T0 ISO6 la stessa config
effetti ha retto 5 min; nessun log lega il crash a un effetto.
H2 è un sotto-caso di H1 (quale shader), non un'alternativa.

### H3: probing Vulkan radv/vdrm a ogni start lascia Mesa in stato sporco / race col fallback GL
Pro: 2× `vdrm_device_connect failed` + `querying vulkan
devices failed` a ogni start kwin, 5–38 s prima del crash;
ICD vulkan-radeon/intel installati senza device Vulkan reale
(niente vulkan-swrast, niente virgl). Contro: il probing
fallisce pulito con errore gestito, e presumibilmente avveniva
anche nelle sessioni PASS ISO5/ISO6 T0 (non registrato: da
verificare); il fault è in un worker llvmpipe GL, non in radv.
Da testare perché è economico da escludere (ICD off).

### H4: timing/carico TCG + cascata drkonqi/coredump rende il loop auto-sostenuto
Pro: vite restart più corte del primo crash; load 11–17 e
decine di drkonqi/coredump sulle 2 vCPU; finestre bimodali.
Contro: il primo crash live è a sistema scarico, prima della
cascata; T3 (2×`yes`) non ha riprodotto il crash greeter.
Amplificatore dimostrato, innesco non dimostrato.

### H5: config skel kwinrc (GLCore=true, GLPreferBufferSwap=a) forza un path core-profile fragile su llvmpipe
Pro: sono scelte nostre, non default verificati su llvmpipe;
`OpenGLIsUnsafe=false` dichiara sicuro ciò che qui crasha.
Contro: stessa config nelle sessioni PASS; nessun log di
contesto GL (versione/renderer) salvato. Sotto-caso economico
di H1/H2 da testare con kwinrc stock.

### Escluse con evidenza
Firstboot/flathub/reflector come causa necessaria (installato:
stamp 12:39 pre-login, loop identico al secondo login; live:
aggravante plausibile solo); autologin (installato senza,
loop identico); greeter/ksplash (software, stabili, CPU ~4%);
OOM/RAM (available 2,3 GiB, swap 0, coredump kwin ~9 MiB non
OOM-kill); plugin Qt mancanti (SIGABRT client = cascata post
socket, stack QMessageLogger::fatal); Xsetup (escluso già in
ISO6); delta ISO7 (sottrattivo sul GL, pkglist identica a
ISO6); kernel/Xorg/sddm daemon (vivi, tty3 e autotest sistema
PASS 33/3 live, 47/2 installato).

## Test discriminanti minimi (guest overlay, una variabile alla volta)

Ordine pensato per costo/informazione; criterio PASS comune:
sessione viva ≥10 min, restart count fermo, 0 nuovi coredump
kwin, desktop/welcome screenshot.

1. **Cattura stack (prerequisito, 1 login)**: al primo crash
   `coredumpctl info kwin_wayland` completo (tutti i thread,
   offset librerie), `journalctl -b -o short-iso` senza filtro
   err, environ kwin, renderer (`eglinfo`/`glxinfo -B` da
   sessione o tty). Discrimina: offset = gallium ISO6
   (+0x323997…) → H1 confermata stessa radice; offset in
   libkwin/DRM/GBM → H1 va riscritta.
2. **llvmpipe single-thread**: drop-in user
   `plasma-kwin_wayland.service.d` con
   `Environment=LP_NUM_THREADS=1`, login installato. Se regge:
   race/threading worker llvmpipe (comm llvmpipe-0/1) e
   workaround VM immediato da valutare. Se crasha uguale:
   non è (solo) il threading.
3. **Driver gallium alternativo**: `Environment=
   GALLIUM_DRIVER=softpipe` (lento, solo diagnosi) e in
   separata `LIBGL_ALWAYS_SOFTWARE=1` esplicito. Softpipe PASS
   + llvmpipe FAIL = JIT llvmpipe; entrambi FAIL = path
   gallium/GBM/DRM più a monte.
4. **Effetti**: prima solo `blurEnabled=false` in kwinrc
   utente, poi tutti gli effetti off, poi
   `[Compositing] Enabled=false`. Discrimina H2 e dà il
   workaround più mirato (blur off su VM/software renderer).
5. **Vulkan ICD off**: `Environment=VK_DRIVER_FILES=/dev/null`
   (o rimozione ICD radv/intel in overlay) su kwin: spariscono
   i `vdrm_device_connect failed`; se il loop resta, H3 esclusa.
6. **kwinrc stock**: rinomina `~/.config/kwinrc` (niente
   GLCore/GLPreferBufferSwap/effetti nostri), login. Discrimina
   H5 in un colpo solo; poi reintrodurre a blocchi se PASS.
7. **Cascata off**: maschera drkonqi-coredump-launcher/
   processor in overlay e misura solo tempo-al-primo-crash su
   3 login: se il primo crash resta ~10–80 s, H4 è solo
   amplificatore (atteso).
8. **Solo dopo, per la release**: `-vga std` (bochs DRM),
   virtio-vga-gl/virgl, KVM/hardware reale. Dice se è
   specifico TCG+llvmpipe+virtio; non serve al bisect e un PASS
   lì non chiude il bug per le VM senza accelerazione.

Non proporre come fix senza questi test: `QT_QUICK_BACKEND`
per kwin (non applicabile), detection VM per spegnere il
compositing (decisione prodotto da prendere con H1/H2
dimostrate), ritardo firstboot (escluso come necessario).
