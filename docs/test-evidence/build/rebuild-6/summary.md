# Rebuild 6 — ISO6 (2026-12-20 ~08:44–09:02 CET)

Build da HEAD **`d627072`** (30 commit da ISO5 `336bcba`, working tree
pulito a inizio, solo evidenze rebuild-6 durante). Delta contenuto:
firstboot retry (dispatcher NM + timer), kup, cups.socket su installato,
welcome 0.2.0-7, updater 0.1.3-2 (+depends fakeroot), feedback KDE off,
calamares-config 0.1.0-13 (autologin checkbox, swap new-style,
SNAPPER_CONFIGS set_kv), launcher Orca visibile, systemd-resolved
mascherato, fakeroot in packages. `tushios-keyring` scheletro NON in ISO.

## ISO5 preservata

`out/tushios-2026.12.19-x86_64.iso.c97b456a.bak` copiata prima della
build, SHA256 riverificata
`c97b456a20e6429810bac104821f95eb5aceb8a668b642bad57034341c105613`.
L'originale `out/tushios-2026.12.19-x86_64.iso` resta al suo posto
(ISO6 ha nome 2026.12.20, nessuna sovrascrittura).

## Prefetch (DB riusati, niente re-sync)

Logica prefetch-packages.sh replicata coi sync DB esistenti
(2026-12-19 18:37, hash in `sync-db-before.txt`, invariati dopo):
chiusura ufficiale **1064** pacchetti, **3 mancanti** scaricati
host-side da geo.mirror con firme: kup 6.8.4-1, libgit2 1:1.9.8-1,
llhttp 9.3.1-1. fakeroot 2:1.37.2-1 già in cache. Cache finale
completa: 0 mancanti.

## Pacchetti locali rebuildati

`scripts/repo.sh --only tushios-calamares-config,tushios-welcome,tushios-updater`
(log `repo-build.log`, rc=0, sha256sums PKGBUILD tutte Passed:
calamares-config 30, updater 8, welcome 4). `repo/` contiene
esattamente: calamares 3.4.3-1 (riusato), tushios-branding 0.1.0-6
(riusato), tushios-calamares-config **0.1.0-13**, tushios-updater
**0.1.3-2**, tushios-welcome **0.2.0-7** (+ db/files, non firmati).
SHA256 PKGBUILD: calamares-config `cfbbac24…`, welcome `8976b58d…`,
updater `cc210c8e…`, branding `45f708b3…`, calamares `e7d5e514…`.

## ISO6

- Build pulita `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`
  (nice 19/ionice idle, mksquashfs multi-processor), rc=0, ~14 min
  (07:45:57–07:59 UTC), log `mkarchiso.log`, nessun errore (solo
  warning permessi directory/pacnew attesi).
- File: `out/tushios-2026.12.20-x86_64.iso`
- Dimensione: **2 786 983 936 byte (2,6 GiB)**
- SHA256: **`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`**
  (`sha256sum -c out/SHA256SUMS` OK per ISO5+ISO6; `airootfs.sha512` OK)
- pkglist: **1073 pacchetti** (ISO5 1069; diff esatto: +fakeroot,
  +kup, +libgit2, +llhttp, calamares-config 0.1.0-10→13, updater
  0.1.2-1→0.1.3-2, welcome 0.2.0-5→7; nessun pacchetto sparito)

## Verifica contenuto (workdir mkarchiso, dettaglio `content-checks.txt`)

38 PASS + 5 FAIL iniziali tutti riverificati come menzioni in
commento (nessuna chiave attiva): network-online, setAutoLogin,
ensureSuspendToDisk, pkexec nel launcher, NoDisplay Orca.

- Firstboot: dispatcher `99-tushios-firstboot` 755 root:root,
  `tushios-firstboot` 755, `tushios-flathub.timer` + symlink in
  timers.target.wants, niente Wants network-online attivo.
- calamares-config 13: `cups.socket` (niente `- name: cups`),
  `displayAutologin: true`/`doAutologin: false`, swap
  `userSwapChoices`+`initialSwapChoice: none` senza chiavi legacy,
  blocco `efi:`, `useLocale1: true`, LUKS `luksGeneration: luks1`,
  postinstall SNAPPER_CONFIGS via set_kv e `ufw default deny routed`.
- Welcome 7: scheda «Proteggi i tuoi file», `KUP_KCM = "kcm_kup"`,
  stamp `/var/lib/tushios/flathub-done`, lancio update `--pause`.
- Updater 0.1.3-2: `VERSION="0.1.3"`, launcher
  `Exec=/usr/bin/tushios-update --apply --pause` (niente pkexec
  esterno) + azione `--check --pause`, depends fakeroot nel .PKGINFO.
- Feedback: skel `PlasmaUserFeedback` con `FeedbackLevel=0`.
- Orca: `/usr/share/applications/tushios-orca.desktop` visibile
  (niente NoDisplay attivo), `X-KDE-Shortcuts=Meta+Alt+S`, skel
  `[tushios-orca.desktop] _launch=Meta+Alt+S,…`.
- resolved: mask → `/dev/null` + `disable systemd-resolved.service`
  nel preset 10-tushios. SDDM `Xsetup-tushios` 755 +
  `DisplayCommand=/etc/sddm/Xsetup-tushios`.
- Plymouth: hook dopo udev in HOOKS live, `Theme=tushios`, tema
  completo; initramfs (213 MiB) contiene hooks/plymouth,
  etc/plymouth/plymouthd.conf e tema tushios (elenco in
  `lsinitcpio-plymouth.txt`, parsing cpio+zstd host-side).
- cups live: symlink `cups.socket` in sockets.target.wants.
- `tushios-keyring` assente da pkglist e da repo/ (solo
  archlinux-keyring ufficiale).

Niente boot test in questo workstream (da compito): prossimo passo
VM ISO6 (live UEFI/BIOS, installazione Btrfs+LUKS, update/rollback,
criteri VM in CHECKLIST.md).
