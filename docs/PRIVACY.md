# Privacy in TushiOS — dichiarazione tecnica

Ultima verifica sul repository: 2026-12-20 (aggiornamento ISO13 G5:
bootlog dichiarato e limitato, Gaming, Emergenza). Da ri-verificare a ogni release
(gate G1.8 in [`RELEASE-GATES.md`](RELEASE-GATES.md)).

> **Che cos'è questo documento.** È una dichiarazione tecnica e onesta di
> come TushiOS si comporta in rete e di cosa resta sul tuo PC, scritta
> leggendo il codice e la configurazione del progetto. **Non è
> un'informativa legale né una consulenza GDPR**: TushiOS è un progetto
> alpha, senza un titolare del trattamento, senza server propri e senza
> account. Se un giorno verrà pubblicato, chi lo pubblica dovrà far
> valutare da un professionista gli obblighi che ne derivano.

## In breve

- **TushiOS non raccoglie telemetria, non ha analytics, non ha account
  TushiOS e non invia rapporti di crash in automatico.** Nel codice del
  progetto (welcome, updater, firstboot, branding) non c'è nessun invio
  di dati a server TushiOS — anche perché **non esiste nessun server
  TushiOS**.
- Come ogni sistema operativo moderno, però, TushiOS **contatta la rete**
  per funzionare: aggiornamenti, catalogo delle app, ora esatta, scelta
  del mirror più veloce. Qui sotto c'è l'elenco completo di ciò che
  abbiamo verificato, con il perché.
- Chi gestisce quei servizi (mirror Arch, Flathub, Mozilla, LVFS…)
  vede inevitabilmente il tuo indirizzo IP e l'ora della richiesta, come
  succede con qualsiasi connessione Internet. TushiOS non aggiunge
  identificativi propri a quelle richieste.

## Connessioni di rete che avvengono (e perché)

