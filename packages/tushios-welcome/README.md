# tushios-welcome

Benvenuto e **Centro di controllo** di TushiOS (0.4.0, ISO13 G4): le prime
azioni per chi arriva da Windows e, riaperto dal menu sul sistema
installato, l'hub di stato/gestione del PC — sezioni Sistema, Prestazioni,
Gaming, Manutenzione, Aspetto, Sicurezza e Recovery che mostrano stato vero
(report Smart Update, spazio, RAM) e lanciano gli strumenti esistenti,
senza terminale e senza un secondo Impostazioni KDE. Primo avvio e live
restano il Benvenuto (`--welcome` lo forza, `--control` forza l'hub).
Manutenzione in sola lettura anche da CLI: `--maintenance` e
`--status-json` (JSON). In italiano, con l'identità visiva di TushiOS (gradiente
ciano → blu → viola da `tushios-branding/branding/palette.json`, logo,
font Inter se presente) e schede cliccabili grandi e leggibili.

## Scelta tecnologica: Python + PyQt6

Valutate due opzioni:

| | Python + PyQt6 (scelta) | HTML locale + `xdg-open` |
|---|---|---|
| Peso in ISO | `python-pyqt6` aggiunge poco: KDE Plasma porta già Qt6 (`qt6-base` ecc.), resta solo il binding Python | quasi zero |
| Aspetto | finestra nativa, si comporta come un'app | si apre nel browser: sembra una pagina web, scheda tra le altre |
| Azioni | avvia programmi (`pkexec calamares`, `tushios-update`, Discover) in modo diretto e controllato | da HTML non si possono avviare programmi locali senza trucchi fragili (protocol handler, server locale) |
| Robustezza | un solo file Python, nessuna dipendenza da browser/JS | dipende dal browser predefinito e dalla sua configurazione |

Conclusione: **PyQt6**, perché le azioni locali sono il cuore dell'app e Qt6 è
già nell'ISO per Plasma. L'import di Qt è *pigro* (solo per la GUI): così
`--check` e `--version` funzionano anche senza Qt e senza display, utili in
CI e in debug. Se Qt manca, la GUI esce con codice 2 e un messaggio chiaro
invece di un traceback.

## Aspetto e comportamento

- **Intestazione brandizzata**: gradiente ufficiale, logo TushiOS (icona di
  tema `tushios`, con fallback grafico se il branding manca), titolo e
  sottotitolo diversi tra live ("il disco non viene toccato") e installato
  ("Familiare come Windows, libero come Linux"). In live un badge
  "SESSIONE LIVE" chiarisce subito la modalità.
- **Schede-azione**: icona in chip colorato, titolo, descrizione e freccia;
  stati hover/pressed/focus da tastiera, nomi accessibili per screen reader.
  **Installa TushiOS** (solo live) è la scheda primaria a gradiente, più
  grande delle altre.
- Finestra 900×690 centrata: interamente visibile già a 1280×720, con le
  azioni secondarie in griglia 3 righe in live e 5 righe sul sistema
  installato (9 schede, «Aiuto e primi passi» a tutta larghezza)
  e un suggerimento in fondo; a
  dimensioni minori (minimo 720×560) le schede scorrono invece di
  schiacciarsi o tagliare il testo, e un tetto di 1024×790 evita che
  massimizzata su schermi grandi resti mezza vuota. Le schede si
  allungano per riempire il corpo in entrambe le modalità. I testi
  lunghi vanno a capo. Verifica visiva con screenshot reali in
  `docs/test-evidence/welcome/`.
- Font **Inter** se installato, altrimenti Noto Sans / DejaVu Sans. La
  dimensione testo scelta dall'utente in KDE (testo grande) viene
  rispettata: foglio di stile e finestra scalano di conseguenza.
  Una sola istanza alla volta; Esc/Ctrl+Q chiudono da tastiera.

## Funzioni

- Rilevamento **live vs installato**: solo segnali di avvio (presenza di
  `/run/archiso`, parametri kernel `archisobasedir`/`archisolabel`).
  Mai il nome utente: un utente installato chiamato `tushios` non è la
  live.
- **Installa TushiOS** (solo in live): avvia `pkexec calamares`
  (fallback senza pkexec se assente; avviso se Calamares manca). Doppio
  clic e installer già aperto non avviano una seconda copia; se un
  programma avviato si chiude subito con errore, la finestra lo dice
  invece di restare in silenzio.
