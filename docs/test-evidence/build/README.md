# Evidenza build ISO — 2026-12-19 (workstream BUILD)

## Risultato

- ISO: `out/tushios-2026.12.19-x86_64.iso`
- Dimensione: 2.736.750.592 byte (2,6 GB; target spec 2,5–3,5 GB)
- SHA256: `ffed251642919f34986bb2508317594ec4a35e4f985f73e2ffd6698730b6ff7c`
  (`sha256sum -c out/SHA256SUMS` OK)
- Label: `TUSHIOS_2026_12`; El Torito BIOS (syslinux/isolinux) + UEFI
  (GRUB, BOOTx64.EFI + BOOTIA32.EFI), isohybrid MBR+GPT
- Kernel `vmlinuz-linux-lts` (linux-lts 6.18.68-2), initramfs 222 MB
  con microcode Intel+AMD incorporato, `airootfs.sfs` 2,45 GB
  (squashfs zstd livello 15, blocco 1M), 1032 pacchetti
  (`arch/pkglist.x86_64.txt` nell'ISO)
- Pacchetti locali nel repo [tushios] e nell'ISO: calamares 3.4.3-1,
  tushios-branding 0.1.0-3, tushios-welcome 0.2.0-1,
  tushios-updater 0.1.0-2, tushios-calamares-config 0.1.0-2
  (non firmati: TrustAll solo nel pacman.conf di build)

## Log in questa cartella (versionati: eccezione `!docs/test-evidence/**/*.log` in .gitignore)

- `prefetch.log` — chiusura 1033 pacchetti, cache 2,1 GB / 1062 pacchetti
- `install-makedepends.log` — makedepends calamares offline nel chroot
- `repo-build.log` — calamares compilato (~7 min), poi branding fallito
  (sintassi source locale, vedi sotto)
- `repo-build-2.log` — tushios-* buildati + repo-add [tushios]
- `mkarchiso-1.log` — prima ISO (permessi airootfs e riferimenti ucode
  bootloader sbagliati, vedi sotto)
- `mkarchiso-2.log` — ISO finale con i fix, workdir pulita
- `iso-verify.txt`, `iso-verify-final.txt` — xorriso El Torito/tree,
  permessi squashfs (shadow 600, tushios-firstboot 755)

## Tempi (host condiviso, nice 19, RAM disponibile 0,5–1,8 GB)

Prefetch ~20 min · calamares ~7 min · mkarchiso ~12 min a giro
(installazione pacchetti ~4, mksquashfs ~5, xorriso ~2).

## Errori incontrati e fix (commit nel repo)

1. Lock chroot tenuto da processo orfano `pacstrap -N` appeso
   (PPID 1, 0 CPU): terminato a mano.
2. Codeberg blocca l'IP egress (HTTP 429): sorgente calamares 3.4.3
   dal mirror Debian, sha256 verificato contro il .dsc
   (`574821f`).
3. `makepkg -s` impossibile nel chroot (sudo non eleva, niente rete):
   deps preinstallate offline, repo.sh senza -s nel chroot, --only,
   CMAKE_BUILD_PARALLEL_LEVEL=2 (`7983d9c`, `6ada4c5`).
4. Schema mount `--rbind /sys`+`/dev` in scripts/lib/common.sh rotto
   su questo host: allineato a enter-chroot.sh (`6bf5c4a`).
5. Source locali PKGBUILD: solo `nome::file://$startdir/percorso`
   funziona con makepkg (`ab058ab`, `4665822`).
6. CheckSpace nel pacman.conf di build: disattivato (`992bacf`).
7. `declare -A file_permissions` in profiledef.sh rendeva l'array
   locale a `_read_profile()`: permessi airootfs mai applicati
   (shadow 644, firstboot 644). Via il declare (`accb4be`).
8. Bootloader riferivano `intel/amd-ucode.img` assenti nell'ISO
   (microcode incorporato nell'initramfs) e percorsi memtest
   inesistenti: corretti (`accb4be`).

Ambiente (`.build-env/`, non versionato): `patch-pacstrap.sh`
(chroot_setup senza sysfs/devtmpfs + pacmode=-S), build-iso.sh con
pre-semina sync DB core/extra/multilib/tushios e CLEAN_WORK,
prefetch con multilib.db e skip pacchetti locali. Procedura completa
in `docs/BUILD-ENV.md`.

## Limiti residui

Boot/installazione in VM non verificati qui (workstream QA).
Pacchetti locali non firmati. Sorgente calamares da mirror Debian
finche' Codeberg blocca l'IP di build.

## Seconda ISO — rebuild post fix B-01..B-09 (2026-12-19 sera, workstream REBUILD)

Stesso nome file (versione = data), sovrascrive la prima in `out/`:

- ISO: `out/tushios-2026.12.19-x86_64.iso`
- Dimensione: 2.736.750.592 byte (2,6 GB; stessi settori della prima)
- SHA256: `256132af18cbf52defa7bdc91bf6748741910457ab079afe9eefedc4a540b5fa`
  (`sha256sum -c out/SHA256SUMS` OK; prima ISO: `ffed2516…`)
- Label `TUSHIOS_2026_12`, El Torito BIOS (syslinux) + UEFI (GRUB
  BOOTx64/BOOTIA32), isohybrid MBR+GPT; 1032 pacchetti, linux-lts
  6.18.68-2, plasma-desktop/workspace 6.8.4-1, sddm 0.21.0-7
- `airootfs.sfs` 2.453.835.776 byte (zstd, blocco 1M), sha512
  interno verificato OK sull'estratto dall'ISO

Pacchetti locali rebuildati (solo quelli cambiati da git log dopo la
prima ISO; `scripts/repo.sh --only tushios-branding,tushios-calamares-config`,
8 s, vecchie versioni rimosse dal repo, repo-add rigenerato):

- tushios-branding 0.1.0-3 → **0.1.0-4**: il fix SDDM italiano B-06
  (`f9938eb`) aveva cambiato `sddm/Main.qml` senza aggiornare
  sha256/pkgrel del PKGBUILD; corretti in `f346f25` (sha256
  `8f15f0c9…`, verificati tutti i 27 sha256sums)
- tushios-calamares-config 0.1.0-2 → **0.1.0-3** (pkgrel/sha gia'
  aggiornati in `8e4c887`, mancava solo la rebuild)
- Invariati: calamares 3.4.3-1, tushios-welcome 0.2.0-1,
  tushios-updater 0.1.0-2. Nessun pacchetto nuovo in
  `iso/packages.x86_64`: niente prefetch, cache esistente riusata.

Build: `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh` (RAM
disponibile ~966 MB), nice 19. **Interrotta da SIGTERM esterno**
dopo 7m17s durante mksquashfs (12%, `mkarchiso-3.log`; nessun OOM
registrato, mount puliti). Ripresa dalla stessa workdir pulita con
mkarchiso diretto nel chroot (marker `_run_once`: salta i passi
fatti; niente build-iso.sh per non ri-seminare i sync DB
nell'airootfs dopo il cleanup), 9m09s, rc=0 (`mkarchiso-3b.log`).
Contenuto equivalente a una build pulita in un giro: profilo
invariato tra i due run.

Verifica (`iso-verify-2.txt`, script `verify-iso-2.sh`, ~2 min):
xorriso El Torito/system area; tema GRUB presente nell'ISO
(`/boot/grub/themes/tushios/` theme.txt, background, 4 font pf2) e
referenziato da grub.cfg italiano; syslinux italiano ASCII-safe con
`/boot/syslinux/splash.png`; pkglist con branding 0.1.0-4 e
calamares-config 0.1.0-3; squashfs estratto dall'ISO: appletsrc
skel **identico al profilo** (`org.kde.panel`, fix B-01), Main.qml
con `Qt.locale("it_IT")`, icona installer `Icon=tushios`,
kscreenlockerrc/powerdevilrc in skel + rimozione nel postinstall,
networkd mascherato (`-> /dev/null`), shadow/gshadow 600,
tushios-firstboot 755.

Boot test di questa ISO: non eseguito qui (prossima ondata QA).
