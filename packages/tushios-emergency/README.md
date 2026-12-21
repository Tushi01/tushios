# tushios-emergency — TushiOS Emergenza

Finestra grafica (e CLI) italiana per riparare dalla **live USB**
un'installazione TushiOS che non si avvia più, senza terminale:
rileva le installazioni sui dischi e offre rollback a una copia di
sicurezza, riparazione dell'avvio GRUB e reset del desktop KDE.

Documento di sistema (flusso, sicurezza, integrazione ISO, gate
hardware): `docs/EMERGENCY-MODE.md`.

## Come si presenta all'utente

1. «Cerca installazioni»: elenca le installazioni TushiOS trovate
   (nome, computer, disco, copie disponibili, utenti). I dischi
   cifrati LUKS compaiono da sbloccare con la loro passphrase.
2. Per l'installazione scelta:
   - **Mostra copie di sicurezza → Ripristina questa copia**
     (solo Btrfs): conferma chiara, file personali intatti, copia
     del sistema attuale conservata, riavvio senza chiavetta.
   - **Ripara l'avvio (GRUB)**: reinstalla GRUB e rigenera il menu
     (Windows in dual boot rilevato di nuovo).
   - **Reimposta desktop KDE**: layout come appena installato,
     impostazioni precedenti spostate in una cartella di backup
     nella home, mai cancellate.
3. Ogni azione chiede conferma (pulsante predefinito «Annulla»);
   errori in italiano semplice, dettagli tecnici nel riquadro log.

## Architettura e sicurezza

| Pezzo | Installato come | Ruolo |
|---|---|---|
| `tushios-emergency.py` | `/usr/bin/tushios-emergency` | GUI PyQt6 + CLI, **sempre utente normale** (GUI da root si rifiuta) |
| `emergency_core.py` | `/usr/lib/tushios-emergency/` | logica pura: parsing, validazione, costruzione comandi argv |
| `files/tushios-emergency-helper` | `/usr/lib/tushios-emergency/tushios-emergency-helper` | unico pezzo root, solo via `pkexec` |
| `files/org.tushios.emergency.policy` | `/usr/share/polkit-1/actions/` | `auth_admin_keep`, mai `yes`, niente `allow_gui` |
| `tushios-emergency.desktop` | `/usr/share/applications/` | voce di menu «TushiOS Emergenza» |

- **Nessuna logica di rollback duplicata**: il rollback monta
  l'installazione (`@`, `@home`, `@snapshots`, `@var_log`, ESP da
  fstab) ed esegue in chroot il suo `tushios-update --rollback <n>
  --yes` — snapshot di sicurezza, sostituzione di `@`, vecchio
  sistema in `@.pre-rollback-*`, `/home` intatta. Se nell'installazione
  manca `tushios-update`, si rifiuta invece di improvvisare.
- **Niente shell, mai**: comandi solo come argv costruiti da
  `emergency_core`. Il device deve avere forma pulita **e** comparire
  nell'elenco `lsblk` corrente come candidato; il disco della live è
  escluso; un disco già montato altrove non viene scritto.
- Conferma esplicita obbligatoria anche nell'helper (token
  `RIPRISTINA`/`RIPARA`/`REIMPOSTA`), non solo nella GUI.
- Passphrase LUKS solo via stdin verso `cryptsetup --key-file -`,
  mai in argv.
- Reset KDE: elenco chiuso di file di configurazione, spostati (mai
  cancellati, symlink mai seguiti) in
  `~/.config/tushios-emergency-backup-<data>/`, poi ricopiati da
  `/etc/skel` dell'installazione dove presenti.
- Override di test dell'helper (`TUSHIOS_EMERGENCY_TEST=1` + mock)
  ignorati quando `PKEXEC_UID` è presente (percorso vero pkexec).

## Riga di comando

```bash
tushios-emergency scan
tushios-emergency unlock /dev/sdc1          # disco cifrato LUKS
tushios-emergency snapshots /dev/sda2
tushios-emergency rollback /dev/sda2 42 --dry-run   # piano, no modifiche
tushios-emergency rollback /dev/sda2 42     # chiede di scrivere RIPRISTINA
tushios-emergency grub-repair /dev/sda2
tushios-emergency kde-reset /dev/sda2 tushi
tushios-emergency --demo                    # finestra con dati finti
tushios-emergency --check
```

## Test

```bash
python3 -m unittest discover -s packages/tushios-emergency/tests -v
```

Unit/mock su host (fixture lsblk/mount/chroot/cryptsetup): nessun
disco vero toccato. Il gate su VM/hardware (boot rotto vero, LUKS,
dual-boot) è in `docs/EMERGENCY-MODE.md` e **non** è ancora passato.

## Costruzione

Pacchetto locale del monorepo, sorgenti in `source=()` con sha256
reali (helper/policy in `./files/`, mai `./src/`):

```bash
cd packages/tushios-emergency
makepkg -f --nodeps   # in pratica: scripts/repo.sh dalla root
```

## Scopribilità

Icona propria `tushios-emergency` (squircle TushiOS + salvagente,
`hicolor/scalable/apps`), scheda «Il PC installato non si avvia?»
nella welcome live e voce nel Centro di controllo (Recovery):
chi ha un sistema rotto la trova senza cercare nel menu.
