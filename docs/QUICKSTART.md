# TushiOS — Guida rapida per chi arriva da Windows

Dal primo avvio della chiavetta al sistema installato e aggiornato,
senza terminale: se un passaggio lo richiede, è scritto esplicitamente —
e sono pochi.

> TushiOS v0.1-alpha è in sviluppo e non ancora rilasciata: qualche
> dettaglio dell'interfaccia potrebbe differire da questa guida, e
> l'installazione completa è ancora in fase di test. Se qualcosa non
> torna, non è colpa tua. Stato reale in [`STATUS.md`](STATUS.md).

## 0. Prima di installare: prova la live

La **live** è TushiOS che gira dalla chiavetta USB **senza toccare il
disco**: è il modo giusto per verificare che Wi-Fi, audio, schermo e
tastiera funzionino sul tuo PC prima di decidere.

1. Avvia il PC dalla chiavetta (menu di avvio all'accensione, di solito
   `F12`, `F8`, `Esc` o `F2`). Se il PC rifiuta l'avvio, potrebbe
   servire disattivare il *Secure Boot* nelle impostazioni UEFI:
   TushiOS v0.1-alpha non è firmata per Secure Boot (vedi
   [`FAQ.md`](FAQ.md)).
2. Dopo lo splash di avvio arrivi **direttamente al desktop, senza
   password**, e si apre da sola la finestra **«Benvenuto in
   TushiOS»**. In live trovi le schede **«Installa TushiOS»**,
   **«Wi-Fi e rete»** e **«Aiuto e primi passi»**, più «Aggiorna il
   sistema» e «Installa app», che però si usano davvero solo dopo
   l'installazione (in live TushiOS gira dalla chiavetta e al riavvio
   sparisce tutto). La scheda per i driver NVIDIA in live non c'è:
   compare solo sul sistema installato, perché un driver installato
   in live sparirebbe al riavvio.
3. Prova tutto: connettiti al Wi-Fi dalla scheda **«Wi-Fi e rete»**
   della finestra di benvenuto (o come nella sezione 2), apri Firefox,
   ascolta un video, controlla che la tastiera scriva le lettere giuste.
   Nulla di quello che fai in live viene salvato: al riavvio sparisce.

Se in live qualcosa di essenziale non funziona (Wi-Fi, schermo), quasi
certamente non funzionerà nemmeno installato: meglio scoprirlo ora.

## 0-bis. Installare TushiOS

Quando la live ti convince:

1. **Fai un backup** dei dati importanti. Installare su un disco intero
   cancella tutto ciò che c'è sopra; anche in dual boot con Windows il
   backup è la tua unica rete vera (procedura in
   [`FAQ.md`](FAQ.md#posso-tenere-windows-e-tushios-sullo-stesso-pc-dual-boot)).
   Per tenere Windows e TushiOS sullo stesso PC segui prima
   [`DUAL-BOOT.md`](DUAL-BOOT.md).
2. Fai doppio clic su **«Installa TushiOS»** sul desktop (o usa il
   pulsante nella finestra di benvenuto). Non serve nessuna password
   in live.
3. L'installer ti guida in italiano: lingua, tastiera, disco, nome
   utente e password. Le scelte consigliate sono già selezionate:
   partizionamento **Btrfs** (è quello che abilita snapshot e
   rollback, sezione 4) e italiano di serie.
4. Se vuoi **cifrare il disco** (opzione LUKS, **sperimentale** in
   v0.1-alpha): attiva la casella di cifratura e scegli una passphrase
   che ricorderai. Ad ogni avvio dovrai digitarla prima di arrivare al
   desktop; **se la dimentichi, i dati sono irrecuperabili** — non
   esiste un «recupera password» per la cifratura. Nel dubbio, lascia
   la cifratura spenta: potrai sempre valutare in seguito.
5. Controlla la schermata di riepilogo — soprattutto **quale disco**
   verrà usato — poi conferma e attendi la fine senza spegnere il PC.
6. Al termine, riavvia e **togli la chiavetta** quando richiesto.

## 0-ter. Primo avvio e primo login

1. Se hai cifrato il disco, digita la **passphrase LUKS** quando
   compare la richiesta all'avvio.
2. Arrivi alla schermata di accesso: scegli il tuo utente e inserisci
   la **password scelta in installazione** (diversa dalla passphrase
   LUKS: la prima sblocca il disco, la seconda accede al tuo account e
   autorizza aggiornamenti e operazioni amministrative). Segnala in un
   posto sicuro o in un gestore di password.
3. Al primo login si apre la finestra **«Benvenuto in TushiOS»** con le
   azioni essenziali: **«Wi-Fi e rete»** per connetterti, **«Aggiorna
   il sistema»** per aggiornare subito (sezione 4: è la prima cosa da
   fare), **«Installa app»** per le app che usi (sezione 3),
   «Impostazioni», «Aiuto e primi passi» e — solo sul sistema
   installato — la scheda **«Driver NVIDIA opzionali»** se hai una
   scheda NVIDIA.
4. Da qui in poi il desktop è quello descritto nella sezione 1, e le
   app si trovano e si installano come nella sezione 3.

## 1. Il desktop: barra e menu Start

In basso trovi la **barra delle applicazioni**, centrata come su
Windows 11:

- **Menu Start** (icona a sinistra del gruppo centrale): cliccalo per
  cercare programmi, file e impostazioni — puoi anche iniziare a scrivere
  il nome di un'app, come su Windows. Da qui si spengono e riavviano il PC
  e si chiude la sessione.
- **Icone delle app**: quelle appuntate restano sempre visibili; le app
  aperte hanno un indicatore sotto l'icona. Clic destro su un'icona per
  appuntarla o rimuoverla dalla barra.
- **Area di sistema** (a destra): rete/Wi-Fi, volume, batteria, Bluetooth,
  notifiche e orologio. Clicca un'icona per aprire il suo pannello rapido,
  come su Windows.
- **Mostra desktop**: premi **tasto Windows + D** (come su Windows) per
  ridurre a icona tutte le finestre e vedere il desktop; premilo di
  nuovo per farle tornare. Non c'è un pulsante nell'angolo in basso a
  destra.

Le finestre si comportano come ti aspetti: trascina una finestra sul bordo
sinistro o destro dello schermo per affiancarla a metà schermo, in alto
per massimizzarla. I pulsanti minimizza/massimizza/chiudi sono in alto a
destra. Il tasto **Super** (quello con il logo Windows sulla tastiera)
apre il menu Start.

Al primo avvio si apre la finestra **«Benvenuto in TushiOS»** con le azioni
essenziali: «Wi-Fi e rete», «Aggiorna il sistema», «Installa app»,
«Impostazioni», «Driver NVIDIA opzionali» e «Aiuto e primi passi». Puoi
riaprirla in qualsiasi momento cercandola nel menu Start, e disattivare
l'avvio automatico con la casella «Non mostrare più all'avvio».

## 2. Connettersi al Wi-Fi

1. Clicca l'icona di **rete** in basso a destra.
2. Scegli la tua rete dall'elenco e inserisci la password.

Finito. La connessione viene ricordata e riattivata da sola ai riavvii
successivi. Per cavo Ethernet non serve fare nulla: colleghi e sei online.
Le impostazioni complete (IP statico, VPN, hotspot) sono in
**Impostazioni di sistema → Rete**. In alternativa, la scheda **«Wi-Fi e
rete»** della finestra «Benvenuto in TushiOS» apre direttamente le
impostazioni di rete.

### Bluetooth: associare cuffie, mouse e tastiere

Il Bluetooth è acceso di serie, ma il PC **non è visibile** agli altri
dispositivi finché non lo chiedi tu: è una scelta di sicurezza, così
nessuno può provare ad associarsi a tua insaputa. Per associare un
dispositivo nuovo:

1. Clicca l'icona **Bluetooth** in basso a destra e apri le impostazioni
   Bluetooth: da quel momento il PC è visibile e associabile per
   **3 minuti**.
2. Metti cuffie/mouse/tastiera in modalità associazione e selezionali
   dall'elenco entro quei 3 minuti.

Scaduti i 3 minuti la finestra si chiude da sola: se ti serve altro
tempo, riapri le impostazioni Bluetooth e riparte. I dispositivi già
associati si ricollegano da soli ai riavvii successivi, senza dover
rifare la procedura.

## 3. Installare le app: Discover

Su TushiOS le applicazioni si installano da **Discover**, l'equivalente del
Microsoft Store — con una differenza importante: qui le app sono gratuite
e non serve un account.

1. Apri **Discover** dal menu Start (o dal pulsante «Installa app» nella
   finestra di benvenuto).
2. Cerca l'app (es. *Spotify*, *Telegram*, *OBS Studio*, *Steam*).
3. Clicca **Installa** e attendi il download.

Già installate trovi tra le altre Firefox, LibreOffice, VLC, GIMP,
Dolphin (file), Kate (testo), Okular (PDF), Spectacle (screenshot),
Skanpage (scanner, sezione 6) e KDE Connect (telefono Android). Tutto
si cerca dal menu Start scrivendo il nome, come su Windows. Fa
eccezione **Orca**, il lettore schermo per chi ha bisogno di sintesi
vocale: non compare nel menu Start e non parte da solo, si avvia con
la scorciatoia **tasto Windows + Alt + S**.

Le app installate da Discover arrivano da **Flathub** in formato Flatpak:
sono aggiornate, isolate dal resto del sistema e si rimuovono con un clic
dalla stessa schermata.

### E i programmi Windows (.exe)?

I file `.exe` e `.msi` sono programmi per Windows: su TushiOS non si
avviano. Se fai doppio clic su uno di questi file, TushiOS te lo dice
con una finestra in italiano invece di dare un errore incomprensibile,
e ti indica dove cercare l'alternativa: **Discover** (menu Start →
Discover), dove quasi tutti i programmi hanno una versione per
TushiOS o un equivalente gratuito. Non scaricare installer dai siti
web come su Windows: qui non servono. Se un programma che usavi su
Windows non esiste per Linux, vedi la tabella in fondo e la
[`FAQ.md`](FAQ.md).

## 4. Aggiornare il sistema (con rete di sicurezza)

TushiOS ti **avvisa** quando ci sono aggiornamenti (una notifica, al
massimo due volte al giorno) ma **non aggiorna mai da sola**: decidi tu
quando. Per aggiornare:

1. Apri **«Aggiorna TushiOS»** dal menu Start — oppure la scheda
   **«Aggiorna il sistema»** nella finestra «Benvenuto in TushiOS»:
   è la stessa azione — e inserisci la tua password.
2. Si apre una finestra che mostra l'avanzamento. Se compaiono domande
   (conflitti, sostituzioni di pacchetti), leggile e conferma con Invio
   per la scelta predefinita, come indicato a schermo.
3. A fine aggiornamento, se è stato aggiornato il kernel o il desktop,
   TushiOS ti consiglia di riavviare. Fallo quando ti comoda.

Prima di aggiornare, TushiOS crea automaticamente uno **snapshot** del
sistema (una fotografia dello stato attuale, possibile perché il disco è
in formato Btrfs), e un altro a aggiornamento finito. Se un aggiornamento
rompesse qualcosa — succede di rado, ma su un sistema che si aggiorna in
continuazione può succedere — **tornare indietro** è semplice:

1. Riavvia il PC.
2. Nel menu di avvio (GRUB) scegli la voce degli **snapshot** di TushiOS.
3. Seleziona lo snapshot precedente all'aggiornamento e avvia: il sistema
   torna esattamente com'era prima.

I tuoi documenti non vengono toccati dal rollback: lo snapshot riguarda il
sistema, non la cartella Home. In alternativa, dall'app **Btrfs Assistant**
puoi vedere e gestire gli snapshot da interfaccia grafica, senza riavviare.

Due regole che ti proteggono: aggiorna **regolarmente** (ogni 1–2
settimane è un buon ritmo: gli aggiornamenti arretrati di mesi sono quelli
rischiosi) e non spegnere il PC a metà aggiornamento.

## 5. Documenti Office

**LibreOffice** è già installato e configurato per salvare nei formati di
Microsoft Office: `.docx` per i testi, `.xlsx` per i fogli di calcolo,
`.pptx` per le presentazioni. Apri i file che ricevi con doppio clic, come
sempre.

Da sapere, onestamente: la compatibilità è molto buona per documenti
normali, ma un documento Word molto complesso (macro, impaginazione
spinta) potrebbe apparire leggermente diverso. Le **macro VBA** non
funzionano in LibreOffice: se un file di lavoro ne dipende, quello è un
caso in cui tenere Windows in dual boot ha senso.

## 6. Stampanti e scanner

La maggior parte delle stampanti moderne (in particolare quelle di rete /
Wi-Fi con supporto *driverless*/AirPrint) viene rilevata da sola:

1. Accendi la stampante e collegala alla stessa rete (o via USB).
2. Apri **Impostazioni di sistema → Stampanti → Aggiungi stampante** e
   selezionala dall'elenco.

Se la stampante non compare, apri l'app **Configura stampanti** (dal menu
Start) e riprova l'aggiunta da lì. Per alcuni modelli vecchi servono
driver aggiuntivi installabili da Discover/pacman (es. il pacchetto
`gutenprint`, non incluso nella ISO per contenerne il peso).

