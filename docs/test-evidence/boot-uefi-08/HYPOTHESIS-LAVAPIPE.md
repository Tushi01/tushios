# H-B: lavapipe/Vulkan come nuovo innesco crash kwin ISO8 (statico, 2026-12-20)

Analisi statica, niente QEMU/build. Evidenze: `boot-uefi-08/`
(NOTES/diag-live/checks-live), bisezione
`install-hostside-07/bisect-kwin/`, audit `docs/VULKAN-ICD-AUDIT.md`,
binari rootfs ISO8 in `.build-env/.../airootfs` (strings/readelf).

## Verdetto: probabilità ALTA (~70%), non ancora prova

Lavapipe è il principale sospetto e va testato per primo (A/B sotto,
~10 min), ma le evidenze attuali **non** provano l'innesco Vulkan:
niente stack kwin ISO8 (coredump kwin assenti), niente
`/proc/<kwin>/maps` che mostri `libvulkan_lvp.so` caricata in kwin.
Quindi **non** raccomando la rimozione immediata di `vulkan-swrast`
per ISO9 prima dell'A/B: se l'A/B conferma, il fix migliore tiene
lavapipe per le app e lo nasconde solo a kwin (sotto). La rimozione
resta il fallback sicuro se ISO9 deve partire prima dell'esito A/B
(ritorno esatto allo stato bisezione PASS, al costo del fallback
Vulkan CPU per le app).

## Prove a favore

1. **Il probing Vulkan di kwin cambia esito ISO7→ISO8.** ISO7 T0:
   a ogni start kwin, 2× `vdrm_device_connect failed` /
   `radv/amdgpu: failed to initialize device` seguiti da
   `querying vulkan devices failed: "ErrorInitializationFailed"`
   (4 occorrenze in `t0-journal-environ.txt`). ISO8: stessi errori
   radv/vdrm 2× per start, ma **zero** `querying vulkan devices
   failed` in tutto `diag-live.txt` (7 start kwin): con
   `lvp_icd.json` presente il loader trova un device valido
   (llvmpipe CPU, `vulkaninfo` rc=0 in diag) e il percorso Vulkan
   di kwin non fallisce più in probing. È l'unica differenza
   funzionale nel percorso grafico di kwin tra bisezione PASS e
   live ISO8 FAIL.
