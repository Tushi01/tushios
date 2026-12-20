# Revisione visiva delle evidenze — H6 (product design)

Data: 2026-12-19. Metodo: visione diretta (`muse.read`) di **tutti** gli
screenshot in `docs/test-evidence/boot-uefi-01/`, `boot-bios-01/`,
`boot-uefi-02/`, `boot-bios-02/`, `branding/`, `welcome/` (chiave a piena
risoluzione, sequenze temporali anche a contatto), più `notes.md`/`summary.md`
delle quattro run e la palette in `packages/tushios-branding/branding/`.

Attenzione alla cronologia, perché cambia il giudizio:

- **Run 01** (UEFI+BIOS) = prima ISO: GRUB testuale con tofu, syslinux
  grigio con mojibake, desktop rotto con errore applet a tutto schermo.
- **Run 02** (UEFI+BIOS) = seconda ISO: GRUB/syslinux brandizzati, SDDM in
  italiano, ma desktop ancora nero (welcome che galleggia, niente pannello).
- **HEAD dopo le run 02** contiene già fix non ancora ri-verificati a
  schermo: `25d3f5a` (ordering kactivitymanagerd → desktop, B-01),
  `280e6df` (niente hook fsck, countdown syslinux in italiano, box GRUB a
  misura, Calamares sidebar navy/titolo senza "Calamares"/niente check
  internet), `a45282c` (polkit pkexec, launcher 755). Dove un difetto visto
  negli screenshot è già corretto in HEAD lo dico esplicitamente:
  **"fix in HEAD, da ri-verificare"** non è un polish residuo, è un buco di
  evidenza.

## Verdetto in una frase

L'identità (navy `#0B1533` / ciano `#22D3EE` → blu `#2563EB` → viola
`#7C3AED`, logo squircle con T e punto ciano, wallpaper "bloom") è coerente
e riconoscibile ovunque arriva: GRUB, syslinux, SDDM, welcome e mock
Plymouth sembrano lo stesso prodotto. Il problema non è il brand, è che
**il percorso utente attraversa superfici dove il brand non arriva o si
rompe**: boot nero senza splash, desktop nero/default KDE, Calamares
grigio stock, lock screen stock, dialoghi stock. Un utente Windows
giudica il prodotto dalla superficie peggiore che tocca, non dalla
migliore: oggi la migliore (welcome/SDDM) è da prodotto vero, la peggiore
(desktop nero, Calamares) è da distro amatoriale. Priorità = chiudere i
buchi, non raffinare ciò che è già buono.

## Cosa sembra già "prodotto vero"

1. **SDDM** (`boot-bios-02/shot-sddm2.png`, mock `branding/sddm-mock.png`):
   la superficie più matura. Card vetro scuro su wallpaper, focus ciano,
   pulsante gradiente, italiano completo, data localizzata ("Sabato 19
   dicembre", corretta rispetto a `boot-bios-01/shot-sddm1.png` che era in
   inglese). Spaziature regolari, gerarchia chiara.
2. **Welcome live** (`welcome/after-live-1920x1080.png`,
   `boot-uefi-02/shot-desktop-stock.png`): header gradiente firma, badge
   "SESSIONE LIVE", CTA primaria "Installa TushiOS" inequivocabile, copy
   italiano ottimo ("il disco non viene toccato", "nulla viene toccato
   finché non confermi" — esattamente la rassicurazione che serve a chi
   arriva da Windows). Regge a 720×560 (`after-live-min-720x560.png`)
   senza testi tagliati.
3. **GRUB UEFI run 02** (`boot-uefi-02/shot-0007s.png`): da prodotto.
   Wallpaper, titolo, voci e footer in italiano, nessun tofu. Il salto
   dalla run 01 (`boot-uefi-01/shot-0007s.png`: nero, bordi a
   quadratini, footer inglese) è enorme.
4. **Logo e wallpaper** (`branding/logo-sizes.png`,
   `wallpaper-preview.png`, `before-after.png`): logo leggibile fino a
   22px, a 16px il punto ciano si fonde ma la T resta; wallpaper con
   sinistra calma per le icone e petali a destra, come da specifica
   palette. Il "prima/dopo" mostra un miglioramento reale, non cosmetico.
