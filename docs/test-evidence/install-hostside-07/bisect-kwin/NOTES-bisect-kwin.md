# Bisezione kwin ISO7 (bisect-kwin, 2026-12-20)

Overlay qcow2 `out/qemu-runs/bisect-kwin07/disk.qcow2` su backing
`hostside07/disk-pristine.qcow2` (pristine intatta), OVMF_VARS copiata,
QEMU UEFI TCG smp2 3072 MiB file-backed, vga virtio, niente ISO
(command.txt). Host up 1:39 al via (reboot ~2h: finestra corta).
Un solo QEMU; una variabile per login, logout/terminate tra test;
criterio PASS: desktop stabile >=10 min, kwin stesso pid, nessun
nuovo coredump, screenshot+CPU. FAIL rapido se coredump/pid change.
Config baseline guest: kwin 6.8.4, kwinrc tester da skel
`[Compositing] Backend=OpenGL Enabled=true OpenGLIsUnsafe=false`,
blur+overview+scale+slidingpopups on; nessun environment.d utente/
sistema, nessun drop-in plasma-kwin_wayland. Greeter software PASS
(shot-t0-greeter, CPU greeter 5,6% lifetime a 133 s).

Ricerca config locale (rootfs ISO7): `KWIN_COMPOSE` esiste in
libkwin 6.8.4 ("Unknown KWIN_COMPOSE mode"/"Could not fulfill...");
altri env: KWIN_DISABLE_VULKAN, KWIN_DRM_*, KWIN_FORCE_SW_CURSOR.
kwin.kcfg: Compositing Backend default OpenGL, Enabled default true.
Valori KWIN_COMPOSE storici: O2/O2ES/Q (QPainter)/N — da verificare
in guest (journal "KWIN environment variables" + renderer).

## T0 baseline login (nessuna modifica)

- Login 12:04:12Z, kwin pid753 start 13:05:46 CET, ksplash+
  plasmashell partiti, load fino a 4,85.
- **FAIL**: kwin 753 SIGSEGV 13:06:45 CET (~59 s di vita, coredump
  10,9 MiB, t0-checks.txt/t0-coredump-info.txt), restart pid969
  crash di nuovo 13:07:48 (~24 s). Screenshot sessione nero
  (shot-t0-fail 3,4 KB). Riproduce Run07 live+installato.