2. **KWin 6.8.4 non compone in Vulkan, ma lo usa davvero.**
   Strings `libkwin.so.6.8.4` (rootfs ISO8): unico renderer
   `ItemRendererOpenGL` (nessun `ItemRendererVulkan`), ma esistono
   `VulkanDevice`, `VulkanMultiGpuCopy`, `VulkanRenderTimeQuery`,
   `RenderDevice::createVulkanDevice`, `importDmabuf`,
   env `KWIN_DISABLE_VULKAN`, `KWIN_ALLOW_VULKAN_MGPU_COPIES`.
   Quindi niente compositing Vulkan (kwinrc `Backend=OpenGL`
   resta), ma con un device Vulkan valido kwin può creare un
   `VulkanDevice` su lavapipe e usarlo per copie/dmabuf/sync:
   superficie nuova rispetto a ISO7, dove il probing falliva e
   quel percorso restava spento. (Se kwin scarti il device CPU
   perché non matcha il DRM virtio — stringhe `Found/No Vulkan
   device %s for %s`, nessuna delle due nel journal ISO8,
   verosimilmente debug disattivato — resta comunque
   l'istanziazione lavapipe da enumerazione in-process.)
3. **Meccanismo coerente col thread `llvmpipe-0`.**
   `LP_NUM_THREADS` è letto dal driver llvmpipe gallium: stringa
   presente sia in `libgallium-26.3.2-arch1.2.so` (GL) sia in
   `libvulkan_lvp.so` (lavapipe, che linka gallium staticamente:
   nessun NEEDED `libgallium`), entrambe con thread
   `llvmpipe-%u`. `LP_NUM_THREADS=1` limita i worker **per
   istanza/contesto**, non il numero di istanze: ISO7 = 1 istanza
   (GL) serializzata → PASS 3/3 ≥10 min. ISO8 = istanza GL +
   istanza lavapipe nello stesso processo kwin → due worker
   `llvmpipe-0` concorrenti, JIT LLVM condivisa: si riapre la
   concorrenza che LP=1 aveva chiuso. Il nome `llvmpipe-0` (non
   `-1` come T0) conferma che LP=1 è applicato (verificato anche
   in environ/systemd user): non è un env mancante, è un percorso
   in più.
4. **Timing**: primo crash ISO8 ~37 s dopo start kwin
   (14:38:40→14:39:17), poi ciclo ~8–10 s a ogni restart;
   bisezione con LP=1: stesso pid ≥600 s ×3. Delta netto a parità
   di QEMU virtio/TCG/smp2/3072 MiB.

## Contro / confondenti (perché 70% e non 95%)

- **Live vs installato**: la bisezione PASS era su installato
  host-side, ISO8 FAIL è live (squashfs, autologin, autostart
  welcome/installer). Un innesco solo-live non è escluso.
- Bump pkgrel mesa 26.3.2-1→-2, kwin 6.8.4-2→-3: stesso upstream,
  rebuild Arch; rischio basso ma non zero.
- Skel kwin ISO8 (BlurStrength 4): blur era già on nei PASS
  T6/T7 e T3 (effetti off) crashava senza LP; leva debole.
- Nessuno stack/maps ISO8: il fault potrebbe ancora essere il
  solo percorso GL con LP=1 insufficiente in live.

## Env: cosa fa cosa

| Env | Effetto | Giudizio |
|---|---|---|
| `KWIN_DISABLE_VULKAN=1` | Spegne tutto il Vulkan **di kwin** (probing, VulkanDevice, mgpu copies); app intatte, lavapipe resta. Stringa verificata in libkwin 6.8.4 | **Fix candidato** |
| `VK_DRIVER_FILES=/dev/null` (solo kwin) | Loader senza ICD: niente probing radv né lavapipe per kwin | Discriminatore A/B secondario; più grezzo, possibili warning loader |
| `VK_DRIVER_FILES=intel+radeon` (escludi lvp) | Kwin vede solo GPU reali | Fragile: hardcode nomi ICD, rompe NVIDIA proprietario/futuri ICD. No |
| `MESA_VK_DEVICE_SELECT` | Sceglie il device, non disabilita enumerazione/istanziazione | Inutile qui |
| `VK_ICD_FILENAMES` | Deprecato a favore di `VK_DRIVER_FILES` | No |
| `KWIN_COMPOSE=Q` / kwinrc Backend | Già T2 FAIL (OutputLayer init); nessun modo Vulkan da spegnere, Backend=OpenGL già in skel | No |

## A/B esatto per agente VM (una variabile, live ISO8 attuale)

Controllo già fatto: crash-loop 2/2 con LP=1. Ora, da tty3/greeter
come utente `tushios`, **solo** questa variabile:

```sh
mkdir -p ~/.config/systemd/user/plasma-kwin_wayland.service.d
printf '[Service]\nEnvironment=KWIN_DISABLE_VULKAN=1\n' \
  > ~/.config/systemd/user/plasma-kwin_wayland.service.d/10-ab.conf
systemctl --user daemon-reload
```

Poi login GUI (autologin o manuale) e verifica:

1. `tr '\0' '\n' < /proc/$(pgrep -x kwin_wayland)/environ | grep -E 'KWIN_DISABLE_VULKAN|LP_NUM_THREADS'`
   → entrambe presenti.
2. Journal: **assenti** righe `vdrm_device_connect`/`radv` allo
   start kwin (prova che il probing è spento).
3. Criterio PASS: desktop stabile **≥10 min**, kwin stesso pid,
   plasmashell vivo, nessuno restart/coredump nuovo, screenshot.
4. Bonus prova (se si riesce a intercettare un kwin del controllo
   o in un restart): `grep -E 'libvulkan|lvp|gallium' /proc/$K/maps`
   — `libvulkan_lvp.so` presente nel controllo e assente con
   `KWIN_DISABLE_VULKAN=1` chiuderebbe la prova.

Esiti:

- **PASS** → H-B confermata (innesco = Vulkan/lavapipe in kwin).
  Applicare fix candidato sotto, tenere `vulkan-swrast`.
- **FAIL** (crash-loop invariato) → H-B quasi morta: non toccare
  `vulkan-swrast`, inseguire live-vs-installato / bump pkgrel.
  Solo se esito ambiguo, variante C: sostituire nel drop-in
  `VK_DRIVER_FILES=/dev/null` a `KWIN_DISABLE_VULKAN=1` (se C
  passa e B no, il problema è probing/loader, non l'uso Vulkan).

## Fix candidato pronto (se A/B PASS; NON applicato ora)

Nuovo file
`iso/airootfs/etc/systemd/user/plasma-kwin_wayland.service.d/10-tushios-disable-vulkan.conf`
(stesso pattern dei drop-in ksplash/plasmashell esistenti):

```ini
# TushiOS: kwin senza Vulkan (H-B, boot-uefi-08).
# Con vulkan-swrast/lavapipe presente kwin trova un device Vulkan
# CPU e lo istanzia in-process: seconda istanza llvmpipe accanto
# a quella OpenGL, crash-loop SIGSEGV su virtio/TCG nonostante
# LP_NUM_THREADS=1 (che serializza per istanza, non tra istanze).
# KWIN_DISABLE_VULKAN spegne solo il Vulkan di kwin (probing +
# copie multi-GPU, che ripiegano su OpenGL); le app mantengono
# Vulkan/lavapipe. Su singola GPU (target 4 GB) nessun costo.
[Service]
Environment=KWIN_DISABLE_VULKAN=1
```

Alternative prodotto valutate: rimuovere `vulkan-swrast` da
`iso/packages.x86_64` (pro: ritorno stato bisezione, una riga;
contro: app Vulkan senza fallback CPU in VM/NVIDIA pre-driver,
regresso vs Fedora/Ubuntu) — solo fallback se A/B non arriva in
tempo per ISO9. Nascondere l'ICD via `VK_DRIVER_FILES` globale:
no, colpirebbe anche le app. Drop-in kwin è il taglio minimo:
lavapipe per le app, kwin cieco al Vulkan come in ISO7.
