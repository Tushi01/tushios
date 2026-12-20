# Audit ISO13 — Area D: Gaming + Store + Profiles

Solo audit, nessun codice modificato. Repo `~/workspace/tushios`, HEAD
`511cb39` (commit ISO12; "ISO13" è il nome del giro di audit, non una
build verificata qui). Evidenze lette: `packages/tushios-gaming/`
(1052 righe GUI/CLI + helper 93), `packages/tushios-windows-apps/`
(GE-Proton S1), `packages/tushios-welcome/` (2042 righe),
`docs/GAMING.md`, `docs/WINDOWS-APPS.md`, `iso/packages.x86_64`,
`iso/pacman.conf`, `iso/airootfs/` (skel, firstboot, systemd),
`packages/tushios-calamares-config/`, `packages/tushios-updater/`,
db sync locali `.build-env/archroot/var/lib/pacman/sync`
(core/extra/multilib, snapshot 2026-12-20) e
`docs/test-evidence/build/rebuild-11/{mkarchiso.log,pkglist.x86_64.txt}`.
Dimensioni/versioni citate = snapshot db sync, da riverificare a build.

## Verdetto in breve

| Area | Stato | Giudizio |
|---|---|---|
| Gaming opt-in | Finestra `tushios-gaming` in ISO, Steam/Heroic/Lutris/GameMode **non** preinstallati, installazione 1-clic verificata prima, helper pkexec con allowlist, `-Syu` completo | Architettura giusta, gate hardware ancora aperto (dichiarato in `docs/GAMING.md`) |
| GE-Proton S1 | Pinnato `GE-Proton11-19`, ~600 MB on-demand con SHA512, umu in ISO, link in Steam | Solido; un solo proprietario (`tushios-windows-apps`), gaming legge solo lo stato: nessuna duplicazione del download |
| Stack Vulkan/lib32 in ISO | ICD 64-bit intel/radeon/nouveau/swrast espliciti, ma provider `vulkan-driver`/`lib32-vulkan-driver` **impliciti** | **Bug P0**: la build ha scelto di default `nvidia-utils`+`lib32-nvidia-utils` (vedi §1.3) |
| Modalità Gaming on/off | Solo `gamemoderun` anteposto al launcher, spunta in finestra, nessuno stato persistente | On/off vero non esiste; il wrap del launcher è semanticamente sbagliato (§1.5) |
| Store | Discover+Flatpak+Flathub di sistema, niente PackageKit, notifier mascherato, aggiornamenti Flatpak in `tushios-updater` | **Niente store custom**: migliorare integrazione/curatela (§2) |
| Profili Minimal/Gaming/Creator/Office/Laptop | **Non esistono**: niente stato, niente bundle, niente UI; solo scheda welcome Gaming + 4 app suggerite | Fattibili come bundle additivi reversibili post-install, mai rimozioni (§3) |

---

## 1. Gaming

### 1.1 Cosa c'è in ISO, cosa è opt-in, cosa manca

Da `iso/packages.x86_64` (blocchi grafica, [tushios], Wine):

| Pacchetto | In ISO? | Evidenza / nota |
|---|---|---|
| `tushios-gaming` | **Sì** | riga 380; finestra+CLI+helper polkit, deps solo python/PyQt6/polkit/pacman/pciutils |
| `umu-launcher` | **Sì** | riga 401, multilib 1.4.4-1; tira stack lib32 (vedi P0 §1.3) |
| `wine`, `wine-mono/gecko`, `winetricks`, `vkd3d`, `icoutils` | **Sì** | righe 390–395 |
| `mesa`, `vulkan-intel/radeon/nouveau/swrast`, `intel-media-driver`, `switcheroo-control`, `power-profiles-daemon` | **Sì** | righe 95–126 |
| `steam` | No, opt-in | multilib 1.0.0.87-3, 19,4 MiB dl; helper allowlist |
| `lutris` | No, opt-in | extra 0.5.23-2, 2,5 MiB dl / 14,2 MiB inst (+chiusura) |
| Heroic | No, opt-in Flatpak | assente da core/extra/multilib (verificato db sync) → Flathub `com.heroicgameslauncher.hgl`, `--system` |
| `gamemode`+`lib32-gamemode` | No, opt-in | extra+multilib, ~89 KiB dl totali: il più piccolo, eppure non preinstallato (coerente con opt-in, ma vedi §1.5) |
| `mangohud`+`lib32-mangohud` | **Assente, nemmeno opt-in** | extra/multilib 0.8.4-1, 2,0+1,6 MiB dl, 10,1+6,7 MiB inst; deps python-matplotlib/numpy (pesanti) |
| `gamescope` | **Assente, nemmeno opt-in** | extra 3.17.2-1, 1,3 MiB dl / 4,7 MiB inst |
| `goverlay` | Assente | extra 2.1.1-1 ma 12,5 MiB dl / 38 MiB inst: GUI config MangoHud, sproporzionata |
| `vulkan-tools` | Non esplicito | non in lista; presente nel pkglist rebuild-11 come dipendenza transitiva, ma `docs/GAMING.md` lo dichiara "non in ISO": **documentazione e build divergono**, da allineare |
| `dxvk` | Assente dai repo | confermato: non in core/extra/multilib (solo AUR `dxvk-bin`); in modalità gioco DXVK arriva dentro GE-Proton, in modalità standard si resta su wined3d. L'optdepend `dxvk` in `tushios-windows-apps/PKGBUILD` è quindi **morto** (mai soddisfacibile da repo ufficiali) |
| ProtonUp-Qt, Bottles | Assenti dai repo | scelta già documentata e corretta (AUR/Flathub, scelte tecniche esposte) |
| Controller: `antimicrox`, `sc-controller`, `joyutils`, `linuxconsole` | Assenti, nemmeno opt-in | tutti in extra, piccoli (49 KiB–2 MiB dl). `steam-devices` arriva come dep di Steam. Nessuna storia controller fuori da Steam |

