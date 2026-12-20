# App predefinite (I5) — audit e scelte

File toccati: `iso/airootfs/etc/firefox/policies/policies.json`,
`iso/airootfs/etc/skel/.config/libreoffice/4/user/registrymodifications.xcu`,
`iso/airootfs/etc/skel/.config/mimeapps.list`. Validati con parser
JSON/XML/INI; ogni desktop file in mimeapps.list corrisponde a un
pacchetto presente in `iso/packages.x86_64` (check automatico).

## Firefox (`firefox` + `firefox-i18n-it` presenti)

- Italiano: `RequestedLocales: [it, en-US]` + `intl.accept_languages`
  it-first. Correttore: `hunspell-it` presente.
- Homepage/new tab: `about:home`, sponsorizzati e Pocket spenti
  (`FirefoxHome`, preferenze activity-stream), barra preferiti
  `newtab` (era `never`: chi arriva da Chrome/Edge la usa).
- Motore di ricerca: esplicito **Google** (`SearchEngines.Default`),
  scelta meno sorprendente per switcher Windows; suggerimenti
  sponsorizzati/web di Firefox Suggest spenti. L'utente può cambiarlo
  (niente lock). DuckDuckGo resta disponibile tra i motori integrati.
- Telemetria/studi/Pocket disattivati; tracking protection attiva
  (anche email tracking + suspected fingerprinting), non bloccata.
- `UserMessaging` spento: niente nag "what's new"/consigli estensioni.
- `DisableAppUpdate`: gli aggiornamenti arrivano da pacman/Discover,
  l'updater interno Arch è già inerte — policy per coerenza.
- `general.autoScroll: true`: rotella centrale come su Windows.
- **uBlock Origin**: non è un pacchetto installato; aggiunto via
  policy `ExtensionSettings` con `installation_mode: normal_installed`
  e `install_url` AMO ufficiale
  (`addons.mozilla.org/firefox/downloads/latest/ublock-origin/latest.xpi`).
  Non `force_installed`: l'utente può disattivarlo/rimuoverlo.
  Caveat: richiede rete al primo avvio di Firefox; offline viene
  ritentato agli avvii successivi, senza errori bloccanti.
- DoH: lasciato al default Firefox (niente policy): forzare un
  provider rompe captive portal/DNS locali.

## LibreOffice (`libreoffice-fresh` + `-it` presenti)

- OOXML default verificato: filtri factory `MS Word 2007 XML` /
  `MS Excel 2007 XML` / `MS PowerPoint 2007 XML` (nomi filtro
  standard), `WarnAlienFormat=false`, locale `it-IT` (unità cm e
  formati data/numeri italiani derivano dal locale).
- Sostituzione font aggiunta (tabella `Font/Substitution/FontPairs`,
  `Replacement=true`, `Always=false`+`OnScreenOnly=false` = sostituisci
  solo se l'originale manca, schermo e stampa):
  Calibri→Carlito, Cambria→Caladea, Arial→Liberation Sans,
  Times New Roman→Liberation Serif, Courier New→Liberation Mono.

### ⚠️ Blocker fuori scope I5 (packages.x86_64)

`ttf-liberation` c'è, ma **`ttf-carlito` e `ttf-caladea` NON sono in
packages.x86_64`**: senza, i documenti Calibri/Cambria (default
Office) ricadono su un font generico e l'impaginazione si sposta.
La tabella di sostituzione è già pronta e si attiva da sola appena i
due pacchetti vengono aggiunti. Da fare nel workstream pacchetti.

## Associazioni file (mimeapps.list, 53 default)

Copertura estesa rispetto alla versione precedente (21):
PDF→Okular; immagini (png/jpg/gif/webp/bmp/tiff/svg/ico)→Gwenview;
video (mp4/mkv/webm/avi/mov/mpeg/ogg) e audio
(mp3/flac/ogg/opus/m4a/aac/wav)→VLC (`vlc-plugins-all` presente);
archivi (zip/7z/rar/tar/gz/bz2/xz/zstd/iso)→Ark;
testo/markdown/json→Kate; OOXML + legacy MS + ODF + rtf/csv→
LibreOffice; http/https/html→Firefox; cartelle→Dolphin.

Note:
- Nessun client mail installato → niente `x-scheme-handler/mailto`
  (un default verso un'app assente è peggio di nessun default).
- EPUB non associato: il backend epub di Okular su Arch non è
  garantito dal solo pacchetto `okular`; da verificare in VM prima
  di associarlo.
- HEIC/AVIF non associati: dipendono da plugin kimageformats non
  verificati in packages.
