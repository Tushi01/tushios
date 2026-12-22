# Revamp GUI/DE TushiOS — vetro calmo, gradiente firma (implementato)

> Stato: **approvato da Tushi il 2026-12-21 e implementato sul branch
> `revamp-de`** (worktree separata, in attesa di merge nel main dopo
> l'E2E Calamares e di build ISO finale con i fix già nel main:
> extraMounts/boot/keyring/AER/nouveau). Mockup originali in
> `docs/screenshots/revamp/`; render delle superfici implementate
> (token/asset reali, **non screenshot VM**) in
> `docs/screenshots/revamp-implemented/`, generati con
> `packages/tushios-branding/tools/render-revamp-screenshots.py`.
>
> Implementato: token estesi in `palette.json` (surface/semantic/
> spacing/radius/elevation/glass/motion/focus/iconTints/cursor) e
> generatore unico (CSS, token Python, schemi KDE, desktoptheme vetro
> SVG, stylesheet Calamares); componenti condivisi in `tushios_ui.py`
> (header calmo, pillole stato, sidebar, toggle, drop-zone, timeline,
> hero); icone a tinta per app e cursori TushiOS 24/32/48; pannello
> vetro flottante 56px con Start centrato e preferiti TushiOS, widget
> orologio desktop, overview angolo caldo+Meta+Tab, snap quarti
> Meta+Alt+Q/W/A/S, notifiche/impostazioni rapide da tray, SDDM a
> pillola, Welcome/Centro di controllo con sidebar e pillole stato,
> Recovery timeline consigliata, Programmi Windows drop-zone, Gaming
> hero+toggle, Emergency con garanzia, Calamares step/card.
>
> Gate: **zero blur su renderer software** implementato in
> `tushios-kwin-renderer` (spegne `blurEnabled` prima di KWin,
> ripristina su GPU vera, mai scavalca una scelta utente; test in
> `scripts/tests/test-tushios-kwin-renderer.sh`). Leggibilità icone
> 24/32px e contrasti AA verificati da
> `packages/tushios-branding/tests/test_revamp.py`. **RAM idle
> +150MB max vs ISO13: NON ancora misurata** (serve VM 4GB dopo il
> merge; staticamente: nessun nuovo autostart/demone, meteo non
> attivo di serie, effetti costosi spenti, blur strength 4).
> Decisioni prese in autonomia: pannello flottante vetro; widget
> desktop = solo orologio calmo (meteo disponibile nelle impostazioni
> rapide, non attivo: senza località sarebbe una richiesta di
> configurazione + rete/RAM a riposo); Centro di controllo con
> sidebar, Benvenuto al primo avvio/live; tinte icone per app.

## In una frase

ISO13 ha dato a TushiOS un'identità (bloom, gradiente ciano→blu→viola,
squircle "T.", Inter). Il revamp la rende un **desktop**: familiare come
Windows 11 (Start centrato, pannello, aggancio finestre, impostazioni
rapide) ma riconoscibile come TushiOS, con superfici calme e il gradiente
usato come **firma**, non come vernice su tutto.

## Cosa non va in ISO13 (guardando gli screenshot veri)

1. **Gradiente ovunque**: header Welcome/Gaming a tutta saturazione, icone
   famiglia tutte identiche → nel pannello si confondono, niente ha priorità.
2. **Muri di testo**: Gaming e Welcome sono liste dense di card bordate con
   testo piccolo; lo stato ("va tutto bene?") non si legge a colpo d'occhio.
3. **Tema chiaro sbiadito**: wallpaper chiaro quasi bianco, pannello senza
   contrasto, card che galleggiano senza elevazione.
4. **Desktop incompleto come esperienza**: pannello = pillola di sole icone
   (niente orologio/tray/meteo nel mock), Start, overview, notifiche,
   impostazioni rapide e multi-monitor non hanno un design dichiarato.
5. **Installer stock**: Calamares grigio con sidebar piatta e banner errore
   rosa — il primo contatto col prodotto è il meno TushiOS di tutti.
6. **Recovery anonima**: lista piatta, "consigliata" solo in grassetto;
   Emergency senza una superficie coerente col resto.
7. **Nessun sistema** per spaziature, elevazione, stati (hover/focus/disabled),
   movimento: ogni app improvvisa, i token coprono solo i colori.