Multilib è attivo sia in build (`iso/pacman.conf`) sia sul sistema
installato (`iso/airootfs/etc/pacman.conf`: core/extra/multilib,
[tushios] commentato): l'opt-in Steam/GameMode è quindi installabile
davvero, non solo promesso.

### 1.2 `tushios-gaming`: punti forti (evidenze)

- Catalogo chiuso `CATALOG` (steam/heroic/lutris/gamemode), nessun nome
  pacchetto dall'utente; helper root unico via pkexec, policy
  `org.tushios.gaming` `auth_admin_keep`, allowlist
  steam/lutris/gamemode+lib32, `pacman -Syu --needed --noconfirm`,
  niente shell, override di test ignorati sotto pkexec.
- Verifica prima di proporre: `pacman -Si` + stima chiusura dipendenze
  in sola lettura (virtuali saltate, dichiarato), `flatpak remote-info`
  per Heroic; conferma con fonte/versione/dimensioni/spazio libero;
  errori in italiano umano; dry-run; CLI `stato/installa/avvia/run`.
- Mai kill, mai aggiornamenti parziali, snap-pac pre-transazione:
  coerente con le regole del progetto.
- GE-Proton solo in lettura via `tushios-windows giochi stato` con
  fallback file noti; pulsante rimanda a «Programmi Windows».
- 26 test unit/mock (`tests/test_gaming.py`), 11 in
  `test_giochi.py`, 58 in welcome. Gate hardware (installazione vera,
  gioco vero, NVIDIA vera) **aperto e dichiarato** in `docs/GAMING.md`:
  niente di quanto sotto è dimostrato su ferro.

### 1.3 P0 — Provider Vulkan impliciti: NVIDIA-utils in ISO senza dirlo

`iso/packages.x86_64` dichiara gli ICD 64-bit Mesa ma **nessun**
`lib32-vulkan-*` e nessun provider esplicito per `vulkan-driver` /
`lib32-vulkan-driver`, che sono dipendenze virtuali di `umu-launcher`
(e di Steam). Evidenza build rebuild-11
(`docs/test-evidence/build/rebuild-11/mkarchiso.log`):

```
:: There are 13 providers available for lib32-vulkan-driver:
   1) lib32-nvidia-utils  2) lib32-vulkan-asahi ... 7) lib32-vulkan-intel
   8) lib32-vulkan-nouveau ... 11) lib32-vulkan-radeon 12) lib32-vulkan-swrast
Enter a number (default=1):
```

Risultato nel pkglist rebuild-11: **`nvidia-utils 620.85.02-1` e
`lib32-nvidia-utils 620.85.02-1` in ISO** (snapshot db sync:
~337 MiB dl / 1012 MiB inst + ~118 MiB dl / 576 MiB inst), mentre
`lib32-vulkan-intel/radeon/nouveau/swrast` **non** ci sono. Conseguenze:

1. **Peso ISO**: centinaia di MiB compressi per un driver che la
   narrazione di prodotto dichiara opt-in ("Driver NVIDIA opzionali",
   scheda welcome; gaming: "qui non si installano driver"). Il modulo
   kernel NVIDIA non c'è (niente `nvidia-open-lts`), quindi è peso
   quasi tutto inutile finché l'utente non installa il driver vero.
2. **Rilevamento Vulkan falsato**: `vulkan_status()` classifica gli ICD
   dai file in `/usr/share/vulkan/icd.d`; l'ICD NVIDIA di
   `nvidia-utils` è un file presente anche senza modulo kernel caricato
   → livello "hardware" e messaggio "Vulkan è pronto sulla scheda
   grafica" anche su PC Intel/AMD o NVIDIA-nouveau dove quell'ICD non
   enumera nessun device. Stesso motivo per cui l'avviso "NVIDIA senza
   Vulkan completo" (`gpu_report`: solo se `level != "hardware"`) può
   **non scattare proprio sul portatile ibrido** Intel+NVIDIA: l'ICD
   Intel rende il livello hardware e maschera la dGPU senza driver.
