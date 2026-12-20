# TushiOS e Windows sullo stesso PC (dual boot)

Guida per chi arriva da Windows e vuole tenere entrambi i sistemi:
all'accensione scegli quale avviare.

> **Onestà prima di tutto:** TushiOS v0.1-alpha è predisposta per il
> dual boot (l'installer può installare nello spazio libero e il menu
> di avvio GRUB è configurato per rilevare Windows), ma **il dual boot
> non è ancora stato testato né su hardware fisico né in macchina
> virtuale con Windows vero**. Questa guida descrive la procedura
> standard e le protezioni da prendere; se un passaggio non corrisponde
> a ciò che vedi sullo schermo, fermati e non forzare: Windows e i tuoi
> dati valgono più di un'installazione riuscita al primo colpo.

Se hai un secondo disco libero, installare TushiOS lì è l'opzione più
sicura: Windows resta intatto sul suo disco. Questa guida copre il caso
più comune, un solo disco condiviso.

## 1. Prima di iniziare (da Windows)

Questi passaggi si fanno **da Windows, prima** di avviare la chiavetta
di TushiOS. Saltarli è la causa di quasi tutti i problemi da dual boot.

### 1.1 Backup

Fai un backup completo dei dati importanti su un supporto esterno o
cloud. Installare un secondo sistema operativo modifica le partizioni
del disco: se salta la corrente a metà o sbagli una scelta, il backup
è l'unica rete vera.

### 1.2 BitLocker: chiave di ripristino e sospensione

Se il disco di Windows è cifrato con **BitLocker** (su molti PC
Windows 11 la "Crittografia dispositivo" è attiva di fabbrica):

1. **Salva la chiave di ripristino** (48 cifre) fuori dal PC: su carta,
   sul telefono o nell'account Microsoft
   (<https://account.microsoft.com/devices/recoverykey>). Cambiare
   l'avvio del PC (Secure Boot, ordine di boot, nuovo bootloader) è
   esattamente il tipo di modifica che fa chiedere a BitLocker quella
   chiave al riavvio. Senza chiave, i dati cifrati sono persi: non
   esiste un modo per aggirarlo, nemmeno per noi.
2. **Sospendi la protezione** prima di installare: cerca "Gestisci
   BitLocker" nel menu Start → *Sospendi protezione* (oppure
   *Impostazioni → Privacy e sicurezza → Crittografia dispositivo*).
   La riattiverai da Windows a installazione finita e verificata.

Da sapere: con BitLocker attivo, da TushiOS **non potrai aprire la
partizione di Windows** per leggere i file (è cifrata, ed è giusto
così). Il menu GRUB può comunque avviare Windows, che si sblocca da
solo o chiedendo la chiave.

### 1.3 Disattiva l'Avvio rapido (Fast Startup)

Con l'Avvio rapido attivo, "Arresta il sistema" non spegne davvero
Windows: lo iberna in parte e lascia il disco in uno stato "in uso".
Linux, per proteggere i tuoi dati, rifiuterà di scrivere sulla
partizione Windows (o la aprirà in sola lettura), e l'installer non
dovrebbe ridimensionarla in quello stato.

1. Pannello di controllo → *Opzioni risparmio energia* → *Specifica
   comportamento dei pulsanti di alimentazione* → *Modifica le
   impostazioni attualmente non disponibili*.
2. Togli la spunta a **"Attiva avvio rapido"** e salva.
3. Da ora in poi, prima di avviare TushiOS, **arresta** Windows (non
   ibernarlo) e non lasciarlo in sospensione/ibernazione: scrivere da
   Linux su un Windows ibernato può corrompere il filesystem.

Nota: alcuni aggiornamenti importanti di Windows riattivano l'Avvio
rapido da soli. Se un giorno la partizione Windows torna in sola
lettura da TushiOS, è la prima cosa da ricontrollare.

### 1.4 Fai spazio: riduci la partizione da Windows

Lo spazio per TushiOS si libera **da Windows**, non dall'installer:
Windows conosce i suoi file "inamovibili" e ridimensiona la propria
partizione in sicurezza.

1. Cerca **Gestione disco** nel menu Start e aprilo.
2. Clic destro sulla partizione grande di Windows (di solito `C:`) →
   **Riduci volume**.
