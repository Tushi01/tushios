# QEMU sull'host — preparazione boot test TushiOS (workstream B6)

Stato al 2026-12-19 ~18:17 UTC. **QEMU è installato e testato** (BIOS/SeaBIOS e
UEFI/OVMF, screendump via monitor, seriale, disco qcow2, interazione sendkey).
**Niente KVM su questo host: si va in emulazione TCG**, e la RAM host è il vero
collo di bottiglia (vedi §3): il guest da **8 GB della matrice di test non è
eseguibile su questo host** (RAM totale 7,8 GiB), quello da **4 GB solo a
macchina scarica**. Nessuna ISO TushiOS esisteva ancora al momento del test:
il boot da ISO non è stato provato, tutto il resto sì, con un'immagine di
prova minima (§7).

## 1. Host

| Voce | Valore rilevato |
|---|---|
| OS | Ubuntu 24.04.5 LTS (noble), root, hostname `htch-runtime` |
| Kernel host | 7.0.0-58-generic x86_64 |
| CPU | AMD EPYC 9D64, **4 vCPU** visibili, flag `vmx`/`svm` **assenti** in `/proc/cpuinfo` |
| RAM | 7.997 MB totali, 1.023 MB swap; `MemAvailable` osservata tra **~370 MB e ~1.980 MB** durante lo swarm |
| Disco | workspace 150 GB (147 GB liberi); `/` overlay 7,5 GB; `/tmp` tmpfs **512 MB** (attenzione agli screenshot PPM) |
| `/dev/kvm` | **assente** (anche `/dev/vhost*` assente) → KVM inutilizzabile |
| Tool già presenti | python3 + Pillow 10.2.0, ffmpeg 8.1.2, gcc/as/ld |

## 2. Installazione (fatta, con iterazione su apt lento)

Un `apt-get update` completo è stato avviato a `nice -n 19` e **ucciso dopo
~12 minuti**: le sorgenti host hanno due mirror Ubuntu duplicati
(`azure.archive.ubuntu.com` + `mirror.cogentco.com`), 4 suite × 4 componenti
con traduzioni: a quel punto erano scesi 104/134 file, 336 MB in
`/var/lib/apt/lists/partial`, e mancavano ancora ~130 MB del secondo mirror
(banda effettiva ~100–350 kB/s in quel momento).

Iterazione che ha funzionato: update mirato su un solo mirror, soli
componenti `main universe` (qemu/ovmf/seabios stanno in `main`), niente
traduzioni. Ha riusato la cache `partial` già scaricata: **7,4 s**.

```sh
cat > /tmp/tushios-qemu-test/sources.list <<'EOF'
deb http://azure.archive.ubuntu.com/ubuntu noble main universe
deb http://azure.archive.ubuntu.com/ubuntu noble-updates main universe
deb http://azure.archive.ubuntu.com/ubuntu noble-security main universe
deb http://azure.archive.ubuntu.com/ubuntu noble-backports main universe
EOF
nice -n 19 apt-get update \
  -o Dir::Etc::sourcelist=/tmp/tushios-qemu-test/sources.list \
  -o Dir::Etc::sourceparts=- -o Acquire::Languages=none

DEBIAN_FRONTEND=noninteractive nice -n 19 \
  apt-get install -y --no-install-recommends qemu-system-x86 qemu-utils ovmf
```

Risultato install: **24 pacchetti nuovi, 24,3 MB scaricati in 20 s
(1.242 kB/s), 114 MB su disco, 23,8 s totali**. Log in
`/tmp/tushios-qemu-test/apt-install.log`.

