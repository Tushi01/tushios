# tushios-updater

Aggiornamenti guidati per **TushiOS** (Arch Linux rolling per chi arriva da
Windows): controllo periodico con notifica, aggiornamento completo con
snapshot Btrfs prima/dopo, rollback guidato. **Mai aggiornamenti parziali,
mai aggiornamenti forzati.**

## Contenuto del pacchetto

| File nel repo | Installato come | Scopo |
|---|---|---|
| `files/tushios-update` | `/usr/bin/tushios-update` | Script principale (bash) |
| `files/tushios-update-check.service` / `.timer` | `/usr/lib/systemd/user/…` | Controllo periodico (solo notifica) |
| `files/90-tushios-updater.preset` | `/usr/lib/systemd/user-preset/…` | Timer attivo di serie per ogni utente |
| `files/tushios-update.desktop` | `/usr/share/applications/…` | Voce di menu «Aggiorna TushiOS» |
| `files/org.tushios.update.policy` | `/usr/share/polkit-1/actions/…` | Policy polkit per `pkexec` |
| `files/tushios-updater.tmpfiles` | `/usr/lib/tmpfiles.d/tushios-updater.conf` | Crea `/var/log/tushios-update.log` |
| `PKGBUILD`, `tushios-updater.install` | — | Pacchettizzazione e scriptlet |

