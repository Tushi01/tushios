# Backup dei tuoi file su TushiOS

Guida semplice, senza terminale, per chi arriva da Windows.
La cosa più importante sta in una riga:

> **Lo snapshot non è un backup.** Lo snapshot protegge il *sistema*
> dagli aggiornamenti andati male. I tuoi *file* li protegge solo una
> copia su un altro disco.

TushiOS v0.1-alpha è in sviluppo: nella ISO attuale (ISO5) **non c'è
ancora un programma grafico di backup incluso**. Lo strumento scelto,
**kup** (backup KDE su disco esterno), è già stato aggiunto alla lista
pacchetti e arriverà con la **prossima ISO (ISO6)**: finché non è
provato in VM, questa pagina non ne descrive i passi a schermo. Per
ora la copia dei file si fa a mano con Dolphin, come spiegato sotto:
è semplice e funziona già oggi.

## 1. Snapshot e backup: due protezioni diverse

Quando installi TushiOS con il partizionamento consigliato (Btrfs),
il disco viene diviso in zone separate: il sistema, la tua cartella
Home (documenti, foto, scaricati) e gli snapshot.

| | Snapshot di sistema | Backup dei file |
|---|---|---|
| Cosa salva | Il sistema operativo e i programmi, com'erano a un certo momento | I tuoi documenti, foto e file personali |
| Dove sta | **Sullo stesso disco** del PC | Su un **altro disco** (esterno USB, o un servizio online) |
| A cosa serve | Tornare indietro se un aggiornamento rompe qualcosa | Ritrovare i file se il disco si rompe, il PC viene rubato o un virus cifra tutto |
| È automatico? | Sì: TushiOS ne crea uno prima e dopo ogni aggiornamento | No: dipende da te (vedi sotto) |

### Cosa lo snapshot NON può fare

- **Disco rotto o PC rubato/perso:** snapshot e sistema stanno sullo
  stesso disco, se ne vanno insieme.
- **Virus/ransomware che cifra i file:** può colpire anche gli
  snapshot, perché sono sullo stesso disco e sempre collegati.
- **Documento cancellato per sbaglio:** la tua Home è *fuori* dagli
  snapshot di sistema (di proposito: così il rollback di un
  aggiornamento non tocca mai i tuoi documenti). Ma significa anche
  che un file cancellato dalla Home **non** si ritrova nello snapshot.
- **Installazione su ext4 invece di Btrfs:** gli snapshot non esistono
  proprio. È il motivo per cui Btrfs è la scelta consigliata.

Lo snapshot è come il "Punto di ripristino" di Windows, ma più
affidabile. Come su Windows, però, non sostituisce una copia dei file.

## 2. La regola 3-2-1, in parole semplici

I professionisti usano una regola facile da ricordare:

