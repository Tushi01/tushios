# TushiOS Assistant leggero (I3) — «Configura il tuo PC»

Evoluzione della finestra di benvenuto (`packages/tushios-welcome`,
0.3.0), **non** un'app separata e **non** un wizard: una scheda
«Configura il tuo PC» (prima della griglia, in live e su installato)
apre una finestra **saltabile** («Salta per ora», Esc/chiusura in
qualsiasi momento, nulla resta a metà) e **richiamabile**
(`tushios-welcome --assistant` la apre subito sopra il Benvenuto).
Il primo avvio non viene bloccato: l'autostart resta quello di prima
(live sempre, installato una volta).

## Cosa fa

Al clic, rilevamento **solo in lettura** — niente shell, timeout 2 s
per sonda, sonde in parallelo:

| Sonda | Ricava |
|---|---|
| `lspci` (pciutils, in ISO) | GPU (VGA/3D/Display) e Wi-Fi (Network controller; Ethernet escluso), vendor classificato |
| `lsusb` (usbutils, in ISO) | periferiche USB collegate (root hub esclusi) |
| `lpstat -p` (cups, in ISO) | stampanti configurate; «No destinations» = nessuna |

Ogni voce ha stato `ok` / `nessuna` / `sconosciuto`: strumento
assente, timeout o errore = **sconosciuto**, mai spacciato per
assente e mai un falso allarme. I suggerimenti sono una funzione
pura (`assistant_suggestions`) testata con mock di lspci/lsusb/lpstat.

## Regole di prudenza (driver e installazioni)

- **Nessuna installazione silenziosa, mai.** L'Assistant apre
  strumenti esistenti o spiega; installare resta un atto esplicito.
- **NVIDIA** (solo installato): dialog esistente — spiega che i
  driver liberi bastano; installazione **guidata** via helper pkexec
  con allowlist (`tushios-driver-helper install nvidia`: snapshot pre
  verificato se snapper è configurato, `pacman -Syu` completo, verifica
  post, via di fuga GRUB/snapshot). Mai un `sudo pacman` da incollare
  (ISO13 G4). In live rimanda a dopo l'installazione.
- **Wi-Fi Broadcom** (solo installato): se si connette già, «non fare
  nulla». Solo se non si connette mai, dialog opt-in con la stessa
  installazione guidata (`install broadcom`). AMD/Intel e Wi-Fi non-Broadcom: «già a posto», nessun
  driver proposto.
- **Stampanti guidate**: apre il modulo Stampanti KDE
  (`systemsettings kcm_printer_manager`, print-manager in ISO);
  fallback `system-config-printer`, poi interfaccia web CUPS
  (`http://localhost:631`) con istruzioni. Niente driver cercati
  sul web: la maggior parte è driverless/IPP.
- **App suggerite 1-click**: Thunderbird, Signal, OBS Studio,
  Discord — un pulsante per app apre la sua pagina in Discover
  (`plasma-discover appstream://<id>`, backend Flatpak/Flathub
  esistente); l'installazione si conferma lì. Discover assente →
  dialog onesto esistente, niente installazioni dal browser.
- **Backup**: riusa la scheda kup esistente (o copia manuale Dolphin
  se kup manca), con la distinzione snapshot≠backup file.
- **Aggiornamenti/ripristino**: link all'updater esistente
  (`tushios-update --apply --pause` in Konsole, snapshot automatico)
  e pulsante «Ripristino e snapshot» che apre `tushios-recovery` se
  presente, altrimenti Btrfs Assistant, altrimenti spiega la via
  GRUB. Nessuna logica duplicata di recovery/updater.
- **In live**: verifica hardware utile prima di installare; driver,
  backup e aggiornamenti rimandano esplicitamente a dopo
  l'installazione.

`--check` stampa anche fotografia hardware e titoli dei
suggerimenti (con `(opt-in)` dove serve), utile in debug/CI.

## Test (host, 2026-12-20)

`python3 -m unittest discover -s tests -v` in
`packages/tushios-welcome`: **49 test, 35 ok, 14 GUI saltati**
(PyQt6 assente sull'host). Nuovi: parsing lspci (NVIDIA+Intel ibrido,
Broadcom, Ethernet/audio esclusi), lsusb (root hub escluso), lpstat
(configurata/nessuna/errore), strumenti assenti e timeout →
sconosciuto, suggerimenti (opt-in NVIDIA/Broadcom con snapshot,
AMD/Intel nessun driver, live senza azioni rischiose, sconosciuto
senza opt-in), controllo statico che i comandi `pacman` non passino
mai a launch/avvia e che non ci sia `shell=True`. Scenari GUI
Assistant (installato/live, «Salta per ora», zero avvii all'apertura)
aggiunti ma **da eseguire dove c'è PyQt6**. `--check` sull'host:
tutti gli strumenti assenti → tutto `sconosciuto`, nessun crash.

## Gate hardware/VM (non verificato qui)

- GUI reale (PyQt6/Plasma): layout dialog, griglia 9 schede a
  800×600 e 1280×720, screenshot.
- Id KCM stampanti `kcm_printer_manager` e apertura su print-manager
  reale; aggiunta stampante vera (USB e Wi-Fi/IPP) via CUPS.
- `appstream://` in Discover: la pagina dell'app giusta si apre per
  i 4 id suggeriti (e con Flathub non ancora pronto).
- Hardware vero: GPU NVIDIA (ibrida inclusa), Wi-Fi Broadcom che non
  si connette (comando wl + snapshot + reboot), periferiche USB.
- `tushios-recovery` presente: il pulsante lo apre davvero.
