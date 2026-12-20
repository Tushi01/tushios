# Ripristina il desktop (reset config KDE)

Workstream I2. Nella finestra **«Ripristina TushiOS»**
(`packages/tushios-recovery/`) c'è un secondo flusso, separato dal
ripristino del sistema: **«Ripristina il desktop»**. Serve quando
barra delle applicazioni, menu Start, tema o scorciatoie sono andati
a posto sbagliato — il caso tipico di chi arriva da Windows e ha
«toccato qualcosa» — senza azzerare l'account e senza terminale.

## Cosa vede l'utente

1. Sezione «Desktop incasinato?» con due pulsanti:
   **«Ripristina il desktop»** e **«Recupera il desktop precedente»**
   (attivo solo se esiste almeno una copia salvata).
2. Conferma in italiano semplice, pulsante predefinito «Annulla»:
   layout/tema/scorciatoie tornano alle impostazioni originali
   TushiOS in stile Windows 11; **file personali non toccati**;
   programmi installati restano; prima viene salvata una copia del
   desktop attuale, quindi è **reversibile** da questa stessa
   finestra; il desktop sparisce per qualche secondo e ricompare.
   Nessuna password: sono file dell'utente.
3. «Recupera il desktop precedente» elenca le copie salvate con
   data/ora in italiano («Desktop del 20 dicembre, ore 21:30»),
   conferma, e rimette quella scelta — salvando prima anche lo
   stato attuale, così pure il recupero è reversibile.
4. Errori in italiano semplice (skel mancante, copia non valida,
   desktop che non si chiude, barra non ripartita → esci/rientra),
   mai codici nudi, mai «a metà in silenzio».

In modalità `--demo` il flusso desktop non tocca nulla.

## Meccanica

Logica separata e testabile senza GUI:
`packages/tushios-recovery/tushios_kde_reset.py` (installata in
`/usr/lib/tushios-recovery/`, importata dalla GUI). La GUI contiene
solo pulsanti/dialoghi e chiama il modulo.

- **Mai root, mai pkexec**: il modulo rifiuta `euid == 0`; l'helper
  privilegiato e la policy polkit restano solo per gli snapshot di
  sistema. Le config utente restano dell'utente.
- **Elenco chiuso** di voci in `~/.config` (`KDE_CONFIG_ENTRIES`):
  `plasma-org.kde.plasma.desktop-appletsrc`, `plasmashellrc`,
  `plasmarc`, `kdeglobals`, `kdedefaults/`, `kwinrc`, `kwinrulesrc`,
  `kglobalshortcutsrc`, `kcminputrc`, `breezerc`, `kscreenlockerrc`,
  `powerdevilrc`, `kactivitymanagerdrc`, `gtk-3.0/settings.ini`,
  `gtk-4.0/settings.ini`. Fuori elenco = mai toccato: documenti,
  foto, config delle app (`dolphinrc`, `mimeapps.list`, autostart…).
- **Backup prima di tutto**, con data/ora, in cartella dedicata
  `~/.local/share/tushios-recovery/desktop-backups/<AAAA-MM-GG_HH-MM-SS>/`
  (`config/` a specchio + `manifest.json` con versione, tipo
  `reset|pre-restore` e per ogni voce presente/assente/tipo; i
  symlink sono registrati come link, mai seguiti). Collisione di
  timestamp → suffisso `-2`, `-3`… Le copie non vengono mai
  cancellate automaticamente (sono piccole; decidere è dell'utente).
- **Reset da `/etc/skel/.config`** (le stesse config di un utente
  nuovo, layout Win11). Voce presente nello skel → copiata (file via
  temporaneo nella stessa cartella + sostituzione atomica); voce
  assente nello skel → rimossa, cioè torna il valore predefinito del
  programma (è già nel backup). Se manca una voce essenziale dello
  skel (appletsrc/kdeglobals/kwinrc) ci si ferma **prima** di
  toccare qualunque cosa, senza creare backup.
- **Recupero backup**: accettate solo copie dentro la cartella
  dedicata con manifest valido e voci ⊆ elenco chiuso (un manifest
  manomesso non può far scrivere fuori da `~/.config`). Rimette
  presenti e assenti com'erano; prima salva lo stato attuale come
  copia `pre-restore`.
- **Errore a metà** (reset o recupero): rollback automatico dalla
  copia appena salvata + errore umano. Il backup resta su disco in
  ogni caso.
- **Plasma in esecuzione**: plasmashell tiene la config del pannello
  in memoria e la riscrive all'uscita, quindi sostituire i file a
  shell accesa verrebbe annullato al logout. Flusso GUI:
  `kquitapp6 plasmashell` (fallback `kquitapp5`, attesa con verifica
  via `pgrep`; se non si chiude **non si tocca nulla**) → reset/
  recupero → riavvio `plasmashell` + `qdbus org.kde.KWin /KWin
  reconfigure` best-effort. KWin e le finestre aperte non si toccano.
  Se la barra non riparte: messaggio «esci e rientra», config già a
  posto.

## Test

Host, senza GUI/root/Plasma veri (HOME temporanea + skel finto,
runner finti per la shell):

```bash
python3 -m unittest discover -s packages/tushios-recovery/tests -v
```

`tests/test_kde_reset.py` copre: reset da skel + backup/manifest,
voci assenti nello skel rimosse ma salvate, file personali e altre
app intatti, recupero completo (anche assenti) con copia
`pre-restore`, skel mancante senza modifiche, rifiuto da root,
backup fuori cartella/manomesso rifiutato, collisione timestamp,
symlink salvato/ripristinato come link, stop/start plasmashell con
mock (spenta/accesa/non si chiude), testi di conferma/errore,
pulsanti in GUI e installazione del modulo nel PKGBUILD.

## Limiti e gate VM/hardware (non verificati su host)

- Flusso GUI vero (click, dialoghi, sparizione/riapparizione della
  barra) richiede PyQt6 + sessione Plasma: da provare in VM sulla
  prossima ISO — incasinare il pannello, «Ripristina il desktop»,
  verificare layout Win11, poi «Recupera il desktop precedente».
- Alcune impostazioni (tema completo, effetti KWin, scorciatoie)
  possono aggiornarsi del tutto solo a logout/login: la conferma e
  il messaggio finale lo dicono.
- `kquitapp6`/`qdbus6` sono i nomi Plasma 6 (fallback Plasma 5
  inclusi); se in VM i nomi differiscono, il flusso degrada a
  «desktop occupato» senza toccare nulla, non a un reset annullato.
- Nessuna potatura automatica dei backup e nessuna UI per
  cancellarli: follow-up possibile se le copie si accumulano.
- Widget/sfondi scaricati in `~/.local/share/plasma` non vengono
  rimossi: il reset rimette il layout, non disinstalla nulla.
