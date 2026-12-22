# ISO13 Calamares E2E — run install-13-20 (2026-12-21)

ISO: out/tushios-2026.12.20-230205-0679632-x86_64.iso
SHA256 verificata host: 3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644
HEAD repo al via: 94d5dac (+ modifiche harness non committate, vedi sotto)
Host: Ubuntu 24.04 root, 4 vCPU, niente /dev/kvm (solo TCG), uptime ~10 min
al via (reboot host ~ogni 2h osservati 2026-12-20: finestra critica).
QEMU/OVMF assenti al via: installati con update mirato un mirror
(azure, main+universe, no traduzioni, lists dir separata per non
aspettare l'update completo del replay apt) + apt-get install
--no-install-recommends qemu-system-x86 qemu-utils ovmf.
Versioni: QEMU 8.2.2, OVMF 2024.02 (CODE/VARS 4M pflash).

Config VM (deviazioni dichiarate dal piano 3072MB/smp2/virtio):
UEFI OVMF, guest 2560 MiB RAM file-backed (MemAvailable host ~0,5 GiB),
smp 4, TCG thread=multi tb-size=512, cpu max, **vga std** (virtio:
desktop nero persistente ISO9-13 llvmpipe; std: desktop visibile in
bisezione installato ISO7), disco qcow2 20 GiB vuoto
(cluster_size=2M, preallocation=falloc), cache=unsafe (flush guest
ignorati: se host cade il disco si butta), nice 0, NAT + hostfwd
127.0.0.1:2222, -no-reboot. Comando esatto: command-install.txt.
ISO stock, nessun overlay all'avvio: obiettivo livello 1.
Utente test: tester / Utente Test, password forte senza simboli
(non scritta qui), hostname default da template, autologin OFF,
cancella disco intero, ESP 512MiB, root Btrfs, swap nessuno.

Harness: lib.sh/run-*.sh guadagnano env VGA/TB_SIZE/QEMU_NICE/
DISK_CACHE (default invariati); test-config livello2 riallineato
allo stock ISO13 (exec identica: +displaymanager +fixhooks).

## Log tempi (UTC)
- 08:37:41 QEMU avviato pid 21638 (fase install).
- 08:38 GRUB UEFI IT visibile 800x600 (voce principale troncata
  "prova e instal": cosmetico a questa risoluzione), Plymouth
  1280x800 a ~t+106s, poi nero persistente (vga std come virtio).
- 08:44 tty3: issue soccorso + login prompt. Digitazione rapida
  monitor.py perde caratteri in TCG; sender lento (hold 200ms,
  gap 0,45s, mapping IT) funziona: login live tushios senza
  password riuscito 08:52. Simboli | ; inaffidabili, - _ / . : = ok.
- Diagnostica seriale (diag-live-1.txt): autologin sessione1 kwin
  crash-loop (4 pid/115s), watchdog livello2 software + restart
  sddm, sessione2 dichiarata sana 09:45:59 CET poi morta
  09:46:06 (sddm-helper exit 64), greeter uscito, sddm idle,
  nessun kwin/plasmashell, load ~0, session-1.scope failed,
  coredump ksplash+powerdevil. Desktop live ISO13 in TCG: FAIL
  (nero, sessione non stabile), coerente limite noto ISO9-13.
- 08:56 UTC restart sddm manuale da tty3: sessione3 kwin+
  plasmashell vivi minuti (diag-live-2.txt) ma VT1 nero e input
  tastiera catturato dalla sessione grafica (ctrl-alt-f3/chvt
  inefficaci, screendump fermo su tty3). GUI desktop ingestibile.
- Decisione: reboot stessa ISO/disco vuoto, voce GRUB prodotto
  "Console di soccorso (senza grafica)" (multi-user, KMS attivo),
  login tty, Xorg manuale su vt2 + Calamares GUI stock exec con
  config livello2 (exec identica allo stock, pagine ridotte).
  Deviazione dichiarata: niente desktop Plasma; NON replica shell.
- 09:09 UTC reboot voce Console di soccorso, login tty1 09:12.
  Xorg manuale vt2 + Calamares xcb: finestra Benvenuto IT
  renderizzata, ma input QEMU (tablet/tastiera) non raggiungeva
  la finestra senza WM (focus). Qt platform vnc: plugin non
  supportato in questa build (fallback, handshake muto).
- Soluzione input: helper guest python-Xlib (focus finestra,
  warp+click XTest, type XTest) comandato via polling HTTP NAT;
  screenshot QEMU screendump. Calamares stock, config livello2.
- 09:32 Benvenuto PASS (IT, requisiti ok, Avanti attivo).
  Partizioni PASS: EFI, vda 20,00 GiB, Cancella disco
  preselezionato (livello2), No swap, btrfs, Criptare OFF,
  anteprima ESP 512MiB FAT32 + TushiOS 19,50GiB Btrfs.
  Utenti: Utente Test / tester / tushios-pc, password forte
  accettata (check verdi), autologin checkbox visibile OFF.
- Exec avviata con click Installa (prompt-install false livello2).
- Exec progressi (UTC, da 09:35:21): 6% mount +0,7m; 14% unpackfs
  +2,5m; 17% +4,5m; 19% +8,5m; 21% +15m; 26% +21m; 29% +25m;
  30% +29m; 31% +33m; 35% +37m; 37% +41m. Scritti su vda
  3,55 GB a +35m (blockstats). Host load 4-6 (altre celle),
  uptime host 1:49 a +41m: rischio reboot finestra ~2h.
- 42% +45m; 49% +49m (10:25 UTC). 10:27 UTC host reboot
  (uptime 2:00, pattern ~2h): QEMU ucciso durante unpackfs,
  disco cache=unsafe scartato. Run install-13-20 NON conclusiva
  per infrastruttura, non FAIL prodotto. Nuova run install-13-21
  nella finestra fresca.
