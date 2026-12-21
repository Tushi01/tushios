# TushiOS — Pacchetti della ISO

Elenco: `iso/packages.x86_64`. Nomi verificati il 2026-12-19 su
archlinux.org/packages (core/extra, Plasma 6.8.4) e AUR dove indicato.
Policy: niente AUR a runtime, niente asset Microsoft, target ISO
2,5–3,5 GB, PC con 4 GB di RAM.

**Audit A2 (2026-12-19, `docs/AUDIT-A2.md`)**: riverifica completa
pacchetto per pacchetto via API JSON archlinux.org. 150 attivi =
145 ufficiali verificati in core/extra + 5 locali. Fix applicati:
rimosso `libva-mesa-driver` (non esiste più, assorbito in `mesa` che
lo fornisce in `provides`); aggiunti `vlc-plugins-all` (senza, VLC
non ha codec), `gst-plugins-base`, `hunspell-it`, `inotify-tools`
(per `grub-btrfsd`); `python-pyqt6` spostato fuori dal blocco locale
(è in extra).

**Workstream J3 (2026-12-19) — pacchetti mancanti**: aggiunti
`ttf-carlito`, `ttf-caladea`, `orca`, `speech-dispatcher`,
`espeak-ng`, `kdeconnect`, `qt6-translations` (I6). Nulla rimosso. Esistenza, versioni e pesi
verificati sui db di sincronizzazione pacman in cache
`.build-env/archroot/var/lib/pacman/sync/` (extra), confrontando le
dipendenze con la closure già presente in
`.build-env/archroot/var/cache/pacman/pkg/` per il peso incrementale
reale. `kcalc` e `kscreen` erano **già in lista** (blocchi Plasma e
App KDE): nessuna modifica.

| Aggiunta | Versione (extra) | Incremento installato | Compresso | Perché |
|---|---|---|---|---|
| `ttf-carlito` | 20230509-2 | 2,7 MB | 0,8 MB | Metric-compatibile Calibri |
| `ttf-caladea` | 20200113-4 | 0,3 MB | 0,1 MB | Metric-compatibile Cambria |
| `orca` + `speech-dispatcher` + `espeak-ng` (+ dep. nuove: `liblouis`, `brltty`, `libwnck3`, `gsettings-desktop-schemas`, python-*) | 51.2-1 / 0.12.1-3 / 1.52.0-1 | ≈125 MB | ≈24 MB | Screen reader (parità Narrator) |
| `kdeconnect` (+ `kpeople`, `qt6-connectivity`, `libfakekey`) | 26.12.0-1 | ≈11 MB | ≈2,4 MB | Parità "Collegamento al telefono" |
| `qt6-translations` (finding I6) | 6.12.1-1 | 16,9 MB | 2,1 MB | Pulsanti/dialoghi Qt in italiano |

- **Carlito/Caladea**: Calibri e Cambria sono i font di default dei
  documenti Office creati su Windows; senza i metric-compatibili,
  LibreOffice ripiega su Liberation (metriche Arial/Times) e
  impaginazione, tabelle e a-capo dei `.docx`/`.xlsx` si spostano —
  il classico "il documento si è rotto passando a Linux". La
  sostituzione Calibri→Carlito / Cambria→Caladea era già configurata
  in skel dal workstream I5, ma i font non erano in ISO: la regola
  puntava a font assenti. 3 MB totali, nessuna dipendenza.
- **Orca + speech-dispatcher + espeak-ng**: senza screen reader un
  utente cieco o ipovedente non può usare né la live né Calamares;
  Windows include Narrator di serie, quindi per il target TushiOS è
  parità funzionale, non bloat. Trappola analoga a VLC:
  `speech-dispatcher` da solo è muto, il sintetizzatore è un suo
  optdepend — `espeak-ng` (voce italiana inclusa) è quindi esplicito
  in lista. Il grosso del peso è testo/dati (tabelle Braille
  `liblouis` 14,7 MB, voci espeak-ng 18,9 MB, Orca 39,3 MB,
  speech-dispatcher 29,3 MB): compresso sono ≈24 MB, ~30 MB in ISO
  squashfs. gtk3, python, at-spi2-core e dconf erano già in ISO via
  Firefox/GIMP. Vincoli d'uso da rispettare fuori da questa lista:
  Orca **non** va in autostart (attivazione da Impostazioni >
  Accessibilità o Super+Alt+S); su Plasma Wayland la copertura
  AT-SPI delle app Qt/KDE è buona ma non totale (Firefox/GTK
  migliori) — da verificare in VM con tastiera, non solo installato.
