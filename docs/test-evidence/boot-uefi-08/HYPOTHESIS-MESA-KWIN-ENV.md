# Leve Mesa llvmpipe / KWin residue (statico, 2026-12-20)

Strings su rootfs ISO8 (`.build-env/archroot/root/work/x86_64/airootfs`):
`libgallium-26.3.2-arch1.2.so`, `libEGL_mesa.so.0.0.0`,
`libvulkan_lvp.so`, `libkwin.so.6.8.4`, `kwin_wayland`, drirc.d.
Niente QEMU/build, nessuna modifica ISO: solo A/B per agente VM.

Stato noto: LP_NUM_THREADS=1 attivo, crash intermittente
`llvmpipe-0` (1/6 login >=10 min), FAIL KWIN_DISABLE_VULKAN=1,
KWIN_DRM_NO_DIRECT_SCANOUT=1, GALLIUM_NOSSE=1. Stack storico:
main `endFrame -> EGLNativeFence` wait, worker in JIT libgallium.

**Criterio statistico**: con baseline 1/6 PASS, un singolo login
>=10 min NON prova nulla. PASS A/B = >=3 login consecutivi
>=10 min stesso pid kwin (o 1x >=30 min con stress: overview,
blur pannello, apertura welcome/Calamares), zero coredump kwin.
Una variabile per A/B, LP_NUM_THREADS=1 sempre, drop-in utente
`~/.config/systemd/user/plasma-kwin_wayland.service.d/10-ab.conf`
+ daemon-reload + relogin (pattern HYPOTHESIS-LAVAPIPE.md).
Verifica ogni volta: environ kwin contiene la variabile e journal
"KWIN environment variables" la elenca. Attenzione: diverse env
KWin sono presence-based (qEnvironmentVariableIsSet): per
rimuoverle va tolta la riga, `=0` potrebbe NON spegnerle.

## Mesa: env reali in libgallium (verificate strings)

| Env | Esiste | Effetto / giudizio |
|---|---|---|
| `LP_NUM_THREADS` | sì (+libvulkan_lvp) | già =1, serializza raster per istanza |
| `LP_JIT_*` | **no, nessuna** | niente leva JIT dedicata llvmpipe |
| `LP_DEBUG`, `LP_PERF` | sì | token LP_PERF in binario: `no_rast,no_blend,no_depth,no_alphatest,no_ts,no_linear,no_mipmap,no_mip_linear,no_aos_sampling,no_rast_linear` — disabilitano pezzi di raster: solo diagnostica (rendering rotto), mai prodotto. Nessun `no_llvm` |
| `LP_NO_RAST`, `LP_NATIVE_VECTOR_WIDTH`, `LP_CONTEXT_RESET_FILE` | sì | diagnostica; vector width 128 ~ GALLIUM_NOSSE già FAIL, bassa priorità |
| `GALLIUM_DRIVER` | sì (valori `llvmpipe`,`softpipe` adiacenti in strings) | **softpipe: mai testato** (solo proposto in FORENSIC-KWIN.md). Vedi A/B-1 |
| `GALLIUM_THREAD` | sì (codice threaded_context `tc:`) | A/B-4: tc off candidato, semantica da confermare in guest |
| `GALLIUM_NOSSE` | sì | già FAIL var3 |
| `GALLIUM_OVERRIDE_CPU_CAPS`, `GALLIUM_DUMP_CPU` | sì | diagnostica CPU caps TCG |
| `GALLIUM_PRINT_OPTIONS=1` | sì | stampa opzioni driver/drirc a stderr: usarlo in guest per confermare semantica GALLIUM_THREAD/LP_* prima dell'A/B |
| `GALLIUM_HUD*`, `GALLIUM_TRACE*`, `GALLIUM_DDEBUG*`, `GALLIUM_NOOP`, `GALLIUM_TESTS` | sì | irrilevanti/noop rompe rendering |
| `DRAW_USE_LLVM` | sì | draw module (vertex) LLVM: con softpipe, `=0` elimina l'ultimo JIT LLVM nel percorso GL kwin |
| `SOFTPIPE_DEBUG`, drirc `use_llvm` | sì | softpipe può usare LLVM via draw; default da verificare |
| `MESA_SHADER_CACHE_DISABLE` / `MESA_GLSL_CACHE_DISABLE`, `MESA_SHADER_CACHE_DIR/MAX_SIZE`, `MESA_DISK_CACHE_*` | sì | cache fredda live (home tmpfs) vs calda installato = possibile margine live/installato. DISABLE = più JIT: diagnostica inversa, mai prodotto |
| `LIBGL_ALWAYS_SOFTWARE` | sì | già T4 FAIL (già llvmpipe) |
| `LIBGL_KOPPER_DISABLE/DRI2` (libEGL_mesa) | sì | kopper=EGL su Vulkan/zink; kwin è già GL llvmpipe, bassa priorità |
| `MESA_LOADER_DRIVER_OVERRIDE`, `MESA_HW_ACCEL_SELECT` | sì | override loader DRI; più grezzo di GALLIUM_DRIVER |
| `MESA_NO_ERROR`, `MESA_EXTENSION_OVERRIDE`, `MESA_GL/GLES/GLSL_VERSION_OVERRIDE` | sì | no: nascondono errori/estensioni, non serializzano nulla |
| `EGL_PLATFORM`, `EGL_DISPLAY`, `EGL_LOG_LEVEL` (libEGL_mesa) | sì | nessuna leva fence/sync: **non esiste env EGL/Mesa per disabilitare native fence** |
| `ZINK_USE_LAVAPIPE`, `ZINK_DEBUG` | sì, `zink_dri.so` presente | GL->Vulkan->lavapipe = doppio JIT llvmpipe: atteso peggio, ultimo |
| `mesa_glthread` (drirc) | già **off per kwin_wayland** in `00-mesa-defaults.conf` | glthread escluso come causa, niente da fare |