3. **Giochi 32-bit su Intel/AMD**: `lib32-vulkan-driver` risulta già
   soddisfatto da `lib32-nvidia-utils`, quindi installando Steam dopo
   pacman non propone `lib32-vulkan-intel/radeon`: i titoli 32-bit
   (e Proton con componenti 32-bit) su iGPU Intel/AMD restano senza ICD
   Vulkan 32-bit finché qualcuno non lo installa a mano. È il classico
   "il gioco non parte / va lentissimo" inspiegabile per l'utente.
4. **Non deterministico**: la scelta dipende dall'ordine dei provider
   nei db sync del giorno di build; un riordino upstream cambia l'ISO
   in silenzio.

Fix (proposta D1 sotto): ICD lib32 espliciti in lista
(`lib32-vulkan-intel/radeon/nouveau/swrast`, snapshot inst
43+18+15+? MiB) e verifica che `nvidia-utils` esca dal pkglist; o, se
si vuole NVIDIA-utils in ISO, dichiararlo e motivarlo in
`docs/PACKAGES.md` come per ogni altro pacchetto.

### 1.4 Rilevamento GPU: buono il parsing, debole la semantica Vulkan

- `parse_lspci` (`lspci -nnk`, classi 0300/0302/0380, vendor da ID PCI,
  driver in uso) + fallback `/sys/class/drm`: solido, testato su ibrido
  Intel+NVIDIA. Ma è il **secondo** parser GPU del progetto: welcome ha
  il suo (`parse_lspci_hardware`, con generazione NVIDIA
  Turing/Maxwell/Kelper che gaming non conosce). Due verità possibili
  sulla stessa scheda (welcome: "920MX, resta nouveau"; gaming: "NVIDIA
  senza Vulkan, installa il driver opzionale" — su Maxwell quel driver
  non esiste). Da unificare in un modulo condiviso o facendo leggere a
  gaming la generazione.
- Vulkan = presenza file ICD, non enumerazione device: oltre al P0,
  un ICD Mesa presente ma con device che fallisce il probing (caso
  storico ibrido X541U) risulta "pronto". `vulkaninfo --summary` è usato
  solo se presente e solo per elencare `deviceName`, non per decidere il
  livello. Con `vulkan-tools` già transitivamente in ISO (rebuild-11),
  dichiararlo esplicito costa ~0,5 MiB dl e rende la diagnosi vera
  (device enumerati, tipo GPU/CPU) invece che inferita dai file.
- Nessun controllo ICD 32-bit (`/usr/lib32` o icd.d 32-bit), nessun
  `DRI_PRIME`/`switcheroo-control` usato: `switcheroo-control` è in ISO
  ma gaming si limita a una nota testuale "controlla nelle impostazioni
  del gioco quale scheda usa". Su ibrido, "Avvia" da gaming non forza la
  dGPU né offre "usa la scheda dedicata".
- `docs/GAMING.md` elenca ICD in ISO senza `vulkan-nouveau` (aggiunto
  dopo): doc da allineare.

### 1.5 Modalità Gaming on/off: non esiste come stato

Oggi "modalità Gaming" = GameMode installato + spunta "Usa la modalità
Gaming quando possibile" (default attiva, **non persistente**: nessun
file di config in tutto il pacchetto) + `gamemoderun` anteposto al
comando del **launcher**:

- `gamemoderun steam|lutris`: GameMode registra il PID del launcher,
  che resta vivo dopo la chiusura del gioco (Steam/Lutris in tray) →
  governor/priorità restano "da gioco" a tempo indeterminato, contro il
  testo in finestra ("prestazioni al massimo finché giochi, poi tutto
  torna normale da solo"). Il modo corretto per Steam è la launch option
  per-gioco `gamemoderun %command%`, che gaming non imposta né spiega.
- `gamemoderun flatpak run com.heroicgameslauncher.hgl`: il processo
  registrato è fuori dalla sandbox, il gioco gira dentro: l'ottimizzazione
  è al meglio parziale (governor sì, renice/ioprio sul gioco no) e il
  client GameMode dentro Flatpak non parla col demone senza permessi
  D-Bus dedicati. Presentarlo come equivalente agli altri è fuorviante.
- Nessun `gamemode.ini` TushiOS (renice, ioprio, `desiredgov`,
  integrazione power-profiles-daemon che è già in ISO), nessuna
  inibizione notifiche/screensaver/sospensione durante il gioco, nessun
  toggle globale on/off con stato visibile (tray/Impostazioni), nessuna
  disinstallazione di ciò che l'opt-in ha installato (helper sa solo
  `install`; rimozione = terminale, contro la promessa no-terminale).
