# tushios-branding

Identità visiva di **TushiOS 0.1-alpha** (Arch + KDE Plasma in stile
Windows 11). Tutti gli asset sono **originali TushiOS**: nessun logo,
font, icona o sfondo Microsoft. Licenza: **GPL-3.0-or-later**
(`license=('GPL-3.0-or-later')` nel PKGBUILD, testo/nota in `LICENSE`).

Il marchio è una "T" geometrica bianca con barra leggermente arcuata e
punto-accento ciano allineato alla linea di base, su squircle con
gradiente ciano → blu → viola (`#22D3EE → #2563EB → #7C3AED`); tratti
spessi, leggibile da 32px. Lo sfondo "bloom" riprende lo stesso
linguaggio: petali di luce morbidi e sovrapposti su blu notte, metà
sinistra calma per icone e card di login, senza testo (quindi senza
dipendenze da font). Dettagli e motivazioni: `docs/POLISH-BRANDING.md`
nella root del repo.

## Contenuti del repo

| File | Cosa |
|---|---|
| `PKGBUILD` | Pacchetto Arch `tushios-branding`, `arch=('any')`, nessuna dipendenza obbligatoria |
| `assets/tushios.svg` | Logo canonico (512×512, XML valido) |
| `assets/tushios.png` | Logo PNG 512×512 con trasparenza |
| `assets/icons/tushios-{16,22,24,32,48,64,128,256}.png` | Icone PNG multi-size (hicolor) |
| `assets/wallpaper.svg` | Wallpaper canonico 1920×1080 |
| `assets/wallpaper.png` | Wallpaper PNG 1920×1080 (rendering canonico, dithering anti-banding) |
| `assets/wallpaper-3840x2160.png` | Wallpaper PNG 3840×2160 per schermi 4K |
| `assets/os-release`, `assets/lsb-release` | Identità sistema (`NAME=TushiOS`, `ID=tushios`, `ID_LIKE=arch`, `VERSION_ID=0.1-alpha`; nessun URL finché il progetto non ha un sito) |
| `sddm/` | Tema SDDM Qt 6: `Main.qml` (solo QtQuick; Inter, avatar, sessione, energia), `metadata.desktop`, `theme.conf` |
| `plymouth/` | Tema Plymouth (script): logo 168px, wordmark, barra di progresso, prompt password |
| `branding/palette.json` | **Sorgente unica** design system (ISO13 I1): colori, gradiente, tipografia, raggi |
| `branding/palette.css` | Variabili CSS **generate** da palette.json |
| `ui/tushios_tokens.py`, `ui/tushios_ui.py` | Token generati + modulo UI condiviso delle app tushios-* (header/card/pulsanti/dialoghi, chiaro/scuro) |
| `assets/icons-svg/`, `assets/icons/tushios-*-*.png` | Icone famiglia recovery/emergency/gaming/windows/updater/installer (I2) |
| `kde/` | Schemi colore TushiOSLight/Dark + Konsole (generati), temi Plasma e globali Light/Dark con ksplash (I3/I5) |
| `grub/` | Tema GRUB **installato** + sync in /boot via hook pacman (I4) |
| `start/index.html` | Pagina iniziale Firefox locale TushiOS (I8) |
| `tools/generate-design-system.py` | Rigenera palette.css/token/schemi da palette.json; `--check` = generati aggiornati + nessun hex fuori palette nelle UI |
| `tools/generate-icons.py`, `tools/generate-wallpaper-variants.py` | Icone famiglia; wallpaper chiaro/lockscreen |
| `tools/generate-assets.py` | Rigenera logo/wallpaper PNG con python3+numpy+PIL (`--quick` per anteprime) |
| `tools/screenshot-iso13.py` | Screenshot superfici host in `docs/screenshots/iso13/` (I9) |

## Path installati (riferimento per skel / Calamares / airootfs)

```
/usr/share/tushios/os-release     <- copia canonica (vedi sotto: NON /usr/lib/os-release)
/usr/share/tushios/lsb-release    <- copia canonica (NON /etc/lsb-release)
/usr/share/icons/hicolor/scalable/apps/tushios.svg   <- logo (nome icona: tushios)
/usr/share/icons/hicolor/{16,22,24,32,48,64,128,256}x*/apps/tushios.png
/usr/share/pixmaps/tushios.svg
/usr/share/pixmaps/tushios.png                       <- logo PNG 512 (Calamares, GRUB, ecc.)
/usr/share/backgrounds/tushios/default.svg
/usr/share/backgrounds/tushios/default.png           <- wallpaper default 1920x1080
/usr/share/wallpapers/TushiOS/metadata.json          <- pacchetto wallpaper Plasma
/usr/share/wallpapers/TushiOS/contents/images/1920x1080.png
/usr/share/backgrounds/tushios/default-3840x2160.png
/usr/share/wallpapers/TushiOS/contents/images/3840x2160.png
/usr/share/sddm/themes/tushios/{Main.qml,metadata.desktop,theme.conf,background.png,logo.svg}
/usr/share/plymouth/themes/tushios/{tushios.plymouth,tushios.script,logo.png,progress-track.png,progress-fill.png}
/usr/share/tushios/branding/{palette.css,palette.json,logo.svg,logo.png,wallpaper.svg,wallpaper.png}
/usr/share/doc/tushios-branding/README.md
/usr/share/licenses/tushios-branding/LICENSE
```