5. **Plymouth (mock)** (`branding/plymouth-mock.png`): composizione
   pulita e in palette. Ma è solo un mock: nelle run reali non si è mai
   visto (vedi P0-2).

## Critica per superficie

### GRUB (UEFI)

Run 02 buona. Residui da designer:

- Il box menu è molto più alto delle 4 voci: metà box è vuoto navy
  (fix in HEAD `280e6df`, da ri-verificare).
- Barra di selezione a spigoli vivi a tutta larghezza: è l'unico elemento
  "squadrato" in un sistema dove tutto ha radius 12–24px. Se il tema GRUB
  lo consente, `select_c.png` con angoli arrotondati/inset laterale.
- Manca il logo: titolo "TushiOS" solo testuale. SDDM e Plymouth hanno il
  marchio; GRUB è la prima schermata del prodotto e dovrebbe averlo.
- Sottotitolo "Prova il sistema e installalo sul computer" in grigio su
  petalo viola: contrasto debole proprio dove il wallpaper è più chiaro.
  Footer ("Usa le frecce…") piccolo e a basso contrasto sul viola in
  basso: leggibile in screenshot, dubbio su monitor economico/luce.
- Barra countdown: lastra grigia larga quanto il menu, fuori palette
  (grigio neutro, non navy/ciano).
- "Opzioni avanzate" nasconde grafica sicura/Memtest/firmware: giusto per
  semplicità, ma chi ha bisogno di nomodeset (schermo nero) è esattamente
  chi non sa che sta lì dentro. Valutare etichetta "Opzioni avanzate
  (grafica sicura, test memoria…)" o voce grafica sicura in primo livello.

### Syslinux (BIOS)

Run 02 (`boot-bios-02/shot-0004s.png`) molto meglio della 01 (grigio,
mojibake `ΓÇö`, aiuto tagliato), ma resta la superficie boot più debole:

- Risoluzione 640×480 con font bitmap monospace: inevitabile in
  syslinux, ma il contrasto con GRUB è forte. Almeno: titolo ciano ok,
  selezione blu `#2563EB`-like in palette.
- La "A" di "Avvia" è quasi tagliata dal bordo sinistro della barra di
  selezione: manca padding interno alla voce selezionata.
- Sotto l'aiuto c'è una **barra nera vuota** larga tutto lo schermo
  (area timeout vuota): sembra un glitch di rendering.
- Countdown in inglese "Automatic boot in 9 seconds…" (fix in HEAD
  `280e6df`, da ri-verificare).
- Niente logo, wallpaper ritagliato diversamente da GRUB (il "pinch" dei
  petali esce dal frame): le due schermate boot non sembrano sorelle.
- Voci tecniche in primo livello ("Grafica sicura (nomodeset)",
  "Memtest86+") mentre GRUB le nasconde: incoerenza di architettura
  informativa tra firmware. Stesso prodotto, due menu diversi.

### Boot tra menu e desktop

Il buco più grave dell'esperienza, in entrambe le run 02:
`shot-0060s.png` → `shot-0240s/0360s.png` → `shot-0540s.png` è **nero**,
con in run 02 ancora `ERROR: device '' not found. Skipping fsck.` in alto
a sinistra per minuti (fix in HEAD `280e6df`). Sequenza percepita:
menu bellissimo → nero/errori → welcome che galleggia su nero. Per un
utente Windows "nero lungo = computer rotto". Il tema Plymouth esiste
(`packages/tushios-branding/plymouth/`, mock convincente) ma non è
attivato: finché non c'è splash, ogni secondo di boot è anti-brand.
Anche il cursore mouse solitario su nero (`shot-0360s.png`) comunica
"shell morta".

### Desktop: rotto, nero, default — mai visto quello vero

Tre stati visti, nessuno è il desktop TushiOS promesso (pannello Win11
centrato, wallpaper bloom, icone Papirus):

1. **Rotto** (run 01, `shot-show-desktop.png`): errore applet a tutto
   schermo, icona rossa "!", "No error information" in inglese su nero,
   riquadro bianco con testo tecnico. È la singola schermata più
   amatoriale dell'intero set.