- **KDE Connect**: notifiche, clipboard condivisa, invio file e
  controllo remoto dal telefono; è una delle funzioni KDE che gli
  utenti Windows riconoscono subito (Phone Link) e costa ≈11 MB
  perché quasi tutto KF6/Qt6 è già presente. Escluso di proposito
  `sshfs` (optdepend: browsing del filesystem del telefono da
  Dolphin; funzione secondaria, installabile dopo). **Dipendenza
  fuori lista**: ufw deve aprire 1714–1764 TCP+UDP in LAN
  (workstream airootfs), altrimenti il pairing fallisce in silenzio
  e il pacchetto è peso morto.

- **`qt6-translations`** (finding I6, `docs/I18N-A11Y.md`): le
  traduzioni di Qt stesso — pulsanti standard (OK/Annulla/Applica),
  dialoghi file/stampa — usate dalle app Qt/PyQt6, `tushios-welcome`
  inclusa. KDE traduce le proprie stringhe, non quelle di Qt: senza
  questo pacchetto un sistema in italiano mostra pulsanti in inglese
  proprio nelle app del progetto. Su Arch è un pacchetto unico con
  tutte le lingue (niente split `-it`): 16,9 MB installati, 2,1 MB
  compressi, zero dipendenze. Il costo è quasi tutto lingue non
  usate, ma non esiste un'alternativa ufficiale più leggera e
  potare i file a mano romperebbe l'integrità del pacchetto.

Effetto sulla stima totale: +≈0,16 GB installati, +≈32 MB di ISO —
dentro il target 2,5–3,5 GB senza toccare le leve di riduzione.

## Punti critici (verifiche web)

1. **Calamares NON è nei repo ufficiali Arch.** Su AUR esiste
   `calamares` 3.4.2-2 (Distribution-independent installer framework);
   in core/extra non c'è. Va quindi pacchettizzato da noi (PKGBUILD AUR
   come base o build da sorgente, con le sue dipendenze ufficiali es.
   `kpmcore`, `libpwquality`, `qt6-declarative`) e pubblicato nel repo
   locale firmato `[tushios]`. È il principale collo di bottiglia della
   prima ISO installabile: senza repo locale popolato, `mkarchiso`
   fallisce su questo blocco (vedi sotto).
2. **Discover si chiama `discover`, non `plasma-discover`** (extra,
   gruppo plasma, 6.8.4). **Non esiste** `discover-flatpak-backend` né
   `plasma-discover-backend-flatpak` su Arch (nomi Debian/Ubuntu): il
   backend Flatpak è compilato in `discover` e si attiva installando
   `flatpak` (suo optdepend, come `fwupd`). Flathub va aggiunto come
   remote (airootfs/primo avvio), non è un pacchetto.
3. **`libreoffice-qt6` non è un pacchetto Arch** (Debian/Alpine). Su
   Arch l'integrazione Qt6/KF6 è dentro `libreoffice-fresh` (extra);
   basta quello + `libreoffice-fresh-it`.
4. **`plasma-x11-session` è stato rimosso.** Plasma 6.8 (extra da
   ottobre 2026) è Wayland-only: la sessione X11 non esiste più e
   `plasma-workspace` 6.8 dichiara conflitto col vecchio pacchetto.
   Il fallback X11 previsto dalla spec **non è realizzabile** con
   pacchetti ufficiali (`kwin-x11` è solo AUR → escluso per policy).
   Mitigazione: app X11 via `xorg-xwayland`; per GPU/driver problematici
   si lavora su parametri KWin/mesa, non sulla sessione. La riga resta
   commentata in `packages.x86_64` come promemoria. **La spec Notion va
   aggiornata su questo punto.**
5. **Font Inter**: il nome ufficiale è `inter-font`; `ttf-inter` non
   esiste (cancellato anche da AUR).
6. **SDDM è ancora in extra** (0.21.x) e resta la scelta di spec, con
   `sddm-kcm` (extra, 6.8.4). Nota: il greeter SDDM gira su Xorg
   (dipendenza `xorg-server`). `plasma-login-manager` (fork KDE di
   SDDM, greeter Wayland) è già in extra e `plasma-meta` ora dipende da
   lui: candidata migrazione post-v1, da decidere consapevolmente
   (temi SDDM non compatibili).
