# Script TushiOS

Script di build, test e rilascio della ISO TushiOS (Arch Linux + archiso,
KDE Plasma in stile Windows 11; vedi `docs/NOTION-SPEC.md`).
Tutti gli script sono bash con `set -euo pipefail`, messaggi in italiano e
aiuto con `--help`. Vanno lanciati dalla root del repository (funzionano
anche da altre directory: la root viene rilevata dallo script stesso).

## Flusso completo

```bash
# 0. Una tantum: chiave di firma (fuori dal repo, backup offline)
scripts/gen-gpg-key.sh
export TUSHIOS_GPG_KEY=<fingerprint stampato dallo script>

# 1. Pacchetti TushiOS -> repository locale [tushios]
scripts/repo.sh --sign

# 2. ISO dal profilo archiso in iso/
scripts/build.sh --clean            # --low-priority se la macchina è occupata

# 3. Test in QEMU (matrice spec: UEFI/BIOS, 4/8 GiB RAM, disco 20/60 GiB)
scripts/test-vm.sh                  # UEFI, 4 GiB, disco 20 GiB
scripts/test-vm.sh --bios --ram 8 --disk 60
scripts/run-unit-tests.sh           # unit di tutti i pacchetti tushios-*

# 4. Artefatti di rilascio: checksum, firma, note (nessuna pubblicazione)
scripts/release.sh --sign           # default versione: v0.1-alpha
scripts/release-report.py           # report dai dati: SHA/byte/pkg/test/hardware
```

## Gli script

### `lib/common.sh`
Libreria condivisa (da "sourciare", non eseguire): `log`/`warn`/`err`/`die`,
`check_cmd`/`have_cmd`, rilevamento della root del repo (`REPO_ROOT`),
wrapper `nice -n 19` (+ `ionice` idle se presente), controllo RAM/disco,
ricerca dell'ISO più recente e rilancio nel chroot `.build-env/archroot`.

### `build.sh`
Controlla le dipendenze, avvisa se RAM libera (< 4 GiB) o disco (< 15 GiB)
sono bassi, verifica il **repo locale `[tushios]`** e poi lancia
`mkarchiso -v -w <workdir> -o <out> iso/` (con `sudo` se non sei root);
alla fine elenca le ISO in `out/` con SHA256.

Pre-flight repo locale: i pacchetti richiesti da `iso/packages.x86_64`
per cui esiste un PKGBUILD in `packages/` (oggi `calamares` +
`tushios-*`) devono esistere in `repo/` con `repo/tushios.db.tar.gz`.
Se mancano, `build.sh` li costruisce prima con `scripts/repo.sh`
(calamares per primo) oppure — con `--skip-repo-build` — si ferma con
un errore chiaro. Inoltre legge il `Server=file://...` della sezione
`[tushios]` in `iso/pacman.conf` e garantisce che quel percorso esista
nell'ambiente di build: nel chroot tramite bind-mount
(`/mnt/tushios/repo` e `/repo`), su Arch nativa creando il symlink di
sistema verso `repo/` se manca.

- `--clean` cancella prima la workdir (con protezioni anti-cancellazione
  accidentale di percorsi generici/critici).
- `--out DIR`, `--workdir DIR`, `--profile DIR` per percorsi alternativi
  (relativi = rispetto alla root del repo). Nel chroot: profilo
  `/mnt/tushios/iso`, output `/mnt/tushios/out`, workdir sempre
  `/root/work` (fuori dal repo bindato, come `.build-env/build-iso.sh`).
- `--low-priority` build a bassa priorità CPU/IO (`nice -n 19`).
- `--skip-repo-build` non costruire i pacchetti locali mancanti (errore).
- `--no-chroot` disabilita il rilancio nel chroot (vedi sotto).
- `--dry-run` mostra tutto il piano (repo locale, mount del chroot,
  comando mkarchiso) senza costruire nulla.
