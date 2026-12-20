# TushiOS — Note QA: rischi residui, coerenze verificate, domande aperte

> Secondo passaggio QA (2026-12-19): verifica sul filesystem reale dopo i 12
> workstream e i fix di integrazione del coordinatore (137 file + 12 symlink,
> esclusi `.git/` e `.build-env/`). Nessuna ISO, nessun test VM eseguito:
> tutto ciò che è «verificato» qui è a livello di file/config/sintassi.
> Task: `docs/ROADMAP-CHECKLIST.md`. Test: `docs/TEST-PLAN.md`.

## 1. Rischi residui ordinati per gravità

| # | Rischio | Gravità | Stato / mitigazione | Prossimo passo |
|---|---|---|---|---|
| R1 | **Niente ambiente di build**: bootstrap Arch scaricato e SHA256 verificato ma non estratto (RAM 187–439 MB liberi, render in corso; serve via libera esplicito di Mannadi). `archiso` non installato | 🔴 bloccante | Script pronti in `.build-env/`, soglia 800 MB RAM, `docs/BUILD-ENV.md` | Via libera umana → estrazione → `pacman -S archiso` → prima build |
| R2 | **Calamares solo AUR 3.4.2-2** e repo `[tushios]` vuoto (`repo/` = solo `.gitkeep`): `mkarchiso` fallisce sul blocco `calamares` + 4 pacchetti `tushios-*` finché il repo locale non è popolato | 🔴 bloccante | Decisione documentata in `docs/PACKAGES.md`: pacchetti attivi in lista, fallimento evidente invece di ISO senza installer; smoke-test commentando le 5 righe | Compilare calamares + pacchetti TushiOS nel chroot, `scripts/repo.sh`, montare `repo/` su `/repo` |
| R3 | **Chiave GPG assente** → repo locale `SigLevel = Optional TrustAll` (spec: `Required`): un'ISO distribuita così accetterebbe pacchetti non firmati | 🟠 alta | TrustAll documentato come temporaneo in `iso/pacman.conf`; `scripts/gen-gpg-key.sh` pronto, chiave fuori dal repo, `.gitignore` copre chiavi/segreti | Generazione umana chiave + firma pacchetti/ISO prima di qualsiasi distribuzione |
| R4 | **Plasma 6.8 Wayland-only**: `plasma-x11-session` rimosso da Arch, fallback X11 della spec impossibile; GPU vecchie/NVIDIA problematiche senza rete di sicurezza | 🟠 alta | Riga commentata in `packages.x86_64`, app X11 via `xorg-xwayland`, SDDM greeter su Xorg (`xorg-server`); spec Notion da correggere | Test hardware reale NVIDIA/vecchie GPU; valutare parametri KWin/mesa; decidere `plasma-login-manager` post-v1 |
| R5 | **Conflitto `os-release`** con pacchetto `filesystem`: branding installa `/usr/lib/os-release` proprio, serve `--overwrite` o soluzione pulita | 🟡 media | Documentato in `packages/tushios-branding/README.md` e PKGBUILD; URL placeholder `example.org` da sostituire | Decidere meccanismo (overwrite in build vs pacchetto dedicato) prima della prima ISO |
| R6 | **Rolling per neofiti**: update rotto = desktop inutilizzabile per il target | 🟡 media | Mitigazioni in codice: `tushios-update` solo `-Syu` completo, snapshot pre/post snapper (blocco se snapshot fallisce), kernel `linux-lts`, timer di sola notifica | Validare con T-UPD-01…05 in VM; rollback GRUB comprensibile senza terminale |
| R7 | **Calamares+Btrfs mai eseguito**: subvolumi, smontaggio, config snapper creata da postinstall, ext4 manuale (in `partition.conf` `availableFileSystemTypes` = solo btrfs) | 🟡 media | Config coerenti su carta (vedi §2); ESP 512 MiB | T-INS-01/06 su dischi 20/60 GB; chiarire ext4 |
| R8 | **Peso ISO ignoto**: target 2,5–3,5 GB, `linux-firmware` intero + LibreOffice/GIMP; squashfs zstd-15 | 🟡 media | Plymouth rimosso dalla lista (tema dormiente in branding), niente Flatpak preinstallate | Misura alla prima build (T-PERF-06), tagli mirati se fuori target |
| R9 | **4 GB RAM non provati**: zram/effetti/Baloo configurati ma mai misurati | 🟡 media | `zram-generator` come spec, `baloofilerc` in skel | T-PERF-01…05 su matrice M1 |
| R10 | **Widget/pulsante aggiornamenti nel menu Start assente** (F3-5 parziale): solo timer+notifica e scorciatoie welcome | 🟢 bassa | Notifica non forzata funzionante su carta | Valutare se basta per v0.1-alpha o aggiungere pulsante |
| R11 | **Primo commit assente**: tutto il lavoro è untracked su branch `main` | 🟢 bassa | `.gitignore` già completo | Commit del coordinatore dopo questo passaggio |

## 2. Coerenze verificate sul filesystem (secondo passaggio)