7. **Snapshot**: `snapper`, `snap-pac` e `grub-btrfs` sono tutti in
   extra. Idem `kvantum`, `papirus-icon-theme`, `zram-generator`,
   `gufw`/`ufw`, `sddm-kcm`, `memtest86+` e `memtest86+-efi` (split
   dello stesso pkgbase), `plymouth` + `breeze-plymouth`,
   `btrfs-assistant`, `flatpak-kcm`, `packagekit-qt6` (escluso, sotto).
8. **`linux-firmware` è un metapacchetto** (20261124, core) che tira
   gli split `linux-firmware-{amd,amdgpu,atheros,broadcom,cirrus,
   intel,mediatek,nvidia,other,radeon,realtek,ti}`. Lo teniamo
   intero: su una live per hardware ignoto, Wi-Fi/GPU devono
   funzionare al primo boot. È una delle voci più pesanti (solo
   `-nvidia`: 109 MB installati; vedi stima).
9. **`libva-mesa-driver` non esiste più** (audit A2): assorbito in
   `mesa` 1:26.3.2, che lo dichiara in `provides`. VA-API via `mesa`
   + `intel-media-driver`.
10. **`vlc` da solo non riproduce quasi nulla** (audit A2): i codec
    sono split in `vlc-plugin-*` (solo optdepends di `vlc`). In lista
    c'è `vlc-plugins-all`, metapacchetto ufficiale extra.

## Decisione: pacchetti locali ATTIVI

`calamares`, `tushios-branding`, `tushios-welcome`, `tushios-updater`,
`tushios-calamares-config` sono **attivi** in lista, pur richiedendo il
repo locale `[tushios]` popolato e dichiarato in `pacman.conf` del
profilo. Motivo: la lista è il contratto della ISO; commentarli
farebbe passare la prima build producendo in silenzio una ISO senza
installer e senza branding, con rischio concreto di dimenticare di
riattivarli. Meglio un fallimento immediato ed evidente di `mkarchiso`
finché il repo locale non è pronto.

Procedura smoke-test (solo per verificare boot/desktop prima che il
repo locale esista): commentare temporaneamente le 5 righe del blocco
finale, buildare, e **ripristinarle prima di qualsiasi ISO da
distribuire**. `scripts/build.sh` dovrebbe avvisare se il blocco è
commentato.

## Motivazione per gruppo

- **Base/kernel**: `base` + `linux-lts` (stabilità, spec) + firmware e
  microcode Intel/AMD (entrambi: la live deve partire su tutto).
  `reflector` per mirror veloci in live, `pacman-contrib`
  (`checkupdates`/`paccache`) a supporto di `tushios-updater`.
- **Boot**: GRUB (UEFI+BIOS) + `os-prober` (dual-boot Windows, da
  abilitare in `/etc/default/grub`), `memtest86+`/`-efi` (diagnostica
  RAM, pochi MB, utile su PC vecchi). **Plymouth incluso**: per un
  utente Windows il log testuale di boot è un segnale di "sistema
  rotto"; splash grafico + `breeze-plymouth` (tema ufficiale) costa
  poco. Richiede hook `plymouth` in mkinitcpio e `splash` in cmdline:
  senza, è peso morto — coordinarsi col workstream airootfs/boot.
- **Filesystem/snapshot**: Btrfs di default con `snapper`+`snap-pac`
  (snapshot pre/post ogni transazione pacman) + `grub-btrfs`
  (rollback dal menu GRUB) + `btrfs-assistant` (GUI per chi non usa il
  terminale). Supporto dischi Windows: `ntfs-3g`, `exfatprogs`,
  `dosfstools`; `cryptsetup` per l'opzione LUKS in Calamares.
- **Rete/audio**: NetworkManager (+`plasma-nm`, `modemmanager` per
  chiavette WWAN), Bluetooth (`bluez`+`bluedevil`), PipeWire completo
  con `wireplumber` e compat Pulse/ALSA, `sof-firmware` per l'audio
  dei laptop moderni. `pipewire-jack` escluso: audio professionale,
  fuori target.
- **Sicurezza/memoria**: `ufw` attivo di serie + `gufw` GUI (spec);
  `zram-generator` per i 4 GB di RAM (config in airootfs);
  `fwupd` per aggiornamenti firmware da Discover.