- Installare i 4 opt-in = 4 transazioni `-Syu` separate (4 conferme,
  password con `auth_admin_keep` aiuta solo entro pochi minuti): manca
  il bundle "installa tutto il necessario" in una transazione.
- `tushios-gaming run -- <comando>` esiste per assistenza ma nessun
  utente ex-Windows lo scoprirà; manca "aggiungi gioco alla modalità
  Gaming" da GUI (desktop file, launch option Steam).

### 1.6 GE-Proton S1 (`tushios-windows-apps`): stato

- Pinnato `GE-Proton11-19` (URL GitHub GloriousEggroll, dimensione
  599002993 B, SHA512+SHA256, blocklist 11-18 ritirata), download
  on-demand ~600 MB con controllo spazio (3×), estrazione sicura
  (niente path assoluti/`..`), marker JSON, rimozione pulita inclusi i
  symlink in `compatibilitytools.d` di Steam esistente, mai alberi Steam
  creati dal nulla. Motore per-app standard/gioco con riconoscimento e
  override; umu-run con prefix isolato; DXVK/VKD3D-Proton quelli dentro
  GE-Proton, niente copie dal sistema in modalità gioco.
- Gap minori: (a) se Steam viene installato **dopo** GE-Proton, il link
  in `compatibilitytools.d` avviene solo al prossimo
  `ensure_ge_proton`/avvio gioco Windows — gaming mostra
  `steam_linked` ma non offre "collega ora"; (b) aggiornamento GE-Proton
  = nuova versione del pacchetto TushiOS (scelta dichiarata, ok) ma
  nessun avviso in finestra quando la pinnata invecchia; (c) optdepend
  `dxvk` morto (§1.1); (d) gate S1 su GPU vera ancora aperto, condiviso
  con gaming.

---

## 2. Store: Discover/Flatpak oggi, e perché non uno store custom

### 2.1 Configurazione attuale (evidenze)

- In ISO: `flatpak`, `discover`, `flatpak-kcm`, `fwupd`,
  `xdg-desktop-portal(-kde)` (`iso/packages.x86_64` blocco Flatpak).
  Backend Flatpak compilato in `discover` su Arch; **`packagekit-qt6`
  escluso di proposito**: Discover gestisce solo Flatpak+fwupd, il
  sistema si aggiorna con `tushios-updater` (`-Syu` completo+snapshot),
  niente parziali via PackageKit. Decisione corretta e documentata
  (`docs/PACKAGES.md` punto 2).
- Flathub di sistema: tre strade convergenti — postinstall Calamares
  (`flatpak remote-add`, timeout 60), `tushios-flathub.service`+timer
  30 min con stamp `/var/lib/tushios/flathub-done`, dispatcher
  NetworkManager che ritenta a connessione attiva; appstream pre-scaricato
  best-effort. Ridondanza voluta (primo login offline), ma è logica
  duplicata da tenere allineata in 3 posti.
- Notifier Discover **mascherato** in skel (`Hidden=true`, risparmio
  30–60 MB su 4 GB, `docs/PERF-4GB.md` §5): niente badge aggiornamenti
  Flatpak/fwupd in tray. Compensato da `tushios-updater`, che fa anche
  `flatpak update` di sistema **e** `--user`: gli aggiornamenti app non
  dipendono da Discover aperto. Buon equilibrio, ma l'utente che installa
  da Discover e non apre mai l'updater non vede mai "aggiornamenti
  pronti" per le app: da dichiarare in welcome/FAQ o da coprire con un
  controllo leggero nell'updater stesso.
- Discover è nei preferiti/launcher skel; welcome lo chiama "il negozio
  delle app", scheda "Installa app", e le 4 app suggerite
  (`SUGGESTED_APPS`: Thunderbird, Signal, OBS, Discord) aprono
  `appstream://<id>` in Discover: installazione sempre confermata lì,
  mai silenziosa. Gli id sono **da verificare in VM** (commento nel
  codice): gate aperto.
- Nessuna configurazione Discover in airootfs/skel (niente `discoverrc`,
  niente categorie/collezioni curate, niente branding store), nessun
  override Flatpak (tema/font/permessi), nessuna app Flatpak
  preinstallata (scelta dichiarata).

### 2.2 Gap e duplicazioni

1. **Doppie vie per la stessa app, senza guida**: Steam nativo da
   gaming vs Steam Flatpak (`com.valvesoftware.Steam`) in Discover;
   Lutris nativo vs `net.lutris.Lutris`; Heroic solo Flatpak ma
   installato da gaming con `--system` mentre da Discover l'utente può
   finire in `--user` (l'updater copre entrambi, ma stato/dimensioni in
   gaming guardano entrambi gli scope: ok). Le versioni Flatpak di
   Steam/Lutris hanno limiti noti (accesso librerie, GameMode, driver
   32-bit): l'utente ex-Windows che cerca "Steam" nello store trova
   quella sbagliata per TushiOS e nessuno glielo dice.
