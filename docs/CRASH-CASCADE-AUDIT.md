# Audit cascata crash: drkonqi / coredump / restart kwin (2026-12-20)

Audit **statico** (niente VM, niente build) innescato dalla forense
ISO7 (`docs/test-evidence/FORENSIC-KWIN.md`, ipotesi H4): il primo
crash kwin avviene a sistema scarico, ma ogni crash scatena
drkonqi + systemd-coredump (core 9–10,4 MiB compressi, ritardo di
registrazione 17–30 s sotto TCG), load 11–17, 6+ GUI drkonqi vive
(RSS 66–420 MiB ciascuna) e SIGABRT a cascata dei client Wayland.
Domanda di prodotto: su hardware reale 4 GB ex-Windows, un crash
compositore raro non deve diventare un loop che brucia CPU/RAM.
Questo documento inventaria cosa governa la cascata nel repo, valuta
le mitigazioni e applica solo quella chiaramente a basso rischio.

## 1. Inventario (repo, alla data dell'audit)

### Pacchetti

- **`drkonqi` è esplicito** in `iso/packages.x86_64` (blocco Plasma
  essenziale), non un arrivo accidentale: è nel gruppo `plasma` di
  extra (6.8.4) e nessun pacchetto in lista lo richiede come
  dipendenza dura (su Arch lo richiedono `plasma-meta`, che noi non
  installiamo, e `kcrash` solo come optdepend). Toglierlo dalla
  lista lo rimuoverebbe davvero, insieme alle sue dipendenze esclusive
  (`gdb`, `python-psutil`, `python-pygdbmi`, `python-sentry_sdk`:
  verificate nel PKGBUILD Arch di drkonqi 6.8.4).
- `systemd-coredump` non è un pacchetto separato su Arch: è parte di
  `systemd` (in `base`). `coredumpctl` è quindi sempre presente.
- Nessun altro crash handler in lista (niente `abrt`, niente
  `systemd-coredump` extra, niente telemetria: vedi `docs/PRIVACY.md`,
  segnalazione drkonqi solo manuale).

### Configurazione in airootfs/skel

- **Nessuna config drkonqi**: niente `drkonqirc` in skel, niente
  `IncludeAll`, niente `KDE_COREDUMP_NOTIFY`. Comportamento upstream
  puro: il launcher raccoglie i crash KDE (KCrash metadata) e apre
  `drkonqi-coredump-gui --notify` per ognuno. In ISO7 installato si
  vedono infatti 6 GUI contemporanee, una per PID kwin crashato,
  più un `drkonqi-coredump-processor --settle-first --pickup`
  residente (`checks-installed.txt`): **nessuna deduplica per
  programma/segnalatura è in atto** nella nostra config, e upstream
  Plasma 6.8 ha sì lavorato su "multiple crashes"/burst del launcher
  socket, ma l'evidenza ISO7 mostra che non basta a collassare N
  crash identici dello stesso binario in una sola GUI.
- **Nessun `coredump.conf` né `coredump.conf.d/`** prima di questo
  audit: valevano i default upstream systemd (vedi §2a).
- **Drop-in live esistenti**:
  `etc/systemd/system/systemd-coredumpd.service.d/10-tushios-live.conf`
  e `.../systemd-coredump-register.service.d/10-tushios-live.conf`,
  entrambi `ConditionPathExists=!/run/archiso`, con commento
  "niente coredump sulla live (root overlay effimera)" e riferimento
  al bug B-04 (messaggio `[DEPEND] Dependency failed for Kernel Core
  Pattern Register` a schermo).
  **Attenzione, il commento promette più di quanto il codice fa**:
  quei drop-in spengono solo il nuovo manager `systemd-coredumpd` +
  register (protocollo kernel coredump socket, systemd ≥262/kernel
  recenti). Il percorso legacy (`kernel.core_pattern` pipe →
  `systemd-coredump.socket`/`systemd-coredump@.service`) resta attivo,
  ed è quello che in ISO7 live ha processato i core e alimentato
  drkonqi (load 11,47 con drkonqi-coredump-processor/systemd-coredump
  in testa, forense §Timeline live). Quindi in live i coredump
  **avvengono eccome**, sull'overlay effimera in RAM. Non è
  necessariamente sbagliato (in live la diagnostica serve, e senza
  core non avremmo gli stack), ma va saputo: chi legge il commento
  crede il contrario. Da verificare in VM (§4) quale percorso è
  attivo live vs installato (`cat /proc/sys/kernel/core_pattern`,
  stato delle quattro unità) e poi correggere il commento o il
  comportamento, consapevolmente. In questo audit non lo tocco:
  cambiare il percorso coredump in live ora inquinerebbe la
  bisezione kwin in corso e rischia di farci perdere proprio lo
  stack del primo crash.