3. Riduci di almeno **20 GB** (meglio **60 GB** se il disco lo
   permette: sistema, app e snapshot di ripristino ci stanno comodi).
4. Lascia lo spazio ottenuto come **"Non allocato"**: non crearci
   partizioni e non formattarlo da Windows. Ci penserà l'installer.

Se Gestione disco offre molto meno spazio di quello libero, è per i
file inamovibili: accetta quello che offre o libera spazio su `C:`
prima. Non usare strumenti di terze parti per forzare il
ridimensionamento di una partizione con BitLocker.

**Partizioni da non toccare mai**, né da Windows né dall'installer:
la piccola partizione **EFI** (100–300 MB, contiene l'avvio di
Windows), la partizione **MSR** (16 MB, "riservata Microsoft") e la
partizione di **Ripristino/Recovery** (ambiente di recupero di
Windows). Cancellarle o formattarle può impedire l'avvio o il
ripristino di Windows.

### 1.5 Secure Boot

TushiOS v0.1-alpha **non è firmata per Secure Boot**: per avviare la
chiavetta live e installare va disattivato nelle impostazioni UEFI
(sospendendo prima BitLocker, vedi 1.2). Dopo l'installazione puoi
lasciarlo disattivato — è la configurazione supportata — oppure
riattivarlo firmando GRUB e kernel con chiavi tue: procedura da
utente avanzato, spiegata con i rischi in
[SECURE-BOOT.md](SECURE-BOOT.md). Se su Windows giochi a titoli con
anti-cheat che richiedono Secure Boot attivo, leggi quella guida
prima di decidere.

### 1.6 Avvia la live nella stessa modalità di Windows

