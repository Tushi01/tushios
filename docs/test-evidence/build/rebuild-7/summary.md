# Rebuild 7 — ISO7 (2026-12-20 11:35–11:49 CET)

Build da HEAD **`fb00134`** (15 commit da ISO6 `d627072`, working tree
pulito a inizio, solo evidenze rebuild-7 durante). Delta contenuto ISO
esatto (3 file, +29 righe, `iso/`+`packages/`):

- `ac0197e` fix bisezione ISO6: greeter SDDM e ksplash in rendering
  software QtQuick. In guest (bisezione): greeter CPU 169–183% → 1,5%,
  RSS 340 → 146 MiB, desktop raggiunto; stesso percorso QRhi/gallium
  dei SIGSEGV greeter/ksplash ISO6 evitato al login/splash.
  - `etc/sddm.conf.d/20-tushios-theme.conf`: `[General]`
    `GreeterEnvironment=QT_QUICK_BACKEND=software` (unica via:
    drop-in systemd di sddm.service non propagato al greeter).
  - `etc/systemd/user/plasma-ksplash.service.d/20-tushios-software.conf`:
    `[Service]` `Environment=QT_QUICK_BACKEND=software`.
    Solo ksplash: plasmashell/kwin restano GL.
- `a89df1b` skel Discover notifier: `Exec=/usr/lib/DiscoverNotifier
  --check-delay 20` nella maschera autostart (`Hidden=true` invariato).

Il resto dei 15 commit è docs/test/evidenze (forense, bisezione,
controllo ISO5) e non entra in ISO. `iso/packages.x86_64` e
`packages/` invariati da `d627072`.

## ISO6 preservata

Nome ISO7 uguale a ISO6 (stessa data, `iso_version` da `date`):
`out/tushios-2026.12.20-x86_64.iso` sovrascritta dalla build solo
dopo copia `out/tushios-2026.12.20-x86_64.iso.b15e649f.bak`
(2 786 983 936 byte), SHA256 riverificata su originale e copia:
`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`.

## Prefetch: nessuno nuovo

Sync DB riusati senza re-sync (2026-12-19 18:37, hash in
`sync-db-before.txt`, identici a rebuild-6 e invariati dopo la
build). Chiusura ufficiale verificata offline coi DB esistenti
(logica `prefetch-packages.sh` senza download DB): 159 target
ufficiali → **1064 pacchetti, 0 mancanti in cache, 0 .sig mancanti**.

## Pacchetti locali: nessun rebuild, riuso repo

Versioni PKGBUILD invariate da ISO6, `repo/` riusato tale e quale
(niente `repo-build.log` in questo rebuild): calamares 3.4.3-1,
tushios-branding 0.1.0-6, tushios-calamares-config 0.1.0-13,
tushios-updater 0.1.3-2, tushios-welcome 0.2.0-7 (+ db/files, non
firmati). `tushios-keyring` scheletro assente da repo/ e ISO.

## ISO7

- Build pulita `FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh`
  (nice 19/ionice idle, mksquashfs multi-processor; FORCE per RAM
  disponibile 1417 MB < soglia 2048, come rebuild-6), rc=0,
  10:35:21–10:49:45 UTC (~14 min), log `mkarchiso.log`, nessun
  errore (solo warning attesi: permessi directory/pacnew, firmware
  moduli mkinitcpio, SBAT grub).
- File: `out/tushios-2026.12.20-x86_64.iso`
- Dimensione: **2 786 983 936 byte (2,6 GiB)**, identica a ISO6
  (1 360 832 settori xorriso)
- SHA256: **`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`**
  (`sha256sum -c out/SHA256SUMS` OK per ISO5+ISO7;
  `airootfs.sha512` OK)
- pkglist: **1073 pacchetti, identica a ISO6** (diff vuoto)

## Verifica contenuto (workdir mkarchiso + squashfs, `content-checks.txt`)

**63 PASS, 0 FAIL** (grep sulle sole righe attive, niente falsi FAIL
da commenti come in rebuild-6).

- Fix software: `GreeterEnvironment=QT_QUICK_BACKEND=software` attivo
  sotto `[General]` in 20-tushios-theme, unico GreeterEnvironment in
  `sddm.conf.d/` (nessun override), file identico a `iso/airootfs`;
  10-live presente e postinstall rimuove solo quello (20-theme resta
  su installato). Drop-in ksplash `Environment=QT_QUICK_BACKEND=software`
  sotto `[Service]`, identico a `iso/airootfs`, unico
  QT_QUICK_BACKEND in `systemd/user` (plasmashell/kwin GL).
  Discover notifier: Exec attivo + `Hidden=true`.
  Prova squashfs reale: i 3 file estratti da `airootfs.sfs` con
  unsquashfs, identici a `iso/airootfs` (diff vuoto).
- Anti-regressione checklist rebuild-6, tutto PASS: pkglist/versioni
  locali e keyring assente; firstboot dispatcher+script 755, timer
  Flathub+symlink, niente network-online attivo; calamares-config
  cups.socket senza `- name: cups`, displayAutologin/doAutologin,
  niente setAutoLogin/ensureSuspendToDisk attivi, blocco `efi:`,
  swap new-style, useLocale1, LUKS luks1, SNAPPER_CONFIGS set_kv,
  ufw deny routed; welcome scheda backup/KUP_KCM/stamp/--pause;
  updater 0.1.3, launcher apply/check `--pause` senza pkexec attivo,
  depends fakeroot; FeedbackLevel=0; Orca launcher visibile +
  binding skel; resolved mascherato + preset disable; Xsetup 755 +
  DisplayCommand; Plymouth hook dopo udev, Theme=tushios; cups.socket
  symlink in live.

Niente boot test in questo workstream (da compito). **Pronta per VM**:
boot live UEFI/BIOS, greeter CPU ~1,5% attesa (non 169–183%),
ksplash senza SIGSEGV, desktop+welcome, autotest live, poi
installazione/update-rollback/LUKS come da checklist rebuild-6.
