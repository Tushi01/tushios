# Run boot-uefi-03 — 2026-12-19 23:41 CET → 2026-12-20 00:06 CET (terza ISO)

ISO `tushios-2026.12.19-x86_64.iso`, SHA256
`9e205338ccff5a236e3d537ce9e78213ac4e2f7aab3d96f40fe456c02a39755c`
verificato prima della run (HEAD 25d3f5a, calamares-config 0.1.0-4;
build in `test-evidence/build/mkarchiso-4.log`, verifica contenuto in
`iso-verify-3.txt`). UEFI OVMF pflash 4M, guest 3072 MB file-backed,
smp 2, `-vga virtio`, TCG tb-size=256, nessun disco. Autotest e
diagnosi iniettati via NAT (http.server host → curl in guest, output
su seriale): **autotest 36 PASS, 0 FAIL, 3 WARN, 6 SKIP**
(`summary.md`, parser exit 0).

## Tempi (TCG, host carico: non prestazioni reali)

| t+ | Evento |
|---|---|
| 7 s | Menu GRUB tema TushiOS, box a misura delle 4 voci (`shot-0007s.png`) |
| ~150 s | Fine countdown GRUB (dilatato dal carico host), kernel |
| 180 s | Nero pulito, **nessun errore fsck** (`shot-0180s.png`) |
| 240 s | Cursore su nero (KWin) |
| 420 s | Welcome su wallpaper (`shot-0420s.png`) |
| **480 s** | **Desktop completo: pannello Win11 centrato, tray, orologio, icona installer** (`shot-0480s.png`, `shot-desktop.png`) |
| ~660 s | Menu Start con Super (`shot-start-super.png`) |
| ~1480 s | Chiusura pulita via monitor, nessun QEMU orfano, RAM file-backed cancellata |

## Giudizio visivo / interazione (da prodotto)

- **GRUB (B-02 PASS)**: box menu ora a misura (216px), niente vuoto
  eccessivo sotto le voci, countdown/footer italiani, nessun tofu.
- **Boot (B-04 PASS)**: nessun `ERROR: device '' not found. Skipping
  fsck.` in nessuno screenshot, nero pulito fino a KWin. Resta il nero
  lungo senza splash (Plymouth rinviato, noto).
- **Desktop (B-01 PASS, prima volta visto)**: wallpaper TushiOS,
  pannello basso chiaro flottante con angoli arrotondati, gruppo
  centrato Start (logo T) + Firefox + Dolphin + Discover + Konsole
  (centro gruppo ~629px su 1280: centrato), tray a destra con icone
  monocromatiche, orologio 23:51 + data 19/12/26, show-desktop.
  Icona desktop "Installa TushiOS" in alto a sinistra, logo T,
  **nessun badge "!"**. Nessuna sovrapposizione. Appunti minori:
  icona Dolphin = cartella blu generica, icone tray piccole/grigie,
  volume con slash (VM senza audio, atteso).
- **Start**: si apre con Super, italiano (Preferiti, Tutte le
  applicazioni, categorie, Cerca..., Sospendi/Riavvia/Spegni/Sessione),
  utente "TushiOS Live". Appunti: il popup e' spostato a sinistra
  rispetto al gruppo centrato (non centrato sullo schermo come Win11)
  e il pannello **Preferiti e' vuoto** (griglia bianca): da popolare
  in skel (kickoff favorites).
- **Calamares (B-10 PASS)**: `pkexec calamares` (stesso Exec
  dell'icona) **senza nessuna richiesta password**. Prima pagina:
  sidebar navy #102f4d con passo corrente blu, titolo "Benvenuto nel
  programma di installazione di TushiOS 0.1" (niente parola
  Calamares), **nessun avviso internet**, requisiti rossi attesi
  senza disco, lingua italiano (Italia). Appunto minore: "Informazioni
  su" in fondo alla sidebar scuro su navy, basso contrasto. Chiuso
  con Alt+F4, nessuna installazione tentata.

## Diagnosi guest (seriale, diag03)

- `systemctl --failed` e `--user --failed`: **0 unita'** (B-07 PASS).
- Journal utente: **nessuna riga** "Aborting shell load" / applet
  error / start timeout (B-01/B-09 PASS in questa run: ksplash e
  powerdevil senza timeout, powerdevil attivo).
- Ordering: plasmashell attivo 23:45:33, kactivitymanagerd attivo
  23:45:53. Attenzione, residuo: il **primo** avvio di
  kactivitymanagerd da graphical-session-pre (23:44:49, prima di
  KWin/WAYLAND_DISPLAY) e' **crashata** (Qt platform plugin wayland
  non caricabile, coredump), poi systemd lo ha riavviato e la shell
  ha caricato regolarmente. Da prodotto: il crash+restart funziona
  ma sporca il journal e consuma tempo in TCG; valutare
  `After=plasma-kwin_wayland.service` o QT_QPA_PLATFORM=offscreen
  per il demone, o togliere l'avvio precoce tenendo Wants+After di
  plasmashell (che da solo basta a ordinare).
- Launcher: `-rwxr-xr-x` (B-08 PASS), Icon=tushios, Exec=pkexec
  calamares. `/etc/os-release` pulito, solo campi prodotto.
- `pkaction io.calamares.calamares.pkexec.run` esiste; regola live
  non leggibile da utente (permessi), verificata nell'ISO
  (iso-verify-3.txt) e dal comportamento pkexec senza password.
- HOOKS live senza fsck confermati in guest; appletsrc in home con
  `Image=file:///usr/share/backgrounds/tushios/default.png` e
  activityId stabile f4101a54... conservati dopo la riscrittura
  Plasma (SKEL-02 PASS in autotest, era WARN in run 02).
- RAM usata 1517 MB con Konsole, zram0 zstd 1,4 GB attiva.
- Autotest WARN: SVC-04 Bluetooth (atteso in VM), SKEL-03 location
  non letta dal parser (manuale: pannello basso visibile), SKEL-04
  kdeglobals (manuale run 02: Papirus presente, manca la chiave
  ColorScheme cercata dal controllo).