- **Nessun limite core (`ulimit -c`)**: niente `etc/security/limits.conf`
  in airootfs, niente `DefaultLimitCORE`/`LimitCORE` nei drop-in
  systemd presenti, niente `kernel.core_pattern`/`core_pipe_limit`
  nei sysctl (`98-tushios-hardening.conf` imposta solo
  `fs.suid_dumpable=0`, corretto). Vale il default: i servizi utente
  systemd ereditano `RLIMIT_CORE` illimitato e systemd-coredump lo
  onora. Il tetto effettivo era quindi solo `ProcessSizeMax` upstream.
- **Nessun drop-in per `plasma-kwin_wayland.service`** in
  `etc/systemd/user/` (ci sono solo kactivitymanagerd, ksplash,
  plasmashell, powerdevil): la restart policy kwin non è nostra.

### Da dove viene "restart count 10"

Non da systemd. L'evidenza installata mostra
`/usr/bin/kwin_wayland_wrapper --xwayland` vivo (PID 736) mentre i
figli `kwin_wayland` muoiono e rinascono con
`KWIN_RESTART_COUNT=3…10` in env: è il **wrapper upstream di KWin**
(socket handover Wayland: tiene il socket, riavvia il compositore
dopo un crash così i client Qt/KDE possono riconnettersi invece di
morire tutti). Il conteggio e il suo limite (il wrapper rinuncia
dopo ~10 restart, la sessione finisce e si torna al greeter) sono
logica compilata upstream, non una direttiva `Restart=`/`StartLimit*`
dell'unità `plasma-kwin_wayland.service` e non configurabile da
drop-in: un drop-in potrebbe solo cambiare come systemd tratta il
wrapper intero (es. `Restart=no` sull'unità = al primo esaurimento
del wrapper la sessione muore comunque; `StartLimitBurst` basso =
uccidere la sessione prima che il wrapper finisca i suoi tentativi,
contro il design di recupero). In più il conteggio non si azzera col
tempo: crash rari e distanti nella stessa sessione si sommano fino
al limite. Conclusione: **restart policy kwin = upstream, intoccabile
sensatamente da distro**; l'unica leva vera è che kwin non crashi
(bisezione in corso) e che la cascata intorno costi poco (questo
audit).

## 2. Mitigazioni valutate (target 4 GB ex-Windows)

### a) Limiti coredump — APPLICATA (basso rischio)

Default upstream systemd (man `coredump.conf(5)`): `Storage=external`,
`Compress=yes`, `ProcessSizeMax=32G` e `ExternalSizeMax=32G` su 64 bit,
`JournalSizeMax=767M` (versioni recenti; 10M in quelle vecchie),
`MaxUse=` 10% del disco (tetto 4G), `KeepFree=` 15% (tetto 4G).
Sono tarati per workstation/server. Su un SSD piccolo da PC
ex-Windows, un'app in crash-loop può accumulare GB di core e journal
prima che l'utente neofita capisca; in live i core stanno
nell'overlay in RAM, in competizione diretta coi 4 GB.

Applicato `iso/airootfs/etc/systemd/coredump.conf.d/10-tushios.conf`:

```ini
[Coredump]
Storage=external
Compress=yes
ProcessSizeMax=1G
ExternalSizeMax=256M
JournalSizeMax=32M
MaxUse=512M
KeepFree=1G
```

Pro: tetto disco/journal certo e piccolo; valori generosi rispetto
all'evidenza (core kwin ~10 MiB compressi, RSS ~330 MiB: resta
interamente processabile, stack e segnalazione drkonqi intatti);
reversibile cancellando un file; nessun effetto sul primo crash né
sulle misure della bisezione (8 core × 10 MiB ≪ 512M).
Contro onesti: **non ferma il loop e non riduce CPU/RAM per crash**
(il costo è processamento + GUI drkonqi, non i 10 MiB su disco);
core enormi di browser/giochi (>1G) non verranno processati e la
storia oltre 512M viene potata — accettabile per il target: conta
l'ultimo crash, non l'archivio. `KeepFree=1G` su disco quasi pieno
pota i core vecchi più aggressivamente: è lo scopo.
Ambito: airootfs finisce sia in live sia nell'installato (Calamares
`unpackfs.conf` copia lo squashfs, esclude solo home live/cache/log):
**è il comportamento voluto**, il tetto serve in entrambi.

Alternative scartate: `Storage=none`+`ProcessSizeMax=0` (niente core
del tutto: uccide la diagnostica e la segnalazione GUI, proprio in
alpha quando serve); cap stretti tipo `ProcessSizeMax=64M` (il core
kwin non compresso supera verosimilmente quella soglia: perderemmo
lo stack del compositore, il crash che più ci interessa).

### b) drkonqi — TENERE, non configurare ora (raccomandazione)

Opzioni:
1. **Lasciarlo com'è** (scelta attuale). Pro: l'utente ex-Windows
   vede "il programma si è chiuso, vuoi segnalarlo?" invece del
   nulla; in alpha è il canale con cui un crash reale su hardware
   vero diventa un report KDE utile; `docs/PRIVACY.md` già dichiara
   invio solo manuale. Contro: in crash-loop apre una GUI per crash
   (6+ in ISO7, 66–420 MiB RSS l'una: su 4 GB è la parte che rende
   la sessione irrecuperabile).