- **Aggiorna il sistema**: sul sistema installato avvia
  `konsole -e tushios-update --apply` (pacchetto `tushios-updater`): serve
  un terminale vero per vedere avanzamento e domande di pacman. Avviso
  chiaro se mancano `tushios-update` o Konsole. **In live** spiega invece
  che gli aggiornamenti si installano dopo l'installazione (aggiornare la
  sessione live non avrebbe senso: non resterebbe salvato nulla).
- **Installa app**: apre Discover (`plasma-discover`). Se Discover manca
  spiega la situazione e offre il catalogo Flathub solo per guardare:
  niente installazioni dal browser, stile installer Windows.
- **Wi-Fi e rete** (entrambe le modalità): apre le impostazioni di rete
  (`systemsettings kcm_networkmanagement`); senza rete niente
  aggiornamenti né app, ed è la prima cosa da provare in live.
- **Impostazioni** (solo installato): apre le Impostazioni di sistema.
- **Proteggi i tuoi file** (solo installato, da pkgrel 6 / ISO6): la
  scheda dice in chiaro che lo snapshot salva il sistema, non i file
  dell'utente, e apre il modulo Backup di KDE (`systemsettings
  kcm_kup`, pacchetto `kup` — id KCM ed etichetta italiana da
  verificare in VM sull'ISO6). Se kup manca (ISO5 o rimosso) mostra un
  dialog onesto con la copia manuale via Dolphin su disco esterno,
  niente crash e niente Impostazioni a vuoto. Doppio clic protetto
  come le altre azioni.
- **Avviso app non pronte** (solo installato, da pkgrel 6 / ISO6): se
  Flathub non è ancora configurato (stamp firstboot
  `/var/lib/tushios/flathub-done` assente e remote assente in
  `flatpak remotes --system`, controllo asincrono con timeout 3 s che
  non blocca mai la GUI) compare un banner ambra: «Le app non sono
  ancora pronte: connettiti a internet, ci pensa TushiOS», con
  pulsante «Connettiti al Wi-Fi» e «Ho capito» per nasconderlo.
  Niente pulsante systemctl: il retry è già automatico (dispatcher
  NetworkManager + timer ogni 30 min) e avviare il servizio a mano
  chiederebbe la password di amministratore senza beneficio. In
  live, con Flathub pronto o con controllo non riuscito (flatpak
  assente/timeout) nessun avviso: mai falsi allarmi; se l'utente ha
  rimosso il remote a mano dopo il firstboot, la sua scelta è
  rispettata.
- **Driver NVIDIA opzionali**: rileva la scheda e la sua **generazione**
  con `lspci` (codename chip GM/GP/TU/GA/AD/GB…, distinguendo "assente"
  da "non riesco a verificare"). L'installazione **guidata** (helper
  pkexec `tushios-driver-helper`, allowlist chiusa, snapshot pre
  verificato se snapper è configurato, `pacman -Syu` completo, verifica
  post; mai più un `sudo pacman` da copiare/incollare) si propone
  **solo a GPU verificate Turing+** (GTX 16xx, RTX
  20xx+): `nvidia-open` su Maxwell/Pascal/Volta (es. GeForce 920MX
  dell'ASUS X541U) non si carica e lascerebbe il PC senza grafica. Lì
  (e a generazione non verificata) la finestra dice che resta
  **nouveau** (incluso, consigliato) e nomina solo con avvisi il legacy
  proprietario AUR (`nvidia-580xx-dkms` Maxwell/Pascal/Volta,
  `nvidia-470xx-dkms` Kepler non più supportato; non ufficiale, DKMS,
  snapshot prima). In live niente installazione driver (sparirebbe al
  riavvio). **Non installa nulla da solo.**
- **Configura il tuo PC** (Assistant leggero I3, entrambe le modalità,
  da 0.3.0): finestra saltabile e richiamabile (`--assistant`), non un
  wizard. Rilevamento solo in lettura (`lspci`/`lsusb`/`lpstat -p`,
  timeout 2 s, fallback «sconosciuto») di GPU, Wi-Fi, stampanti CUPS e
  periferiche USB; suggerimenti prudenti: driver NVIDIA/Broadcom solo
  opt-in con installazione driver guidata via helper, stampanti
  via modulo KDE/CUPS, app suggerite con un clic alla pagina Discover
  (`appstream://`), backup kup e link aggiornamenti/ripristino
  esistenti. Dettaglio e gate in `docs/ASSISTANT.md`.
