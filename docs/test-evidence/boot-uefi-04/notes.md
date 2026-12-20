# Run boot-uefi-04 — 2026-12-20 00:35→00:58 CET (quarta ISO, UEFI)

ISO `tushios-2026.12.19-x86_64.iso`, SHA256
`9dcc5f7fb790791b89801a97349c9be1b4aa1989f3ac05749ecab99f52ac3e19`
(verificato prima della run; HEAD alla partenza 5a70d5e).
UEFI OVMF pflash 4M, guest 3072 MB file-backed, smp 2, `-vga virtio`,
TCG tb-size=256, disco qcow2 20 GB vuoto attaccato (run combinata
boot+installazione via `scripts/autotest/install/run-install.sh`;
host MemAvailable ~1080 MB alla partenza). Diag+autotest iniettati
via NAT (http.server host → curl in Konsole guest, output su seriale):
**autotest 36 PASS, 0 FAIL, 3 WARN, 6 SKIP** (`summary.md`, parser
exit 0). Tempi TCG a host carico: non prestazioni reali.

## Tempi (t+ dall'avvio QEMU)

| t+ | Evento |
|---|---|
| ~10 s | Menu GRUB tema TushiOS, countdown 10 s (`shot-0010s-grub.png`) |
| ~60–180 s | **Splash Plymouth tema tushios visibile**: logo T, scritta TushiOS, barra di avanzamento (`shot-0060s-plymouth.png`, `shot-0180s-plymouth.png`) |
| 240–420 s | Nero (post-Plymouth, KWin/sessione in caricamento), nessun errore a schermo |
| ~510 s | Welcome su wallpaper |
| ~540 s | **Desktop completo**: pannello centrato, tray, orologio 00:44, icona installer (`shot-desktop-welcome.png`, `shot-desktop.png`) |
| ~600 s | Start con Super: **Preferiti popolati** (`shot-start-preferiti.png`) |
| ~900 s | Diag+autotest completati su seriale |
| ~1260 s | Calamares prima pagina, nuova QSS (`shot-calamares.png`) |
| ~1380 s | Chiusura pulita via monitor, nessun QEMU orfano, guest-ram.bin rimossa |

## Esiti punto per punto

- **Plymouth PASS**: splash visibile in initramfs/boot, tema
  `tushios` (default confermato in guest), cmdline con `splash`,
  journal `plymouth-start` 00:37:36 → `plymouth-quit` 00:39:01 senza
  errori. Resta il nero ~240–420 s dopo lo splash (caricamento
  sessione TCG): lo splash copre la prima fase, non tutto il boot.
- **Desktop PASS**: come run 03 (wallpaper, pannello Win11 centrato
  Start+Firefox+Dolphin+Discover+Konsole, tray, icona "Installa
  TushiOS" senza badge), welcome live corretta (kernel
  6.18.68-2-lts, RAM 2,8 GiB).
- **Start/Preferiti PASS (fix K2 verificato)**: 6 preferiti —
  Firefox, Dolphin, Discover, Konsole, LibreOffice, Impostazioni di
  sistema; in guest `favoritesPortedToKAstats=true` dopo l'import.
  Popup resta ancorato a sinistra dell'icona (noto, non configurabile).
- **kactivitymanagerd PASS (fix K2 verificato)**: un solo avvio
  (Starting 00:39:41 → Started 00:40:33), **nessun crash, nessun
  coredump** (`coredumpctl list` vuoto). Restano 2 warning portal
  D-Bus innocui nel journal utente.
- **Calamares PASS (apertura)**: `pkexec calamares` **senza
  password**, nuova QSS/palette: sidebar navy con logo T, passo
  "Benvenuto" evidenziato blu, "Informazioni su" ora leggibile
  (pill bianca, era basso contrasto in run 03), titolo "Benvenuto
  nel programma di installazione di TushiOS 0.1-alpha", lingua
  italiano (Italia), nessun avviso internet, bottone Avanti attivo
  (disco 20 GB rilevato). Finestra nera ~60 s durante il caricamento
  e riga Konsole `Error loading new keyboard description` (xkb):
  cosmetico, da tenere d'occhio sulla pagina Tastiera in ISO5.
  **Installazione NON avviata** (vedi sotto).
- **`systemctl --failed` PASS**: 0 unità sistema e 0 utente
  (BOOT-04 PASS in autotest).
- **Autotest live PASS**: 36 PASS / 0 FAIL / 3 WARN (SVC-04
  Bluetooth VM, SKEL-03 location pannello, SKEL-04 chiavi tema —
  gli stessi di run 03) / 6 SKIP INST. RAM usata 1356 MiB, zram
  1,4 GiB zstd.
- **Novità ISO4 in guest**: orca 51.2-1, kdeconnect 26.12.0-1,
  ttf-carlito, ttf-caladea, qt6-translations, plymouth
  26.134.222-3, calamares 3.4.3-1, tushios-calamares-config
  0.1.0-9, `tushios-update 0.1.1`; hardening spot: kptr_restrict=2,
  dmesg_restrict=1, tcp_syncookies=1, sshd PermitRootLogin no /
  PasswordAuthentication no. `lsblk`: vda 20G vuoto visto.

## Installazione: NON eseguita su ISO4 (B1 noto)

La run era partita come boot+installazione combinata. A desktop
verificato è arrivato lo STOP del coordinatore: audit Calamares
statico (commit 4388686, `docs/CALAMARES-AUDIT.md`) ha trovato B1
CRITICO — `/boot` nello squashfs ISO4 è vuota, unpackfs non copiava
il kernel, postinstall `mkinitcpio -P` destinato a fallire.
Installazione ISO4 quindi **non completata per B1 noto, fix in
4388686, da ritestare su ISO5**; non è un FAIL nuovo di questa run.
Calamares è stato solo aperto e chiuso (Alt+F4), disco qcow2
intatto (193 KiB). Variante LUKS/BIOS: non eseguita, stessa ragione
— va fatta su ISO5 dopo l'installazione base.