Softpipe vs llvmpipe vs lavapipe: softpipe = rasterizzatore
software scalar/interprete TGSI, niente JIT fragment/raster
(vertex via draw, LLVM opzionale -> DRAW_USE_LLVM=0 lo spegne).
Stabilità attesa massima, prestazioni minime: fill-rate molto
inferiore a llvmpipe single-thread (blur/overview probabilmente
inutilizzabili a 1280x800 in TCG; su CPU reale senza GPU resta
lento ma usabile con effetti ridotti). Lavapipe/zink restano
llvmpipe sotto: nessuna via di fuga dal JIT.

## KWin 6.8.4: env reali rilevanti (verificate strings libkwin)

Complete KWIN_* in binario: ALLOW_DMABUF_V6,
ALLOW_VULKAN_MGPU_COPIES, AUTO_BRIGHTNESS_DEADZONE, COMPOSE,
DEVICE_SKIPS_INPUT_METHOD, DISABLE_TONEMAPPING,
DISABLE_UDMABUF_IMPORT, DISABLE_VULKAN (FAIL), DPMS_WORKAROUND_TIMEOUT,
DRM_ALLOW_INTEL/NVIDIA_COLORSPACE, DRM_DEVICES,
DRM_DISABLE_BUFFER_READABILITY_CHECKS, **DRM_DISABLE_TRIPLE_BUFFERING**,
DRM_FORCE_GL_FINISH_MGPU_COPY, **DRM_FORCE_GL_FINISH_PRESENT**,
DRM_FORCE_SCALING_MODE, DRM_NO_AMS, DRM_NO_DIRECT_SCANOUT (FAIL),
DRM_OVERRIDE_SAFETY_MARGIN, DRM_PENDING_CONFIG_TIMEOUT,
DRM_PREFER_COLOR_DEPTH, DRM_USE_COLOR_PIPELINE, DRM_USE_MODIFIERS,
EFFECTS_FORCE_ANIMATIONS, ENABLE_HW_ROTATION,
FORCE_ASSUME_HDR_SUPPORT, FORCE_NUM_LOCK_EVALUATION, FORCE_SW_CURSOR,
GL_DEBUG, HANG_DETECTION_TIMEOUT, IM_WAYLAND_DEBUG,
LIBINPUT_NO_PLUGINS, LOG_PERFORMANCE_DATA, **NO_TIMER_QUERY**,
NO_XWAYLAND_ALLOW_COMMITS, PERF_FTRACE(_FILE), PERSISTENT_VBO,
RENDER_NODES, SCENE_VISUALIZE, SKIP_CLOSE_ANIMATION,
SUPPORT_EXTERNAL_MEMORY_HOST, USE_BUFFER_AGE, USE_FIXES_V2,
USE_OVERLAYS, VULKAN_FORCE_LINEAR_DST, VULKAN_VALIDATION,
WAYLAND_* (buffer/fractional/commit-timing), X11_*, XKB_DEFAULT_KEYMAP.
Binario kwin_wayland: FORCE_OWN_QPA, XWAYLAND_DEBUG, QT_QPA_PLATFORM.

- `KWIN_COMPOSE`: valori storici O2/O2ES (O2ES in strings)/Q/N;
  Q già T2 FAIL OutputLayer su DRM: non è una via.
- `QT_QPA_PLATFORM`: kwin ha QPA proprio (FORCE_OWN_QPA);
  impostarla (wayland/offscreen) rompe, non usare.