## Direzione: "vetro calmo, gradiente firma"

- **Superfici neutre tinte navy** (scuro) / perla (chiaro), a livelli di
  elevazione; il gradiente firma resta solo su: logo, azione primaria,
  indicatore app attiva, progresso, selezione. Se tutto è gradiente,
  niente lo è.
- **Vetro** (blur + tinta + bordo luminoso 1px) per pannello, Start,
  notifiche, lockscreen — con **budget di blur** (vedi prestazioni).
- **Stato prima delle azioni**: ogni app TushiOS apre con "come sta il PC"
  in una riga (pillole ✓), poi le azioni. Meno testo, più gerarchia.
- **Icone con tinta propria** dentro la stessa squircle: stessa famiglia,
  riconoscibili a 24px nel pannello (recovery azzurra, soccorso arancio/rosso,
  giochi viola, Windows ciano/blu, aggiornamenti verde acqua…).
- **Familiare Windows 11, identità TushiOS**: Start centrato con ricerca,
  Aggiunte + Consigliati, pannello flottante con meteo a sinistra e
  tray/orologio a destra, snap ½/¼ con anteprima, impostazioni rapide a
  tile, overview con desktop virtuali. Niente asset/forme Microsoft: bloom,
  "T.", palette e linguaggio restano nostri, in italiano semplice.

## Design system: evoluzione della sorgente unica (niente doppioni)

La sorgente resta **una**: `packages/tushios-branding/branding/palette.json`
→ `tools/generate-design-system.py` → `palette.css`, `ui/tushios_tokens.py`,
schemi KDE Light/Dark, Konsole. Il revamp **aggiunge sezioni** a quel file,
non crea un secondo sistema:

| Sezione nuova in `palette.json` | Contenuto |
|---|---|
| `surface` | livelli dark `bg #0D1226 / s1 #131A34 / s2 #192242 / s3 #212C52`, light `bg #EEF2FB / s1 #FFFFFF / s2 #F4F7FF / s3 #E7EDFA`, linee `#344270` / `#D3DCF2` |
| `semantic` | ok/warn/error/info per chiaro e scuro (già in parte presenti: consolidare) |
| `spacing` | griglia 4pt: 4/8/12/16/24/32/48; padding card 20, gap card 16, margine finestra 24 |
| `radius` | 8 controlli piccoli · 12 pulsanti/campi · 18 card · 26 pannelli/Start (ISO13: 24/12/pill → scala più fine) |
| `elevation` | 3 ombre (card, finestra, pannello flottante) + bordo luminoso vetro |
| `typography` | Inter; Display 28–32, titoli 17–20 SemiBold, corpo 14–15, secondario 13, **minimo 12**; numeri tabellari per orologio/stato |
| `motion` | durate 120/180/220ms, easing `cubic-bezier(.2,.8,.25,1)`, scala Start 96→100%, flag riduzione |
| `focus` | anello ciano 2px + offset 2px su ogni elemento interattivo, mai solo colore |

Regola invariata: **nessun hex a mano nelle app** — si consumano
`tushios_ui`/`tushios_tokens` generati. I componenti condivisi (card, pillola
stato, toggle, sidebar, header con stato) vivono in `ui/tushios_ui.py` e le
app li riusano: è lì che il revamp si implementa una volta sola.

## Superficie per superficie (mockup)

