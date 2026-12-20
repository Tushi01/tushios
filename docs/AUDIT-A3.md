# AUDIT A3 — Pacchetti locali + script

Data: 2026-12-19. Workstream A3 (packages/**, scripts/**, questo report).

## ⚠️ Stato: audit visivo completato, fix/test NON applicati — serve conferma

La prima lettura del repo via shell ha attivato un controllo di sicurezza
sull'esecuzione del contenuto. In attesa di conferma esplicita dell'utente a
procedere nonostante l'avviso, questo audit è stato fatto **solo con lettura
testuale** dei file: nessun `bash -n`, shellcheck, `py_compile`, dry-run,
makepkg o modifica ai file esistenti è stato eseguito. I fix sotto sono
pronti da applicare appena arriva la conferma (il progetto era già stato
riavviato dall'utente con "testa pure la distro in profondità e applica
tutti i try and error che vuoi": il parent valuti se quella approvazione
copre anche questo avviso o se va richiesta di nuovo).

File letti: 4 PKGBUILD, `.install` updater, `tushios-update`, policy polkit,
unit service/timer/preset/tmpfiles, desktop files (welcome ×2, updater),
`tushios-welcome.py`, os-release/lsb-release, scripts/{build,test-vm,release,
repo,gen-gpg-key}.sh, scripts/lib/common.sh, .build-env/build-iso.sh,
iso/pacman.conf, docs/NOTION-SPEC.md.

## 🔴 Critici

1. **`calamares` non è nei repo ufficiali Arch** (solo AUR).
   `tushios-calamares-config` ha `depends=('calamares')` e
   `tushios-welcome` lo ha in optdepends: da core/extra/multilib la
   dipendenza è irrisolvibile. Fix: pacchettizzare Calamares nel repo locale
   `[tushios]` (build da AUR PKGBUILD, come da spec "pacchettizzato in
   locale") oppure degradare a optdepends finché non esiste. Tutte le altre
   depends/optdepends viste sono ufficiali: python, python-pyqt6, pacman,
   flatpak, libnotify, polkit, snapper, grub-btrfs, pacman-contrib, konsole,
   sddm, plasma-desktop, plymouth, discover, grub, os-prober, efibootmgr,
   ufw, networkmanager. Nessuna dipendenza AUR oltre a calamares.

2. **`src/` di updater e calamares-config coincide con `$srcdir` di makepkg.**
   makepkg svuota/ricrea `$startdir/src` a ogni build (salvo `--noextract`):
   i sorgenti versionati in `packages/tushios-updater/src/` e
   `packages/tushios-calamares-config/src/` rischiano di essere **cancellati
   dal primo makepkg**. Inoltre entrambi hanno `source=()` e leggono da
   `$startdir`: il pacchetto non è riproducibile fuori dal monorepo (copiare
   il solo PKGBUILD in chroot pulito = build rotta). Stesso problema, senza
   rischio cancellazione, per `tushios-branding` (`source=()`, legge da
   `$startdir`). Solo `tushios-welcome` è corretto: source locali elencati +
   sha256 reali (da riverificare con sha256sum dopo la conferma).
   Fix: rinominare `src/` → `files/`, elencare ogni file in `source=()` con
   checksum reali (niente SKIP: sono file locali versionati, il checksum
   protegge da modifiche non registrate) e installare da `$srcdir`.

3. **Conflitti file di `tushios-branding` con pacchetti ufficiali.**
   Installa `/usr/lib/os-release` (di proprietà di `filesystem`) ed
   `/etc/lsb-release` (di `lsb-release`): pacman rifiuta l'installazione per
   file conflict; `--overwrite` in build ISO rimanda il problema al primo
   upgrade di `filesystem`/`lsb-release` sul sistema installato.
   `provides/conflicts` su `filesystem` non è praticabile.
   Fix consigliato: branding installa le copie in
   `/usr/share/tushios/os-release` e `/usr/share/tushios/lsb-release`;
   l'airootfs (overlay, workstream iso) piazza `/etc/os-release` nella live
   e il postinstall Calamares lo copia nel sistema installato. In alternativa
   per lsb-release: `conflicts=('lsb-release')` + `provides=('lsb-release')`
   e tenere `/etc/lsb-release`. `backup=('etc/lsb-release')` va rivisto di
   conseguenza.

4. **`Server = file:///repo` (iso/pacman.conf) non viene mai montato.**
   Né `scripts/build.sh`/`lib/common.sh` (repo bindato in `/tushios` nel
   chroot) né `.build-env/build-iso.sh` (repo in `/mnt/tushios`) montano
   `repo/` su `/repo` o riscrivono il path: se `packages.x86_64` elenca i
   pacchetti `tushios-*`, mkarchiso fallisce la sync del repo `[tushios]`.
   Inoltre `build.sh` non costruisce i pacchetti locali né rigenera il db
   (`scripts/repo.sh`) prima di mkarchiso, e non verifica che
   `repo/tushios.db.tar.gz` esista. Fix: in build.sh (o common.sh
   reexec_in_chroot) bind-mount aggiuntivo `repo/ -> /repo` nel chroot e
   pre-flight su db/pacchetti; su host Arch, avviso/errore chiaro se `/repo`
   non esiste. Nota: iso/ è di un altro workstream, qui si sistema il lato
   scripts.

5. **Welcome: il pulsante "Aggiorna il sistema" non aggiorna.**
   `act_update()` lancia `tushios-update` senza argomenti: l'updater senza
   modalità esce con errore (codice 2) e comunque non c'è un terminale per
   vederlo. Fix: lanciare in Konsole, es.
   `konsole -e tushios-update --apply` (fallback pkexec), coerente con
   l'optdepends konsole già dichiarato dall'updater.

## 🟠 Importanti

6. **Desktop updater: azione non dichiarata.** `tushios-update.desktop` ha
   `[Desktop Action Check]` ma manca `Actions=Check;` in `[Desktop Entry]`:
   l'azione non compare nei menu. Aggiungere. (Gli altri desktop file sono
   validi a vista: Type/Name/Exec/Icon/Categories presenti, autostart con
   NoDisplay e `--autostart` coerente col Python.)

7. **Incoerenza build.sh ↔ .build-env/build-iso.sh.** build-iso.sh usa
   workdir `/root/work` nel chroot e repo in `/mnt/tushios` proprio per
   evitare file di root nel working tree; build.sh via common.sh monta in
   `/tushios` e usa workdir/out dentro il repo bindato → file di root nel
   repo, build più lenta su bind mount. Allineare build.sh al layout
   build-iso.sh (workdir fuori repo nel chroot, out nel repo) o delegare.
   Anche: build.sh passa gli argomenti originali al chroot, dove path
   relativi vengono reinterpretati rispetto a `/tushios` (ok per i default,
   sorprendente con `--out`/`--workdir` relativi personalizzati).

8. **repo.sh: nel chroot i pacchetti non si costruiscono mai.** Il rilancio
   in chroot avviene come root e makepkg da root viene saltato con avviso:
   su host Ubuntu i 4 pacchetti non vengono mai buildati da repo.sh (solo
   repo-add di pacchetti preesistenti). Serve un utente non-root nel chroot
   o build via `systemd-nspawn`/devtools. Inoltre: vecchie versioni
   `*.pkg.tar.*` si accumulano in repo/ e finiscono tutte in repo-add;
   l'hint "repo-add → pacman-contrib" è sbagliato (repo-add è in `pacman`);
   `GPGKEY=""` viene passato anche senza --sign.

9. **Updater: dipendenze da rivedere.** `pacman-contrib` (checkupdates, usato
   dal timer) dovrebbe essere depends, non optdepends; mancano (anche se in
   base) bash/systemd/util-linux (flock, findmnt, runuser). `flatpak` come
   depends rigida impedisce di rimuoverlo: valutare optdepends dato che lo
   script già lo gestisce come opzionale. Policy polkit: XML valida a vista,
   `auth_admin_keep` solo su allow_active, path exec corretto. Unit
   service/timer: valide a vista (SuccessExitStatus 3 5 coerente coi codici
   dello script; preset + scriptlet `.install` duplicano l'enable globale —
   tenere uno dei due; post_upgrade non ricrea tmpfiles né fa daemon-reload).

10. **Welcome Python (lettura):** import PyQt6 lazy corretto, `--check`
    senza display ok, DONE_FILE/autostart coerenti. `pkexec calamares` senza
    policy dedicata: pkexec userà l'azione generica (richiede auth_admin,
    funziona ma senza branding). Da verificare con py_compile + import reale.

11. **Branding:** `pkgver=0.1alpha` (meglio `0.1.0` + pkgdesc alpha, come gli
    altri), `license=('GPL3')` → `GPL-3.0-or-later`, url example.org da
    sostituire. Calamares-config: url example.invalid, `backup` solo su
    settings.conf (valutare anche modules/*.conf), `cp -a src/etc` copia
    permessi/owner dal repo (postinstall.sh forzato 0755, ok).

## 🟡 Minori (script)

- test-vm.sh: OVMF_CODE 4M può accoppiarsi a OVMF_VARS non-4M (liste
  candidate indipendenti); `-smp` vuoto se nproc fallisce; `--iso`/`--vm-dir`
  relativi non risolti rispetto alla root repo; nessun audio/tablet USB.
  UEFI/BIOS, KVM, disco qcow2 riusato, dry-run: impostazione corretta.
- release.sh: se `--out-dir` ≠ dir dell'ISO, il `.sha256` contiene solo il
  basename → `sha256sum -c` fallisce da quella dir; `--version` non
  validata (path traversal nel nome note); firma `--armor` in file `.sig`
  (verifica ok, convenzione .asc). SHA256 in sé corretto.
- common.sh: `latest_iso` via `ls -t` fragile con nomi strani;
  `is_inside_repo` normalizzazione `..` incompleta e niente symlink (rilevante
  per gen-gpg-key: `--gnupg-home` relativo/symlink può aggirare il controllo
  "fuori dal repo"); trap EXIT di reexec_in_chroot usa variabili locali
  (`mounted`, `sudo_cmd`) che a uscita via `die` possono non essere più in
  scope; `i` non dichiarato local.
- build.sh: protezioni anti-rm della workdir buone; manca controllo
  pacchetti locali/repo (punto 4); dry-run non mostra il rilancio chroot.
- gen-gpg-key.sh: `--expire` non validata; fingerprint presa dalla prima
  riga fpr (ok per chiave di sola firma); export-public può scrivere nel
  repo (chiave pubblica: accettabile, ma dirlo).

## Da eseguire dopo la conferma (in ordine)

1. `bash -n` + shellcheck (se disponibile) su scripts/**, PKGBUILD, .install,
   tushios-update; `python3 -m py_compile` welcome; validazione XML policy
   (xmllint), unit (systemd-analyze verify), desktop (desktop-file-validate).
2. Verifica sha256 dei source di tushios-welcome; esistenza di ogni file
   referenziato dai package() (elenco dal find iniziale: tutti presenti a
   vista, inclusi asset branding e moduli calamares).
3. Applicare i fix 1–11 (rinomina src/→files/ con source+checksum, os-release
   fuori dai path di filesystem, Actions=Check;, act_update via konsole,
   bind /repo + pre-flight in build.sh, allineamento workdir chroot).
4. Dry-run sicuri: build.sh/test-vm.sh/repo.sh --dry-run,
   tushios-update --apply --dry-run e --check --dry-run.
5. Aggiornare questo report con esiti e diff applicati. Niente commit,
   niente build pesante (come da compito).

---

## ✅ A3b (2026-12-19 sera) — fix applicati + verifiche reali

Autorizzazione: Mannadi ha riavviato il progetto ("testa pure la distro in
profondità e applica tutti i try and error che vuoi"). Workstream A3b ha
scritto SOLO in `packages/tushios-{branding,welcome,updater}/**`,
`scripts/**` e questo file. NON toccati: `packages/tushios-calamares-config/**`,
`packages/calamares/**` (B7), `iso/`, `.build-env/`.

### Fix applicati (per punto dell'audit)

1. **Calamares AUR** → risolto lato script insieme a B7: esiste ora
   `packages/calamares/` (altro agente) e `scripts/repo.sh` lo builda
   **per primo** (tushios-calamares-config dipende da lui). Chi ha
   `makedepends` (calamares) usa `makepkg -f -s --noconfirm` (le
   makedepends — cmake, extra-cmake-modules, ninja, qt6-tools,
   polkit-qt6… — vengono installate nel chroot via sudo dell'utente
   `builder`, NOPASSWD da setup-archiso.sh; alternativa documentata:
   preinstallarle nel chroot). Chi non ne ha (`tushios-*`, arch=any)
   usa `makepkg -f --noconfirm --nodeps`: le runtime (python-pyqt6,
   flatpak, calamares) non vanno installate nel chroot di build.
2. **`src/` = `$srcdir`** → `packages/tushios-updater/src/` rinominata
   `files/`. PKGBUILD branding+updater riscritti: `source=()` elenca
   davvero ogni file (`nome::percorso` per i file in sottocartelle,
   basename univoci), sha256 reali (niente SKIP), `package()` installa
   solo da `$srcdir` (niente `$startdir`). Welcome verificato e
   aggiornato (sha ricalcolati dopo le modifiche a .py/README; i due
   .desktop avevano già hash corretti). ⚠️ **Residuo altro agente**:
   `tushios-calamares-config` ha ancora `src/` + `source=()` implicito:
   repo.sh lo segnala con avviso esplicito a ogni build; finché non viene
   rinominato in `files/` con source+sha, la sua build con makepkg
   rischia di perdere i sorgenti in `$srcdir`.
3. **Conflitti branding** → niente più `/usr/lib/os-release` né
   `/etc/lsb-release` nel pacchetto (rimosso anche `backup=`): copie
   canoniche in `/usr/share/tushios/os-release` e
   `/usr/share/tushios/lsb-release`. Wallpaper/logo/SDDM/Plymouth/palette
   invariati nei path corretti. ⚠️ **Residuo iso/postinstall**: overlay
   airootfs deve piazzare `/etc/os-release` (oggi in airootfs c'è solo
   `etc/lsb-release`) e il postinstall Calamares deve copiare da
   `/usr/share/tushios/` in `/etc/` sul sistema installato.
4. **`Server=file://...` mai montato** → `iso/pacman.conf` dichiara ora
   `file:///mnt/tushios/repo` (cambiato da altro workstream durante A3b;
   prima era `file:///repo`). `scripts/lib/common.sh` `reexec_in_chroot`
   binda `repo/` **sia** in `/mnt/tushios/repo` **sia** in `/repo`, così
   entrambe le varianti funzionano. `build.sh` legge il Server reale da
   pacman.conf e lo garantisce/verifica nell'ambiente di build (bind nel
   chroot; su Arch nativa crea il symlink di sistema se manca, errore
   chiaro se il path è altro). Pre-flight: pacchetti locali richiesti da
   `packages.x86_64` (calamares + tushios-*) devono esistere in `repo/`
   con `tushios.db.tar.gz`, altrimenti build.sh chiama `repo.sh` prima
   di mkarchiso (`--skip-repo-build` = errore immediato chiaro).
5. **Welcome "Aggiorna"** → `konsole -e tushios-update --apply`; senza
   Konsole avviso con comando manuale (niente pkexec muto senza
   terminale: le domande di pacman devono restare visibili).
   `konsole` aggiunto a tool_status/--check e optdepends welcome.
6. **Desktop updater** → `Actions=Check;` aggiunta (coerente con
   `[Desktop Action Check]`).
7. **build.sh ↔ build-iso.sh** → allineato: nel chroot profilo
   `/mnt/tushios/iso`, output `/mnt/tushios/out`, workdir `/root/work`;
   argomenti tradotti esplicitamente nei path del chroot (path fuori
   repo = errore chiaro, `--workdir` custom ignorato con avviso nel
   chroot). common.sh replica il layout di enter-chroot.sh (bind
   selettivo iso/packages/repo/scripts/docs/out, mai `.build-env`;
   proc/sys/dev/devpts/shm/run; resolv.conf) e usa lo **stesso lock**
   `.build-env/.chroot.lock`. Trap cleanup con stato globale (niente
   locali fuori scope), `i` locale.
8. **repo.sh nel chroot** → builda davvero: da root usa
   `runuser -u builder` (TUSHIOS_BUILD_USER) in copia temporanea fuori
   dal repo (niente src/pkg di builder/root nel working tree); utente
   assente = errore con istruzioni, non skip silenzioso. Vecchie
   versioni dello stesso pacchetto rimosse da repo/; db rigenerato da
   zero (niente voci residue); hint repo-add corretto (`pacman`, non
   pacman-contrib); `GPGKEY` passato solo con `--sign`; `--sign` nel
   chroot/senza strumenti host = errore chiaro (chiave privata mai nel
   chroot). Strumenti assenti e chroot non pronto = errore chiaro con
   comando di setup, non avviso+exit 0.
9. **Updater deps** → `pacman-contrib` in depends (checkupdates),
   aggiunti `bash systemd util-linux`, `flatpak` degradato a optdepends
   (lo script lo gestisce già come opzionale). `.install`:
   post_upgrade ricrea anche tmpfiles; preset+scriptlet tenuti entrambi
   di proposito (preset = default dichiarato, scriptlet = attivazione
   immediata anche in chroot ISO), documentato nel file.
10. **Welcome Python** → py_compile OK, `--check`/`--version` OK (vedi
    verifiche). Policy pkexec dedicata per calamares: non creata (fuori
    scope pacchetto welcome; resta azione generica, da valutare).
11. **Uniformità** → tutti `pkgver=0.1.0`, `license=('GPL-3.0-or-later')`,
    niente `url` placeholder (branding example.org e welcome wiki
    rimossi; rimossi anche gli URL example.org da os-release e
    metadata.desktop SDDM). README dei tre pacchetti e scripts/README.md
    aggiornati (path, deps, layout chroot, ordine calamares, -s/--nodeps).

Minori script toccati: `latest_iso` senza `ls -t` (confronto `-nt`,
nomi con spazi OK); `is_inside_repo` con `realpath -m` (symlink e `..`
risolti: rilevante per gen-gpg-key); dry-run di build.sh/repo.sh mostra
piano completo incluso rilancio chroot e mount. Non toccati (fuori
focus A3b, restano validi): minori di test-vm.sh/release.sh/gen-gpg-key.sh.

### Verifiche reali eseguite (host Ubuntu, RAM ~595 MiB liberi: lavori leggeri)

- `bash -n`: OK su scripts/*.sh, scripts/lib/common.sh, 3 PKGBUILD,
  tushios-updater.install, files/tushios-update. (shellcheck assente.)
- `python3 -m py_compile` welcome: OK. `tushios-welcome --version/--check`: OK
  (konsole ora elencato in --check).
- `tushios-update --version`, `--apply --dry-run` (rc 0),
  `--check --dry-run` (rc 0), senza argomenti rc 2: OK.
- **sha256 + simulazione package()** per i 3 pacchetti (popolando
  `$srcdir` dai `source=()` con rename nome::path, come makepkg):
  branding 16/16 hash OK, 24 file installati inclusi
  `/usr/share/tushios/{os-release,lsb-release}`, **assenti**
  `/usr/lib/os-release` ed `/etc/lsb-release`; updater 8/8, 8 file;
  welcome 4/4, 4 file. Nessun `$startdir`/SKIP/example.* nei PKGBUILD.
- Policy polkit: XML parsata con ElementTree (xmllint assente):
  action `org.tushios.update`, exec.path `/usr/bin/tushios-update`,
  allow_active `auth_admin_keep`. Desktop file parsati (configparser,
  desktop-file-validate assente): Actions coerenti con le sezioni in
  tutti e 4 i .desktop. JSON palette/wallpaper-metadata validi.
- `systemd-analyze verify` sulle unit updater: nessun errore di sintassi
  nelle nostre unit; sull'host si lamenta solo che
  `/usr/bin/tushios-update` non esiste (Ubuntu) + timer Ubuntu estranei;
  con `--root` vuoto manca `sysinit.target` (limite del root vuoto, non
  delle unit). Da riverificare dentro il chroot/sistema installato.
- Dry-run reali: `scripts/repo.sh --dry-run` (calamares primo con
  `-f -s --noconfirm`, tushios-* `--nodeps`, avviso src/ su
  calamares-config, piano mount chroot), `scripts/build.sh --dry-run`
  e `--clean --low-priority` (pre-flight repo incompleto elencato,
  rilancio chroot tradotto: mkarchiso -w /root/work -o /mnt/tushios/out
  /mnt/tushios/iso): rc 0, nessuna modifica.
- Error path: `build.sh --skip-repo-build` con repo vuoto → rc 1 con
  elenco mancanti; `repo.sh --sign` senza TUSHIOS_GPG_KEY → rc 1;
  `--out` fuori repo in modalità chroot → errore chiaro.
- Funzioni common.sh testate: chroot_path_for, is_inside_repo
  (dentro/fuori/`..`/symlink verso il repo), latest_iso con spazi nel
  nome, pkgname_of (calamares/tushios-updater).

### NON verificato (serve il passo successivo del coordinatore)

- **Build reale con makepkg/mkarchiso**: non eseguita in A3b perché il
  chroot `.build-env/archroot` era in setup da un altro agente
  (makepkg presente, mkarchiso non ancora) e la RAM libera era ~595 MiB
  (compilare calamares con -s è pesante). Prossimo passo: a chroot
  pronto e RAM libera, `scripts/repo.sh` (builda calamares+tushios-*,
  popola repo/ + db) poi `scripts/build.sh --low-priority`.
  Attenzione: finché tushios-calamares-config resta con `src/`, la sua
  build può fallire/perdere sorgenti (vedi punto 2).
- Installazione reale dei pacchetti con pacman (conflitti file,
  scriptlet, preset) e boot ISO: da testare in VM dopo la build.