2. **App Arch invisibili nello store**: senza PackageKit, in Discover
   non esistono OBS/Kdenlive/Blender nativi (extra) né gli opt-in gaming
   nativi; `archlinux-appstream-data` è dipendenza di discover, quindi
   va verificato in VM se compaiono schede non installabili (confusione)
   o non compaiono affatto (catalogo più povero del reale).
3. **Curatela quasi assente**: 4 app suggerite hardcoded, nessuna
   collezione per uso (giochi/creator/ufficio), nessuna scheda
   "consigliate da TushiOS" dentro Discover, testi welcome generici.
   È il punto dove uno store custom sembra attraente — ma è curatela,
   non infrastruttura.
4. **Tema/integrazione Flatpak**: app GTK Flatpak senza tema Breeze
   garantito, font di sistema non necessariamente visibili, permessi
   sandbox scoperti solo quando qualcosa non funziona; `flatpak-kcm`
   c'è ma welcome non lo presenta ("permessi delle app" è un concetto
   da ex-Windows/Android che andrebbe introdotto).
5. Aggiornamenti firmware fwupd in Discover senza notifier: stesso
   problema di visibilità del punto §2.1.

### 2.3 Verdetto: niente store custom, integrare meglio

Uno store TushiOS significherebbe reimplementare catalogo AppStream,
ricerca, schede, screenshot, recensioni/ratings, gestione runtime e
permessi Flatpak, pagamenti/donazioni, moderazione, i18n, accessibilità
— in concorrenza con Discover che è già in ISO, tradotto e mantenuto da
KDE. Costo/rischio sproporzionati per un progetto che ha già 3 finestre
proprie da mantenere (welcome, gaming, windows-apps) e gate hardware
aperti. Il valore differenziale cercato (curatela in italiano umano,
bundle per profilo, niente scelte tecniche) si ottiene **sopra**
Discover:

- collezioni curate in welcome/gaming che aprono `appstream://` in
  Discover (meccanismo già esistente, da estendere e verificare);
- installazioni native via helper allowlist già esistente (gaming),
  generalizzato ai profili (§3);
- eventuale `discoverrc` in skel solo dopo aver verificato le chiavi
  supportate da discover 6.8.4 (niente chiavi inventate);
- testi che dicono dove sta cosa: "Steam: installalo da TushiOS Gaming,
  non da Discover" e viceversa per le app Flatpak.

---

## 3. Profili Minimal/Gaming/Creator/Office/Laptop

### 3.1 Cosa esiste oggi: niente, con tre embrioni

- Nessun concetto di profilo nel codice: nessun file di stato
  (`~/.config/tushios/` contiene solo `welcome-done`), nessuna UI di
  scelta, nessun bundle, nessuna rimozione guidata. Grep
  profil/minimal/creator/office/laptop su welcome/gaming/roadmap:
  solo "profilo archiso" e testi generici.
- Embrioni riusabili: (a) scheda welcome "Giochi: Steam e altro" →
  finestra gaming opt-in (il profilo Gaming in nuce, ma 4 installazioni
  separate); (b) `SUGGESTED_APPS` + Assistant hardware-aware in welcome
  (suggerimenti prudenti, opt-in, mai silenziosi: il tono giusto per i
  profili); (c) `power-profiles-daemon` + PowerDevil in ISO (base del
  profilo Laptop), ma `powerdevilrc` in skel è **solo-live** e il
  postinstall lo rimuove dall'installato: sull'installato valgono i
  default Plasma, nessuna taratura laptop TushiOS.
- Calamares: sequenza welcome→locale→keyboard→partition→users→summary,
  nessun modulo netinstall/packagechooser: scelta profilo in installer
  richiederebbe rete+repo durante l'installazione e allungherebbe il
  percorso critico. **Post-install in welcome** è il posto coerente con
  gaming/driver NVIDIA (opt-in, snapshot, `-Syu` completo).

### 3.2 Fattibilità reversibile senza rimuovere fondamentali

Regola proposta: **i profili aggiungono, non tolgono**. Il sistema base
(Firefox, LibreOffice, VLC, GIMP, Discover, Wine, snapshot, updater) è
il contratto della ISO e resta sempre; un profilo è:

1. un bundle di installazioni opt-in (pacchetti Arch via helper
   allowlist `-Syu` in **una** transazione + Flatpak Flathub), con
   conferma unica fonte/dimensioni/spazio come già fa gaming;
2. impostazioni utente reversibili (preferiti launcher, power profile,
   effetti) con backup dei valori precedenti;
