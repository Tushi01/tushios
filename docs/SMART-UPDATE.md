# Smart Update (I1) — aggiornamenti guidati TushiOS

Evoluzione di `tushios-updater` (0.3.0 da ISO13 G4): l'aggiornamento non è più solo
«snapshot + `pacman -Syu`», ma un flusso verificato prima e dopo, con
esito in italiano umano e strada di ripristino assistita. Per chi arriva
da Windows deve sembrare Windows Update fatto bene: controllo, copia di
sicurezza, installazione, verifica, e se qualcosa non va un pulsante
**Ripristina** — mai un aggiornamento parziale, mai un successo dichiarato
senza aver guardato.

Codice: `packages/tushios-updater/files/tushios-update` (bash, unico
script). Dettaglio pacchetto: `packages/tushios-updater/README.md`.
Rollback meccanismo: `docs/UPDATE-ROLLBACK.md` e pacchetto
`tushios-recovery` (GUI «Ripristina TushiOS»).

## Flusso

```text
--check (timer utente, solo notifica)
  checkupdates (db temporaneo, sistema intatto) + flatpak remote-ls
  └─ verifica preventiva informativa (non blocca, codici 0/5/7 invariati)
     pacchetti critici · rete · lock pacman · spazio · snapshot disponibile
  └─ notifica italiana (segnala i critici; dedupe 24 h)

--apply (menu «Aggiorna TushiOS», pkexec)
  1. lock unico updater; lock pacman presente → stop (rc 3, sistema intatto)
  2. elenco preliminare checkupdates: rete giù → stop (rc 7);
     niente da aggiornare (sistema + Flatpak) → esci pulito, no snapshot
  3. verifica preventiva (cancello):
       pacchetti critici kernel/systemd/Plasma segnalati (non bloccano)
       rete/repository · lock pacman · spazio disco (<~1 GiB → stop rc 1)
       snapshot disponibile? configurato ma rotto → stop rc 1;
       non disponibile (ext4/no snapper) → avviso chiaro, si prosegue
  4. snapshot automatico pre (snapper manuale o hook snap-pac validato;
     se atteso e fallisce → stop, sistema intatto)
  5. fotografia di partenza: servizi già in errore, servizi chiave,
     snapshot esistenti, versioni kernel/systemd/KDE
  6. pacman -Syu COMPLETO (mai -Sy da solo, mai parziale) + flatpak update
     (sistema e utente invocante)
  7. verifica post-aggiornamento (sotto)
  8. snapshot post con esito in descrizione
     (riuscito | fallito | interrotto | con-problemi), voci GRUB verificate
  9. esito italiano: completato / riavvio consigliato / parziale Flatpak /
     problemi con azione «Ripristina» (rc 8)
```

`--force` salta solo l'elenco preliminare (punto 2), mai lock, spazio,
snapshot o verifiche. `--yes` passa `--noconfirm` a pacman e disattiva il
prompt «Ripristina» in finestra (resta la notifica con pulsante).

## Verifica preventiva

| Controllo | In `--check` | In `--apply` |
|---|---|---|
| Pacchetti critici (`linux*`, `systemd*`, `plasma-*`, `kwin*`, `sddm`) | segnalati + notifica | segnalati, riavvio consigliato dopo |
| Rete/repository (`checkupdates`) | fallita = rc 7, mai «aggiornato» | irraggiungibili = stop rc 7 prima dello snapshot |
| Lock pacman (`db.lck`) | avviso | stop rc 3, sistema intatto |
| Spazio disco su `/` | avviso se <3 GiB, forte se <1 GiB | <1 GiB stop rc 1; 1–3 GiB avviso |
| Snapshot disponibile (Btrfs + snapper) | stato e motivo in italiano | configurato ma rotto = stop rc 1; assente = avviso e prosegue |

Segnalare i critici senza bloccarli è una scelta: su una rolling bloccare
kernel/Plasma finché l'utente non «approva» lascerebbe il sistema indietro
su tutto il resto (aggiornamenti parziali vietati) e indietro sulle patch
di sicurezza. L'utente viene informato prima, la copia di sicurezza è
automatica, il riavvio è consigliato dopo.

