# Audit A2 — Verifica pacchetti ISO (2026-12-19)

Workstream A2. Metodo: ogni pacchetto attivo di `iso/packages.x86_64`
verificato contro l'API JSON ufficiale
`https://archlinux.org/packages/search/json/?name=<nome>` (exact name;
per i `plasma-*` anche `?q=plasma` con controllo dei `pkgname`), dati
crawl 2026-12-19. Calamares controllato anche su AUR. Symlink servizi
in `airootfs` letti, non modificati. Niente build, niente commit.

## Esito in breve

- Lista iniziale: **147 attivi** = 142 attesi ufficiali + 5 locali
  (`calamares` + 4 `tushios-*`).
- Dei 142: **141 esistono in core/extra**, **1 non esiste più come
  pacchetto** (`libva-mesa-driver`, vedi tabella). Zero pacchetti
  solo-AUR oltre a `calamares` (atteso, blocco locale).
- Fix applicati alla lista: **150 attivi** finali = 145 ufficiali
  verificati + 5 locali. Nessun duplicato.
- Versioni di riferimento: Plasma 6.8.4 (extra), `linux-lts` 6.18.68
  (core), `sddm` 0.21.0-7 (extra), `discover` 6.8.4 (extra),
  `firefox` 162.0.1, `libreoffice-fresh` 26.8.3, `mesa` 1:26.3.2,
  `pipewire` 1:1.6.12, `networkmanager` 1.58.1, `flatpak` 1:1.18.6.

## Pacchetti problematici e sostituzioni