Windows moderni si avviano in modalità **UEFI** (controlla in
*Informazioni di sistema* → "Modalità BIOS": UEFI o Legacy). Avvia la
chiavetta di TushiOS **nella stessa modalità**: se Windows è UEFI e
avvii la live in modalità Legacy/CSM, l'installer non vedrà
correttamente l'avvio di Windows e il menu finale potrebbe non
offrirlo. Nel menu di avvio del PC (di solito `F12`, `F8` o `Esc`
all'accensione) scegli la voce della chiavetta con il prefisso
"UEFI:" se Windows è UEFI.

## 2. Installazione a fianco di Windows

1. Avvia la live, prova che Wi-Fi, audio e schermo funzionino, poi fai
   doppio clic su **«Installa TushiOS»**.
2. Segui lingua e tastiera fino alla schermata del disco. **Nessuna
   scelta è preselezionata, di proposito**: devi scegliere tu.
   - **«Installa a fianco»** (installazione nello spazio libero): è la
     scelta per il dual boot. Usa lo spazio "non allocato" preparato
     al punto 1.4 e lascia Windows dov'è.
   - **«Cancella disco»**: elimina **tutto**, Windows compreso. Non è
     il dual boot.
   - **Partizionamento manuale**: solo se sai cosa stai facendo
     (vedi sotto).
3. Lascia il filesystem **Btrfs** (abilita snapshot e rollback) e lo
   swap su "nessuno" (TushiOS usa zram). **Non attivare la cifratura
   LUKS in dual boot in questa alpha**: è sperimentale e fuori
   dall'ambito testato per il dual boot; tra l'altro GRUB chiederebbe
   la passphrase prima ancora del menu, anche solo per avviare
   Windows.
4. **Controlla la schermata di riepilogo riga per riga** prima di
   confermare. Deve risultare che:
   - la partizione di Windows (NTFS, la più grande) **non** viene
     formattata né ridimensionata;
   - la partizione EFI esistente **non** viene formattata: TushiOS ci
     aggiunge i propri file di avvio accanto a quelli di Windows
     (cartella `EFI/TushiOS` accanto a `EFI/Microsoft`), senza
     sostituirli;
   - le partizioni MSR e Recovery non vengono toccate;
   - le nuove partizioni nascono solo nello spazio libero.
   Se il riepilogo dice qualcosa di diverso — in particolare se la
   partizione EFI risulta da formattare — **annulla e non
   proseguire**: è il segnale che qualcosa non torna (modalità di
   avvio sbagliata, disco diverso da quello atteso…).
5. Completa utente e password, conferma e attendi senza spegnere il
   PC (collegalo alla corrente se è un portatile).
6. Al termine riavvia e togli la chiavetta quando richiesto.

**Partizionamento manuale** (solo utenti esperti): crea la root
Btrfs nello spazio libero con mount point `/`, e assegna la
partizione EFI **esistente** di Windows come mount point `/boot/efi`
**senza formattarla**, con i flag `boot`/`esp`. Non assegnare mount
point alle partizioni Windows/MSR/Recovery e non formattarle.

## 3. Scegliere il sistema all'avvio

All'accensione compare il menu **GRUB** per circa 5 secondi:
**TushiOS** è la prima voce (parte da sola se non tocchi nulla),
**Windows Boot Manager** è la voce per Windows, rilevata
automaticamente in fase di installazione. Frecce per scegliere,
Invio per avviare.

Se il PC parte dritto in Windows senza menu, di solito un
aggiornamento di Windows ha riscritto l'ordine di avvio UEFI. Non si
è perso nulla: entra nelle impostazioni UEFI del PC e rimetti
**TushiOS** (o la voce GRUB) prima di Windows Boot Manager nell'ordine
di boot. Lo stesso vale al contrario se vuoi Windows come predefinito:
metti Windows Boot Manager per primo e userai il menu UEFI quando
vuoi TushiOS.

Se nel menu GRUB manca la voce Windows: verifica di aver avviato la
live nella stessa modalità di Windows (1.6) e che l'Avvio rapido sia
disattivato (1.3); in caso di installazione BIOS/Legacy con BitLocker
la voce può mancare del tutto (GRUB non può leggere una partizione
cifrata per riconoscere Windows: in UEFI invece Windows si avvia
comunque dal suo bootloader sulla partizione EFI). Nel dubbio, Windows
resta avviabile dal menu di boot UEFI del PC.

## 4. L'orologio di Windows segna l'ora sbagliata

È il classico effetto collaterale del dual boot, non un guasto:
TushiOS (come quasi tutto Linux) tiene l'orologio hardware del PC in
**UTC**, Windows si aspetta l'**ora locale**. Risultato: dopo aver
usato TushiOS, Windows mostra l'ora spostata di 1–2 ore finché non si
risincronizza da internet.

La correzione giusta è dire a **Windows** di usare UTC, una volta
sola:

1. In Windows, apri **Terminale** (o Prompt dei comandi) **come
   amministratore**: clic destro sul menu Start → *Terminale
   (Admin)*.
2. Incolla questo comando e premi Invio:

   ```
   reg add "HKLM\SYSTEM\CurrentControlSet\Control\TimeZoneInformation" /v RealTimeIsUniversal /t REG_DWORD /d 1 /f
   ```

3. Riavvia Windows, controlla che l'ora sia giusta (se serve:
   *Impostazioni → Data/ora e lingua → Sincronizza ora*), poi riavvia
   ancora una volta per conferma.

Da quel momento i due sistemi concordano e l'ora resta giusta da
entrambe le parti, cambi di ora legale inclusi. (L'alternativa —
mettere Linux in ora locale — è sconsigliata: crea problemi a ogni
cambio di ora legale.)

## 5. Accedere ai file dell'altro sistema

- **Da TushiOS ai file di Windows:** apri il gestore file **Dolphin**,
  nella colonna di sinistra trovi la partizione di Windows: un clic e
  si apre (può chiedere la tua password). Puoi leggere e scrivere,
  a patto che l'Avvio rapido sia disattivato e Windows sia stato
  arrestato del tutto (1.3); se la partizione si apre in sola lettura
  o dà errore, è quasi sempre quello. Se Windows è cifrato con
  BitLocker, la partizione non si aprirà: è la cifratura che fa il
  suo lavoro.
  Attenzione a cosa tocchi: copia pure documenti, foto e musica, ma
  non modificare le cartelle di sistema di Windows (`Windows`,
  `Program Files`) da TushiOS.
- **Da Windows ai file di TushiOS:** non si può, di serie. Windows non
  legge il filesystem **Btrfs** di TushiOS, e installare driver di
  terze parti per forzarlo è rischioso (possono corrompere il
  filesystem e gli snapshot): lo sconsigliamo.
- **Per condividere file tra i due:** usa una partizione o un disco
  esterno **exFAT/NTFS** come "zona franca" (entrambi i sistemi lo
  leggono e scrivono), oppure il cloud. È il metodo noioso e
  affidabile.

