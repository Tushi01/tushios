# tushios-windows-apps — Programmi Windows senza pensieri

Prototipo del supporto ai programmi Windows (.exe/.msi) di TushiOS,
pensato per chi arriva da Windows e non deve mai aprire un terminale né
vedere gergo tecnico: niente ambienti da configurare, niente pannelli di
impostazioni speciali, niente codici di errore. Dietro le quinte c'è
Wine; davanti, solo una finestra semplice in italiano.

## Il flusso per l'utente (tutto qui)

1. Scarica un programma dal sito ufficiale, come faceva su Windows.
2. Doppio clic sul file `.exe` o `.msi` in Scaricati.
3. La prima volta soltanto, un avviso breve: «I programmi Windows non
   sono controllati da TushiOS: installa solo programmi di cui ti fidi».
   Poi una finestra «Sto preparando il programma Windows…» e
   l'installer del programma, se ne ha uno.
4. Finito: icona vera nel menu Start e sul desktop, col nome del
   programma. Doppio clic e parte, come su Windows.
5. Per rimuoverlo: menu → **Programmi Windows** → seleziona → **Rimuovi**,
   oppure clic destro sulla sua voce nel menu Start → **Disinstalla**
   (conferma semplice; i documenti nelle cartelle personali restano).
   Reinstallare o aggiornare lo stesso programma riusa il suo ambiente:
   niente doppioni, dati e impostazioni restano.

La finestra **Programmi Windows** elenca i programmi installati con
icona, nome, data di installazione e dimensione, e offre **Avvia**,
**Rimuovi** e **Installa un programma Windows…** (scelta file .exe/.msi).
Nessun pannello di configurazione Wine è esposto, mai.

## Come funziona dentro (invisibile all'utente)

- **Un ambiente isolato per programma** in
  `~/.local/share/tushios-windows/prefixes/<nome>/`: se un programma si
  rompe o viene rimosso, gli altri non ne risentono. La rimozione
  cancella ambiente, icona nel menu e icona sul desktop, ed è tollerante
  se l'utente ha già cancellato qualcosa a mano.
- **Preparazione automatica e silenziosa** alla prima installazione di
  ogni programma: creazione dell'ambiente, caratteri di sistema
  (Liberation/DejaVu/Noto se presenti) copiati dentro, componenti
  grafici DXVK/VKD3D applicati **solo se già presenti sul sistema**
  (nessun download, nessuna domanda), componenti opzionali
  wine-mono/wine-gecko rilevati: se mancano vengono disattivati in
  silenzio così Wine non mostra le sue finestre tecniche di richiesta.
- **Installer veri e programmi portatili**: `.msi` via `msiexec /i`,
  `.exe` lanciato nel suo ambiente. A fine installer il programma viene
  rilevato, in ordine: scorciatoie create dall'installer (nome umano
  incluso), eseguibile in `Program Files`, eseguibile altrove in
  `drive_c` (installer moderni in `AppData` o `C:\NomeProgramma`;
  esclusi cartelle di sistema, disinstallatori e aiutanti), oppure —
  se l'installer non ha installato nulla e si è chiuso bene — il file
  stesso trattato come programma portatile. Le voci di menu le crea
  solo TushiOS (una per programma, con azione **Disinstalla**): quelle
  automatiche di Wine sono disattivate, niente doppioni.
- **Icona vera** estratta dall'eseguibile con `wrestool`/`icotool` se
  presenti (pacchetto `icoutils`), altrimenti icona generica di tema.
  Le icone vanno in `~/.local/share/applications/` (menu Start) e nella
  cartella desktop reale (`xdg-user-dir DESKTOP`, quindi anche
  «Scrivania»), eseguibili e marcate fidate con `gio` se disponibile.
- **Architettura a strati** (il database ricette è l'ultimo strato,
  non il sistema — obiezione di Mannadi, 2026-12-20: «non potrà mai
  essere grande abbastanza per tutti i programmi»): 1) **default
  intelligenti** per ogni programma (ambiente ben preparato: font,
  DXVK/VKD3D se presenti, mono/gecko); 2) **analisi statica** del file
  `.exe` in Python puro (header PE, DLL importate, .NET, tipo
  installer): le dipendenze note (DirectX, runtime Visual C++,
  Media Foundation…) vengono preparate da sole prima dell'avvio;
  3) **auto-guarigione**: se installazione o primo avvio falliscono
  per un componente mancante, il wrapper legge l'output, applica la
  correzione nota e riprova da solo (max 3 tentativi, mai lo stesso
  fix due volte), mostrando solo «Sto sistemando una dipendenza…»;
  4) **ricette curate** (`recipes.json`, dato versionato aggiornabile
  col pacchetto) solo per app popolari/problematiche, con **semaforo
  onesto**: verde solo se testata davvero da noi, giallo probabile,
  rosso impossibile per design (anti-cheat kernel, driver Windows,
  app ARM) con spiegazione semplice e alternativa suggerita — dialogo
  solo per giallo/rosso specifico, mai un blocco. La configurazione
  che ha funzionato viene ricordata localmente nel registro e riusata
  a reinstallazione/aggiornamento; niente viene inviato in rete.
  Dettagli, licenze delle fonti community e copertura attesa per
  strato in `docs/WINDOWS-APPS.md`.
- **Errori tradotti**: l'utente vede solo italiano umano con un'azione
  suggerita («L'installazione non è andata a buon fine. Riprova una
  volta: se succede ancora, scarica di nuovo il programma dal sito
  ufficiale…»). Dettagli tecnici e output completi finiscono solo in
  `~/.local/share/tushios-windows/logs/<nome>.log`, per l'assistenza.