- Identità di build univoca: build-id `YYYY.MM.DD-HHMMSS-<commit>[-dirty]`
  (override `--build-id`/`TUSHIOS_BUILD_ID`) diventa `iso_version`, la
  ISO si chiama `tushios-<build-id>-x86_64.iso` — mai omonima di
  un'altra build dello stesso giorno — e accanto nasce
  `<iso>.manifest.txt` (build_id/commit/data/byte/SHA256). Il build-id
  è calcolato sull'host e passato nel chroot via env.

### `repo.sh`
Costruisce con `makepkg` ogni pacchetto in `packages/*/` (directory con
`PKGBUILD`), copia i `*.pkg.tar.*` in `repo/` rimuovendo le versioni
precedenti dello stesso pacchetto, e rigenera da zero il database:
`repo-add repo/tushios.db.tar.gz repo/*.pkg.tar.zst`
(`repo-add` è nel pacchetto `pacman`).

Ordine e argomenti makepkg:

- **`calamares` per primo** (`tushios-calamares-config` dipende da lui e
  Calamares non è nei repo ufficiali Arch: lo pacchettizziamo noi).
- Pacchetti **con `makedepends`** (calamares): `makepkg -s --noconfirm`,
  così le makedepends (cmake, extra-cmake-modules, ninja, qt6-tools,
  polkit-qt6, …) vengono installate prima di compilare. `-s` usa
  `sudo pacman`: nel chroot l'utente `builder` ha sudo senza password;
  su Arch nativa può chiedere la password sudo. (Alternativa:
  preinstallare le makedepends nel chroot; `-s` tiene la lista nel
  PKGBUILD, quindi è la via scelta.)
- Pacchetti **senza `makedepends`** (`tushios-*`, `arch=('any')`, soli
  file/script): `makepkg --nodeps`, così le dipendenze runtime
  (python-pyqt6, flatpak, calamares…) non vengono installate nel chroot
  di build; le risolve pacman in fase di installazione ISO.
- Ogni pacchetto viene buildato in una **copia temporanea** fuori dal
  repo: `src/`/`pkg/` di makepkg non sporcano il working tree.

- `--sign` firma pacchetti e database con la chiave in `TUSHIOS_GPG_KEY`
  (solo l'identificativo: la chiave privata non sta mai nel repo **né
  nel chroot**, quindi `--sign` funziona solo su host Arch).
- `--no-build` salta `makepkg` e rigenera solo il database.
- `--packages-dir` / `--repo-dir` per percorsi alternativi (nel chroot
  devono stare dentro il repo), `--dry-run` mostra anche il rilancio.
- **Progetto vuoto** (nessun `PKGBUILD`, nessun pacchetto): crea `repo/`,
  avvisa e termina con successo senza database. Se i PKGBUILD ci sono ma
  la build non produce pacchetti: errore chiaro, niente repo vuoto
  silenzioso.
- `makepkg` non gira da root: da root (nel chroot) builda come utente
  non-root `builder` via `runuser` (sovrascrivibile con
  `TUSHIOS_BUILD_USER`); se l'utente manca, errore con istruzioni.

### `test-vm.sh`
Avvia in QEMU l'ISO più recente in `out/` (o `--iso PATH`).

- `--uefi` (default, OVMF: cerca i percorsi noti Arch/Ubuntu, copia
  scrivibile delle variabili in `.vm/OVMF_VARS.fd`) oppure `--bios`.
- `--ram 4|8` GiB (default 4, il PC minimo da spec), `--disk 20|60` GiB
  (default 20) su disco qcow2 in `.vm/tushios-test.qcow2`, creato se
  assente e mai cancellato automaticamente; `--no-disk` per la sola live.
- KVM automatico se `/dev/kvm` è accessibile (`--no-kvm` per disabilitarlo);
  senza KVM avvisa che l'emulazione sarà lenta.
- Se QEMU/OVMF mancano: errore chiaro con i comandi di installazione
  (Arch: `qemu-full edk2-ovmf`; Ubuntu/Debian: `qemu-system-x86 qemu-utils ovmf`).
- `--dry-run` stampa il comando QEMU senza avviare nulla.

### `release.sh`
Prepara gli artefatti di rilascio accanto all'ISO (o in `--out-dir`):
`<iso>.sha256` (verificabile con `sha256sum -c`), firma GPG detached
`<iso>.sig` e `RELEASE-NOTES-<versione>.md` da template (mai sovrascritte
senza `--force`). Versione default `v0.1-alpha` (`--version`).

