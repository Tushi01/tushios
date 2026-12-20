# Ambiente di build Arch su Ubuntu (chroot bootstrap)

Stato al 2026-12-19 sera (workstream B5, try-and-error). Host: Ubuntu
24.04, root, 4 CPU, ~7,8 GB RAM (disponibile molto variabile, 300 MB–1,5 GB
durante il setup), 148 GB disco liberi. Niente docker/podman/mkarchiso/
pacman sull'host: la build gira in un chroot Arch persistente in
`.build-env/archroot/` (~1,5 GB dopo il setup, cache pacchetti inclusa).

## Stato attuale: setup COMPLETATO e verificato

```sh
~/workspace/tushios/.build-env/setup-archiso.sh   # idempotente, rc=0
```

Bootstrap `archlinux-bootstrap-2026.12.01-x86_64.tar.zst` (SHA256
verificato: `9aae9261…eeb0c`; firma `.sig` scaricata ma non verificata,
manca il keyring Arch sull'host), estratto in `.build-env/archroot`,
`pacman-key --init/--populate` eseguiti, installati da cache locale
(vedi "Rete" sotto):

| pacchetto | versione |
|---|---|
| archiso | 92-1 |
| git | 2.56.1-1 |
| base-devel | 1-2 |
| sudo | 1.9.17.p2-7 |
| arch-install-scripts | 32-1 |
| squashfs-tools | 4.7.5-1 |
| libisoburn | 1.5.8.2-1 |
| dosfstools | 4.2-5 |
| mtools | 1:4.0.50-1 |
| grub | 2:2.16-1 |
| efibootmgr | 18-4 |
| syslinux | 6.04.pre3.r3.g05ac953c-5 |
| pacman / makepkg | 7.1.0 (libalpm 16.0.1) |
| gcc / python / curl (dipendenze) | 16.2.1 / 3.14.10 / 8.24.0 |

Verifiche eseguite davvero:

- `enter-chroot.sh pacman -Q archiso` → `archiso 92-1`;
  `mkarchiso` è `/usr/bin/mkarchiso` (niente flag versione: `-V`/`--version`
  stampano l'usage; fa fede `pacman -Q archiso`).
- Presenti: `pacstrap`, `mksquashfs`, `xorriso`, `mkfs.fat`, `mcopy`,
  `grub-install`, `efibootmgr`.
- Utente **`builder`** (uid/gid 1000, gruppo `wheel`, home
  `/home/builder`, sudoers `/etc/sudoers.d/builder` NOPASSWD, `visudo -c`
  OK). **makepkg verificato**: pacchetto dummy `tushios-dummy-1.0-1`
  buildato da builder in `/home/builder/makepkg-test/`.
- Mount puliti a fine sessione: `grep archroot /proc/mounts` vuoto.
  Attenzione: `findmnt -R .build-env/archroot` **non** è un controllo
  valido (archroot non è un mountpoint, findmnt non stampa nulla anche
  con mount appesi): usare `grep "$PWD/.build-env/archroot" /proc/mounts`.

### Limite sudo (host, non aggirabile da qui)

`sudo` di builder è configurato ma **non può elevarsi** su questo host:
`NoNewPrivs=1` ereditato da ogni processo ("The no new privileges flag
is set") e mount del workspace `nosuid`. Conseguenze: `makepkg -s`
(syncdeps via sudo) non funziona; le dipendenze di build vanno
pre-installate da root con pacman/prefetch, poi `makepkg` senza `-s`.

## Rete: i binari Arch NON possono fare rete (scoperta chiave)

L'host esce solo via proxy egress (variabili `*_proxy`). I binari host
(curl Ubuntu, anche copiati altrove, anche sotto bwrap con root `/`)
passano; **i binari Arch nel chroot no**: il CONNECT al proxy viene
resettato (`Recv failure: Connection reset by peer`), anche con
credenziali identiche, anche via bwrap con root = archroot, anche se lo
stesso curl Arch eseguito sull'host via loader funziona. È una policy
egress per identità del binario/processo, non un problema di DNS/proxy
(il DNS del proxy risolve, `enter-chroot.sh` passa comunque le variabili
`*_proxy` nel chroot).

Quindi il flusso è **download host-side + installazione offline**:

1. `setup-archiso.sh` scarica con curl host `core.db`/`extra.db` in
   `archroot/var/lib/pacman/sync/`, risolve la chiusura nel chroot con
   `pacman -Su --print --print-format '%l'` (offline), scarica pacchetti
   + `.sig` in `archroot/var/cache/pacman/pkg/` (2 paralleli, nice 19),
   poi `pacman -Su --noconfirm` nel chroot da cache. Niente `-y` mai.
2. **`prefetch-packages.sh`** fa lo stesso per la chiusura completa di
   pacchetti arbitrari (dbpath vuoto, come il target di pacstrap:
   include le dipendenze già installate nel chroot):

   ```sh
   .build-env/prefetch-packages.sh -f iso/packages.x86_64
   .build-env/prefetch-packages.sh base linux linux-firmware
   ```

   Testato con `base`: chiusura 137 pacchetti, cache 277 MB / 190
   pacchetti. È il prerequisito obbligatorio prima di mkarchiso.

## Entrare nel chroot

```sh
~/workspace/tushios/.build-env/enter-chroot.sh            # shell di login
~/workspace/tushios/.build-env/enter-chroot.sh pacman -Q  # comando singolo
BIND_REPO=0 ~/workspace/tushios/.build-env/enter-chroot.sh  # senza bind del repo
```

Lock esclusivo (`.build-env/.chroot.lock`, una sessione alla volta:
se un altro agente lo tiene, aspettare). Mount: `proc`, `/sys` bind
non ricorsivo, `/dev` tmpfs con bind dei singoli device
(null/zero/full/random/urandom/tty) + devpts + shm, tmpfs su `run`,
bind selettivo delle sottocartelle del repo in `/mnt/tushios/`
(`iso packages repo scripts docs out`; **mai `.build-env`**, ricorsione).
Cleanup in trap: uccide i processi radicati nel chroot (es. gpg-agent)
e smonta in ordine inverso.

## Build ISO: PROVATA end-to-end (2026-12-19 sera, workstream BUILD)

Prima ISO prodotta: `out/tushios-2026.12.19-x86_64.iso`, **2,6 GB**
(target spec 2,5–3,5 GB), label `TUSHIOS_2026_12`, El Torito BIOS
(syslinux) + UEFI (GRUB), kernel linux-lts + initramfs (microcode
incorporato), squashfs zstd-15 da 2,3 GB, 1032 pacchetti in
`arch/pkglist.x86_64.txt`. SHA256 in `out/SHA256SUMS`. Log completi in
`docs/test-evidence/build/` (prefetch, repo-build, mkarchiso-1/2,
iso-verify). Tempi su questo host a nice 19: prefetch ~20 min
(chiusura 1033 pacchetti, cache 2,1 GB), calamares ~7 min, mkarchiso
~12 min (installazione ~4, squashfs ~5, xorriso ~2).

Procedura completa da zero (tutto offline nel chroot, download solo
host-side):

```sh
# 1. Prefetch: profilo + makedepends/depends calamares.
#    prefetch-packages.sh salta i pacchetti locali [tushios] e scarica
#    anche multilib.db (iso/pacman.conf lo dichiara: pacstrap offline
#    richiede il .db anche senza pacchetti lib32).
.build-env/prefetch-packages.sh -f iso/packages.x86_64 \
  cmake extra-cmake-modules ninja qt6-tools qt6-translations libglvnd \
  polkit-qt6 kpmcore kcoreaddons ki18n kwidgetsaddons libpwquality \
  qt6-declarative qt6-svg yaml-cpp icu parted python polkit qt6-base

# 2. Makedepends nel chroot, da root, offline (mai -y, mai makepkg -s:
#    sudo di builder non eleva su questo host).
.build-env/enter-chroot.sh pacman -S --needed --noconfirm \
  cmake extra-cmake-modules ninja qt6-tools qt6-translations libglvnd \
  polkit-qt6 kpmcore kcoreaddons ki18n kwidgetsaddons libpwquality \
  qt6-declarative qt6-svg yaml-cpp icu parted python polkit qt6-base

# 3. Tarball calamares host-side nella cartella del PKGBUILD
#    (Codeberg blocca l'IP egress: HTTP 429; sorgente dal mirror
#    Debian, vedi docs/CALAMARES-PACKAGE.md), poi pacchetti locali:
cp .build-env/calamares_3.4.3.orig.tar.xz \
   packages/calamares/calamares-3.4.3.tar.xz
./scripts/repo.sh            # calamares + tushios-* + repo-add
rm packages/calamares/calamares-3.4.3.tar.xz
#    Giri successivi senza ricompilare calamares:
./scripts/repo.sh --only tushios-branding,tushios-welcome,tushios-updater,tushios-calamares-config

# 4. ISO (build-iso.sh patcha pacstrap, pre-semina i sync DB
#    core/extra/multilib/tushios nel target, poi mkarchiso -v).
#    FORCE=1 se RAM disponibile < 2048 MB (a 1,3 GB ha funzionato).
FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh
```

Pezzi dell'ambiente aggiunti/fixati in questa ondata:

- **`.build-env/patch-pacstrap.sh`** (idempotente, chiamato da
  build-iso.sh): `chroot_setup` di pacstrap riscritto con lo schema
  mount di enter-chroot.sh (proc, /sys bind, /dev tmpfs + bind device,
  devpts/shm, tmpfs run/tmp; niente sysfs/devtmpfs/efivarfs vietati) +
  `pacmode=-S`. Backup `.orig-tushios` nel chroot. Un update di
  arch-install-scripts sovrascrive la patch: rilanciare lo script.
  `unshare --fork --pid` (pacman via pacstrap) da root funziona.
- **`build-iso.sh`**: pre-semina sync DB nel target
  (`archroot/root/work/x86_64/airootfs/var/lib/pacman/sync/`,
  tushios.db dal repo locale), controllo repo popolato,
  `CLEAN_WORK=1` per workdir pulita (i marker `_run_once` di mkarchiso
  altrimenti saltano passi gia' fatti: cambiando profilo serve
  CLEAN_WORK o rimozione marker mirata).
- **`prefetch-packages.sh`**: scarica anche `multilib.db`, salta
  `calamares`/`tushios-*` (repo locale, non in core/extra).
- **`scripts/repo.sh`**: nel chroot niente `makepkg -s` (sudo non
  eleva, niente rete: deps preinstallate da root, makepkg le verifica);
  `MAKEFLAGS=-j2` + `CMAKE_BUILD_PARALLEL_LEVEL=2` (ninja ignora
  MAKEFLAGS), nice 19, `--only NOME` per sottoinsiemi.
- **`scripts/lib/common.sh`**: schema mount chroot allineato a
  enter-chroot.sh (prima `--rbind /sys` e `/dev`: smontaggio rotto su
  questo host) + kill processi radicati nel chroot nel cleanup.
- **Lock chroot**: un processo orfano `pacstrap -N` (unshare appeso,
  PPID 1, 0 CPU, da un test precedente) teneva `.chroot.lock` e
  bloccava il prefetch: terminato a mano. Se il lock risulta occupato
  senza sessioni vive, cercare processi con fd sul lock / root nel
  chroot prima di forzare.

Fix al profilo/pacchetti emersi dalla prima ISO (commit separati):

- `iso/pacman.conf`: **CheckSpace disattivato** (target pacstrap non
  e' un mountpoint).
- `iso/profiledef.sh`: via `declare -A file_permissions` — sourciato
  dentro `_read_profile()` rendeva l'array locale e i permessi non
  venivano applicati (shadow 644, firstboot non eseguibile).
- Bootloader: niente initrd `intel/amd-ucode.img` separati (microcode
  incorporato nell'initramfs, mkarchiso non copia gli .img: riferirli
  rompe il boot); percorsi memtest reali
  (`memtest86x64.efi`, `memtest`).
- PKGBUILD tushios-*: file locali in sottocartelle solo con
  `nome::file://$startdir/percorso` (ne' `nome::percorso` ne'
  percorso relativo funzionano con makepkg).
- Calamares: sorgente 3.4.3 dal mirror Debian (Codeberg 429 sull'IP
  egress), sha256 verificato contro il .dsc Debian.

Limiti residui: pacchetti/repo locale **non firmati**
(`SigLevel = Optional TrustAll` solo nel pacman.conf di build, mai
nella live); boot/installazione in VM da verificare (workstream QA);
RAM disponibile bassa e variabile: build a nice 19, mksquashfs usa
4 processori di default (ha retto con ~0,6–1,4 GB disponibili).

## Problemi incontrati e fix (tutti in `.build-env/*.sh`, documentati inline)

1. **Soglia RAM 800 MB** bloccava il setup con ~418 MB disponibili:
   abbassata a 300 MB (estrazione zstd 1 thread + pacman a nice 19 ci
   stanno; la soglia alta resta per mkarchiso in `build-iso.sh`).
2. **Estrazione tar EPERM su chown** (`var/games` gid 50,
   `var/lib/libuuid` uid 971): il workspace è setgid con gid 65534
   (nogroup) e i file nati con quel gid non sono chown-abili nemmeno
   da root. Fix: `chmod g-s` sulla tmp dir di estrazione.
   Le capability xattr del bootstrap (`security.capability`) vengono
   ignorate da GNU tar: ping & co. senza capability, irrilevante.
3. **Radice chroot 0770 root:nogroup** (ereditata dalla tmp dir):
   l'utente `alpm` del sandbox pacman non attraversava `/`.
   Fix: normalizzazione `chmod 755` + `chown 0:0` a ogni setup.
4. **Proxy perso con `env -i`**: `enter-chroot.sh` passa le variabili
   `*_proxy` dell'host (mai su disco/log). Non basta comunque: vedi
   "Rete" sopra.
5. **Mount appesi**: `--rbind /dev` e `/sys` portavano i submount host
   e lo smontaggio falliva; in più `do_mount` prende il target come
   ultimo argomento e le opzioni `-o` dopo il target rompevano il
   cleanup di tmpfs/devpts. Fix: schema mount nuovo (sopra) + `-o`
   prima del target + kill dei processi radicati nel chroot.
6. **CheckSpace** e **pacstrap -Sy**: vedi sopra.

## Pulizia mount (se qualcosa resta appeso)

```sh
grep "$PWD/.build-env/archroot" /proc/mounts   # deve essere vuoto
umount -R ~/workspace/tushios/.build-env/archroot   # solo sotto archroot
```

Nota: ogni exec dell'ambiente ha il suo mount namespace, quindi i
mount di una sessione morta non sopravvivono alla sessione stessa;
il controllo serve dentro la stessa sessione/lavoro lungo.
