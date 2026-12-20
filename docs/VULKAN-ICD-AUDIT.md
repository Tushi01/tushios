# Audit statico Vulkan ICD (2026-12-20, per ISO8)

Audit solo statico (repo + DB pacchetti `.build-env` + pkglist
rebuild-7): niente VM, niente build. Contesto: crash-loop
`kwin_wayland` ISO7 su QEMU TCG, virtio-vga senza virgl, thread in
fault `llvmpipe-0/1`; forense e ipotesi in
`docs/test-evidence/FORENSIC-KWIN.md`. L'ipotesi H3 dice che il
probing Vulkan fallito a ogni start kwin (`vdrm_device_connect
failed`, `radv/amdgpu: failed to initialize device`, `querying
vulkan devices failed: ErrorInitializationFailed`, 2× per start,
5–38 s prima del crash) potrebbe sporcare Mesa prima del fallback
OpenGL/llvmpipe. Qui si inventaria lo stato ICD e si valutano le
opzioni prodotto; la discriminazione H3 resta al test in VM già in
coda alla bisezione (`VK_DRIVER_FILES=/dev/null`, test 5 della
forense).

## Inventario (ISO7, pkglist rebuild-7)

Espliciti in `iso/packages.x86_64` (blocco Grafica):

| Pacchetto | Versione | Compressi | Installati | Ruolo |
|---|---|---|---|---|
| `mesa` | 1:26.3.2-1 | 14,1 MB | 54,6 MiB | OpenGL/EGL gallium (llvmpipe incluso), VA-API |
| `vulkan-intel` | 1:26.3.2-1 | 5,4 MB | 43,7 MiB | ICD anv (Intel) |
| `vulkan-radeon` | 1:26.3.2-1 | 3,6 MB | 17,6 MiB | ICD radv (AMD) |

Trascinati come dipendenze (non espliciti, presenti in ISO7):

| Pacchetto | Versione | Compressi | Chi lo tira |
|---|---|---|---|
| `vulkan-icd-loader` | 1.4.370.0-1 | 0,18 MB | **kwin** (dipendenza dura), ffmpeg, libplacebo, gst-plugins-bad-libs, gtk4, mpv (via ffmpeg) |
| `vulkan-mesa-implicit-layers` | 1:26.3.2-1 | 0,04 MB | vulkan-intel/radeon |
| `vulkan-tools` | 1.4.370.0-1 | 0,49 MB | kinfocenter (`vulkaninfo` in Info Center) |

Assenti: `vulkan-swrast` (lavapipe, ICD CPU), `vulkan-virtio`
(Venus), `vulkan-nouveau` (NVK), `vulkan-mesa-layers` (optdepend,
correttamente fuori), driver NVIDIA proprietari (spec: offerti
post-install, `nvidia-open-lts`).

Env/config Vulkan nel repo: **nessuna**. `grep -ri 'vulkan|VK_'` su
`iso/airootfs` e `packages/` è vuoto: niente `VK_DRIVER_FILES`,
`VK_ICD_FILENAMES`, niente drop-in systemd user per kwin (esistono
drop-in per ksplash/plasmashell/powerdevil, nessuno per
`plasma-kwin_wayland.service`), niente generatori di environment.
L'unica menzione in docs è `docs/PACKAGES.md` (blocco Grafica).

Chi fa probing e perché: kwin dipende duramente da
`vulkan-icd-loader`, quindi l'enumerazione device Vulkan allo start
è comportamento upstream (backend Vulkan/compositing e query
capacità), non una nostra config; non è disattivabile da kwinrc.
Anche ffmpeg/libplacebo e gtk4 caricano il loader, ma il probing
registrato nei log ISO7 è quello di kwin a ogni restart. Qt6-base
non dipende dal loader: greeter/ksplash in software rendering non
toccano Vulkan.

Stato risultante per ambiente:

- **Hardware reale AMD/Intel**: ICD radv/anv funzionanti, Vulkan
  completo (giochi DXVK/Proton, mpv/libplacebo, emulatori, WebGPU).
- **Hardware reale NVIDIA**: niente ICD finché l'utente non
  installa `nvidia-open-lts` post-install (scelta di spec); nel
  frattempo zero device Vulkan, come in VM.