## 6. Disinstallare TushiOS e tornare a Windows soltanto

L'ordine dei passaggi conta: prima fai in modo che il PC parta da
Windows senza GRUB, **poi** cancelli le partizioni di TushiOS.
Invertendo l'ordine rischi di restare con un menu GRUB che punta a un
sistema cancellato.

1. Avvia **Windows** e verifica che funzioni. Riattiva BitLocker se
   l'avevi sospeso solo per l'installazione e ora vuoi tenerlo.
2. Nelle impostazioni UEFI del PC, metti **Windows Boot Manager** al
   primo posto nell'ordine di avvio. Riavvia e verifica che il PC
   parta dritto in Windows, senza menu GRUB.
3. In Windows, apri **Gestione disco**: le partizioni di TushiOS
   compaiono senza lettera e senza nome riconoscibile (filesystem
   "sconosciuto"). Elimina **solo quelle** — non la EFI, non la MSR,
   non la Recovery — poi clic destro su `C:` → **Estendi volume** per
   recuperare lo spazio.
4. (Facoltativo, pulizia) Restano la voce "TushiOS" nel menu UEFI e
   la cartella `EFI/TushiOS` sulla partizione EFI: sono innocue se
   Windows è primo nell'ordine di boot. Rimozione avanzata: da
   Terminale amministratore, `bcdedit /enum firmware` elenca le voci
   di avvio e `bcdedit /delete {identificativo}` rimuove quella di
   TushiOS; per la cartella, `mountvol S: /s` monta la partizione EFI
   come `S:` e da lì si elimina `S:\EFI\TushiOS` (attenzione a non
   toccare `EFI\Microsoft` e `EFI\Boot`). Se non sei sicuro,
   lascia stare: non danno fastidio.
5. Se avevi disattivato Secure Boot solo per TushiOS, puoi
   riattivarlo nelle impostazioni UEFI (con BitLocker attivo, tieni
   la chiave di ripristino a portata di mano: potrebbe chiederla).
6. Se avevi impostato `RealTimeIsUniversal` (sezione 4) puoi lasciarlo:
   Windows continuerà a tenere l'ora giusta. Per rimuoverlo:
   `reg delete "HKLM\SYSTEM\CurrentControlSet\Control\TimeZoneInformation" /v RealTimeIsUniversal /f`
   da Terminale amministratore.

Installazione in modalità Legacy/BIOS (vecchi PC): il ripristino
dell'avvio Windows si fa dall'ambiente di recupero di Windows con
`bootrec /fixmbr` e `bootrec /fixboot`. Se non l'hai mai fatto, fatti
aiutare: è l'unico passaggio di questa guida senza rete di sicurezza.

## 7. Limiti onesti di questa alpha

- **Dual boot mai testato** su hardware fisico né in VM con Windows
  vero (vedi avviso in testa). La configurazione è quella standard —
  installer nello spazio libero, GRUB che rileva Windows con
  `os-prober`, partizione EFI condivisa — ma "configurato" non è
  "provato".
- **LUKS + dual boot fuori ambito** per la v0.1-alpha: la cifratura è
  sperimentale già da sola; in dual boot non attivarla (sezione 2).
- **Secure Boot non supportato di serie**: va disattivato per
  installare; riattivarlo con chiavi proprie è possibile ma avanzato
  e non testato ([SECURE-BOOT.md](SECURE-BOOT.md)).
- **BitLocker** può chiedere la chiave di ripristino a ogni cambio di
  avvio/firmware: tienila sempre a portata di mano e sospendi la
  protezione prima di modifiche all'avvio.
- Gli **aggiornamenti importanti di Windows** possono riscrivere
  l'ordine di boot UEFI e riattivare l'Avvio rapido: se qualcosa
  "smette di funzionare" dopo un aggiornamento Windows, ricontrolla
  quelle due cose prima di tutto.
- Da Windows **non** si leggono i file di TushiOS (Btrfs); da TushiOS
  non si leggono i file di un Windows cifrato con BitLocker.

Vedi anche: [QUICKSTART.md](QUICKSTART.md) per l'installazione in
generale, [FAQ.md](FAQ.md) per le domande frequenti,
[SECURE-BOOT.md](SECURE-BOOT.md) per Secure Boot e BitLocker.