| Pacchetto | Problema (evidenza API) | Fix applicato |
|---|---|---|
| `libva-mesa-driver` | **Non esiste** (`count=0`): assorbito in `mesa`, che lo dichiara in `provides` (`libva-mesa-driver=1:26.3.2-1`) e in `conflicts` per le vecchie versioni. Pacman lo risolverebbe come virtuale scegliendo `mesa`, ma in una lista-contratto è un nome morto. | Riga rimossa, commento esplicativo. VA-API resta: `mesa` (AMD/Intel) + `intel-media-driver` 26.3.5 (extra). |
| `calamares` | **Non in core/extra** (`count=0`, anche `?q=calamares`). Solo AUR: `calamares` 3.4.2-2, maintainer gyfooya, **fermo dal 2026-03-23** (~9 mesi), 6 voti. Rischio concreto: build contro Qt 6.12/Python correnti non garantita da quel PKGBUILD. | Resta attivo nel blocco locale (decisione già presa: build senza installer deve fallire). **Soluzione: pacchettizzarlo noi** — PKGBUILD proprio in `packages/calamares/` da tarball upstream (non copia cieca dell'AUR), pubblicato nel repo `[tushios]` firmato. Le dipendenze chiave sono ufficiali: `kpmcore` 26.12.0 e `libpwquality` 1.5.0 in extra (verificati), come `qt6-declarative`, `polkit-qt6`, `yaml-cpp`, `hwinfo` da riverificare in fase di packaging. Mai AUR a runtime. È il collo di bottiglia n.1 della prima ISO installabile. |
| `python-pyqt6` | Esiste in **extra** (6.12.1-2), ma stava nel blocco "repo locale" insieme ai 5 locali: fuorviante, e la procedura smoke-test (commenta il blocco locale) lo avrebbe tolto inutilmente. È `depends` di `tushios-welcome`. | Spostato nel blocco strumenti ufficiali con commento. |
| `vlc` (da solo) | Esiste (3.0.24-7, extra) ma **i codec sono split**: `vlc` dipende solo da `vlc-gui-qt`; `vlc-plugin-ffmpeg`, `-ass`, `-freetype`, `-smb`, `-pulse`, `-x264/-x265` ecc. sono solo `optdepends`. Senza plugin, VLC non riproduce i formati comuni: contro spec ("video che non parte"). | Aggiunto **`vlc-plugins-all`** (metapacchetto ufficiale extra, tira `vlc-plugins-base/extra/video-output/visualization` + plugin singoli). |
| (mancante) `gst-plugins-base` | Gli altri `gst-plugins-*` tirano solo `gst-plugins-base-libs`; i plugin base veri (playback, alsa/ogg/theora/vorbis/opus) sono in `gst-plugins-base` 1.28.10 (extra, 0,66 MB installati), assente. | Aggiunto nel blocco codec. |
| (mancante) `hunspell-it` | Correttore italiano assente: `firefox` lo vuole via optdepend `hunspell-dictionary`, `libreoffice-fresh-it` non lo tira. `hunspell-it` 2.4-13 in extra, 3,3 MB. | Aggiunto accanto alle app principali. |
| `grub-btrfs` senza `inotify-tools` | `grub-btrfs` 4.14 (extra) ha `inotify-tools` come optdepend "For grub-btrfsd daemon": senza, le voci snapshot in GRUB non si aggiornano da sole. | Aggiunto `inotify-tools` 4.26.298 (extra). **Da fare in airootfs** (altro workstream): abilitare `grub-btrfsd.service`. |
| `plasma-x11-session` | Confermato inesistente (`count=0`), già commentato in lista. Plasma 6.8 è Wayland-only; `kwin` 6.8.4 è "Wayland compositor". Fallback X11 della spec non realizzabile con pacchetti ufficiali. | Nessun cambio (già gestito). App X11 via `xorg-xwayland` 26.1.0 (extra). Spec Notion da aggiornare. |
| `discover-flatpak-backend` / `libreoffice-qt6` / `ttf-inter` | Nomi non-Arch, già assenti dalla lista; ricontrollato `discover-flatpak-backend`: `count=0`. `discover` 6.8.4 ha `flatpak` e `fwupd` come optdepends (backend compilato dentro); `packagekit-qt6` è optdepend con nota upstream "not recommended" — conferma l'esclusione già decisa. Font Inter = `inter-font` 4.1 (extra). | Nessun cambio. |
| Temi Win11 AUR (`sweet-kde`, `win11os-kde`, `win11-icon-theme`) | Già esclusi per policy. In lista solo ufficiali: `breeze`/`breeze-gtk`/`breeze-cursors` 6.8.4, `kvantum` 1.1.9, `papirus-icon-theme` 20260801, tutti extra. Nessun asset Microsoft. | Nessun cambio. |

## Controlli puntuali richiesti

- **plasma-meta vs singoli**: `plasma-meta` 6.8-1 esiste (extra) ma
  tira `plasma-login-manager` (non SDDM), `plasma-welcome`,
  `plasma-firewall`, `plasma-vault/thunderbolt/keyboard`, `milou`,
  `ocean-sound-theme`, `oxygen`, `kup`, `krdp` ecc. La scelta dei
  singoli è corretta e coerente con SDDM + `tushios-welcome`. Tutti i
  singoli in lista esistono in extra a 6.8.4. Nota: `plasma-desktop`
  dipende da `baloo` (indicizzazione da limitare in skel per i 4 GB)
  e `drkonqi` tira `gdb` (peso: leva possibile se si sfora).
- **sddm**: extra 0.21.0-7, dipende da `xorg-server`+`xorg-xauth`
  (greeter Xorg, arriva come dipendenza: nessun pacchetto mancante).
  `sddm-kcm` 6.8.4 extra, dipende da `sddm`. Alternativa
  `plasma-login-manager` 6.8.4 già in extra: migrazione post-v1.
- **Snapshot**: `snapper` 0.13.2, `snap-pac` 3.0.1, `grub-btrfs` 4.14,
  `btrfs-assistant` 3.1.0: tutti extra.
- **zram/ufw**: `zram-generator` 1.2.1, `ufw` 0.36.2, `gufw` 26.04:
  extra. `ufw` dipende da `iptables`+`python` (arrivano).
- **LibreOffice**: `libreoffice-fresh` 26.8.3 + `libreoffice-fresh-it`
  extra. Integrazione KF6 via optdepend `kio` (presente) e
  `qt6-multimedia` (presente come dipendenza di altre app KDE).
- **Discover+Flatpak**: `discover`+`flatpak`+`flatpak-kcm` 6.8.4 +
  `xdg-desktop-portal(-kde)`: extra. Flathub è un remote, non un
  pacchetto (firstboot lo aggiunge: letto in airootfs).
- **PipeWire**: `pipewire`/`pipewire-pulse`/`pipewire-alsa`
  1:1.6.12 + `wireplumber` 0.5.21 + `gst-plugin-pipewire`: extra.
  `pipewire-pulse`/`-alsa` tirano `pipewire-audio` e
  `pipewire-session-manager` (= wireplumber): stack completo.
- **NetworkManager**: 1.58.1 extra, dipende da `wpa_supplicant`
  (core, già in lista). `plasma-nm` 6.8.4 extra.
- **Boot**: `grub` 2:2.16 (core), `efibootmgr` 18 (core),
  `os-prober` 1.85 (extra), `syslinux` (core, per bios.syslinux),
  `mkinitcpio-archiso` 73 (extra), `memtest86+`/`memtest86+-efi`
  9.10 (extra, split dello stesso pkgbase).
- **Installer/live**: `arch-install-scripts` 32, `squashfs-tools`
  4.7.5, `rsync` 3.5.2 (extra), `openssh` 10.6p2 (core).
- **Driver/firmware**: `mesa`+`vulkan-intel`+`vulkan-radeon`
  1:26.3.2 (extra), `intel-media-driver`, `sof-firmware` 2026.09.2
  (extra, 58 MB installati). `linux-firmware` 20261124 (core) è un
  metapacchetto: ora tira anche `linux-firmware-amd` e
  `linux-firmware-ti` oltre agli split già noti (doc aggiornata).
  Solo `linux-firmware-nvidia` = 109 MB installati / 104 MB
  compressi: è la prima leva peso. `intel-ucode` è in **extra**
  (20261110), `amd-ucode` in core.
- **base-devel nella live? No.** Esiste (core, meta: gcc, make,
  binutils, fakeroot...) ma nella ISO utente è peso e superficie
  d'attacco senza scopo: niente AUR/compilazione a runtime da spec.
  Serve solo sulla macchina di build (Fase 0). Confermata l'esclusione.
- **Pacchetti locali**: i 4 `tushios-*` sono in lista e i PKGBUILD
  esistono in `packages/` (`tushios-branding`, `tushios-welcome`
  depends `python-pyqt6`, `tushios-updater`, `tushios-calamares-config`
  depends `calamares`). `calamares` stesso non ha ancora un PKGBUILD
  nostro: da creare (vedi tabella).

## Servizi abilitati in airootfs vs pacchetti

Letti i symlink in `iso/airootfs/etc/systemd/system/`:

| Servizio abilitato | Pacchetto | In lista? |
|---|---|---|
| `sddm.service` (+ `display-manager.service`) | `sddm` | Sì |
| `NetworkManager.service` | `networkmanager` | Sì |
| `ufw.service` | `ufw` | Sì |
| `bluetooth.service` | `bluez` | Sì |
| `flatpak-system-helper.service` | `flatpak` | Sì |
| `tushios-firstboot.service` | script airootfs `/usr/local/bin/tushios-firstboot` | Sì (usa `flatpak`, `xdg-user-dirs`: presenti) |
| `systemd-timesyncd.service` | `systemd` (via `base`) | Sì |
| `fstrim.timer` | `util-linux` (via `base`) | Sì |
| zram (generator, nessun symlink) | `zram-generator` + `etc/systemd/zram-generator.conf` | Sì |

Nessun servizio abilitato senza pacchetto. Segnalazioni per il
workstream airootfs (non modificate qui): `cups` è installato ma
nessun symlink/socket abilitato (verificare socket-activation);
`snapper-cleanup.timer`/`snapper-timeline.timer` non abilitati;
`grub-btrfsd.service` da abilitare ora che c'è `inotify-tools`;
`power-profiles-daemon`, `switcheroo-control`, `modemmanager`,
`fwupd`, `smartmontools` sono D-Bus-activated, nessun symlink serve.
PipeWire/WirePlumber sono servizi utente (preset di pacchetto).

## Stima peso ISO

Pesi installati reali (API) dei blocchi grossi: LibreOffice
445+38 MB, Firefox 323 MB, GIMP 159 MB, kernel LTS 164 MB,
Papirus 117 MB, Noto 112+11 MB, mesa+Vulkan+intel-media ~165 MB,
Plasma/KDE app diverse centinaia di MB con KF6/Qt6, firmware
(split, centinaia di MB), sof-firmware 58 MB, ffmpeg 53 MB.
Totale installato stimato invariato rispetto a `docs/PACKAGES.md`:
**≈ 6,9 GB → ISO squashfs zstd-15 ≈ 2,9–3,3 GB**, dentro il target
2,5–3,5 GB ma nella metà alta. I fix A2 aggiungono ~50–80 MB
installati (plugin VLC soprattutto): trascurabile. Leve in ordine:
(1) split `linux-firmware` senza `-nvidia`/`-radeon` (~−110 MB
installati solo nvidia); (2) Papirus → sole Breeze; (3) `drkonqi`
(via `gdb`); (4) `noto-fonts` ridotto. Da misurare alla prima build.

## Rischi residui

1. **Calamares**: senza PKGBUILD nostro + repo `[tushios]` popolato,
   `mkarchiso` fallisce sul blocco locale (voluto). AUR fermo a
   marzo 2026: non fidarsi, build da sorgente upstream e test.
2. **Wayland-only**: niente sessione X11 di fallback (spec da
   aggiornare); GPU vecchie/NVIDIA = parametri KWin/mesa o
   `nvidia-open-lts` post-install, non in ISO.
3. **Peso**: metà alta del target; la prima build reale decide se
   usare le leve sopra.