Dipendenze: `bash`, `pacman`, `pacman-contrib` (`checkupdates`, usato dal
controllo periodico), `libnotify`, `polkit`, `systemd`, `util-linux`
(`flock`, `findmnt`, `runuser`).
Opzionali: `snapper` (snapshot/rollback), `grub-btrfs` (snapshot nel menu
GRUB), `btrfs-assistant` (rollback grafico consigliato), `flatpak`
(aggiornamento app Flatpak: senza, viene saltato con avviso), `konsole`
(terminale da cui la welcome avvia l'aggiornamento).

Documento di sistema (flusso utente, matrice errori, piano di test in VM
con pacchetto dummy e rollback da GRUB): `docs/UPDATE-ROLLBACK.md` nel
repo TushiOS.

Costruzione (pacchetto locale del monorepo, sorgenti in `./files/` —
mai `./src/`, che è la `$srcdir` di makepkg e verrebbe svuotata):

```bash
cd packages/tushios-updater
makepkg -f --nodeps   # --nodeps: solo file/script, niente da compilare;
                      # il .pkg.tar.zst va poi nel repo locale [tushios]
                      # (in pratica: scripts/repo.sh dalla root del repo)
```

## Flusso

### Controllo — `tushios-update --check`

Non applica nulla e **non sincronizza il database di sistema** (un
`pacman -Sy` da solo creerebbe il rischio di aggiornamento parziale, vietato
su Arch). Usa `checkupdates` (database temporaneo, da `pacman-contrib`) se
presente; altrimenti ripiega su `pacman -Qu` avvisando che l'elenco si basa
sull'ultima sincronizzazione. Aggiunge `flatpak remote-ls --updates`.
Con `--notify` invia una notifica desktop se ci sono aggiornamenti: è così
che lo chiama il timer systemd. La stessa notifica (stesso elenco) non
viene ripetuta entro 24 ore (stato in
`~/.local/state/tushios-update/last-notify`).

**Un controllo fallito non è "sistema aggiornato"**: se `checkupdates`
fallisce (rete giù, mirror irraggiungibile) e il ripiego `pacman -Qu` non
mostra nulla, `--check` esce con codice **7** e lo dice chiaramente.
Prima dichiarava "Sistema aggiornato" (rc 0) e il timer non notificava
mai: l'utente restava indietro senza saperlo. Stessa cosa se fallisce il
solo controllo Flatpak e non c'è altro da aggiornare.

Il timer è un'unità **utente** (`systemd --user`), non di sistema: gira nella
sessione grafica (la notifica arriva davvero), senza privilegi, primo
controllo 15 minuti dopo l'accesso (`OnStartupSec`: è un timer utente,
l'orologio parte dal login, non dal boot) e poi circa ogni 12 ore. Avvia
solo il controllo: l'installazione resta sempre una scelta dell'utente.

```bash
systemctl --user status tushios-update-check.timer   # è attivo?
systemctl --user disable --now tushios-update-check.timer   # disattivarlo
```

Lo scriptlet di installazione lo attiva per tutti gli utenti
(`systemctl --global enable`, funziona anche in chroot/ISO) e il preset lo
dichiara attivo di serie.

### Aggiornamento — `tushios-update --apply`

Dal menu: **«Aggiorna TushiOS»** apre un terminale (`Terminal=true`) con
`/usr/bin/tushios-update --apply --pause`; lo script si eleva da solo con
`pkexec` (policy `org.tushios.update`) inoltrando `--pause`. Prima il
launcher aveva `pkexec` come processo esterno: se l'utente annullava o
sbagliava la password, la finestra si chiudeva subito senza spiegazione,
perché la pausa viveva nel processo elevato mai partito. Ora `--pause`
gira nel processo utente e anche l'esito «password annullata» resta
leggibile. Prima del dialogo password lo script spiega in italiano cosa
succederà (password, avanzamento, non chiudere/non spegnere). Soluzione
scelta perché
è la più semplice e trasparente: l'utente vede l'avanzamento, può
rispondere alle domande di pacman (conflitti, sostituzioni) e la password
la chiede il dialogo grafico di polkit. Niente `kdialog` a nascondere
l'output: su Arch le domande di pacman vanno lette. `--pause` tiene la
finestra aperta a fine lavoro ("Premi Invio per chiudere"): senza, il
terminale si chiudeva subito e l'esito spariva prima di essere letto.
Azione secondaria del launcher: «Controlla solo gli aggiornamenti»
(`--check --pause`, senza privilegi).

Senza argomenti `tushios-update` equivale a `--check` (controllo
informativo, nessun privilegio): è quello che si aspetta chi digita
l'alias `aggiorna` da `/etc/skel`.

Passi di `--apply`:

1. Se non è root, si rilancia con `pkexec` (policy `org.tushios.update`,
   `auth_admin_keep` in sessione attiva, mai `yes`).
2. Prende un **lock unico** (`flock` su `/run/lock/tushios-update.lock`,
   pre-creato 0666 da tmpfiles): lo stesso file per check da utente e
   apply da root, così controllo e aggiornamento non si sovrappongono
   mai. Senza lock l'apply non parte; il check ripiega sul runtime dir.
3. **Controlli preliminari, prima di toccare qualsiasi cosa**:
   - se `/var/lib/pacman/db.lck` esiste (Discover/PackageKit o un altro
     pacman in corso) si ferma con codice 3 e messaggio chiaro, invece
     di creare uno snapshot inutile e far fallire pacman;
   - spazio libero su `/` sotto ~1 GiB: **annulla** (morire a metà
     transazione è lo scenario peggiore); tra 1 e 3 GiB avvisa;
   - controllo preliminare con `checkupdates` (database temporaneo):
     repository irraggiungibili → annulla con codice 7 prima dello
     snapshot; nessun aggiornamento (sistema e Flatpak) → esce pulito
     senza snapshot inutile. `--force` salta solo questo controllo.
4. **Snapshot pre** con snapper, se la radice è Btrfs e snapper è
   configurato. Se snapper è configurato ma la creazione fallisce,
   l'aggiornamento viene **annullato** e l'errore di snapper viene
   mostrato: senza rete di sicurezza non si parte. Se invece non c'è
   Btrfs/snapper, avvisa e prosegue (chi ha scelto ext4 non deve restare
   bloccato). Se è installato `snap-pac` (hook pacman, presente nella
   ISO), gli snapshot li crea lui e lo script non li duplica — ma prima
   lo script verifica Btrfs + config e che `snapper list` risponda:
   prima l'hook veniva rilevato per primo e lo script dichiarava
   "snapshot gestiti dall'hook" anche su ext4 o senza config, dove
   l'hook non crea nulla (falsa sicurezza).
5. **`pacman -Syu` completo** — mai `-Sy` da solo, mai aggiornamenti
   parziali. Senza `--noconfirm` di default: le domande restano a video nel
   terminale. (`--yes` lo aggiunge, solo per esperti.)
6. **`flatpak update -y`** (installazione di sistema) **e**
   `flatpak update --user -y` eseguito come utente che ha lanciato
   l'aggiornamento (`PKEXEC_UID`/`SUDO_UID`, privilegi abbassati con
   `runuser` e la sua `HOME`): da root le app installate per il singolo
   utente (es. da Discover senza password) non si vedono e resterebbero
   indietro in silenzio. Anche il controllo preliminare (passo 3) guarda
   entrambe le installazioni, così «già aggiornato» non viene dichiarato
   con app utente indietro. Se una delle due fallisce, esito parziale
   chiaro e codice 1 (con eventuale avviso di riavvio comunque mostrato).
