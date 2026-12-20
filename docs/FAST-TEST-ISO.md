# ISO di test a decompressione rapida (exec Calamares in finestra host)

Scopo: far stare una installazione completa in QEMU TCG dentro la
finestra tra due reboot host (~2 h osservati in run05: reboot a
~00:23, 02:22, 04:20, 06:19 UTC). **Non è la ISO di rilascio**: il
profilo `iso/` resta zstd-15/blocco 1M. Questa è una variante di
solo test, generata da `scripts/build-test-iso-fast.sh`, con nome
`tushios-fasttest-*` per non confonderla mai con la release.

## Dati run05 (ISO5, zstd-15, blocco 1M)

ISO 2.784.280.576 B, 1069 pacchetti. Host: 4 vCPU condivise, niente
KVM (TCG ~400 MIPS/vCPU, `docs/QEMU-HOST.md`), RAM totale ~8 GiB,
`MemAvailable` ~1,4–1,9 GiB durante i tentativi, guest 3072 MiB
(ultimo tentativo 2560) file-backed → paging host del guest.

| Tentativo | Exec | Progresso | qcow2 |
|---|---|---|---|
| 1 | 51 min | 16% | 2,8 G |
| 2 | ~84 min | 29% | 3,4 G |
| 3 | 91 min (guest 2560) | ~16% | 3,1 G |

Boot live + pagine Calamares: ~30 min (welcome ~9–10 min).
Nessun errore Calamares in tre exec: è un problema di throughput,
non di correttezza. Stima exec completa zstd-15: **135–180 min**
(unpackfs dominante; poi postinstall con mkinitcpio in TCG, grub,
rimozione pacchetti). Fuori finestra per costruzione.

Dove va il tempo in unpackfs (rsync da squashfs montato a Btrfs
`compress=zstd:1`): decompressione squashfs in guest TCG, copia
rsync (molti file piccoli), compressione+checksum Btrfs, scrittura
qcow2 con flush, e sopra tutto paging host perché il guest (3 GiB)
non sta nella RAM libera dell'host (~1,5 GiB).

## Leve, in ordine di effetto atteso (stime, non misure)

1. **Guest RAM 2304 MiB** invece di 3072: meno paging host, la leva
   probabilmente più grande (10–30%). Non scendere a 2048: il check
   requisiti welcome chiede `requiredRam: 2.0` GiB (soglia effettiva
   95% = 1,9 GiB) e Plasma+Calamares in 2 GiB con zram rischiano
   OOM/lentezza peggiore. 2304 è il compromesso da provare.
2. **Squashfs lz4, blocco 256K**: il decode lz4 è ~2–3× più veloce
   di zstd a parità di CPU; in TCG la decompressione è una fetta
   grossa del costo unpackfs. Atteso −20–35% sull'exec. Costo:
   ISO stimata 3,4–3,8 GB (+25–35%). Blocco 256K invece di 1M:
   meno decompressione sprecata sui file piccoli e cache che sta
   in RAM guest scarsa.
   Prerequisito: `CONFIG_SQUASHFS_LZ4=y` nel kernel (Arch lo
   abilita di norma; verificare in live con
   `zgrep SQUASHFS_LZ4 /proc/config.gz` prima di fidarsi).
3. **Disco raw + `cache=unsafe`, virtio-blk**: niente COW/metadati
   qcow2 né fsync; su un test che il reboot host uccide comunque,
   la durabilità non serve. Atteso −5–15%.
4. **`-smp 4` solo a host scarico** (niente altri agenti/build):
   rsync è single-thread ma decompressione kernel, compressione
   Btrfs e writeback parallelizzano. Atteso −10–20% se l'host è
   libero, controproducente se è conteso.
5. **zstd livello basso (3)**: quasi inutile per il decode — il
   livello zstd incide su tempo di compressione e ratio, la
   velocità di decompressione è quasi la stessa. ISO +2–4%,
   exec −0–5%. Utile solo come ripiego senza LZ4 nel kernel
   (con blocco 256K, quello sì aiuta un po').
6. **gzip/xz**: decode più lento di zstd (xz molto più lento):
   peggiorano l'exec. Scartati.
7. **Niente compressione** (`-noI -noD -noF -noX`): ISO stimata
   ~7,5–8,5 GB, zero CPU di decompressione ma I/O e page-cache
   guest molto più pesanti; effetto netto incerto, simile o
   peggiore di lz4 su questo host. Ultima risorsa.
8. **Installare su ext4** invece di Btrfs per lo smoke exec:
   niente compressione/checksum Btrfs (−10–20% stimato), ma il
   percorso Btrfs+snapper resta non coperto: variante separata,
   non sostituto.

## Stima onesta

Combinando lz4/256K + guest 2304 + raw/cache=unsafe + smp4 a host
scarico: exec stimata **80–120 min** (ottimistico ~80, pessimistico
~120). **60–90 min è solo il bordo ottimistico**, non il piano:
con boot+pagine ~25–30 min, la finestra di 2 h si chiude solo se
l'exec sta sotto ~90 min e si parte subito. Quindi:

- scriptare boot→pagine→exec senza attese manuali (sendkey/tastiera
  già noti da run05) e avviare la VM appena la finestra si apre;
- se la prima exec fast supera ~100 min, non insistere: la
  validazione installato va fatta host-side (disco costruito fuori
  da QEMU) e la VM resta per boot live/pagine/smoke;
- registrare tempi a 10/25/50/75% per ricalibrare queste stime con
  un dato vero lz4.

## Comandi esatti

Build (host scarico, niente altre build: la workdir chroot è
condivisa `/root/work`). La build lz4 è anche più veloce di zstd-15
(mksquashfs), ma pacstrap resta: mettere in conto decine di minuti
e farla **prima** della finestra di test, non dentro.

```sh
scripts/build-test-iso-fast.sh --dry-run          # verifica profilo
scripts/build-test-iso-fast.sh                    # lz4 (default)
# ripiego senza CONFIG_SQUASHFS_LZ4:
scripts/build-test-iso-fast.sh --comp zstd3
ls -lh out-fast/tushios-fasttest-*.iso
```

VM (parametri da adattare agli helper esistenti in `out/vm-helpers/`):
guest 2304 MiB, `-smp 4` solo a host scarico (altrimenti 2),
`-machine q35 -accel tcg,thread=multi,tb-size=512 -cpu max`,
disco raw 20G `cache=unsafe`, ISO come cdrom/virtio. Esempio:

```sh
qemu-img create -f raw /tmp/tushios-fast-disk.raw 20G
qemu-system-x86_64 -machine q35 -accel tcg,thread=multi,tb-size=512 \
  -cpu max -smp 4 -m 2304 \
  -drive file=out-fast/tushios-fasttest-YYYY.MM.DD-x86_64.iso,media=cdrom,readonly=on \
  -drive file=/tmp/tushios-fast-disk.raw,format=raw,if=virtio,cache=unsafe \
  # + OVMF pflash, seriale, monitor/screendump come da QEMU-HOST.md
```

Verifiche prima dell'exec: checkbox autologin visibile e OFF
(pagina Utenti), nessun `ERROR ... mixes old- and new-style swap`
nello stderr Calamares, default No swap + btrfs, requisiti welcome
assenti se soddisfatti (atteso). A exec finita: boot da disco,
autotest installato, update/rollback, LUKS in una seconda finestra
con la stessa ISO fast.
