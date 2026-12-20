# Polish visivo branding (workstream D1) — 2026-12-19

Revisione da designer di tutto `packages/tushios-branding/` guardando
davvero gli asset renderizzati, e rifacimento di ciò che era mediocre.
Nessun asset Microsoft, nessuno stock: tutto originale, GPL-3.0-or-later.
Evidence in `docs/test-evidence/branding/`.

## Cosa non andava (prima)

- **Logo**: la T era spezzata in tre pezzi che non si toccavano — barra
  ondulata "a baffo", gambo rastremato a punta come una cravatta, punto
  ciano fluttuante senza allineamento. A 32px l'onda e il punto
  diventavano una macchia. In più SVG e PNG non erano la stessa forma:
  l'SVG era un blob asimmetrico, il PNG una squircle.
- **Wallpaper**: onde piatte con bordo duro in basso, gradiente con
  banding visibile, 8 "stelle" che a schermo sembrano pixel morti,
  teal fangoso in alto a sinistra e viola saturo in basso a destra
  senza un punto focale. Banale, non "bloom".
- **SDDM**: nessun font dichiarato (non Inter), niente avatar, niente
  selettore di sessione, niente Sospendi, pulsanti energia come testo
  nudo senza hover, nessun focus state sui campi, layout fisso
  420×520 senza scala per schermi piccoli/4K.
- **Plymouth**: logo PNG 512px mostrato a grandezza naturale (metà
  schermo), niente wordmark, niente barra di progresso, niente prompt
  password per disco cifrato.
- **Palette**: JSON minificato su una riga, solo 10 colori senza usi,
  tipografia o raggi; navy `#0B1026` scollegato dal resto.

## Cosa è stato rifatto

### Logo (`assets/tushios.svg/.png`, `assets/icons/`)
- Squircle unica per SVG e PNG, gradiente firma ciano → blu → viola
  (`#22D3EE → #2563EB → #7C3AED`, 135°), sheen morbido in alto, bordo
  interno luminoso 1px per definizione su fondi chiari e scuri.
- "T" geometrica **connessa**: barra con arco leggero (richiamo
  all'onda originale, senza effetto baffo), gambo dritto, angoli
  raccordati, tratti da 64/512. Punto ciano `#67E8F9` allineato alla
  linea di base della T: si legge come "T.", intenzionale.
- Leggibile a 32px (T e punto distinti, vedi `logo-sizes.png` con zoom
  pixel ×8) e pulito a 256/512px. Icone PNG dedicate
  16/22/24/32/48/64/128/256 installate in hicolor, così taskbar e menu
  non dipendono dal rendering SVG a piccole dimensioni.

### Wallpaper "bloom" (`assets/wallpaper.svg/.png`, `-3840x2160.png`)
- Petali di luce morbidi e sovrapposti che emanano da un fuoco al 66%
  della larghezza: gradienti lungo l'asse, piega d'ombra su un lato,
  cresta luminosa e filo di rim-light — linguaggio "bloom" in stile
  Windows 11 ma composizione e forme originali.
- Metà sinistra calma e scura: icone del desktop e card di login
  restano leggibili. Nastro ondulato discreto in basso che richiama la
  barra arcuata del logo. Niente stelle, niente testo.
- **Dithering** (grana deterministica ±1,2/255) contro il banding:
  gradiente pulito a 1920×1080. Rendering canonico PNG via
  `tools/generate-assets.py` (numpy+PIL, supersampling per il logo);
  l'SVG descrive la stessa composizione in forma editabile (i filtri
  di blur SVG non renderebbero identici ovunque).
- Aggiunta versione **3840×2160** installata sia in
  `/usr/share/backgrounds/tushios/default-3840x2160.png` sia nel
  pacchetto wallpaper Plasma (`contents/images/3840x2160.png`), così
  Plasma sceglie la risoluzione giusta su schermi 4K. Costo: PNG
  1,5 MB (1080p) + 5,6 MB (4K) — la grana anti-banding è
  incomprimibile, ma è il prezzo di un gradiente senza strisce.

### SDDM (`sddm/Main.qml`, `theme.conf`) — mock in `sddm-mock.png`
- **Inter** ovunque (`fontFamily=Inter` in `theme.conf`, letto da
  `config.fontFamily` con fallback), coerente col desktop.
- Orologio stile schermata di blocco (ora Light grande + data), card
  vetro scuro `#B30F172A` raggio 24, wallpaper bloom con velo navy 28%.