- **Registro** `~/.local/share/tushios-windows/registry.json` con
  scritture atomiche; se corrotto viene messo da parte
  (`registry.json.corrupt-<data>`) e si riparte puliti, senza crash.
  Stesso programma reinstallato: stesso ambiente e stessa voce
  (aggiornamento); il suffisso `<nome>-2` compare solo se resta una
  cartella ambiente orfana senza voce di registro.

- **Supporto giochi avanzato (GE-Proton pinnato, S1)**: i giochi
  riconosciuti (nome, ricetta dedicata, Direct3D 11/12) si installano
  da soli in «modalità gioco»: GE-Proton11-19 (versione fissata e
  verificata con checksum; la 11-18, ritirata dal manutentore, non
  viene mai offerta né usata) scaricato una sola volta dal pulsante
  nella finestra (~600 MB, non sta nell'ISO) e avviato tramite
  `umu-launcher` dei repo ufficiali, nello stesso ambiente isolato
  per-gioco. DXVK/VKD3D-Proton sono già dentro GE-Proton: nessuna
  copia di sistema sopra. Se Steam è presente, la stessa copia viene
  collegata in `compatibilitytools.d` ed è selezionabile nei giochi
  Steam. Niente ProtonUp-Qt preinstallato (solo AUR/Flathub, scelte
  tecniche esposte): chi lo vuole lo trova in Discover. La casella
  nella finestra disattiva la modalità gioco per i nuovi giochi;
  cambiarla a un gioco già installato richiede rimozione e
  reinstallazione (ambienti con layout diverso, mai mescolati).

Comandi (per assistenza/script; l'utente usa il doppio clic):
`tushios-windows install <file.exe|.msi> [--yes] [--gioco|--normale]`,
`launch <nome>`, `remove <nome> [--yes]`, `list [--json]`,
`giochi stato|scarica|rimuovi`, `--check`, `--version`.
`--yes` salta finestra e conferme (test automatici e kit VM). Con
display disponibile, `install` apre la finestra di progresso e senza
comando si apre la finestra «Programmi Windows». Import Qt pigro come
`tushios-welcome`: `--check`/`--version`/`list` funzionano senza Qt.

Questa è **l'unica implementazione canonica** dei programmi Windows
(il prototipo logico `scripts/windows-apps/tushios-windows` è stato
rimosso il 2026-12-20 dopo averne portato qui le parti migliori:
azione Disinstalla, rilevamento fuori da Program Files, niente voci
menu di Wine, attesa/chiusura dell'ambiente, reinstallazione nello
stesso ambiente).

## Integrazione ISO (da fare, non in questo prototipo)

Decisione e passi esatti in `docs/WINDOWS-APPS.md` (Wine preinstallato,
set raccomandato, sostituzione di `tushios-exe-info` con l'handler di
questo pacchetto, 4 tipi MIME in `mimeapps.list`, gate test e2e VM):
quel documento è l'unica verità sull'integrazione, qui non si duplica.
Nel PKGBUILD Wine resta in `optdepends` finché l'integrazione non lo
preinstalla; se Wine manca, l'utente vede un messaggio umano («Il
supporto ai programmi Windows non è ancora pronto…»), mai un errore
tecnico.

## Limiti del prototipo

- **Non tutti i programmi Windows funzionano** con Wine (in particolare
  quelli con protezioni anti-cheat, driver o servizi di sistema): in
  quel caso l'utente riceve il messaggio tradotto, non una promessa.
  Nessuna garanzia antivirus: l'avviso di fiducia una tantum è l'unico
  presidio, volutamente leggero.
- Un solo eseguibile principale per programma: eventuali strumenti
  secondari installati dallo stesso installer non ricevono icone
  proprie (restano raggiungibili solo dal programma principale).
- Niente aggiornamenti automatici dei programmi Windows: si aggiorna
  come su Windows, dal programma stesso o reinstallando.
- I documenti creati dai programmi vivono dove l'utente li salva
  (le cartelle personali sono condivise); i dati interni al programma
  stanno nel suo ambiente isolato e spariscono con la rimozione.
- GUI verificata solo per compilazione in questo ambiente (PyQt6 non
  disponibile qui): screenshot e prova visiva da fare in VM.
- Test con Wine/umu finti (44 pass + 1 skip GUI senza PyQt6):
  `tests/test_windows_apps.py` — installazione .exe/.msi, prima
  preparazione, rilevamento (scorciatoia/Program Files/AppData/
  portatile), icone menu+desktop con azione Disinstalla, lancio,
  rimozione (anche con ambiente già cancellato a mano), errori
  tradotti senza gergo, reinstallazione nello stesso ambiente,
  registro corrotto, icona estratta e DXVK silenziosi, CLI con
  `--yes`; `tests/test_recipes.py` — semaforo (verde non testata
  declassata a gialla, rosso con alternativa, segnali da nome),
  matching ricette anche per hash SHA256, analisi statica su PE
  sintetici (import, .NET, firme installer, fallback su file rotti),
  azioni ricetta con consenso download e lista verbi chiusa,
  diagnosi log Wine e auto-guarigione con anti-loop e tetto
  tentativi; `tests/test_giochi.py` — pin GE-Proton11-19 e 11-18 mai
  offerta, download verificato con archivio finto, archivio corrotto/
  con traversal/versione ritirata scartato, collegamento Steam,
  installazione/avvio modalità gioco con umu finto, errori umani. Nessuna ricetta è `tested=true`: lo diventerà solo dopo
  verifica reale in VM.
  Prova con Wine vero e programmi reali: in VM, in integrazione.

## Test

```sh
python3 -m unittest discover -s tests -v
```
