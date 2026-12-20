# Run boot-bios-09 — 2026-12-20 (ISO9, BIOS legacy, -vga virtio)

ISO9 SHA256 in `iso.txt` riverificata. Firmware **BIOS/SeaBIOS**
(syslinux, niente pflash), `-vga virtio` (scelta stabilità desktop vs
std ISO8 SIGABRT), guest **2304 MiB smp2** TCG, disco qcow2 20 GiB
virtio vuoto, comando in `command.txt`. QEMU live altro agente in
parallelo: contesa dichiarata. Avvio 16:48:05 UTC.

- t+27 s: shot syslinux (937 B, autoboot già passato).
- t+90 s–5 min: Plymouth TushiOS brandizzato, barra in progresso
  (`shot-02..04`).
- t+7–13 min: schermo nero persistente, nessun greeter/desktop
  catturato; Ctrl+Alt+F3 senza effetto visibile (`shot-05..09`).
  Seriale live senza getty autologin: nessuna diagnosi interna.

**Giudizio**: syslinux/BIOS + kernel + Plymouth **PASS**; greeter/
desktop **NON raggiunto entro t+13 min** in TCG conteso (ISO8 BIOS/std
greeter a t+~25 min): criterio stabilità 3 min **non valutabile,
pendente**, non dichiarato FAIL prodotto. Chiusura anticipata su
richiesta urgenza RC; da riverificare con slot host dedicato.