7. **Snapshot post** collegato al pre (`--pre-number`), anche in caso di
   fallimento o interruzione (Ctrl-C/SIGTERM, trap dedicato) di pacman,
   con esito nella descrizione (`riuscito|fallito|interrotto`). Se
   `grub-btrfsd` non è attivo avvisa che le voci snapshot nel menu GRUB
   potrebbero non essere aggiornate.
8. Rileva se **kernel (`linux`/`linux-lts`), `systemd` o KDE/Plasma**
   (`plasma-desktop`, `plasma-workspace`, `kwin`, `sddm`) sono cambiati,
   o se i moduli del kernel in esecuzione non esistono più: in quel caso
   avviso di **riavvio consigliato** a video e con notifica desktop. Se
   fallisce solo Flatpak, esito parziale detto chiaro (notifica compresa)
   e codice 1.

Registro riassuntivo in `/var/log/tushios-update.log` (scritto solo da root;
il controllo da utente scrive a video/nel journal). A inizio `--apply`,
se supera 1 MiB viene ruotato in `/var/log/tushios-update.log.1` (una
sola generazione: `logrotate` non è nella ISO e il log non deve crescere
per sempre). Il dettaglio dei pacchetti resta in `/var/log/pacman.log`:
pacman parla direttamente col terminale, senza pipe che ne rompano
domande e colori.

Dettagli UX per chi non usa il terminale (0.1.3):

- Prima di `pacman -Syu` lo script avvisa: tempi, non chiudere la
  finestra, non spegnere, e come leggere le domande in inglese di pacman
  (`Proceed with installation? [Y/n]` → Invio; conflitti/sostituzioni →
  di solito Invio, in dubbio lasciare aperto e chiedere aiuto).
- **Chiusura finestra a metà aggiornamento** (SIGHUP, oltre a Ctrl-C e
  SIGTERM): trap dedicato, snapshot post con esito `interrotto`,
  notifica critica con le due strade (riprovare o rollback).
- **File `.pacnew`** creati dall'aggiornamento: elencati (max 10) e
  spiegati in parole semplici («il computer funziona, le tue
  impostazioni sono rimaste, non devi fare nulla subito»).
- Esito finale in parole semplici: copia di sicurezza salvata e dove si
  torna indietro (menu GRUB), riavvio consigliato oppure «non serve
  riavviare»; se `pacman` fallisce, «non riavviare subito: prima
  riprova o usa lo snapshot».

### Simulazione — `--dry-run`

`tushios-update --dry-run` (o `--apply --dry-run`, `--check --dry-run`)
mostra il piano senza modificare nulla, senza privilegi e senza lock.
Su una macchina senza pacman (es. Ubuntu) `--check`/`--apply` si fermano con
un messaggio chiaro e codice 4, mentre `--dry-run` mostra comunque il flusso
segnalando gli strumenti mancanti.

### Codici di uscita

| Codice | Significato |
|---|---|
| 0 | ok / nessun aggiornamento (`--check`) |
| 1 | errore generico, aggiornamento fallito o parziale (es. Flatpak) |
| 2 | uso errato |
| 3 | un'altra istanza è già in esecuzione |
| 4 | ambiente non supportato / pacman assente |
| 5 | aggiornamenti disponibili (solo `--check`) |
| 6 | privilegi insufficienti e `pkexec` non disponibile |
| 7 | controllo non riuscito (rete/mirror): NON significa «aggiornato» |
| 130/143 | interrotto da Ctrl-C / SIGTERM durante l'aggiornamento |

Il servizio systemd dichiara `SuccessExitStatus=3 5 7`: «aggiornamenti
disponibili», «già in corso» e «controllo non riuscito» non sono errori
del servizio (restano nel journal).

## Sicurezza

- **Niente aggiornamenti parziali**: è la regola che tiene in piedi Arch.
  Il controllo non sincronizza mai il database di sistema; l'aggiornamento
  è sempre un unico `pacman -Syu`.
- **Niente aggiornamenti forzati**: il timer notifica soltanto.
- **Privilegi minimi**: controllo e timer girano da utente; solo `--apply`
  eleva, tramite polkit con password di amministratore.
