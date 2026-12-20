# Run boot-bios-03 — 2026-12-20 00:06–00:16 CET (terza ISO, BIOS rapido)

Stessa ISO e config guest della run UEFI 03 (3072 MB file-backed,
smp 2, vga virtio, TCG, nessun disco), firmware **BIOS/SeaBIOS**
(syslinux). Chiusura pulita a t+603 s, nessun QEMU orfano, RAM
file-backed cancellata. Niente autotest/diagnosi in questa run
(rapida): gli esiti guest sono quelli della run UEFI sulla stessa ISO.

## Tempi e giudizio (TCG)

| t+ | Evento |
|---|---|
| 7 s | Menu syslinux con splash, **countdown in italiano** "Avvio automatico tra 6 secondi..." (`shot-0007s.png`) |
| 180 s | Nero pulito, nessun errore fsck (`shot-0180s.png`) |
| 240 s | Cursore KWin su nero |
| 480 s | Welcome su wallpaper (`shot-0480s.png`) |
| ~570 s | **Desktop completo identico a UEFI**: pannello centrato, tray, orologio 00:16 20/12/26, icona installer senza badge (`shot-desktop.png`) |

- **Syslinux (B-03 PASS)**: `MENU AUTOBOOT` funziona, countdown,
  menu e aiuto in italiano, nessun mojibake. Appunti minori: box
  menu molto largo con testo piccolo, striscia scura vuota sotto
  l'aiuto (barra di progresso timeout) — pulito ma meno rifinito
  del GRUB.
- **Desktop (B-01 PASS anche BIOS)**: stesso layout Win11 centrato
  della run UEFI, welcome chiusa con Alt+F4.
