# Rebuild 9 — ISO9 RC (2026-12-20 16:54–17:09 CET)

Build da HEAD **`8190ae7`** (`build-head.txt`, working tree `iso/`
pulito a inizio, leva `TUSHIOs_KWIN_LEVER=glfinish,triple` in
`iso/airootfs/etc/tushios/kwin-software-renderer.conf`, commit
`2c57b50`). Durante la build HEAD è avanzato a `83ce8a8` (solo
docs/scripts github, `git diff 8190ae7 HEAD -- iso/` vuoto): ISO9 =
contenuto `iso/` di `8190ae7`.

Delta ISO9 vs ISO8: zero pacchetti nuovi. Drop-in kwin
`plasma-kwin_wayland.service.d/10-tushios-llvmpipe.conf`
(`LP_NUM_THREADS=1`, `057c6a3`) + `15-tushios-kwin-envfile.conf`
(EnvironmentFile runtime) + meccanismo condizionale renderer
software (`28331b9`): `tushios-kwin-renderer` 755, unit utente,
symlink `plasma-workspace.target.wants/`, preset utente, gate
`glfinish,triple` (A/B installato ISO8 PASS 2/2 fresh boot,
evidenze `test-evidence/install-hostside-08/`). **Wine fuori da
ISO9** (ISO10): assente da pkglist e airootfs.

## ISO8 preservata

Prima della build (stesso nome file) QEMU installato residuo
(pid 38717, 94% CPU, contendeva RAM; sessione già evidenziata,
screenshot salvati in `install-hostside-08/`) fermato, poi:
`out/tushios-2026.12.20-x86_64.iso.4802c7da.bak-iso8`, SHA256
verificata su originale e copia:
`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`.

## ISO9

- Build pulita `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`,
  rc=0, 15:54–16:09 UTC (~15 min, RAM disponibile 1371 MB a inizio,
  da qui FORCE), log `mkarchiso.log`, nessun errore. Sync DB
  core/extra/multilib invariati prima/dopo (`sync-db-before.txt`).
- File: `out/tushios-2026.12.20-x86_64.iso`
- Dimensione: **2.789.687.296 byte (2,6 GiB)**, identica a ISO8
  (1.362.152 settori xorriso)
- SHA256: **`175a911bb61535531e5a1ad8c748ec56db97afe59932cf02a3661a9a04eabaf0`**
  (`sha256sum -c out/SHA256SUMS` OK; `airootfs.sha512` OK)
- pkglist: **1074 pacchetti, identica a ISO8** (diff vuoto,
  `pkglist.x86_64.txt`); kwin 6.8.4-3, mesa 1:26.3.2-2,
  calamares 3.4.3-1, vulkan-swrast presente, Wine/`tushios-keyring`
  assenti.

## Verifica contenuto (`content-checks.txt`)

**57 PASS / 0 FAIL** (45 su airootfs workdir + 12 su squashfs reale
via unsquashfs in chroot).

- Delta ISO9: gate conf identico a `iso/airootfs` con
  `lever=glfinish,triple` attivo; drop-in 10 (LP) e 15
  (EnvironmentFile) identici; renderer script identico e 755;
  unit/symlink wants/preset presenti e identici — tutto anche in
  squashfs reale.
- Anti-regressione ISO8: LP `environment.d`, coredump cap
  `MaxUse=512M`, skel kwinrc (BlurStrength=4)/breezerc
  (RoundedCorners=true), ICD lavapipe, greeter/ksplash software.
- Boot: BOOTx64/BOOTIA32.EFI, syslinux, grub, vmlinuz/initramfs
  linux-lts, airootfs.sfs+sha512, pkglist presenti.
- Segreti: niente `.env`/`id_rsa`/proxy in airootfs (solo
  `etc/brlapi.key` upstream); docs repo assenti in ISO.

Niente boot test in questo workstream (da compito). **GO
validazione VM subito**: live ISO9 desktop (leva applicata in
journal, environ kwin), Calamares, installato, BIOS secondo gate RC.
Nessun claim di boot ISO9 finché mancano le evidenze.