Per **scansionare** c'è già installata **Skanpage**: aprila dal menu
Start, scegli lo scanner dall'elenco (funziona con le multifunzione di
rete/Wi-Fi moderne e con gli scanner USB), fai l'anteprima e salva la
scansione come PDF o immagine. Se lo scanner non compare, verifica che
la multifunzione sia accesa e sulla stessa rete del PC, poi riapri
Skanpage. Come per le stampanti, i modelli molto vecchi potrebbero
richiedere driver aggiuntivi: in v0.1-alpha lo scanner non è ancora
stato provato su hardware fisico.

## 7. File e cartelle

**Dolphin** è l'equivalente di Esplora file: si apre dall'icona della
cartella sulla barra. La tua **Home** contiene Documenti, Immagini, Musica,
Video, Scaricati — gli stessi nomi che conosci. I dischi e le chiavette USB
compaiono nella colonna di sinistra; prima di scollegare una chiavetta,
clicca l'icona di espulsione, come su Windows. Le partizioni Windows (NTFS)
e le chiavette exFAT vengono lette e scritte normalmente.

## Dove sono le cose: Windows → TushiOS

| Su Windows 11 | Su TushiOS | Note |
|---|---|---|
| Menu Start | Menu Start (icona sulla barra, tasto Super) | Cerca app, file e impostazioni scrivendo |
| Barra delle applicazioni | Barra in basso centrata | Clic destro sulle icone per appuntarle |
| Microsoft Store | **Discover** (app da Flathub) | Gratuito, nessun account |
| Windows Update | **«Aggiorna TushiOS»** nel menu Start (scheda «Aggiorna il sistema» nella finestra di benvenuto) | Con snapshot e rollback; mai forzato |
| Impostazioni | **Impostazioni di sistema** | Schermo, rete, audio, utenti, stampanti… |
| Pannello di controllo | **Centro di controllo TushiOS** (menu Start) | Un unico posto per capire se il PC sta bene: Sistema, Prestazioni, Gaming, Manutenzione, Aspetto, Sicurezza, Recovery. Le impostazioni dettagliate restano quelle di sistema |
| Esplora file | **Dolphin** | Home con Documenti, Immagini, Scaricati… |
| Microsoft Edge | **Firefox** | Già installato; Chrome/Chromium in Discover |
| Microsoft Office | **LibreOffice** | Salva in `.docx`/`.xlsx`/`.pptx` di default |
| Blocco note | **Kate** (o KWrite) | Editor di testo |
| Paint | **GIMP** (avanzato) / KolourPaint in Discover | |
| Foto / Visualizzatore immagini | **Gwenview** | |
| Lettore PDF (Edge/Acrobat) | **Okular** | Annotazioni incluse |
| Windows Media Player / Film e TV | **VLC** | Riproduce praticamente tutto |
| Strumento di cattura | **Spectacle** | Tasto Stamp per lo screenshot |
| Calcolatrice | **KCalc** | |
| Gestione attività (Ctrl+Maiusc+Esc) | **Monitor di sistema** (Ctrl+Esc) | Processi, CPU, RAM, rete |
| Archiviazione (spazio disco) | **Filelight** | Mappa visiva dello spazio occupato |
| Prompt dei comandi / PowerShell | **Konsole** | Non ti serve per l'uso normale |
| Windows Defender / antivirus | Firewall **ufw** attivo di serie | Vedi FAQ: l'antivirus di solito non serve |
| Ripristino configurazione di sistema | **Snapshot Btrfs** (menu GRUB / Btrfs Assistant) | Automatici a ogni aggiornamento |
| Account Microsoft | Account locale con password | Nessun account online richiesto |
| Cestino | Cestino (in Dolphin) | |
| `C:\Utenti\<nome>\` | `/home/<nome>/` (la "Home") | |
| Programmi installati in `C:\Programmi` | Gestiti dal sistema | Non si installa a mano nelle cartelle |
| Scanner (app Scanner di Windows) | **Skanpage** | Già installata; multifunzione di rete e USB |
| Lettore schermo (Assistente vocale) | **Orca** | Tasto Windows + Alt + S; non parte da solo |
| File `.exe` / `.msi` | Non si avviano: doppio clic → finestra di spiegazione in italiano | Alternative in Discover; vedi FAQ |

## Se qualcosa non va

- **Un aggiornamento ha rotto qualcosa** → riavvia e scegli lo snapshot
  precedente dal menu di avvio (sezione 4).
- **Il Wi-Fi non compare** → verifica in live prima di installare; alcuni
  chip richiedono driver aggiuntivi (vedi [`FAQ.md`](FAQ.md)).
- **Il PC non è visibile via Bluetooth** → è normale: diventa visibile
  solo per 3 minuti quando apri le impostazioni Bluetooth (sezione 2).
- **Hai dimenticato la password** → vedi la procedura onesta in
  [`FAQ.md`](FAQ.md#ho-dimenticato-la-password-cosa-faccio).
- **Vuoi capire come funziona sotto** → l'[Arch Wiki](https://wiki.archlinux.org/)
  (anche in italiano) è la documentazione di riferimento: TushiOS è Arch,
  quindi quasi tutto ciò che leggi lì vale anche qui.