- **Grafica**: `mesa` + ICD Vulkan 64 **e 32 bit** espliciti
  Intel/Radeon/nouveau/swrast (lavapipe: device Vulkan su CPU per VM
  senza virgl/Venus e GPU senza driver Vulkan; audit e limiti in
  `docs/VULKAN-ICD-AUDIT.md`) + `vulkan-tools` + VA-API (dentro `mesa`
  stessa, ex `libva-mesa-driver`, + `intel-media-driver`) per video
  fluido in Firefox/VLC su hardware integrato. ISO13 G3 (audit D1 P0):
  senza ICD lib32 espliciti, il provider virtuale `lib32-vulkan-driver`
  di umu-launcher veniva soddisfatto dal default pacman
  `lib32-nvidia-utils` (+ `nvidia-utils`, rebuild-11: ~455 MiB download /
  ~1589 MiB installati, giochi 32-bit su Intel/AMD senza ICD). Ora
  provider deterministici e guardia `scripts/check-pkglist.sh` (lista
  esplicita + pkglist build: ICD presenti, `nvidia-utils` assente).
  Peso atteso (snapshot db sync 2026-12-20): ICD lib32 13,8 MiB dl /
  90,1 MiB inst + vulkan-tools 0,5/2,0, meno nvidia-utils+lib32
  455,2/1589,0 = **netto circa -441 MiB download, -1497 MiB installati,
  ISO compressa stimata -350..-440 MiB** (da confermare al rebuild con
  pkglist; dipendenze lib32 già in ISO via umu). Niente driver NVIDIA
  proprietari in ISO (spec: offerti dopo, `nvidia-open-lts`); niente
  `xf86-video-*`: con Wayland e il greeter SDDM basta modesetting.
  Energia/profili (audit A1/A5): `power-profiles-daemon` abilitato
  (graphical.target, live e installato), profili
  Balanced/Performance/Battery/Gaming da applet batteria o
  `tushios-profile` (reversibile, `restore` rimette i valori precedenti),
  taratura PowerDevil installata dal postinstall (AC dim 10/off 15/niente
  sospensione; batteria dim 3/off 5/sospensione 15; lock 10 min).
  KDE Connect opt-in (autostart mascherato in skel), tema chiaro/scuro
  automatico, notifiche dichiarate in skel `plasmanotifyrc`, TRIM unico
  via `fstrim.timer` (niente discard in fstab), bootlog solo-live.
- **Plasma essenziale**: sottoinsieme esplicito del gruppo `plasma`,
  **non** `plasma-meta` intero (tirerebbe es. `plasma-welcome`,
  sostituito da `tushios-welcome`, e altri componenti non voluti) e
  **non** `kde-applications`. Inclusi i pezzi che un utente Windows si
  aspetta: `kscreen`, `powerdevil`, `plasma-pa/nm`, System Monitor,
  `kinfocenter`, `kmenuedit`, `kdeplasma-addons` (widget), KWallet.
  Baloo non è elencato esplicitamente (arriva come dipendenza di
  Dolphin): l'indicizzazione va disattivata/limitata in skel per i
  PC con 4 GB, come da spec.
- **Tema Win11 senza AUR/asset MS**: `breeze`+`breeze-gtk`+
  `breeze-cursors` (ufficiali), `kvantum` (motore temi Qt con angoli
  arrotondati/trasparenze), `papirus-icon-theme` (icone pulite,
  ufficiali). `sweet-kde`, `win11os-kde`, `win11-icon-theme` **non**
  inclusi: sono AUR e/o troppo vicini ad asset Microsoft. Il layout
  (barra centrata, Start) vive in `/etc/skel`, non nei pacchetti.
- **Font**: `inter-font` (UI, simile a Segoe senza esserlo),
  `noto-fonts`+emoji (copertura), Liberation (metriche compatibili
  con Arial/Times per i documenti Office), Carlito/Caladea (metriche
  Calibri/Cambria, J3), DejaVu (fallback), JetBrains Mono (Konsole).
- **Accessibilità** (J3): Orca + speech-dispatcher + espeak-ng,
  vedi sezione J3 sopra.
- **App KDE**: Dolphin (+`kio-extras`, thumbnailer), Konsole, Kate,
  Ark, Gwenview, Okular, Spectacle, KCalc, KDE Connect (J3), Filelight (equivalente
  "Archiviazione" di Windows), stampa con `cups`+`print-manager`+
  `system-config-printer` (driver `gutenprint` esclusi: pesanti,
  installabili da Discover/pacman se serve).