Firma: `--sign` la impone (richiede `TUSHIOS_GPG_KEY`), `--no-sign` la
salta, senza opzioni firma solo se `TUSHIOS_GPG_KEY` è impostata.
**Nessuna pubblicazione automatica e nessun tag creato**: lo script stampa
solo il comando `git tag -a v0.1-alpha ...` suggerito.

### `run-unit-tests.sh`
Runner unico delle unit test dei pacchetti: scopre
`packages/tushios-*/tests/test_*.py` ed esegue ogni pacchetto con
`python3 -m unittest discover` (PyQt6 assente ⇒ test GUI skipped e
dichiarati nel riepilogo, non PASS silenziosi). Riepilogo
PASS/FAIL/SKIP per pacchetto, uscita 1 se un pacchetto fallisce.
`--list` elenca senza eseguire; argomenti posizionali filtrano i
pacchetti (es. `scripts/run-unit-tests.sh tushios-welcome`).

### `release-report.py`
Genera il report di release **dai dati**: versione, build-id, commit,
SHA256, byte esatti + GiB, conteggio pacchetti e versioni
`tushios-*`/calamares/kernel/Plasma dalla **pkglist dentro la ISO**
(lettore ISO9660 stdlib, niente strumenti esterni), tabella test
PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO letta dalla matrice
`docs/TEST-PLAN.md` §8.1 (o `--tests file.tsv`), hardware provato
(`--hardware 'nome|GPU|ESITO|nota'`, ripetibile; default NOT TESTED
dichiarato) e problemi noti (`--known-issue`, ripetibile).
`--iso PATH` (default: ISO più recente in `out/`), `--out FILE`.

### Altri script e sottosuite
- `build-test-iso-fast.sh` — ISO di test a decompressione rapida in
  `out-fast/` (nome `tushios-fasttest-*`, mai pubblicare; evidenza su
  ISO fast ≠ evidenza su ISO release, vedi `docs/FAST-TEST-ISO.md`).
- `github-snapshot.sh` — snapshot sorgenti su GitHub (niente ISO,
  build-env o segreti).
- `measure-initramfs.py` — misura/analisi initramfs.
- `autotest/` — `tushios-autotest.sh` (controlli in live/installato,
  parser `parse-autotest-log.py`), `install/` (harness Calamares),
  `update-rollback/` (mock + test reale host-side): vedi i README lì.
- `tests/` — test degli script (`test-tushios-kwin-renderer.sh`,
  `test_release_report.py`: `python3 -m unittest discover -s scripts/tests`).
- `windows-apps/vm-test-windows-apps.sh` — test VM superficie Windows.

### `gen-gpg-key.sh`
Genera la chiave Ed25519 di firma (`TushiOS Release <tushios@progetto>`,
scadenza default 2 anni) nel keyring personale `~/.gnupg` — **fuori dal
repository**: se `--gnupg-home` punta dentro il repo, lo script si rifiuta.
Va eseguito a mano una volta da chi custodisce la chiave, con passphrase
forte; poi backup **offline** di chiave privata e certificato di revoca.
`--export-public FILE` esporta la sola chiave pubblica (distribuibile).
`--no-passphrase` esiste solo per test usa-e-getta in directory temporanea.

## Convenzioni di directory

| Percorso | Contenuto |
|---|---|
| `iso/` | Profilo archiso (`profiledef.sh`, `packages.x86_64`, `airootfs/`, …) |
| `packages/` | Un `PKGBUILD` per pacchetto TushiOS (`packages/<nome>/`) |
| `repo/` | Repository pacman locale `[tushios]` (`tushios.db.tar.gz` + pacchetti) |
| `out/` | ISO prodotte e artefatti di rilascio |
| `workdir/` | Directory di lavoro di `mkarchiso` (solo Arch nativa; nel chroot è `/root/work`) |
| `.vm/` | Disco qcow2 e variabili UEFI della VM di test |
| `.build-env/archroot/` | Rootfs Arch (chroot) per host senza `mkarchiso` |