Senza Btrfs/snapper si prosegue con avviso (chi ha scelto ext4 non deve
restare senza aggiornamenti), ma l'esito lo ripete: nessuna copia di
sicurezza per questo aggiornamento.

## Verifica post-aggiornamento

Prima di dichiarare successo, in quest'ordine:

1. **`systemctl --failed`** — allarme solo per i servizi **nuovi** in
   errore. Quelli già rotti prima dell'aggiornamento (fotografia al
   punto 5) sono riportati come preesistenti: altrimenti ogni macchina
   con un servizio rotto da mesi riceverebbe un allarme «Ripristina» a
   ogni aggiornamento riuscito, e l'utente imparerebbe a ignorarlo.
2. **Servizi chiave peggiorati**: schermata di accesso (`sddm`), rete
   (`NetworkManager`), `polkit`, `systemd-logind`. Unità non installate
   ignorate; conta solo il peggioramento rispetto a prima (era attivo e
   ora non lo è, o è entrato in `failed`).
3. **Coerenza ambiente grafico**: `plasma-desktop`, `plasma-workspace`,
   `kwin`, `sddm` presenti; Plasma allineato alla stessa versione
   upstream (un disallineamento è la firma di un aggiornamento parziale
   o interrotto). Più **`pacman -Dk`** (coerenza database pacchetti).
