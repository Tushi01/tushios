# Audit ISO13 — Area B: Control Center + Smart Update + Welcome/Assistant

> Solo audit, nessuna modifica al codice. Evidenze da lettura dei sorgenti in
> `packages/` (welcome 0.3.0, updater 0.2.0, recovery 0.2.0, emergency 0.1.0,
> gaming 0.1.0, windows-apps 0.3.0), `docs/SMART-UPDATE.md`, `docs/ASSISTANT.md`,
> `iso/packages.x86_64`, e dai test host eseguiti in questo audit:
> welcome 58 (14 GUI saltati, PyQt6 assente sull'host), updater 18, recovery 43,
> emergency 22 (1 saltato), gaming 26, windows-apps 45 (1 saltato) — tutti OK.
> I gate VM/hardware già dichiarati nei docs (GUI reale, update reale, azioni
> notifica, KCM stampanti, appstream in Discover) restano **non verificati** e
> non vengono ri-dichiarati chiusi qui.

## 1. Sintesi

1. **Non esiste un Control Center.** Esistono 6 finestre TushiOS separate
   (Benvenuto, Aggiorna — terminale Konsole, Ripristina, Emergenza, Gaming,
   Programmi Windows) più Discover, Impostazioni KDE, Btrfs Assistant, gufw,
   kup, Monitor di sistema, kinfocenter (tutti in `iso/packages.x86_64`).
   `docs/QUICKSTART.md:271` dichiara persino «Pannello di controllo →
   Impostazioni di sistema. Non esiste un secondo pannello». Il Benvenuto è
   già *de facto* l'hub (9 schede che lanciano tutto), ma si chiama
   "Benvenuto", parte una volta sola e nessuno lo cerca per gestire il PC
   dopo la prima settimana.
2. **La logica di sistema è buona, la superficie è frammentata.** Smart
   Update, recovery ed emergency condividono correttamente un unico
   meccanismo di rollback (`tushios-update --rollback`); gaming legge lo
   stato GE-Proton senza duplicarne la gestione. Le duplicazioni vere sono
   di *presentazione e rilevamento* (palette/font/stylesheet copiati in 5
   file, parsing GPU in 2, elenco snapshot in 2, traduzione errori umani
   in 6), non di meccanismo.
3. **Privilegi: modello giusto, due eccezioni.** GUI sempre utente normale,
   helper pkexec con allowlist chiusa e niente shell (recovery, gaming,
   emergency). Eccezioni: l'updater è un intero script bash da 1.828 righe
   che gira root, e il Welcome per NVIDIA/Broadcom insegna a incollare
   `sudo pacman -Syu …` in Konsole — l'unico punto dove l'utente ex-Windows
   vede sudo e deve fare da solo la copia di sicurezza promessa dal testo.
4. **Smart Update è solido sul percorso critico, cieco fuori da esso.**
   Preventiva, snapshot, `-Syu` completo, verifica post, azione Ripristina:
   presenti e testati con mock. Mancano del tutto: cronologia leggibile,
   report persistente, orfani, cache, salute mirror, servizi falliti fuori
   dall'aggiornamento. L'esito vive in una finestra terminale e in
   `/var/log/tushios-update.log` (rotazione 1 generazione): nessuna GUI può
   mostrare "ultimo aggiornamento: quando, esito, snapshot".
5. **Welcome/Assistant: prudente ma incompleto come onboarding.** Rileva
   GPU/Wi-Fi/USB/stampanti in sola lettura e non installa nulla in silenzio
   (corretto). Non offre: tema, profilo d'uso, configurazione automatica
   (apre strumenti, non completa compiti), stato di completamento
   persistente, periferiche oltre USB/stampanti (audio, webcam, Bluetooth,
   batteria, scala schermo). Riapribile da menu e `--assistant`, ma senza
   voce di menu dedicata all'Assistant.
6. **Assistant AI locale: non fattibile ora, e non serve.** Target 4 GB RAM:
   un modello locale utile non ci sta (dimensione, inferenza CPU, ISO).
   L'Assistant deterministico esistente è la strada giusta; un eventuale
   livello AI va rimandato e vincolato (vedi §7).

## 2. Stato per pacchetto (evidenze)

| Pacchetto | Funzionalità reali | Ingresso utente | Privilegi |
|---|---|---|---|
| `tushios-welcome` (2.042 righe) | Live/installato da segnali boot; schede: Configura il tuo PC (Assistant), Aggiorna, Installa app (Discover), Wi-Fi (KCM), Impostazioni, Proteggi i tuoi file (kup), Driver NVIDIA (dialogo), Gaming, Programmi Windows, Aiuto; in live Installa (Calamares). Assistant: sonde lspci/lsusb/lpstat parallele, timeout 2 s, stati ok/nessuna/**sconosciuto** (mai falso assente), suggerimenti funzione pura. Avviso Flathub non pronto fuori dal thread GUI. | Autostart (live sempre, installato una volta, ritardo 25 s/8 s prima di Qt, anti-loop per sessione), menu, `--assistant`, `--check` | Nessun helper. `pkexec calamares` in live; NVIDIA/Broadcom = comando `sudo …` da copiare |
| `tushios-updater` (bash 1.828 righe) | `--check` (checkupdates su db temporaneo + flatpak remote-ls, dedupe notifica 24 h), `--apply` Smart Update completo (§5), `--rollback <n>`, `--rollback-info`, `--dry-run/--yes/--force/--pause`. Timer utente 15 min + 12 h, solo notifica. Lock unico check/apply, log con rotazione 1 MiB, `.pacnew` segnalati, riavvio consigliato rilevato | Voce menu «Aggiorna TushiOS» (`Terminal=true`), azione desktop "Controlla solo", scheda Welcome, timer | Script intero root via pkexec (policy `org.tushios.update`, `auth_admin_keep`); si auto-eleva; flatpak utente via runuser con HOME corretta |
| `tushios-recovery` (793 + 459 reset KDE) | Elenco snapshot con date umane e raccomandato, conferma, ripristino delegato a `tushios-update --rollback`, output live, proposta riavvio; secondo flusso «Ripristina il desktop»: backup config KDE + reset da `/etc/skel` + recupero backup, tutto utente normale. `--demo` | Menu «Ripristina TushiOS», pulsante notifica updater, Assistant | Helper pkexec `list\|restore <n>` (n validato intero), policy `auth_admin_keep`; GUI da root si rifiuta |
| `tushios-emergency` (667 + core 561 + helper 666) | Dalla live: scan installazioni (os-release, LUKS unlock), snapshot, rollback (chroot → stesso meccanismo), riparazione GRUB, reset KDE di un utente target; CLI con conferma digitata e `--dry-run`; `--demo` | Menu «TushiOS Emergenza» (anche su installato: nessuna barriera live nella GUI, è l'helper a escludere il disco di root corrente) | Helper pkexec, token di conferma per azione, validazioni device/utente/snapshot in `emergency_core.py`, mount ro/nosuid/nodev/noexec |
| `tushios-gaming` (1.052 + helper 93) | GPU/Vulkan (lspci + `/sys/class/drm`, ICD), catalogo chiuso Steam/Heroic(Flatpak)/Lutris/GameMode con verifica repo, stima dimensione (chiusura pacman / remote-info), conferma, errori in italiano; `gamemoderun` per lancio; stato GE-Proton in sola lettura da `tushios-windows giochi stato` | Menu «TushiOS Gaming», scheda Welcome, CLI `stato/installa/run` | Helper pkexec allowlist `steam\|lutris\|gamemode` → `pacman -Syu --needed --noconfirm`; Heroic via flatpak utente |
| `tushios-windows-apps` (2.373 righe) | Doppio clic `.exe/.msi`, prefix isolati, ricette con hash, analisi PE, self-healing, icona vera, menu+desktop, GE-Proton pinnato con verifica dimensione+SHA512, avviso fiducia una volta, log per app | Menu «Programmi Windows», handler MIME, scheda Welcome, CLI | Nessun root. Download GE-Proton/componenti ricetta; i programmi Wine vedono la home (dichiarato nel testo fiducia) |

Osservazioni UX trasversali:

- **Coerenza visiva buona ma copiata**: stessa palette/Inter in welcome,
  recovery, emergency, windows; gaming più sobria. Nessun modulo condiviso:
  un cambio palette va fatto in 5 file (welcome:144, recovery:59,
  emergency:55, windows:43 + stylesheet propri).
- **Italiano umano ovunque**, errori tradotti, default sicuro nelle
  conferme (Annulla predefinito in emergency/recovery desktop), niente
  shell esposta — tranne l'aggiornamento in Konsole (scelta dichiarata in
  `docs/SMART-UPDATE.md` §Limiti) e i comandi sudo da incollare.
- **Scopribilità**: 7 voci di menu TushiOS (Benvenuto, Aggiorna,
  Ripristina, Emergenza, Gaming, Programmi Windows + handler nascosto)
  con categorie miste (System;Settings / Game / System;Utility). Chi cerca
  "controllo", "manutenzione", "prestazioni", "sicurezza" non trova nulla:
  le Keywords dei .desktop non contengono questi termini.
- **Stato non aggregato**: ogni finestra rileva il suo pezzo all'apertura
  (gaming: GPU+app; welcome: hardware; recovery: snapshot). Nessuna vista
  "il PC sta bene?" — servizi falliti, spazio, ultimo update, backup,
  firewall sono invisibili finché non si apre lo strumento giusto.
- **Contratti macchina disomogenei**: gaming/windows hanno stato CLI
  leggibile, welcome `--check` testuale, updater solo codici di uscita e
  log, recovery helper JSON, emergency helper JSON. Un Control Center oggi
  dovrebbe parsare testo italiano: serve un contratto `--json` comune.

## 3. Privilegi (pkexec/helper) — valutazione

Punti forti (da non perdere in un Control Center):

- Policy tutte `auth_admin`/`auth_admin_keep`, mai `yes`, `exec.path`
  vincolato all'helper, niente `allow_gui`.
- Helper con superficie minima e allowlist: recovery `list|restore <int>`,
  gaming 3 id chiusi, emergency azioni con token di conferma e validazioni
  in un core puro testato. Nessuno invoca shell; argv separati.
- Override di test neutralizzati sotto pkexec (`PKEXEC_UID` presente →
  ambiente ignorato) in gaming/recovery/emergency.
- GUI che si rifiutano da root (recovery, emergency); reset desktop KDE
  senza pkexec perché sono file utente; riavvio via logind senza root.
- Updater: lock unico, chiusura fd lock prima di lanciare la recovery GUI
  come utente, sessione grafica ricavata dai socket `/run/user/<uid>`.

Rischi/osservazioni:

1. **Updater root intero**: 1.828 righe bash come root, con ~14 variabili
   `TUSHIOS_UPDATE_*` che sovrascrivono percorsi (log, lock, snapshot dir,
   binario recovery…). La difesa dichiarata è "pkexec/sudo non passano
   variabili arbitrarie" — vero per pkexec e sudo di default, ma è una
   difesa *ambientale*, non nel codice: a differenza degli helper Python
   non c'è il controllo `PKEXEC_UID`. Se un domani una policy sudoers con
   `env_keep` o un lancio `sudo -E` entra in gioco, i percorsi root
   diventano controllabili dall'utente. Allineare al pattern degli helper.
2. **`--yes`/`--force` raggiungibili dall'utente** che lancia l'updater:
   `--yes` salta le domande pacman (`--noconfirm`) e il prompt Ripristina.
   È l'utente stesso a chiederlo, quindi non è un'escalation; ma in un
   Control Center questi flag non devono mai essere il percorso di default
   né essere esposti come "aggiornamento rapido".
3. **Gaming `--noconfirm`**: le domande di conflitto pacman prendono il
   default; documentato come scelta sicura (in conflitto fallisce). Resta
   che un `-Syu` completo da helper non fa la verifica post dell'updater
   (servizi falliti, coerenza Plasma): installare Steam aggiorna il sistema
   *senza* Smart Update (solo snapshot snap-pac). Asimmetria da chiudere o
   almeno dichiarare nella conferma (oggi dice che aggiorna anche il
   sistema, non che salta la verifica).
4. **Welcome sudo da incollare**: NVIDIA/Broadcom. Il testo promette
   "copia di sicurezza (snapshot) prima di iniziare" ma il comando copiato
   è solo `sudo pacman -Syu …`: lo snapshot dipende dall'hook snap-pac se
   presente, non viene creato né verificato dal Welcome. Inoltre insegna
   il pattern "incolla comandi sudo" proprio all'utente che si vuole
   proteggere. È il punto privilegi più debole dell'area.
5. **Token di conferma emergency**: costanti in `emergency_core.py`; la GUI
   li passa automaticamente dopo il dialogo. Proteggono da invocazioni
   accidentali/CLI, non da un chiamante autenticato pkexec — accettabile
   (l'autenticazione admin è il vero cancello), ma non vanno descritti
   come una seconda fattore.
6. **Windows-apps senza root ma con download**: GE-Proton pinnato e
   verificato (bene); componenti ricetta scaricati dai siti ufficiali
   coperti dall'avviso fiducia una-tantum. In un Control Center la sezione
   Sicurezza dovrebbe poter mostrare/revocare quella fiducia e lo spazio
   occupato dai prefix (oggi solo rimozione app per app).

## 4. Sovrapposizioni e duplicazioni

| # | Duplicazione | Dove | Giudizio |
|---|---|---|---|
| D1 | Palette, font, stylesheet, helper `launch/avvia`, gestione eccezioni Qt | welcome, recovery, emergency, windows, gaming | Da estrarre in libreria comune `tushios-ui` (o modulo condiviso installato in `/usr/lib/tushios/`) |
| D2 | Parsing GPU da lspci | welcome `parse_lspci_hardware/nvidia_generation` vs gaming `parse_lspci/detect_gpus` (+Vulkan/sys-drm) | Stesso hardware, due verità: il Welcome sa la generazione NVIDIA, gaming sa Vulkan. Unificare la sonda, tenere due presentazioni |
| D3 | Elenco/presentazione snapshot | recovery helper (snapper JSON/CSV) vs emergency helper (snapshot su installazione montata) | Contesti diversi (sistema vivo vs live) — duplicazione giustificata nel meccanismo, non nei testi/date umane |
| D4 | Reset desktop KDE | recovery `tushios_kde_reset.py` (utente corrente) vs emergency `plan_kde_reset` (utente target su disco) | Giustificata (privilegi diversi), ma l'elenco file config è definito due volte: rischio deriva |
| D5 | Installazione pacchetti `-Syu` | updater (completo+verifica), gaming helper (allowlist, no verifica post), welcome (comando manuale) | Tre livelli di garanzia per la stessa operazione: il più debole è quello con i driver |
| D6 | Hub di lancio | Welcome schede vs menu Start vs Assistant azioni vs (futuro) Control Center | Senza una decisione, il Control Center diventa il quarto hub |
| D7 | Stato GE-Proton | gaming legge, windows gestisce | **Non** è duplicazione: confine corretto, da replicare come modello |
| D8 | Rollback | updater meccanismo unico, recovery/emergency delegano | **Non** è duplicazione: modello corretto |
| D9 | Traduzione errori umani / testi conferma | ogni pacchetto i suoi | Coerenti nello stile, nessun catalogo condiviso: deriva lenta garantita |

## 5. Smart Update — cosa c'è, cosa manca

Presente e solido (evidenza `docs/SMART-UPDATE.md` + sorgente + 18 test mock):

- **Mai parziale**: solo `checkupdates` (db temporaneo) o `pacman -Syu`
  completo; i test verificano dal log mock che `-Sy` senza `-u` non compaia
  mai. Stessa regola in gaming helper e nei comandi Welcome.
- **Mai automatico senza consenso**: timer utente solo `--check --notify`
  (preset abilitato, disattivabile), notifica dedupe 24 h, apply solo da
  azione utente con password pkexec. Flatpak `-y` avviene *dentro* un apply
  già consentito.
- **Preventiva**: critici segnalati (non bloccanti, scelta motivata),
  rete/mirror irraggiungibili = stop rc 7 prima dello snapshot, lock
  pacman rc 3, spazio `/` <1 GiB stop / 1–3 GiB avviso, snapshot
  configurato-ma-rotto stop, assente (ext4) avviso e prosegue.
- **Snapshot pre/post** con esito in descrizione, verifica presenza reale
  (anche con snap-pac), attesa voci GRUB, snapshot post anche su
  fallimento/interruzione.
- **Verifica post**: servizi falliti *nuovi* rispetto a fotografia iniziale,
  servizi chiave peggiorati, coerenza Plasma + `pacman -Dk`, snapshot
  presente; timeout 15 s per systemctl; non ripara nulla da sola.
- **Esito umano + Ripristina**: rc 8 dedicato, prompt in finestra o
  notifica con pulsante, fallback istruzioni GRUB; `.pacnew` spiegati;
  riavvio consigliato; codici storici invariati.

Mancante (richiesto dall'audit):

| Tema | Stato | Evidenza |
|---|---|---|
| Cronologia | **Assente come funzione utente.** Solo log testuale root + 1 rotazione; descrizioni snapshot snapper sono l'unica "storia" leggibile (da recovery) | `LOG_FILE`, `rotate_log()`; nessuno stato strutturato |
| Report | **Effimero**: terminale + notifica. Nessun file di esito leggibile da GUI/Control Center; `--check` non ha output macchina | nessun `--json`/report in `tushios-update` |
| Orfani | **Assente**: nessun `pacman -Qdt`, nessuna proposta | grep: zero occorrenze in updater/docs |
| Cache | **Assente**: cache pacman, runtime Flatpak inutilizzati, journal, spazio snapshot mai misurati né puliti | idem |
| Mirror | **Solo binario**: checkupdates fallisce → "rete assente o mirror irraggiungibile?". Nessuna età mirrorlist, nessun test mirror, nessuna riparazione guidata | `do_check`/`do_apply` rc 7 |
| Spazio | **Parziale**: soglie fisse su `/` (1/3 GiB), `df` su Btrfs approssimativo (dichiarato), nessuna stima dimensione download/installazione, nessuno spazio snapshot/qgroup, nessun "cosa occupa" (Filelight è in ISO ma non collegato) | `report_preflight`, limiti doc |
| Servizi falliti | **Solo delta post-update.** Fuori dall'aggiornamento nessuno mostra `systemctl --failed` (né utente né sistema) | `verify_post_update` |
| GUI | **Terminale Konsole** con domande pacman a video (scelta dichiarata, gate aperto in doc) | desktop `Terminal=true`, Welcome `konsole -e` |
| Consenso granulare | Apply tutto-o-niente (corretto per Arch); ma nessuna anteprima dimensione/tempo, nessun "rimanda e ricordamelo" oltre la dedupe notifica | — |

Nota: orfani/cache/mirror **non** vanno aggiunti come pulizia automatica:
su Arch rimuovere orfani o svuotare cache senza consenso esplicito e
anteprima è il modo classico per rompere un sistema o perdere la via di
ritorno (la cache è anche il downgrade offline). Solo report + azioni
singole consentite, mai nel percorso `--apply`.

## 6. Welcome / Assistant — cosa c'è, cosa manca

Presente: rilevamento live/installato robusto; Assistant saltabile e
richiamabile (`--assistant`), sola lettura, sconosciuto ≠ assente,
NVIDIA con guardia generazione (pre-Turing mai nvidia-open), Broadcom
opt-in solo se non si connette, stampanti via KCM con fallback, app
suggerite via Discover appstream, backup kup con distinzione
snapshot≠backup, link updater/recovery senza logica duplicata, in live
tutto rimanda a dopo l'installazione. Riapribilità: menu + checkbox
"Non mostrare più all'avvio" reversibile riaprendo da menu; autostart
anti-loop e ritardato per non contendere il compositor.

Mancante rispetto a un onboarding completo:

| Tema | Stato |
|---|---|
| Tema/aspetto | **Assente**: nessuna scelta chiaro/scuro, accento, sfondo, scala testo nel Welcome (solo rispetto della dimensione font KDE). L'utente ex-Windows cerca "Personalizzazione" e non la trova |
| Profilo d'uso | **Assente**: nessun profilo (studio/ufficio/giochi/PC leggero) che adatti app suggerite, GameMode, effetti. Le 4 app suggerite sono uguali per tutti, anche su 4 GB |
| Update | Presente come scheda e suggerimento Assistant; ma nessun *stato* (aggiornamenti in attesa? ultimo controllo?) — apre e basta |
| Gaming | Scheda verso `tushios-gaming`; l'Assistant però non lo suggerisce mai (nessuna voce gaming/windows nei suggerimenti), anche con GPU dedicata rilevata |
| Periferiche | USB elencate, stampanti guidate. Mancano: audio/microfono, webcam, Bluetooth, batteria/energia, monitor/scala, tastiera/layout (Calamares lo chiede, il Welcome non lo verifica) |
| Configurazione automatica | **Quasi nulla, per scelta prudente**: apre KCM/Discover/dialoghi, non completa compiti (non aggiunge la stampante, non imposta il backup, non connette il Wi-Fi). Prudenza giusta sui driver, ma manca il livello "fatto/non fatto": nessuno stato persistente dei compiti, a ogni apertura si ricomincia da zero |
| Riapribilità | Buona (menu, `--assistant`, checkbox), ma: nessuna azione desktop "Configura il tuo PC", nessuna voce nei risultati di ricerca per "configura/assistant", e dopo il primo avvio il Benvenuto sparisce dalla vista — chi non sa che esiste non lo riapre |
| Accessibilità/i18n | Nomi accessibili, contrasto curato, scala font rispettata; testi solo italiano (Name[en] nei .desktop, GUI no) |

## 7. Assistant locale (AI) — fattibilità e rischi

Stato: nessuna infrastruttura AI nel repo (nessun modello, runtime o
chiamata di rete verso LLM in `packages/` e `docs/`). L'"Assistant"
esistente è deterministico: sonde + regole pure testate.

Fattibilità su target dichiarato (PC anche 4 GB RAM):

- **Modello locale**: un modello linguistico anche piccolo occupa
  centinaia di MB–GB su disco/RAM e su CPU datata risponde lentamente;
  in ISO è improponibile, scaricato a richiesta è un download pesante
  per il pubblico target, e compete con Plasma per la RAM. Qualità in
  italiano tecnico, su hardware debole, tutta da dimostrare.
- **Cloud**: contraddice la postura privacy/offline del progetto,
  richiede account/chiavi/costi, e manda dati di sistema fuori dal PC.
- **Rischi specifici**: comandi inventati o pericolosi suggeriti a un
  neofita (il pubblico meno in grado di verificarli), prompt injection
  tramite log/nomi file letti come contesto, risposte non riproducibili
  e non testabili come le regole attuali, manutenzione di prompt/modello
  come superficie permanente.

Raccomandazione: **non costruire un assistant AI ora.** Investire invece
in: (a) regole deterministiche estese (stato completamento, più sonde),
(b) ricerca aiuto locale sui docs/FAQ già scritti, (c) generatore di
report diagnostico da condividere con chi dà assistenza (stato sistema
in un file, senza dati personali). Se un giorno si sperimenta un livello
AI: solo opt-in esplicito, solo lettura, azioni esclusivamente da
allowlist esistenti (mai shell generata), risposte con riferimento alla
documentazione locale, e gate su hardware 4 GB reale prima di qualsiasi
promessa.

## 8. Control Center centrale — mappa di riuso

Principio: **hub di stato e lancio, non secondo Impostazioni KDE.**
`docs/QUICKSTART.md` va aggiornato di conseguenza ("un solo posto per
capire se il PC sta bene; le impostazioni dettagliate restano quelle di
sistema"). Ogni sezione mostra *stato* (da contratti `--json`) e lancia
lo strumento esistente; nessuna logica duplicata, nessun nuovo helper
root finché non serve davvero.

| Sezione | Riusa esistente | Manca (da costruire) |
|---|---|---|
| **Sistema** | Welcome Assistant (sonde), kinfocenter, updater `--check`, dialoghi driver | Stato update leggibile (report §5), età ultimo controllo, deep-link KCM (utenti, lingua, data/ora) |
| **Prestazioni** | Monitor di sistema, GameMode status (gaming), powerdevil/KCM energia, RAM nel footer Welcome | Vista sintetica: RAM/disco/batteria, profilo energetico corrente, avvio automatico app (KCM), servizi falliti |
| **Gaming** | `tushios-gaming` intero, stato GE-Proton, Programmi Windows | Solo integrazione: stato in hub, suggerimento Assistant se GPU dedicata |
| **Manutenzione** | Smart Update, `.pacnew`, snapshot, kup backup, Filelight | Cronologia/report update, orfani/cache/journal/snapshot-spazio in sola lettura + azioni consentite, salute mirror, servizi falliti standalone |
| **Aspetto** | KCM tema/colori/sfondo/scala, reset desktop recovery | Scelta tema guidata (chiaro/scuro/accento/sfondo) anche nel Welcome; anteprima |
| **Sicurezza** | ufw/gufw in ISO, snapshot+backup, avviso fiducia Windows-apps, LUKS (emergency unlock) | Stato firewall visibile (oggi invisibile), stato backup/ultima copia, revoca fiducia .exe, spazio prefix |
| **Recovery** | `tushios-recovery`, `tushios-emergency` (spiegare live USB), rollback-info | Solo integrazione + istruzioni "se non si avvia" raggiungibili anche da hub |

Prerequisiti tecnici: contratto stato `--json` per updater/welcome/gaming/
windows/recovery; libreria UI comune (D1); sonda hardware unica (D2);
decisione su nome/ingresso (evoluzione del Benvenuto vs nuova app — vedi
P1). Il Control Center stesso gira utente normale, zero pkexec proprio:
delega agli helper esistenti.

## 9. Proposte prioritizzate

### P0 — Report e cronologia Smart Update (sblocca Control Center e Manutenzione)

- **Problema**: esito update effimero (terminale/log root); nessuna GUI può
  mostrare ultimo aggiornamento, esito, snapshot, problemi.
- **Miglioramento**: a fine `--apply`/`--check` scrivere un report
  strutturato (JSON) in posizione leggibile dall'utente invocante
  (es. `~/.local/state/tushios-update/last-report.json` + cronologia
  breve), con: data, esito/rc, conteggi, critici, snapshot pre/post,
  problemi post, riavvio consigliato, `.pacnew`. Aggiungere
  `tushios-update --report` (ultimo, umano) senza cambiare codici storici.
- **File**: `packages/tushios-updater/files/tushios-update`, tests, README,
  `docs/SMART-UPDATE.md`.
- **Rischio**: medio-basso; scrittura da root in home utente (proprietà,
  symlink) va fatta con le stesse cautele di `run_as_invoking_user`.
- **Impatti**: nessun cambio al percorso critico; recovery/Welcome/Control
  Center leggono stato vero invece di indovinare.
- **Test**: mock esistenti estesi (report su successo/fallimento/rc 8/
  interruzione), permessi file, report assente/corrotto = "sconosciuto".

### P0 — Decisione hub: il Benvenuto diventa Control Center (o lo alimenta)

- **Problema**: 7 voci di menu, nessun posto "gestisci il PC"; QUICKSTART
  nega il secondo pannello.
- **Miglioramento**: evolvere `tushios-welcome` in hub con sezioni §8
  (stesso pacchetto, nuova voce menu "Centro di controllo TushiOS" +
  Keywords manutenzione/prestazioni/sicurezza/controllo), Benvenuto e
  Assistant come viste interne; aggiornare QUICKSTART/FAQ. Alternativa
  scartata: nuova app separata che duplica schede e sonde (D6).
- **File**: `packages/tushios-welcome/*`, `docs/QUICKSTART.md`, `docs/FAQ.md`.
- **Rischio**: medio (UX/naming, autostart da non rompere: live e primo
  avvio devono restare identici).
- **Impatti**: scopribilità; un solo ingresso da mantenere; le altre
  finestre restano strumenti specializzati lanciati dall'hub.
- **Test**: GUI in VM (layout sezioni, 800×600/1280×720), autostart
  invariato (test esistenti), ricerca menu per le nuove Keywords.

### P1 — Manutenzione in sola lettura (orfani, cache, mirror, servizi, spazio)

- **Problema**: §5, tutto assente; l'utente scopre disco pieno/servizi
  rotti solo quando qualcosa si rompe.
- **Miglioramento**: vista Manutenzione che *misura e spiega*: orfani
  (`pacman -Qdt`), cache pacman/Flatpak/journal/spazio snapshot, età e
  raggiungibilità mirror (diagnosi, nessuna riscrittura automatica),
  servizi falliti sistema+utente, spazio con link Filelight. Azioni di
  pulizia solo singole, con anteprima dimensione e conferma esplicita,
  mai dentro `--apply`, mai orfani rimossi in blocco senza elenco.
- **File**: nuovo modulo sonde in welcome/hub + eventuale helper pkexec
  dedicato solo se una misura richiede root (preferire misure utente).
- **Rischio**: medio; la tentazione "pulisci tutto" va respinta in design.
- **Impatti**: prevenzione disco pieno (causa classica di update falliti
  su PC piccoli); mirror lento diagnosticato invece che rc 7 generico.
- **Test**: sonde pure con mock (come Assistant), stati sconosciuto,
  nessuna azione lanciata all'apertura.

### P1 — Driver senza sudo da incollare

- **Problema**: §3.4, unico punto con sudo manuale e snapshot promesso ma
  non garantito.
- **Miglioramento**: helper pkexec allowlist (come gaming) per
  `nvidia-open-lts`/`broadcom-wl-dkms` con snapshot pre verificato
  (riuso logica updater/snap-pac) e verifica post minima; dialoghi
  Welcome invariati nei testi, cambia il pulsante (installa guidato
  invece di copia comando). Mantenere guardia generazione NVIDIA.
- **File**: `packages/tushios-welcome/` (+helper/policy), tests, ASSISTANT.md.
- **Rischio**: medio-alto (driver = rischio schermo nero): snapshot
  obbligatorio, stop se snapshot non disponibile, istruzioni GRUB in
  caso di fallimento. Da validare su hardware NVIDIA/Broadcom vero.
- **Impatti**: chiude D5; coerenza privilegi in tutta l'area.
- **Test**: mock helper (allowlist, snapshot fallito = stop), GUI VM,
  gate hardware dichiarato prima del rilascio.

### P1 — Libreria UI e sonda hardware condivise

- **Problema**: D1/D2/D9, deriva garantita tra 5 finestre.
- **Miglioramento**: modulo comune installato (palette, stylesheet base,
  launch, errori umani, sonda GPU/Wi-Fi/USB) usato da welcome/gaming/
  recovery/emergency/windows; versionato con i pacchetti.
- **File**: nuovo `packages/tushios-common/` (o dentro welcome con
  dipendenza dichiarata), PKGBUILD di tutti.
- **Rischio**: basso; attenzione a emergency in live (deve restare
  autosufficiente) e a non creare dipendenze circolari.
- **Impatti**: un cambio visivo = un file; sonda unica = una verità.
- **Test**: test esistenti di tutti i pacchetti verdi; screenshot VM
  prima/dopo identici.

### P1 — Allineare difese updater e verifica gaming

- **Problema**: §3.1 (override env senza guardia PKEXEC_UID), §3.3
  (installazione gaming = -Syu senza verifica post).
- **Miglioramento**: guardia esplicita sugli override quando root via
  pkexec/sudo; dopo installazione gaming, verifica post leggera riusando
  i controlli updater (o delega a `tushios-update` per la sola verifica).
- **File**: `tushios-update`, `tushios-gaming.py`/helper, tests.
- **Rischio**: basso; non rompere i mock (override restano nei test host).
- **Impatti**: stessa garanzia per ogni `-Syu` del sistema.
- **Test**: mock con `PKEXEC_UID` impostato = override ignorati; gaming
  install con servizio fallito nuovo = avviso, non successo pieno.

### P2 — Welcome: tema, profilo, stato completamento

- **Problema**: §6 (niente tema/profilo, compiti senza memoria).
- **Miglioramento**: passo Aspetto (chiaro/scuro, sfondo, scala testo via
  KCM o API Plasma, reversibile), profilo d'uso che adatta solo
  *suggerimenti* (app, gaming, effetti su RAM bassa) senza installare
  nulla, checklist persistente dei compiti Assistant (fatto/rimandato)
  in `~/.config/tushios/`.
- **File**: `tushios-welcome.py`, tests, `docs/ASSISTANT.md`.
- **Rischio**: basso-medio; applicare tema via API KDE va verificato in VM
  (niente scrittura diretta di config Plasma a mano).
- **Impatti**: onboarding percepito completo; Assistant riaperto mostra
  progressi invece di ricominciare.
- **Test**: funzione pura suggerimenti per profilo, persistenza checklist,
  GUI VM tema applicato e annullato.

### P2 — Periferiche e stato nelle schede Welcome/Hub

- **Problema**: Assistant cieco su audio/webcam/Bluetooth/batteria;
  schede senza stato (update/backup/firewall).
- **Miglioramento**: sonde aggiuntive in sola lettura con stesso pattern
  ok/nessuna/sconosciuto; badge di stato sulle schede da report P0 e
  misure P1 (aggiornamenti in attesa, ultimo backup, firewall attivo).
- **File**: `tushios-welcome.py`, tests.
- **Rischio**: basso; ogni sonda con timeout e degrado a sconosciuto.
- **Impatti**: hub credibile come "il PC sta bene?".
- **Test**: mock sonde, apertura hub senza avvii automatici.

### P3 — Assistant AI locale: non ora

- **Problema**: §7 (4 GB RAM, rischi comandi inventati, privacy cloud).
- **Miglioramento**: rimandare; investire in regole, ricerca docs locale
  e report diagnostico condivisibile. Eventuale prototipo futuro solo
  opt-in, sola lettura, azioni da allowlist, gate hardware reale.
- **File**: nessuno (decisione da registrare in `docs/ASSISTANT.md`).
- **Rischio**: nullo ora; evita superficie di manutenzione permanente.
- **Impatti**: risorse su P0–P2 che sbloccano valore certo.
- **Test**: n/a; criterio di riapertura: modello che gira fluido su
  hardware 4 GB target con risposte verificate sui docs locali.

## 10. Ordine consigliato e gate

1. P0 report/cronologia → P0 decisione hub (insieme definiscono il
   Control Center senza nuova logica di sistema).
2. P1 manutenzione sola lettura + allineamenti privilegi; libreria
   comune quando si tocca la seconda finestra.
3. P1 driver guidati solo con gate hardware NVIDIA/Broadcom disponibile.
4. P2 tema/profilo/periferiche dentro l'hub.
5. P3 AI: registrata come non-ora.

Gate già aperti e non chiusi da questo audit (dai docs esistenti):
update reale con critici su Btrfs+snapper, verifica post su systemd vero,
notifica Ripristina su Plasma vero, GUI Assistant/welcome in VM con
screenshot, KCM stampanti e appstream Discover reali, hardware
NVIDIA/Broadcom/USB. Qualsiasi Control Center va validato sugli stessi
gate più: autostart invariato, ricerca menu, layout 800×600.