`out/`, `workdir/`, `.vm/`, `.build-env/` e `repo/*.pkg.tar.*` non vanno
committati (`.gitignore` del repo).

## Host non-Arch: il chroot `.build-env/archroot`

`mkarchiso`, `makepkg` e `repo-add` esistono solo su Arch. Su Ubuntu o
altri host si usa un rootfs Arch in **`.build-env/archroot/`** (creato dal
workstream build-env, es. con `pacstrap`/`arch-bootstrap`, con almeno
`archiso`, `pacman` e `base-devel` installati).

Quando `build.sh` (mkarchiso assente) o `repo.sh` (makepkg/repo-add
assenti) non trovano gli strumenti sull'host ma il chroot è pronto
(`.build-env/setup-archiso.sh`: archiso, base-devel, utente `builder`
con sudo senza password), si rilanciano da soli dentro il chroot con lo
**stesso layout di `.build-env/enter-chroot.sh`/`build-iso.sh`**:

1. lock condiviso `.build-env/.chroot.lock` (una sessione alla volta,
   niente mount incrociati con `build-iso.sh`);
2. bind-mount selettivo delle cartelle di lavoro:
   `{iso,packages,repo,scripts,docs,out}` → `/mnt/tushios/`
   (`.build-env` **non** è bindata: contiene il chroot stesso);
3. bind-mount aggiuntivo `repo/` → `/repo`, così il repo `[tushios]` è
   raggiungibile sia come `file:///mnt/tushios/repo` sia come
   `file:///repo` (qualunque dei due dichiari `iso/pacman.conf`);
4. mount di `proc`, `sys`, `dev`, `dev/pts`, `dev/shm`, `run` e copia di
   `/etc/resolv.conf` per la rete di `pacman`;
5. esecuzione di `./scripts/<script>` in chroot con argomenti tradotti
   nei path del chroot e `TUSHIOS_IN_CHROOT=1` (niente rilanci infiniti);
   workdir mkarchiso `/root/work`, output `/mnt/tushios/out`;
6. smontaggio di tutto a fine build, anche in caso di errore.

Servono root o `sudo` per mount/chroot. La chiave privata GPG **non**
entra nel chroot: firma di pacchetti/ISO va fatta su host Arch. Nel
chroot si è root, quindi `repo.sh` builda i pacchetti come utente
`builder` (`runuser`, copia temporanea fuori dal repo; calamares con
`makepkg -s`, gli altri `--nodeps`: vedi sopra). Override del percorso
chroot: `TUSHIOS_ARCHROOT=/altro/path`.

Su Arch nativa non serve nulla di tutto questo: `sudo pacman -S archiso
base-devel qemu-full edk2-ovmf gnupg git` (`repo-add` è in `pacman`;
`pacman-contrib` serve a `checkupdates` sul sistema installato).

## Variabili d'ambiente

| Variabile | Uso |
|---|---|
| `TUSHIOS_GPG_KEY` | Fingerprint/ID della chiave di firma (mai la chiave stessa) |
| `TUSHIOS_ARCHROOT` | Percorso alternativo del chroot (default `.build-env/archroot`) |
| `TUSHIOS_REPO_ROOT` | Forza la root del repo (test/layout particolari) |
| `TUSHIOS_IN_CHROOT` | Impostata internamente nel rilancio in chroot |
| `TUSHIOS_BUILD_USER` | Utente non-root per makepkg da root/chroot (default `builder`) |
| `TUSHIOS_BUILD_ID` | Identità univoca di build → nome ISO (default calcolato da build.sh) |
| `TUSHIOS_BUILD_COMMIT` | Commit della build, per il manifest (calcolato da build.sh) |

## Sicurezza delle chiavi

- Chiave privata solo in `~/.gnupg` (o token/hardware) + backup offline
  cifrato; **mai** nel repository, mai in CI senza protezioni dedicate.
- Nel repo possono stare solo la chiave **pubblica** e il fingerprint.
- ISO e pacchetti firmati + SHA256 pubblicato: chi scarica verifica con
  `sha256sum -c` e `gpg --verify`.