| # | Superficie | File | Cosa cambia rispetto a ISO13 |
|---|---|---|---|
| 01/02 | Desktop scuro/chiaro | `01-desktop-scuro.png`, `02-desktop-chiaro.png` | Pannello vetro flottante completo (meteo · Start+app centrate con indicatore gradiente · tray+orologio), widget calmi a sinistra (ora, meteo, salute PC), finestra con chrome integrata e hint snap, toast notifica con azioni. Chiaro: perla con contrasto vero, stesso layout. |
| 03 | Menu Start | `03-menu-start.png` | Pannello vetro centrato sopra il pannello: ricerca in alto, Aggiunte 6×2 con etichette, Consigliati (file recenti), footer utente + energia. "Programmi Windows" e "Torna indietro" sono cittadini di prima classe. |
| 04 | Overview | `04-overview.png` | Ricerca, desktop virtuali a pillola (Desktop 1 / Giochi / +), miniature finestre con bordo ciano sulla attiva, trascina tra desktop. |
| 05 | Notifiche + impostazioni rapide | `05-notifiche-impostazioni-rapide.png` | Pannello destro vetro: tile Wi-Fi/Bluetooth/Non disturbare/Tema scuro/Luce notturna/Aereo (attive = gradiente), slider luminosità/volume, notifiche raggruppate con azioni, "Cancella tutto". |
| 06 | Lockscreen/login | `06-lockscreen-login.png` | Ora grande, notifica discreta a contenuto nascosto, avatar gradiente, campo password a pillola con focus ciano, impronta/PIN dichiarati, energia in basso. Stessa composizione per SDDM e lock Plasma. |
| 07 | Welcome → Centro di controllo | `07-welcome-centro-controllo.png` | Sidebar di navigazione (Panoramica/App/Aggiornamenti/Windows/Giochi/Protezione/Aiuto), saluto + pillole di stato, 6 azioni grandi, checklist configurazione con progresso. Smette di essere una griglia di link: è il pannello di controllo del PC. |
| 08 | Recovery + Emergency | `08-recovery-emergenza.png` | Timeline verticale delle copie, consigliata evidenziata con bordo ciano e badge, ripristino come unica azione primaria; pannello Soccorso dedicato (arancio/rosso, azioni chiare, garanzia "nessuna azione cancella i file senza conferma"). |
| 09 | Programmi Windows | `09-programmi-windows.png` | Drop-zone .exe tratteggiata, elenco programmi con stato (pronto/da verificare) e Avvia, nota di isolamento. Zero gergo Wine/Proton in superficie. |
| 10 | Gaming | `10-gaming.png` | Hero Modalità Giochi con toggle e stato GPU, card Steam/Heroic/Lutris con dimensione e conferma, contatore FPS come impostazione, non come paragrafo. |
| 11 | Installer Calamares | `11-installer-calamares.png` | Stesso linguaggio del desktop: progresso gradiente, step con spunte, scelta disco a card (dual boot consigliato), cifratura a toggle, "nessuna modifica finché non confermi". Niente più grigio stock. |
| 12 | Icone, cursori, tema | `12-icone-cursori-tema.png` | Famiglia a tinta propria + prova 32px, confronto ISO13, palette, cursori con accento ciano, scala tipografica, raggi/spazi. |
| 13 | Multi-monitor e animazioni | `13-multimonitor-animazioni.png` | Pannello completo solo sul principale (orologio sul secondario), snap ½+¼+¼, finestre che non si perdono staccando il monitor, storyboard movimento 0/90/180ms e regole. |

## Tema Plasma, finestre, movimento

- **Tema globale** `org.tushios.desktop` / `org.tushios.dark.desktop`
  (già esistenti): desktoptheme vetro per pannello/Start/notifiche, schemi
  colore dai token, decorazione finestre con angoli 16px, titolo integrato,
  pulsanti ─ ▢ ✕ a destra (familiari), ✕ con hover rosso. Commutazione
  chiaro/scuro automatica al tramonto, manuale dalle impostazioni rapide.
- **Layout finestre**: snap bordi/angoli con anteprima vetro, menu snap al
  passaggio su ▢ (½, ¼, terzi), trascina la barra in alto per overview.
- **Animazioni con budget**: Start/overview 180ms scala+dissolvenza, finestre
  160ms, notifiche 220ms da destra (mai sopra un gioco a schermo intero),
  cambio desktop scorrimento 240ms. **Riduci animazioni** = istantaneo.
  Niente animazioni decorative continue (niente bloom animato sul desktop).
- **Cursori**: set TushiOS 24/32/48 (contorno navy, punto ciano), stati
  link/testo/ridimensiona/attesa ad anello gradiente; fallback Breeze se
  il set manca, mai cursore invisibile in VM/software renderer.
- **Accessibilità**: contrasto AA su testo (verificare pillole e vetro su
  wallpaper chiaro), focus sempre visibile, target ≥40px nel pannello,
  scala 100/125/150% senza tagli a 1366×768.

## Prestazioni: il revamp non deve costare RAM (target 4 GB)