Uso tipico:

- **skel/Plasma**: in `plasma-org.kde.plasma.desktop-appletsrc` puntare
  `Image=file:///usr/share/backgrounds/tushios/default.png`
  (oppure usare il pacchetto wallpaper `TushiOS`).
- **Calamares branding**: logo
  `/usr/share/pixmaps/tushios.png` (o `.../branding/logo.svg`),
  sfondo `/usr/share/backgrounds/tushios/default.png`,
  colori da `/usr/share/tushios/branding/palette.json`.
- **Welcome/app**: icone famiglia `tushios-*`, modulo UI condiviso in
  `/usr/share/tushios/ui/` (le app lo importano, dipendenza di pacchetto).
- **KDE**: tema globale `org.tushios.desktop` / `org.tushios.dark.desktop`
  (automatico chiaro/scuro in skel), schemi `TushiOSLight/Dark`, ksplash
  e lockscreen brandizzati, fallback di sistema in `/etc/xdg`.
- **GRUB installato**: tema in `/usr/share/grub/themes/tushios/`,
  sincronizzato in `/boot/grub/themes/tushios/` da postinstall e hook
  pacman; `GRUB_THEME` in `/etc/default/grub`.

## Attivazione (non fatta dal pacchetto, di proposito)

Il pacchetto installa solo file: non tocca configurazioni di sistema,
così non litiga con airootfs/skel.

- **SDDM**: creare `/etc/sddm.conf.d/tushios.conf` (in airootfs) con:
  ```ini
  [Theme]
  Current=tushios
  ```
- **Plymouth** (opzionale, **non testato in boot reale**): richiede il
  pacchetto `plymouth`, l'hook `plymouth` in `/etc/mkinitcpio.conf`
  (dopo `udev`/`systemd`) e poi
  `plymouth-set-default-theme -R tushios`, più `quiet splash` nei
  parametri kernel. Da provare in VM prima di abilitarlo nella ISO:
  se qualcosa va storto si rischia una schermata di avvio muta
  (il sistema parte comunque, ma per un target "zero terminale" va
  validato bene).

## Identità di sistema: perché /usr/share/tushios/

Su Arch `/usr/lib/os-release` appartiene al pacchetto `filesystem` ed
`/etc/lsb-release` a `lsb-release`: se questo pacchetto installasse
direttamente quei percorsi, pacman rifiuterebbe l'installazione per
conflitto di file (e un `--overwrite` in build ISO rimanderebbe il
problema al primo aggiornamento di `filesystem` sul sistema installato).

Perciò il pacchetto installa le copie canoniche in
`/usr/share/tushios/os-release` e `/usr/share/tushios/lsb-release`, e il
piazzamento finale lo fanno gli altri workstream:

- **Live ISO**: overlay `airootfs/` con `/etc/os-release` (ha precedenza
  su `/usr/lib/os-release` secondo os-release(5)) ed `/etc/lsb-release`.
- **Sistema installato**: il postinstall di Calamares copia
  `/usr/share/tushios/os-release` in `/etc/os-release` e
  `/usr/share/tushios/lsb-release` in `/etc/lsb-release`.

Così nessun file di `filesystem`/`lsb-release` viene sovrascritto e gli
aggiornamenti di quei pacchetti non cancellano l'identità TushiOS.
Soluzione a lungo termine (Fase successiva): pacchetto `filesystem`
TushiOS proprio.

## Build e rigenerazione asset

```sh
cd packages/tushios-branding
makepkg -f            # sorgenti locali elencati in source=() con sha256;
                      # in pratica dalla root: scripts/repo.sh
```

I PNG committati sono il rendering canonico, generato con numpy+PIL
(petali con pieghe/rim-light e dithering anti-banding non sono
riproducibili in modo identico dai filtri SVG dei vari renderer; gli
SVG descrivono la stessa composizione in forma editabile):

```sh
nice -n 19 python3 tools/generate-assets.py           # tutti gli asset
nice -n 19 python3 tools/generate-assets.py --quick   # anteprime in /tmp
```

Dopo ogni rigenerazione vanno aggiornati gli `sha256sums` nel PKGBUILD
(in ordine di `source=()`).

## Palette

| Nome | Hex | Uso |
|---|---|---|
| navyDeep | `#070B1E` | fondo profondo, velo SDDM, Plymouth |
| navy | `#0B1533` | fondo wallpaper |
| indigo | `#141038` | fondo wallpaper/Plymouth (basso) |
| blue | `#2563EB` | primario, centro gradiente |
| sky | `#38BDF8` | accenti, petali |
| cyan | `#22D3EE` | inizio gradiente, focus SDDM |
| cyanPale | `#67E8F9` | punto del logo, link su scuro |
| teal | `#0E7490` | petali bassi, aloni |
| violet | `#7C3AED` | fine gradiente |
| purple | `#A855F7` | petali/aloni wallpaper |
| light | `#F4F7FF` | superfici chiare |
| textMutedOnDark | `#A8B3C7` | testo secondario su scuro |
| errorOnDark | `#FCA5A5` | errori su scuro (SDDM) |

Palette completa (tipografia Inter, raggi, usi) in
`branding/palette.json` / `palette.css`.
