# Rebuild 8 — ISO8 (2026-12-20 14:13–14:31 CET)

Build da HEAD **`32aaca2`** (`build-head.txt`, working tree pulito a
inizio). Durante la build HEAD è avanzato a `e7e844c` (agente Wine,
solo `docs/WINDOWS-APPS.md` + `packages/tushios-windows-apps/`):
`git diff 32aaca2 HEAD -- iso/` vuoto, quindi ISO8 = contenuto ISO di
`32aaca2`. Delta `iso/` da ISO7 (`fb00134`): 5 file.

- `ec29a6b` fix kwin llvmpipe: `etc/environment.d/10-tushios-llvmpipe.conf`
  con `LP_NUM_THREADS=1` (bisezione ISO7: virtio 3/3 stabili ≥10 min
  con fix, crash <60 s senza).
- `00c3421` `vulkan-swrast` in `iso/packages.x86_64` (lavapipe).
- `6cb9897` `etc/systemd/coredump.conf.d/10-tushios.conf` (cap coredump).
- `ebb799e`+`33952bf` skel `kwinrc` (ID effetti Plasma 6, BlurStrength 4)
  e `breezerc` (RoundedCorners).

Docs (PERF/VULKAN/CRASH/WINDOWS-APPS/GITHUB) **non** finiscono in ISO:
verificato assenti in airootfs. **Wine NON in ISO8** (decisione
post-gate): assente da `iso/packages.x86_64`, pkglist e airootfs
(niente `/usr/bin/wine*`), pur essendo prefetched in cache.

## ISO7 preservata

`out/tushios-2026.12.20-x86_64.iso.fb5fc1b9.bak-iso7`
(2.786.983.936 byte), SHA256 verificata su originale e copia:
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`.

## Prefetch / sync DB: refresh 13:01, 10 pacchetti scaricati host-side

I sync DB erano stati ri-sincronizzati alle 13:01 (prefetch Wine,
hash in `sync-db-before.txt`, diversi da rebuild-7): versioni mosse.
Chiusura ufficiale verificata offline coi DB correnti (160 target →
1065 pacchetti): 9 mancanti in cache (mesa/vulkan-* 26.3.2-2,
kwin 6.8.4-3, libdisplay-info 0.4.0-1, libnvme 1.17-1,
tesseract 5.5.6-1) scaricati host-side + `.sig`, DB congelati
(niente re-sync). Primo tentativo build fallito in pacstrap
(`mkarchiso-attempt1.log`): mancava `cracklib 2.10.4-1`
(dipendenza locale Calamares via libpwquality, fuori dalla chiusura
ufficiale); scaricato host-side, secondo tentativo OK. Nessun fix
nel repo necessario: era solo cache incompleta rispetto ai DB.

Pacchetti locali riusati da `repo/` senza rebuild (versioni invariate):
calamares 3.4.3-1, tushios-branding 0.1.0-6,
tushios-calamares-config 0.1.0-13, tushios-updater 0.1.3-2,
tushios-welcome 0.2.0-7. `tushios-keyring` assente.

## ISO8

- Build pulita `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`, rc=0,
  13:16:39–13:31:15 UTC (~15 min), log `mkarchiso.log`, solo warning
  attesi (firmware moduli, pacnew, SBAT grub). Nessun QEMU in parallelo.
- File: `out/tushios-2026.12.20-x86_64.iso`
- Dimensione: **2.789.687.296 byte (2,6 GiB)**, +2.703.360 vs ISO7
  (1.362.152 settori xorriso)
- SHA256: **`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`**
  (`sha256sum -c out/SHA256SUMS` OK ISO5+ISO8; `airootfs.sha512` OK)
- pkglist: **1074 pacchetti** (+1 vs ISO7: `vulkan-swrast 1:26.3.2-2`).
  Bump da refresh DB: cracklib 2.10.4-1, kwin 6.8.4-3,
  libdisplay-info 0.4.0-1, libnvme 1.17-1, mesa 1:26.3.2-2,
  tesseract 5.5.6-1, vulkan-intel/mesa-implicit-layers/radeon 1:26.3.2-2
  (diff completo in `content-checks.txt`).

## Verifica contenuto (`content-checks.txt`)

**0 FAIL reali** (40 PASS + prova squashfs; unico FAIL grezzo = falso
positivo scan `.pem` su CA certs pubblici, corretto e documentato).

- Delta ISO8: `LP_NUM_THREADS=1` attivo e file identico a
  `iso/airootfs`; coredump.conf.d identico, `MaxUse=512M` attivo;
  skel kwinrc/breezerc identici, `BlurStrength=4`, `blurEnabled=true`,
  `RoundedCorners=true`; ICD lavapipe `lvp_icd.json` presente
  (api 1.4.363, `libvulkan_lvp.so`); Wine assente ovunque.
- Anti-regressione ISO7: greeter/ksplash software ancora presenti,
  Discover notifier Exec+Hidden, firstboot 755, resolved mascherato,
  Plymouth Theme=tushios, cups.socket live, FeedbackLevel=0.
- Boot: BOOTx64/BOOTIA32.EFI, syslinux, grub, vmlinuz/initramfs
  linux-lts, airootfs.sfs+sha512, pkglist presenti.
- Segreti: niente `.env`/`id_rsa`/proxy in airootfs (solo CA `.pem`
  pubblici e `etc/brlapi.key` upstream); docs repo assenti in ISO.
- Squashfs reale (unsquashfs via chroot): i 4 file delta + greeter/
  ksplash estratti, identici a `iso/airootfs`, LP attivo.

Niente boot test in questo workstream (da compito). **Pronta per VM**:
live ≥10 min virtio (kwin stabile atteso col fix LP), Calamares,
installato — passo separato subito dopo.