- **App principali**: Firefox (+italiano), LibreOffice Fresh
  (+italiano; formati OOXML di default via skel), VLC
  (+`vlc-plugins-all`: senza plugin non ha codec, audit A2), GIMP,
  `hunspell-it` (correttore italiano Firefox/LibreOffice). Codec
  GStreamer completi (base/good/bad/ugly/libav) per non avere "video
  che non parte" al primo uso; `libdvdcss` escluso (zona grigia
  legale, DVD quasi estinti).
- **Flatpak/Discover**: vedi punto critico 2. `xdg-desktop-portal-kde`
  per file picker/screencast coerenti nelle app Flatpak/GTK.
- **Live/installer**: `arch-install-scripts`, `squashfs-tools`,
  `rsync` (moduli Calamares), `openssh` (installato ma **non**
  abilitato di default sul sistema installato; utile in live per
  assistenza).

## Esclusi di proposito (peso ISO / policy)

- `linux` (kernel mainline) e `linux-lts-headers`: la spec vuole LTS
  come default; il secondo kernel e gli header si installano dopo.
  Header pesanti e inutili senza DKMS di default.
- `plasma-meta`, gruppo `kde-applications`, `calligra`, `kdenlive`,
  `krita`, `elisa`, `kamoso`, `partitionmanager` (Calamares +
  Btrfs Assistant bastano; un partizionatore in mano a un neofita è
  un rischio), `plasma-welcome` (sostituito), `milou`, temi Oxygen,
  `plasma-workspace-wallpapers` (sfondi nostri in branding),
  `ocean-sound-theme`.
- **`packagekit-qt6` escluso** (deviazione motivata dalla spec):
  Discover gestisce solo Flatpak e fwupd; gli aggiornamenti di sistema
  passano esclusivamente da `tushios-updater` (`pacman -Syu` completo
  + snapshot). PackageKit su Arch è sconsigliato upstream e rischia
  aggiornamenti parziali, esattamente ciò che la spec vuole evitare.
- `noto-fonts-cjk` (~100+ MB): fuori target v1 italiano; installabile
  da Discover. Idem `gutenprint`, `texlive`, `base-devel` (niente
  compilazione/AUR sul sistema utente), `git`, `man-pages`/`man-db`
  (peso; documentazione online), `pavucontrol` (ridondante con
  `plasma-pa`), `network-manager-applet` (ridondante con `plasma-nm`),
  `baobab`/`gnome-disk-utility` (GNOME; equivalenti KDE: Filelight,
  Btrfs Assistant), `firewalld`/`plasma-firewall` (conflitto/duplicato
  con ufw+gufw), `snapd`, `sshfs` (optdepend di KDE Connect, J3:
  browsing filesystem del telefono, secondario), driver NVIDIA e
  `broadcom-wl` (DKMS/AUR:
  offerti post-installazione se serve), app Flatpak preinstallate
  (solo Flathub pronto).

## Stima peso

Stima approssimativa (da confermare alla prima build reale; i pesi
installati sono ordini di grandezza 2026):

| Blocco | Installato (circa) |
|---|---|
| base + kernel LTS + mkinitcpio | 0,9 GB |
| linux-firmware (meta) + microcode | 0,8 GB |
| Plasma essenziale + Qt/KF6 + SDDM | 1,6 GB |
| App KDE + tema/icone/font | 0,9 GB |
| Firefox + LibreOffice + VLC + GIMP + codec | 1,9 GB |
| Sistema (NM, PipeWire, Flatpak, snapper, cups…) | 0,7 GB |
| Calamares + pacchetti TushiOS | 0,1 GB |
| **Totale installato** | **≈ 6,9 GB** (≈7,1 con J3: +0,16 GB, +≈32 MB ISO) |

Con squashfs zstd (livello alto) il rapporto tipico è ~0,42–0,48 →
**ISO ≈ 2,9–3,3 GB**, dentro il target 2,5–3,5 GB ma nella metà alta.
Leve se si sfora, in ordine: (1) sostituire il meta `linux-firmware`
con gli split essenziali (via `linux-firmware-nvidia`/`-radeon`:
−150 MB circa in ISO); (2) `papirus-icon-theme` → sole icone Breeze;
(3) `noto-fonts` ridotto; (4) `gst-plugins-ugly/bad` ridotti.
Da misurare alla prima build e aggiornare questa tabella.
