# Pacchetto Calamares per il repo locale [tushios]

Stato al 2026-12-19 sera (workstream BUILD): **buildato e in ISO**.
`calamares-3.4.3-1-x86_64.pkg.tar.zst` (4,3 MB) compilato nel chroot
in ~7 min a nice 19 (433 target ninja, guardia moduli superata: tutti
i moduli della sequenza presenti, piu' displaymanager/initcpio/
plymouthcfg/luks*/license/contextualprocess/fsresizer), nel repo
locale [tushios] e installato nella prima ISO (vedi
`docs/BUILD-ENV.md`, log in `docs/test-evidence/build/`).

**Sorgente dal mirror Debian, non Codeberg**: l'IP egress della
macchina di build e' bloccato da Codeberg (HTTP 429 "Your IP address
has been blocked" su tarball e git clone, verificato 2026-12-19).
Il PKGBUILD scarica quindi lo stesso upstream 3.4.3 come
`calamares_3.4.3.orig.tar.xz` da deb.debian.org (sha256
`b6283226…0c29`, verificato contro il .dsc Debian
`calamares_3.4.3-3`). URL+sha256 canonici Codeberg sono documentati
nel PKGBUILD: ripristinarli quando Codeberg torna raggiungibile.
Nel chroot offline il tarball va pre-seminato host-side in
`packages/calamares/calamares-3.4.3.tar.xz` prima di `scripts/repo.sh`
(e rimosso dopo: non va versionato).

## Perché lo pacchettizziamo noi

Calamares non è in core/extra Arch: esiste solo in AUR
(`calamares` **3.4.2-2**, maintainer gyfooya, ultimo aggiornamento
2026-03-23) e `tushios-calamares-config` lo richiede in `depends`.
Policy TushiOS: niente AUR a runtime → sorgenti upstream, PKGBUILD
nostro, binario nel repo locale `[tushios]`.

Recupero del PKGBUILD AUR: `git clone https://aur.archlinux.org/calamares.git`
è andato in timeout (60 s) e la pagina AUR risponde con un blocco
Anubis ("Access Denied"); i metadati sono stati recuperati dall'indice
di ricerca della pagina AUR (versione, dipendenze, sorgenti) e
incrociati con il tarball upstream, scaricato e ispezionato in locale.
Se in futuro serve il PKGBUILD AUR verbatim, riprovare il clone dal
chroot Arch.

## Cosa dice il PKGBUILD AUR (3.4.2-2)

- **Source (1 sola)**: `calamares-3.4.2.tar.gz` da Codeberg
  (upstream si è spostato da GitHub a
  `https://codeberg.org/Calamares/calamares`). **Nessuna patch**,
  nessun file extra (.desktop/policy sono nel tarball upstream).
- **depends**: `kcoreaddons`, `kpmcore`, `libpwquality`,
  `qt6-declarative`, `qt6-svg`, `yaml-cpp`.
- **makedepends**: `extra-cmake-modules`, `libglvnd`, `ninja`,
  `qt6-tools`, `qt6-translations`.
- Licenza dichiarata: GPL-3.0-or-later.

### kpmcore è AUR? No.