- **VM senza virgl/Venus** (il nostro QEMU TCG virtio-vga,
  VirtualBox, VMware senza 3D, Hyper-V): radv/anv probano il device
  virtio/bochs, falliscono con log rumorosi, **nessun device Vulkan
  esiste**. Ogni app che richiede Vulkan fallisce invece di
  ripiegare; kwin logga l'errore a ogni start/restart.
- **VM con virgl/Venus**: OpenGL accelerato via virgl; Vulkan
  Venus richiederebbe `vulkan-virtio`, assente.

Nota H3: gli stessi ICD erano in ISO5/ISO6 (pkglist rebuild-5/6
identiche sul blocco Vulkan), quindi il probing fallito avveniva
presumibilmente anche nelle sessioni PASS; il fault è in un worker
llvmpipe OpenGL, non in radv; il probing fallisce pulito con errore
gestito. H3 resta debole ma economica da escludere in VM.

## Opzioni per ISO8

### a) Aggiungere `vulkan-swrast` (lavapipe) — APPLICATA

- Costo: 2,4 MB compressi, 13 MiB installati (extra,
  1:26.3.2-1, DB `.build-env`); dipendenze già in ISO
  (llvm-libs, spirv-tools, loader, implicit-layers). Impatto ISO
  stimato +2–3 MB su ~3 GB: trascurabile. Reversibile con una riga.
- Effetto probing: **non rimuove** il probing radv/anv. Il loader
  enumera tutti gli ICD in `/usr/share/vulkan/icd.d/`; in VM radv
  continuerà a loggare `vdrm_device_connect failed`. Cambia l'esito
  finale: da "nessun device / ErrorInitializationFailed" a un
  device CPU valido (llvmpipe). Se il meccanismo H3 fosse "il
  probing radv sporca Mesa", swrast non lo corregge; se fosse "il
  percorso d'errore/fallback in kwin è fragile", potrebbe. Non è
  vendibile come fix del crash-loop.
- Valore prodotto indipendente dal bug: è lo stato di default di
  Fedora/Ubuntu (`mesa-vulkan-drivers` include lavapipe; Arch lo
  splitta e va chiesto esplicito). In VM senza GPU e su NVIDIA
  pre-driver le app Vulkan ripiegano su CPU invece di fallire,
  `vulkaninfo`/Info Center funzionano, kwin trova un device.
  Target TushiOS = switcher Windows che proveranno la distro in VM:
  è esattamente l'ambiente oggi senza Vulkan.
- Rischi: (1) un'app che sceglie il device senza preferire la GPU
  potrebbe usare lavapipe ed essere lenta invece di fallire/ripiegare
  su GL — in pratica i picker seri deprioritizzano i device CPU;
  (2) kwin con un device Vulkan presente potrebbe prendere un
  percorso diverso (da verificare in VM: compositing deve restare
  OpenGL di default, non Vulkan su lavapipe sotto TCG); (3) lavapipe
  usa lo stesso JIT llvmpipe/LLVM del percorso che crasha: più
  superficie, non meno, se qualche componente lo attiva davvero.
- Richiede prefetch host-side prima del rebuild ISO8: il pacchetto
  non è nella cache `.build-env` (verificato), come già successo
  per kup/skanpage.

### b) Rimuovere `vulkan-radeon`/`vulkan-intel` — RESPINTA

Risparmio 61 MiB installati / ~9 MB compressi e log VM puliti, ma
su hardware reale AMD/Intel sparisce Vulkan: niente DXVK/Proton,
niente mpv Vulkan, emulatori e app WebGPU degradate. La v1 esclude
il gaming anti-cheat, non Vulkan in generale; per un prodotto
"Windows 11 switcher" togliere Vulkan alla GPU reale per pulire i
log di una VM è sproporzionato. Variante "rimuovi solo in live,
reinstalla all'installazione" non è praticabile con Calamares
unpackfs (copia la live) senza logica post-install per-vendor
fragile e offline-hostile. Respinta senza condizioni.

### c) Env condizionale `VK_DRIVER_FILES` solo senza GPU reale — IN ATTESA DI PROVA

