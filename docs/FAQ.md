# TushiOS — Domande frequenti

Risposte oneste, inclusi i "no" e i "dipende". TushiOS v0.1-alpha è in sviluppo e non ancora rilasciata:
dove una cosa non è ancora stata testata, è scritto.

## Posso tenere Windows e TushiOS sullo stesso PC? (dual boot)

Sì, è un caso previsto: l'installer Calamares può installare TushiOS nello
spazio libero del disco e il menu di avvio GRUB rileva Windows
(`os-prober`), così all'accensione scegli quale sistema avviare.

Come farlo in sicurezza:

1. **Backup completo** dei dati importanti. Il dual boot è un'operazione
   sul disco: se va storto qualcosa (o salta la corrente a metà), il
   backup è l'unica rete vera.
2. Da **Windows**, apri *Gestione disco* e **riduci la partizione di
   Windows** della quantità che vuoi dare a TushiOS (almeno 20 GB, meglio
   60). Lascia lo spazio come "non allocato": non crearci partizioni da
   Windows.
3. **Disattiva l'Avvio rapido** di Windows (Pannello di controllo →
   Opzioni risparmio energia → "Specifica comportamento pulsanti di
   alimentazione"). Con l'Avvio rapido attivo, Windows lascia il disco in
   uno stato "ibernato" e Linux potrebbe rifiutare di scrivere sulla
   partizione Windows o, peggio, corromperla.
4. Avvia la live di TushiOS e installa scegliendo lo **spazio libero**;
   verifica due volte, nella schermata di riepilogo, che la partizione di
   Windows non sia segnata per la formattazione.
5. Se il PC usa **BitLocker**, sospendilo prima dell'installazione e tieni
   a portata di mano la chiave di ripristino: modificare l'avvio può farla
   richiedere al primo riavvio di Windows.

Da sapere: gli aggiornamenti importanti di Windows a volte riscrivono
l'ordine di avvio UEFI e il PC parte dritto in Windows "dimenticando"
GRUB. Non si perde nulla: si ripristina l'ordine di avvio dalle
impostazioni UEFI del PC. La v0.1-alpha non è firmata per **Secure Boot**:
potrebbe servire disattivarlo per avviare la live.

Guida completa passo passo (preparazione, ora di Windows, file condivisi,
disinstallazione): [DUAL-BOOT.md](DUAL-BOOT.md).

## Secure Boot: devo disattivarlo? Posso riattivarlo dopo?

Per installare, sì: **TushiOS v0.1-alpha non è firmata per Secure Boot**
(né la ISO live, né GRUB, né il kernel) e non include shim, quindi con
Secure Boot attivo la chiavetta live non parte. Va disattivato dalle
impostazioni UEFI, sospendendo prima BitLocker e tenendo a portata di
mano la sua chiave di ripristino: cambiare lo stato di Secure Boot è
proprio il tipo di modifica che la fa richiedere.

Dopo l'installazione puoi lasciarlo disattivato — è la configurazione
supportata e TushiOS funziona identica — oppure riattivarlo firmando
GRUB e kernel con chiavi tue tramite `sbctl`. È una procedura da
utente avanzato, con rischi reali da conoscere prima (BitLocker,
moduli kernel non firmati come potenzialmente il driver NVIDIA,
aggiornamenti del firmware che ripristinano le chiavi di fabbrica, un
rischio brick piccolo ma non zero su alcuni PC) e **non ancora testata
su hardware fisico con TushiOS v0.1-alpha**. Se non hai un motivo concreto
per riattivarlo — tipicamente un dual boot con giochi Windows il cui
anti-cheat lo richiede — il consiglio onesto è lasciarlo disattivato.
La guida completa, con recovery inclusa, è in
[SECURE-BOOT.md](SECURE-BOOT.md).

## Posso giocare su TushiOS?

Dipende dai giochi, e preferiamo dirtelo chiaro:

