# TushiOS — Audit peso/prestazioni ISO4 (statico, 2026-12-20)

Audit statico su ISO4 (2,6 GiB, 1059 pacchetti, pkglist in
`docs/test-evidence/build/rebuild-4/`). Niente build, niente QEMU:
dimensioni **reali** dalla cache pacchetti locale
`.build-env/archroot/var/cache/pacman/pkg` (1059/1059 pacchetti
trovati, versioni identiche alla pkglist) e dai DB sync Arch
(depends/isize). Tempi di boot e RAM idle qui sono **stime statiche**,
non misure: i tempi TCG non sono prestazioni reali (vedi
`docs/PERF-4GB.md` §10 per i criteri di misura veri). Complementare a
`docs/PERF-4GB.md` (RAM/servizi/effetti) e `docs/INITRAMFS.md`
(initramfs): qui il fuoco è dove stanno i byte e cosa si può tagliare
senza toccare le feature promesse in `docs/NOTION-SPEC.md`.

## 1. Dove stanno i byte

Totale pacchetti compressi (`.pkg.tar.zst`): **1,97 GiB**; installati
(isize DB, esclusi i 5 locali): **~6,0 GiB**. L'ISO è 2,6 GiB perché
squashfs zstd-15 ricomprime il già compresso con guadagno limitato e
perché initramfs (213 MiB) + kernel/bootloader stanno fuori squashfs.
158 pacchetti espliciti in `iso/packages.x86_64` = 823 MiB compressi;
901 tirati da dipendenze = 1190 MiB. La chiusura depends degli
espliciti copre 1055/1059 (fuori: `kpmcore`, `yaml-cpp`, `cracklib`,
`libpwquality`, tirati da calamares locale/optdepends): nessun
pacchetto orfano inspiegabile.

Top pesi (MiB compressi / installati):

| Pacchetto | Comp. | Inst. | Chi lo tira / giudizio |
|---|---|---|---|
| `linux-lts` | 155,6 | — | kernel, moduli inclusi: intoccabile |
| `libreoffice-fresh` (+`-it`) | 148,6 (+3,4) | 424 | promessa spec; sottoalbero totale 169 MiB |
| `linux-firmware-intel` | 145,7 | — | Wi-Fi/GPU Intel: serve in live su HW ignoto |
| `linux-firmware-nvidia` | 99,3 | — | solo GSP nouveau; vedi §3.1 |
| `qt6-webengine` | 94,9 | 284 | `discover`→`qt6-webview` (anche `signon-ui`←`purpose`): prezzo di Discover, spec |
| `firefox` (+i18n-it) | 88,5 | ~300 | promessa spec |
| `linux-firmware-atheros` | 55,5 | — | Wi-Fi Qualcomm/Atheros: serve |
| `webkit2gtk-4.1` | 38,2 | 139 | **solo `gufw`**; vedi §3.2 |
| `breeze` | 37,7 | — | tema+icone base KDE: serve anche con Papirus (fallback) |
| `linux-firmware-mediatek` | 35,8 | — | Wi-Fi MediaTek: serve |
| `llvm-libs` | 35,4 | 148 | `mesa`/`vulkan-radeon`: intoccabile con driver open |
| `linux-firmware-amdgpu` | 28,4 | — | GPU AMD: serve |
| `noto-fonts` (+emoji 9,2) | 27,8 | — | copertura caratteri; vedi §3.5 |
| `gimp` (sottoalbero) | 42,3 | 151 | promessa spec |
| `papirus-icon-theme` | 21,8 | — | identità visiva spec |
| `plasma-workspace` / `plasma-desktop` | 21,5 / 19,3 | — | desktop |
| `linux-firmware-other` | 21,2 | — | misto (audio, BT, ecc.) |
| `perl` | 21,0 | 72 | `hyphen`/`i2c-tools` e mezza base: intoccabile |
| `archlinux-appstream-data` | 20,6 | 21 | catalogo Discover: senza, Discover è vuota |
| `ghostscript` | 20,0 | 41 | `okular`→`libspectre` + thumbnailers: togliere i thumbnailers NON lo rimuove |
| `ffmpeg` | 16,1 | — | codec/thumbnail/VLC: serve |
| `tushios-branding` | 13,9 | ~18 | wallpaper PNG duplicati, vedi §3.6 |
| `intel-ucode` | 13,3 | — | microcode: serve (18,6 MiB in initramfs con AMD) |

**Firmware totale: 419,1 MiB compressi (21% di tutti i pacchetti)**,
14 split da meta `linux-firmware`: intel 145,7, nvidia 99,3, atheros
55,5, mediatek 35,8, amdgpu 28,4, other 21,2, broadcom 12,9, realtek
8,1, ti 5,8, cirrus 3,3, radeon 2,3, amd 1,0. È il prezzo della live
"parte su hardware ignoto" ed è in linea col target spec 2,5–3,5 GB:
siamo a 2,6 GiB, **non serve tagliare per rientrare**; le leve sotto
sono margine futuro, non emergenza.