3. un manifest di stato `~/.config/tushios/profiles.json` che registra
   cosa il profilo ha aggiunto (pacchetti espliciti, flatpak, chiavi
   config toccate con valore precedente): "Rimuovi profilo" rimuove
   **solo ciò che il manifest elenca e che non era già presente prima**,
   con snapshot pre-rimozione e conferma; le dipendenze condivise le
   decide pacman (`-Rns` mirato agli espliciti registrati, mai `-Rc`
   a cascata cieca). Se l'utente ha poi installato altro che dipende da
   quei pacchetti, la rimozione fallisce in italiano umano e non forza.

Così Minimal non può essere "togli LibreOffice/GIMP": rimuovere
fondamentali preinstallati risparmia disco ma non peso ISO, rompe le
aspettative ("dov'è Word?") e crea sistemi divergenti da supportare.
Minimal onesto = "nessun bundle + alleggerisci" (effetti KWin ridotti,
autostart non essenziali spenti, niente app suggerite) oppure, in
futuro, variante ISO separata (costo build/test doppio: sconsigliata
ora). Da dirlo chiaramente all'utente invece di promettere un
dimagrimento che non avviene.

### 3.3 Contenuto plausibile per profilo (snapshot db sync)

| Profilo | Aggiunge (opt-in) | Note evidenze |
|---|---|---|
| Minimal | Niente pacchetti; effetti/autostart alleggeriti, reversibile | Vedi sopra: mai rimozione fondamentali |
| Gaming | Steam+Lutris+Heroic+GameMode in una transazione, MangoHud opt-in separato, GE-Proton proposto (600 MB, conferma dedicata), launch option GameMode guidata | §1; MangoHud deps matplotlib/numpy: dichiarare peso reale chiusura |
| Creator | OBS Studio (extra 33.0.3, 7,2 MiB dl; già suggerito via Flatpak: scegliere **una** via), Kdenlive (extra, 19,3 MiB dl / 93 MiB inst), Blender (extra, 204 MiB dl / 440 MiB inst: conferma peso esplicita), Audacity (extra, 11,6 MiB dl); GIMP già in ISO | Tutti in extra: nessun bisogno di Flatpak; duplicazione OBS nativo/Flatpak da risolvere a favore di una via |
| Office | LibreOffice già in ISO (+font metrici già in skel); Thunderbird (extra 162.0 ma 87 MiB dl / 318 MiB inst, oppure Flatpak già suggerito: una via), Signal/Discord già suggeriti | OnlyOffice **assente** dai repo Arch (solo AUR/Flatpak): se lo si vuole, è Flatpak dichiarato. Office è il profilo più "già fatto": valore = posta+account guidati, non pacchetti |
| Laptop | Nessun pacchetto pesante: power-profiles-daemon già in ISO → profilo energetico bilanciato/risparmio, taratura PowerDevil installato (timeout batteria, coperchio), eventuale limite carica se supportato dall'hardware | **Non** aggiungere TLP insieme a power-profiles-daemon (conflitto noto di gestione): scegliere ppd, già presente e integrato in Plasma. Rilevamento batteria/portatile oggi assente in welcome/gaming: da aggiungere (sysfs `power_supply`, DMI chassis) prima di proporre il profilo solo a chi serve |

---

## 4. Duplicazioni (sintesi)

1. Parser GPU lspci ×2 (welcome con generazione NVIDIA, gaming senza) e
   due messaggi potenzialmente contraddittori sulla stessa scheda.
2. Tre vie di installazione app (Discover/Flatpak, helper gaming
   pacman, GE-Proton download proprio) senza catalogo unico: OBS,
   Steam, Lutris, Thunderbird raggiungibili da più strade con esiti
   diversi.
3. Flathub remote-add in 3 posti (postinstall, servizio+timer,
   dispatcher NM): ridondanza voluta ma da tenere sincronizzata a mano.
4. Stato GE-Proton letto da gaming con fallback file-noti duplicato
   rispetto alla CLI canonica (giustificato, ma è un secondo contratto
   implicito sui path di `tushios-windows-apps`).
5. `docs/GAMING.md` vs build: `vulkan-tools` "non in ISO" ma nel
   pkglist; ICD `vulkan-nouveau` assente dalla doc; optdepend `dxvk`
   morto nei PKGBUILD/docs.

## 5. Proposte prioritizzate

Formato: problema / miglioramento / file / rischio / impatti / test.

### P0

**D1. Provider Vulkan espliciti, fuori nvidia-utils implicito**
- Problema: §1.3 — ISO con `nvidia-utils`+`lib32-nvidia-utils`
  (~455 MiB dl snapshot) scelti dal default pacman, ICD 32-bit
  Intel/AMD/nouveau assenti, rilevamento Vulkan falsato.
- Miglioramento: aggiungere a `iso/packages.x86_64`
  `lib32-vulkan-intel`, `lib32-vulkan-radeon`, `lib32-vulkan-nouveau`,
  `lib32-vulkan-swrast` (e valutare `vulkan-tools` esplicito, ~0,5 MiB);
  verificare che `nvidia-utils`/`lib32-nvidia-utils` escano dal pkglist
  e che nessun altro provider implicito resti (controllo pkglist in CI/
  release checklist: grep provider noti).