- **Snapshot prima di toccare il sistema**, con annullamento se la rete di
  sicurezza attesa non si crea.
- **Lock anti-concorrenza** e messaggi in italiano pensati per neofiti.
- Lo script non aggiorna pacchetti AUR e non usa helper AUR: su TushiOS le
  app extra arrivano da Flatpak/Flathub e dal repo firmato `[tushios]`.
- Interventi manuali rari di Arch (news su archlinux.org) restano possibili:
  se pacman si ferma con un errore, lo script lo mostra, indica lo snapshot
  e rimanda a `--rollback-info` invece di forzare.

## Rollback

`tushios-update --rollback-info` stampa le istruzioni complete. In breve:

1. **Da GRUB** (funziona anche se il desktop non parte): riavvia, apri il
   sottomenu degli snapshot creato da `grub-btrfs`, scegli lo snapshot di
   prima dell'aggiornamento andato male e verifica il sistema (parte in
   sola lettura).
2. **Grafica (consigliata)**: apri **Btrfs Assistant** (installato nella
   ISO), scheda Snapper/Ripristina, scegli lo snapshot e conferma; poi
   riavvia. Gestisce il layout a subvolumi `@` senza terminale.
3. **Da terminale**: `sudo snapper -c root list`, poi
   `sudo tushios-update --rollback <numero>` e riavvia. `--rollback`
   sostituisce davvero il subvolume `@` con una copia scrivibile dello
   snapshot, conservando il vecchio sistema come
   `@.pre-rollback-<data>` (rollback reversibile finché non lo cancelli
   dal top-level Btrfs). Funziona anche avviati in sola lettura da uno
   snapshot GRUB (strada 1). Conferma digitata `RIPRISTINA`, saltabile
   con `--yes` (script/test); `--dry-run` mostra il piano.
   **Non** usare `snapper rollback` da solo: imposta solo il subvolume
   di default, ma su TushiOS `fstab` e la riga GRUB fissano
   `subvol=@`, quindi al riavvio partirebbe di nuovo il sistema rotto
   (audit statico in `docs/UPDATE-ROLLBACK.md`).

Il rollback riguarda la radice `/`; `/home` (subvolume `@home`) non viene
toccata. Copiare comunque i file importanti prima di un rollback.

## Assunzioni (da garantire in installer/ISO)

- Radice **Btrfs** con subvolumi `@`, `@home`, `@snapshots`, `@var_log`
  (come da specifica); su ext4 l'updater funziona ma senza snapshot.
- **Snapper configurato con config chiamata `root`** per `/`
  (`snapper -c root create-config /` in fase di installazione, con
  `/.snapshots` sul subvolume `@snapshots`).
- **`grub-btrfs`** installato e voci snapshot rigenerate (servizio
  `grub-btrfsd` attivo o `grub-mkconfig` dopo gli snapshot), altrimenti gli
  snapshot esistono ma non compaiono nel menu GRUB.
- Flathub configurato come remote **di sistema** per Flatpak.
- `pacman-contrib` è una dipendenza obbligatoria (fornisce
  `checkupdates`); se manca comunque, il controllo ripiega su
  `pacman -Qu` con avviso.
- Se si installa anche `snap-pac`, lo script lo rileva e lascia a lui gli
  snapshot pre/post per non duplicarli, dopo aver validato snapper.
- Variabili di test (non per l'uso normale; `pkexec`/`sudo` non le
  passano all'ambiente di root): `TUSHIOS_UPDATE_LOG`,
  `TUSHIOS_UPDATE_LOCK`, `TUSHIOS_UPDATE_SNAPPER_CONFIG`,
  `TUSHIOS_UPDATE_SNAP_PAC_HOOK`, `TUSHIOS_UPDATE_PACMAN_LOCK`,
  `TUSHIOS_UPDATE_STATE_DIR`, `TUSHIOS_UPDATE_SNAPSHOTS_DIR`,
  `TUSHIOS_UPDATE_GRUB_BTRFS_CFG`, `TUSHIOS_UPDATE_GRUB_WAIT`,
  `TUSHIOS_UPDATE_LOG_MAX_BYTES`, `TUSHIOS_UPDATE_PACNEW_DIR` cambiano i
  percorsi usati dai mock di test
  (`scripts/autotest/update-rollback/mock-test.sh`).
