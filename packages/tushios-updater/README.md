# tushios-updater

Aggiornamenti guidati per **TushiOS** (Arch Linux rolling per chi arriva da
Windows): controllo periodico con notifica, **Smart Update** (verifica
preventiva, snapshot automatico, aggiornamento completo, verifica
post-aggiornamento, azione «Ripristina» in caso di problemi), rollback
guidato. **Mai aggiornamenti parziali, mai aggiornamenti forzati.**
Documento di sistema: `docs/SMART-UPDATE.md` nel repo TushiOS.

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
GRUB), `btrfs-assistant` (rollback grafico), `tushios-recovery` (GUI
«Ripristina TushiOS» aperta dall'azione «Ripristina» quando la verifica
post-aggiornamento trova problemi; non è in `optdepends` per non creare
un ciclo con `tushios-recovery`, che dipende da questo pacchetto),
`flatpak`
(aggiornamento app Flatpak: senza, viene saltato con avviso), `konsole`
(terminale da cui la welcome avvia l'aggiornamento).

Report e cronologia (0.3.0, ISO13 G4): a fine `--check`/`--apply`
l'esito viene registrato in `~/.local/state/tushios-update/last-report.json`
(+ `history.jsonl`, ultime 100 righe) dell'utente invocante: data, esito,
conteggi, critici, snapshot pre/post, problemi post, riavvio consigliato,
`.pacnew`. Sola lettura con `tushios-update --report` (umano) o
`--report-json` (macchina, per il Centro di controllo); report assente =
"sconosciuto", mai "aggiornato". Sotto pkexec/sudo gli override di test
`TUSHIOS_UPDATE_*` sono ignorati nel codice (guardia `PKEXEC_UID`).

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
`~/.local/state/tushios-update/last-notify`). Se l'elenco include
**pacchetti critici** (kernel `linux*`, `systemd*`, ambiente grafico
`plasma-*`/`kwin*`/`sddm`), la notifica lo segnala (copia di sicurezza
automatica, riavvio consigliato dopo).

Quando ci sono aggiornamenti, `--check` stampa anche la **verifica
preventiva** informativa: pacchetti critici segnalati, connessione ai
repository, altro gestore pacchetti in corso (lock pacman), spazio
libero sul disco, copia di sicurezza (snapshot) disponibile o no e
perché. In `--check` non blocca nulla e **non cambia i codici di uscita
storici** (0/5/7); i cancelli veri sono in `--apply`.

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
   `auth_admin` in sessione attiva, mai `auth_admin_keep` — con la cache
   qualsiasi processo della sessione potrebbe lanciare apply/rollback
   senza password per alcuni minuti — e mai `yes`).
2. Prende un **lock unico** (`flock` su `/run/lock/tushios-update.lock`,
   pre-creato 0666 da tmpfiles): lo stesso file per check da utente e
   apply da root, così controllo e aggiornamento non si sovrappongono
   mai. Senza lock l'apply non parte; il check ripiega sul runtime dir.
3. **Verifica preventiva, prima di toccare qualsiasi cosa**:
   - elenco preliminare con `checkupdates` (database temporaneo):
     repository irraggiungibili (rete) → annulla con codice 7 prima
     dello snapshot; nessun aggiornamento (sistema e Flatpak) → esce
     pulito senza snapshot inutile. `--force` salta solo questo elenco,
     mai lock/spazio/snapshot/verifiche;
   - **pacchetti critici** in aggiornamento (kernel `linux*`,
     `systemd*`, `plasma-*`/`kwin*`/`sddm`) segnalati in italiano con
     avviso di riavvio consigliato (segnalare, non bloccare: su una
     rolling bloccare kernel/Plasma sarebbe peggio);
   - se `/var/lib/pacman/db.lck` esiste (Discover/PackageKit o un altro
     pacman in corso) si ferma con codice 3 e messaggio chiaro, invece
     di creare uno snapshot inutile e far fallire pacman;
   - spazio libero su `/` sotto ~1 GiB: **annulla** (morire a metà
     transazione è lo scenario peggiore); tra 1 e 3 GiB avvisa. Anche
     `/boot` sotto ~100 MiB annulla: se è una partizione separata (ESP)
     e si riempie durante kernel/mkinitcpio, la macchina non parte;
   - **snapshot disponibile?** Btrfs + snapper configurato e
     rispondente (`snapper list` da root): se è configurato ma rotto,
     annulla prima di partire; su Btrfs senza snapper annulla lo stesso
     (layout TushiOS: è un guasto, non una scelta); solo su non-Btrfs
     (ext4) avvisa in parole semplici e prosegue.
