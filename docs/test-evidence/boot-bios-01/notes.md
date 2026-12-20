# Run boot-bios-01 — 2026-12-19 21:03–21:12 CET

Stessa ISO stock e stessa config guest della run UEFI (3072 MB
file-backed, smp 2, `-vga virtio`, TCG tb-size=256, niente disco), ma
firmware **BIOS/SeaBIOS** (syslinux). Host MemAvailable all'avvio
~2,0 GB, mai sotto ~1,26 GB durante la run. Chiusura pulita a t+562 s,
nessun QEMU orfano.

## Tempi (TCG; dettaglio in run.log)

| t+ | Evento |
|---|---|
| 4 s | Menu syslinux, countdown 4 s (`shot-0004s.png`) |
| 10–30 s | Nero (kernel quiet) |
| 40–60 s | `ERROR: device '' not found. Skipping fsck.` (`shot-0060s.png`) |
| 120 s | `[DEPEND] Dependency failed for Kernel Core Pattern Register.` (`shot-0120s.png`) |
| 240–300 s | Nero con cursore (`shot-0300s.png`) |
| **360 s** | **Desktop + welcome aperti** (`shot-0360s.png`), identici alla run UEFI (stesso SHA dello screenshot) |
| ~480 s | Logout via `qdbus6 org.kde.Shutdown /Shutdown logout` da Konsole |
| ~510 s | **Greeter SDDM tema TushiOS** (`shot-sddm1.png`) |

## Giudizio visivo

- **Syslinux**: menu vesamenu grigio con titolo "TushiOS" ciano; voci
  in italiano ma trattino lungo **mojibake** (`ΓÇö`, UTF-8 letto come
  CP437), aiuto in basso tagliato a sinistra e in inglese ("Press
  [Tab] to edit options", "Automatic boot in 4 seconds...").
- **Desktop**: identico alla run UEFI, quindi stessa rottura
  (applet error, niente pannello/wallpaper) e stessa welcome corretta.
  Il problema non dipende dal firmware.
- **SDDM**: tema TushiOS presente e ben fatto (logo, utente `tushios`
  precompilato, sessione "Plasma (Wayland)", Accedi/Sospendi/Riavvia/
  Spegni in italiano), ma data in inglese in alto: "Saturday 19
  December" — locale italiano non applicato nel greeter.
