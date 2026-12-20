# Aggiornamenti e rollback su TushiOS

Documento di sistema per il workstream aggiornamenti/snapshot (audit H2,
2026-12-19). Copre: flusso per l'utente che arriva da Windows, meccanica
snapshot/rollback, matrice degli errori, esiti dei test con mock e piano
di test in VM. Il riferimento di pacchetto resta
`packages/tushios-updater/README.md`; la specifica è in
`docs/NOTION-SPEC.md` (Fase 3 e «Aggiornamenti rolling su un sistema per
neofiti»).

Principi da specifica, non negoziabili:

- **Mai aggiornamenti parziali**: o si guarda senza toccare il database di
  sistema (`checkupdates`/`pacman -Qu`), o si aggiorna tutto con un unico
  `pacman -Syu`. Mai `-Sy` da solo.
- **Snapshot prima di ogni aggiornamento**, rollback facile da GRUB.
- **Aggiornamenti consigliati, mai forzati**: il timer notifica, l'utente
  decide quando. Nessun riavvio forzato.
- **Zero terminale per il percorso normale**: notifica → menu → password →
  finestra di avanzamento → eventuale avviso di riavvio.

## Componenti e integrazione

| Pezzo | Dove | Ruolo |
|---|---|---|
| `tushios-update` | `packages/tushios-updater/files/` → `/usr/bin/` | check/apply/rollback-info/**rollback** (sostituzione `@`), lock, snapshot, notifiche |
| Timer utente `tushios-update-check.timer` | pacchetto updater, preset + scriptlet `--global` | primo check 15 min dopo il login (`OnStartupSec`), poi ~12 h, solo notifica |
| Policy polkit `org.tushios.update` | pacchetto updater | `pkexec` con `auth_admin_keep` in sessione attiva, mai `yes`; niente `allow_gui` (è un'app da terminale, la notifica passa dal bus dell'utente) |
| Launcher «Aggiorna TushiOS» | `.desktop` nel pacchetto | `tushios-update --apply --pause` in terminale (si eleva da solo con pkexec); azione secondaria `--check --pause` |
| `snapper` + `snap-pac` + `grub-btrfs` + `inotify-tools` + `btrfs-assistant` | `iso/packages.x86_64` | snapshot pre/post a ogni transazione pacman, voci GRUB, rollback grafico |
| Config snapper `root` | postinstall Calamares (solo root Btrfs) | scritta dal template snapper con `SUBVOLUME="/"`, `/.snapshots` = subvolume `@snapshots`, timer timeline/cleanup abilitati |
| Drop-in `grub-btrfsd` / `snapper-{timeline,cleanup}` | `iso/airootfs/etc/systemd/system/*.d/` | partono solo se esistono `/.snapshots` / la config `root`: in live e su ext4 restano fermi senza fallire in loop |
| Layout subvolumi `@ @home @snapshots @var_log` | `partition.conf` Calamares | `/home` e `/var/log` fuori dallo snapshot di sistema: documenti e log sopravvivono al rollback |

Snapshot pre/post: con `snap-pac` installato (è nella ISO) li crea l'hook
di pacman dentro la transazione, e `tushios-update` non li duplica; senza
hook li crea lo script (`--type pre/post --pre-number`,
`--cleanup-algorithm number`). In entrambi i casi, se la rete di sicurezza
attesa non è funzionante (config presente ma snapper non risponde,
creazione fallita) l'aggiornamento viene **annullato prima di iniziare**.
Su ext4/xfs o senza config snapper si avvisa e si prosegue: chi ha scelto
un altro filesystem non resta bloccato, ma sa di non avere la rete.

Pulizia: `snapper-cleanup.timer` applica i limiti scritti dal
postinstall (non i default del template): `NUMBER_LIMIT=10`,
`NUMBER_LIMIT_IMPORTANT=5`, timeline **giornaliera** con
`TIMELINE_LIMIT_DAILY=7 WEEKLY=2` (mensili/annuali 0),
`EMPTY_PRE_POST_CLEANUP=yes`, voci GRUB max 15 (`GRUB_BTRFS_LIMIT`).
Resta da misurare in VM lo spazio reale di `/.snapshots` dopo
update+rollback su disco da 20 GB (U3): la coppia pre/post a ogni
transazione pacman — anche da Discover/terminale, via snap-pac — è il
consumo dominante.

## Flusso utente (ex-Windows)

1. **Notifica** (al massimo una per elenco, non ripetuta entro 24 h):
   «Aggiornamenti TushiOS disponibili — N aggiornamenti pronti. Apri
   "Aggiorna TushiOS" quando vuoi installarli.» Nessun conto alla
   rovescia, nessun riavvio forzato: differenza esplicita da Windows
   Update, da raccontare così anche nella welcome.
2. **Menu Start → «Aggiorna TushiOS»** (o pulsante nella welcome):
   dialogo password di sistema (polkit), poi finestra terminale con
   l'avanzamento in italiano: controlli preliminari, snapshot di
   sicurezza, pacchetti, app Flatpak, snapshot finale.
   Le eventuali domande di pacman (conflitti/sostituzioni) restano a
   video e rispondibili: è voluto, su Arch vanno lette.
3. **Esito leggibile**: la finestra resta aperta (`--pause`) finché
   l'utente preme Invio. Se kernel/systemd/KDE sono cambiati: avviso
   «RIAVVIO CONSIGLIATO» a video e notifica. Se non c'era nulla da
   aggiornare: «Sistema già aggiornato», nessuno snapshot creato.
4. **Se qualcosa va male**: messaggio con causa, numero dello snapshot di
   sicurezza e rimando a `tushios-update --rollback-info`; notifica
   critica. Il sistema non viene mai lasciato «a metà in silenzio»:
   anche Ctrl-C chiude la coppia di snapshot con esito `interrotto` e
   indica le due strade (riprovare l'aggiornamento o rollback).
5. **Rollback**: riavvio → menu GRUB → sottomenu snapshot (grub-btrfs) →
   snapshot di prima dell'aggiornamento (parte in sola lettura, per
   verificare) → **Btrfs Assistant** dal menu (o
   `sudo tushios-update --rollback <numero>`) per rendere il ripristino
   definitivo → riavvio. `/home` non viene toccata. Mai
   `snapper rollback` da solo: vedi gate sotto.

## Flusso tecnico

`--check` (utente, anche dal timer): lock condiviso → `checkupdates`
(database temporaneo; ripiego `pacman -Qu` con avviso) +
`flatpak remote-ls --updates` → elenco (max 50 voci) → rc 0 aggiornato /
5 disponibili (+notifica deduplicata con `--notify`) / **7 controllo non
riuscito**. Senza argomenti equivale a `--check`.

`--apply` (root via pkexec): lock unico stretto → stop se
`/var/lib/pacman/db.lck` esiste (rc 3) → stop se spazio libero su `/`
< ~1 GiB, avviso < ~3 GiB → controllo preliminare `checkupdates`
(repository irraggiungibili: stop rc 7 prima dello snapshot; nulla da
aggiornare anche per Flatpak: uscita pulita rc 0; `--force` salta solo
questo) → snapshot pre (abort se atteso ma fallito) → `pacman -Syu`
completo (domande a video; `--yes` = `--noconfirm`, solo esperti) →
`flatpak update -y` (installazione di sistema) → snapshot post →
verifica voci GRUB: se `grub-btrfsd` è attivo si **aspetta** (max 60 s)
che `grub-btrfs.cfg` risulti rigenerato dopo l'inizio dell'apply,
altrimenti avviso (riavviare subito in un sistema rotto senza voci
snapshot annullerebbe la strada di recupero) → rilevamento riavvio
(kernel/`systemd`/KDE cambiati o moduli del kernel in esecuzione assenti)
→ notifica esito. Registro in `/var/log/tushios-update.log`, dettaglio
pacchetti in `/var/log/pacman.log`.

Codici di uscita: 0 ok/aggiornato · 1 errore o esito parziale (Flatpak) ·
2 uso errato · 3 già in corso (lock nostro o di pacman) · 4 ambiente non
supportato · 5 aggiornamenti disponibili (solo `--check`) · 6 privilegi ·
7 controllo/repository non raggiungibili · 130/143 interrotto.

## Matrice degli errori

| Scenario | Comportamento | Sistema toccato? |
|---|---|---|
| Rete giù al check | rc 7, «non posso dire se è aggiornato», nessuna notifica falsa | No |
| Rete giù all'apply | stop al controllo preliminare, rc 7, nessuno snapshot sprecato | No |
| Discover/PackageKit in corso (`db.lck`) | stop rc 3 con istruzioni, prima dello snapshot | No |
| Disco quasi pieno (<1 GiB) | stop rc 1, consiglio di liberare spazio/snapshot vecchi | No |
| Snapshot pre fallisce (config presente) | **abort**, errore snapper mostrato, notifica critica | No |
| snap-pac presente ma config assente/ext4 | avviso onesto «nessuno snapshot», si prosegue | Sì, senza rete (dichiarato) |
| snapper configurato ma rotto (`list` fallisce) | abort anche con snap-pac: l'hook non deve fallire in silenzio | No |
| `pacman -Syu` fallisce a metà | snapshot post `fallito`, numero snapshot pre + rollback-info, hint news archlinux.org, notifica critica, rc 1 | Possibilmente parziale → rollback |
| Ctrl-C / SIGTERM durante pacman | trap: snapshot post `interrotto`, istruzioni riprova/rollback, rc 130/143 | Possibilmente parziale |
| Flatpak fallisce, sistema ok | snapshot post `riuscito`, esito parziale chiaro anche in notifica, rc 1 | Sistema aggiornato |
| Niente da aggiornare | rc 0, nessuno snapshot, nessuna modifica | No |
| Check e apply simultanei | stesso lock file: il secondo esce rc 3 | No |
| `grub-btrfsd` fermo dopo snapshot | avviso: voci GRUB forse non aggiornate + comandi di verifica | Aggiornato, rollback da GRUB a rischio |
| Kernel/systemd/KDE aggiornati | avviso riavvio consigliato (mai forzato) | Aggiornato |

## Gate `subvol=@`: verdetto statico e fix (2026-12-20)

**Verdetto: `snapper rollback` da solo è cosmetico su TushiOS.** Crea una
copia scrivibile dello snapshot e la imposta come **subvolume di
default**, ma il boot non consulta mai il default, perché il layout
Calamares fissa `@` esplicitamente in due posti:

- `partition.conf` righe 40-48: `btrfsSubvolumes` con `/` → `@`,
  `/home` → `@home`, `/.snapshots` → `@snapshots`, `/var/log` →
  `@var_log`; il modulo fstab scrive quindi `subvol=/@` (e fratelli) in
  `/etc/fstab` — è l'attesa codificata nell'autotest INST-05
  (`scripts/autotest/tushios-autotest.sh`, controllo `subvol=/@` in
  fstab) e INST-01 (root montata `subvol=/@`).
- `grubcfg`+`bootloader` (settings.conf: postinstall → grubcfg →
  bootloader) generano `/boot/grub/grub.cfg` con `grub-mkconfig`, che
  per una root Btrfs montata da `@` mette `rootflags=subvol=@` nella
  riga principale — attesa codificata in INST-04. Nessun
  `GRUB_CMDLINE_*` in `grubcfg.conf`/`etc/default/grub` lo rimuove.

Con `rootflags=subvol=@` il kernel monta `@` qualunque sia il default:
dopo `snapper rollback <n>` + riavvio riparte il sistema rotto, con in
più una copia orfana come default. La conferma empirica in VM resta nel
piano sotto (fase `gate-snapper`, solo su clone), ma non serve per
decidere: la meccanica è deterministica.

**Fix applicato (tushios-updater 0.1.2, richiede rebuild ISO/repo):**
nuovo `tushios-update --rollback <numero>` che sostituisce davvero `@`:

1. verifiche (Btrfs, config snapper, snapshot esistente ed è un
   subvolume) e lock unico; conferma digitata `RIPRISTINA` (o `--yes`);
2. snapshot di sicurezza del sistema attuale, se avviati in scrittura
   da `@` (dallo snapshot GRUB in sola lettura si salta: il vecchio `@`
   resta comunque intero);
3. mount top-level `subvolid=5`, `mv @ @.pre-rollback-<data>`,
   `btrfs subvolume snapshot @snapshots/<n>/snapshot @` (copia
   scrivibile); se la copia fallisce, `@` viene rimesso a posto;
4. riavvio manuale: GRUB/fstab puntano ancora a `subvol=@`, che ora è
   il sistema ripristinato. Il backup `@.pre-rollback-*` rende anche il
   rollback reversibile; va cancellato a mano dal top-level dopo la
   verifica (istruzioni stampate dal comando).

`--rollback-info` e il README del pacchetto ora indicano questa strada
come percorso da terminale e sconsigliano esplicitamente
`snapper rollback`. Btrfs Assistant (in ISO, `iso/packages.x86_64`)
resta la strada grafica equivalente. Limite noto del fix: le voci
snapshot di GRUB nel sistema ripristinato possono essere datate finché
`grub-btrfsd` non rigenera il menu (la voce principale è corretta da
subito); il test in VM lo verifica (UR-34/UR-56).

Altri esiti dell'audit statico end-to-end (2026-12-20):

- **Updater 0.1.1**: lock unico, stop `db.lck`, stop spazio <1 GiB,
  snapshot pre con abort se atteso ma fallito, validazione snapper con
  snap-pac: tutti presenti nel codice come da audit H2. Aggiunta in
  0.1.2 l'attesa di rigenerazione `grub-btrfs.cfg` (sopra).
- **snap-pac**: pacchetto in ISO; l'hook vero
  (`00_snapper-pre.hook`, `AbortOnFail` presente?) non è nel repo: lo
  verifica il preflight del test in VM (UR-07, WARN se manca
  `AbortOnFail`, perché in quel caso pacman aggiornerebbe anche con
  snapshot pre fallito).
- **Snapper config**: creata dal postinstall Calamares solo con root
  Btrfs (template, `SUBVOLUME="/"`), limiti tarati lì: timeline
  giornaliera (drop-in timer), `TIMELINE_LIMIT_HOURLY=5 DAILY=7
  WEEKLY=2 MONTHLY=0 YEARLY=0`, `NUMBER_LIMIT=10`,
  `NUMBER_LIMIT_IMPORTANT=5`, `EMPTY_PRE_POST_CLEANUP=yes`,
  `GRUB_BTRFS_LIMIT=15`, servizi a bassa priorità. Timer abilitati da
  postinstall + symlink airootfs, condizionati all'esistenza della
  config (live/ext4 fermi senza loop).
- **grub-btrfs**: pacchetto + `inotify-tools` in ISO; `grub-btrfsd`
  abilitato dal symlink airootfs in `multi-user.target.wants`
  (copiato da unpackfs nel sistema installato), condizionato a
  `/.snapshots` esistente. La config GRUB iniziale la genera Calamares
  (grubcfg/bootloader, dopo postinstall); le voci snapshot le
  rigenera il demone a ogni cambio in `/.snapshots`. **Non** è in
  `services-systemd.conf`: l'abilitazione dipende solo dal symlink
  airootfs — da confermare in VM (UR-08), perché se unpackfs lo
  perdesse, le voci snapshot non apparirebbero mai.
- **Autotest INST-04** contava il riferimento `grub-btrfs` in grub.cfg
  come voce snapshot (PASS a vuoto con zero snapshot): corretto,
  ora conta solo le `menuentry` di `grub-btrfs.cfg`.

## Audit H2: bug trovati e corretti (0.1.0-2 → 0.1.1-1)

1. **Rete giù = «Sistema aggiornato»** (rc 0): il check fallito veniva
   mascherato dal ripiego vuoto; il timer non avrebbe mai notificato.
   Ora rc 7 distinto, anche all'apply (stop prima dello snapshot).
2. **Falsa sicurezza snap-pac**: l'hook veniva rilevato prima dei
   controlli Btrfs/config, dichiarando snapshot gestiti anche dove
   l'hook non crea nulla. Ora ordine invertito + validazione
   `snapper list` (config rotta = abort).
3. **Lock diversi** per check (runtime dir utente) e apply (`/run/lock`):
   potevano sovrapporsi. Ora lock unico pre-creato 0666 da tmpfiles;
   senza lock l'apply non parte.
4. **Nessun controllo `db.lck`**: snapshot sprecato + errore pacman
   fuorviante con allarme rollback. Ora stop preventivo rc 3.
5. **Spazio disco solo avvisato**: ora stop < ~1 GiB, avviso < ~3 GiB.
6. **Snapshot a ogni click** anche senza aggiornamenti: ora controllo
   preliminare, uscita pulita senza snapshot (`--force` per esperti).
7. **Errori snapper nascosti** (`2>/dev/null`): ora mostrati e loggati.
8. **Notifica «completato» con rc 1** se falliva Flatpak: esito parziale
   coerente tra messaggio, notifica e codice.
9. **Terminale che si chiudeva** a fine apply/check dal menu: `--pause`.
10. **Timer utente con `OnBootSec`** (scattava subito se login dopo
    15 min dal boot) e `After=network-online.target` in unit utente
    (inutile): ora `OnStartupSec`, rc 7 in `SuccessExitStatus`.
11. **Interruzione senza traccia**: trap INT/TERM con snapshot
    `interrotto` e istruzioni.
12. **Notifiche ripetute** ogni 12 h per lo stesso elenco: dedupe 24 h.
13. Minori: `systemd` tra i pacchetti da riavvio; `--notify` solo con
    `--check` e `--force` solo con `--apply` (rc 2); senza argomenti =
    `--check` (alias `aggiorna` in skel); avviso `grub-btrfsd` fermo;
    Btrfs Assistant in rollback-info/README/optdepends; dipendenze
    esplicite coreutils/grep/sed/gawk.

Regressione beccata dalla suite mock durante l'audit e corretta subito:
`exec 9>lock 2>/dev/null` spegneva stderr per tutto lo script (errori
invisibili); ora il tentativo di apertura è in un gruppo `{ }`.

## Test con mock (esiti veri, 2026-12-19)

Mock in `/tmp/h2mock` (PATH finto per `pacman`, `checkupdates`,
`snapper`, `flatpak`, `findmnt`, `df`, `notify-send`, `systemctl`,
`btrfs-assistant`; percorsi di config/hook/lock/stato via variabili di
test `TUSHIOS_UPDATE_*`). Suite automatica con asserzioni su codice di
uscita, output e chiamate: **34 PASS / 0 FAIL**, più 3 verifiche manuali.

| Scenario | Esito |
|---|---|
| Tutto ok (pre 42 → `-Syu` → flatpak → post 43, kernel bump) | rc 0, riavvio consigliato, ordine chiamate corretto |
| Snapshot pre fallisce | rc 1, errore snapper mostrato, `pacman -Syu` **mai chiamato** |
| `pacman` fallisce a metà | rc 1, post `fallito`, guida con numero snapshot 42 |
| Niente aggiornamenti (apply e check) | rc 0, nessuno snapshot, nessun `-Syu` |
| Check con aggiornamenti | rc 5, elenco mostrato |
| Rete giù (check / apply) | rc 7 in entrambi; apply: nessuno snapshot/`-Syu` |
| `db.lck` presente | rc 3, nessuno snapshot |
| Disco <1 GiB / ~2 GiB | abort rc 1 senza snapshot / avviso e prosegue rc 0 |
| snap-pac + config ok | nessun `snapper create` manuale, validazione `list` |
| snap-pac + config assente | avviso onesto, prosegue senza dichiarare snapshot |
| snap-pac + snapper rotto | abort rc 1, `pacman -Syu` mai chiamato |
| ext4 | avviso «non è Btrfs», prosegue senza snapshot |
| Flatpak fallisce | rc 1, post `riuscito`, esito parziale |
| `grub-btrfsd` inattivo | avviso voci GRUB |
| Ctrl-C durante pacman (mock che segnala il padre) | rc 130, post `interrotto` |
| Lock conteso (flock tenuto da altro processo) | rc 3 |
| Notifica dedupe (utente `nobody`, 2 check identici) | 1 sola `notify-send`, secondo giro soppresso |
| `--pause` su tty (pty) | pausa vista, Invio rilascia, rc preservato (5) |
| dry-run apply/check, uso errato, senza argomenti, rollback-info, `--version` | rc attesi (0/0/2/0/0/0) |

Limiti dei mock: gira come root nella VM di sviluppo, quindi il percorso
notifica da root via `PKEXEC_UID`/bus utente non è esercitato (quello da
utente sì); `/usr/lib/modules/$(uname -r)` non esiste qui, quindi
«kernel sostituito» scatta sempre (artefatto dell'ambiente, non dello
script); `checkupdates` da root, hook snap-pac vero e voci GRUB vere
sono da verificare in VM sul sistema installato.

Mock 0.1.2 (2026-12-20), in repo:
`scripts/autotest/update-rollback/mock-test.sh` — **14 PASS / 0 FAIL**
(rollback sostituisce `@` con backup, snapshot assente intatto, copia
fallita con `@` rimesso a posto, rollback da snapshot GRUB ro, ext4
rc 4, dry-run/uso errato, attesa voci GRUB fresche/stantie, regressione
minima apply/check). Suite storica H2 rieseguita sul codice 0.1.2:
33 PASS + 1 FAIL atteso (stringa `--version` 0.1.1→0.1.2).
`update-rollback-test.sh --selftest` valida la costruzione dei dummy
fuori da Arch; `bash -n` su entrambi gli script (shellcheck non
disponibile sull'host).

## Piano di test in VM (sistema installato, Btrfs, 4 GB RAM)

Prerequisiti: installazione completa da ISO (Calamares, root Btrfs,
utente `tester`), primo login. **Niente rete richiesta** per il percorso
principale. Registrare evidenze in `docs/test-evidence/update-rollback/`
(log dello script + screenshot elencati sotto).

Lo script è `scripts/autotest/update-rollback/update-rollback-test.sh`
(portarlo in VM via HTTP NAT `10.0.2.2` come l'autotest, o cartella
condivisa). Stato e log in `~/tushios-ur-test/` su `@home`:
sopravvivono al rollback, così `verify` dopo il reboot confronta con
l'evidenza di prima. Ogni controllo stampa `[PASS|FAIL|WARN] UR-xx`.

### Procedura esatta (U1+R1 automatizzati)

```sh
sudo bash update-rollback-test.sh run-all   # preflight+setup+update+rollback
sudo reboot                                  # FOTO menu GRUB (principale + sottomenu snapshot)
sudo bash update-rollback-test.sh verify     # dopo login tester
sudo bash update-rollback-test.sh cleanup --yes
```

Cosa fa, fase per fase, e cosa ci si aspetta:

1. **preflight** (sola lettura, UR-01..11): root Btrfs da `subvol=@`,
   subvolumi `@ @home @snapshots @var_log`, `subvol=/@` in fstab,
   `rootflags=subvol=@` in grub.cfg, config snapper + limiti, hook
   snap-pac con `AbortOnFail` (WARN se assente), `grub-btrfsd` attivo,
   Btrfs Assistant presente, baseline `systemctl --failed`.
   *Screenshot: desktop + terminale `snapper -c root list`.*
2. **setup** (UR-20/21): costruisce dummy `tushios-dummy-test` 1.0-1
   (marker `/etc/tushios-dummy-version`=1) e 1.1-1 (marker=2) senza
   makepkg, installa la 1.0 con `pacman -U`, crea repo locale
   `file://~/tushios-ur-test/repo` con la 1.1 e sostituisce
   `/etc/pacman.conf` con uno che ha **solo** quel repo (originale
   salvato in `~/tushios-ur-test/pacman.conf.orig`): il `-Syu` resta
   completo rispetto ai repo attivi ma offline e deterministico —
   niente aggiornamento vero del sistema in TCG. Marcatore in
   `~/tushios-ur-test/prima-del-rollback.txt`.
3. **update** (UR-30..34): `tushios-update --check` come utente tester
   deve dare rc 5 elencando il dummy; `tushios-update --apply --yes`
   deve creare coppia snapshot pre/post (snap-pac o updater), portare
   il dummy a 1.1/marker=2 e far comparire la voce dello snapshot pre
   in `/boot/grub/grub-btrfs.cfg` (attesa max 180 s, `UR_GRUB_WAIT`).
   Esito parziale rc 1 con dummy aggiornato = WARN (Flatpak offline),
   non FAIL. A fine fase `pacman.conf` originale ripristinato.
   *Screenshot: terminale apply a fine lavoro + `snapper -c root list`.*
   Extra manuale una tantum: dal menu «Aggiorna TushiOS» (dialogo
   polkit, finestra che resta aperta) e timer
   (`systemctl --user start tushios-update-check.service`, una sola
   notifica anche rieseguendo); rieseguire apply subito = «già
   aggiornato», nessuno snapshot nuovo.
4. **rollback** (UR-40/41): `tushios-update --rollback <pre> --yes`;
   vecchio `@` conservato come `@.pre-rollback-<data>`, sistema in
   esecuzione ancora 1.1 finché non si riavvia. *Foto al menu GRUB al
   reboot: voce principale TushiOS + sottomenu snapshot con data/ora
   dello snapshot pre.* Extra manuale (strada utente R1): da quel menu
   avviare lo snapshot pre in sola lettura, verificare marker=1, poi
   Btrfs Assistant → ripristina → reboot: è l'equivalente grafico,
   da provare almeno una volta su clone.
5. **verify** dopo reboot (UR-51..57): dummy tornato 1.0/marker=1,
   boot da `subvol=@`, marcatore `/home` intatto, nessuna nuova unit
   in `systemctl --failed` rispetto alla baseline, `snapper list`
   coerente, e `--check` (con conf di test rimessa temporaneamente)
   ripropone il dummy 1.1 con rc 5: il rollback non blocca il futuro.
   Se `/etc/pacman.conf` contiene ancora il repo di test è la prova
   che `@` è quello pre-update (lo snapshot lo conteneva); la fase
   ripristina l'originale. *Screenshot: desktop + `systemctl
   --failed` + `snapper -c root list`.*
6. **cleanup --yes** (UR-60/61): rimuove dummy, ripristina
   `pacman.conf`, cancella `@.pre-rollback-*` dal top-level (spazio
   liberato davvero); log/stato restano come evidenza.

### R2 — Conferma empirica gate `snapper rollback` (solo clone)

Il verdetto statico è già deciso (sezione gate sopra); questa fase lo
conferma sul sistema vero, **solo su un clone usa-e-getta** dopo un
`update` riuscito (dummy 1.1):

```sh
sudo bash update-rollback-test.sh gate-snapper --i-understand-clone
sudo reboot
sudo bash update-rollback-test.sh gate-verify
```

Atteso UR-70 PASS: dummy **ancora 1.1** dopo reboot (`snapper rollback`
ha cambiato solo il default, GRUB/fstab hanno rimontato `@`).
`gate-verify` rimette il default su `@`. Se invece il dummy tornasse
1.0, aggiornare la sezione gate: il layout reale differirebbe
dall'audit statico. Poi rollback vero con la procedura sopra.

### U2 — Errori in VM

- Rete staccata: `--check` rc 7 (non «aggiornato»); `--apply` stop rc 7
  senza snapshot nuovo.
- Discover aperto in aggiornamento (o `touch /var/lib/pacman/db.lck` in
  VM usa-e-getta): apply rc 3, sistema intatto.
- Disco quasi pieno (file di riempimento in VM usa-e-getta): apply stop
  per spazio, nessuno snapshot.
- Installazione ext4 (seconda VM): apply avvisa «nessuno snapshot» e
  aggiorna; nessun riferimento a snapshot inesistenti.

### U3 — Contorno

- Timer: `systemctl --user list-timers` mostra scadenza ~15 min dal
  login e poi ~12 h; disattivazione da utente rispettata.
- Retention: valori `NUMBER_LIMIT`/`TIMELINE_LIMIT_*` in
  `/etc/snapper/configs/root` e spazio occupato da `/.snapshots` dopo
  U1+R1 (`btrfs filesystem du`): adeguati a un disco da 20 GB?
- Flatpak: app installata da Discover (sistema o utente?): se per-utente,
  `--apply` da root non la aggiorna — verificare e decidere se il check
  deve distinguerle o se Discover va forzato a installazione di sistema.
- Polkit: password errata/annulla nel dialogo → nessun aggiornamento,
  messaggio pulito; secondo apply entro pochi minuti senza ridigitare
  (`auth_admin_keep`).

## Limiti noti e follow-up fuori scope

- **Changelog**: la specifica chiede un changelog leggibile; oggi il
  check elenca i pacchetti con versioni, senza note Arch/news. Da
  valutare (es. link a archlinux.org/news quando ci sono aggiornamenti
  di kernel/KDE).
- ~~**Welcome** senza `--pause`~~, ~~**Flatpak per-utente** non
  aggiornato~~, ~~**log** senza rotazione~~: risolti il 2026-12-20
  (updater 0.1.3 + welcome pkgrel7), vedi sezione qui sotto. Resta da
  verificare in VM (U3) se Discover installa di sistema o per-utente:
  ora entrambi i casi sono coperti dall'apply.
- **Riavvio**: solo consigliato, mai proposto con pulsante «Riavvia
  ora». Coerente con «mai forzato»; un pulsante nella notifica sarebbe
  un miglioramento UX da valutare.

## Audit UX zero-terminale (2026-12-20): percorso, fix, proposte

Percorso utente completo, prima → dopo (updater **0.1.3**, welcome
**pkgrel7**; richiedono rebuild repo/ISO, delta ISO6):

1. **Notifica** timer (invariata) → **menu Start «Aggiorna TushiOS»**
   oppure **welcome «Aggiorna il sistema»** (scheda ora dice anche «Ti
   chiederà la password») → Konsole con spiegazione in italiano di cosa
   succederà → dialogo password polkit → avanzamento in italiano
   (controlli, copia di sicurezza/snapshot, download+installazione
   pacman, app Flatpak sistema **e** utente, snapshot finale) → esito
   in parole semplici, finestra aperta finché non si preme Invio.
2. **Bug: welcome senza `--pause`** — Konsole si chiudeva a fine
   aggiornamento, esito (riavvio/errori) perso. Fix: `--pause` come il
   launcher del menu + test di regressione (statico, gira anche senza
   PyQt6, e asserzione nel test GUI doppio-clic).
3. **Bug: password annullata = finestra che sparisce** — due cause:
   il `.desktop` lanciava `pkexec` come processo esterno e lo script
   si rilanciava con `exec pkexec`, quindi `--pause` moriva con
   l'autenticazione fallita (126/127). Fix: launcher senza pkexec
   esterno, niente `exec`, messaggio «Password annullata o non
   accettata: nessun aggiornamento fatto» con finestra aperta
   (verificato su pty con mock pkexec).
4. **Chiusura finestra a metà aggiornamento**: prima solo trap
   INT/TERM; chiudere Konsole (SIGHUP) uccideva lo script in silenzio,
   niente snapshot post né notifica, pacman potenzialmente a metà.
   Ora trap HUP (rc 129) con stessa chiusura snapshot `interrotto` +
   notifica critica; banner esplicito «Non chiudere questa finestra e
   non spegnere il computer» a inizio apply e prima di pacman.
5. **Domande pacman in inglese**: spiegate prima (`Proceed with
   installation? [Y/n]` → Invio; conflitti/sostituzioni → di solito
   Invio, in dubbio lasciare aperto e chiedere aiuto), con tempi
   attesi («prima scarica, poi installa»).
6. **Snapshot in parole semplici**: «Copia di sicurezza del sistema
   creata… puoi tornare indietro dal menu di avvio (GRUB)», anche nel
   percorso snap-pac (prima gergo «hook»); riepilogo finale con copia
   salvata, «RIAVVIO CONSIGLIATO… nessun riavvio forzato» oppure «non
   serve riavviare». Se pacman fallisce: «Non riavviare subito: prima
   riprova o usa lo snapshot».
7. **Flatpak per-utente**: `--apply` da root aggiornava solo
   l'installazione di sistema e il controllo preliminare poteva
   dichiarare «già aggiornato» con app utente indietro. Ora controllo
   preliminare e aggiornamento coprono entrambe: le app utente si
   aggiornano come quell'utente (`runuser`, `HOME` sua, da
   `PKEXEC_UID`/`SUDO_UID`). Fallimento di una delle due = esito
   parziale rc 1, con avviso di riavvio comunque mostrato (prima il
   ramo Flatpak-fallito usciva prima del messaggio di riavvio).
8. **`.pacnew`**: elencati (max 10) e spiegati («il computer funziona,
   le tue impostazioni sono rimaste, non devi fare nulla subito»).
9. **Log**: rotazione a 1 MiB in `tushios-update.log.1` (una
   generazione) a inizio apply; `logrotate` non è nella ISO.

Errori comuni già coperti prima e verificati nel codice: rete giù
(rc 7 prima dello snapshot), disco pieno (stop <1 GiB), lock/Discover
(rc 3), snapshot fallito (abort), conflitto pacman (domande a video +
snapshot + rollback-info in caso di fallimento).

Test (2026-12-20, host di sviluppo, root): mock in repo
`scripts/autotest/update-rollback/mock-test.sh` **14 PASS / 0 FAIL**;
welcome `unittest` **35 test OK, 11 GUI saltati** (PyQt6 assente
sull'host: il test GUI doppio-clic con asserzione `--pause` va
rieseguito dove PyQt6 c'è); harness mock ad-hoc per le novità
**8 PASS / 0 FAIL** (niente-da-aggiornare pulito, Flatpak utente come
`nobody` via `runuser` con uid verificato, Flatpak utente fallito
rc 1 + riavvio detto, rotazione log, `.pacnew` spiegato, HUP rc 129,
banner/domande, password annullata con pausa su pty).

Proposte **non** applicate (rischio senza VM o fuori scope pacchetti):

- **Inibire sospensione/spegnimento durante l'apply**
  (`systemd-inhibit`): da provare in VM (interazione con polkit e con
  lo spegnimento da menu); oggi mitigato da banner + trap HUP.
- **Notifica con pulsante «Aggiorna ora»** e **pulsante «Riavvia
  ora»** a fine update: richiedono un demone che resti in ascolto
  sull'azione della notifica; valutare un servizio utente dedicato.
- **Progresso grafico** invece del terminale (PackageKit/Discover):
  le domande di pacman devono restare leggibili; un frontend vero è
  un progetto a sé, non un fix.
- **Merge guidato `.pacnew`** (pacdiff/meld grafico): oggi solo
  spiegato; da valutare con uno strumento già in ISO.
- **Changelog leggibile** nelle notifiche (già nei limiti noti sopra).

Verifiche VM ISO6 per questo delta (sistema installato, oltre al piano
U1/U2/U3 sopra): menu «Aggiorna TushiOS» e welcome aprono Konsole con
spiegazione pre-password; annullo password → messaggio + finestra
aperta; apply completo → finestra resta aperta, esito leggibile;
app Flatpak installata per-utente (da Discover senza password, se
Discover lo fa) risulta aggiornata dopo apply e non dichiara «già
aggiornato» se è l'unica indietro; chiusura Konsole a metà download
(clone) → notifica critica + snapshot `interrotto`; `tushios-update
--version` = 0.1.3.

## S2 Recovery GUI «Ripristina TushiOS» (2026-12-20, per ISO11/v1.1)

Nuovo pacchetto `packages/tushios-recovery` (in `iso/packages.x86_64`,
blocco repo locale): finestra grafica per tornare a una copia di
sicurezza senza terminale — l'equivalente del «Ripristino
configurazione di sistema» di Windows. Prima il rollback grafico era
Btrfs Assistant (potente ma in inglese e tecnico) o il terminale
(`tushios-update --rollback <n>`); ora la strada normale è menu Start →
**«Ripristina TushiOS»**.

### Architettura: riuso, niente logica duplicata

| Pezzo | Dove | Ruolo |
|---|---|---|
| GUI `tushios-recovery` | `/usr/bin/`, PyQt6 | gira **sempre come utente normale** (da root si rifiuta, rc 6); elenco, conferma, avanzamento, esito |
| Helper `tushios-recovery-helper` | `/usr/lib/tushios-recovery/` | unico pezzo root, solo via `pkexec`: `list` (JSON) e `restore <n>` |
| Policy `org.tushios.recovery` | polkit | `auth_admin_keep` in sessione attiva, mai `yes`, niente `allow_gui` |
| `.desktop` «Ripristina TushiOS» | `Categories=System;Settings;` | menu Start e ricerca Impostazioni KDE |

- `restore <n>` **delega a `tushios-update --rollback <n> --yes`**: il
  meccanismo esistente fa già snapshot di sicurezza pre-ripristino,
  sostituzione di `@`, conservazione di `@.pre-rollback-<data>`,
  `/home` intatta (vedi gate `subvol=@` sopra). La GUI non reimplementa
  nulla di privilegiato; l'helper valida `<n>` (intero positivo) e non
  invoca mai una shell. Gli override di test dell'helper sono ignorati
  sotto pkexec (`PKEXEC_UID` presente).
- `list` è privilegiato perché `/.snapshots` è leggibile solo da root;
  con `auth_admin_keep` una sola password copre elenco + ripristino.
  Elenco via `snapper --jsonout -c root list`, ripiego
  `--machine-readable csv` (snapper vecchi).
- Titoli umani dalle descrizioni reali: «Prima dell'aggiornamento del
  20 dicembre» (updater), traduzione dei comandi snap-pac
  (`pacman -Syu` → «Prima di un aggiornamento»), «Copia automatica
  giornaliera» (timeline), descrizioni libere mostrate com'erano.
  ★ e preselezione sulla copia «pre» più recente; la n. 0 (sistema
  attuale) non è mostrata.
- Conferma esplicita prima di tutto (pulsante predefinito «Annulla»):
  programmi/impostazioni tornano indietro, file personali non toccati,
  copia automatica del sistema attuale, riavvio alla fine. Errori in
  italiano semplice (password annullata 126/127, copie non attive su
  non-Btrfs, lock rc 3, non supportato rc 4); dettagli tecnici nel
  riquadro in finestra, mai una shell esposta. A fine ripristino:
  «Riavvia ora» (logind, da utente) o «Riavvia più tardi».
- Integrazione welcome/updater: **non applicata** in questo delta per
  non toccare pacchetti in lavorazione parallela; follow-up documentato
  nel README del pacchetto (scheda welcome «Ripristina il sistema» →
  `tushios-recovery`; rimando da `--rollback-info`).

### Test (2026-12-20, host di sviluppo)

- `packages/tushios-recovery/tests/test_recovery.py`: **26 test OK**
  (unittest, niente PyQt6/root/snapper veri): titoli umani per tutte le
  descrizioni reali (updater pre/post riuscito/fallito, pre-rollback,
  snap-pac -Syu/-S/-R, timeline, libere), date italiane
  oggi/ieri/giorno+mese/anno, esclusione n. 0, ★ solo sulla pre più
  recente, parsing output helper, testo di conferma completo, errori
  umani e mapping rc; helper vero con mock: list JSON e fallback CSV
  (virgola nella descrizione), config assente rc 4, snapper rotto rc 1
  con dettaglio, restore delega `--rollback 42 --yes`, numeri invalidi
  (`0`, `-1`, `42;rm`, …) rc 2 senza mai eseguire, rc propagato,
  override di test ignorati sotto `PKEXEC_UID`, uso errato; packaging
  (desktop italiano `Terminal=false`, policy `auth_admin_keep` senza
  `yes`, GUI mai root/`shell=True` assente).
- GUI smoke con PyQt6 reale (venv in `/tmp`, `QT_QPA_PLATFORM=offscreen`,
  modalità `--demo`): finestra aperta, 4 copie elencate con titoli/data,
  consigliata preselezionata, click «Ripristina» apre la conferma con
  il testo completo, ricarica elenco ok. Screenshot:
  `docs/screenshots/recovery-main.png`,
  `docs/screenshots/recovery-confirm.png` (dati demo, dichiarati in
  finestra).
- `bash -n PKGBUILD`, sha256 di `source=()` verificati, policy XML
  ben formata (corretta una `--` illegale in commento XML beccata in
  verifica). `makepkg` non disponibile sull'host: build pacchetto da
  verificare con `scripts/repo.sh` alla prossima build ISO11.

### Gate KVM/hardware (non ancora provato, onesto)

Il ripristino vero end-to-end resta gate VM su sistema installato
Btrfs (stessa VM del piano U1/R1 sopra): installare il pacchetto,
aprire «Ripristina TushiOS» dal menu, password polkit una volta sola,
elenco con le copie reali di snapper (verificare formato `--jsonout`
della versione snapper in ISO), ripristino della copia pre-update,
riavvio, marker/dummy tornato indietro, `/home` intatta, copia
pre-ripristino presente nell'elenco al secondo giro; annullo password
→ messaggio pulito; sistema ext4 → «copie automatiche non attive».
Finché quel gate non passa, S2 è «implementata e testata con mock +
smoke GUI», non «validata su sistema vero».