Meccanismo pulito esiste: un **systemd user environment generator**
(`/usr/lib/systemd/user-environment-generators/`, eseguito allo
start del user manager, prima di kwin) che ispeziona solo sysfs
(`/sys/class/drm/card*/device/vendor` e driver): se gli unici
device sono virtio (`0x1af4`), bochs (`0x1234`), VMware/Hyper-V/
simpledrm e nessuna GPU reale (AMD `0x1002`, Intel `0x8086`,
NVIDIA `0x10de`), emette `VK_DRIVER_FILES=/dev/null` per l'intera
sessione. Vantaggi: niente probing radv/anv in VM (log puliti,
H3 neutralizzata se vera), hardware reale intatto, niente wrapper
di sessione. Costi/rischi: nuovo componente nostro da mantenere e
testare (generatori lenti o che falliscono ritardano/rompono il
login: deve essere banale, sysfs-only, exit 0 sempre); copre solo
il login (eGPU a caldo no); disattiva anche lavapipe in VM, quindi
va deciso insieme ad (a) — o `/dev/null` (niente Vulkan in VM) o
puntare al solo JSON lavapipe (Vulkan CPU senza probing radv/anv:
`VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.x86_64.json`, da
verificare il nome file reale nel pacchetto). Alternative peggiori:
drop-in `plasma-kwin_wayland.service` con wrapper (solo kwin, race
con `set-environment`), `/etc/profile.d` (non letto in modo
affidabile dalla sessione systemd user).

Verdetto: implementare **solo se** il test 5 della bisezione
(`VK_DRIVER_FILES=/dev/null` su kwin) mostra che spegnere il
probing ferma o riduce il loop. Se H3 cade, il generatore è
complessità per silenziare due righe di log: non farlo.

### d) Non fare nulla lato Vulkan — PARZIALMENTE ADOTTATA

Per il crash-loop: sì, nessuna mossa Vulkan è giustificata come fix
prima della bisezione (H1/H2 restano le ipotesi forti: worker
llvmpipe nel compositing GL, blur/effetti). L'aggiunta (a) non è un
fix H3 ma una correzione di completezza prodotto a basso rischio;
(b) e (c) restano fuori finché la VM non parla.

Nota `vulkan-virtio` (Venus, 0,54 MB compressi / 1 MiB installato):
abiliterebbe Vulkan accelerato in VM con virglrenderer Venus
(QEMU `virtio-gpu-gl`, crosvm). Non applicata ora: il suo probing
tocca proprio il percorso vdrm sotto sospetto H3 e aggiungere due
ICD insieme confonde l'attribuzione in ISO8. Candidata ISO9 o
post-H3, è economica e mainstream (Fedora la include).

## Modifiche applicate

- `iso/packages.x86_64`: aggiunto `vulkan-swrast` nel blocco
  Grafica, con commento che dichiara esplicitamente che non è un
  fix per il crash-loop e che serve prefetch prima di ISO8.
- `docs/PACKAGES.md`: blocco Grafica aggiornato di conseguenza.
- Questo file.

Nessuna modifica a env, airootfs, skel o drop-in systemd.

## Da verificare in VM (non fatto qui)

1. Bisezione in corso, test 5: `VK_DRIVER_FILES=/dev/null` su kwin
   — se il loop resta, H3 esclusa e opzione (c) archiviata.
2. Con ISO8 (swrast presente), login su virtio-vga senza virgl:
   kwin trova il device lavapipe, compositing resta OpenGL
   (controllare log/renderer, niente Vulkan compositing su CPU),
   tempo-al-primo-crash confrontabile con ISO7 (se peggiora o kwin
   cambia percorso, swrast si rivaluta: è una riga).
3. `vulkaninfo --summary` in VM: device llvmpipe presente; su
   hardware reale AMD/Intel (quando disponibile): GPU elencata
   prima del device CPU.
4. Nome file ICD lavapipe reale (`ls /usr/share/vulkan/icd.d/`),
   necessario solo se si implementa l'opzione (c) nella variante
   "solo lavapipe in VM".
5. Prefetch `vulkan-swrast` nella cache `.build-env` prima del
   rebuild ISO8, poi pkglist rebuild-8 con la riga presente.