| Quando | Chi viene contattato | Perché | Note |
|---|---|---|---|
| Controllo aggiornamenti (15 min dopo l'accesso, poi ogni 12 ore, solo notifica) e aggiornamento vero e proprio | Mirror Arch Linux (HTTPS) | Scaricare l'elenco e i pacchetti di aggiornamento del sistema (`pacman -Syu`) | Timer utente `tushios-update-check.timer`; l'aggiornamento non parte mai da solo, lo avvii tu. Il mirror vede IP e pacchetti richiesti, come in ogni distro |
| Una volta a settimana (sistema installato); una volta all'avvio della live | Mirror Arch Linux (HTTPS) | `reflector` misura i mirror e sceglie i più veloci per gli aggiornamenti | Solo HTTPS, opzioni in `etc/xdg/reflector/reflector.conf` |
| Primo avvio / installazione, con qualche riprova finché non riesce | Flathub (`dl.flathub.org`, HTTPS) | Aggiungere il catalogo delle app Flatpak a Discover e scaricare l'elenco delle app (appstream) | Servizio `tushios-flathub.service`; dopo la riuscita non si ripete |
| Quando apri Discover o aggiorni le app Flatpak | Flathub (HTTPS) | Catalogo, installazione e aggiornamento delle app | Il controllo periodico in background di Discover è **disattivato** di serie (autostart mascherato in `etc/skel/.config/autostart/`): niente polling finché non apri Discover o non aggiorni tu |
| Sempre, in background | Server NTP (UDP 123) | Tenere l'orologio del PC allineato (`systemd-timesyncd`) | Nessuna autenticazione NTS: vedi "Limiti" sotto |
| Quando cerchi aggiornamenti firmware in Discover | LVFS (`fwupd`, HTTPS) | Metadati e aggiornamenti firmware dell'hardware | Solo su richiesta da Discover; il timer periodico di fwupd **non** è abilitato |
| Una volta a settimana | Arch Linux (HTTPS) | Sincronizzazione delle chiavi di firma dei pacchetti (`archlinux-keyring-wkd-sync.timer`, dal pacchetto systemd) | Serve a verificare che gli aggiornamenti siano autentici |
| Al primo avvio di Firefox | Mozilla (`addons.mozilla.org`, HTTPS) | Installazione automatica di uBlock Origin (blocca pubblicità e traccianti), dichiarata nella policy Firefox | È una scelta esplicita di TushiOS, dichiarata qui: vedi sezione Firefox |
| Quando installi un programma Windows (.exe/.msi) | I siti ufficiali dei componenti scaricati dalle ricette di riparazione (es. Microsoft), solo se servono | Wine è preinstallato da ISO10 e gira in locale senza emulazione; analisi statica, semaforo e apprendimento sono **solo locali** (registro sul PC, nessuna telemetria). Ricette/auto-guarigione possono scaricare componenti gratuiti ufficiali tramite winetricks: il consenso è nell'avviso di fiducia una tantum prima della prima installazione. Il programma Windows stesso fa rete come farebbe su Windows e vede i tuoi file: installa solo da siti ufficiali |
| Solo se premi "Scarica il supporto giochi" in Programmi Windows (ISO11) | GitHub (HTTPS, release ufficiali GloriousEggroll) e, al primo avvio di un gioco, i server del runtime Steam Linux (umu-launcher) | Scaricare GE-Proton11-19 pinnato (circa 600 MB, verificato con checksum prima dell'estrazione) per i giochi Windows; nessun download silenzioso e nessuna telemetria TushiOS. Dimensioni estratte/runtime da misurare al gate hardware |
| Solo se premi «Installa» in TushiOS Gaming (opt-in, conferma con fonte/dimensione) | Mirror Arch (HTTPS) per Steam/Lutris/GameMode/MangoHud/gamescope; Flathub (HTTPS) per Heroic | Installare i launcher di gioco scelti da te (mai preinstallati, mai silenziosi); poi valgono le regole di Steam/Epic/GOG e dei giochi, che vedono i tuoi file come su Windows | Helper pkexec con allowlist chiusa, `-Syu` completo; Heroic Flatpak di sistema come in Discover. La modalità Gaming (profilo prestazioni, «Non disturbare», GameMode per-gioco) è solo locale: stato in `~/.config/tushios/gaming.json`, nessuna rete |
| Quando navighi / cerchi | I siti che visiti; Google come motore di ricerca predefinito | Navigazione normale | Puoi cambiare motore di ricerca nelle impostazioni di Firefox |

A queste si aggiungono le connessioni normali di qualsiasi PC in rete:
DHCP per ottenere l'indirizzo IP dal router e DNS per tradurre i nomi
dei siti in indirizzi (vedi "Limiti").

## Firefox

Firefox è configurato da una policy di sistema
(`etc/firefox/policies/policies.json`) che:

- **disattiva telemetria, studi (Firefox Studies) e Pocket**;
- attiva la protezione dal tracciamento (inclusi cryptomining e
  fingerprinting);
- disattiva contenuti sponsorizzati, suggerimenti sponsorizzati e
  messaggi promozionali di Mozilla;
- installa uBlock Origin da `addons.mozilla.org` al primo avvio;
- imposta Google come ricerca predefinita (modificabile).

La policy non è bloccata ("Locked: false" dove applicabile): puoi
cambiare queste impostazioni. Se accedi a un account Mozilla/Firefox
Sync, valgono le regole di Mozilla, non di TushiOS.

## Desktop KDE: feedback, account online, crash

- **Telemetria KDE (KUserFeedback).** Il pacchetto `kuserfeedback` è
  presente come dipendenza di componenti KDE ed è **disattivato
  esplicitamente di serie**: lo skel imposta `FeedbackLevel=0`
  (`NoTelemetry`) in `~/.config/PlasmaUserFeedback`, lo stesso
  file/chiave che scrive Impostazioni di sistema > Feedback e che
  leggono Plasma e Discover. Non è bloccato: puoi alzarlo da
  Impostazioni > Feedback. Le altre app KDE con provider proprio
  (es. Dolphin) hanno `NoTelemetry` come default di libreria.
  (Verifica in VM sulla ISO candidata resta da fare a ogni release:
  livello "nessun feedback" in Impostazioni, nessun invio a
  `telemetry.kde.org`, nessun prompt di incoraggiamento al primo
  avvio.)
- **Account online.** `kaccounts-integration` è presente come dipendenza
  KDE, ma TushiOS non configura nessun account: Google, Nextcloud e
  simili si collegano solo se li aggiungi tu, e da quel momento valgono
  le regole di quei servizi.
- **Crash (DrKonqi).** Se un programma KDE si chiude in modo anomalo,
  DrKonqi può proporti di segnalare il problema a KDE. **Nulla viene
  inviato in automatico**: la segnalazione parte solo se completi tu la
  procedura e premi invio, e può contenere dettagli tecnici sul crash
  (versione del programma, backtrace). Leggila prima di inviarla.
- **Posizione geografica.** `geoclue` non è incluso: nessun servizio di
  sistema chiede la tua posizione.

## Servizi sulla rete di casa (LAN)

Questi traffici restano nella tua rete locale, non vanno su Internet:

- **KDE Connect** (collegamento al telefono): scopre il telefono in LAN
  e comunica sulle porte 1714–1764 TCP/UDP. Il firewall (ufw) apre
  quelle porte **solo da reti private** (192.168.x.x, 10.x.x.x,
  172.16–31.x.x), mai da Internet. Il collegamento richiede conferma sul
  telefono e sul PC. Se non lo usi, puoi disattivarlo; le regole del
  firewall si possono rimuovere (vedi `SECURITY-AUDIT.md`, nota J8).
- **Stampanti e scanner di rete (mDNS/Avahi).** Per trovare stampanti e
  scanner, il PC ascolta e invia annunci mDNS (UDP 5353 multicast) in
  LAN, solo quando un programma chiede la scoperta (Avahi non è sempre
  attivo: parte su richiesta). TushiOS riduce al minimo ciò che il PC
  pubblica di sé: niente nome della macchina "workstation", niente
  informazioni hardware (HINFO), niente pubblicazione del dominio
  (`etc/avahi/avahi-daemon.conf`). Resta pubblicato l'indirizzo
  `<nome-pc>.local`, necessario perché la scoperta funzioni.
- **Bluetooth**: attivo per tastiere/cuffie, ma il PC **non è
  rilevabile** di serie (`etc/bluetooth/main.conf`).

## Cosa resta sul tuo PC

Questi dati non lasciano il computer (a meno che non li copi tu):

- **Log di sistema** (journal systemd, `/var/log/pacman.log`) e **log
  dell'aggiornamento TushiOS** (`/var/log/tushios-update.log`, con una
  sola generazione precedente conservata). Servono a capire cosa è
  successo in caso di problemi; possono contenere nomi di pacchetti,
  orari e messaggi di errore.
- **Snapshot Btrfs** del sistema (prima/dopo gli aggiornamenti, se il
  disco è Btrfs): copie locali del sistema operativo per tornare
  indietro. Non includono la tua cartella Home.
- **Backup dei file** con kup, se lo configuri: vanno sul disco esterno
  che scegli tu, in locale. TushiOS non ha backup cloud.
- **Preferenze del benvenuto** (es. "non mostrare più") in
  `~/.config/`, e uno stamp tecnico in `/var/lib/tushios/` che ricorda
  che Flathub è già stato configurato. Anche lo stato della modalità
  Gaming sta in locale (`~/.config/tushios/gaming.json`, permessi 600).
- **Rapporto diagnostico di avvio (bootlog).** Solo nella **sessione
  live** TushiOS salva automaticamente, nei primi 10 minuti, un file
  `tushios-bootlog.txt` sulla chiavetta USB (partizione `TUSHIOS-LOG`
  o FAT della stessa chiavetta): serve a capire perché un PC vero non
  arriva al desktop (schermo nero) quando non si può leggere nulla a
  schermo. Contiene **log di sistema** (journal, dmesg, scheda
  grafica, dischi): possono esserci hostname, nomi utente, SSID
  Wi-Fi, indirizzi IP e label dei dischi, con una redazione minima
  best-effort (hostname/MAC/seriali/SSID mascherati, non una
  garanzia). È dichiarato anche in `/etc/issue` e nel file stesso.
  Limiti: **su sistema installato sano nessun dump automatico e
  nessuna copia su USB** (a mano per assistenza resta possibile, solo
  in `/run/tushios/bootlog.txt` con permessi 600, sparisce al
  riavvio); un solo file sovrascritto a ogni avvio, sulla USB resta
  finché non lo cancelli tu — **cancellalo dopo l'assistenza** e
  condividilo solo con chi ti aiuta. **Opt-out**: avvia con il
  parametro `tushios.nobootlog` nel menu di avvio, oppure crea il
  file vuoto `/etc/tushios/no-bootlog`: nessuna raccolta.
- **TushiOS Emergenza** (dalla live) legge i dischi per trovare le
  installazioni da riparare: scansione **solo locale**, nessun invio.
  Le azioni di riparazione chiedono conferma e password; la
  passphrase LUKS, se la inserisci, resta in memoria per lo sblocco
  e non viene salvata né inviata.
- I normali dati delle app: cronologia e cookie di Firefox, documenti,
  ecc. — sotto il tuo controllo, come su qualsiasi sistema.

Attenzione: snapshot e backup locali **non sono cifrati** di serie (se
non hai scelto la cifratura del disco in installazione, LUKS). Chi ha in
mano il disco può leggerli: vedi [`BACKUP.md`](BACKUP.md) e
[`LUKS.md`](LUKS.md).

## Limiti dichiarati (alpha)

- **DNS in chiaro.** I nomi dei siti che visiti vengono chiesti al
  resolver indicato dal router/provider in chiaro (DNS classico,
  UDP/TCP 53): chi gestisce la rete può vedere quali nomi chiedi (non il
  contenuto delle pagine HTTPS). Non c'è DNS-over-TLS/HTTPS di serie
  (NET-06 in `SECURITY-AUDIT.md`). Se ti serve, puoi configurarlo tu o
  usare una VPN.
- **NTP senza autenticazione** (niente NTS): l'ora viene da server NTP
  standard.
- **IPv6**: TushiOS attiva gli indirizzi temporanei ruotati per il
  traffico in uscita (`ipv6.ip6-privacy=2`), così i siti non vedono un
  identificativo stabile del PC.
- Questa dichiarazione descrive la configurazione **di serie**: le app
  che installi da Flathub o da altre fonti hanno le loro regole, e
  modificare le impostazioni (Firefox, KDE, account online) cambia il
  comportamento descritto qui.
- Se in futuro TushiOS verrà scaricato da un sito di hosting, i
  contatori di download saranno quelli dell'host, non nostri: andrà
  dichiarato sulla pagina di download.

## Evidenze (per chi vuole controllare)

Verifica del 2026-12-20 sul repository, file alla mano:

- Firefox: `iso/airootfs/etc/firefox/policies/policies.json`
  (`DisableTelemetry`, `DisableFirefoxStudies`, `DisablePocket`,
  uBlock Origin, ricerca Google).
- Aggiornamenti: `packages/tushios-updater/` (timer 12h solo-notifica,
  `pacman -Syu` + `flatpak update`, log locale
  `/var/log/tushios-update.log`).
- Flathub/appstream: `iso/airootfs/usr/local/bin/tushios-firstboot`,
  `tushios-flathub.service/.timer`; Discover notifier mascherato in
  `iso/airootfs/etc/skel/.config/autostart/org.kde.discover.notifier.desktop`.
- Mirror: `iso/airootfs/etc/xdg/reflector/reflector.conf` (solo HTTPS),
  `reflector.timer` settimanale sull'installato, oneshot solo-live.
- Ora: symlink `systemd-timesyncd.service` in
  `iso/airootfs/etc/systemd/system/sysinit.target.wants/`.
- Firmware: `fwupd` in `iso/packages.x86_64`, nessun timer abilitato
  (tabella superficie di rete in `docs/SECURITY-AUDIT.md`).
- LAN: regole ufw KDE Connect in `iso/airootfs/etc/ufw/user.rules`
  (solo reti private); `iso/airootfs/etc/avahi/avahi-daemon.conf`
  (pubblicazione ridotta); `iso/airootfs/etc/bluetooth/main.conf`
  (non rilevabile).
- DNS/IPv6: `iso/airootfs/etc/NetworkManager/conf.d/10-tushios.conf`
  (DNS da DHCP, `ipv6.ip6-privacy=2`); systemd-resolved mascherato
  (`iso/airootfs/etc/systemd/system/systemd-resolved.service` →
  `/dev/null` + preset disable): in run05 ISO5 era enabled in live
  senza symlink in airootfs, da ISO6 è spento in modo deterministico.
- Assenti dalla lista pacchetti e dalla cache di build: `geoclue`,
  `packagekit`. Presenti solo come dipendenze KDE:
  `kuserfeedback` (disattivato esplicitamente in skel,
  `iso/airootfs/etc/skel/.config/PlasmaUserFeedback`,
  `FeedbackLevel=0`; chiave verificata in `feedbacksettings.kcfg` di
  plasma-workspace 6.8.4 in cache build) e `kaccounts-integration`
  (nessun account configurato, nessun prompt automatico noto: da
  confermare in VM che al primo accesso non compaia nessuna richiesta
  di account e che Impostazioni > Account online si apra vuoto).
  `drkonqi` presente (segnalazione crash solo manuale).
- Welcome: nessuna connessione propria; apre solo programmi locali e,
  su clic dell'utente, pagine web (wiki Arch, Flathub)
  (`packages/tushios-welcome/tushios-welcome.py`).
- Bootlog: `iso/airootfs/usr/local/bin/tushios-bootlog` (opt-out
  `tushios.nobootlog` / `/etc/tushios/no-bootlog`, dump 0600 in
  `/run/tushios` 0700, redazione minima, USB solo in live, installato
  sano = nessun dump automatico), timer condizionato alla live
  (`ConditionKernelCommandLine=archisolabel`), dichiarazione in
  `iso/airootfs/etc/issue` + `motd`, test
  `scripts/tests/test-bootlog-privacy.sh`, autotest SVC-08.
- Gaming/Emergenza: `packages/tushios-gaming/` (opt-in con conferma,
  helper allowlist, stato locale 600), `packages/tushios-emergency/`
  (scansione dischi solo locale, helper pkexec con conferme).
