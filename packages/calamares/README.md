# calamares (pacchetto locale TushiOS)

Calamares **non è nei repo ufficiali Arch** (solo AUR), quindi lo
costruiamo noi dai sorgenti upstream e lo pubblichiamo nel repo
locale `[tushios]`. La configurazione dell'installer sta nel
pacchetto separato `tushios-calamares-config` (`/etc/calamares`);
questo pacchetto fornisce solo binario, librerie e moduli.

- Versione: **3.4.3** (upstream Codeberg, 2026-09-10). AUR è fermo
  a 3.4.2-2 (marzo 2026); la 3.4.3 corregge l'input da tastiera
  dei moduli QML sotto Wayland — rilevante perché Plasma 6.8 è
  Wayland-only — e contiene bugfix del modulo `partition`.
- Dipendenze: **tutte in core/extra**, `kpmcore` incluso (è KDE
  Gear in extra, non va pacchettizzato). Nessuna dipendenza AUR
  a catena.
- Build: nel chroot Arch `.build-env/archroot`, utente non-root,
  `makepkg -s` (o preinstallare le dipendenze e usare
  `scripts/repo.sh`). Dettagli e rischi in
  [`docs/CALAMARES-PACKAGE.md`](../../docs/CALAMARES-PACKAGE.md).

⚠️ **Rebuild obbligatorio a ogni bump di soname di `kpmcore`**
(es. `libkpmcore.so.13` → `.14` con KDE Gear 26.12): il binario
linka la soname presente a build-time; se `kpmcore` in extra
avanza senza rebuild, Calamares non parte in live. In quel caso:
`pkgrel` +1 e ricostruire.
