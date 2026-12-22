# tushios-recovery — Ripristina TushiOS

Finestra grafica per tornare a una copia di sicurezza (snapshot Btrfs)
**senza terminale**, pensata per chi arriva da Windows: è l'equivalente
del «Ripristino configurazione di sistema». Menu Start →
**«Ripristina TushiOS»**.

Documento di sistema (flusso, meccanica, test, gate VM):
`docs/UPDATE-ROLLBACK.md`, sezione «S2 Recovery GUI».

Secondo flusso nella stessa finestra, **«Ripristina il desktop»**:
barra/menu Start/tema incasinati → backup timestamped delle config
KDE dell'utente + reset del layout stile Windows 11 da `/etc/skel`,
con «Recupera il desktop precedente» per rimettere il backup.
Documento: `docs/KDE-RESET.md`. Logica separata e testabile senza
GUI in `tushios_kde_reset.py`; tutto da utente normale, **mai root
né pkexec** (sono file dell'utente).

## Come si presenta all'utente

1. Spiegazione in italiano semplice + pulsante «Mostra le copie di
   sicurezza» (la password di amministratore viene chiesta solo allora,
   non all'apertura).
2. Elenco delle copie con titolo umano («Prima dell'aggiornamento del
   20 dicembre»), data/ora e ★ sulla copia consigliata (la più recente
   «prima dell'aggiornamento»). La copia n. 0 (sistema attuale) non
   viene mostrata.
3. «Ripristina questa copia» → conferma chiara: programmi/impostazioni
   tornano indietro, **file personali non toccati**, copia di sicurezza
   automatica del sistema attuale prima di iniziare, riavvio alla fine.
   Il pulsante predefinito è «Annulla».
4. Avanzamento in finestra (dettagli tecnici a fine lavoro), esito
   leggibile, pulsante «Riavvia ora» / «Riavvia più tardi».
5. Errori in italiano semplice: password annullata, copie non attive
   (disco non Btrfs), operazione già in corso, ripristino fallito
   (mai «a metà in silenzio»).

## Architettura e sicurezza

| Pezzo | Installato come | Ruolo |
|---|---|---|
| `tushios-recovery.py` | `/usr/bin/tushios-recovery` | GUI PyQt6, **sempre utente normale** (da root si rifiuta) |
| `tushios_kde_reset.py` | `/usr/lib/tushios-recovery/tushios_kde_reset.py` | logica reset desktop (backup/reset/recupero), utente normale, nessun privilegio |
| `files/tushios-recovery-helper` | `/usr/lib/tushios-recovery/tushios-recovery-helper` | unico pezzo root, solo via `pkexec`: `list` (JSON) e `restore <n>` |
| `files/org.tushios.recovery.policy` | `/usr/share/polkit-1/actions/` | `auth_admin_keep`, mai `yes`, niente `allow_gui` |
| `tushios-recovery.desktop` | `/usr/share/applications/` | voce di menu «Ripristina TushiOS» (System;Settings) |

- **Nessuna logica di rollback duplicata**: `restore <n>` delega a
  `tushios-update --rollback <n> --yes`, il meccanismo esistente
  dell'updater (snapshot di sicurezza pre-ripristino, sostituzione del
  subvolume `@`, vecchio sistema in `@.pre-rollback-<data>`, `/home`
  intatta; mai `snapper rollback` da solo, vedi gate `subvol=@` in
  `docs/UPDATE-ROLLBACK.md`).
- L'helper valida `<n>` come intero positivo (solo cifre ASCII,
  1–999999) prima di qualunque esecuzione; nessuna shell viene mai
  invocata, né dalla GUI né dall'helper, e i binari chiamati da root
  (snapper, tushios-update) e dalla GUI (pkexec, systemctl) sono
  percorsi assoluti, mai cercati nel `PATH`. Gli override di test
  dell'helper (`TUSHIOS_RECOVERY_TEST=1` + percorsi mock) sono
  ignorati quando `PKEXEC_UID` o `SUDO_UID` sono presenti, cioè nel
  percorso vero via pkexec/sudo (anche `sudo -E`).
- Prima di delegare il ripristino, l'helper verifica che `/home`
  stia su un mount separato dalla radice (subvolume `@home` o altra
  partizione): se stesse dentro `@`, sostituire `@` toccherebbe i
  file personali, quindi rifiuta (rc 5) senza modificare nulla.
  `list` su radice non Btrfs (ext4) risponde subito `not-btrfs`
  (rc 4), anche con una config snapper residua.
- Mentre il ripristino gira, la finestra non si può chiudere (X
  ignorata, pulsanti disabilitati): chiuderla ucciderebbe
  helper/updater anche a metà sostituzione del sistema. Un crash
  del processo helper non viene mai scambiato per un successo.
- `list` serve privilegiato perché `/.snapshots` è leggibile solo da
  root. Con `auth_admin_keep` la password dell'elenco copre anche il
  ripristino subito dopo: una password per tutto il flusso.
- Elenco via `snapper --jsonout -c root list`, ripiego
  `--machine-readable csv` per snapper vecchi.

## Integrazione

- **Menu Start / Impostazioni**: la voce desktop è in
  `Categories=System;Settings;`, quindi compare nel menu e nella
  ricerca delle Impostazioni KDE.
- **Welcome** (follow-up, non ancora applicato per non toccare il
  pacchetto welcome in parallelo ad altri lavori): aggiungere una
  scheda «Ripristina il sistema» che lancia `tushios-recovery`
  (come la scheda «Aggiorna il sistema» lancia `tushios-update`),
  con optdepend `tushios-recovery` in `packages/tushios-welcome`.
- **Updater**: nessun cambio necessario; gli errori di
  `tushios-update --apply` possono in futuro rimandare a
  «Ripristina TushiOS» nel menu invece che a `--rollback-info`.

## Prova senza rischi

```bash
tushios-recovery --demo    # copie di esempio, nessun pkexec, nessuna modifica
tushios-recovery --check   # verifica helper/pkexec senza GUI
python3 -m unittest discover -s packages/tushios-recovery/tests -v
```

## Costruzione

Pacchetto locale del monorepo, sorgenti in `source=()` con sha256
reali (helper/policy in `./files/`, mai `./src/`):

```bash
cd packages/tushios-recovery
makepkg -f --nodeps   # in pratica: scripts/repo.sh dalla root
```