- File: `iso/packages.x86_64`, `docs/PACKAGES.md`, `docs/GAMING.md`.
- Rischio: basso; peso ISO netto in calo nonostante gli ICD lib32
  (~76 MiB inst snapshot contro ~1588 MiB inst nvidia-utils+lib32).
  Attenzione: chi ha già installato il driver NVIDIA vero dopo
  l'installazione non deve perderlo in upgrade (pacman lo gestisce:
  `nvidia-utils` resta se richiesto da `nvidia-open-lts`).
- Impatti: giochi 32-bit/Proton su Intel/AMD funzionanti; messaggio
  Vulkan onesto; coerenza con narrazione driver opt-in.
- Test: rebuild + diff pkglist (niente nvidia-*, ICD lib32 presenti);
  VM: `vulkaninfo --summary` 64/32-bit; gioco 32-bit o
  `umu-run` su iGPU Intel; autotest nuovo check ICD.

**D2. Rilevamento Vulkan/GPU veritiero e unico**
- Problema: §1.4 — livello Vulkan da file ICD, avviso NVIDIA mascherato
  su ibridi, due parser divergenti, Maxwell indirizzato a un driver
  inesistente.
- Miglioramento: livello da enumerazione device (`vulkaninfo` se
  presente, dichiarato in ISO con D1) con fallback file dichiarato
  come tale; avviso NVIDIA per-scheda (dGPU senza device Vulkan →
  avviso anche se iGPU è ok) riusando `nvidia_generation()` di welcome;
  a tendere modulo hardware condiviso tra welcome e gaming.
- File: `packages/tushios-gaming/tushios-gaming.py`,
  `packages/tushios-welcome/tushios-welcome.py`, test di entrambi.
- Rischio: medio-basso (logica di classificazione, mock esistenti da
  estendere); nessun impatto su installazioni.
- Impatti: niente falsi "Vulkan pronto"; rimando driver corretto per
  generazione.
- Test: unit mock (ibrido Intel ok + NVIDIA senza device; ICD presente
  ma 0 device; solo lavapipe); gate hardware esistente in GAMING.md.

### P1

**D3. Modalità Gaming vera: stato persistente, per-gioco, reversibile**
- Problema: §1.5 — wrap launcher semanticamente sbagliato, spunta non
  persistente, niente on/off, niente disinstallazione.
- Miglioramento: config utente `~/.config/tushios/gaming.json`
  (gamemode on/off, overlay on/off); per Steam guida/impostazione
  launch option `gamemoderun %command%` (istruzioni in finestra, o
  scrittura `localconfig.vdf` solo con Steam chiuso e backup: valutare
  rischio); Heroic: dichiarare limite Flatpak e non wrappare, o
  proporre permesso D-Bus GameMode via override con conferma;
  `gamemode.ini` TushiOS minimo (renice/ioprio, integrazione ppd);
  inibizione screensaver/notifiche via GameMode/KWin dove supportato;
  helper: comando `remove` con stessa allowlist + snapshot + conferma
  (mai rimozione dati utente/librerie giochi).
- File: `packages/tushios-gaming/{tushios-gaming.py,files/tushios-gaming-helper,files/org.tushios.gaming.policy,README.md}`, `docs/GAMING.md`.
- Rischio: medio (scrittura config Steam altrui = fragile; preferire
  guida + verifica). Rimozione pacchetti: rischio dipendenze condivise
  mitigato da manifest/allowlist e fallimento pulito.
- Impatti: promessa "finché giochi" vera; batteria/rumore non
  penalizzati da launcher in tray.
- Test: unit (config persistente, wrap per tipo app, remove dry-run);
  hardware: `gamemoded -s` attivo solo durante gioco Steam, inattivo
  a gioco chiuso con Steam aperto; Heroic dichiarato.

**D4. Bundle Gaming in una transazione + MangoHud/gamescope opt-in**
- Problema: 4 installazioni `-Syu` separate; MangoHud/gamescope assenti
  anche come opt-in; controller fuori da Steam senza storia.
- Miglioramento: azione "Installa tutto il necessario" (steam+lutris+
  gamemode+lib32 in un `-Syu`, Heroic Flatpak a seguire, conferma unica
  con totale); schede opt-in aggiuntive MangoHud+lib32 (con peso
  chiusura onesto: matplotlib/numpy) e gamescope, stessa allowlist;
  valutare `antimicrox` (extra, 1,4 MiB dl) come scheda controller.
  GOverlay no (peso/scoperta tecnica).
- File: come D3 + `docs/GAMING.md`.
- Rischio: basso (estensione allowlist); MangoHud overlay può rompere
  alcuni giochi: default spento, toggle per-gioco.
- Impatti: onboarding gaming in un clic+password; overlay FPS per chi
  lo chiede senza imporlo.
