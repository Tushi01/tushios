# Evidenze di test TushiOS

Qui finiscono le prove delle run di test in VM: log seriali con
l'output dell'autotest (`scripts/autotest/`), screenshot QEMU e
riepiloghi. Il report che le cita è `docs/TEST-REPORT.md`; il piano è
`docs/TEST-PLAN.md`; i limiti dell'host QEMU/TCG sono in
`docs/QEMU-HOST.md`.

Cartelle esistenti non di run VM: `branding/` e `welcome/` (anteprime
visive dei workstream grafici). Non mescolarle con le run.

## Struttura di una run

Una cartella per run, nome:

```
docs/test-evidence/<YYYY-MM-DD>_<HHMM>_<matrice>_<live|installed>_<uefi|bios>/
  es. docs/test-evidence/2026-12-20_1530_M1_live_uefi/
```

Matrice = M1…M6 da TEST-PLAN §1. Se la stessa run copre installazione
e riavvio da disco, due cartelle (`_live_` e `_installed_`) o una con
suffisso dichiarato nel report: l'importante è che `serial.log` e
screenshot di live e installato non si confondano.

Contenuto atteso:

| File | Da dove | Obbligatorio |
|---|---|---|
| `serial.log` | output seriale QEMU (`boot-test.sh --out`, vedi QEMU-HOST §5) | sì, se l'autotest è girato |
| `summary.md` | `python3 scripts/autotest/parse-autotest-log.py serial.log > summary.md` | sì |
| `shot-*.png` | screendump monitor convertiti (boot-test.sh) | sì: desktop, SDDM, eventuali errori |
| `command.txt` | comando QEMU esatto (boot-test.sh lo scrive) | sì |
| `iso.txt` | nome file ISO + SHA256 + commit/build di provenienza | sì |
| `notes.md` | contesto: carico host, RAM libera prima del run, sorprese | consigliato |
| `autotest.log` | log su file dal guest, se recuperato (in live è tmpfs: la seriale è la copia durevole) | se disponibile |

## Regole

- **Evidenza vera o niente**: mai ricostruire un log a mano, mai
  ritoccare un PASS/FAIL. Se un controllo è stato rieseguito, tenere
  entrambi i log (`serial.log`, `serial-2.log`) e spiegare in
  `notes.md` / nel report.
- **Niente binari pesanti**: dischi qcow2, ISO, `OVMF_VARS.fd`, PPM
  grezzi (~3 MB l'uno in UEFI) restano fuori dal repo. Screenshot solo
  PNG, solo quelli significativi (desktop raggiunto, greeter, errore,
  menu GRUB snapshot), non la sequenza completa ogni 30 s.
- **Niente segreti**: password (anche di test, se riusate altrove),
  chiavi Wi-Fi copiate da NetworkManager, token. Il log autotest non
  ne contiene per costruzione; controllare comunque `serial.log`
  prima di committare (cmdline, hostname, IP NAT sono ok).
- **Contesto sempre**: una misura senza accel (TCG/KVM), RAM guest e
  firmware non è confrontabile con nulla. `command.txt` + `iso.txt`
  coprono quasi tutto; il resto va in `notes.md`.
- **Collegamento al report**: ogni run qui ha una riga in
  `docs/TEST-REPORT.md` §3 e gli esiti nelle tabelle §4–§6 rimandano
  a questa cartella. Una cartella senza riga nel report è lavoro perso;
  una riga senza cartella è un'affermazione senza prova.

## Generare il riepilogo

```sh
python3 scripts/autotest/parse-autotest-log.py \
  docs/test-evidence/<run>/serial.log \
  > docs/test-evidence/<run>/summary.md
echo "exit=$?"   # 0=PASS 1=FAIL 2=nessun blocco autotest nel log
```

Exit 2 significa che nel log non c'è un blocco
`TUSHIOS-AUTOTEST-BEGIN…END` completo: boot non arrivato
all'autotest, seriale non collegata (`console=ttyS0` mancante nella
voce di test) o run interrotto. È un esito da registrare nel report
come BLOCCATO con la causa, non da nascondere: allegare comunque
`serial.log` e l'ultimo screenshot.
