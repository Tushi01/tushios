# Run boot-uefi-02 — 2026-12-19 21:40–22:37 CET (seconda ISO)

ISO `tushios-2026.12.19-x86_64.iso`, SHA256
`256132af18cbf52defa7bdc91bf6748741910457ab079afe9eefedc4a540b5fa`
verificato prima della run (HEAD 6cbf450). UEFI OVMF pflash 4M, guest
3072 MB file-backed, smp 2, `-vga virtio`, TCG tb-size=256, nessun disco.
Autotest iniettato via rete NAT: host `python3 -m http.server` su
scripts/autotest, guest `curl http://10.0.2.2:18080/a.sh` (funziona),
eseguito con `--wait 0 --serial /dev/ttyS0`: **35 PASS, 0 FAIL, 4 WARN,
6 SKIP** (`summary.md`, parser exit 0). Diagnosi extra via Konsole/sendkey
e script serviti via HTTP, output su seriale (`serial.log`).

## Tempi (TCG, non prestazioni reali)

| t+ | Evento |
|---|---|
| 7 s | Menu GRUB con tema nuovo (`shot-0007s.png`) |
| 50–180 s | `ERROR: device '' not found. Skipping fsck.` a schermo (`shot-0060s.png`) |
| 240 s | Nero pulito, niente `[DEPEND] Kernel Core Pattern Register` (`shot-0240s.png`) |
| 360 s | Cursore su nero (KWin in avvio) |
| 480 s | Ancora nero |
| **540 s** | **Welcome aperta su sfondo nero, nessun pannello** (`shot-0540s.png`) |
| ~660 s | Konsole via Ctrl+Alt+T (`shot-konsole1.png`) |
| 3437 s | Chiusura pulita via monitor, nessun QEMU orfano, RAM file-backed cancellata |

## Giudizio visivo / interazione

- **GRUB (B-02 PASS)**: tema vero, wallpaper TushiOS, titolo e voci in
  italiano ("Avvia TushiOS - prova e installa", "Opzioni avanzate",
  "Riavvia", "Spegni"), countdown e footer in italiano, nessun tofu.
  Da prodotto. Unico appunto: il box menu è molto più alto delle 4 voci
  (spazio vuoto sotto), ma è pulito.
- **Boot (B-04 parziale)**: l'errore coredump `[DEPEND]` è sparito, ma
  `ERROR: device '' not found. Skipping fsck.` è **ancora a schermo**
  da t+50 s a t+180 s, nonostante `fsck.mode=skip` presente in
  `/proc/cmdline` (verificato in guest): quel parametro non silenzia
  l'hook fsck di mkinitcpio. Poi nero lungo senza splash.
- **Desktop (B-01 ancora FAIL, causa nuova)**: niente applet error, ma
  niente wallpaper, pannello, Start, tray, orologio o icone: la welcome
  galleggia su nero (`shot-desktop-stock.png`). Tasto Super: nessun menu
  (`shot-start-super.png`). Nel journal utente:
  `plasmashell: Aborting shell load: The activity manager daemon
  (kactivitymanagerd) is not running.` (21:45:48; kactivitymanagerd
  "Started" alle 21:45:52, 4 s dopo). plasmashell resta attivo ma non
  carica la shell e consuma ~1 core (22 min CPU in 26 min wall).
  Riavvio manuale di plasmashell a demone attivo: dopo ~3 min ancora
  nero (`shot-shell-restart2.png`), CPU di nuovo ~97%. La config in home
  è quella giusta per il pannello (`org.kde.panel`, `location=4`,
  kickoff `icon=tushios`, icontasks firefox/dolphin/discover/konsole,
  tray annidata, digitalclock, showdesktop: dump in `serial.log`), ma
  Plasma ha riscritto il containment desktop (id 23, activityId UUID,
  **nessuna sezione wallpaper `Image=`**: skel aveva activityId vuoto +
  `Image=file:///usr/share/backgrounds/tushios/default.png`, persa).
  Quindi il layout Win11 centrato non è mai stato visto: non giudicabile
  centraggio/sovrapposizioni finché la shell non carica.
- **Welcome**: ben fatta, italiano, badge SESSIONE LIVE, kernel
  6.18.68-2-lts, RAM 2.8 GiB. Click mouse via monitor su "Chiudi" non
  ha chiuso (coordinate tablet inaffidabili, già noto dalla run 01:
  non è un giudizio sul prodotto).
- **Dolphin**: aperto da Konsole, finestra in ~70 s TCG, UI italiana
  (`shot-dolphin1.png`). Home con sole cartelle Progetti e Desktop
  (Documenti/Scaricati/ecc. in sidebar ma non in home).
- **Firefox**: aperto da Konsole, finestra dopo ~180 s TCG, UI italiana
  ("Nuova scheda"), tab portal-detection con avviso rete in italiano
  (NAT QEMU "limited", atteso) (`shot-firefox3.png`).
- **Calamares** (stesso Exec del launcher, `pkexec calamares`):
  **chiede la password** (`shot-calamares2.png`, testo principale in
  inglese "Authentication is required to run the installation program"),
  nonostante la regola live 49-tushios-live.rules presente in guest e
  sessione locale attiva; password vuota + Invio funziona. Prima pagina
  con branding TushiOS (logo, italiano, lingua italiano (Italia)),
  requisiti rossi attesi senza disco ("Non ci sono partizioni",
  "almeno 12 GiB") e avviso "Il sistema non è connesso a internet"
  nonostante NAT attiva (`shot-calamares3.png`). Sidebar nera, titolo
  "Benvenuto nel programma di installazione Calamares di TushiOS 0.1"
  (parola Calamares da togliere). Chiuso con Annulla, nessuna
  installazione tentata.

## Diagnosi guest (seriale)

- `systemctl --failed`: **0 unità** (B-07 PASS; autotest BOOT-04 PASS).
- Autotest WARN: SVC-04 Bluetooth (atteso in QEMU), SKEL-02 wallpaper
  `Image=` assente, SKEL-03 location non letta dal parser (manuale:
  pannello location=4, desktop location=0), SKEL-04 kdeglobals
  (manuale: `Theme=Papirus` presente, `Name=Breeze Light`, manca la
  chiave `ColorScheme=BreezeLight` cercata dal controllo).
- RAM usata 1238 MiB, zram0 zstd 1.4 G attiva, rete 10.0.2.15/24,
  ufw deny incoming, Flathub presente, PipeWire attivo.
- `~/Desktop/installa-tushios.desktop`: `Icon=tushios`,
  `Exec=pkexec calamares`, ma permessi **-rw-r--r-- (non eseguibile)**:
  badge "!" quasi certo quando il desktop si vedrà (B-08 parziale).
- `/etc/os-release`: commenti interni QA ancora presenti (B-08 aperto).
- Journal: `plasma-ksplash.service` e `plasma-powerdevil.service`
  start timeout in TCG (B-09 parziale: drop-in TimeoutStartSec presente
  per plasmashell, che infatti è partito in 54 s); errori RTKit/bluez
  attesi in VM.