- **Molti giochi Windows funzionano** tramite Proton (la tecnologia di
  Valve integrata in Steam): installa Steam da Discover, attiva Proton
  nelle impostazioni e la gran parte del catalogo single-player gira,
  spesso bene. Il sito [ProtonDB](https://www.protondb.com/) dice, gioco
  per gioco, cosa aspettarsi.
- **I giochi con anti-cheat aggressivo** (molti titoli competitivi online:
  es. quelli con Vanguard, o anti-cheat che rifiutano Linux) **non
  funzionano e non funzioneranno** finché l'editore non abilita Linux.
  Non è un limite di TushiOS: vale per ogni distribuzione. Se il tuo gioco
  principale è uno di quelli, tieni Windows in dual boot.
- I giochi nativi Linux e quelli da emulatori funzionano normalmente.
- TushiOS v0.1-alpha non include ottimizzazioni gaming specifiche (kernel
  personalizzati, GameMode preinstallato): è un sistema generalista. Su
  schede NVIDIA, per giocare serve il driver proprietario/open NVIDIA
  (vedi sotto), non quello di serie.

## Ho una scheda NVIDIA: cosa devo fare?

Di serie TushiOS usa il driver open incluso nel kernel (Nouveau/NVK):
sufficiente per desktop, video e uso normale, ma non per giocare o per
l'accelerazione CUDA. I driver NVIDIA **non** sono nella ISO, per scelta:
su hardware che non li ha sono peso e rischio in più.

Sul sistema **installato**, la finestra **«Benvenuto in TushiOS»** ha una
scheda **«Driver NVIDIA opzionali»** che rileva la scheda e mostra il
comando guidato per installare il driver open ufficiale NVIDIA adatto al
kernel LTS di TushiOS. In live quella scheda non compare: un driver
installato dalla chiavetta sparirebbe al riavvio, quindi si fa dopo
l'installazione. Il comando che la scheda ti propone è:

```bash
sudo pacman -Syu nvidia-open-lts nvidia-utils
```

È l'unico passaggio "da terminale" che potresti incontrare, e la finestra
di benvenuto lo spiega con pulsanti per copiare il comando e aprire la
guida dell'[Arch Wiki](https://wiki.archlinux.org/title/NVIDIA). Dopo
l'installazione riavvia. Se qualcosa va storto, lo snapshot pre-aggiornamento
e il rollback dal menu GRUB ti riportano allo stato precedente.

Note oneste: le schede NVIDIA molto vecchie (pre-GTX 900 circa) non sono
supportate da `nvidia-open` e richiedono driver legacy dall'AUR, che
TushiOS non supporta ufficialmente: per quelle, il driver di serie è la
scelta sensata. La sessione desktop è Wayland (Plasma 6 non offre più la
sessione X11): con i driver NVIDIA recenti funziona, ma è uno dei punti da
verificare sui test hardware della v0.1-alpha.

## Posso cifrare il disco (LUKS)?

Sì, l'installer offre la cifratura del sistema (LUKS) nel
partizionamento automatico e manuale — ma in v0.1-alpha è dichiarata
**sperimentale**: è entrata nella quarta ISO di sviluppo e il test di
installazione cifrata è ancora in corso, quindi non è ancora una
funzione dimostrata end-to-end. Dettagli tecnici e compromessi
(generazione luks1, perché) in [`LUKS.md`](LUKS.md).

Se la attivi, devi sapere tre cose:

- Ad ogni avvio digiti la **passphrase di cifratura** prima del login:
  è diversa dalla password del tuo account.
- **Passphrase dimenticata = dati persi.** Non esiste una chiave di
  recupero stile BitLocker e nessuno può sbloccare il disco per te:
  è esattamente ciò per cui la cifratura esiste. Backup regolari dei
  documenti importanti restano indispensabili.
- L'**ibernazione** su disco cifrato non è supportata in v0.1-alpha
  (la sospensione in RAM è un'altra cosa).

Il consiglio onesto per la prima installazione alpha: provala solo su
un PC secondario o in macchina virtuale, con un backup completo, finché
il test di installazione cifrata non è registrato come riuscito.

## Serve un antivirus?

Per l'uso domestico normale, **no**: non installare antivirus "per Windows"
su TushiOS. I motivi pratici:

- Il malware in circolazione colpisce quasi sempre Windows; i file `.exe`
  infetti su Linux semplicemente non si eseguono.
- Le app si installano da Discover/Flathub e dai repository firmati, non da
  installer scaricati a caso dal web: è questa la protezione principale,
  insieme agli aggiornamenti regolari.
- Il **firewall `ufw` è attivo di serie** (connessioni in entrata
  bloccate) e si gestisce graficamente con Gufw.

Detto questo, Linux non è immune per magia: un allegato o un link di
phishing possono rubarti le credenziali in qualsiasi sistema, e uno script
scaricato dal web ed eseguito volontariamente può fare danni anche qui.
Le difese vere sono: aggiornare, installare solo da Discover/repository,
non eseguire comandi copiati da siti a caso, e backup dei documenti
importanti. Se condividi file con PC Windows e vuoi controllare di non
passare loro file infetti, ClamAV è installabile da Discover/pacman — ma è
un favore agli altri, non una necessità per te.

## Ho dimenticato la password: cosa faccio?

La password di TushiOS è quella che hai scelto in installazione: serve per
accedere e per le operazioni amministrative (aggiornamenti inclusi). Non
esiste un "recupera password" via email come per l'account Microsoft,
perché l'account è locale: è una scelta di privacy, ma significa che la
password va conservata (un gestore di password è l'ideale).

Se l'hai dimenticata, il recupero è possibile ma richiede la chiavetta
live e qualche passaggio tecnico — è l'unico caso in cui il terminale è
davvero necessario:

1. Avvia il PC dalla **live di TushiOS** (la stessa chiavetta usata per
   installare).
2. Apri Dolphin e monta la partizione del sistema installato (con Btrfs,
   il subvolume `@`): cliccala nella colonna di sinistra.
3. Apri Konsole e usa `arch-chroot` sul punto di montaggio, poi il comando
   `passwd <tuonomeutente>` per impostare una nuova password.
4. Riavvia senza chiavetta e accedi con la nuova password.

La procedura dettagliata e aggiornata è quella dell'Arch Wiki
([Reset lost root password](https://wiki.archlinux.org/title/Reset_lost_root_password)),
adattata al subvolume Btrfs. Se avevi cifrato il disco (LUKS) e hai perso
anche la passphrase di cifratura, invece, **i dati sono irrecuperabili**:
è esattamente ciò per cui la cifratura esiste. In quel caso serve il
backup.

## Un aggiornamento ha rotto il sistema: come torno indietro? (rollback)

È il caso per cui TushiOS crea gli snapshot. Se hai installato con il
partizionamento consigliato (Btrfs):

1. Riavvia il PC.
2. Nel menu di avvio **GRUB**, apri la voce degli **snapshot** TushiOS.
3. Scegli lo snapshot **precedente** all'aggiornamento problematico
   (sono etichettati con data e descrizione pre/post) e avvialo.
4. Il sistema parte com'era prima dell'aggiornamento. I tuoi documenti in
   Home non vengono toccati.

Se il sistema si avvia ma qualcosa non funziona (un'app, il desktop), puoi
gestire gli snapshot anche da interfaccia grafica con **Btrfs Assistant**,
senza passare dal menu di avvio.

Limiti onesti: lo snapshot copre il sistema, **non è un backup** — se il
disco si rompe, snapshot e sistema se ne vanno insieme. E se hai scelto
ext4 invece di Btrfs in installazione, gli snapshot non esistono: è il
motivo per cui Btrfs è il default consigliato.

## Posso aprire programmi Windows .exe? I miei programmi Windows funzionano?

No, non direttamente: i file `.exe`/`.msi` sono programmi per Windows e
su TushiOS non si installano né si avviano. Se fai doppio clic su uno di
questi file, TushiOS apre una finestra in italiano che te lo spiega e ti
indica dove cercare l'alternativa — **Discover** (menu Start →
Discover), dove quasi tutti i programmi hanno una versione per TushiOS o
un equivalente gratuito. Non scaricare installer dai siti web come su
Windows: qui non servono.

Quasi sempre esiste un'alternativa nativa installabile da Discover:
LibreOffice per Office, GIMP/Krita per la grafica, OBS per
registrare/streammare, VLC per i video, Firefox/Chrome per il web.
Alcuni programmi Windows possono girare tramite **Wine** (e i giochi
tramite Proton in Steam), con risultati variabili da programma a
programma; Wine non è preinstallato e non è una strada che consigliamo
come prima scelta. I casi in cui Windows resta necessario sono noti e
pochi: software professionale specifico senza versione Linux, macro VBA
complesse, giochi con anti-cheat che rifiuta Linux. Per quelli, dual boot.

## Come scansiono un documento?

Con **Skanpage**, già installata: aprila dal menu Start, scegli lo
scanner dall'elenco, fai l'anteprima e salva la scansione come PDF o
immagine. Funziona con le multifunzione di rete/Wi-Fi moderne e con gli
scanner USB; per quelle di rete, stampante e PC devono stare sulla
stessa rete. Se lo scanner non compare, verifica che la multifunzione
sia accesa e riapri Skanpage. Onestamente: in v0.1-alpha la scansione
non è ancora stata provata su hardware fisico, e i modelli molto vecchi
potrebbero richiedere driver aggiuntivi.

## Il PC non è visibile via Bluetooth: è rotto?

No, è voluto. Il Bluetooth è acceso di serie (cuffie, mouse e tastiere
già associati si ricollegano da soli), ma il PC **non è visibile** agli
altri dispositivi finché non apri le impostazioni Bluetooth (icona
Bluetooth in basso a destra): da quel momento è visibile e associabile
per **3 minuti**, poi la finestra si chiude da sola. È la stessa logica
di telefoni e Windows: nessuno può provare ad associarsi al tuo PC a tua
insaputa. Se i 3 minuti scadono prima di finire, riapri le impostazioni
Bluetooth e riparte.

## Come attivo la lettura schermo?

Il lettore schermo **Orca** è già installato, ma non parte da solo e non
compare nel menu Start: si avvia con la scorciatoia **tasto Windows +
Alt + S**. Nota onesta per la v0.1-alpha: la scorciatoia è configurata di
serie, ma l'attivazione reale con la voce in italiano è ancora in fase
di verifica nei test; se non parte o la voce non è quella giusta, è un
limite noto dell'alpha, non un errore tuo.

## Il mio PC è vecchio / ha 4 GB di RAM: ce la fa?

È uno degli obiettivi dichiarati del progetto: zram attivo, kernel LTS,
effetti moderati, niente servizi inutili. Il minimo è 4 GB di RAM e 20 GB
di disco; con 8 GB l'esperienza è più comoda, soprattutto con molte schede
del browser aperte. La verifica vera arriverà dai test su hardware fisico
della v0.1-alpha (vedi le note di rilascio): finché non ci sono, la risposta
onesta è "progettata per questo, da confermare". La live dalla chiavetta
USB è il test migliore: se lì il desktop è fluido e Wi-Fi/audio
funzionano, l'installazione su disco sarà più veloce della live.

## TushiOS è "solo Arch con un tema"? Posso usare pacman e l'AUR?

Sotto il cofano sì, è Arch: `pacman`, l'Arch Wiki e i repository Arch
funzionano come su qualsiasi Arch, e chi vuole imparare può farlo. Le
differenze sono tutto ciò che sta sopra: installer grafico, layout e
configurazioni pronte, app scelte, aggiornamenti guidati con snapshot,
finestra di benvenuto, firewall e zram attivi di serie.

L'**AUR** non è supportato ufficialmente: i pacchetti AUR sono script di
terze parti che compilano software sul tuo PC, e su un sistema pensato per
chi non usa il terminale sono un rischio (aggiornamenti che si rompono,
manutentori che spariscono). Discover/Flathub copre la gran parte delle
app. Se sai cosa stai facendo, nulla ti impedisce di usarlo — ma se un
aggiornamento si rompe per un pacchetto AUR, la prima mossa è il rollback
e la rimozione del pacchetto incriminato.

## Quanto spesso devo aggiornare? E se non aggiorno per mesi?

TushiOS è una *rolling release*: gli aggiornamenti arrivano in continuazione
invece che in grandi versioni annuali. Il ritmo consigliato è aggiornare
**ogni 1–2 settimane** con «Aggiorna TushiOS» dal menu Start (o la scheda
«Aggiorna il sistema» nella finestra di benvenuto: stessa azione): pochi
minuti, con snapshot automatico prima. Saltare mesi è sconsigliato: su Arch gli aggiornamenti
molto arretrati possono richiedere interventi manuali (chiavi di firma,
sostituzioni di pacchetti) che la guida grafica non sempre assorbe. Se
torni dopo mesi, fai prima un backup dei documenti, poi aggiorna e leggi
con calma le domande a schermo.

## La mia stampante / il Wi-Fi / una periferica non funziona

Prima verifica in **live**: se lì non funziona, quasi certamente non
funzionerà nemmeno installato, e hai risparmiato un'installazione. I
driver per Wi-Fi, audio e grafica integrata sono inclusi
(`linux-firmware` completo); le eccezioni note sono alcuni chip Wi-Fi
Broadcom vecchi (driver `broadcom-wl`, non incluso) e stampanti che
richiedono driver proprietari. Per le stampanti vedi la
[guida rapida](QUICKSTART.md#6-stampanti-e-scanner). Per tutto il resto,
l'Arch Wiki ha una pagina per quasi ogni periferica: cercare
"Arch Wiki + modello" è la mossa giusta.
