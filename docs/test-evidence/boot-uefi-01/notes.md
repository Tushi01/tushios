# Run boot-uefi-01 — 2026-12-19 20:34–21:03 CET

ISO stock `tushios-2026.12.19-x86_64.iso` (SHA256 in `iso.txt`), UEFI OVMF
pflash 4M (VARS copiata per-run), guest **3072 MB** (non 4096: host con
MemAvailable ~1,2 GB all'avvio), smp 2, `-vga virtio`, TCG
`thread=multi,tb-size=256` (256 e non 512 per la RAM host), niente disco.
RAM guest **file-backed** (`memory-backend-file` su disco workspace, poi
cancellato): con MemAvailable host ~1,2 GB un guest anonimo da 3 GB
rischiava OOM di altre celle; cosi' l'host puo' reclamare le pagine su
disco. Il guest vede comunque 3072 MB (welcome: "RAM 2.8 GiB"). Host
MemAvailable durante la run: mai sotto ~870 MB, nessun abort, swap host
stabile. QEMU 8.2.2 reinstallato a inizio run (l'installazione precedente
non era sopravvissuta: pacchetti apt effimeri su questo host).

## Tempi (TCG, non prestazioni reali; dettaglio in run.log)

| t+ | Evento |
|---|---|
| 4 s | Logo TianoCore (`shot-0004s.png`) |
| 7 s | Menu GRUB, countdown 4 s (`shot-0007s.png`) |
| 10–30 s | Schermo nero (kernel quiet) |
| 40–60 s | `ERROR: device '' not found. Skipping fsck.` (`shot-0060s.png`) |
| 120 s | systemd avviato, `[DEPEND] Dependency failed for Kernel Core Pattern Register.` (`shot-0120s.png`) |
| 180–360 s | Nero con cursore (sessione in avvio) (`shot-0300s.png`) |
| **420 s** | **Desktop + welcome aperti** (`shot-0420s.png`); a 360 s ancora nero |
| 540 s | Schermo nero: blank+lock automatici (`shot-0540s.png`) |
| ~600 s | Lock screen al risveglio mouse (`shot-wake1.png`); sblocco con Invio (password vuota) |
| 1701 s | Chiusura pulita via monitor, nessun QEMU orfano |

## Giudizio visivo

- **GRUB**: menu testuale senza tema/branding (scelta dichiarata in
  `iso/grub/grub.cfg`), ma con **tofu**: bordi e trattino lungo "—" sono
  quadratini, footer in inglese. Voci corrette in italiano (live,
  grafica sicura, Memtest86+, firmware UEFI, Riavvia, Spegni).
- **Boot**: nessun Plymouth/splash; nero lungo con due messaggi
  d'errore visibili nonostante `quiet loglevel=3` (fsck, coredump
  DEPEND). Per un utente Windows e' un avvio che sembra rotto.
- **SDDM**: autologin live funzionante (mai visto il greeter in questa
  run; greeter visto nella run BIOS dopo logout).
- **Desktop: ROTTO.** Niente wallpaper, niente pannello (niente Start,
  taskbar, tray, orologio), niente icone: un riquadro bianco
  "Errore durante il caricamento dell'applet: il formato del pacchetto
  non e' valido (non contiene alcun metadato)." + icona rossa "!" e
  "No error information" (`shot-show-desktop.png`). La welcome app
  invece si apre ed e' ben fatta (italiano, badge SESSIONE LIVE,
  kernel 6.18.68-2-lts, RAM 2.8 GiB).
- **Lock automatico** dopo pochi minuti di inattivita' anche in live
  (password vuota: si sblocca con Invio, ma l'utente non lo sa).

## Diagnosi in guest (Konsole via sendkey, output su seriale)

`serial.log` contiene l'output raccolto a mano (`sudo sh -c '... >
/dev/ttyS0'`), oltre all'output OVMF iniziale. Risultati:

- `systemctl --failed`: **1 sola unita'**: `systemd-networkd-wait-online.service`
  (la rete pero' funziona: enp0s2 UP 10.0.2.15/24 via NAT).
- RAM guest a desktop aperto (welcome+Konsole): totale 2893 MB, usati
  1216 MB, disponibili 1677 MB. zram0 zstd 1,4 GB attiva.
- `/etc/os-release`: `ID=tushios`, PRETTY_NAME "TushiOS 0.1-alpha"
  (con commenti interni QA visibili nel file). Kernel `6.18.68-2-lts`.
- Journal utente: `plasma-plasmashell.service: start operation timed
  out` al primo avvio (TCG lento), poi attivo; e soprattutto
  `plasmashell: error when loading applet "" ... il formato del
  pacchetto non e' valido (non contiene alcun metadato)`.
- **Isolamento causa**: riavviando plasmashell con la config di skel il
  desktop resta rotto (`shot-after-plasmashell-restart.png`); rimuovendo
  `~/.config/plasma-org.kde.plasma.desktop-appletsrc` e riavviando
  plasmashell compaiono wallpaper, pannello (layout default Plasma a
  sinistra, non centrato Win11), icona "Installa TushiOS", tray e
  orologio (`shot-default-config-desktop2.png`). Quindi e' l'appletsrc
  scritto a mano in skel a rompere la shell Plasma 6.8, non il
  rendering virtio/llvmpipe ne' i pacchetti.
- Icona desktop "Installa TushiOS" con badge "!" e icona generica
  (nella config default): icona del launcher da verificare.
- Click mouse via monitor non hanno chiuso la welcome (coordinate
  tablet da riverificare); tastiera/sendkey affidabile, Ctrl+Alt+T
  apre Konsole in italiano.
