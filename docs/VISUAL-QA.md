# TushiOS — Checklist di verifica visiva (ISO4 e successive)

Revisione statica del 2026-12-20 su screenshot reali ISO3
(`docs/screenshots/`, `docs/test-evidence/boot-uefi-03/`,
`boot-bios-03/`, `welcome/`, mock `branding/`). Da usare sugli
screenshot `boot-uefi-04` / `boot-bios-04` appena arrivano: ogni
superficie ha criteri PASS/FAIL espliciti. Un FAIL visivo blocca la
promozione dell'ISO finché non è spiegato o corretto.

Palette di riferimento (unica fonte: `packages/tushios-branding/
branding/palette.json`): navyDeep `#070B1E`, navy `#0B1533`,
indigo `#141038`, blu `#2563EB`, blueDeep `#1E40AF`, sky `#38BDF8`,
ciano `#22D3EE`, cyanPale `#67E8F9`, viola `#7C3AED`, purple
`#A855F7`, light `#F4F7FF`, muted su scuro `#A8B3C7`, muted su
chiaro `#52607A`. Logo unico ovunque: squircle gradiente
ciano→blu→viola, T bianca, punto cyanPale (verificato identico
byte-per-byte tra branding e Calamares). Font UI: Inter ovunque
tranne GRUB/syslinux (DejaVu pf2 / font vesamenu, limite tecnico).

## Difetti trovati in ISO3 e già corretti staticamente (commit 7205ed1)

Tutti richiedono rebuild pacchetti + ISO per essere visibili.

| # | Superficie | Difetto ISO3 | Fix |
|---|---|---|---|
| V-01 | Desktop/KDE | Accento e selezione `#0067C0` stock, non il blu bloom | kdeglobals: accento/selezione `#2563EB`, titoli su `#F4F7FF` |
| V-02 | Start | Avatar generico "TL" su cerchio menta, fuori palette | `skel/.face.icon` = logo 256px (live + installato) |
| V-03 | Pannello | Applet showdesktop = blocco scuro pieno a destra dell'orologio | Applet rimossa da appletsrc (Meta+D resta) |
| V-04 | Autostart welcome | `Icon=help-about` incoerente col resto | `Icon=tushios` |
| V-05 | GRUB | Sfondo 1280×720 stirato su FullHD; testi slate fuori palette | Sfondo rigenerato 1920×1080 (scuritura 0.71); colori → palette |
| V-06 | syslinux | Colori menu slate (`#475569/#e2e8f0/#cbd5e1/#94a3b8`) | Allineati a blueDeep/light/muted |
| V-07 | SDDM | Label `#94a3b8`, testi `#e2e8f0/#dbeafe` fuori palette | → muted `#A8B3C7` / light `#F4F7FF` |
| V-08 | Welcome | `NAVY #0B1026` outlier; tinte derivate non registrate | Navy `#0B1533`; tinte registrate in palette.json/css |

Già corretti prima di questa revisione, da ri-verificare in ISO4:
Preferiti Start vuoti (fix K2), QSS Calamares nuovo, hook Plymouth
live+installato, crash kactivitymanagerd.

## Checklist per superficie (screenshot ISO4)

### 1. GRUB (UEFI) — shot ~7s
- PASS: sfondo bloom scurito nitido a tutto schermo, titolo
  "TushiOS" + sottotitolo italiano centrati, pannello navy
  semitrasparente, voce selezionata blu `#2563EB` testo bianco,
  altre voci light/muted leggibili, progress bar ciano con
  "Avvio automatico tra N secondi", hint frecce in italiano.
- FAIL: sfondo nero/piatto o stirato con bande, tofu (□) nei testi,
  testi in inglese, selezione grigia, pannello molto più alto
  delle voci, hint tagliato.

### 2. syslinux (BIOS) — shot ~7s
- PASS: splash bloom 640×480, titolo ciano "TushiOS - prova e
  installa", selezione blu, voci italiane ASCII, countdown
  "Avvio automatico tra N secondi...", hint Tab in italiano.
- FAIL: "Automatic boot in...", mojibake (caratteri strani),
  selezione grigia/rossa stock, aiuto tagliato a destra.
- Nota: pixelatura a 640×480 è inerente a vesamenu, non un FAIL.

### 3. Plymouth (splash avvio) — shot tra GRUB e desktop
- PASS: fondo navyDeep→indigo, logo squircle ~168px centrato,
  wordmark "TushiOS" leggibile sotto il logo, barra progresso
  gradiente ciano→blu→viola che avanza, eventuale messaggio in
  muted centrato sotto la barra. Nessun testo kernel/systemd.
- FAIL: splash assente (schermo nero o log testuali), logo
  mancante/deformato, wordmark minuscolo o tagliato (la dimensione
  di `Image.Text` è da confermare dal vivo: il mock
  `branding/plymouth-mock.png` non è una prova), barra assente o
  ferma a 0, prompt password disco non centrato.
- Se lo splash non compare: controllare prima hook initramfs e
  `splash` in cmdline, non il tema.

### 4. SDDM (login, sistema installato) — nessuno screenshot reale ancora
- PASS: wallpaper bloom a tutto schermo, orologio+data in italiano
  in alto, card vetro scuro centrata con logo, "TushiOS", avatar
  cerchio gradiente con iniziale, campi Utente/Password con label
  muted leggibili, focus ciano, pulsante "Accedi" gradiente
  blu→viola, selettore sessione e pulsanti Sospendi/Riavvia/Spegni
  in italiano. Confrontare con `branding/sddm-mock.png`.
- FAIL: tema Breeze stock, sfondo piatto, testi in inglese
  (es. "Login", "Shutdown"), label quasi invisibili, card
  decentrata o tagliata a 1280×720, avatar quadrato generico.
