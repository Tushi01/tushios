# TushiOS — App predefinite e associazioni file (audit 2026-12-20)

Audit statico: `iso/packages.x86_64`, skel `mimeapps.list` /
`kglobalshortcutsrc`, verificati contro l'airootfs ISO4 in
`.build-env/` (desktop file e pacchetti realmente installati) e i sync
DB Arch locali. **Nessuna verifica in VM in questo audit**: la checklist
in fondo va eseguita sulla ISO5. Tutte le fix qui sotto richiedono il
rebuild ISO5; i pacchetti nuovi richiedono **prefetch host-side prima
del rebuild** (`.build-env/prefetch-packages.sh -f iso/packages.x86_64`).

## Bug trovato e corretto

**VLC puntava a un desktop file inesistente.** Lo skel usava
`org.videolan.VLC.desktop` (id Flatpak); su Arch il file è
`vlc.desktop`. Tutte le associazioni video/audio erano quindi
formalmente rotte (in pratica KDE ripiegava su `mimeinfo.cache`, ma il
default dichiarato non esisteva). Corretto in skel.

## Tabella tipo file → app (default skel, dopo le fix)

| Tipo | App | Note |
|---|---|---|
| .docx/.doc/.odt/.rtf | LibreOffice Writer | Salvataggio default OOXML già in skel; font Carlito/Caladea per Calibri/Cambria |
| .xlsx/.xls/.ods/.csv | LibreOffice Calc | |
| .pptx/.ppt/.odp | LibreOffice Impress | |
| .odg, .docm/.xlsm/.pptm | LibreOffice Draw/Writer/Calc/Impress | aggiunti in questo audit |
| .pdf | Okular | presente, dichiarato |
| .jpg/.png/.gif/.webp/.bmp/.tiff/.svg/.ico | Gwenview | |
| .heic/.heif/.avif/.jxl | Gwenview | `libheif`+`kimageformats` già in ISO come dipendenze (verificato ISO4); `image/heic` è alias di `image/heif` in shared-mime-info; associazione aggiunta |
| .mp4/.mkv/.webm/.avi/.mov/.wmv/.m4v/.3gp | VLC (`vlc-plugins-all`) | id corretto, wmv/m4v/3gp aggiunti |
| .mp3/.flac/.ogg/.opus/.m4a/.aac/.wav/.wma/.aiff | VLC | flac/wav/wma/aiff aggiunti |
| .zip/.rar/.7z/.tar/.gz/.bz2/.xz/.zstd/.iso/.cab | Ark | backend `7zip`+`unrar`+`zip/unzip` presenti; `.iso` anche come `application/x-cd-image` |
| .txt/.md/.json | Kate | |
| .epub/.mobi | Okular (`okularApplication_epub/mobi`) | aggiunti; nessun lettore dedicato necessario |
| .ttf/.otf | KFontView | già in ISO (verificato ISO4), associazione aggiunta |
| .exe/.msi | `tushios-windows-handler` (ISO10) | Wine preinstallato: doppio click → avviso fiducia IT → installer vero → icona menu Start/desktop, disinstallazione GUI «Programmi Windows». 4 MIME: x-msdownload, x-msi, vnd.microsoft.portable-executable, x-ms-dos-executable |
| http/https, .html | Firefox (i18n-it) | |
| cartelle | Dolphin | doppio click già impostato (`SingleClick=false`) |
| mailto:, .eml | — nessuno | **buco noto**, vedi sotto |
| .torrent / magnet: | — nessuno | **buco noto**, vedi sotto |

## Hardware / servizi ex-Windows

- **Chiavette Windows**: `exfatprogs` + `ntfs-3g` presenti. OK.
- **Condivisioni Windows (SMB)**: client OK (`kio-extras` → `smbclient`,
  Dolphin `smb://`); server `samba` assente: non si possono condividere
  cartelle *verso* Windows. Proposta, non aggiunta (67 MB + config).
- **Stampa**: `cups` (socket attivo) + `print-manager` +
  `system-config-printer`; IPP driverless coperto da cups-filters.
  `avahi` è dipendenza di cups ma mancava `nss-mdns` (risoluzione
  `.local`/scoperta stampanti): **aggiunto**. `gutenprint` (driver
  legacy, 36 MB) proposto, non aggiunto.
- **Scanner**: assente del tutto (multifunzione stampa ma non
  scansiona). **Aggiunti** `skanpage` + `sane-airscan` (eSCL di rete).
