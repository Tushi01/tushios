# Polish welcome app (workstream D3) — 2026-12-19

## ✅ Verifica runtime e screenshot eseguiti (workstream D3b)

Il polish D3 qui sotto era frutto di lettura integrale del codice e
revisione statica: l'esecuzione era bloccata in attesa di approvazione.
Mannadi ha poi autorizzato esplicitamente esecuzione e test in
profondità ("testa pure la distro in profondità e applica tutti i try
and error che vuoi"), e la verifica visiva è stata fatta davvero:
screenshot reali PyQt6 offscreen guardati uno per uno, difetti
corretti e ri-renderizzati, test autostart eseguiti. Esiti completi
in fondo a questo documento e in `docs/test-evidence/welcome/`.

## Problemi trovati nella 0.1.0 (analisi statica)

1. **Nessuna identità visiva**: finestra grigia di default, niente logo,
   niente palette TushiOS, niente font Inter; pulsante primario con
   colore di sistema (`palette(highlight)`).
2. **Card piatte**: `QPushButton` con testo su due righe stessa
   dimensione/peso, nessun hover/focus personalizzato, glifi decorativi
   (⬇ ⟳ ▦ ◈) a rischio tofu a seconda del font.
3. **Italiano con apostrofi ASCII** al posto degli accenti
   ("modalita'", "piu'", "gia'", "e'") in tutta l'interfaccia.
4. **Autostart sbagliato rispetto alla specifica**: sul sistema
   installato la finestra ricompariva a *ogni* login finché l'utente non
   spuntava "Non mostrare più". La specifica chiede: una volta sola.
5. **Checkbox inutile in live**: "Non mostrare più all'avvio" in live non
   ha effetto (in live si mostra sempre, home effimera) ma veniva
   mostrata lo stesso.
6. **"Aggiorna il sistema" fuorviante in live**: avviava davvero
   `tushios-update --apply` nella sessione live, dove gli aggiornamenti
   non restano salvati.
7. **Aiuto = solo link alla wiki**: nessun orientamento per chi arriva
   da Windows (Start, file, store, update).
8. **Layout fragile**: 5 card a tutta larghezza in 780×580 senza area di
   scorrimento; a finestra minima (640×480) i testi si schiacciavano;
   riga info sistema senza a-capo, a rischio overflow.

## Modifiche (0.2.0)

Solo in `packages/tushios-welcome/**` (+ questo report e la cartella
evidenze). Nessun commit.

### `tushios-welcome.py` (riscritto nella parte GUI, azioni invariate)

- **Header brandizzato**: gradiente ufficiale ciano `#22D3EE` → blu
  `#2563EB` → viola `#7C3AED` (da `branding/palette.json`), logo da icona
  di tema `tushios` con fallback monogramma "T", titolo 30px, sottotitolo
  diverso live/installato, badge "SESSIONE LIVE" in live.
- **Font Inter** se installato, altrimenti Noto Sans / DejaVu Sans
  (scelta esplicita via `QFontDatabase`, mai fallback casuale).
- **Card vere**: chip icona colorato (tinte della palette), titolo 16px
  bold, descrizione 13px attenuata, freccia `›`; stati hover/pressed/
  focus (anello viola per la tastiera), nomi/descrizioni accessibili.
  **Installa TushiOS** primaria a gradiente, più alta, solo in live.
- **Griglia 2×2** per Aggiorna / Installa app / Driver / Aiuto: tutto
  visibile senza scorrere a 1280×720. Finestra 900×660 centrata
  (sta nei 720p con taskbar), minimo 720×560 con area di scorrimento
  che impedisce schiacciamenti/tagli.
- **Banner suggerimento** in fondo al corpo: in live rassicura che il
  sistema di prima resta intatto; da installato spiega la ricerca con
  tasto Windows.
- **Dialog "Primi passi in TushiOS"** (pulsante Aiuto): mappa
  Windows → TushiOS (Start, Esplora file/Dolphin, Store/Discover,
  Impostazioni, Windows Update/snapshot, scorciatoie) + pulsante Arch
  Wiki italiano.
- **Aggiorna in live** spiega perché gli aggiornamenti arrivano dopo
  l'installazione, invece di avviare l'updater nella sessione live.
- **Autostart corretto**: `--autostart` su sistema installato mostra la
  finestra **una sola volta** (crea subito `welcome-done`; togliendo la
  spunta la si rivede al prossimo accesso). In live sempre, e lì la
  checkbox è sostituita da una nota esplicativa.
- **Italiano corretto** ovunque (accenti veri, «virgolette»), testi più
  accoglienti per ex-Windows, descrizioni card accorciate per non
  andare a capo male nella griglia.
- Icona finestra da tema; info sistema con a-capo; dialoghi con sfondo
  coerente anche su tema Plasma scuro (testo scuro su chiaro forzato).

### Altri file

- `README.md`: documentati aspetto, griglia, dialog primi passi,
  semantica autostart "una volta", comportamento Aggiorna in live.
- `tushios-welcome.desktop`: commento/keyword aggiornati
  (driver, discover, primi passi).
- `tushios-welcome-autostart.desktop`: commento allineato alla nuova
  semantica.
- `PKGBUILD`: `pkgver` 0.1.0 → **0.2.0**, `sha256sums` rigenerati su
  tutti e quattro i sorgenti (valori finali dopo D3b: py
  `055f7da2…`, desktop `21128f39…`, autostart `56c9c864…`, README
  `a069f0a6…`).

## Verifica D3b (2026-12-19) — eseguita, difetti trovati e corretti

Metodo: venv `/tmp` con PyQt6, `QT_QPA_PLATFORM=offscreen`, harness
usa-e-getta che importa il modulo, forza live/installato (monkeypatch
`is_live`), simula il branding installato (`ICON_PATHS` → logo in
`packages/tushios-branding/assets/`), intercetta `exec()` e fa
`grab()`. Font Inter installato sull'host come sulla ISO
(`inter-font` è in `iso/packages.x86_64`). PNG finali e procedura in
`docs/test-evidence/welcome/`; gli screenshot "prima" 0.1.0 non sono
riproducibili (nessun commit git, sorgente 0.1.0 non più su disco).

### Difetti visti negli screenshot e corretti nel codice

1. **Dialog Primi passi rotto visivamente**: lastra grigia di sfondo,
   banda vuota ~70px in alto, testo centrato verticalmente nella
   `QLabel` unica con `setMinimumHeight(440)`, scrollbar presente con
   50px di scroll inutile. Correzione: una `QLabel` per riga in un
   contenitore con layout (altezza calcolata, niente stime), sfondo
   del contenuto scorrevole trasparente (stylesheet
   `QScrollArea > QWidget > QWidget` + viewport senza autofill),
   allineamento in alto, dialog 640×530. Ora: sfondo coerente,
   `scrollMax=0`, tutte le 6 righe visibili.
2. **Banda vuota in modalità installata**: senza scheda primaria
   restavano ~90px vuoti tra griglia e suggerimento. Correzione:
   schede della griglia con policy verticale `Expanding`, righe con
   stretch, griglia che assorbe lo spazio (`addLayout(griglia, 1)`);
   titolo+descrizione centrati verticalmente nella scheda.
3. **Finestra massimizzata mezza vuota** (1920×1080): contenuto in
   alto, suggerimento in basso, ~500px vuoti in mezzo. Correzione:
   tetto `setMaximumSize(1024, 760)`.
4. **Glifo ◈ quasi invisibile**: manca in Inter e in Noto Sans
   (verificato con `QRawFont.supportsCharacter`), arrivava minuscolo
   da DejaVu. Sostituito con **◆** (presente in Inter, peso visivo
   coerente con ↓ ↻ + ?). Aggiunta catena `font-family` esplicita
   Inter → Noto Sans → DejaVu Sans sui chip, così i glifi non
   dipendono da fallback casuali.
5. **Scrollbar poco visibile** a finestra minima: handle più scuro
   (`#A8BEEB`) e largo 12px.

### Esiti positivi confermati a video

- Live e installato a 1280×720 e 1920×1080: nessun testo tagliato,
  nessun tofu (↓ ↻ + ◆ ? › → · « » accenti ok in Inter), gradiente,
  logo, badge SESSIONE LIVE, chip e chevron puliti; scroll assente a
  900×660 in entrambe le modalità (`scrollMax=0`).
- Minimo 720×560 (live): schede integre, scrollbar visibile, banner
  suggerimento sotto la piega raggiungibile con scroll.
- Fallback logo senza branding: monogramma "T" pulito.
- Anello di focus da tastiera sulla scheda: viola, evidente, senza
  spostamenti di layout.
- Dialog Driver NVIDIA e "Aggiornamenti dopo l'installazione" (live):
  testi integri, comando `sudo pacman -Syu nvidia-open-lts
  nvidia-utils` leggibile, pulsanti corretti.
- `letter-spacing` della sezione: applicato da Qt, resa buona.

### Test funzionali eseguiti (CLI vera, offscreen)

- `py_compile` ok; `--version` → `tushios-welcome 0.2.0`; `--check`
  ok in entrambe le modalità (live forzata con utente `tushios`).
- `--autostart` installato, `XDG_CONFIG_HOME` temporanea: 1ª volta
  GUI aperta e marker `tushios/welcome-done` creato subito; 2ª volta
  uscita immediata (0,05s) con codice 0, nessuna GUI.
- `--autostart` live (utente `tushios`): GUI mostrata anche con
  marker presente; con config pulita nessun marker creato.
- Checkbox "Non mostrare più all'avvio": spuntata di default quando
  il marker esiste; togliendo la spunta il marker viene rimosso,
  rimettendola viene ricreato (click reali via harness).
- `sha256sums` PKGBUILD rigenerati e riverificati dopo le correzioni
  (py `055f7da2…`, README `a069f0a6…`; desktop invariati).

### Limiti residui della verifica

- Rendering offscreen su host Ubuntu, non su Plasma/Wayland reale:
  decorazioni finestra, scaling frazionario e tema Breeze restano da
  confermare sulla ISO avviata. Sfondo degli screenshot = tela navy,
  non il desktop vero; kernel/RAM in footer sono dell'host.
- Hover delle schede non catturato (offscreen); focus sì.