2. **Nero** (run 02, `shot-desktop-stock.png`, `shot-start-super.png`):
   welcome su nero, niente pannello/Start/tray/orologio/icone, Super non
   apre nulla. Fix in HEAD `25d3f5a`, **da ri-verificare**: finché non
   c'è uno screenshot del desktop vero, il layout Win11 centrato non è
   giudicabile (centraggio, sovrapposizioni, dimensione icone, tray).
3. **Default KDE** (run 01 dopo rimozione skel,
   `shot-default-config-desktop2.png`): wallpaper stock arancio con
   fuochi d'artificio — fuori palette in modo stridente — pannello
   bianco allineato a sinistra (non centrato), icona desktop "Installa
   TushiOS" generica a 4 quadrati con badge "!" (launcher non eseguibile;
   fix permessi in HEAD `a45282c`, icona da verificare: in config
   `Icon=tushios` ma a schermo si vedeva l'icona generica), tray con
   icone miste (ingranaggio verde), orologio `21:02 / 19/12/26` con anno
   a 2 cifre. Se un utente finisce mai in questo stato (fallback), il
   prodotto sparisce.

Corollario: **lock screen** (`boot-uefi-01/shot-wake1.png`) stock KDE con
stesso wallpaper arancio, niente branding, niente utente/password hint.
In live con password vuota era anche una trappola UX (fix lock live
verificato in run BIOS 02: niente lock in idle — bene, ma la lock screen
del sistema installato resta da brandizzare/verificare).

### SDDM

Vedi sopra: matura. Raffinamenti residui, tutti minori:

- Doppia T: logo squircle + avatar circolare con iniziale "T" per
  l'utente `tushios` (`shot-sddm2.png`). Per un utente vero (mock: "M")
  l'avatar ha senso; in live è ridondante ma innocuo. Valutare: se
  username == "tushios" mostrare solo logo, o avatar senza logo sopra.
- Card alta 618u con contenuto che finisce ~509u: vuoto visibile tra
  selettore sessione e divisore/pulsanti power (in screenshot ~30px a
  1280×800). Ridurre altezza card o distribuire lo spazio.
- Campo utente editabile con `tushios` minuscolo: sembra un campo di
  sistema, non "chi sei". Nome visualizzato ("TushiOS Live") sarebbe più
  prodotto; l'editabilità serve per multiutente, ma il default live
  potrebbe essere non editabile o con etichetta.
- "Sessione: Plasma (Wayland) ›" è gergo tecnico in faccia all'utente
  Windows. Se c'è una sola sessione sensata, nasconderla o etichettarla
  "Desktop TushiOS". (Se serve il fallback X11 per NVIDIA, etichetta
  umana: "Modalità compatibilità".)
- Pulsanti Sospendi/Riavvia/Spegni solo testo, piccoli: icone power
  coerenti aiuterebbero scansione e target touch.
- Placeholder "Password" (inglese/italiano ambiguo) vs "Mostra" italiano:
  uniformare, es. "Password" è accettabile in IT ma "Utente"/"Password"
  misti con "Accedi" si notano.

### Welcome

La migliore app del sistema. Residui:

- Header gradiente più saturo/neon del wallpaper (ciano quasi elettrico
  in alto a sinistra): a fianco del navy calmo del desktop — quando il
  desktop si vedrà — potrebbe stonare. Il sottotitolo bianco sul tratto
  ciano/blu chiaro ha contrasto borderline.
- Icone card = glifi tipografici in tile pastello (↓ ↻ + ◆ ?): pesi
  ottici incoerenti, ◆ per NVIDIA non significa nulla, "?" generico.
  È il dettaglio più "fatto in casa" di una finestra altrimenti curata:
  servono icone vere (Papirus/Breeze coerenti col resto del sistema) o
  un set disegnato.
- Chevron "›" ciano su bianco: contrasto basso, quasi decorativo.
- Footer tecnico "Modalità live · Kernel 6.18.68-2-lts · RAM 2.8 GiB ·
  x86_64": utile a noi, rumore per l'utente target. Spostare in
  "Aiuto/dettagli" o ridurre a "Sessione live".
- Modalità installata (`after-installed-1920x1080.png`): senza CTA
  primaria le 4 card si allungano e restano mezze vuote (testo centrato
  in grandi rettangoli bianchi). Meglio card a altezza naturale + una
  riga di contenuto in più, o CTA "Apri Discover".