- Extra: Bloc Maiusc attivo → avviso ambra `#FCD34D` visibile
  (colore semantico, unico non-palette ammesso).

### 5. Desktop live — shot desktop
- PASS: wallpaper bloom (petali a destra, sinistra calma), icona
  "Installa TushiOS" in alto a sinistra col logo squircle e label
  leggibile, pannello flottante chiaro in basso con angoli
  arrotondati, Start (logo T) + Firefox/Dolphin/Discover/Konsole
  centrati, tray+orologio 24h con data gg/mm/aa a destra.
  NESSUN blocco scuro a destra dell'orologio (V-03).
- FAIL: wallpaper stock KDE, pannello a tutta larghezza o in alto,
  icone taskbar mancanti/generiche (ingranaggio, "?"), tray con
  icone rotte o doppie, orologio in formato 12h o data inglese,
  dialog di crash (drkonqi) o notifiche d'errore all'avvio,
  welcome non aperta in live.
- Nota: pannello/menu chiari su wallpaper scuro è la scelta
  "Windows 11 light", non un'incoerenza.

### 6. Menu Start (Kickoff) — shot con Super
- PASS: popup chiaro, avatar = logo TushiOS (V-02, non più "TL"
  menta), nome "TushiOS Live", ricerca "Cerca...", Preferiti
  POPOLATI (Firefox, Dolphin, Discover, Konsole, LibreOffice,
  Impostazioni), categorie in italiano, barra azioni
  Sospendi/Riavvia/Spegni/Sessione in italiano, selezione/accento
  blu bloom.
- FAIL: Preferiti vuoti (regressione K2), avatar generico,
  categorie o azioni in inglese, icone categoria mancanti,
  popup tagliato fuori schermo.
- LIMITE ACCETTATO (non riaprire): il popup è ancorato a sinistra
  dell'icona Start, non centrato sullo schermo come Windows 11.
  Il placement è cablato in Kickoff 6.8.4
  (`BottomPosedLeftAlignedPopup`), nessuna chiave skel lo cambia.

### 7. Welcome — shot primo avvio
- PASS: header gradiente blu→viola, logo, "Benvenuto in TushiOS",
  badge "SESSIONE LIVE" (o variante installato), card primaria
  "Installa TushiOS" in gradiente, card secondarie con icone in
  tinte palette, testi italiani, footer con kernel LTS reale
  (non "-generic": quello era il mock su host), pulsante Chiudi.
- FAIL: testi inglesi, card sovrapposte/tagliate a 1280×720,
  icona logo mancante, contrasto basso su header, finestra che
  non si chiude o riappare a ogni avvio da installato.

### 8. Calamares (installer) — shot welcome + una pagina interna
- PASS: sidebar navy `#0B1533`, passo corrente blu `#2563EB` testo
  bianco, altri passi muted leggibili, logo squircle in sidebar,
  corpo su `#F4F7FF` (niente grigio stock Breeze), pulsante
  Avanti/Installa gradiente blu→viola, focus ciano sui campi,
  titolo "Benvenuto nel programma di installazione di TushiOS
  0.1-alpha", lingua "italiano (Italia)" preselezionata,
  "Informazioni su" in basso a sinistra LEGGIBILE (in ISO3 era
  scuro su scuro, quasi invisibile).
- FAIL: sidebar nera/grigia, corpo grigio Breeze, pulsante
  primario grigio, versione "0.1" senza "-alpha" o "Calamares"
  nel titolo, testi inglesi, spinner/artefatti sovrapposti al
  titolo (in ISO3 c'era un indicatore "4" in alto a destra),
  slideshow con testi tagliati durante l'installazione.
- Nota: in VM senza disco i due errori rossi "partizioni/spazio"
  sono attesi e non sono un FAIL visivo; lo è il loro rendering
  (testo leggibile su fondo rosa, icone ✕ presenti).

### 9. Coerenza trasversale (tutti gli shot insieme)
- PASS: stesso logo squircle su desktop, Start, welcome,
  Calamares, SDDM, Plymouth; stesso blu `#2563EB` per
  selezioni/pulsanti primari; stesso wallpaper bloom su desktop,
  SDDM, GRUB (scurito), syslinux (640×480); italiano ovunque;
  Inter ovunque tranne bootloader.
- FAIL: logo vecchio/piatto su una superficie, blu diverso
  (es. `#0067C0`) su selezioni KDE, wallpaper diverso tra desktop
  e login, una superficie in tema scuro stock o chiaro stock
  fuori palette.

## Icone referenziate: verifica statica (2026-12-20)

Ogni icona citata in config/desktop esiste nei pacchetti dichiarati
in `iso/packages.x86_64`: `tushios` (tushios-branding, hicolor
SVG+PNG 16–256), `system-software-update` e `help-about` (Papirus/
Breeze, nomi freedesktop standard), launchers `firefox`,
`org.kde.dolphin`, `org.kde.discover`, `org.kde.konsole`,
`libreoffice-startcenter`, `systemsettings` (pacchetti presenti).
Cursore `breeze_cursors` (breeze-cursors) coerente in kcminputrc e
GTK 3/4. Font Inter (inter-font), JetBrains Mono (Konsole),
Noto/emoji di fallback: tutti in lista pacchetti.

## Cosa resta verificabile solo in VM

Plymouth reale (presenza, wordmark, barra), SDDM reale (mai
fotografato: solo mock), avatar Start dopo V-02, Preferiti dopo
K2, QSS Calamares dopo ISO4, assenza dialog crash, rendering
tray su hardware con batteria/Bluetooth reali, nitidezza sfondo
GRUB 1080p su display FullHD/4K.