2. **Configurarlo per non aprire N dialoghi**: non esiste una chiave
   `drkonqirc` documentata per deduplica/rate-limit (l'unica nota è
   `IncludeAll`, che allarga il perimetro: opposto di quel che
   vogliamo). Le leve reali sono systemd: mascherare
   `drkonqi-coredump-launcher.socket` (utente) o
   `drkonqi-coredump-processor@.service` (sistema) spegne la GUI ma
   lascia core + `coredumpctl` intatti; oppure drop-in di priorità
   (`Nice=10`, `CPUWeight=` basso, `IOSchedulingClass=idle`) su
   `systemd-coredump@.service.d/`, `drkonqi-coredump-processor@.service.d/`
   e `drkonqi-coredump-launcher@.service.d/` per far pagare la
   cascata a bassa priorità senza perdere nulla. Pro: mirate,
   reversibili. Contro: non verificate in VM (nomi unità template,
   ereditarietà nice verso la GUI, interazione col `--settle-first`);
   mascherare la GUI è una decisione di prodotto (perdita segnalazione
   facile) da non prendere su evidenza TCG; i drop-in di priorità
   cambierebbero i tempi della cascata e inquinerebbero le misure
   della bisezione in corso. **Raccomandazione: dopo la bisezione,
   provare in VM prima i drop-in di priorità (zero perdita
   funzionale), e solo se la GUI multipla resta un problema su
   hardware reale valutare il mask del launcher.**
3. **Rimuovere il pacchetto**: pro, via anche gdb/python-sentry e
   ~peso ISO; contro, l'utente perde la segnalazione crash GUI
   (resta `coredumpctl` da terminale: per il target neofita equivale
   a niente), e in alpha perdiamo i report proprio mentre il prodotto
   è fragile. Sconsigliato ora; rivalutare a prodotto stabile se i
   report non arrivano comunque.

### c) Restart policy kwin — NON TOCCARE

Come da inventario: wrapper upstream, limite ~10 non configurabile.
Drop-in systemd sull'unità possono solo peggiorare il recupero
(sessione uccisa prima) o non fare nulla. Se in futuro si volesse un
comportamento diverso (es. dopo N crash rapidi tornare al greeter con
messaggio chiaro invece di 10 tentativi), è una patch/feature upstream
KWin o un supervisore nostro: fuori scala per una mitigazione, e
comunque da decidere con dati da hardware reale, non TCG.

### d) "Niente modifiche" — scartata solo per il cap disco

Per drkonqi e restart vale (d): il rischio di toccarli ora supera il
beneficio dimostrato. Per il cap coredump no: è un tetto a un default
pensato per server, con valori sopra l'evidenza reale, reversibile
con `rm`. È l'unica modifica applicata da questo audit.

## 3. Modifiche applicate

- **Nuovo** `iso/airootfs/etc/systemd/coredump.conf.d/10-tushios.conf`
  (contenuto e razionale in §2a, commenti nel file). Vale live +
  installato via unpackfs, voluto.
- **Nuovo** questo documento.
- Nessuna modifica a pacchetti, drkonqi, unità kwin, drop-in live
  coredumpd, sysctl o skel.

## 4. Da verificare in VM (oltre la bisezione già in coda)

Non duplico il test "tempo-al-primo-crash con drkonqi mascherato"
già in coda alla bisezione (FORENSIC-KWIN test 7). In più, alla
prossima VM utile:

1. `systemd-analyze cat-config systemd/coredump.conf` live e
   installato: il drop-in 10-tushios è letto e i valori effettivi
   sono quelli attesi; un crash provocato (`kill -SEGV` su app KDE
   di prova) produce core ≤ cap, `coredumpctl info` con stack, e
   GUI drkonqi singola.
2. Percorso coredump live vs installato: `cat
   /proc/sys/kernel/core_pattern` e stato di
   `systemd-coredumpd.service`, `systemd-coredump-register.service`,
   `systemd-coredump.socket`, `systemd-coredump@.service` in
   entrambi; chiarire il commento "niente coredump sulla live" dei
   drop-in esistenti (correggere commento o comportamento).
3. `ulimit -c` nella sessione utente e `systemctl --user show
   plasma-kwin_wayland.service -p LimitCORE -p Restart -p
   StartLimitBurst`: conferma statica dell'inventario (nessun limite
   nostro, restart dal wrapper).
4. Solo dopo la bisezione: drop-in di priorità (§2b.2) su
   coredump@/processor@/launcher@, misura load/RAM in crash-loop
   provocato vs senza; criterio: sessione resta usabile (input,
   tty, logout) durante il loop.
5. Su hardware reale/KVM 4 GB: un crash compositore singolo deve
   dare 1 GUI drkonqi, desktop recuperato dal wrapper, nessun
   accumulo oltre i cap dopo crash ripetuti provocati.