- Dialoghi secondari fuori brand: "Primi passi"
  (`after-primi-passi.png`) è un muro di testo su fondo piatto, senza
  header/logo, con grande vuoto in basso e pulsanti agli estremi;
  NVIDIA/aggiorna (`after-driver-nvidia.png`,
  `after-aggiorna-in-live.png`) sono QMessageBox stock con icona blu
  generica e testo piccolo — e il dialog NVIDIA contiene un comando
  `sudo pacman …` in prosa, contro la promessa "senza terminale"
  dell'header installato.
- Copy: ottimo in italiano. Unico appunto, "Famigliare come Windows,
  libero come Linux" è forte ma va bene così; "Driver NVIDIA opzionali /
  Solo per schede NVIDIA: spiegazione e comando guidato" ammette il
  terminale: se il comando guidato resta, dirlo come "ti guidiamo noi"
  senza la parola comando.

### Calamares (prima pagina)

La superficie più debole dopo il desktop nero
(`boot-uefi-02/shot-calamares3.png`):

- Stock Breeze grigio: sidebar nera (fix navy in HEAD `280e6df`),
  contenuto grigio chiaro, pulsanti grigi. Zero navy/ciano nel corpo:
  sembra un altro prodotto rispetto a welcome che l'ha lanciato 10
  secondi prima. Serve almeno: accenti palette in branding.desc/QSS,
  pulsante Avanti primario in blu TushiOS.
- Logo sidebar piatto blu scuro senza gradiente né punto ciano: **non è
  il logo corrente** (`branding/logo-sizes.png`). Asset vecchio o
  rendering diverso da correggere in `tushios-calamares-config`.
- Titolo enorme "Benvenuto nel programma di installazione Calamares di
  TushiOS 0.1": parola "Calamares" da togliere (fix in HEAD), versione
  "0.1" incoerente con "0.1-alpha" di os-release/welcome, titolo che
  arriva al bordo destro. Spinner con "0" in alto a destra: elemento
  stock incomprensibile.
- Bande requisiti rosso/rosa/giallo a tutta larghezza, icone ✗/⚠ stock:
  nel caso reale (disco presente) spariscono, ma il primo impatto in VM/
  disco piccolo è un muro rosso. Testi: "E' richiesto almeno 12 GiB"
  con apostrofo invece di "È" (typo italiano visibile), "Non ci sono
  partizioni su cui installare" senza spiegazione/azione, avviso
  internet falso positivo con NAT attiva (check rimosso in HEAD).
- Selettore lingua in basso con icona monocromatica stock, allineato a
  sinistra sotto le bande: sembra incollato. "italiano (Italia)"
  minuscolo.
- Prima ancora: dialogo polkit (`shot-calamares2.png`) con titolo
  inglese "Authentication is required to run the installation program",
  icona lucchetto gialla stock, richiesta password in live. Fix polkit
  in HEAD `a45282c` dovrebbe eliminare il dialogo in live: da
  ri-verificare, perché è il primo click del percorso di installazione.

### App di sistema (Dolphin, Firefox, Konsole)

- **Dolphin** (`shot-dolphin1.png`): italiano quasi completo ma "Home"
  in inglese (titolo, breadcrumb, sidebar) mentre il resto è
  Documenti/Scaricati/Musica. Home con solo "Progetti" e "Desktop":
  le cartelle in sidebar non esistono in home — primo impatto vuoto/
  incoerente. Icone cartella blu piatte (Breeze?) da verificare contro
  Papirus promesso; pill "2 cartelle" tagliata dal bordo inferiore.
- **Firefox** (`shot-firefox3.png`): UI italiana ok, ma prima apertura
  con tab `firefox-portal-detection.com` e banner captive-portal:
  l'utente vede un URL tecnico e "È necessario accedere alla rete".
  Serve homepage/pagina iniziale TushiOS e soppressione del portal
  check visibile, o almeno new-tab pulita.
- **Konsole** (`shot-konsole1.png`, `shot-after-autotest.png`): grigio
  scuro neutro, non navy; prompt ciano/blu coerente. Toolbar con icone
  sparse e azioni in grigio. Non è superficie utente target, ma è ciò
  che si vede in ogni screenshot di diagnosi: un profilo Konsole navy
  costerebbe poco.
