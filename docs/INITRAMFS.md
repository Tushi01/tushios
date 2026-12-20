# Initramfs da 222 MB: analisi e opzioni (I3, 2026-12-19)

Domanda da `docs/PERF-4GB.md` §9: l'initramfs è la seconda voce più
grande dell'ISO (222 MB su 2,6 GB). Qui: perché pesa così, cosa si può
tagliare senza rompere boot live/installato, cosa è stato applicato e
cosa resta **gated su un test boot dedicato** (in questo workstream
niente QEMU/build: le misure sono sull'immagine già buildata).

Config coinvolte:

- live: `iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf`
  (`HOOKS=(base udev microcode modconf kms keyboard keymap consolefont
  memdisk archiso archiso_loop_mnt block filesystems)`, niente
  `autodetect`, niente `fsck` per B-04)
- preset: `iso/airootfs/etc/mkinitcpio.d/linux-lts.preset` (solo
  `default`, niente `fallback`)
- installato: `postinstall.sh` passo 1c **riscrive** il drop-in con
  hook da disco (`... block filesystems fsck`, niente `archiso*`) e
  lancia `mkinitcpio -P`. Qualunque tweak nel drop-in live **non**
  arriva all'installato se postinstall non lo ripete; il preset invece
  è condiviso e sopravvive all'installazione.

## 1. Misura: dove stanno i 222 MB

Immagine analizzata: `initramfs-linux-lts.img` della build 2026-12-19
(kernel linux-lts 6.18.68-2), 221.570.696 byte = **211,3 MiB**
("222 MB" decimali). Parsing diretto dei due segmenti cpio:

| Segmento | Dimensione | Contenuto |
|---|---|---|
| Early cpio **non compresso** | 197,4 MiB (93%) | microcode + tutti i file già compressi (`.ko.zst`, firmware `.zst`) |
| Segmento principale zstd | 13,9 MiB (7%) | 41,2 MiB grezzi: busybox, udev, librerie, hook, hwdb (13,6 MiB) |

Questo è il punto chiave: mkinitcpio sposta nell'early cpio
**non compresso** ogni file già compresso, per evitare la doppia
compressione (`usr/bin/mkinitcpio`: "move all compressed files to the
early cpio to avoid double compression"; l'early cpio deve restare
non compresso perché il kernel vi cerca il microcode prima di
decomprimere alcunché). Quindi `COMPRESSION="zstd"` e il suo livello
agiscono solo sul 7% dell'immagine: **non è un problema di
compressione**, è un problema di *contenuto*.

Contenuto dell'early cpio (payload 197,0 MiB):

| Voce | MiB | Note |
|---|---|---|
| Firmware `nvidia/` (GSP nouveau) | **105,5** | metà dell'intera immagine; 4 blob GSP da 12–49 MiB (ga102/tu102 × driver 535/570) |
| Firmware `amdgpu/` | 26,1 | tutte le generazioni AMD |
| Microcode Intel+AMD | 18,6 | Intel 18,3 (tutti i modelli concatenati), AMD 0,3; non comprimibile per costruzione |
| Moduli `.ko.zst` (1036) | 37,6 | di cui `drivers/gpu` 11,3; il resto storage/fs/hid/net da `block`+`filesystems`+`archiso` senza autodetect |
| Firmware `i915`+`xe`+`radeon` | 8,0 | |
| Altro firmware (cxgb4 ecc.) | ~1,3 | |

Chi tira dentro il firmware GPU è l'hook **`kms`**: aggiunge tutti i
moduli AGP/DRM (`add_checked_modules '/drivers/char/agp/'
'/drivers/gpu/drm/'`) e mkinitcpio allega a ogni modulo il firmware
dichiarato. Senza `autodetect` (obbligatorio in live: deve partire su
hardware arbitrario, non su quello di build) significa *tutte* le GPU
di *tutte* le generazioni, firmware incluso: ~139,6 MiB di firmware
GPU + 11,3 MiB di moduli GPU ≈ **151 MiB, il 71% dell'immagine, sono
attribuibili a `kms`**. È lo stesso schema del profilo releng Arch,
che infatti ha un initramfs altrettanto pesante: non è un errore
nostro, è il prezzo dell'early KMS universale.

## 2. Costo reale sui PC lenti (target 4 GB)

Stime, non misure su hardware (da confermare nel test T-PERF):

- **Lettura dal supporto**: 222 MB da chiavetta USB2 (~25–35 MB/s
  reali) ≈ 6–9 s solo per caricare kernel+initramfs; da USB3/SATA è
  trascurabile. È questo il costo vero della dimensione, non la
  decompressione.
- **Decompressione**: riguarda solo i 41,2 MiB grezzi del segmento
  principale. zstd decomprime a centinaia di MB/s anche su CPU deboli:
  <0,2 s. Il livello di compressione non cambia praticamente la
  velocità di decompressione (misurato su host: 0,11 s a livello 3,
  0,13–0,22 s a livello 19). Moduli/firmware `.zst` si decomprimono
  solo se caricati davvero (la GPU presente, non tutte).
- **RAM**: l'initramfs vive in tmpfs fino allo switch_root:
  ~197 MiB di early payload (già compresso) + ~41 MiB di segmento
  principale ≈ 238 MiB occupati a inizio boot, poi liberati. Su 4 GB
  è tollerabile ma non gratis; è anche il motivo per cui
  `MODULES_DECOMPRESS` è da scartare (sotto).

## 3. Opzioni valutate

| Opzione | Guadagno stimato | Rischio | Verdetto |
|---|---|---|---|
| zstd livello 9 (`COMPRESSION_OPTIONS`) | ~1 MiB misurato (segmento principale 14,54→13,58 MiB ricomprimendo il cpio reale) | Nullo: stesso formato, decompressione invariata | **Applicato** (live) |
| zstd 19 / `--long --ultra -22` | ~2,3 MiB totali | Build +26 s su host (di più su PC lenti a ogni rigenerazione installata), finestra `--long` = RAM di decompressione | Scartato: guadagno irrisorio |
| xz/lz4 invece di zstd | xz: pochi MiB sul solo segmento principale; lz4: più grande | xz decomprime molto più lento single-thread | Scartato |
| `MODULES_DECOMPRESS="yes"` + zstd alto | Ignoto (firmware GSP ricompresso non misurato; probabile poco: è già zstd) | Tutti moduli/firmware **grezzi in RAM** a inizio boot su PC da 4 GB; lo stesso `mkinitcpio.conf` avverte del costo RAM | Scartato |
| Togliere hook `kms` | **~151 MiB** → immagine ~60 MiB | Niente early KMS: console su efifb/simpledrm (UEFI) o vgacon (BIOS) fino a switch_root, poi udev carica il driver GPU dalla root vera (firmware presente lì). Possibili regressioni: schermi/GPU che senza modesetting precoce restano neri o a bassa risoluzione, flicker al passaggio, Plymouth futuro impossibile senza kms | **Gated**: serve test boot dedicato (sotto), non applicato alla cieca |
| Escludere solo firmware `nvidia/` dall'initramfs (hook custom) | ~105 MiB → ~106 MiB | nouveau in initramfs senza GSP fallisce il probe su Turing+; da verificare che dopo switch_root riprovi con firmware da root. Richiede hook install custom fuori dai file di questo workstream | Gated, da valutare se `kms` resta |
| `linux-firmware` meta → split senza `-nvidia` (packages.x86_64) | ~105 MiB in initramfs + peso squashfs | nouveau senza GSP **anche da installato**: GPU NVIDIA Turing+ senza accelerazione. Decisione di prodotto, già in PERF-4GB §9 | Fuori scope qui, al proprietario pacchetti |
| `autodetect` in live | Enorme | L'immagine conterrebbe solo l'hardware della macchina di build: live non parte altrove | **Vietato** |
| `autodetect` su installato (postinstall) | Immagine su misura: solo GPU/storage/microcode del PC (microcode: singolo file invece di 18,6 MiB). Stima decine di MiB | Se l'utente cambia disco/GPU/PC, l'immagine può non partire: serve preset `fallback` generico in coppia (il preset è condiviso: aggiungerlo ora genererebbe un secondo initramfs da 211 MiB anche in build ISO) | Raccomandato come modifica coordinata preset+postinstall, con test installazione |
| Microcode solo Intel o solo AMD in live | 18,3 MiB (via Intel) | La live deve partire su entrambi; i bootloader non passano ucode separati (mkarchiso non li copia nell'ISO) | Scartato in live; risolto da autodetect su installato |
| Togliere `memdisk`/`consolefont`/`keymap` | KB | Regressioni console/memtest | Scartato: irrilevante |
| Preset `fallback` ora | −211 MiB (costo) | Duplica l'immagine in ISO senza autodetect a giustificarlo | Scartato; commento nel preset |

## 4. Applicato in questo workstream (I3)

Solo tweak sicuri e documentati, nei tre file assegnati:

1. `tushios.conf`: `COMPRESSION_OPTIONS=('-9')` con commento su
   perché il guadagno è piccolo e perché l'installato non lo eredita
   (postinstall riscrive il drop-in senza l'opzione: rigenerazione più
   veloce sui PC lenti, scelta voluta; allinearlo è una riga in
   postinstall se si vuole). Corretto anche un commento stantio: i
   bootloader **non** passano gli ucode come initrd separati.
2. `linux-lts.preset`: nessuna modifica funzionale; commento sul
   perché niente `fallback` finché non c'è autodetect su installato.
3. Questo documento.

Verifica fatta: `bash -n` + source di entrambi i file (HOOKS/COMPRESSION/
PRESETS letti correttamente). Nessuna build/QEMU in questo workstream:
la prossima build deve confermare segmento principale ~13,6 MiB e
totale ~210 MiB.

## 5. Test gate per le opzioni grosse (prossimo workstream boot)

Prima di togliere `kms` o escludere il firmware NVIDIA, test dedicato
su ISO buildata con la variante, matrice minima:

- UEFI e BIOS legacy, in VM e se possibile su hardware reale
  Intel / AMD / NVIDIA (Turing+ per il caso GSP);
- console visibile durante tutto il boot live (niente nero lungo
  oltre l'attuale B-04), risoluzione console accettabile;
- arrivo a SDDM/Plasma Wayland con accelerazione (driver caricato
  dopo switch_root, `lsmod`/renderer verificati), anche con
  `nomodeset` di fallback ancora funzionante;
- installazione completa e primo boot da disco (postinstall rigenera
  senza `archiso*`: la variante non deve cambiare quel percorso);
- tempi boot da USB2 o supporto lento, prima/dopo.

Se il test passa, togliere `kms` è la singola modifica che porta
l'initramfs da 211 a ~60 MiB e taglia ~5 s di lettura da USB2: vale
più di ogni limatura di compressione. Finché non passa, 222 MB è il
prezzo noto e documentato dell'early KMS universale, in linea con
releng.
