# Rebuild 10 — ISO10 Wine + igiene live (2026-12-20 20:01–20:17 CET)

Decisione coordinatore dopo verdetto ISO9: installato PASS 2/2 leva
`glfinish,triple`; live TCG/virtio/llvmpipe kwin crash loop, nessuna
variabile vince desktop visibile (welcome/effetti/triple-only/QPainter
esclusi, softpipe stabile ma nero). Limite live+llvmpipe in
emulazione TCG documentato, **non dimostrato su KVM/virgl/hardware**.
RC chiusa, niente altro A/B live TCG: ISO10 = Wine + igiene live.

Build da HEAD `1abe98b` + working tree ISO10 (questo commit),
`FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`, rc=0, ~16 min
(RAM disponibile ~1,3 GiB a inizio, da qui FORCE).
ISO9 preservata: `out/…iso.175a911b.bak-iso9`, SHA verificata
`175a911b…baf0` su originale e copia. ISO8 backup invariato.

## ISO10

- File: `out/tushios-2026.12.20-x86_64.iso`
- Dimensione: **3.077.603.328 byte (2,87 GiB / 3,08 GB)**, dentro
  target 2,5–3,5 GB. Delta vs ISO9 +287.916.032 byte (~275 MiB,
  stima era ~200 MiB: squashfs Wine comprime meno del previsto).
- SHA256: **`eaad029786d4ac2ba2a8646948b11966c9de2dfd3a9c577b85a32492af5d4aeb`**
  (`sha256sum -c out/SHA256SUMS` OK, `airootfs.sha512` OK)
- Pacchetti: **1103** (ISO9 1074, +29: wine 11.23-1, wine-mono
  11.3.0-1, wine-gecko 2.47.4-2, winetricks 20260125-2, vkd3d 2.1-1,
  icoutils 0.32.3-4, ntsync-autoload, cabextract, catena perl
  icoutils, `tushios-windows-apps 0.2.0-1`; welcome 0.2.0-7→-8).
  Diff pkglist completo in `content-checks.txt`.
- Cache: chiusura ufficiale 1093 pacchetti riverificata offline sui
  DB esistenti, **0 mancanti** (prefetch Wine già presente, nessun
  download, nessun refresh mirror: versioni stabili vs ISO9).
- Repo locale: `scripts/repo.sh --only tushios-welcome,tushios-windows-apps`
  → welcome 0.2.0-8, windows-apps 0.2.0-1, db 6 pacchetti
  (`repo-build.log`). Contenuto pkg verificato: `/usr/bin/tushios-windows`,
  handler+menu desktop, `recipes.json`.

## Wine / handler / welcome

- `iso/packages.x86_64`: set raccomandato docs/WINDOWS-APPS.md.
- Handler: `tushios-exe-info` rimosso (binario, desktop, riga
  `profiledef.sh`); skel `mimeapps.list` 4 MIME →
  `tushios-windows-handler.desktop`.
- Welcome: scheda «Hai un programma Windows?» (dialogo con avviso
  «vede i tuoi file» + pulsante Apri Programmi Windows), riga Aiuto
  aggiornata, pkgrel 8.

## Igiene live (basso rischio)

- Skel welcome: `X-KDE-autostart-after=panel` ripristinato (il file
  skel maschera quello del pacchetto e lo aveva perso) +
  `X-GNOME-Autostart-Delay=25`; ritardo vero 25 s solo live+autostart
  in `tushios-welcome.py` (`autostart_delay_ms`, QTimer prima di
  `show()`; installato/manuale immediato).
- drkonqi solo-live: drop-in utente launcher@+pickup
  `ConditionKernelCommandLine=!archisolabel` (stesso pattern sicuro
  di `reflector.service.d`; installato resta attivo, coredump restano).
- reflector-live/flathub: `Nice=10` + `IOSchedulingClass=idle`.
  OnBootSec **non** applicato: sono servizi con stamp/dispatcher NM,
  convertirli in timer cambierebbe la semantica retry (rischio non
  basso per il beneficio).

## Verifica contenuto (`content-checks.txt`)

**42 PASS / 0 FAIL** su workdir airootfs + verifiche su squashfs
reale via unsquashfs (wine/tushios-windows eseguibili, 4 MIME,
scheda welcome, after=panel, leva, exe-info assente, sha512 OK):
wine/handler/menu/recipes, mime 4/4, welcome scheda+delay, igiene,
leva `glfinish,triple`, LP, greeter software, coredump cap, boot
UEFI/BIOS, niente segreti/docs in ISO.

## Test (dichiarati: host + airootfs ISO10 in chroot, NON VM)

- Host: welcome 37 test OK (12 GUI skip, PyQt6 assente host),
  windows-apps 34 OK (1 skip).
- **Nell'airootfs ISO10** (chroot, PyQt6/Wine veri dell'ISO):
  welcome **37/37 OK** incl. GUI scheda Windows e griglia 8 schede;
  windows-apps **34/34 OK** incl. GUI; `tushios-windows --check`
  «Supporto programmi Windows: pronto», 25 ricette;
  `wine --version` = wine-11.23; **wine cmd vero**:
  `wine cmd /c echo` → `TUSHIOS-WINE-OK`, Windows 10.0.19045,
  prefix creato 200 MiB.
- **Non fatto**: boot live/installato ISO10 in VM, desktop leva,
  GUI Programmi Windows a video, kit e2e 7-Zip/Notepad++.
  Host con ~1,1 GiB RAM disponibile e contesa altri agenti;
  live desktop bloccata dal limite TCG noto (non riprovata, da
  decisione). Prossimo gate: installato ISO10 (disco host-side o
  KVM/hardware) + kit e2e `TEST_MSI=1`.
