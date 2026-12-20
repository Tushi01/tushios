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

## 6. Aggiornamento 2026-12-20 notte: ISO attuale e bug ASUS X541U

Workstream H: **solo misura e valutazione**, nessuna modifica al
profilo ISO. Contesto: sul primo hardware reale (ASUS X541U, ISO10)
~25 s di schermo blu prima di Plymouth, ~70 s di Plymouth, poi nero
(`docs/HARDWARE-ASUS-X541U.md`). Qui si misura quanto dell'attesa
iniziale può essere lettura dell'initramfs e cosa si potrebbe tagliare.
**Nessuna di queste opzioni spiega o cura i 70 s di Plymouth né il
nero**: agiscono solo sui byte che GRUB/firmware leggono prima che il
kernel parta (la fase blu). Il nero resta alle ipotesi H1–H4 di quel
documento; togliere `kms` cambierebbe anche il probe precoce di
nouveau, ma come diagnostica è già coperta, a costo zero, dalla voce
"Senza NVIDIA" (`module_blacklist=nouveau`, che però **non** riduce
l'initramfs: il blu resterebbe identico, ed è proprio questo a
renderla un buon discriminante).

Strumento: `scripts/measure-initramfs.py` (stdlib Python, parser
ISO9660+Rock Ridge e cpio newc scritti ad hoc perché su questa
macchina non ci sono `7z`/`xorriso`/`isoinfo`/`bsdtar`/`lsinitcpio`:
verificato con `command -v`, presenti solo `zstd`/`xz`/`gzip`/
`python3`). Riproducibile:

```sh
python3 scripts/measure-initramfs.py                 # out/*.iso più recente
python3 scripts/measure-initramfs.py --json
python3 scripts/measure-initramfs.py --recompress-main
python3 scripts/measure-initramfs.py --whatif-early  # lento, minuti
```

### 6.1 Numeri misurati sull'ISO attuale

ISO `out/tushios-2026.12.20-x86_64.iso`, 3.795.337.216 byte
(sha256 in `out/SHA256SUMS`: `0eb3722c…`). Dentro:
`/arch/boot/x86_64/initramfs-linux-lts.img` e `vmlinuz-linux-lts`
(kernel 6.18.68-2-lts dai path dei moduli).

| Voce | Byte | MiB |
|---|---|---|
| Initramfs totale | 222.986.931 | 212,66 |
| — early cpio non compresso (2.498 voci) | 207.032.320 | 197,44 (92,8%) |
| — segmento principale zstd (1.430 voci) | 15.954.611 | 15,22 |
| — segmento principale grezzo | 52.971.520 | 50,52 |
| Kernel | 16.548.352 | 15,78 |
| **Kernel + initramfs da leggere al boot** | **239.535.283** | **228,44 (239,5 MB)** |
| airootfs.sfs (per contesto, letto dopo) | 3.511.050.240 | 3.348,4 |

Rispetto alla misura del 2026-12-19 (§1: 221.570.696 byte) l'immagine
è cresciuta di 1.416.235 byte: il segmento principale grezzo è
passato da 41,2 a 50,52 MiB (hook `plymouth` aggiunto dopo `udev`,
più librerie: `libsystemd-shared` 6,05 MiB, `libcrypto` 5,74 MiB,
X11 4,28 MiB, font 1,74 MiB grezzi; Plymouth in sé è 523.819 byte).
La struttura non cambia: **il 92,8% è early cpio non compresso**,
perché moduli/firmware sono già `.zst` e il microcode deve stare lì.

Composizione payload (file regolari, entrambi i segmenti):

| Voce | Byte | MiB | File |
|---|---|---|---|
| Firmware `nvidia/` | 110.645.681 | 105,53 | 256 |
| Altro (busybox/udev/lib/hook) | 37.409.627 | 35,68 | 589 |
| Moduli non GPU (storage/fs/net/hid) | 27.547.713 | 26,27 | 967 |
| Firmware `amdgpu/` | 27.328.152 | 26,06 | 540 |
| Microcode Intel | 19.216.384 | 18,33 | 1 |
| hwdb (`usr/lib/udev/hwdb.bin`, grezzo) | 14.800.587 | 14,11 | 1 |
| **Moduli GPU da hook `kms`** | **11.862.579** | **11,31** | **69** |
| Firmware `i915/` + `radeon/` + `xe/` | 8.445.825 | 8,05 | 229 |
| Plymouth | 523.819 | 0,50 | 18 |
| Microcode AMD | 304.866 | 0,29 | 1 |
| Altro firmware (cxgb4/3, advansys…) | 1.255.021 | 1,20 | 14 |