- **Avatar** circolare con gradiente firma e iniziale dell'utente
  (si aggiorna mentre si scrive), logo + wordmark.
- Campi con **focus ring ciano**, placeholder, selezione blu;
  password con **Mostra/Nascondi**, carattere `●`, Esc per svuotare,
  avviso **Bloc Maiusc**, area messaggi ad altezza fissa (la card non
  salta), shake della card e stato "Accesso in corso…" su login.
- **Selettore sessione** a pillola (clic per scorrere `sessionModel`,
  parte da `lastIndex`) e pulsanti energia **Sospendi / Riavvia /
  Spegni** a pillola con hover, visibili solo se `sddm.can*`.
- Scala responsiva `u` (0,72–1,12): stessa composizione da 1366×768
  a 4K. Resta solo QtQuick, nessuna dipendenza da SddmComponents.

### Plymouth (`plymouth/`) — mock in `plymouth-mock.png`
- Fondo gradiente navyDeep → indigo (palette), logo **168px**
  (ridimensionato in script, non più 512), wordmark "TushiOS".
- **Barra di progresso** 360×8: traccia semitrasparente + riempimento
  con gradiente firma (`progress-track.png` / `progress-fill.png`),
  aggiornata da `SetBootProgressFunction` solo quando la frazione
  visibile cambia.
- Messaggi in grigio-blu e **prompt password** con pallini
  (`SetDisplayPasswordFunction`/`SetDisplayNormalFunction`) per
  sblocco disco cifrato. Resta non attivato dal pacchetto (vedi README
  del pacchetto: hook mkinitcpio + set-default-theme, da validare in VM).

### Palette (`branding/palette.json`, `palette.css`)
- JSON formattato e documentato: 20 colori con ruoli (navyDeep
  `#070B1E`, navy `#0B1533`, indigo `#141038`, firma
  ciano/blu/viola, testo su scuro, errore, vetro), gradiente, tipografia
  Inter, raggi (card 24 / controlli 12 / pillola), usi per
  wallpaper/SDDM/Plymouth/logo e path degli asset. Chiavi esistenti
  mantenute (compatibilità con welcome/Calamares), aggiunte le nuove.
- `palette.css` allineato con le stesse variabili + font e raggi.

### Pacchetto (`PKGBUILD`, `README.md`)
- `pkgrel=2`; nuove source: icone multi-size (8), wallpaper 4K, barre
  Plymouth (2) → 27 source totali, **sha256 rigenerati e verificati**
  uno a uno contro i file. Install simulata in pkgdir temporanea: 37
  file ai path attesi, nessun file mancante.
- README del pacchetto aggiornato (marchio, contenuti, path, palette,
  rigenerazione asset).

## Verifiche eseguite

- Asset aperti e guardati a ogni iterazione (wallpaper: 4 iterazioni —
  rim-light a "orbite atomiche" e nucleo bruciato corretti passando da
  screen-blend ad alpha-blend con colori profondi; logo a 32/256/512px
  su fondo chiaro e scuro).
- `bash -n PKGBUILD` OK; 27/27 coppie source↔sha256 verificate con
  script indipendente; JSON (palette, metadata) validi; SVG XML
  validi; dimensioni PNG verificate (1920×1080, 3840×2160, 512, icone,
  barre 360×8); `package()` simulata con srcdir/pkgdir temporanei.
- Preview in `docs/test-evidence/branding/`: `before-after.png`,
  `logo-sizes.png`, `wallpaper-preview.png`, `sddm-mock.png`,
  `plymouth-mock.png`, `palette.png`. I mock SDDM/Plymouth sono
  compositing PIL che rispecchiano layout/palette/font reali — **non**
  screenshot del greeter/boot veri (nessun qmllint/Qt in questo
  ambiente): da confermare in VM (login reale, sessioni, Plymouth).

## Note per gli altri workstream

- Path nuovi: `/usr/share/backgrounds/tushios/default-3840x2160.png`,
  icone hicolor multi-size, `/usr/share/plymouth/themes/tushios/progress-*.png`.
- Navy di riferimento ora `#0B1533` / navyDeep `#070B1E` (prima
  `#0B1026`): chi ha hardcoded il vecchio valore (skel/Calamares)
  dovrebbe allinearsi a `palette.json`.
- Rigenerazione asset: `python3 tools/generate-assets.py` poi
  riaggiornare `sha256sums` nel PKGBUILD.
