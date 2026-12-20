# Run boot-bios-08 — 2026-12-20 (ISO8, BIOS legacy, -vga std)

Validazione parallela non bloccata dal crash virtio: firmware
**BIOS/SeaBIOS** (syslinux), `-vga std` (bochs), guest **2048 MiB
smp1** (dichiarato: 2 QEMU 3072 dell'agente A/B già attivi, host
7,8 GiB, available ~2,7 GiB a inizio run; nice 15 per non saturare),
disco qcow2 20 GiB virtio, TCG. ISO8 in `iso.txt`, comando in
`command.txt`. Avvio 15:05:21 host.

## Timeline (TCG, contesa host)

| t+ | Evento |
|---|---|
| ~30 s | Nero (autoboot syslinux già passato, `shot-01-boot.png`); seriale: menu syslinux in italiano "Premi [Tab] per modificare le opzioni di avvio" |
| 2 min | Plymouth TushiOS, barra ~30% (`shot-02-t2min.png`) |
| 4–8 min | Barra 45%→88% (`shot-03..05`) |
| 10 min | Barra piena, Plymouth in attesa (`shot-06-t10min.png`) |
| ~13 min | Plymouth uscito, nero (`shot-08-t14min.png`) |
| ~15 min | tty: `[ OK ] Finished Hold until boot process finishes up.` / `Terminate Plymouth Boot Screen.` (`shot-09-t16min.png`) — boot systemd completato |
| 17–21 min | Nero persistente, nessun greeter/desktop; Ctrl+Alt+F3 senza effetto visibile (`shot-10..13`) |

## Giudizio parziale

- **Syslinux/BIOS: PASS** — autoboot, menu italiano su seriale,
  kernel+initrd avviati, Plymouth brandizzato completo, boot
  systemd terminato senza errori a video.
- **Desktop/SDDM su std: NON raggiunto entro t+21 min** (nero).
  Non è un crash virtio (qui bochs): coerente con l'A/B softpipe
  dell'altro agente (nero 17 min, commit a94d000). Possibili cause:
  KWin ISO8 lento/crash-loop sotto TCG smp1 conteso, o regressione
  ISO8 vs ISO7-std stabile. Criterio rapido 3 min di stabilità
  desktop: **non valutabile, pendente**.
- Autotest rapido: non eseguito (desktop mai raggiunto).
- RAM 4 GB: non eseguita in questa run (2048 dichiarato); slot
  host insufficiente con 2 QEMU 3072 attivi a inizio run.
- Calamares pagine GUI: pendenti, dipendono dal desktop live.

VM lasciata accesa in attesa oltre t+21 min; aggiornamento a
desktop raggiunto o chiusura dichiarata.

## Aggiornamento t+24–37 min (chiusura run)

- t+~24 min: **greeter SDDM** (`shot-15-t25min.png`): italiano,
  utente `tushios` precompilato, tastiera **IT**, sessione Plasma
  Wayland, orologio 16:28 "Domenica 20 dicembre" (Europe/Rome).
  **Autologin live NON avvenuto**: chiede password (vuota accettata
  con Invio).
- Login manuale → nero persistente ≥8 min (`shot-16..20`), nessun
  desktop. tty3 login senza password OK (`shot-21/22`, kernel
  6.18.68-2-lts).
- Diagnosi tty3 (`shot-23/24-diag*.png`):
  - `coredumpctl`: **plasmashell SIGABRT 16:28:14 + kded6 SIGABRT
    16:28:15** (sessione autologin morta → greeter) e **kded6
    16:37:06 + plasmashell SIGABRT 16:37:07** (login manuale).
    Su BIOS/std il crash è plasmashell/kded6 SIGABRT, non kwin
    SIGSEGV virtio. 4 unità drkonqi-coredump-processor failed.
  - RAM guest 2048: total 1,9Gi, used 415Mi, available 1,5Gi a
    sessione morta (NON idle desktop). **Swap 0B, zram assente in
    live** (`zramctl` vuoto).
  - `timedatectl`: Time zone Europe/Rome (CET, +0100), ora locale
    corretta; messaggi di sistema in italiano.
- **Giudizio finale BIOS/std ISO8**: syslinux+Plymouth+boot+greeter
  PASS; **desktop FAIL/pendente** (sessione crasha SIGABRT anche
  senza virtio), criterio stabilità 3 min non superato perché
  desktop mai apparso. Autotest: non eseguito.
- **RAM 4 GB: pendente dichiarata** — host available ~2,9 GiB con
  QEMU 3072 dell'altro agente attivo, guest 4096 non regge senza
  rischio host; inoltre idle desktop non misurabile finché la
  sessione crasha. Nessun claim prestazioni TCG.
- VM chiusa via monitor quit a t+~37 min, RAM file-backed rimossa.