Attribuibile a `kms` (moduli GPU + firmware GPU
nvidia/amdgpu/i915/radeon/xe): **158.282.237 byte = 150,95 MiB, il
71,0% dell'immagine**. Dentro il firmware NVIDIA, 4 soli blob GSP
sono 105.251.014 byte (100,38 MiB, il 95,1% di `nvidia/` e il 47,2%
dell'intero initramfs), in due versioni per chip:

| Blob | Byte |
|---|---|
| `nvidia/ga102/gsp/gsp-570.144.bin.zst` | 51.762.663 |
| `nvidia/ga102/gsp/gsp-535.113.01.bin.zst` | 26.285.961 |
| `nvidia/tu102/gsp/gsp-570.144.bin.zst` | 14.017.460 |
| `nvidia/tu102/gsp/gsp-535.113.01.bin.zst` | 13.184.930 |

(gli altri chip ad10x/ga10x/gb*/gh100/gb202… hanno solo symlink a
questi due, più booter/bootloader da decine di KB). Moduli GPU per
famiglia: amdgpu 4.976.199, i915 2.060.051, xe 1.509.409, nouveau
1.237.389, radeon 782.146 byte; tutto il resto (vmwgfx, tiny, gma500,
virtio, qxl, ast, mgag200, vboxvideo, hyperv, udl, bridge, panel,
agp…) somma 952.194 byte: **gli "esotici" sono 0,91 MiB, non vale
una lista MODULES mirata** (e virtio/qxl/vbox servono in VM).

Per l'X541U (i915 Skylake + eventuale 920MX gm108) il rilevante
nell'initramfs è: `i915.ko.zst` 1.841.941 + `nouveau.ko.zst`
1.215.096 + firmware `i915/skl_*` 144.478 byte = **3.201.515 byte
(3,05 MiB)**. Da notare: **non c'è nessun firmware `nvidia/gm108/`**
nell'immagine; nouveau per Maxwell fa modesetting senza quei blob
(servono per l'accelerazione/gr), quindi l'esclusione del firmware
NVIDIA non toglierebbe nulla a questa macchina in fase early.
RAM a inizio boot: ~197,44 MiB early + 50,52 MiB segmento principale
grezzo ≈ 248 MiB in tmpfs fino allo switch_root.

### 6.2 Tempi di lettura: cosa dicono i 25 s blu

Aritmetica su throughput ipotetici (non misure su hardware), per i
239.535.283 byte di kernel+initramfs:

| Throughput | Tempo |
|---|---|
| 10 MB/s | 23,95 s |
| 20 MB/s | 11,98 s |
| 30 MB/s | 7,98 s |
| 40 MB/s | 5,99 s |
| 60 MB/s (tetto teorico USB2, 480 Mbit/s) | 3,99 s |
| 100 MB/s | 2,40 s |
| 200 MB/s | 1,20 s |
| 625 MB/s (tetto teorico USB3 5 Gbit/s) | 0,38 s |

Se i ~25 s blu fossero **solo** lettura di kernel+initramfs, il
throughput effettivo sarebbe **9,6 MB/s**: molto sotto una chiavetta
USB2 sana in lettura sequenziale, compatibile con (a) stick economico
lento, (b) porta USB2 con stick scarso, o (c) la lettura fatta da
GRUB tramite firmware UEFI/BIOS, notoriamente più lenta del driver
OS (niente DMA/coda asincrona su molti firmware). Non sappiamo quale:
è da discriminare sul campo (stessa chiavetta in porta USB3 blu vs
USB2 nera, altra chiavetta, cronometro GRUB→Plymouth) **prima** di
tagliare l'immagine per questo motivo. Se il collo è 9,6 MB/s, ogni
100 MB tagliati valgono ~10,4 s di blu; a 25 MB/s ne valgono 4,0 s;
su USB3 sana il problema quasi sparisce e il taglio vale <1 s.

### 6.3 Opzioni di alleggerimento rivalutate (guadagni misurati)

Sottrazioni esatte sui byte misurati (header cpio esclusi, quindi
guadagno reale leggermente maggiore):

| Opzione | Guadagno | Initramfs risultante | Rischio per matrice GPU |
|---|---|---|---|
| Escludere GSP vecchi `gsp-535.*` (2 file) | −39.470.891 B (37,64 MiB) | 175,0 MiB | Basso ma non nullo: resta il GSP 570.144 che nouveau prova per primo su Turing/Ampere/Ada/Blackwell; se su una scheda il 570 fallisse, niente fallback 535 in early (il firmware completo resta nella root vera dopo switch_root). Implementazione: hook install custom dopo `kms` che rimuove i file dal buildroot; nomi versionati = da ri-verificare a ogni update linux-firmware |
| Escludere tutti i blob GSP (4 file) | −105.251.014 B (100,38 MiB) | 112,3 MiB | Medio: early KMS intatto per Intel/AMD/radeon/xe e NVIDIA pre-Turing (incluso X541U); su Turing+ nouveau in initramfs non carica il GSP → probe fallito/deferred, Plymouth su simpledrm/efifb se la NVIDIA è l'unico display; **da dimostrare** che dopo switch_root, con firmware da root, il device venga riprovato e arrivi accelerato a SDDM/Plasma senza intervento. Desktop NVIDIA-only è il caso critico; Optimus Turing+ ha comunque i915 a pilotare il pannello |
| Escludere tutto `firmware/nvidia/` | −110.645.681 B (105,53 MiB) | 107,1 MiB | Come sopra, più: anche le NVIDIA vecchie perdono il firmware early (booter/gr Maxwell/Pascal), modesetting di base resta ma va verificato per generazione. Guadagno extra sui soli GSP: 5,15 MiB — non vale il rischio aggiuntivo |
| Escludere tutto il firmware GPU, tenere `kms` | −146.419.658 B (139,64 MiB) | 73,0 MiB | Alto: i moduli si caricano in initramfs senza firmware (amdgpu/i915/xe in gran parte non inizializzano o degradano), early KMS di fatto perso ma con i driver già caricati in stato degradato: il reprobe post-switch_root è ancora meno garantito che senza modulo. Peggiore di togliere `kms` a parità quasi di guadagno: **scartata** |
| Togliere hook `kms` | −158.282.237 B (150,95 MiB, limite superiore) | ~61,7 MiB | Il più pulito concettualmente (nessun driver GPU in initramfs, udev carica tutto dalla root vera dopo switch_root, firmware completo lì), ma cambia il percorso display per **tutti**: Plymouth/console su simpledrm/efifb (UEFI, risoluzione GOP) o vesafb/vgacon (BIOS legacy), modeset nativo solo dopo switch_root → flicker/risoluzione diversa, possibili pannelli neri o lenti a riagganciare su hardware vario, prompt LUKS installato su framebuffer firmware (l'hook `encrypt` sta dopo `kms` in postinstall). Corregge §3: Plymouth oggi c'è e senza `kms` **può** girare su simpledrm, non è "impossibile", ma va dimostrato su UEFI+BIOS |
| Moduli GPU mirati (via esotici) | −952.194 B (0,91 MiB) | 211,8 MiB | Irrilevante e dannoso in VM (virtio/qxl/vbox/hyperv): scartata |
| Firmware mirato per generazione (es. amdgpu solo recenti) | amdgpu intero è 26,06 MiB | — | Contro il target: i PC vecchi da 4 GB sono il pubblico, tagliare generazioni vecchie li colpisce per primi. Scartata in live |
| zstd −19 sul segmento principale | −1.614.582 B vs attuale (misurato ricomprimendo il cpio reale su host: 14.340.029 vs 15.954.611 B; −9 host dà 16.097.505 B, leggermente peggio dell'attuale, versioni zstd diverse) | 211,1 MiB | Nullo a runtime (decompressione host 0,124 s a −19 vs 0,121 s a −9), ma compressione host 22,99 s contro 1,07 s a −9 per il solo segmento principale: a ogni rigenerazione su PC lento installato è un costo vero per 1,54 MiB. Scartata, come §3 |
| zstd −1/−3 (compressione più veloce) | **+3.434.524 / +1.555.240 B** misurati | più grande | Decompressione host 0,137/0,148 s, non più veloce in pratica: aggiunge byte da leggere da USB per niente. Scartata (conferma il commento già in `tushios.conf`) |
| `MODULES_DECOMPRESS=yes` + zstd −9 su tutto | ~−13.311.066 B (~12,69 MiB), limite superiore misurato: payload early senza microcode decompresso = 482.611.677 B grezzi, ricompresso zstd −9 su host = 174.200.004 B (8,5 s host); sommando segmento principale attuale e microcode early si arriva a ~209,7 MB contro 223,0 | ~200,0 MiB | Il prezzo è RAM e CPU al boot: tmpfs grezzo da ~248 a ~511 MiB (482.611.677 + 52.971.520 B) su PC target da 4 GB, e il kernel deve decomprimere ~511 MiB invece di 50,52 prima dello switch_root. 12,69 MiB per questo: scartata, conferma §3 con numeri |
| `autodetect` su installato + preset fallback | decine di MiB (stima §3, non misurata qui) | — | Invariata da §3: raccomandata come modifica coordinata preset+postinstall, con test installazione. Nota: qualunque hook custom di esclusione firmware va replicato nel drop-in che postinstall riscrive, o l'initramfs installato ricresce (e viceversa: se l'esclusione è solo live, va detto e voluto) |

### 6.4 Raccomandazione gated (niente applicato qui)

Ordine consigliato, una variabile per variante, ognuna con la sua
ISO di test e misura prima/dopo con `scripts/measure-initramfs.py`:

1. **Prima discrimina il blu sul campo** (costo zero, §6.2): stessa
   chiavetta USB3 vs USB2, altra chiavetta, cronometro. Se il
   throughput effettivo è ≥25 MB/s, il blu non è (solo) dimensione e
   tagliare l'initramfs per l'X541U è la leva sbagliata. Se è ~10
   MB/s, i tagli sotto valgono secondi veri.
2. **Variante A — via GSP 535** (−37,64 MiB): il miglior rapporto
   guadagno/rischio. Gate: boot live+Plymouth nativo+desktop
   accelerato su NVIDIA Turing, Ampere, Ada (almeno una per
   famiglia o motivare), Intel (X541U incluso), AMD, VM virtio;
   installazione completa e primo boot da disco; verifica che
   l'hook di esclusione sopravviva a un update linux-firmware
   (nomi file) o fallisca in modo rumoroso in build.
3. **Variante B — via tutti i GSP** (−100,38 MiB), solo se A non
   basta: gate aggiuntivo e decisivo su desktop NVIDIA-only Turing+
   (Plymouth su simpledrm visibile, poi desktop accelerato dopo
   switch_root senza blacklist/reprobe manuali, `lsmod`+renderer
   verificati) e Optimus Turing+. Se il reprobe non avviene, B è
   morta e resta A.
4. **Variante C — via `kms`** (−150,95 MiB), solo con la matrice
   completa di §5 più: Plymouth/console su UEFI e BIOS legacy,
   prompt LUKS su installato, risoluzione/flicker all'handoff,
   SDDM/Plasma accelerato su Intel/AMD/NVIDIA, `nomodeset` ancora
   funzionante, tempi USB prima/dopo. È la cura massima del blu
   (a 9,6 MB/s varrebbe ~16,5 s; kernel+initramfs scenderebbe a
   ~81 MB) ma è anche l'unica che cambia il percorso display di
   ogni macchina, incluse quelle che oggi funzionano.

Finché un gate non passa, l'initramfs resta 212,66 MiB: il prezzo
noto dell'early KMS universale, di cui il 47,2% sono 4 blob GSP
NVIDIA che su un laptop Intel/Maxwell come l'X541U non vengono mai
letti da nessun driver, ma vengono comunque letti dalla chiavetta.