### Pacchetti ↔ servizi ↔ airootfs ✅
- [x] Symlink `*.wants` presenti e coerenti: `NetworkManager`, `ufw`,
      `bluetooth`, `flatpak-system-helper`, `tushios-firstboot` in
      multi-user; `sddm` in graphical + `display-manager.service`;
      `systemd-timesyncd`, `fstrim.timer`.
- [x] Fix coordinatore presenti in `packages.x86_64` (147 pacchetti):
      `syslinux` (bootmode bios), `mkinitcpio-archiso`, `python-pyqt6`
      (welcome), `wpa_supplicant` (Wi-Fi); `plymouth` assente dalla lista.
- [x] Config ↔ pacchetti: `zram-generator.conf` = spec; ufw deny-in/allow-out
      in `etc/default/ufw` + `etc/ufw/`; snapper/snap-pac/grub-btrfs in lista.
- [x] `profiledef.sh` `file_permissions` allineati a file esistenti
      (shadow, sudoers.d/*, home/tushios, tushios-firstboot).

### Skel ↔ pacchetti/branding ✅
- [x] `appletsrc`: solo widget integrati Plasma (kickoff, icontasks,
      systemtray, digitalclock, panelspacer, showdesktop) — nessuna
      dipendenza AUR per il layout Win11.
- [x] `kdeglobals`: BreezeLight + Papirus + Inter, tutti in lista pacchetti
      (`papirus-icon-theme`, `inter-font` — nome corretto, `ttf-inter` non esiste).
- [x] Tema SDDM `tushios` esiste in branding ed è attivato da
      `sddm.conf.d/20-tushios-theme.conf`; autologin live separato in
      `10-tushios-live.conf` (rimosso dal postinstall).
- [x] LibreOffice OOXML in `registrymodifications.xcu` (docx/xlsx/pptx);
      locale it_IT, KEYMAP=it, Europe/Rome; autostart welcome presente;
      nessuna credenziale in skel.

### Calamares ↔ sistema ✅ (su carta, runtime da provare)
- [x] `settings.conf` sequenza spec + branding `tushios`; 15 moduli presenti.
- [x] `partition.conf`: Btrfs `@ @home @snapshots @var_log` coerenti con
      snapper/grub-btrfs; ESP 512 MiB; swap nessuna (zram).
- [x] `GRUB_DISABLE_OS_PROBER=false` esplicito per dual-boot Windows.
- [x] `postinstall.sh` (sintassi bash OK): rimuove sudoers live, autologin
      SDDM, config mkinitcpio live, launcher `installa-tushios.desktop`
      (skel+home); crea config snapper su Btrfs; `users.conf` wheel senza
      autologin. Pacchetti live rimossi via `packages.conf`
      (incluso `mkinitcpio-archiso`).
- [x] Nomi PKGBUILD = nomi in `packages.x86_64`: `tushios-branding`,
      `tushios-welcome`, `tushios-updater`, `tushios-calamares-config`.
- [x] Updater: mai `-Sy` solo, snapshot pre/post, `--check --notify` da
      timer; firstboot aggiunge Flathub `--if-not-exists` (idempotente);
      `discover` senza backend Flatpak separato (integrato in Arch).

### Script/docs ✅
- [x] `scripts/{build,repo,test-vm,release,gen-gpg-key}.sh` eseguibili,
      sintassi verificata, testati `--help`/dry-run dai workstream;
      welcome PyQt6 sintassi Python OK.
- [x] `docs/PACKAGES.md` e `docs/BUILD-ENV.md` documentano verifiche web e
      blocco build; `.gitignore` copre workdir/out/repo/chiavi.

### Non verificabile senza build/VM ❌
Boot UEFI/BIOS, resa desktop Win11, audio/rete/Discover/ufw/zram a runtime,
installazione Calamares, dual-boot, upgrade/rollback, prestazioni 4 GB,
peso ISO, moduli Calamares contro la versione compilata da AUR.

## 3. Domande aperte residue

1. **Via libera build-env** (R1): quando estrarre il bootstrap ed eseguire
   l'installazione di archiso? Dipende da RAM libera e decisione di Mannadi.
2. **Calamares da AUR** (R2): PKGBUILD AUR come base o build da sorgente?
   Chi mantiene gli aggiornamenti di sicurezza dell'installer?
3. **Chiave GPG** (R3): chi la genera/custodisce, identità, backup offline;
   passaggio TrustAll → Required prima di distribuire.
4. **Spec da correggere**: fallback X11 impossibile (Plasma 6.8 Wayland-only),
   Calamares AUR, Plymouth fuori v0.1-alpha — aggiornare la pagina Notion.
5. **os-release** (R5): meccanismo definitivo + URL reali al posto di
   `example.org`.
6. **ext4 in Calamares**: alternativa promessa dalla spec ma
   `availableFileSystemTypes` ha solo btrfs — scelta o dimenticanza?
7. **Kernel `linux`** oltre a `linux-lts`: preinstallato (peso ISO) o solo
   installabile dopo? In lista oggi c'è solo LTS (+headers esclusi di proposito).
8. **Pubblicazione**: hosting ISO/checksum/sorgenti, licenza progetto,
   `docs/quickstart.md` da scrivere (F5-6).