- **3 copie** dei file importanti (l'originale sul PC conta come una);
- su **2 dischi o supporti diversi** (per esempio il PC e un disco
  esterno USB);
- **1 copia fuori casa** (un disco lasciato da un parente, o un
  servizio online), così incendio o furto non portano via tutto.

Non serve partire perfetti: già **una copia su un disco esterno USB**
è enormemente meglio di niente. Aggiungi la copia fuori casa quando
puoi, per i file davvero insostituibili (foto di famiglia, documenti).

Due abitudini che contano quanto la copia:

1. **Scollega il disco esterno** quando hai finito. Un disco sempre
   collegato può essere cifrato dallo stesso ransomware che colpisce
   il PC; un disco nel cassetto no.
2. **Non tenere l'unica copia sulla stessa chiavetta** che usi per
   tutto: le chiavette si perdono e si rompono facilmente.

## 3. Fare la copia dei file (oggi, con Dolphin)

Ti serve un disco esterno USB (o una chiavetta capiente) con spazio
sufficiente per i tuoi file. Poi:

1. Collega il disco esterno: comparirà in **Dolphin** (il programma
   per i file, come Esplora file di Windows) nella colonna a sinistra.
2. Crea sul disco esterno una cartella con la data, per esempio
   `Backup TushiOS 2026-12-20`. Tenere le copie datate, invece di
   sovrascrivere sempre la stessa, ti salva se scopri tardi che un
   file era già rovinato.
3. Apri la tua **Home** e copia nel disco esterno le cartelle che
   contano: di solito **Documenti, Immagini, Musica, Video, Scaricati
   e Scrivania**. Seleziona, copia, incolla: come su Windows.
4. Aspetta che la copia finisca davvero (Dolphin mostra l'avanzamento),
   poi **apri due o tre file a caso dal disco esterno** per verificare
   che si leggano.
5. Espelli il disco con l'icona di espulsione in Dolphin o nella barra
   delle applicazioni, aspetta il via libera, poi scollegalo e
   mettilo via.

Quanto spesso? Dipende da quanto lavori sul PC: una volta alla
settimana è un buon ritmo per la maggior parte delle persone, e
sempre **prima** di un'operazione importante (installazione, cambio
disco, aggiornamento dopo mesi di pausa: vedi sezione 5).

> Nota onesta: questa copia manuale è semplice ma dipende dalla tua
> memoria. Uno strumento che ti ricorda di collegare il disco e copia
> da solo è esattamente ciò che manca in questa alpha: vedi la
> proposta in fondo alla pagina.

## 4. Ritrovare un singolo file

### Dal backup su disco esterno

Collega il disco, apri la cartella del backup in Dolphin, trova il
file e copialo di nuovo nella Home. Fine: la copia è fatta di file
normali, leggibili anche da un altro computer.

### Dallo snapshot di sistema (solo file di sistema)

Se hai rovinato o cancellato un file **del sistema** (una
configurazione, un programma), puoi recuperarlo da uno snapshot
senza tornare indietro con tutto il sistema:

1. Apri **Btrfs Assistant** dal menu Start (chiederà la tua password:
   è normale, gli snapshot sono protetti).
2. Nella sezione degli snapshot scegli quello con la data che ti
   interessa (per esempio quello precedente a un aggiornamento).
3. Sfoglia o cerca il file dentro lo snapshot e ripristinalo, oppure
   copialo in una cartella tua per confrontarlo prima di sostituirlo.

Ricorda il limite della sezione 1: dentro lo snapshot c'è il sistema,
**non** la tua Home. Un documento cancellato si recupera solo dal
backup su disco esterno.

Se invece è l'intero sistema a non funzionare dopo un aggiornamento,
la strada è il rollback dal menu di avvio: è spiegato in
[`QUICKSTART.md`](QUICKSTART.md) e [`FAQ.md`](FAQ.md).

## 5. Prima di un aggiornamento importante

Gli aggiornamenti normali sono già protetti: TushiOS crea uno
snapshot automatico prima di aggiornare, e i tuoi documenti non
vengono toccati.

Fai comunque prima una copia dei file su disco esterno (sezione 3)
quando:

- non aggiorni da **mesi** (gli aggiornamenti molto arretrati sono
  quelli più rischiosi);
- stai per installare, reinstallare o cambiare disco;
- hai appena finito un lavoro importante che non puoi rifare.

## 6. Disco esterno e privacy (cifratura)

La copia fatta con Dolphin è fatta di file normali: chiunque prenda
in mano il disco esterno può leggerli. Se il disco resta in casa, in
un posto sicuro, per molti va bene così. Se lo porti in giro o ci
sono documenti sensibili, andrebbe cifrato con una password.

Limite onesto di questa alpha: TushiOS non include ancora uno
strumento grafico semplice per cifrare un disco esterno, e la
procedura da terminale non è adatta a chi arriva da Windows. Finché
non ci sarà, le scelte pratiche sono:

- tenere il disco di backup in un luogo sicuro in casa e non portarlo
  in giro;
- per pochi file molto sensibili, metterli in un archivio protetto da
  password con **Ark** (già incluso: tasto destro sui file →
  comprimi, scegliendo il formato 7z e una password) e copiare
  l'archivio nel backup. La password va ricordata o annotata altrove:
  se la perdi, i file sono irrecuperabili, come con la cifratura del
  disco di installazione.

## 7. Verificare che il backup funzioni davvero

Un backup mai provato è una speranza, non un backup. Una volta al
mese, quando colleghi il disco per la copia:

1. apri qualche file a caso **dal disco esterno** (foto, documento);
2. copia un file di prova dal backup alla Scrivania e aprilo;
3. controlla la data dell'ultima cartella di backup: se è vecchia di
   mesi, il ritmo va aggiustato.

Se il disco esterno fa rumori strani, si scollega da solo o Dolphin
segnala errori di copia, sostituiscilo: anche i dischi di backup si
rompono, ed è un altro motivo per la regola 3-2-1.

## Limiti onesti di questa alpha

- **Nessun programma grafico di backup nella ISO5**: la copia dei
  file è manuale (sezione 3). kup arriva con la prossima ISO (ISO6),
  da provare in VM prima di descriverne l'uso qui. Lo snapshot
  automatico copre solo il sistema.
- Gli snapshot esistono solo con installazione **Btrfs**; con ext4
  non c'è né snapshot né rollback.
- Nessuna cifratura semplice del disco esterno da interfaccia
  grafica (sezione 6).
- Nessuna copia online integrata: un servizio cloud resta una tua
  scelta separata, da affiancare al disco esterno, non da sostituire
  alla cieca.

---

## Appendice per chi sviluppa TushiOS — proposta strumento di backup

*(Sezione interna: `kup` è stato **approvato e aggiunto a
`iso/packages.x86_64`** per la prossima ISO (ISO6); in ISO5 non c'è
ancora. Prefetch (kup/libgit2/llhttp) e prova in VM restano da fare
al rebuild: questa pagina utente va aggiornata con i passi GUI reali
solo dopo quella verifica.)*

### Cosa c'è oggi in ISO (verificato 2026-12-20)

- `snapper` + `snap-pac` + `grub-btrfs` + `btrfs-assistant`: solo
  snapshot/rollback del sistema (config snapper `root`, `@home`
  esclusa). Nessun backup dei file utente.
- `rsync`: presente, ma nella sezione live/installer e senza
  interfaccia grafica; da solo non è usabile dall'utente target.
- `ark` + `7zip`: archivi manuali (usati sopra come ripiego per i
  file sensibili).
- Assenti in ISO5: `kup` (in arrivo in ISO6, vedi sopra), `borg`,
  `deja-dup`, `pika-backup`, `vorta`,
  `timeshift`. Nessuna configurazione di backup in `/etc/skel`, la
  welcome parla solo di snapshot. QUICKSTART/FAQ dicono già
  "snapshot ≠ backup" ma senza una procedura di backup file: questa
  pagina colma il vuoto documentale.

### Proposta: `kup` (KDE)

Verificato nel DB `extra` locale (`.build-env`): **kup 6.8.4-1**,
allineato a Plasma 6.8 in ISO, **2,8 MB installati / 0,6 MB
compressi**. Dipendenze: solo librerie KF6/Qt6 (`kcmutils`,
`kirigami`, `solid`, `kio`, …) in gran parte già in ISO via Plasma e
Discover; l'optdepend `rsync` per i backup sincronizzati è **già in
ISO**. Incremento atteso: pochi MB, da confermare con prefetch prima
del rebuild (come gli altri pacchetti aggiunti di recente).

Perché kup per l'utente ex-Windows:

- **Nativo KDE**: si configura da Impostazioni di sistema come modulo
  "Backup", con icona nella barra e notifiche in italiano (traduzioni
  KDE, `ki18n`). Zero terminale, coerente col resto del desktop.
- **Pensato per il disco esterno USB**: può ricordare all'utente di
  fare il backup quando collega il disco configurato — esattamente
  l'abitudine che la copia manuale di sezione 3 non garantisce.
- **Modalità sincronizzata (rsync)**: la destinazione contiene file
  normali, leggibili da qualsiasi computer, anche Windows. Il
  ripristino è una copia con Dolphin: niente formato proprietario da
  cui dipendere in emergenza, che per un'alpha è un vantaggio di
  fiducia. (La modalità versionata richiede `bup`, non proposta in
  prima battuta: più peso e complessità.)
- **Peso minimo** rispetto alle alternative (sotto), importante per
  l'obiettivo PC con 4 GB e ISO leggera.

Limiti da dichiarare all'utente quando verrà incluso: la modalità
rsync **non cifra** e non conserva versioni storiche dei file (una
cancellazione sincronizzata si propaga alla copia). Mitigazioni:
consigliare copie datate o la modalità versionata in futuro, disco
scollegato a riposo, e valutare in seguito uno strumento grafico di
cifratura del disco esterno (oggi assente, sezione 6).

Alternative valutate e scartate per ora (stesso DB `extra`):

| Strumento | Versione | Peso installato | Perché no (per ora) |
|---|---|---|---|
| `deja-dup` | 50.2-1 | 4,8 MB + `restic`/`duplicity` | GNOME/GTK4+libadwaita: look e impostazioni (dconf) estranei a KDE; ottimo su cifratura/cloud, ma stack doppio |
| `pika-backup` | 0.8.4-2 | 20,6 MB + `borg` | GTK4/libadwaita e il più pesante; dedup+cifratura eccellenti, da riconsiderare se la cifratura diventa priorità |
| `vorta` + `borg` | 0.12.2-1 | 4,1 + 7,6 MB | Qt ma non KDE, interfaccia da utente tecnico (profili, repository): troppo per il target ex-Windows |
| `timeshift` | 26.11.3-1 | — | Duplica snapper/Btrfs Assistant sul sistema, non risolve il backup file |

### Integrazione (approvata, in corso per ISO6)

1. ✅ `kup` aggiunto a `iso/packages.x86_64` (sezione app KDE);
   resta il prefetch host-side (kup, libgit2, llhttp) prima del
   rebuild ISO6. **Non** aggiunto `bup` in prima battuta.
2. Welcome: scheda o riga "Proteggi i tuoi file" che apre il modulo
   Backup delle Impostazioni e rimanda a questa guida; messaggio
   chiave: "lo snapshot protegge il sistema, il backup protegge i
   tuoi file".
3. Nessun piano preconfigurato in skel finché non è provato in VM:
   la destinazione dipende dal disco dell'utente. Verificare in VM:
   modulo in italiano, rilevamento disco USB, prima copia, ripristino
   di un file, comportamento a disco assente.
4. Discover non può installarlo (gestisce solo Flatpak/fwupd, per
   scelta anti-aggiornamenti parziali): o è in ISO, o per l'utente
   non esiste. Da qui la proposta di includerlo.
5. Aggiornare questa pagina: sezione 3 con i passi GUI reali di kup
   (etichette verificate in VM, non inventate) e rimuovere i limiti
   alpha superati.
