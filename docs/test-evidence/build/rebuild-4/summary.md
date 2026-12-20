# Rebuild 4 — quarta ISO (2026-12-20 ~00:20-00:32 CET)

Delta dalla terza ISO verificata (SHA `9e205338…`, desktop PASS):
fix H/I/J committati (Plymouth, LUKS, Calamares palette/QSS, updater
0.1.1, branding pkgrel5, welcome pkgrel3, calamares-config pkgrel9,
plymouth/orca stack/kdeconnect/carlito/caladea/qt6-translations,
sysctl/sshd, perf, ufw KDE Connect) + K2 (Preferiti Kickoff, via avvio
precoce kactivitymanagerd, commit `5b3966b`, entrato prima della build).

## Correzioni pre-build (rebuild-4)

- **Regressione Plymouth live**: I3 (`5c9f181`, basata sul drop-in
  pre-J1) aveva sovrascritto `mkinitcpio.conf.d/tushios.conf` perdendo
  l'hook `plymouth` di J1 (`f17c345`). Ripristinato dopo `udev`,
  mantenendo zstd `-9` di I3 — commit `2df5e1c`.
- **postinstall.sh in working tree** (hook plymouth installato +
  `Theme=tushios` prima di `mkinitcpio -P`, accenti): integrato,
  sha256 PKGBUILD allineata, pkgrel 8→9 — commit `1477174`.
- **SHA PKGBUILD locali: 66/66 OK** (calamares, branding, calamares-
  config, updater, welcome; unico stantio era postinstall.sh).

## Prefetch + pacchetti locali

- DB sync riusati (2026-12-19 18:37, stessa base della 3ª ISO) per
  massimo riuso cache: chiusura 1050 pacchetti ufficiali, **27 mancanti**
  scaricati host-side a 8 paralleli (plymouth, orca/speech-dispatcher/
  espeak-ng + dipendenze, kdeconnect + dipendenze, ttf-carlito/caladea).
  Cache finale: 1097 pacchetti.
- Rebuild locali (`scripts/repo.sh --only …`, log `repo-build.log`):
  branding 0.1.0-5, welcome 0.2.0-3, updater 0.1.1-1,
  calamares-config 0.1.0-9; calamares 3.4.3-1 riusato. `repo-add` OK
  (5 pacchetti, non firmati come da prassi test).

## ISO

- Build pulita: `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`
  (nice 19/ionice idle, mksquashfs **4 processors**, zstd-15 blocco 1M),
  ~12,8 min, rc=0, log `mkarchiso.log`. Nessun errore; warning solo
  `.pacnew` attesi (backup file airootfs, incluso
  `etc/plymouth/plymouthd.conf.pacnew`: la copia airootfs con
  `Theme=tushios` è quella attiva).
- File: `out/tushios-2026.12.19-x86_64.iso` (data UTC nel chroot;
  terza ISO preservata come `…iso.9e205338.bak`)
- Dimensione: **2 772 926 464 byte (2,6 GiB)**
- SHA256: **`9dcc5f7fb790791b89801a97349c9be1b4aa1989f3ac05749ecab99f52ac3e19`**
  (`sha256sum -c out/SHA256SUMS` OK; `airootfs.sha512` OK)

## Verifica contenuto (workdir mkarchiso, niente boot test)

- `pkglist.x86_64.txt`: **1059 pacchetti**; presenti plymouth
  26.134.222-3, orca 51.2-1, speech-dispatcher 0.12.1-3, espeak-ng
  1.52.0-1, kdeconnect 26.12.0-1, ttf-carlito 20230509-2,
  ttf-caladea 20200113-4, qt6-translations 6.12.1-1, calamares
  3.4.3-1, tushios-branding 0.1.0-5, tushios-calamares-config
  0.1.0-9, tushios-updater 0.1.1-1, tushios-welcome 0.2.0-3.
- **initramfs** (213 MiB): `lsinitcpio` contiene `hooks/plymouth`,
  `etc/plymouth/plymouthd.conf`, tema completo
  `usr/share/plymouth/themes/tushios/` (logo, progress, .plymouth,
  .script) — estratto in `lsinitcpio-plymouth.txt`.
- airootfs: HOOKS live con `plymouth` dopo `udev`;
  `Theme=tushios`; drop-in `sysctl.d/98-tushios-hardening.conf`,
  `ssh/sshd_config.d/10-tushios-hardening.conf`; ufw KDE Connect
  1714:1764 tcp+udp solo LAN privata.
- Calamares installato: `partition.conf`
  `enableLuksAutomatedPartitioning: true`, `luksGeneration: luks1`;
  postinstall con hook plymouth + encrypt condizionale LUKS;
  branding `stylesheet.qss`, slideshow 3 slide, versione 0.1-alpha.

Prossimo passo (altro agente): boot test + test installazione
(incluso LUKS) su questa ISO.