- **Budget blur**: un solo livello di blur attivo per volta (pannello *o*
  Start *o* notifiche); raggio ≤24; su renderer software (fallback ASUS
  ibrido) e sotto soglia GPU: vetro = tinta opaca, zero blur, zero ombre
  animate. Il design regge anche senza blur: è tinta+bordo, non trasparenza.
- Niente effetti KWin extra di default oltre blur limitato, dissolvenza e
  snap; overview con miniature statiche se la GPU è debole.
- Icone: SVG sorgente + cache PNG multi-size già presente; niente nuove
  dipendenze, niente font oltre Inter/Noto.
- **Gate misurabile** (VM 4 GB, vedi piano): RAM a desktop idle entro
  +150 MB rispetto a ISO13, Start aperto <300ms a freddo, nessun calo
  sotto 30fps nelle animazioni su grafica integrata, boot→desktop invariato.

## Piano di implementazione (prossima ISO, senza doppioni)

Ordine pensato per riusare ciò che esiste e non toccare la build in corso.

1. **Token** — estendere `palette.json` (sezioni sopra) e
   `generate-design-system.py`: genera anche variabili motion/spacing/radius
   per Qt/QML/CSS e gli schemi KDE aggiornati. Test esistente
   `tests/test_design_system.py` esteso ai nuovi token (contrasti inclusi).
2. **Componenti** — `ui/tushios_ui.py`: card, pillola-stato, toggle, sidebar,
   header-stato, drop-zone, timeline. Le app cambiano layout, non stile a mano.
3. **Icone/cursori** — generatore icone esistente: tinta per app + glifi
   ingranditi, rigenera multi-size; set cursori nuovo in branding.
4. **DE** — look-and-feel + desktoptheme (pannello/Start/notifiche vetro),
   decorazione finestre, layout pannello di default (meteo · centro · tray),
   scorciatoie overview/snap, regole multi-monitor. Solo config Plasma
   dichiarativa in skel/branding, nessun fork di KWin/Plasma.
5. **App** — Welcome→Centro di controllo, Recovery/Emergency, Windows,
   Gaming, Updater: ri-layout sui componenti del punto 2, testi accorciati.
6. **Login/installer** — SDDM e lockscreen dalla stessa composizione;
   stylesheet/branding Calamares dai token (sidebar step, card, progresso).
7. **Screenshot e gate visivo** — rigenerare `docs/screenshots/` con
   `screenshot-iso13.py` evoluto (stesso strumento, nuove superfici:
   Start, overview, notifiche, multi-monitor) + checklist in VM reale:
   sequenza GRUB→Plymouth→SDDM→desktop→lock, chiaro/scuro, 1366×768 e
   1920×1080, scala 125%.

### Regressione e prestazioni (obbligatorie prima di dichiarare fatto)

- **VM 4 GB**: misure sopra (RAM idle, apertura Start, fps animazioni,
  blur on/off) confrontate con ISO13, numeri in `docs/TEST-REPORT.md`.
- **ASUS X541U (ibrido Intel+NVIDIA)**: greeter/sessione non-NVIDIA,
  fallback senza blur su software renderer, lockscreen e risveglio,
  secondo monitor HDMI stacca/riattacca.
- **Acer (macchina ISO13 PASS)**: stessa checklist visiva + Calamares
  end-to-end con la nuova veste, dual boot incluso.
- Nessuna regressione funzionale: il revamp è layout/token/config; i test
  esistenti di welcome/recovery/gaming/windows-apps/emergency devono
  passare invariati (solo snapshot visivi aggiornati).

## Decisioni (prese in implementazione, vedi stato in testa)

1. Pannello **flottante vetro** (mockup) o **a tutta larghezza** stile
   Windows 11 classico? Il mockup propone flottante: più TushiOS, stessa
   familiarità.
2. Widget desktop (ora/meteo/salute) di default **visibili** o desktop
   pulito con widget solo nel pannello/Start?
3. Welcome rinominata **Centro di controllo** anche nel menu, o resta
   "Benvenuto in TushiOS" al primo avvio e Centro di controllo dopo?
4. Tinte icone per app: ok la direzione, o preferisci tutte gradiente
   firma come ISO13 (più uniformi, meno distinguibili)?
