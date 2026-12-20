# Test installazione completa in QEMU (workstream H1)

Supporto host per eseguire senza improvvisazione il test di installazione
Calamares (T-INS-01/T-INS-04 di `docs/TEST-PLAN.md`) su questo host:
QEMU TCG senza KVM, guest UEFI 3072 MB RAM file-backed, disco qcow2
20 GB (caso minimo) o 60 GB. **Procedura completa, tempi TCG, criteri
PASS/FAIL e piano B: `docs/INSTALL-TEST-PLAN.md`.**

| File | Ruolo |
|---|---|
| `make-disk.sh` | Crea il disco qcow2 vuoto (`--size 20\|60`, mai sovrascrive senza `--force`) |
| `run-install.sh` | Fase 1: ISO live + disco, `-no-reboot` (uscita QEMU = installazione finita) |
| `run-disk.sh` | Fase 2: boot dal disco installato, senza ISO, stessa run-dir/OVMF_VARS |
| `monitor.py` | Screenshot/tasti/digitazione/click via monitor HMP (`shot`, `key`, `type`, `click`, `info`, `quit`) |
| `lib.sh` | Comune: OVMF pflash, RAM file-backed, guard anti-QEMU-concorrente |
| `apply-test-config.sh` | **Guest live, root**: applica la config Calamares di test (livello 2) prima di lanciare l'installer |
| `test-config/settings.conf` | Sequenza ridotta welcome→partition→users→finished, `prompt-install: false` (mai in ISO di rilascio) |

Sequenza tipo (dettagli e attese nel piano §4–§7):

```sh
# 0. gate: nessun altro QEMU/build in corso, ISO con SHA256 registrato
scripts/autotest/install/make-disk.sh --size 20 --out out/qemu-runs/install-20/disk.qcow2
scripts/autotest/install/run-install.sh --iso out/tushios-<data>-x86_64.iso \
    --disk out/qemu-runs/install-20/disk.qcow2 --run-dir out/qemu-runs/install-20
# ... Calamares guidato da screenshot (monitor.py shot/key/type), ~1-2 h TCG ...
# QEMU esce da solo al riavvio finale (-no-reboot): installazione finita.
scripts/autotest/install/run-disk.sh \
    --disk out/qemu-runs/install-20/disk.qcow2 --run-dir out/qemu-runs/install-20
# ... login SDDM tester, autotest --mode installed, snapshot, riavvio GRUB ...
scripts/autotest/install/monitor.py --run-dir out/qemu-runs/install-20 quit
rm out/qemu-runs/install-20/guest-ram.bin
```

Utente/password di test, partizionamento atteso e verifiche: piano §3, §7.
Gli script rifiutano di partire con un altro QEMU vivo (contesa CPU/RAM
su host TCG): `--allow-concurrent` solo consapevolmente.