- **Aiuto e primi passi**: finestra "Primi passi in TushiOS" con la mappa
  Windows → TushiOS (Start, Esplora file/Dolphin, Store/Discover,
  Impostazioni, Wi-Fi, Windows Update/snapshot, programmi .exe,
  scorciatoie) e pulsante verso
  l'Arch Wiki in italiano.
- Info sistema in basso: modalità, kernel, RAM (da `/proc/meminfo`),
  architettura.

## Avvio automatico

Il pacchetto installa `/etc/xdg/autostart/tushios-welcome.desktop` con
`Exec=tushios-welcome --autostart` (`X-KDE-autostart-after=panel`).
La welcome non deve mai bloccare la sessione: in autostart aspetta
**25 s in live / 8 s installato prima di creare la finestra Qt**
(desktop/pannello assestati, nessuna contesa con plasmashell/KWin ai
primi frame), si mostra **una sola volta per sessione** (stamp in
`XDG_RUNTIME_DIR` con `XDG_SESSION_ID`: se crasha e l'autostart viene
rieseguito non entra in loop; da menu resta sempre apribile), cattura
le eccezioni degli slot Qt senza abortire e in autostart esce in
silenzio (rc 0) se la GUI non parte. Le sonde hardware girano solo al
clic, in parallelo e con timeout 2 s (`lspci`/`lsusb`/`lpstat`;
Flathub asincrono con timeout 3 s): mai all'avvio, mai senza timeout.

- **in live** la finestra si mostra **sempre** (è da lì che si installa);
  la checkbox "Non mostrare più" non compare, perché in live non avrebbe
  effetto;
- **sul sistema installato** si mostra **una sola volta**, al primo
  accesso: appena la finestra compare crea
  `~/.config/tushios/welcome-done` (rispetta `XDG_CONFIG_HOME` assoluto)
  e agli
  accessi successivi `--autostart` esce in silenzio. Chi vuole rivederla
  all'avvio successivo toglie la spunta da "Non mostrare più all'avvio"
  (il file viene rimosso); dal menu la si può sempre riaprire a mano.

## Uso da riga di comando (solo per test/debug)

```sh
tushios-welcome            # finestra grafica
tushios-welcome --assistant # apri subito «Configura il tuo PC»
tushios-welcome --check    # diagnostica testuale, niente GUI
tushios-welcome --version
```

`--check` stampa modalità, kernel, RAM, presenza di PyQt6/display e dei
programmi esterni (calamares, pkexec, tushios-update, konsole,
plasma-discover, systemsettings, lspci, flatpak, kup-daemon, dolphin),
più stato kup e Flathub (pronto / non-pronto / sconosciuto) e
fotografia hardware Assistant con i titoli dei suggerimenti.

## Test

```sh
python3 -m unittest discover -s tests -v
```

Logica (live/installato, XDG, parsing lspci, processi, presenza kup,
stato Flathub con mock) senza Qt; con PyQt6 disponibile anche la GUI
offscreen (schede per modalità, doppio clic, avvio automatico
una-tantum, scheda backup e kup assente, banner Flathub ok/ko/live,
geometria griglia a 800×600 senza sovrapposizioni), un sottoprocesso
per scenario.

## Dipendenze

- Obbligatorie: `python`, `python-pyqt6`.
- Opzionali (`optdepends`, l'app degrada con avvisi chiari se mancano):
  `calamares` (installazione da live), `discover` (installazione app,
  con backend Flatpak/Flathub), `tushios-updater` (fornisce
  `tushios-update`), `konsole` (terminale in cui gira l'aggiornamento),
  `tushios-branding` (icona `tushios` usata dai file `.desktop` e
  nell'intestazione; senza branding si vede un monogramma "T").

## File installati

- `/usr/bin/tushios-welcome`
- `/usr/share/applications/tushios-welcome.desktop`
- `/etc/xdg/autostart/tushios-welcome.desktop`
- `/usr/share/doc/tushios-welcome/README.md`

## Build

```sh
makepkg -si   # in questa cartella, su Arch
```

I `sha256sums` nel PKGBUILD vanno rigenerati (`updpkgsums`) a ogni modifica
dei file sorgente.