Nella pagina AUR, `kpmcore` compare con la sola alternativa
`kpmcore-git` marcata AUR: è il formato con cui AUR elenca i
provider alternativi; il nome base si risolve nei repo ufficiali.
`kpmcore` è un pacchetto KDE Gear in **extra** (ci dipende
`partitionmanager`, anch'esso in extra). Stesso discorso per
`kcoreaddons` e `qt6-declarative`. **Nessuna dipendenza AUR a
catena: non serve `packages/kpmcore/`**, e tutte le dipendenze di
build/runtime si installano con pacman dai repo ufficiali.
(Conferma definitiva alla prima build: `pacman -Si kpmcore` nel
chroot; se contrariamente mancasse, andrebbe pacchettizzato come
KDE Gear standard, ma l'evidenza è tutta a favore di extra.)

## Scelte nostre rispetto ad AUR

1. **Versione 3.4.3** (2026-09-10, ultima stable upstream) invece
   di 3.4.2: fix input tastiera moduli QML sotto Wayland (Plasma
   6.8 è Wayland-only: ci riguarda) + bugfix `partition`. AUR è
   indietro di ~9 mesi. `pkgrel=1` (prima build nostra).
   - Source: `https://codeberg.org/Calamares/calamares/releases/download/v3.4.3/calamares-3.4.3.tar.gz`
     (URL verificato scaricando il file).
   - `sha256sums=144cbbf6…10d18`: è lo SHA256 pubblicato nella
     release upstream, riverificato sul tarball scaricato
     (4,8 MB) il 2026-12-19. Per riferimento, 3.4.2 era
     `733bbbb0…fdccc`.
   - Tarball firmato GPG: chiave `14B6CC381BC256D6`, fingerprint
     `6D08 3784 1C06 8A23 3F24 127B 14B6 CC38 1BC2 56D6`.
     Non includiamo il `.asc` in `source` (come AUR): lo sha256
     pinnato basta per makepkg; la firma è verificabile a mano.
2. **Dipendenze runtime completate** (dal `CMakeLists.txt` upstream
   3.4.3, non a intuito):
   - `python` — **critico**: i moduli job della nostra sequenza
     (`unpackfs`, `packages`, `bootloader`, `fstab`, …) sono
     Python (solo stdlib + `libcalamares`: verificato dagli
     import; `python-yaml`/`python-jsonschema` servono solo allo
     schema-testing, che disattiviamo). In AUR `python` manca dai
     depends (segnalato anche nei commenti AUR; corretto solo in
     `calamares-git`): se Python manca a configure-time,
     `WITH_PYTHON` si spegne in silenzio e l'installer perde i
     moduli Python.
   - `ki18n`, `kwidgetsaddons` — richiesti e linkati quando
     KPMcore è presente (`CMakeModules/KPMcoreHelper.cmake`).
   - `icu`, `parted` — opzionali upstream per i moduli `users` e
     `welcome`; li rendiamo deterministici.
   - `polkit` — il `.desktop` upstream esegue `pkexec calamares`
     e installiamo la policy `io.calamares.calamares`
     (`INSTALL_POLKIT=ON`, che a sua volta rende `polkit-qt6`
     REQUIRED a configure-time → in `makedepends`; non è linkato,
     quindi non in `depends`. AUR non lo elenca affatto: o
     builda con `INSTALL_POLKIT=OFF`, o gli arriva per
     transatività — noi lo dichiariamo).
   - `qt6-base` — linkato direttamente.
   - `optdepends`: `squashfs-tools`, `rsync` (modulo `unpackfs`
     li invoca: `unsquashfs`, `rsync -aHAXSr`), `cryptsetup`
     (LUKS). Sono già in `iso/packages.x86_64`; gli optdepends
     documentano il legame ma **non** li tirano nella ISO da soli.
3. **Opzioni CMake tutte esplicite**, nessuna feature a discrezione
   dell'ambiente di build: `WITH_QT6/QML/PYTHON/PYBIND11=ON`,
   `INSTALL_POLKIT=ON`, `INSTALL_CONFIG=OFF` (`/etc/calamares` è
   di `tushios-calamares-config`), `BUILD_TESTING`,
   `BUILD_SCHEMA_TESTING`, `BUILD_CRASH_REPORTING=OFF`
   (niente KCrash), `options=('!debug')`.
4. **`SKIP_MODULES`** per accorciare la build: varianti QML `*q`
   (la nostra config usa i moduli widget), dummy di test, stack
   non nostri (zfs, dracut, initramfs/mkinitfs, openrc), moduli
   fuori sequenza (netinstall, packagechooser, tracking, …).
   Restano tutti i moduli della sequenza di
   `tushios-calamares-config/settings.conf` più `displaymanager`,
   `initcpio`, `plymouthcfg`, `luks*`, `license`,
   `contextualprocess`, `fsresizer` per usi prossimi.
5. **Guardia in `package()`**: upstream salta in silenzio i moduli
   con dipendenze opzionali mancanti (es. `partition` senza
   KPMcore idoneo, minimo 24.01.75 per Qt6). Il PKGBUILD verifica
   che tutti i moduli della nostra sequenza esistano in
   `$pkgdir/usr/lib/calamares/modules/`, altrimenti la build
   fallisce subito invece che in live.

## Come buildarlo (quando il chroot è pronto)

Prerequisiti: chroot `.build-env/archroot` completo
(`.build-env/setup-archiso.sh`, vedi `docs/BUILD-ENV.md`) con
`base-devel`. **makepkg non gira da root**: serve un utente
builder non-root nel chroot.

```sh
# Nel chroot, come root: dipendenze (una tantum)
pacman -Syu --needed base-devel cmake extra-cmake-modules libglvnd \
  ninja polkit-qt6 qt6-tools qt6-translations \
  icu kcoreaddons ki18n kpmcore kwidgetsaddons libpwquality \
  parted polkit python qt6-base qt6-declarative qt6-svg yaml-cpp

# Utente builder non-root (crearlo se manca: useradd -m builder)
# Il repo e' bind-montato in /mnt/tushios da enter-chroot.sh.
cd /mnt/tushios/packages/calamares
nice -n 19 makepkg -s --noconfirm        # -s: installa le deps mancanti
# -> calamares-3.4.3-1-x86_64.pkg.tar.zst
```

Note di integrazione:

- `scripts/repo.sh` chiama `makepkg -f --noconfirm` **senza `-s`**:
  con repo.sh le dipendenze qui sopra devono essere già installate
  nel chroot, altrimenti la build di calamares fallisce (gli altri
  pacchetti TushiOS sono `arch=('any')` senza makedepends pesanti,
  questo è il primo vero pacchetto compilato). Inoltre repo.sh
  builda *tutti* i `packages/*/` in sequenza: calamares allungherà
  ogni giro completo del repo.
- Download da Codeberg: segnalati reset HTTP/2 sul tarball da altre
  distro Arch-based; se `makepkg` fallisce in download, scaricare a
  mano con `curl --http1.1 --retry 5 -LO <url>` nella cartella del
  PKGBUILD e rilanciare (makepkg riusa il file locale e ne verifica
  lo sha256).
- Dopo la build: copiare il `.pkg.tar.zst` in `repo/` e rigenerare
  il db (`scripts/repo.sh --no-build` o `repo-add`), poi verificare
  che `[tushios]` in `iso/pacman.conf` punti al repo popolato.
- Verifica post-build minima: `pacman -Ql calamares | grep modules`
  (moduli attesi), `ldd /usr/bin/calamares | grep 'not found'`
  (vuoto), in live `calamares -d` e log
  `/root/.cache/calamares/session.log`.

## Rischi e stime oneste

- **Tempo di compilazione**: è un progetto C++/Qt6 con ~35 moduli
  dopo lo skip, libcalamares + libcalamaresui e traduzioni in ~80
  lingue. Su una macchina moderna 8-core: pochi minuti. Sul nostro
  host (~1,5 CPU condivise, `nice -n 19`, altri lavori in corso):
  **stima 20–45 minuti, oltre un'ora nel caso peggiore**. Non
  bloccare l'ondata build su questo pacchetto: lanciarlo per primo
  in background o da solo. Limitare il parallelismo
  (`MAKEFLAGS=-j2` in `makepkg.conf`, o `-j1` se la RAM stringe:
  il link Qt6/KF6 può chiedere 1–2 GB per job).
- **Soname kpmcore (il rischio ricorrente)**: il binario linka
  `libkpmcore.so.<N>` presente a build-time (`.13` con KDE Gear
  26.04, `.14` con 26.12 — già visto rompere ISO Manjaro a
  dicembre 2026). A ogni bump di soname in extra serve **rebuild
  con `pkgrel`+1**, altrimenti Calamares non parte in live
  (`error while loading shared libraries`). Stesso discorso, più
  raro, per bump ABI di Qt6/KF6/yaml-cpp. Regola pratica: se
  `kpmcore`, `qt6-base` o `kcoreaddons` cambiano major/soname,
  ricostruire calamares prima della ISO successiva.
- **Deriva AUR/upstream**: siamo noi i maintainer ora. A ogni
  release upstream: bump `pkgver`, sha256 dalla pagina release
  Codeberg, controllo che `SKIP_MODULES` e la guardia moduli
  restino validi (moduli rinominati/nuovi), `pkgrel=1`.
- **Config vs versione**: `tushios-calamares-config` è stata
  scritta senza una versione Calamares pinnata (vedi i suoi
  TODO): nomi/chiavi dei moduli vanno verificati contro la 3.4.3
  al primo avvio in live (`calamares -d`). In particolare
  `welcomeStyleCalamares` e lo slideshow API 1 del branding.
- **Mai buildato**: PKGBUILD scritto da metadati AUR + ispezione
  del tarball 3.4.3, non da una build riuscita. Possibili intoppi
  alla prima compilazione: nomi pacchetto da correggere
  (`polkit-qt6` in primis), warning trattati come errori con
  GCC/Qt nuovi (upstream 3.4.2 ha già tolto i fatal-warnings),
  path moduli diverso da `/usr/lib/calamares/modules` (la guardia
  in `package()` lo segnalerebbe). Try-and-error autorizzato:
  correggere il PKGBUILD, non aggirare la guardia.