4. **Snapshot pre** con snapper, se la radice è Btrfs e snapper è
   configurato. Se snapper è configurato ma la creazione fallisce,
   l'aggiornamento viene **annullato** e l'errore di snapper viene
   mostrato: senza rete di sicurezza non si parte. Se invece non c'è
   Btrfs, avvisa e prosegue (chi ha scelto ext4 non deve restare
   bloccato); su Btrfs senza snapper annulla. Se è installato
   `snap-pac` (hook pacman, presente nella ISO), lo script crea
   comunque il proprio snapshot **pre** prima di partire e lascia
   all'hook il post: la sola presenza dell'hook non prova che creerà
   lo snapshot (può essere disattivato in `/etc/snap-pac.conf` o
   fallire in silenzio dentro pacman, e lo si scoprirebbe solo a
   verifica post, a sistema aggiornato e senza punto di ripristino).
   Uno snapshot in più, con pulizia `number`, costa meno di un
   rollback impossibile.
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
7. **Verifica post-aggiornamento**, prima di dichiarare successo:
   - `systemctl --failed`: allarme solo per i servizi **nuovi** in
     errore (quelli già rotti prima vengono fotografati a inizio apply
     e riportati come preesistenti, non imputati all'aggiornamento);
   - **servizi chiave** peggiorati rispetto a prima: schermata di
     accesso (`sddm`), rete (`NetworkManager`), polkit,
     `systemd-logind` (unità non installate ignorate);
   - **coerenza ambiente grafico**: `plasma-desktop`,
     `plasma-workspace`, `kwin`, `sddm` presenti e Plasma allineato
     alla stessa versione (disallineamento = firma di aggiornamento
     parziale); più `pacman -Dk` per la coerenza del database;
   - **avviabilità**: `vmlinuz`+`initramfs` non vuoti in `/boot` per
     ogni kernel installato (`linux`, `linux-lts`, `linux-zen`,
     `linux-hardened`) e `grub.cfg` presente se GRUB è installato
     (mkinitcpio fallito o `/boot` pieno/non montato vanno detti ora,
     con «Ripristina», non scoperti al riavvio);
   - **snapshot presente davvero**: directory dello snapshot pre sul
     disco.
   La verifica non ripara nulla da sola (una riparazione indovinata su
   una rolling può fare più danno): se trova problemi, esito in
   italiano con l'elenco, **azione «Ripristina»** e codice **8**.
   L'azione apre la GUI `tushios-recovery` («Ripristina TushiOS») come
   utente normale e scollegata dal lock dell'updater (altrimenti il
   suo rollback troverebbe il lock occupato): prompt «Scrivi R» in
   questa finestra se è interattiva, altrimenti notifica desktop con
   pulsante **Ripristina** (valido ~5 minuti). Se `tushios-recovery`
   non è installato, istruzioni GRUB/`--rollback-info`. La stessa
   azione viene offerta se `pacman` fallisce o l'aggiornamento viene
   interrotto (in quel caso solo via notifica: la finestra può essere
   già chiusa).
8. **Snapshot post** collegato al pre (`--pre-number`), anche in caso di
   fallimento o interruzione (Ctrl-C/SIGTERM/SIGHUP, trap dedicato) di
   pacman, con esito nella descrizione
   (`riuscito|fallito|interrotto|con-problemi`). Durante `pacman`
   SIGHUP è ignorato (ereditato dal figlio): chiudere la finestra non
   uccide la transazione a metà; l'aggiornamento finisce e l'esito
   arriva via notifica/report. Ctrl-C resta attivo. Se `grub-btrfsd` non
   è attivo avvisa che le voci snapshot nel menu GRUB potrebbero non
   essere aggiornate.
9. Rileva se **kernel (`linux`/`linux-lts`), `systemd` o KDE/Plasma**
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
| 8 | aggiornamento installato ma verifica post-aggiornamento con problemi (azione «Ripristina» offerta) |
| 129/130/143 | interrotto da SIGHUP / Ctrl-C / SIGTERM durante l'aggiornamento |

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
- **Verifica prima e dopo**: preventiva (critici/spazio/rete/lock/
  snapshot) come cancello, post-aggiornamento (servizi, desktop,
  snapshot) prima di dichiarare successo; problemi = esito italiano +
  azione «Ripristina», mai silenzio e mai riparazioni indovinate.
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
   dal top-level Btrfs). La copia dello snapshot viene creata prima in
   un nome temporaneo e solo poi avvengono le due rinomine (segnali
   ignorati): `@` manca solo tra due rename istantanei, mai per tutta
   la copia. Rifiuta se pacman è in corso o se lo snapshot non contiene
   un sistema riconoscibile (`etc/os-release`); avvisa se `/boot` è una
   partizione separata (kernel/initramfs lì non vengono ripristinati).
   A rollback preparato scrive un marcatore in `/run`: finché non
   riavvii, `--apply` e un secondo `--rollback` rifiutano (aggiornare
   il vecchio `@` ancora montato si perderebbe al riavvio). Funziona
   anche avviati in sola lettura da uno snapshot GRUB (strada 1).
   Conferma digitata `RIPRISTINA`, saltabile con `--yes`
   (script/test); `--dry-run` mostra il piano.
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
- Se si installa anche `snap-pac`, lo script crea comunque il proprio
  snapshot pre e lascia all'hook il post (vedi passo 4).
- Variabili di test (non per l'uso normale; `pkexec`/`sudo` non le
  passano all'ambiente di root): `TUSHIOS_UPDATE_LOG`,
  `TUSHIOS_UPDATE_LOCK`, `TUSHIOS_UPDATE_SNAPPER_CONFIG`,
  `TUSHIOS_UPDATE_SNAP_PAC_HOOK`, `TUSHIOS_UPDATE_PACMAN_LOCK`,
  `TUSHIOS_UPDATE_STATE_DIR`, `TUSHIOS_UPDATE_SNAPSHOTS_DIR`,
  `TUSHIOS_UPDATE_GRUB_BTRFS_CFG`, `TUSHIOS_UPDATE_GRUB_WAIT`,
  `TUSHIOS_UPDATE_LOG_MAX_BYTES`, `TUSHIOS_UPDATE_PACNEW_DIR`,
  `TUSHIOS_UPDATE_MODULES_DIR`, `TUSHIOS_UPDATE_RECOVERY_BIN`,
  `TUSHIOS_UPDATE_NOTIFY_DIRECT`, `TUSHIOS_UPDATE_INTERACTIVE`,
  `TUSHIOS_UPDATE_NOTIFY_ACTION`, `TUSHIOS_UPDATE_BOOT_DIR`,
  `TUSHIOS_UPDATE_ROLLBACK_MARKER` cambiano percorsi/comportamento per i
  mock di test (`tests/test_smart_update.py` in questo pacchetto,
  eseguibile su host: `python3 -m unittest discover -s
  packages/tushios-updater/tests -v`).