Perché `--no-install-recommends`: con i Recommends sarebbero stati 77
pacchetti (GUI GTK, moduli SPICE/OpenGL, `qemu-block-extra`, `cpu-checker`,
1 upgrade). Per boot test headless con screendump non servono. Conseguenze
note: niente `-vga qxl` (richiede `qemu-system-modules-spice`, verificato:
QEMU esce con `QXL VGA not available`), niente display GTK/SPICE. SeaBIOS e
iPXE sono Depends e ci sono. Se servissero: `apt-get install -y
qemu-system-gui qemu-system-modules-spice qemu-system-modules-opengl
qemu-block-extra` (con l'update mirato qui sopra).

> **Effetto collaterale da sapere:** ora `/var/lib/apt/lists/` contiene solo
> le liste azure `main`+`universe`. Le sorgenti in `/etc/apt/` non sono state
> toccate: un futuro `apt-get update` completo ripristina anche
> restricted/multiverse/github/nodesource (ma è lento, vedi sopra).

### Versioni installate

```
QEMU emulator version 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20)
qemu-img version 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20)
qemu-system-x86 / -common / -data / qemu-utils  1:8.2.2+ds-0ubuntu1.20
ovmf                                            2024.02-2ubuntu0.10
seabios                                         1.16.3-2
ipxe-qemu                                       1.21.1+git-20220113.fbbdc3926-0ubuntu2
```

### Firmware

UEFI (OVMF split 4M, è la forma da usare con pflash):

| File | Dimensione | Uso |
|---|---|---|
| `/usr/share/OVMF/OVMF_CODE_4M.fd` | 3.653.632 B | CODE, `readonly=on` |
| `/usr/share/OVMF/OVMF_VARS_4M.fd` | 540.672 B | VARS: **copiarlo per ogni run** (scrivibile), mai usare l'originale |
| `/usr/share/OVMF/OVMF_CODE_4M.secboot.fd` (+ `.ms.fd`, `.snakeoil.fd`, VARS omonime) | idem | varianti Secure Boot, **non testate** |
| `/usr/share/ovmf/OVMF.fd` (symlink da `/usr/share/qemu/OVMF.fd`) | 4,0 MB | immagine unita, solo per `-bios` di ripiego |

BIOS: nessun flag `-bios` → SeaBIOS di default (`/usr/share/seabios/bios-256k.bin`,
banner verificato a schermo: `SeaBIOS (version 1.16.3-debian-1.16.3-2)`).

## 3. Limiti: niente KVM, TCG misurato, RAM

### Flag ottimali su questo host (verificati)

```
-machine q35 -accel tcg,thread=multi,tb-size=512 -cpu max -smp 2
```

- ⚠️ Su QEMU 8.2 `thread=multi` è proprietà di **`-accel`**, non di
  `-machine`: `-machine q35,accel=tcg,thread=multi` fa uscire QEMU con
  `Property 'pc-q35-8.2-machine.thread' not found` (verificato).
- `-cpu max` batte `-cpu qemu64` del ~35% nel loop di prova; `-cpu host`
  ha senso solo con KVM (qui assente).
- `thread=multi` aiuta anche con guest single-thread (~+15% nel loop).
- `-smp 2` è il default sensato: l'host ha 4 vCPU condivise con lo swarm.
  `-smp 4` solo a macchina scarica; oltre è controproducente.

### Misure TCG (immagine di prova §7, `nice -n 10`, load host ~1,9, MemAvailable ~380 MB)

Boot sector che stampa `START` su seriale, esegue un loop `dec+jne` da
500M iterazioni e stampa `DONE`; tempi dal timestamp di comparsa su seriale
(script `/tmp/tushios-qemu-test/measure.py`):

| Config | avvio→START (SeaBIOS+boot) | loop 500M | ~MIPS (dec+jne) |
|---|---|---|---|
| smp=2, cpu=max, thread=multi (×3) | 2,68–2,74 s | 2,39–2,55 s | **~392–419** |
| smp=1, cpu=max, thread=multi | 2,67 s | 2,70 s | ~370 |
| smp=4, cpu=max, thread=multi | 2,82 s | 2,53 s | ~395 |
| smp=2, cpu=qemu64, thread=multi | 2,82 s | 3,48 s | ~287 |
| smp=2, cpu=max, thread=single | 2,78 s | 2,95 s | ~339 |

Interpretazione per pianificare i test ISO (**stima**, da confermare sulla
prima ISO vera): ~400 MIPS/vCPU è grosso modo un ordine di grandezza sotto
una CPU nativa. SeaBIOS arriva al boot sector in ~2,7 s; OVMF mostra il logo
TianoCore entro ~5 s. Per kernel+initramfs+systemd+Plasma Wayland in TCG
aspettarsi **minuti, plausibilmente 5–20+ minuti fino al desktop** a seconda
di carico host e RAM: usare screenshot a intervalli larghi
(es. `--shots 30,120,300,600,900`), timeout generosi, e la seriale (§6) per
capire dove si è arrivati senza guardare solo il framebuffer. Non dichiarare
«boot fallito» prima di almeno ~10 minuti di attesa a macchina scarica.

### RAM: il vincolo vero

- Guest **8 GB (matrice M2/M4): impossibile su questo host** — la RAM totale
  è 7.997 MB. Servirebbe un altro host o ridurre la matrice.
- Guest **4 GB (M1/M3/M5): solo a macchina scarica.** Regola pratica:
  partire solo con `MemAvailable` ≥ ~4,7 GB (guest + overhead QEMU/tb-size +
  margine), cioè con render/build/swarm fermi. Durante questo lavoro
  MemAvailable era 0,37–1,98 GB: un guest 4 GB sarebbe andato in swap/OOM.
  Lo script stampa un avviso se `RAM guest > MemAvailable`, ma non blocca.
- I test qui sotto sono stati fatti con guest da 256–512 MB per questo motivo.

## 4. Comandi esatti (manuali)

Prerequisiti: ISO in `out/` (o percorso reale), disco creato una volta con
`qemu-img create -f qcow2 disk.qcow2 20G` (verificato: 20 GiB virtuali,
~196 KiB reali da vuoto), controllo RAM libera con `free -m`.

### UEFI, 4 GB, 2 vCPU (M1)

```sh
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/OVMF_VARS.fd   # copia scrivibile per-run
nice -n 10 qemu-system-x86_64 \
  -machine q35 -accel tcg,thread=multi,tb-size=512 -cpu max -smp 2 -m 4096 \
  -display none -vga std \
  -monitor unix:/tmp/tushios-monitor.sock,server,nowait \
  -serial file:/tmp/tushios-serial.log \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0,romfile= \
  -device qemu-xhci -device usb-tablet -rtc base=utc -no-reboot \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file=/tmp/OVMF_VARS.fd \
  -drive file=out/tushios.iso,format=raw,media=cdrom,readonly=on,if=ide,index=2 \
  -drive file=disk.qcow2,format=qcow2,if=virtio \
  -boot order=d,menu=on
```

### BIOS/SeaBIOS, 4 GB, 2 vCPU (M3)

Identico ma **senza** le due righe `if=pflash` (e senza la `cp` di VARS):
SeaBIOS è il default. Per il boot post-installazione da disco: togliere la
riga cdrom (o `-boot order=c,menu=on`).

Varianti: 8 GB = `-m 8192 -smp 4` (non eseguibile qui, §3); disco 60 GB =
`qemu-img create -f qcow2 disk.qcow2 60G`. Se un giorno ci fosse `/dev/kvm`:
`-accel kvm -cpu host` al posto di `-accel tcg,... -cpu max`.

Note sui flag scelti:

- `-vga std`: screendump sempre affidabile. Anche `-vga virtio`
  (virtio-vga) è verificato per lo screendump in text mode ed è
  probabilmente meglio per KWin/Wayland nel guest: provare `VGA=virtio`
  sulla ISO vera e confrontare. `-vga qxl` **non** è disponibile (§2).
- `romfile=` sul net device: disabilita la ROM iPXE. Senza, SeaBIOS prova
  prima il boot da rete (verificato: iPXE parte, DHCP, fallisce, poi floppy)
  perdendo tempo e sporcando gli screenshot. In UEFI invece lo stack PXE è
  dentro OVMF: senza supporto bootabile si vede `>>Start PXE over IPv4.`
  (verificato) — se succede con la ISO attaccata, la ISO non è riconosciuta
  come bootabile UEFI o l'ordine di boot è sbagliato.
- `-no-reboot`: un reboot del guest fa uscire QEMU (utile per rilevare loop
  di reboot nel test live). Per il flusso installazione→riavvio toglierlo
  (`NO_REBOOT=0` nello script).
- Rete `user` (NAT): il guest prende 10.0.2.15/24, gateway 10.0.2.2
  (verificato via iPXE). Niente audio di default: se serve per T-LIVE-03,
  aggiungere `-audiodev none,id=aud0 -device intel-hda -device
  hda-output,audiodev=aud0` (**non testato**).

## 5. Script di boot test (pronto, testato)

Copia di lavoro usata per i test: `/tmp/tushios-qemu-test/boot-test.sh`
(`/tmp` è volatile: lo script è incorporato per intero qui sotto, ricrearlo
da qui). Fa: scelta accel automatica (KVM se `/dev/kvm` scrivibile, altrimenti
TCG ottimizzato), firmware UEFI pflash con VARS copiata per-run o BIOS,
ISO come cdrom IDE, disco qcow2 virtio (creato se manca e c'è `--disk-size`),
monitor HMP su socket unix, seriale su file, screenshot PPM→PNG agli istanti
richiesti, avviso RAM, `quit` pulito (o `--keep-running` per interagire).

```sh
# UEFI 4GB con disco nuovo 20G, screenshot a 30s/2min/5min/10min/15min
./boot-test.sh --iso out/tushios.iso --firmware uefi --ram 4096 --smp 2 \
  --disk /tmp/tushios-disk.qcow2 --disk-size 20G \
  --shots 30,120,300,600,900 --out /tmp/tushios-run-uefi

# BIOS 4GB, solo live
./boot-test.sh --iso out/tushios.iso --firmware bios --ram 4096 --smp 2 \
  --shots 30,120,300,600 --out /tmp/tushios-run-bios

# Interattivo: la VM resta viva, monitor usabile dall'esterno (§6)
./boot-test.sh --iso out/tushios.iso --firmware uefi --ram 4096 \
  --shots 60 --out /tmp/tushios-run-live --keep-running

# Smoke test firmware senza ISO (256-512MB bastano)
./boot-test.sh --firmware uefi --ram 512 --shots 5,15,30 --out /tmp/smoke-uefi
./boot-test.sh --firmware bios --ram 256 --shots 3,8,15  --out /tmp/smoke-bios
```

Output per run in `--out`: `shot-<t>s.png`, `serial.log`, `qemu.log`,
`command.txt` (comando esatto), `info-status.txt`, `OVMF_VARS.fd` (UEFI).
Env utili: `VGA=virtio`, `NICE=10` (default), `BOOT_ORDER=c`,
`NO_REBOOT=0`, `KEEP_PPM=1`, `EXTRA_QEMU_ARGS="..."`, `ACCEL=tcg|kvm`.

Attenzione: `--out` in `/tmp` va bene per run brevi, ma `/tmp` è tmpfs da
512 MB: per run lunghe o da conservare usare una cartella nel workspace
(es. `~/workspace/tushios/out/qemu-runs/<nome>`).

<details>
<summary>Script completo <code>boot-test.sh</code> (versione testata)</summary>

```bash
#!/usr/bin/env bash
# TushiOS QEMU boot test: headless, monitor screendump -> PNG, serial log.
# Usage:
#   boot-test.sh --iso out/tushios.iso --firmware uefi --ram 4096 --smp 2 \
#                --shots 15,60,180 --out /tmp/tushios-run1 [--disk disk.qcow2] [--disk-size 20G]
#   boot-test.sh --firmware bios --ram 512 --shots 5 --out /tmp/smoke   # no ISO: firmware smoke test
# Env: ACCEL=auto|kvm|tcg  VGA=std|virtio (qxl richiede qemu-system-modules-spice)  NICE=10
#      BOOT_ORDER=d|c  NO_REBOOT=1|0  KEEP_PPM=1  EXTRA_QEMU_ARGS="..."
set -u

ISO=""; FIRMWARE="uefi"; RAM=4096; SMP=2; SHOTS="30"; OUT=""; DISK=""; DISK_SIZE=""; KEEP=0
while [ $# -gt 0 ]; do
  case "$1" in
    --iso) ISO="$2"; shift 2;;
    --firmware) FIRMWARE="$2"; shift 2;;
    --ram) RAM="$2"; shift 2;;
    --smp) SMP="$2"; shift 2;;
    --shots) SHOTS="$2"; shift 2;;
    --out) OUT="$2"; shift 2;;
    --disk) DISK="$2"; shift 2;;
    --disk-size) DISK_SIZE="$2"; shift 2;;
    --keep-running) KEEP=1; shift;;
    *) echo "argomento sconosciuto: $1" >&2; exit 2;;
  esac
done
[ -n "$OUT" ] || OUT="/tmp/tushios-qemu-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
MON="$OUT/monitor.sock"; SERIAL="$OUT/serial.log"; QLOG="$OUT/qemu.log"
rm -f "$MON" "$SERIAL" "$QLOG"

# --- accel: KVM solo se /dev/kvm esiste ed e' scrivibile, altrimenti TCG multi-thread
ACCEL="${ACCEL:-auto}"
if [ "$ACCEL" = auto ]; then
  if [ -w /dev/kvm ]; then ACCEL=kvm; else ACCEL=tcg; fi
fi
if [ "$ACCEL" = kvm ]; then
  ACCEL_ARGS=(-accel kvm); CPU="host"
else
  # QEMU 8.2: thread=multi e' proprieta' di -accel, NON di -machine
  ACCEL_ARGS=(-accel tcg,thread=multi,tb-size=512); CPU="max"
fi

# avviso RAM: guest piu' grande della RAM libera host = swap/OOM quasi certi
AVAIL_MB=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
echo "host MemAvailable=${AVAIL_MB}MB guest RAM=${RAM}MB accel=${ACCEL} firmware=${FIRMWARE}"
if [ "$RAM" -gt "$AVAIL_MB" ]; then
  echo "ATTENZIONE: RAM guest (${RAM}MB) > MemAvailable host (${AVAIL_MB}MB): rischio swap/OOM, attesa lunga." >&2
fi

ARGS=(-machine q35 "${ACCEL_ARGS[@]}" -cpu "$CPU" -smp "$SMP" -m "$RAM"
      -display none -vga "${VGA:-std}"
      -monitor "unix:$MON,server,nowait"
      -serial "file:$SERIAL"
      -netdev user,id=net0 -device virtio-net-pci,netdev=net0,romfile=
      -device qemu-xhci -device usb-tablet
      -rtc base=utc)
[ "${NO_REBOOT:-1}" = 1 ] && ARGS+=(-no-reboot)  # reboot guest = uscita QEMU (rileva loop); NO_REBOOT=0 per install->reboot

# --- firmware
if [ "$FIRMWARE" = uefi ]; then
  CODE=""; VARS_SRC=""
  for pair in "/usr/share/OVMF/OVMF_CODE_4M.fd:/usr/share/OVMF/OVMF_VARS_4M.fd" \
              "/usr/share/OVMF/OVMF_CODE.fd:/usr/share/OVMF/OVMF_VARS.fd" \
              "/usr/share/qemu/OVMF.fd:"; do
    c="${pair%%:*}"; v="${pair##*:}"
    if [ -f "$c" ]; then CODE="$c"; VARS_SRC="$v"; break; fi
  done
  [ -n "$CODE" ] || { echo "OVMF non trovato (installare pacchetto ovmf)" >&2; exit 1; }
  if [ -n "$VARS_SRC" ] && [ -f "$VARS_SRC" ]; then
    cp "$VARS_SRC" "$OUT/OVMF_VARS.fd"   # copia scrivibile per-run, mai usare l'originale
    ARGS+=(-drive "if=pflash,format=raw,readonly=on,file=$CODE"
           -drive "if=pflash,format=raw,file=$OUT/OVMF_VARS.fd")
  else
    ARGS+=(-bios "$CODE")
  fi
  echo "OVMF CODE=$CODE VARS=${VARS_SRC:-<bios-mode>}"
elif [ "$FIRMWARE" != bios ]; then
  echo "--firmware deve essere uefi|bios" >&2; exit 2
fi
# bios: nessun -bios => SeaBIOS di default di qemu-system-x86

# --- supporti
if [ -n "$ISO" ]; then
  [ -f "$ISO" ] || { echo "ISO non trovata: $ISO" >&2; exit 1; }
  ARGS+=(-drive "file=$ISO,format=raw,media=cdrom,readonly=on,if=ide,index=2" -boot "order=${BOOT_ORDER:-d},menu=on")
else
  ARGS+=(-boot "order=${BOOT_ORDER:-c},menu=on")
fi
if [ -n "$DISK" ]; then
  if [ ! -f "$DISK" ]; then
    [ -n "$DISK_SIZE" ] || { echo "--disk nuovo richiede --disk-size (es. 20G)" >&2; exit 2; }
    qemu-img create -f qcow2 "$DISK" "$DISK_SIZE" || exit 1
  fi
  ARGS+=(-drive "file=$DISK,format=qcow2,if=virtio")
fi
# shellcheck disable=SC2206
[ -n "${EXTRA_QEMU_ARGS:-}" ] && ARGS+=(${EXTRA_QEMU_ARGS})

echo "qemu-system-x86_64 ${ARGS[*]}" | tee "$OUT/command.txt"
START=$(date +%s)
nice -n "${NICE:-10}" qemu-system-x86_64 "${ARGS[@]}" >"$QLOG" 2>&1 &
QPID=$!
cleanup() { kill "$QPID" 2>/dev/null; }
trap cleanup INT TERM EXIT

# attende il socket monitor (max 30s)
for _ in $(seq 1 60); do [ -S "$MON" ] && break; kill -0 "$QPID" 2>/dev/null || break; sleep 0.5; done
if [ ! -S "$MON" ] || ! kill -0 "$QPID" 2>/dev/null; then
  echo "QEMU non avviato; log:" >&2; cat "$QLOG" >&2; exit 1
fi

mon() {  # mon <comando...> : invia al monitor HMP via socket unix
  python3 - "$MON" "$*" <<'PYEOF'
import socket, sys, time
s = socket.socket(socket.AF_UNIX); s.settimeout(10)
try: s.connect(sys.argv[1])
except Exception as e: print(f"monitor non raggiungibile: {e}", file=sys.stderr); sys.exit(1)
time.sleep(0.2)
try: s.recv(65536)
except Exception: pass
s.sendall((sys.argv[2] + "\n").encode()); time.sleep(0.5)
try: print(s.recv(65536).decode(errors="replace"))
except Exception: pass
s.close()
PYEOF
}

shot() {  # shot <etichetta>: screendump PPM -> PNG (PIL, fallback ffmpeg)
  local label="$1"
  local ppm="$OUT/shot-${label}.ppm" png="$OUT/shot-${label}.png"
  mon "screendump $ppm" >/dev/null
  for _ in $(seq 1 20); do [ -s "$ppm" ] && break; sleep 0.5; done
  if [ -s "$ppm" ]; then
    if python3 -c "from PIL import Image; Image.open('$ppm').save('$png')" 2>/dev/null \
       || ffmpeg -y -loglevel error -i "$ppm" "$png"; then
      echo "[t+$(( $(date +%s) - START ))s] screenshot: $png ($(stat -c%s "$png") byte)"
      [ "${KEEP_PPM:-0}" = 1 ] || rm -f "$ppm"  # /tmp e' tmpfs da 512MB: i PPM UEFI pesano ~3MB l'uno
    else echo "conversione PPM->PNG fallita per $ppm" >&2; fi
  else echo "screendump fallito (nessun $ppm)" >&2; fi
}

# screenshot agli istanti assoluti (secondi dall'avvio) elencati in --shots
IFS=',' read -ra TIMES <<< "$SHOTS"
for t in "${TIMES[@]}"; do
  NOW=$(( $(date +%s) - START )); WAIT=$(( t - NOW ))
  [ "$WAIT" -gt 0 ] && sleep "$WAIT"
  kill -0 "$QPID" 2>/dev/null || { echo "QEMU uscito prima di t+${t}s; log:" >&2; cat "$QLOG" >&2; break; }
  shot "${t}s"
done

mon "info status" | sed 's/\x1b\[[0-9;]*[A-Za-z]//g' > "$OUT/info-status.txt" || true
if [ "$KEEP" = 1 ]; then
  trap - INT TERM EXIT
  echo "VM lasciata in esecuzione: pid=$QPID monitor=$MON serial=$SERIAL"
  echo "quit: python3 -c \"import socket; s=socket.socket(socket.AF_UNIX); s.connect('$MON'); s.sendall(b'quit\\n')\""
  ls -lh "$OUT"; exit 0
fi
mon "quit" >/dev/null || true
for _ in $(seq 1 20); do kill -0 "$QPID" 2>/dev/null || break; sleep 0.5; done
kill "$QPID" 2>/dev/null; wait "$QPID" 2>/dev/null; trap - INT TERM EXIT
echo "fine: durata $(( $(date +%s) - START ))s, output in $OUT (shot-*.png, serial.log, qemu.log, command.txt)"
ls -lh "$OUT"
```

</details>

## 6. Screenshot, interazione, seriale

### Screenshot via monitor (metodo verificato)

QEMU gira con `-display none` e monitor HMP su socket unix. Lo screendump
produce un PPM; la conversione in PNG si fa con Pillow (presente, 10.2.0) o
ffmpeg (8.1.2) come fallback — entrambi i percorsi sono nello script.
Dimensioni verificate: BIOS text mode 720×400 (PPM ~844 KB), UEFI/OVMF
1280×800 (PPM ~3,0 MB; lo script cancella il PPM dopo la conversione salvo
`KEEP_PPM=1`).

Con la VM viva (`--keep-running` o comando manuale), da un altro terminale:

```python
import socket, time
def mon(cmd, sock="/tmp/tushios-run-live/monitor.sock"):
    s = socket.socket(socket.AF_UNIX); s.settimeout(10); s.connect(sock)
    time.sleep(0.2)
    try: s.recv(65536)
    except Exception: pass
    s.sendall((cmd + "\n").encode()); time.sleep(0.6)
    try: print(s.recv(65536).decode(errors="replace"))
    except Exception: pass
    s.close()

mon("screendump /tmp/shot.ppm")   # poi: python3 -c "from PIL import Image; Image.open('/tmp/shot.ppm').save('/tmp/shot.png')"
mon("sendkey esc")                # tasti: ret, esc, up, down, tab, ctrl-alt-delete, ...
mon("sendkey ret")
mon("info status")                # VM status: running
mon("quit")                       # spegne QEMU
```

Tutto questo è stato verificato end-to-end (sendkey, screendump esterno,
info status, quit). Nota cosmetica: la risposta HMP contiene l'eco dei
caratteri digitati con sequenze ANSI; è normale.

### Seriale

Lo script aggiunge sempre `-serial file:<out>/serial.log`. Ma la seriale
riceve solo ciò che il guest scrive su COM1/`ttyS0`:

- Il boot sector di prova ci scrive direttamente → `serial.log` con
  `TUSHIOS-QEMU-TEST START/DONE` (verificato).
- OVMF ci scrive sequenze ANSI e `>>Start PXE over IPv4.` (verificato);
  SeaBIOS di default non ci scrive nulla di utile.
- Per il kernel Linux della ISO serve aggiungere ai parametri di boot:
  `console=tty0 console=ttyS0,115200n8 earlyprintk=serial,ttyS0,115200 loglevel=7`
  (editando la voce GRUB con `e` via sendkey, o in modo permanente nel
  profilo ISO per le build di test — decisione di chi fa la ISO). Senza,
  `serial.log` resta vuota anche se il boot procede: non è un errore QEMU.
  In alternativa, boot diretto `-kernel/-initrd/-append` estraendo
  kernel/initramfs dalla ISO: possibile ma **non testato** e i parametri
  archiso dipendono dal profilo.

## 7. Test eseguiti (evidenze)

Immagine di prova: boot sector BIOS 16-bit scritto per l'occasione
(`/tmp/tushios-qemu-test/boot.S`, assemblato con `as`/`ld`, immagine raw
paddata a 10 MB in `boot.img` — a 512 B SeaBIOS non la rilevava come disco):
stampa START su VGA+COM1, loop 500M, stampa DONE, `hlt`. Nessuna ISO
TushiOS esisteva ancora; il percorso `--iso` (cdrom IDE, `order=d`) è
implementato ma **non provato con una ISO vera**.

| # | Test | Esito |
|---|---|---|
| 1 | BIOS/SeaBIOS, 256 MB, smp=2, boot da `boot.img`, shot 3/8/15 s | ✅ a 3 s banner SeaBIOS, a 8 s `Booting from Hard Disk...` + START + DONE a schermo (720×400) e in `serial.log` |
| 2 | UEFI/OVMF pflash 4M, 512 MB, nessun supporto, shot 5/15/30 s | ✅ logo TianoCore 1280×800 entro 5 s, poi `>>Start PXE over IPv4.` (atteso senza boot device); VARS copiata per-run |
| 3 | Misure TCG (7 run, §3) | ✅ ~400 MIPS/vCPU con flag ottimali |
| 4 | `-vga virtio` BIOS | ✅ screendump OK (720×400) |
| 5 | `-vga qxl` | ❌ atteso: manca `qemu-system-modules-spice` (Recommends esclusi) |
| 6 | `--disk` qcow2 nuovo 20G (virtio) | ✅ creato (196 KiB reali), VM partita, screenshot OK |
| 7 | `--keep-running` + monitor esterno | ✅ sendkey/screendump/info status/quit da processo separato; nessun QEMU orfano a fine test |
| 8 | Regressione finale script (BIOS, shot 8 s) | ✅ START/DONE su seriale, PNG prodotto, PPM rimosso |

Bug trovati e corretti nello script durante i test: sintassi
`thread=multi` (§3), `local` con espansione nella stessa riga sotto
`set -u`, QEMU orfano in caso di errore (ora trap su EXIT), ROM iPXE che
precedeva il disco (ora `romfile=`).

File di test (volatili, in `/tmp/tushios-qemu-test/`): `boot-test.sh`,
`boot.S`, `boot.img`, `measure.py`, `sources.list`, `apt-install.log`,
cartelle `run-bios/`, `run-uefi/`, `run-keep/`, `run-virtio/`, `run-disk/`,
`run-final2/` con PNG e log.

## 8. Checklist per l'ondata di test ISO

1. `free -m`: partire con guest 4 GB solo se `MemAvailable` ≥ ~4,7 GB
   (fermare render/build concorrenti). Guest 8 GB: **non su questo host**.
2. Ricreare `boot-test.sh` da §5 se `/tmp` è stato ripulito; `chmod +x`.
3. Prima run UEFI e BIOS con `--shots 30,120,300,600,900` e `--out` nel
   workspace; guardare i PNG in sequenza prima di dichiarare un hang.
4. Se UEFI mostra `Start PXE over IPv4`: ISO non bootabile UEFI o ordine
   sbagliato. Se BIOS mostra iPXE/floppy: manca `romfile=` o il cdrom non è
   rilevato.
5. Per diagnosi kernel: parametri `console=ttyS0,...` (§6) e leggere
   `serial.log`; in alternativa screenshot ravvicinati.
6. Desktop KDE lento/nero con `-vga std`: riprovare `VGA=virtio`.
7. Registrare per ogni run: nome ISO, SHA256, firmware, RAM, smp, tempi
   degli screenshot, esito — come da template in `docs/TEST-PLAN.md` §9
   (che presuppone KVM e 8 GB: su questo host entrambe le cose mancano,
   tenerne conto nei criteri di uscita).