- Stack (t0-coredump-info.txt): thread crashante `llvmpipe-1`,
  frame JIT anonimo -> libgallium-26.3.2 (Mesa 26.3.2); main thread
  in `KWin::ItemRendererOpenGL::endFrame` ->
  `EGLNativeFence` -> gallium fence wait;
  `WorkspaceScene::paint`/`Compositor::composite`. Quindi kwin
  compone in OpenGL su **llvmpipe** (virtio-gpu senza virgl: GL
  gia' software), crash nel JIT llvmpipe durante un frame.
- Journal (t0-journal-environ.txt): backend drm auto; Mesa prova
  vdrm/radv ("could not get caps", "vdrm_device_connect failed",
  vulkan "querying vulkan devices failed") 2x a ogni avvio kwin;
  "main thread was hanging temporarily" 13:06:18; Xwayland glamor
  EGL fail -> sw. Environ kwin: nessun QT_/LIBGL/MESA/KWIN (solo
  KWIN_RESTART_COUNT al restart).
- Implicazioni: T4 LIBGL_ALWAYS_SOFTWARE/llvmpipe e' quasi
  certamente no-op (gia' llvmpipe); T1 QT_QUICK_BACKEND=software
  toglie QRhi/GL dai client QtQuick (plasmashell) ma non il
  renderer OpenGL di kwin; T2 QPainter/KWIN_COMPOSE=Q e' il test
  che rimuove il percorso crashante da kwin; T3 effetti off riduce
  shader JIT (blur) ma non endFrame/fence.

## T1 QT_QUICK_BACKEND=software globale utente

Variabile unica vs T0: `~/.config/environment.d/10-bisect.conf`
con `QT_QUICK_BACKEND=software` (environ kwin verificata con la
variabile; kwinrc invariato OpenGL/blur). Nota procedura: dopo
restart sddm il greeter ha utente precompilato e focus password.
- **FAIL rapido**: kwin pid1385 SIGSEGV 13:12:16 CET (~34 s),
  cores 2->3, restart pid1476, screenshot nero, plasmashell non
  ancora in ps (solo ksplash). t1-checks.txt.
- Conclusione: togliere QRhi/GL dai client QtQuick NON basta;
  il crash e' nel renderer OpenGL/llvmpipe di kwin stesso.
  QT_QUICK_BACKEND globale scartato come fix (anche per costo:
  tutte le app QtQuick in software su hardware reale).

## T2 KWIN_COMPOSE=Q (QPainter via env)

Variabile unica vs T0: environment.d `KWIN_COMPOSE=Q` (T1 rimossa,
kwinrc invariato). Environ+journal verificati: "KWIN environment
variables: QList(KWIN_COMPOSE=Q)", nessun "unknown mode"; vulkan
probing invariato.
- **FAIL**: kwin pid1698 SIGSEGV 13:14:18 CET (~10 s, coredump
  6,4 MiB, t2-coredump-info.txt). Nota: cores base inquinata dal
  crash del restart T1 (1476, 13:12:57) durante terminate; il
  crash T2 e' distinto e confermato da coredumpctl info 1698.
- Stack diverso da T0: main thread
  `KWin::OutputLayer::setOutput` <- `DrmGpu::assignOutputLayers/
  testPipelines/checkCrtcAssignment` <- `Workspace::init`.
  QPainter via KWIN_COMPOSE su Wayland/DRM o non supportato o
  espone crash output-layer all'avvio: **scartato come fix**.

## T3 effetti/blur/animazioni off (kwinrc)

Variabile unica vs T0: tutti i `[Plugins]` kwinrc a false
(blur/overview/scale/fade/morphingpopups/slidingpopups/
minimizeanimation/zoom/snaphelper; verificato 0 `=true`),
nessun environment.d, Backend=OpenGL Enabled=true invariati.
(AnimationSpeed assente nel kwinrc riscritto da Plasma.)
- **FAIL**: kwin pid2050 crash entro ~35 s (vivo etimes19 a
  13:16:54, restart pid2126 a 13:17:28, cores 7->8,
  t3-checks.txt), screenshot nero.
- Conclusione: blur/effetti non necessari al crash; spegnerli
  non e' un fix (e degraderebbe il prodotto).

## T4 LIBGL_ALWAYS_SOFTWARE=1

Variabile unica vs T0: environment.d `LIBGL_ALWAYS_SOFTWARE=1`,
kwinrc ripristinato da backup (blur on).
- **FAIL**: kwin pid2383 crash entro ~45 s (vivo etimes23 a
  13:19:31, restart pid2459 a 13:20:07, cores 9->10,
  t4-checks.txt).
- Conclusione: no-op confermato, kwin era gia' su llvmpipe
  (thread llvmpipe-1 in T0); forzare software GL non cambia
  il percorso crashante.

## T5 vga std invece di virtio (stesso overlay, reboot QEMU)

Variabile unica vs T0: `-vga std` (bochs 1234:1111, /dev/dri
card0, nessun render node), guest baseline (env rimossa,
kwinrc blur on). Greeter PASS (shot-t5-greeter2).
- **PASS stabilita' >=10 min**: kwin pid688 stesso pid per
  tutto il poll 596 s, etimes 609 s al check finale, cores
  invariati 11->11, plasmashell vivo (t5-checks.txt).
  Desktop+welcome installato visibili a 5 min
  (shot-t5-5min: welcome, sistema installato, kernel
  6.18.68-2-lts). CPU lifetime kwin 11,0% RSS 382 MiB,
  plasmashell 21,2% RSS 583 MiB (carico drkonqi arretrato dai
  crash T0-T4: journal mostra le GUI drkonqi in coda; load
  guest picco 11,2 poi 0,44).
- Caveat: screenshot nero da ~9 min (shot-t5-9min/end/wake
  3,1 KB) nonostante mouse/shift: blanking/DPMS bochs o output
  non riattivato in questa prova; sessione/processi vivi.
  Da non confondere col crash-loop: nessun coredump nuovo.
- Conclusione: il trigger richiede il percorso **virtio-gpu**
  (render node/vdrm/dmabuf/fence/direct-scanout) in
  combinazione con llvmpipe; llvmpipe da solo (bochs) regge
  >=10 min. vga std non e' un fix prodotto (config VM utente),
  ma isola il percorso. Prossimi test su virtio, una variabile:
  LP_NUM_THREADS=1 (thread llvmpipe crashante; env letto solo
  da llvmpipe, innocuo su GPU vera), KWIN_DRM_NO_DIRECT_SCANOUT=1,
  KWIN_DISABLE_VULKAN=1 (probing vdrm/radv), GALLIUM_NOSSE=1.

## T6 LP_NUM_THREADS=1 su virtio (extra, dal thread crashante)

Host reboot 12:35Z durante il boot T6 (QEMU ucciso prima del
login, ripristinato da cache dpkg); overlay e env intatti.
Variabile unica vs T0: environment.d utente `LP_NUM_THREADS=1`
(environ kwin verificata), vga virtio, kwinrc blur on.
- **PASS >=10 min su virtio**: kwin pid665 stesso pid tutto il
  poll 582 s, etimes 607-654 s ai check finali, cores invariati
  11->11, plasmashell vivo, load guest 7,7 -> 0,08 a regime
  (t6-checks.txt). CPU lifetime kwin 27-29% RSS ~420 MiB,
  plasmashell ~24% RSS 520 MiB (drkonqi arretrato incluso).
- Screenshot neri durante il poll = lock screen (LockedHint=yes,
  kscreenlocker_greet in journal da ~13:44, UI nera/lenta su
  TCG), non crash: unlock con password (LockedHint=no) + Meta
  -> desktop+pannello visibili (shot-t6-start 13:49).
- Ipotesi: llvmpipe multithread (worker llvmpipe-1 crashante in
  T0, JIT) su virtio-gpu/TCG; LP_NUM_THREADS=1 serializza il
  raster llvmpipe. Env letto solo da llvmpipe: su GPU vera con
  driver hardware e' ignorato. Da confermare con secondo login
  identico (T6b) prima di applicare in sorgente.

## T6b/T7 conferma LP_NUM_THREADS=1 (2 login virtio extra)

- T6b (env utente, secondo login identico): **PASS**, kwin
  pid1696 etimes 618 s al check finale, cores 11 invariati,
  desktop a 5 min (shot-t6b-5min), load 8,0 -> 0,15
  (t6b-checks.txt).
- T7 (meccanismo sorgente esatto): env utente rimossa,
  `/etc/environment.d/10-tushios-llvmpipe.conf` con
  `LP_NUM_THREADS=1`; environ kwin verificata con la variabile.
  **PASS**, kwin pid2597 etimes 600 s, cores 11 invariati,
  plasmashell vivo, load -> 0,24 (t7-checks.txt). Screenshot
  neri = lock screen come T6.
- Totale virtio: baseline/varianti T0-T4 crash 5/5 entro
  10-60 s; LP_NUM_THREADS=1 stabile >=10 min 3/3 login.

## Conclusione bisezione

| Test | Variabile | Esito |
|---|---|---|
| T0 baseline virtio | nessuna | FAIL kwin SIGSEGV ~59 s, llvmpipe JIT/endFrame |
| T1 QT_QUICK_BACKEND=software globale | env utente | FAIL ~34 s |
| T2 KWIN_COMPOSE=Q | env utente | FAIL ~10 s OutputLayer/DrmGpu init |
| T3 effetti/blur/animazioni off | kwinrc plugins false | FAIL ~35 s |
| T4 LIBGL_ALWAYS_SOFTWARE=1 | env utente | FAIL ~45 s (gia' llvmpipe) |
| T5 vga std (bochs) | config QEMU | PASS >=10 min, desktop+welcome |
| T6/T6b LP_NUM_THREADS=1 virtio | env utente | PASS >=10 min x2, desktop |
| T7 LP_NUM_THREADS=1 via /etc/environment.d | meccanismo sorgente | PASS >=10 min |

Causa: crash del worker multithread llvmpipe (JIT libgallium
Mesa 26.3.2) nel compositing OpenGL di kwin su virtio-gpu
senza virgl/TCG; non client QtQuick, non blur/effetti, non
forzatura software GL. KWin 6.8 Wayland non ha renderer
QPainter (solo ItemRendererOpenGL/Vulkan; nessun ICD
lavapipe in ISO): compositing software via kwinrc/KWIN_COMPOSE
non e' una via. Fix applicato in sorgente incondizionato:
`iso/airootfs/etc/environment.d/10-tushios-llvmpipe.conf`
(LP_NUM_THREADS=1, letto solo da llvmpipe, ignorato dai driver
hardware; costo solo nel fallback software). Resta da
riverificare dopo rebuild ISO: live autologin >=10 min,
installato, Calamares GUI, e su KVM/hardware reale che il
desktop resti fluido (env ininfluente atteso). Lock screen
nera/lenta su TCG osservata in T6/T7: separata, da valutare.