- **Finestre in generale**: decorazioni Breeze chiare con pulsanti
  ⌄⌃✕ a destra, titoli centrati. Coerenti tra loro, ma il "Win11-like"
  promesso (pannello centrato, angoli, mica) non si giudica finché
  pannello e tema Plasma veri non sono a schermo. Welcome/Calamares/
  Dolphin hanno tre grigi diversi.

### Tipografia e palette — coerenza trasversale

- Palette: coerente e ben applicata dove il brand arriva (GRUB, SDDM,
  welcome, branding). Rotture: Calamares grigio/rosso, KDE stock
  arancio, Dolphin/Firefox bianco-grigio, Konsole grigio, countdown GRUB
  grigio, dialoghi stock blu. La palette in
  `packages/tushios-branding/branding/palette.json` è completa (19
  colori, forse troppi: sky/cyan/cyanPale/teal e violet/purple si
  sovrappongono; in pratica si usano navy, blue, cyan, violet).
- Tipografia: quattro voci — Inter (SDDM/welcome), sans GRUB (pf2
  custom, resa larga/bold), bitmap syslinux, Noto/Breeze (KDE/
  Calamares). Inter è la scelta giusta; va verificato che Plasma lo usi
  davvero ovunque (kdeglobals/skel) e che Calamares lo erediti, o la
  welcome sembrerà sempre "l'app bella" in un sistema di un altro.
- Italiano: complessivamente eccellente, è un differenziatore vero.
  Residui inglesi/gergo: countdown syslinux (fix HEAD), polkit (fix
  HEAD), "Home" Dolphin, "No error information", "Plasma (Wayland)",
  "Password", footer kernel/RAM, "E'" in Calamares, URL portal Firefox.
  Nessuno grave da solo; insieme dicono "traduzione quasi finita".

## Polish residui prioritizzati

P0 = blocca la percezione "prodotto vero". P1 = incoerenza visibile nel
percorso principale. P2 = raffinamento. "Scope" = agente/workstream
suggerito; questa review non ha toccato nulla fuori dal proprio scope.