- Nessuna env KWin per disabilitare EGLNativeFence/sync
  direttamente: le leve fence sono indirette (glFinish present,
  triple buffering, timer query, dmabuf/modifiers).

## A/B VM ordinati (probabilità x informazione / costo UX)

1. **`GALLIUM_DRIVER=softpipe`** (solo kwin, LP resta).
   Elimina JIT raster llvmpipe: discriminante massimo.
   PASS x3 -> causa = JIT/raster llvmpipe, prodotto condizionale
   sotto. FAIL -> non è llvmpipe-specifico, inseguire kwin/DRM.
   Verifica: renderer softpipe (journal/glxinfo nel processo o
   assenza thread llvmpipe-0 in `ps -T`), desktop visibile
   (lento ok). Poi variante 1b `+DRAW_USE_LLVM=0` per zero-JIT.
2. **`KWIN_DRM_FORCE_GL_FINISH_PRESENT=1`** (llvmpipe resta).
   glFinish sincrono prima del present: serializza main/worker
   esattamente sul percorso endFrame/fence dello stack storico,
   tenendo velocità llvmpipe. Miglior candidato prodotto se PASS.
3. **`KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1`**. Meno buffer in
   volo, meno fence in coda. Costo UX minimo anche su hardware.
4. **`GALLIUM_THREAD=0`**. Threaded context gallium off
   (confermare prima con GALLIUM_PRINT_OPTIONS=1 in guest che
   l'opzione esista e il valore la spenga; se semantica diversa,
   saltare). Nota glthread già off via drirc: tc è un altro layer.
5. **`KWIN_NO_TIMER_QUERY=1`**. Toglie GL timer query dal
   percorso frame (sync potenziale in endFrame).
6. `KWIN_DRM_USE_MODIFIERS=0` poi `KWIN_DISABLE_UDMABUF_IMPORT=1`
   (una alla volta): percorso dmabuf/import, probabilità bassa
   su virtio senza virgl.
7. Diagnostici (non PASS prodotto): `LP_PERF=no_rast` (schermo
   rotto atteso: se kwin sopravvive >=10 min, il crash è nel
   raster/JIT, non nel present), `MESA_SHADER_CACHE_DISABLE=1`
   (se peggiora: JIT compile è l'innesco e cache calda spiega
   installato PASS; se migliora: race cache, indagare).
8. Ultimo: `GALLIUM_DRIVER=zink` + `ZINK_USE_LAVAPIPE=1`.
   Atteso peggio (doppio JIT), solo completezza.

Combinazioni solo dopo un PASS singolo: es. glFinish+triple-off
se ciascuno riduce ma non elimina (misurare crash/login, non
solo PASS/FAIL).

## Fix prodotto candidati (nessuno senza A/B PASS x3)

- **Incondizionato sicuro**: solo `LP_*` (letto unicamente da
  llvmpipe, zero costo GPU vera) — già fatto. Nessuna altra env
  sopra è incondizionata: GALLIUM_DRIVER=softpipe forzerebbe
  softpipe anche su GPU vera (catastrofico), FORCE_GL_FINISH
  stallerebbe ogni frame su hardware, GALLIUM_THREAD=0 toccherebbe
  tc di iris/radeonsi.
- **Condizionale renderer software** (softpipe o glFinish):
  rilevamento prima di kwin, in ordine di preferenza:
  1. probe EGL breve in processo separato (timeout 5 s, crash
     isolato) che stampa GL_RENDERER; se contiene
     llvmpipe/softpipe/swrast -> scrive drop-in utente kwin con
     la leva vincente. Da eseguire in oneshot utente
     `Before=plasma-kwin_wayland.service` al primo login e a
     ogni login finché renderer=software (l'hardware può
     cambiare: driver installato dopo -> probe successivo
     rimuove il drop-in). daemon-reload prima che kwin parta
     è il punto fragile da testare in VM.
  2. euristica sysfs senza probe GL: driver DRM da
     `/sys/class/drm/card*/device/driver` (virtio-pci senza
     virgl, simpledrm, vkms, bochs) -> software. Più semplice,
     ma manca GPU vera senza driver (nomodeset) e va mantenuta.
  3. drirc per-driver (`<device driver="llvmpipe">`): zero
     costo hardware e niente probe, ma NON può selezionare
     softpipe né impostare env KWin; utile solo per opzioni
     Mesa future.
  Con softpipe condizionale: abbinare effetti ridotti (blur
  off) solo in quel ramo, identità Win11 intatta su GPU vera.
  Con glFinish condizionale: nessun taglio effetti, costo =
  latenza/fps nel solo fallback software già lento.