**Initramfs 213 MiB** (ISO4): già analizzato in `docs/INITRAMFS.md`
— 151 MiB attribuibili all'hook `kms` senza `autodetect` (di cui
105,5 MiB firmware GSP NVIDIA), microcode 18,6 MiB, moduli 37,6 MiB.
La singola leva grossa (via `kms` → ~60 MiB, ~5 s in meno da USB2)
resta **gated su test boot dedicato** su HW Intel/AMD/NVIDIA: non
applicata, non da applicare alla cieca.

**Duplicazioni funzionali: nessuna palese.** Un browser (Firefox),
un player (VLC), un office, un editor GUI (Kate) + `nano` per TTY,
`ark` con backend `7zip`/`zip`/`unzip`/`unrar` (non duplicati: sono
i motori), Gwenview/Spectacle/Okular ruoli distinti, niente
PackageKit/snapd/Akonadi/GTK4/Qt5. Sovrapposizioni minori, tutte
<2 MiB compressi di risparmio reale (chiusura depends): doppia UI
stampanti `print-manager` (KDE) + `system-config-printer` (GTK,
spec; via quest'ultimo −1,3 MiB), `filelight` vs `plasma-disks`/
`kinfocenter` (−0,8), `kwalletmanager` (−1,1). Non valgono una
feature in meno. Nota: `spectacle` tira tesseract con dati OCR
multilingua (sottoalbero 12,8 MiB): è la funzione "copia testo da
screenshot", tenerla.

**Optdepends espliciti già gestiti bene**: `vlc-plugins-all`,
`espeak-ng`, `inotify-tools`, `hunspell-it` sono in lista con
motivazione. Nessun pacchetto presente *solo* perché optdepend di
qualcos'altro senza scelta esplicita.

**Solo-live copiati nell'installato** (unpackfs copia tutto):
`calamares` 4,2 MiB + `kpmcore` 0,8, `syslinux` 1,4, `squashfs-tools`
0,3, `memtest86+(-efi)` 0,3, `arch-install-scripts`,
`mkinitcpio-archiso`, `tushios-calamares-config`: ~7 MiB compressi
(~25 MiB installati stimati) restano sul disco installato per sempre.
Vedi §3.4.

## 2. Servizi al boot: giudizio

Symlink in `iso/airootfs/etc/systemd/` + preset `10-tushios.preset`.
Stime RAM idle: ordini di grandezza da PERF-4GB §2, non misure.

| Servizio | Modello | Giudizio |
|---|---|---|
| `sddm` (+greeter) | demone, greeter esce al login | OK, spec |
| `NetworkManager` | demone ~15–25 MB | OK, indispensabile; `systemd-networkd` mascherato, niente doppio gestore |
| PipeWire/WirePlumber/pipewire-pulse | user units socket/dbus | OK, spec; ~40–70 MB totali stimati |
| `ufw` | oneshot, esce | OK, gratis a regime |
| `systemd-oomd` | demone piccolo + opt-in slice (installato) | OK, è la rete anti-freeze su 4 GB (PERF-4GB §3) |
| `bluetooth` | `ConditionPathIsDirectory=/sys/class/bluetooth`, WantedBy `bluetooth.target`, alias D-Bus | OK: senza adattatore viene saltato; il symlink in multi-user è ridondante ma l'autotest SVC-04 si aspetta `is-enabled=enabled`: **non toccare** senza aggiornare l'autotest |
| `flatpak-system-helper` | **puro D-Bus** (`Type=dbus`, nessun `[Install]`, verificato nel pacchetto) | symlink in multi-user.wants lo avviava a ogni boot per niente → **rimosso in questo audit** (§4) |
| `grub-btrfsd` | demone inotify, condizionato `/.snapshots` | OK: in live/ext4 non parte; ~2 MB |
| `cups.socket` | socket activation | OK in live; **ma vedi sotto per l'installato** |
| `systemd-timesyncd` | demone ~3 MB | OK |
| `tushios-firstboot` | oneshot condizionato, `Before=sddm` | OK, necessario per skel prima dell'autologin |
| `tushios-flathub` | oneshot ogni boot, `Wants=network-online` | esce subito se il remote c'è, ma tira `network-online.target` a ogni avvio per sempre: vedi §3.7 |
| `tushios-reflector-live` | oneshot solo-live (`ConditionKernelCommandLine=archisolabel`) | OK |
| Timer `fstrim`/`reflector`/`snapper-*` | settimanali/giornaliero, snapper condizionati + limiti tarati (I2) | OK; nota: `reflector.timer` è `Persistent=true` con delay casuale 12h: in live lo stamp è assente, quindi può scattare in sessione lunga duplicando reflector-live (innocuo, scrive lo stesso mirrorlist) |
| Plymouth (start/quit/halt/…) | condizionati a `splash` | OK |
| Discover notifier | autostart mascherato in skel (I1) | OK, −30–60 MB residenti stimati |

Già corretti e da non reintrodurre: ModemManager, fwupd,
power-profiles-daemon, switcheroo-control **non** abilitati
(partono via D-Bus), niente PackageKit, Baloo spento di serie.

**Finding installato — `cups` demone sempre attivo:** in live c'è
solo `cups.socket` (modello giusto), ma
`packages/tushios-calamares-config/.../services-systemd.conf` abilita
`cups` (il servizio) nell'installato: cupsd residente a ogni boot
(~10–20 MB stimati, wakeup rari) anche per chi non stampa mai, e il
socket copiato da airootfs resta lì inutilizzato. Fix proposto §3.3.

Impatto complessivo stimato su 4 GB: idle desktop 0,75–1,2 GB
(PERF-4GB §2), servizi di sistema una frazione piccola; il boot è
dominato da lettura initramfs/squashfs dal supporto e da
SDDM→Plasma, non dai demoni. Nessun servizio in lista è candidato a
"rimandato" con guadagno reale oltre a §3.3/§3.7.

## 3. Proposte non applicate (beneficio/rischio)

### 3.1 Firmware NVIDIA / hook kms — gated, decisione di prodotto
Via `linux-firmware-nvidia` dalla meta (split espliciti senza):
−99,3 MiB compressi in ISO e −105,5 MiB in initramfs, ma nouveau
senza GSP = GPU NVIDIA Turing+ senza accelerazione anche da
installato. Alternativa chirurgica (escludere `nvidia/` solo
dall'initramfs, firmware presente in root): −105 MiB initramfs,
serve hook custom + verifica che nouveau riprovi dopo switch_root.
Entrambe gated sul test boot di INITRAMFS §5. Rischio: alto senza
test HW. **Non applicato.**

### 3.2 `gufw` → via webkit2gtk — −40,9 MiB, ma è feature spec
`gufw` (3,3 MiB installati) è l'unico motivo per cui
`webkit2gtk-4.1` (38,2 comp. / 139 inst.) è in ISO: sottoalbero
totale −40,9 MiB compressi, −8 pacchetti. Ma la spec chiede GUI
firewall ("ufw attivo di serie… aggiungere gufw") e l'alternativa
KDE `plasma-firewall` è frontend di firewalld (conflitto con ufw,
già escluso in PACKAGES.md). Togliere gufw = firewall gestibile solo
da terminale: contro "zero terminale". **Non applicato**; rivalutare
solo se nasce una GUI ufw leggera o se l'ISO sfora 3,5 GB.

### 3.3 Installato: `cups` servizio → solo socket — rischio basso
In `services-systemd.conf` togliere la voce `cups` (il
`cups.socket` di airootfs viene già copiato nell'installato e
cupsd parte alla prima stampa, come in live). Guadagno: niente
cupsd residente. Rischio: basso (modello upstream Arch), ma tocca
il pacchetto calamares-config (pkgrel/sha256) e va verificato nel
test installazione (stampa di prova / `systemctl status
cups.socket`). **Non applicato qui** per non entrare nel pacchetto
in lavorazione da altri agenti; fix da una riga per il coordinatore.

### 3.4 Rimozione post-install dei solo-live — rischio medio-basso
Nel postinstall: `pacman -Rns calamares tushios-calamares-config
arch-install-scripts mkinitcpio-archiso syslinux squashfs-tools`
(memtest tenerli: utili da GRUB installato). Guadagno ~6 MiB
compressi / ~20 MiB disco: simbolico. Rischio: se l'utente vuole
reinstallare dal sistema installato perde l'installer (argomento
debole: si reinstalla dalla live); più serio, una rimozione che
fallisce a metà nel postinstall non deve rompere l'installazione
(`|| log WARN` obbligatorio) e va testata nel giro installazione.
**Non applicato**: beneficio piccolo, da decidere col test install.

### 3.5 Font — margine, non ora
`noto-fonts` 27,8 + emoji 9,2 MiB: ridurre alle sole coperture
latine/greche/cirilliche non è possibile con gli split Arch (pacchetto
unico). Via `ttf-dejavu`/`ttf-jetbrains-mono`/`inter-font`:
pochi MiB, ma sono identità/leggibilità (mono nel terminale).
**Non applicato.**

### 3.6 Wallpaper branding duplicati — disco, non ISO
`tushios-branding` contiene lo stesso PNG 3840×2160 (5,8 MB) in 2
path e lo stesso 1920×1080 (1,5 MB) in 4 path. In ISO mksquashfs
deduplica i contenuti identici (costo reale ~7,3 MB), ma sul disco
installato sono ~17,6 MB. Symlink al posto delle copie: −10 MB
installati, rischio visivo nullo, ma richiede pkgrel branding
(pacchetto appena toccato dal polish visivo). **Proposta per il
prossimo bump branding**, non applicata qui.

### 3.7 `tushios-flathub` a ogni boot — micro
Aggiungere `ConditionPathExists=!/var/lib/flatpak/repo/config` (o
stamp proprio in `/var/lib/tushios/`) così dopo il primo successo
non tira più `network-online.target` a ogni avvio. Rischio: se
l'utente rimuove il remote a mano non viene ricreato (comportamento
forse persino desiderabile). Guadagno: millisecondi + niente
attesa rete potenziale su sistemi con NM lento. **Non applicato**
(tocca unit/script firstboot: da verificare in VM che il path
condizione sia quello giusto prima/dopo l'aggiunta remote).

### 3.8 `drkonqi`/`gdb` — −11,6 MiB, valore prodotto
`drkonqi` tira `gdb`+`elfutils` (sottoalbero 11,6 MiB comp.).
Senza, i crash KDE non producono report utili: per una alpha che
deve raccogliere bug dai neofiti vale più di 11 MiB. **Tenere.**

## 4. Applicato in questo audit

- **Rimosso symlink `flatpak-system-helper.service` da
  `multi-user.target.wants/`**: unit upstream puramente
  D-Bus-activated (`Type=dbus`, `SystemdService=` nel file D-Bus,
  nessun `[Install]`, verificato estraendo il pacchetto flatpak
  1.18.6 dalla cache). Discover/Flatpak lo avviano via D-Bus quando
  serve, come da design; a ogni boot non parte più un helper
  destinato a uscire da inattivo. Rischio zero, nessuna feature
  toccata. **Richiede rebuild ISO** (raggruppato, coordinatore) per
  entrare in live; nell'installato arriva via unpackfs alla prossima
  installazione da ISO nuova.

Nessun'altra modifica: pacchetti e servizi sono già in buono stato;
i tagli grossi disponibili sono tutti gated su test HW o tagliano
feature spec.

## 5. zram e sysctl: verdetto 4 GB

Coerenti, **nessuna modifica**:

- `zram-generator.conf`: `min(ram/2, 4096)`, zstd, priorità 100.
  Su 4 GB → device 2 GiB; a compressione tipica 2,5–3:1 assorbe
  ~5–6 GiB di pagine anonime occupando ~0,7 GiB reali da pieno.
  Più grande (stile Fedora `min(ram,8192)`) su 4 GB sposta il
  thrashing da disco a CPU/RAM: la scelta spec è quella giusta.
- **Niente swapfile/partizione** (`defaultSwapChoice: none` in
  Calamares): corretto, swap su HDD lento sarebbe il nemico;
  priorità 100 è quindi irrilevante ma innocua. Conseguenza da
  sapere: niente ibernazione (accettabile, e su Btrfs+zram sarebbe
  comunque da progettare a parte).
- Sysctl `99-tushios.conf`: `vm.swappiness=100` (preferisci
  comprimere in zram che buttare page cache: giusto con zram,
  sbagliato sarebbe con swap su disco), `vm.page-cluster=0`
  (niente readahead su device senza seek), `watermark_boost=0`,
  `watermark_scale_factor=125`: allineati a Fedora/Arch Wiki.
  L'hardening `98-...` non contiene valori con costo prestazionale
  rilevante su desktop.
- oomd tarato coerente con zram 2 GiB (`SwapUsedLimit=85%`,
  pressione 50%/20 s): uccide il cgroup peggiore prima del freeze.
- Micro-incoerenza nota: il fallback zram in `postinstall.sh`
  (solo se manca la config da airootfs, caso che non dovrebbe
  accadere) omette `swap-priority = 100`: allinearlo al prossimo
  bump calamares-config, insieme a §3.3.

## 6. Da misurare in VM KVM / hardware reale

Statico non basta per: boot time reale (HDD vs SSD vs USB2, con e
senza `kms`), RAM idle a desktop sano post-login (target PERF-4GB
§10: usato 0,75–1,2 GB, available ≥2,4 GB su 4 GB), carico tipo
Firefox 5 schede + Writer + VLC 1080p con PSI/zram sotto
osservazione, assenza `DiscoverNotifier`/`flatpak-system-helper`
a riposo dopo questo fix, `cups.socket` che attiva cupsd alla
prima stampa (se §3.3 viene applicata), comportamento nouveau
senza GSP in initramfs (gate §3.1), primo login (cache font/icone
Papirus). I tempi TCG esistenti non sono confrontabili con nulla
di tutto questo.
