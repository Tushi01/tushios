# Rebuild 5 — ISO5 (2026-12-20 ~00:49–01:07 CET)

Build da HEAD **`336bcba`** (audit superficie di rete incluso: arrivato
e committato prima del lancio di mkarchiso; al primo controllo le sue
modifiche airootfs erano non committate, ho atteso il commit invece di
buildare da stato sporco). Delta ISO4 (`5a70d5e`, SHA `9dcc5f7f…`) →
`336bcba`: visual polish `7205ed1`, perf `d28c905`, updater 0.1.2
`eeead91`, i18n/a11y `f49909b`, Calamares audit pkgrel10 `4388686`,
default-apps `5063525` (skanpage/sane-airscan/nss-mdns/kdialog nuovi),
welcome pkgrel5 `4606908`, sicurezza rete `336bcba`, più docs/test
(`e8d37bd`, `8cb5dde`, `b4c8491`, `3dd725a`, `964849e`, `2e4381f`,
`7bde7df`). Working tree pulito a inizio build (solo evidenze mie).

## ISO4 preservata

`out/tushios-2026.12.19-x86_64.iso.9dcc5f7f.bak` (mv prima della build,
inode intatto per la VM QEMU ISO4 in corso; SHA256 riverificato
`9dcc5f7fb790791b89801a97349c9be1b4aa1989f3ac05749ecab99f52ac3e19`).

## Prefetch (DB ISO4 riusati, niente re-sync)

`prefetch-packages.sh` riscarica i sync DB: per non spostare le
versioni upstream ho replicato la sua logica coi DB ISO4 esistenti
(2026-12-19 18:37, hash in `sync-db-before.txt`): risoluzione offline
nel chroot (dbpath vuoto) della chiusura di `iso/packages.x86_64`,
download host-side dei soli mancanti. Chiusura ufficiale **1060**
pacchetti, **10 mancanti** scaricati da geo.mirror (skanpage 26.12.0-1,
sane-airscan 0.99.38-1, nss-mdns 0.15.1-3, kdialog 26.12.0-1 +
ksanecore, sane, libgphoto2, gd, net-snmp, libieee1284), firme incluse.
Cache finale completa: 0 mancanti, 1111 pacchetti in cache.

## Pacchetti locali rebuildati

`scripts/repo.sh --only tushios-branding,tushios-welcome,tushios-updater,tushios-calamares-config`
(log `repo-build.log`, rc=0, sha256sums PKGBUILD verificate da makepkg,
nessuna correzione necessaria). `repo/` contiene esattamente:
calamares 3.4.3-1 (riusato), tushios-branding **0.1.0-6**,
tushios-calamares-config **0.1.0-10**, tushios-updater **0.1.2-1**,
tushios-welcome **0.2.0-5** (+ db/files, non firmati come da prassi).

## ISO5

- Build pulita `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`
  (nice 19/ionice idle, QEMU ISO4 attivo in parallelo), rc=0,
  ~17,9 min, log `mkarchiso.log`, nessun errore (solo `.pacnew` attesi).
- File: `out/tushios-2026.12.19-x86_64.iso` (profilo letto prima di
  mezzanotte UTC; nome uguale a ISO4, da qui il `.bak` preventivo)
- Dimensione: **2 784 280 576 byte (2,6 GiB)**
- SHA256: **`c97b456a20e6429810bac104821f95eb5aceb8a668b642bad57034341c105613`**
  (`sha256sum -c out/SHA256SUMS` OK; `airootfs.sha512` OK)
- pkglist: **1069 pacchetti** (ISO4: 1059, +10 = 4 nuovi + 6 dipendenze;
  1060 chiusura ufficiale + calamares e sue 4 deps extra + 4 tushios-*)

## Verifica contenuto (workdir mkarchiso, dettaglio `content-checks.txt`)

- updater: `VERSION="0.1.2"`, `--rollback` presente (18 occorrenze).
- calamares-config pkgrel10: `mount.conf` e `displaymanager.conf`
  presenti; unpackfs con entry kernel
  `/run/archiso/bootmnt/arch/boot/x86_64/vmlinuz-linux-lts` → `/boot/`;
  `kernel_params:` in grubcfg.conf; LUKS
  `enableLuksAutomatedPartitioning: true`, `luksGeneration: luks1`.
- initramfs (213 MiB, elenco in `lsinitcpio-plymouth.txt` via parsing
  cpio+zstd host-side, lsinitcpio assente nel chroot di build):
  `hooks/plymouth`, `etc/plymouth/plymouthd.conf` (`Theme=tushios`),
  tema `usr/share/plymouth/themes/tushios/` completo. HOOKS live con
  `plymouth` dopo `udev`.
- Accento `AccentColor=37,99,235` (`#2563EB`), nessun `0,103,192`;
  avatar `etc/skel/.face.icon` PNG 256×256; `showdesktop` solo in un
  commento; GRUB background 1920×1080.
- Niente symlink `flatpak-system-helper.service` in
  multi-user.target.wants; `cups.socket` presente in sockets.target.wants.
- mimeapps: 26× `vlc.desktop`; handler `.exe`/`.msi`
  (`application/x-msdownload`, `application/x-msi`,
  `application/vnd.microsoft.portable-executable` →
  `tushios-exe-info.desktop`, presente).
- skanpage/sane-airscan/nss-mdns/kdialog in pkglist alle versioni sopra.
- Orca: `[orca.desktop] _launch=Meta+Alt+S,…`; kxkbrc `LayoutList=it`
  generato da tushios-firstboot solo in live (assente in skel di proposito).
- Sicurezza `336bcba`: avahi publish-hinfo/workstation/domain=no,
  bluetooth Discoverable/PairableTimeout=180, NM `ipv6.ip6-privacy=2`.

## Delta post-ISO5 (arrivato durante la build, NON in ISO5)

`86caa67` (test boot ISO4), `db660f1` (docs utente), `f8e63d4`
(checklist VM ISO5): solo docs/test, nessun airootfs/pacchetto.
NET-04 (cups service→socket in calamares-config) resta proposta
post-ISO5, non applicata.

Prossimo passo (agente VM): boot test + installazione (incluso LUKS)
su ISO5 `c97b456a…`.