| # | Pri | Intervento | Evidenza | File da toccare | Scope |
|---|---|---|---|---|---|
| 1 | P0 | Ri-verificare a schermo il desktop vero post-`25d3f5a` (wallpaper bloom, pannello centrato, Start, tray, orologio, icona installer) e pubblicare lo screenshot: oggi non esiste prova visiva del desktop TushiOS | `boot-uefi-02/shot-desktop-stock.png` (nero), `boot-uefi-01/shot-default-config-desktop2.png` (stock) | — (test) | QA/boot |
| 2 | P0 | Attivare Plymouth (tema già pronto) o comunque splash navy con logo tra GRUB e SDDM/desktop: eliminare il nero lungo | `boot-uefi-02/shot-0060s→0540s.png`, mock `branding/plymouth-mock.png` | `iso/airootfs/etc/mkinitcpio.conf.d/`, cmdline in `iso/grub/`, `iso/syslinux/`; asset in `packages/tushios-branding/plymouth/` | boot/branding |
| 3 | P0 | Calamares in palette: logo corrente con gradiente+punto, accenti navy/ciano, Avanti primario blu, titolo corto "Installa TushiOS", versione coerente 0.1-alpha, fix "È", niente spinner stock | `boot-uefi-02/shot-calamares3.png` | `packages/tushios-calamares-config/` (branding.desc, QSS, logo) | calamares |
| 4 | P0 | Ri-verificare che in live "Installa TushiOS" non chieda più password (polkit `a45282c`) e che l'icona desktop sia il logo TushiOS senza badge "!" | `shot-calamares2.png`, `shot-default-config-desktop2.png` | `iso/airootfs/etc/polkit-1/`, launcher skel/Desktop | live/installer |
| 5 | P1 | Lock screen brandizzata (wallpaper bloom, utente, hint) per il sistema installato; verificare che in live resti disattivata | `boot-uefi-01/shot-wake1.png` | skel `kscreenlockerrc`, tema lock Plasma in skel | skel/desktop |
| 6 | P1 | Fallback desktop mai stock: se skel/appletsrc fallisce, wallpaper e pannello devono comunque essere TushiOS (default di sistema, non solo skel) | `shot-default-config-desktop2.png`, `shot-show-desktop.png` | `iso/airootfs/etc/xdg/` (default Plasma), skel appletsrc | skel/desktop |
| 7 | P1 | GRUB: logo nel tema, selezione arrotondata/inset, countdown in palette, contrasto sottotitolo/footer, voce grafica sicura più scopribile | `boot-uefi-02/shot-0007s.png` | `iso/grub/themes/tushios/`, `iso/grub/grub.cfg` | boot |
| 8 | P1 | Syslinux: padding voce selezionata (A tagliata), via barra nera vuota, allineare voci a GRUB, splash con stesso crop del wallpaper | `boot-bios-02/shot-0004s.png` | `iso/syslinux/*.cfg`, `iso/syslinux/splash.png` | boot |
| 9 | P1 | Welcome: icone vere al posto dei glifi ↓↻+◆?, chevron con contrasto, footer senza kernel/RAM, dialoghi secondari in stile welcome (niente QMessageBox stock, niente comando sudo in prosa) | `welcome/after-live-1920x1080.png`, `after-primi-passi.png`, `after-driver-nvidia.png` | `packages/tushios-welcome/` | welcome |
| 10 | P1 | Dolphin: "Home"→"Casa"/"Home" coerente in IT, creare davvero Documenti/Scaricati/Immagini/Musica/Video in home, icone Papirus verificate | `boot-uefi-02/shot-dolphin1.png` | skel `user-dirs.dirs`, firstboot/skel home, kdeglobals icone | skel/desktop |
| 11 | P1 | Firefox: pagina iniziale/new-tab TushiOS, niente tab portal-detection visibile al primo avvio | `boot-uefi-02/shot-firefox3.png` | profilo/policies Firefox in airootfs o skel | apps |
| 12 | P2 | SDDM: card più bassa (618u→~606u) o spazio ridistribuito, sessione con etichetta umana/nascosta se unica, icone power, nome utente visualizzato | `boot-bios-02/shot-sddm2.png` | `packages/tushios-branding/sddm/Main.qml` (+pkgrel/sha256) | branding |
| 13 | P2 | Inter ovunque: verificare font Plasma/Calamares/Konsole; profilo Konsole navy | screenshot app varie | skel `kdeglobals`, `konsolerc`, config Calamares | skel/desktop |
| 14 | P2 | Palette: ridurre i colori "ufficiali" a quelli usati (navy, blue, cyan, violet, light, muted) o documentare quando usare sky/teal/purple | `branding/palette.png` | `packages/tushios-branding/branding/palette.json/.css` | branding |
| 15 | P2 | Evidenze: prossima run con screenshot di desktop vero, Start aperto, Calamares post-fix, Plymouth, lock screen installata — le superfici P0/P1 non hanno ancora prova visiva | tutto `docs/test-evidence/` | — (test) | QA/boot |

## Fix asset branding applicati in questa review

Nessuno. Gli asset in `packages/tushios-branding/` (logo multi-size,
wallpaper 1080p/4K, palette, tema SDDM, Plymouth) sono coerenti tra loro
e con gli screenshot buoni; i difetti visti sono di **integrazione**
(desktop che non carica, Plymouth non attivato, logo vecchio in
Calamares, stock KDE/Calamares) e stanno fuori dallo scope H6 o sono già
corretti in HEAD in attesa di ri-verifica. L'unico ritocco in scope
sarebbe l'altezza card SDDM (#12): è un cambio da una riga in
`Main.qml`, ma senza ri-render/QEMU in questo workstream non lo applico
alla cieca insieme a bump pkgrel/sha256; va fatto dal workstream branding
con screenshot prima/dopo del greeter.

## Nota sulle evidenze

Le run 01/02 restano preziose come "prima": GRUB tofu → GRUB brandizzato
e syslinux grigio/mojibake → splash navy dimostrano che il polish sta
funzionando dove viene applicato. Il rischio ora è dichiarare chiusi i
P0 sulla base dei fix in HEAD (`25d3f5a`, `280e6df`, `a45282c`) senza la
prova visiva: per un prodotto che si vende sull'aspetto, **lo screenshot
è il test**.