- Test: unit allowlist/stime bundle; VM installazione bundle; gioco con
  MangoHud on/off.

**D5. Store: curatela sopra Discover, vie uniche per app**
- Problema: §2.2 — doppie vie Steam/Lutris/OBS/Thunderbird, 4 app
  suggerite con id non verificati, nessuna collezione.
- Miglioramento: verificare in VM gli id `appstream://` esistenti;
  collezioni in welcome (Giochi→gaming, Creator, Ufficio, Comunicazione)
  che aprono Discover o l'helper secondo la via scelta e dichiarata;
  testo esplicito "Steam da TushiOS Gaming, non da Discover"; scheda
  permessi Flatpak (`flatpak-kcm`) presentata in welcome; valutare
  `discoverrc` skel solo con chiavi verificate su discover 6.8.4.
  Nessuno store custom (§2.3).
- File: `packages/tushios-welcome/tushios-welcome.py`, eventuale
  `iso/airootfs/etc/skel/.config/discoverrc`, `docs/FAQ.md`.
- Rischio: basso; id AppStream sbagliati = pulsante morto (gate VM).
- Impatti: utente trova l'app giusta dalla strada giusta; manutenzione
  = lista curata, non un prodotto store.
- Test: VM con Flathub pronto: ogni pulsante apre la scheda giusta;
  ricerca "Steam" in Discover: documentare cosa succede e il testo di
  rimando.

### P2

**D6. Profili additivi reversibili (Gaming/Creator/Office/Laptop, Minimal leggero)**
- Problema: §3.1 — profili inesistenti; rischio di implementarli come
  rimozioni o in Calamares.
- Miglioramento: motore unico riusando pattern gaming (catalogo chiuso,
  verifica repo/Flathub, conferma unica, helper allowlist `-Syu`,
  manifest `profiles.json`, rimozione solo-aggiunto con snapshot);
  UI in welcome post-install (Assistant), profilo Laptop proposto solo
  se batteria rilevata; Minimal = alleggerimento reversibile dichiarato,
  mai rimozione fondamentali; contenuto §3.3 con una via per app.
- File: nuovo `packages/tushios-profiles/` oppure estensione
  welcome+gaming (decisione architetturale: preferire catalogo/motore
  condivisi con gaming per non triplicare l'installer), `docs/` nuovo
  `PROFILES.md`, `iso/packages.x86_64` solo per il pacchetto finestra.
- Rischio: medio (superficie privilegiata nuova: stessa disciplina
  allowlist/polkit di gaming; rimozione = parte delicata, manifest
  obbligatorio dal primo giorno).
- Impatti: onboarding per uso senza ISO multiple; sistemi divergenti
  solo per aggiunte tracciate.
- Test: unit manifest/rimozione (già-presente non rimosso, dipendenza
  condivisa → fallimento pulito); VM: applica+rimuovi ogni profilo,
  sistema base intatto, snapshot presenti.

**D7. Integrazione Flatpak/aggiornamenti visibile**
- Problema: notifier mascherato → aggiornamenti app/firmware invisibili
  se l'updater non viene aperto; tema/permessi Flatpak non presentati.
- Miglioramento: controllo aggiornamenti Flatpak/fwupd leggero dentro
  il percorso updater esistente (notifica umana, niente demone nuovo);
  override tema Flatpak valutato e documentato; testi welcome/FAQ.
- File: `packages/tushios-updater/`, welcome, `docs/PERF-4GB.md` §5.
- Rischio: basso; non reintrodurre costi residenti su 4 GB.
- Test: VM 4 GB: notifica senza `DiscoverNotifier` residente; app
  Flatpak con tema coerente.

**D8. Igiene documentale/contratti**
- Problema: §4.5 — GAMING.md vs pkglist, optdepend `dxvk` morto,
  fallback path GE-Proton duplicato.
- Miglioramento: allineare `docs/GAMING.md` (ICD nouveau, vulkan-tools),
  rimuovere optdepend `dxvk` o marcarlo "solo se pacchetto TushiOS
  futuro", documentare il contratto path GE-Proton o eliminarlo a
  favore della sola CLI.
- File: `docs/GAMING.md`, `packages/tushios-windows-apps/PKGBUILD`,
  `packages/tushios-gaming/tushios-gaming.py`.
- Rischio: minimo. Test: grep di coerenza doc/pkglist in release
  checklist.

## Gate residui (non dimostrati da questo audit)

Restano aperti, come già dichiarato in `docs/GAMING.md`: installazione
1-clic vera di Steam/Lutris/GameMode/Heroic, gioco vero Steam/Proton e
Heroic/Lutris con/senza GameMode, GE-Proton selezionabile in Steam,
NVIDIA reale pre/post driver. In più da questo audit: verifica pkglist
post-D1, id AppStream suggeriti in VM, comportamento ricerca Discover
senza PackageKit, ICD 32-bit su Intel/AMD reali.