4. **Snapshot presente davvero**: directory dello snapshot pre sul disco,
   oppure con `snap-pac` uno snapshot nuovo rispetto a prima di pacman
   (l'hook potrebbe fallire in silenzio: la promessa non basta).

La verifica **non ripara nulla da sola**: niente riavvii di servizi
indovinati, niente reinstallazioni parziali. Su Arch una riparazione
automatica sbagliata fa più danno di un allarme chiaro con la strada per
tornare indietro.

Ogni chiamata a `systemctl` ha un tetto di 15 s (`timeout`): un dbus in
difficoltà dopo l'aggiornamento non deve appendere la verifica per sempre.

## Problemi: esito italiano e azione «Ripristina»

Se la verifica trova problemi (rc **8**), se `pacman` fallisce (rc 1) o se
l'aggiornamento viene interrotto (Ctrl-C/SIGTERM/finestra chiusa), l'esito
elenca i problemi in italiano semplice e offre l'azione **«Ripristina»**:

- finestra interattiva → prompt «Scrivi R e premi Invio» che apre la GUI
  `tushios-recovery` («Ripristina TushiOS»);
- altrimenti (automazione, `--yes`, interruzione, finestra chiusa) →
  notifica desktop critica con **pulsante Ripristina** (`notify-send
  --action`, valido ~5 minuti); premendolo si apre la stessa GUI;
- se `tushios-recovery` non è installato → istruzioni GRUB e
  `tushios-update --rollback-info`, nessuna finta azione.

La GUI viene aperta **come utente normale** (si rifiuta da root,
giustamente: la password la chiede pkexec al suo helper) e **scollegata
dal lock dell'updater**: il descrittore del flock viene chiuso nel
processo figlio, altrimenti la GUI eredita il lock e il suo ripristino
(`tushios-update --rollback`, usato da recovery) lo troverebbe occupato
proprio dall'updater che l'ha lanciata. Per lo stesso motivo l'updater non
aspetta che la GUI chiuda. Display/Wayland/D-Bus dell'utente vengono
ricavati dai socket della sua sessione (`/run/user/<uid>/…`), perché
l'ambiente di root via pkexec non li contiene.

Il ripristino vero resta quello esistente e testato: snapshot di sicurezza
pre-ripristino, sostituzione del subvolume `@`, vecchio sistema conservato
come `@.pre-rollback-*`, `/home` intatta. Smart Update non duplica nulla:
collega l'esito alla recovery.

## Report persistente e cronologia (ISO13 G4)

A fine `--check`/`--apply` (anche interruzione) viene scritto un report
JSON in `~/.local/state/tushios-update/last-report.json` dell'utente
invocante, con cronologia `history.jsonl` (tetto 100 eventi): data, esito
macchina (`aggiornato`, `aggiornamenti-disponibili`, `riuscito`,
`installato-con-problemi`, `interrotto`, …), rc, conteggi pacchetti/Flatpak,
critici, snapshot pre/post, problemi post, riavvio consigliato, `.pacnew`.
Scrittura atomica (temporaneo+rename), mai attraverso symlink, proprietà
dell'utente anche quando scrive il processo root elevato; best effort: un
report mancato non fa mai fallire controllo o aggiornamento.
`tushios-update --report` lo mostra in italiano, `--report-json` in JSON
(contratto del Centro di controllo); assente = "sconosciuto".
Manutenzione (orfani/cache/mirror/servizi/spazio) è **sola lettura** nel
Centro di controllo (`tushios-welcome --maintenance`): nessuna pulizia
automatica, mai dentro `--apply`, mai parziale, mai senza consenso.
Guardia privilegi: sotto pkexec/sudo gli override `TUSHIOS_UPDATE_*` dei
test sono ignorati nel codice (audit B §3.1).

## Compatibilità CLI

Invariata per chi già chiama lo script (recovery, welcome, timer, alias):

- modalità `--check` / `--apply` / `--rollback-info` / `--rollback <n>`,
  opzioni `--dry-run` / `--notify` / `--yes` / `--force` / `--pause`;
- codici di uscita storici invariati (0, 1, 2, 3, 4, 5, 6, 7,
  129/130/143); **nuovo solo 8** = aggiornamento installato ma verifica
  post con problemi (prima questo caso non esisteva: usciva 0);
- `tushios-recovery` continua a delegare a `tushios-update --rollback
  <n> --yes`; il timer continua a usare `--check --notify`
  (`SuccessExitStatus=3 5 7` resta corretto).

## Test

Mock eseguibili su host (nessun pacman/snapper/systemd vero toccato;
strumenti finti in PATH, stato su file, invocazioni registrate):

```bash
python3 -m unittest discover -s packages/tushios-updater/tests -v
```

18 test: preventiva in `--check` (critici, spazio, lock, snapshot assente,
rete giù), `--apply` felice con snapshot pre/post e verifica post,
servizio già rotto prima non imputato, problemi post con prompt
«Ripristina» e con pulsante in notifica (in entrambi i casi la GUI mock
parte e **non** eredita il fd del lock), recovery assente, pacman fallito,
cancelli preventivi (spazio/rete/lock/snapshot rotto bloccano prima di
pacman), ext4 senza snapshot, `snap-pac` con e senza snapshot nuovo,
già aggiornato senza snapshot inutile, compatibilità CLI. Ogni test
verifica anche la regola d'oro dal log del mock: mai `-Sy` senza `-u`.

## Limiti e gate hardware/VM

Non dimostrato dai mock, da validare su sistema installato (KVM/hardware)
prima di dichiarare I1 chiuso:

- **Aggiornamento reale** con pacchetti critici veri (kernel/Plasma/
  systemd) su installazione Btrfs+snapper+`snap-pac`: snapshot pre/post
  reali, voci GRUB rigenerate, riavvio nel nuovo kernel/desktop.
- **Verifica post su systemd vero**: `systemctl --failed`/`is-active`/
  `is-enabled` reali (alias `sddm`, servizi statici), `pacman -Dk` reale
  (codice di uscita e output su database sano e su database con errori
  indotti), tempi su disco lento/4 GB RAM.
- **Azione Ripristina end-to-end**: notifica con pulsante su Plasma vero
  (supporto azioni di `notify-send`/KDE, scadenza), apertura GUI come
  utente da processo root via pkexec (socket Wayland/X11/D-Bus reali),
  ripristino completo dallo snapshot pre-update e riavvio.
- **Finestra avanzamento**: «Aggiorna TushiOS» mostra ancora una finestra
  terminale con testi umani (scelta storica: le domande di pacman vanno
  lette). Zero terminale esposto in senso stretto richiede una GUI di
  aggiornamento dedicata che guidi pacman senza nasconderne le domande:
  fuori da questo workstream, da valutare come evoluzione welcome/updater.
- Spazio su Btrfs: `df` è approssimativo con snapshot/compressione; le
  soglie 1/3 GiB sono euristiche da tarare sul campo.