- **Bluetooth audio**: `pipewire`+`wireplumber`+`bluez`; codec LDAC e
  aptX già in ISO come dipendenze (`libldac`, `libfreeaptx`, verificati
  ISO4). OK.
- **Emoji picker**: `org.kde.plasma.emojier` in ISO, scorciatoia
  upstream `Meta+.` (come Win+.). OK, da verificare in VM.
- **Screenshot**: Spectacle, `Meta+Shift+S` = area (come Win+Shift+S),
  `Print` = schermata intera. Già in skel.
- **Telefono**: KDE Connect presente (porte ufw da verificare, già
  annotato in packages.x86_64).

## Scorciatoie ex-Windows (skel `kglobalshortcutsrc`)

| Tasti | Azione | Stato |
|---|---|---|
| Meta | Menu Start | già presente |
| Meta+E | File (Dolphin) | già presente |
| Meta+L | Blocca schermo | già presente |
| Meta+D | Mostra desktop | già presente |
| Meta+V | Appunti | già presente |
| Meta+1..5 | App nella barra | già presente |
| Meta+Shift+S / Print | Screenshot area / intero | già presente |
| Meta+Tab | Panoramica finestre | già presente |
| Alt+Tab | Finestra successiva | **aggiunta esplicita** (era solo default kwin) |
| Meta+I | Impostazioni | **aggiunta** (come Win+I) |
| Meta+. | Emoji | upstream emojier, verificare in VM |
| Meta+Alt+S | Orca | già presente (audit i18n) |
| Ctrl+Alt+T / Ctrl+Alt+Del | Terminale / Esci | già presenti |

## Buchi noti (proposte, NON applicate: fuori spec o pesanti)

1. **Nessun client mail** (`mailto:`, `.eml` morti): Thunderbird è
   334 MB installati; alternativa Flatpak da Discover o decisione di
   spec. Gravità media: un ex-Windows si aspetta Outlook/Mail.
2. **Nessun client torrent** (`.torrent`/magnet morti): Windows non ne
   ha uno di default, gravità bassa. `ktorrent` 26.12.0-1 verificato in
   extra se si decide di aggiungerlo (+ associazione
   `application/x-bittorrent`).
3. **Condivisione cartelle verso Windows**: serve `samba` + config +
   regole ufw. Gravità bassa-media.
4. **Stampanti legacy non-IPP**: `gutenprint` proposto (36 MB).
5. **.exe**: da ISO10 handler Wine vero (`tushios-windows-handler`);
   resta da dimostrare e2e in VM installata (kit 7-Zip/Notepad++).

## Pacchetti aggiunti in questo audit (prefetch obbligatorio pre-ISO5)

Verificati nei sync DB locali `.build-env` (extra), tutti piccoli e con
dipendenze quasi tutte già in ISO: `skanpage` 26.12.0-1,
`sane-airscan` 0.99.38-1, `nss-mdns` 0.15.1-3, `kdialog` 26.12.0-1
(dialogo .exe/.msi).

## Checklist VM (ISO5, doppio click reale su file campione)

- [ ] .docx/.xlsx/.pptx/.odt/.pdf aperti con l'app della tabella;
      salvataggio .docx senza dialoghi di formato
- [ ] .jpg/.png/**.heic** (foto iPhone) in Gwenview con anteprima in Dolphin
- [ ] .mp4/.mkv/.mp3/.flac/.wmv in VLC (controlla che parta proprio VLC)
- [ ] .zip/.rar/.7z estratti da Ark (menu contestuale "Estrai qui")
- [ ] .txt/.md in Kate, .epub in Okular, .ttf in KFontView, .iso in Ark
- [ ] .exe e .msi: handler `tushios-windows-handler` (4 MIME), avviso fiducia IT, installer vero, icona menu, disinstallazione GUI
- [ ] link http/https da un documento → Firefox; `mailto:` → annotare il comportamento
- [ ] chiavetta exFAT e NTFS: monta, scrive, espelle
- [ ] `smb://` verso una condivisione Windows/altro PC in LAN
- [ ] stampante IPP di rete scoperta e stampa; scanner multifunzione in Skanpage
- [ ] cuffie Bluetooth: pairing + codec (LDAC/aptX se supportati)
- [ ] scorciatoie: Meta, Meta+E, Meta+L, Meta+Shift+S, Meta+I, Meta+., Alt+Tab
- [ ] `xdg-mime query default` per i tipi della tabella = app dichiarate
