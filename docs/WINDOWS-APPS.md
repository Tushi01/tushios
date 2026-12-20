# Programmi Windows su TushiOS (Wine)

Risposta alla domanda di Mannadi (2026-12-20): **sì, è possibile far
girare molti programmi Windows senza emulazione.** Lo strumento è Wine
("Wine Is Not an Emulator"): traduce le chiamate Windows (Win32) in
chiamate Linux mentre il programma gira **nativamente sulla CPU**, a
velocità quasi piena. Non c'è una macchina virtuale, non serve una
licenza Windows, non si emula un altro processore.

Decisione di Mannadi (2026-12-20): Wine entra in TushiOS, ma deve
essere **super user-friendly** — in passato lo ha trovato "incasinato".
Requisito primario di questo workstream: prefix, winecfg, winetricks,
DLL e ricette **l'utente non deve mai vederli**. Doppio click su
`.exe`/`.msi` → parte l'installer Windows, fine.

Stato ISO10 (2026-12-20 sera, decisione coordinatore dopo verdetto
ISO9): **Wine integrato in ISO10** — set in `iso/packages.x86_64`
(wine, wine-mono, wine-gecko, winetricks, vkd3d, icoutils,
`tushios-windows-apps`), handler doppio click sostituito
(`tushios-exe-info` rimosso, 4 MIME in skel `mimeapps.list`), scheda
welcome «Hai un programma Windows?». Architettura a strati testata
sull'host, ntsync verificato sul kernel in cache. **Test e2e VM con
installer veri (7-Zip/Notepad++) non ancora dimostrato**: la live in
emulazione TCG/llvmpipe ha un limite noto (desktop live non visibile,
kwin crash loop; installato PASS 2/2 con leva `glfinish,triple`) —
limite dell'emulatore, non dimostrato su KVM/virgl/hardware reale.
Finché l'e2e non passa, Wine è «in ISO», non «dimostrato funzionante
in VM». Canonico è il pacchetto
`packages/tushios-windows-apps/` (GUI «Programmi Windows» + CLI
`tushios-windows`); il prototipo logico parallelo
`scripts/windows-apps/tushios-windows` è stato **rimosso il
2026-12-20** dopo la riconciliazione (resta in git history, commit
`9f6d204`): le sue parti migliori sono state portate nel pacchetto
con test (sotto). In `scripts/windows-apps/` resta solo il kit e2e VM,
allineato all'interfaccia canonica.

## Come deve funzionare per l'utente (UX)

1. Doppio click su `Programma.exe` (o `.msi`) in Dolphin.
2. Prima volta: dialogo italiano semplice — "Sto preparando il
   programma Windows…" — preparazione automatica, zero domande
   tecniche. Unico avviso, in parole umane: installa solo programmi
   di cui ti fidi (vedi Sicurezza).
3. Parte l'installer Windows vero, come su Windows.
4. Finita l'installazione, l'app ha la **sua icona vera nel menu
   Start** (e scorciatoia sul desktop su richiesta) e si lancia come
   un'app nativa. Nessuna cartella "Wine", nessun prefix visibile.
5. Disinstallazione GUI: lista "Programmi Windows" con pulsante
   Rimuovi (o azione "Disinstalla" sulla voce di menu). Niente
   pannelli Wine, niente terminale.
6. Errori tradotti in italiano umano con azione suggerita ("Questo
   programma richiede un driver Windows e non può funzionare su
   TushiOS. Cerca l'alternativa in Discover."), mai codici/stack trace.

Da ISO10 il doppio click punta a `tushios-windows-handler.desktop`
del pacchetto canonico, registrato in skel `mimeapps.list` per i 4
tipi `application/x-msdownload`, `application/x-msi`,
`application/vnd.microsoft.portable-executable`,
`application/x-ms-dos-executable`. Il vecchio `tushios-exe-info` è
stato rimosso (binario, desktop file, riga `profiledef.sh`). Nota:
utenti già installati con vecchio `~/.config/mimeapps.list` non
vengono aggiornati dallo skel: serve migrazione updater se Wine
arriva via aggiornamento.

Interfaccia canonica (`packages/tushios-windows-apps/`, comando
`tushios-windows` installato in `/usr/bin` dal PKGBUILD):

- Doppio click / `install <file.exe|.msi>`: avviso di fiducia una
  tantum (inclusa la frase che il programma vede i file dell'utente)
  → ambiente isolato per-app invisibile in
  `~/.local/share/tushios-windows/prefixes/<slug>/` → preparazione
  silenziosa (font, DXVK/VKD3D se presenti, mono/gecko rilevati) →
  installer vero → rilevamento programma (scorciatoie installer →
  Program Files → resto di `drive_c` tipo AppData, esclusi
  disinstallatori/cartelle di sistema; fallback programma portatile)
  → icona vera nel menu Start **e sul desktop**, con azione
  **Disinstalla** col clic destro → notifica "pronto".
  `install --yes`: niente finestra/conferme (kit VM e script).
  Reinstallare/aggiornare lo stesso programma riusa lo stesso
  ambiente: niente doppioni, dati conservati; un aggiornamento
  fallito non distrugge la vecchia installazione.
- `launch <slug|nome>`: lancio dal menu, indistinguibile da un'app
  nativa; errori tradotti in italiano, dettaglio solo nei log
  (`~/.local/share/tushios-windows/logs/<slug>.log`).
- `list [--json]` / GUI "Programmi Windows": icona, nome, data,
  spazio occupato, Avvia/Rimuovi/Installa. Mai percorsi di prefix,
  mai nomi di DLL. Registro unico
  `~/.local/share/tushios-windows/registry.json` (scrittura atomica,
  recupero se corrotto).
- `remove <slug|nome> [--yes]`: conferma IT (grafica se lanciata
  dall'azione Disinstalla del menu) → chiude l'ambiente
  (`wineserver -k`) e rimuove prefix + icone menu/desktop; i
  documenti dell'utente restano. Tollerante se l'utente ha già
  cancellato qualcosa a mano.
- `--check` / `--version`: controllo rapido senza Qt (import PyQt6
  pigro).
- Niente voci di menu create da Wine
  (`WINEDLLOVERRIDES=winemenubuilder.exe=d` sempre): una sola voce
  prevedibile per app, creata da noi.
- Ricette automatiche (DXVK/VKD3D/font/.NET, sotto) applicate dal
  wrapper senza esporre winetricks/winecfg di default.

Portato nel pacchetto dal prototipo logico rimosso (2026-12-20, con
test): azione Disinstalla nel `.desktop`, `winemenubuilder` spento,
attesa `wineserver -w` se l'installer lascia un processo figlio prima
di dichiarare fallimento/portatile, `wineserver -k` alla rimozione,
rilevamento eseguibile fuori da Program Files con esclusioni più
larghe (disinstallatori con prefisso produttore), reinstallazione
nello stesso ambiente, flag `--yes`. Il pacchetto era già migliore
per GUI, registro, errori IT, ricette, icona desktop e nomi umani:
per questo è lui il canonico e lo script è stato eliminato, non
viceversa.

## Architettura: pacchetti veri (repo Arch, verificati 2026-12-20)

Numeri dai database sync locali `.build-env` (core/extra/multilib),
chiusura dipendenze calcolata rispetto alla chiusura ISO attuale
(165 pacchetti top-level, ~1067 in chiusura secondo lo snapshot db).
Versioni e dimensioni sono quelle dello snapshot, da riverificare
alla build.

| Pacchetto | Repo | Versione | Download | Installato | Note |
|---|---|---|---|---|---|
| `wine` | extra | 11.23-1 | 77,3 MiB | 592,9 MiB | WoW64 puro (sotto) |
| `wine-staging` | extra | 11.23-1 | 79,2 MiB | 599,5 MiB | sperimentale, **scartato** |
| `wine-mono` | extra | 11.3.0-1 | 44,2 MiB | 219,3 MiB | .NET open source nei prefix |
| `wine-gecko` | extra | 2.47.4-2 | 82,0 MiB | 207,2 MiB | motore HTML (mshtml) nei prefix |
| `winetricks` | extra | 20260125-2 | 0,2 MiB | 0,9 MiB | solo interno, mai esposto |
| `vkd3d` | extra | 2.1-1 | 0,9 MiB | 3,8 MiB | Direct3D 12 → Vulkan (WineHQ) |
| `lib32-vkd3d` | multilib | 2.0-1 | 0,8 MiB | 2,1 MiB | probabilmente inutile con WoW64, da verificare |
| `icoutils` | extra | 0.32.3-4 | ~0 MiB | 0,1 MiB | estrazione icona vera dall'.exe |
| `lutris` | extra | 0.5.23-2 | 2,5 MiB | 14,2 MiB | GUI giochi, **scartata** (sotto) |
| `bottles` | — | — | — | — | **non esiste nei repo Arch** |
| `dxvk-bin` | AUR | — | — | — | **non nei repo ufficiali** |
| `q4wine`, `playonlinux` | — | — | — | — | non nei repo (AUR, datati) |

Dettagli che contano:

- **Niente lib32 per Wine.** Da Wine 10.8-2 (giugno 2025) Arch
  compila `wine`/`wine-staging` in modalità **new WoW64**: anche le
  app Windows a 32 bit girano nel processo Wine a 64 bit tramite
  thunking, senza librerie Linux a 32 bit e senza dipendenza da
  multilib. Caveat noti: prestazioni OpenGL ridotte per app 32 bit
  che usano OpenGL diretto; vecchi prefix `WINEARCH=win32` da
  ricreare (per noi irrilevante: partiamo da zero). Multilib resta
  comunque attivo in `iso/pacman.conf` e nel `pacman.conf` installato
  (già così, costo ISO nullo finché non si installano lib32) e serve
  a Steam/giochi, non a Wine.
- **Dipendenze già quasi tutte in ISO.** Le optdepends di `wine`
  (alsa, cups, ffmpeg, gnutls, gstreamer e plugin, libpulse, sane,
  sdl2, libusb…) sono già nella chiusura ISO. Fuori restano solo
  `alsa-plugins`, `dosbox`, `samba` (NTLM), `unixodbc`: non servono
  per la v1. `ntsync-autoload` (dipendenza di wine) richiede
  `NTSYNC-MODULE`, fornito da `linux-lts` in ISO: verificato con dati
  il 2026-12-20, vedi sezione «Kernel e ntsync» sotto. Nessun kernel
  extra tirato dentro.
- **`wine`, non `wine-staging`.** Staging è il ramo sperimentale
  (patch non ancora upstream): più compatibilità a volte, più
  regressioni altre. Per un prodotto rifinito serve il ramo stabile
  di sviluppo raccomandato da ArchWiki. In più `winetricks` dipende
  dal nome `wine`: con staging preinstallato, pacman rischia di
  proporre la sostituzione/conflicto in installazioni successive.
- **Icone vere:** Wine da solo crea voci menu in
  `~/.local/share/applications/wine/` tramite winemenubuilder, con
  icone estratte in `~/.local/share/icons/`. Noi lo disattiviamo
  (`WINEDLLOVERRIDES=winemenubuilder.exe=d`) e creiamo **una** voce
  prevedibile per app, icona estratta dall'eseguibile installato con
  icoutils (`wrestool`/`icotool`), fallback icona generica. Nota:
  icoutils tira una catena perl-libwww (~20 pacchetti minuscoli);
  alternativa futura: parser PE/ICO in Python nel wrapper, zero
  dipendenze. Da decidere nel pacchetto GUI.

### Bottles vs Lutris vs wrapper nostro

| | Bottles (Flatpak) | Lutris (extra) | Wrapper TushiOS |
|---|---|---|---|
| Disponibilità | solo Flathub (`com.usebottles.bottles`), niente repo Arch | extra, +46 pacchetti / +19,5 MiB download / +102 MiB installati sopra l'ISO attuale | nostro, stdlib |
| Peso | app ~171 MiB download + runtime GNOME (centinaia di MiB) + ~70 MB componenti al primo avvio | vedi sopra, più Wine a parte | Wine preinstallato (sotto) |
| UX ex-Windows | buona ma espone "bottiglie", runner, ambienti Gaming/Application: è lo strumento per smanettoni gentili | pensata per giochi, installer script, concetti da gamer | doppio click e basta; prefix invisibili |
| Aspetto | GTK/libadwaita, alieno su Plasma stile Windows 11 | GTK, idem | dialoghi KDE nativi, italiano semplice |
| Sandbox | Flatpak ma permessi larghi (rete, dispositivi, file): protezione più teorica che reale per un .exe | nessuna | nessuna (come Wine nudo, vedi Sicurezza) |
| DXVK/VKD3D | inclusi e automatici (suo vero punto di forza) | gestiti per-gioco | ricette nostre (sotto) |

**Vince il wrapper nostro**: il requisito di Mannadi è semplicità
ex-Windows, non potenza. Bottles resta installabile da Discover per
chi lo vuole (Flatpak/Flathub già attivi), ma non è la strada di
default e non va preinstallato. Lutris scartata: gaming-centrica,
+102 MiB per una GUI che espone concetti che vogliamo nascondere.

### Ricette automatiche (invisibili all'utente)

- **DirectX 9–11 → DXVK** (Vulkan): il salto di prestazioni per i
  giochi. DXVK **non è nei repo Arch ufficiali** (solo AUR
  `dxvk-bin`): non si può preinstallare da repo firmati. Opzioni:
  (1) pacchettizzarlo noi nel repo `[tushios]` firmato, versione
  pinnata, DLL copiate nel prefix dal wrapper per le app "gioco";
  (2) verbo `winetricks dxvk`, che scarica da GitHub a runtime
  (rete obbligatoria, versione non pinnata, da dichiarare in
  PRIVACY.md). Raccomandazione: **(1) in v1.1 gaming**, v1 con
  wined3d integrato (Direct3D→OpenGL, più lento ma funziona per app
  e giochi leggeri/vecchi). Su GPU reale con Vulkan
  (`vulkan-radeon`/`vulkan-intel` già in ISO) DXVK gira bene; in VM
  senza GPU, `vulkan-swrast` (lavapipe, appena aggiunto) è Vulkan su
  CPU: DXVK in VM sarebbe lentissimo e non va usato come prova
  prestazioni.
- **DirectX 12 → VKD3D**: `vkd3d` in extra è l'implementazione
  WineHQ usata da Wine stesso (0,9 MiB: preinstallarlo è gratis).
  `vkd3d-proton` (quello dei giochi Proton) è solo AUR
  (`vkd3d-proton-bin`): stessa strada di DXVK, pacchetto nostro
  pinnato in v1.1 se serve.
- **.NET**: `wine-mono` preinstallato copre la maggior parte delle
  app .NET Framework senza scaricare nulla. .NET vero Microsoft via
  ricetta winetricks (`dotnet48` ecc.) solo come riparazione
  automatica se un'app non parte, con avviso rete/EULA tradotto.
  .NET (Core) moderno: runtime Windows installabile nel prefix,
  funziona in genere bene.
- **Font**: `ttf-liberation`, `ttf-carlito`, `ttf-caladea` già in
  ISO danno sostituzioni metriche di Arial/Times/Calibri/Cambria via
  fontconfig: i documenti si impaginano giusti senza scaricare i
  font Microsoft. `corefonts` via winetricks solo su richiesta
  (EULA Microsoft, download): non di default.
- **Visual C++ redistributable, DirectX runtime, msxml…**: verbi
  winetricks noti (`vcrun2022`, `d3dx9`, `msxml6`) come ricette di
  riparazione automatica: se l'app installata crasha al primo avvio,
  il wrapper propone "Provo a ripararla?" e applica la ricetta senza
  mostrare nomi tecnici. In v1 basta la ricetta base (mono+gecko+
  font di sistema); le riparazioni sono v1.1, guidate dai test reali.

### Prefix per-app vs prefix unico

| | Per-app (scelta) | Unico condiviso |
|---|---|---|
| Isolamento | un installer rotto/malware non tocca le altre app; disinstallazione = cancella la cartella, pulita | DLL/registro condivisi: un'app può rompere le altre; disinstallazione sporca |
| Disco | ogni prefix replica mono/gecko/registro: **stima 200–600 MiB per app** (da misurare nel test VM) | un solo prefix, poi solo le app |
| RAM | uguale: wineserver/servizi solo per le app in esecuzione | uguale |
| Semplicità utente | invisibile in entrambi i casi | invisibile |

Per-app, perché disinstallazione pulita e isolamento valgono più
del disco su PC moderni; la GUI mostra lo spazio per app così
l'utente capisce dove va il disco. Mitigazione futura se il disco
pesa: prefix "leggeri" senza gecko per app che non usano HTML
(`WINEDLLOVERRIDES=mshtml=`), da valutare con misure reali.

## Peso: preinstallato vs 1-click (numeri)

Delta calcolati sulla chiusura ISO attuale (snapshot db 2026-12-20):

| Opzione | Pacchetti in più | Download | Installato su disco | Delta ISO stimato* |
|---|---|---|---|---|
| solo `wine` | +2 | 77,3 MiB | 592,9 MiB | ~75 MiB |
| `wine`+`wine-mono` | +3 | 121,5 MiB | 812,2 MiB | ~118 MiB |
| **raccomandato**: wine+mono+gecko+winetricks+vkd3d+icoutils | +28† | **205,3 MiB** | **1025,8 MiB** | **~200 MiB** |
| raccomandato senza gecko | +27† | 123,3 MiB | 818,6 MiB | ~120 MiB |
| raccomandato + Lutris | +~73 | ~225 MiB | ~1128 MiB | ~220 MiB |
| Bottles Flatpak (alternativa) | runtime GNOME a parte | ~171 MiB app + centinaia MiB runtime + ~70 MB componenti | >1 GiB tipico | n/a (non in ISO) |

\* Stima onesta: squashfs zstd-15 (profilo attuale) comprime Wine
circa come il pacchetto .pkg.tar.zst (77,3/592,9 MiB ≈ 13%); il
delta ISO segue il download, non l'installato. Da confermare con la
prima build che lo include.
† I +28 includono la catena perl di icoutils (~20 pacchetti, pochi
MiB); senza icoutils (icone via parser Python) sarebbero +8.

**ISO risultante: ~2,79 GB + ~0,20 GB ≈ 3,0 GB**, dentro il target
spec 2,5–3,5 GB. RAM: a riposo zero (nessun demone; wineserver parte
solo con un'app Windows aperta, stima 100–300 MiB di overhead per
app in esecuzione, da misurare — su 4 GB va bene per app da ufficio,
stretto per giochi pesanti, come su Windows). Disco sistema
installato: +~1,0 GiB, più i prefix per-app.

**Raccomandazione: preinstallato** (set raccomandato sopra), perché
l'alternativa 1-click è peggiore su ogni asse che conta qui:

- Discover **non può** installare pacchetti pacman: backend
  PackageKit escluso di proposito (solo Flatpak+fwupd, vedi
  `iso/packages.x86_64`). Un 1-click richiederebbe un nostro
  installatore privilegiato (pkexec + pacman) da scrivere, testare
  e mantenere.
- Installare da rete al primo doppio click = serve rete, attesa,
  e su Arch installare senza `-Syu` completo è la ricetta per gli
  aggiornamenti parziali che rompono il sistema. Wine è nei repo
  Arch ufficiali firmati, quindi tecnicamente possibile, ma fragile.
- Offline o rete lenta: il primo `.exe` fallisce. È esattamente
  l'esperienza "incasinata" che Mannadi vuole evitare.
- Il peso preinstallato (~200 MiB ISO) sta nel target; se un giorno
  l'ISO sfora, la prima valvola è togliere `wine-gecko` (−82 MiB
  download, si perdono le app che renderizzano HTML interno).

Tempi: **non in ISO8** (bisezione kwin in corso). Integrazione alla
prima build dopo il via libera del coordinatore, con test e2e VM
come gate (sotto). Se la release v1 deve uscire prima, Wine entra
in v1.1 con lo stesso set: il lavoro è pronto, non va improvvisato
nella release.

## Compatibilità attesa (onesta, per categoria)

| Categoria | Attesa |
|---|---|
| Utility leggere (7-Zip, Notepad++, WinSCP, PuTTY…) | in genere **funzionano bene** |
| App da ufficio/gestionali .NET, vecchi programmi aziendali | spesso funzionano (wine-mono); da provare caso per caso |
| Giochi DirectX 9–11 senza anti-cheat kernel | bene su GPU reale con DXVK (v1.1); discreti con wined3d; **in VM senza GPU: lenti, non è un test valido** |
| Giochi DirectX 12 | possibili con VKD3D-Proton (v1.1), GPU Vulkan vera obbligatoria |
| Microsoft Office recente, Adobe CC | **problematici/non supportati**: usare LibreOffice/GIMP già in ISO |
| Anti-cheat kernel (Vanguard, EAC/BattlEye in modalità kernel) | **impossibili per design** (spec v1 già li esclude) |
| Driver Windows, antivirus, VPN con driver, software con dongle USB proprietaria | **impossibili**: un driver Windows non può girare su Linux |
| App 32 bit | supportate via WoW64 senza lib32; OpenGL diretto più lento |
| App ARM64 Windows | no (CPU x86_64, nessuna emulazione) |
| Stampa | stampanti di sistema via CUPS in genere visibili; funzioni avanzate del driver Windows no |
| USB/seriale | parziale (dispositivi semplici sì, hardware speciale spesso no) |
| .NET Framework / .NET moderno | wine-mono di serie; runtime vero come ricetta |

## Kernel e ntsync (verificato con dati, 2026-12-20)

Domanda: il kernel scelto ha ntsync, la sincronizzazione NT in-kernel
che rende Wine veloce nei programmi multi-thread (giochi in primis)?
**Sì, verificato sul pacchetto reale in cache**, non a memoria:

| Fatto | Valore verificato |
|---|---|
| Kernel in ISO | `linux-lts` **6.18.68-2** (pacchetto in `.build-env` cache) |
| Modulo presente | `usr/lib/modules/6.18.68-2-lts/kernel/drivers/misc/ntsync.ko.zst` nel pacchetto → `CONFIG_NTSYNC=m` (il pacchetto Arch non include il file config; il modulo compilato è la prova) |
| Provides | `.PKGINFO`: `provides = NTSYNC-MODULE` |
| Caricamento | `ntsync-autoload` 1-1 (dipendenza obbligatoria di `wine` 11.23-1) installa `usr/lib/modules-load.d/10-ntsync.conf` con `ntsync`: modulo caricato al boot, `/dev/ntsync` presente senza fare nulla |
| Wine pronto | `usr/bin/wineserver` del pacchetto wine 11.23-1 contiene il riferimento a `/dev/ntsync`: supporto compilato dentro |
| Requisito a monte | ntsync è in mainline da **Linux 6.14**; Wine lo usa **di default da Wine 10.16**, nessuna variabile da impostare |

Attivazione: **automatica**. In Wine vanilla 11.x non serve e non
esiste un flag ntsync: se `/dev/ntsync` è apribile, wineserver lo usa.
`WINEFSYNC`/`WINEESYNC` in Wine vanilla **non fanno nulla**: fsync ed
esync sono patch Proton (Valve), mai entrate in Wine upstream, e
upstream non prevede di aggiungerle proprio perché ntsync le supera
(ArchWiki, pagina Wine). In Proton invece fsync/esync restano il
fallback storico e ntsync è usato di default dalle versioni recenti
(Proton 11.0-1 in poi secondo ArchWiki).

Senza ntsync (kernel < 6.14 o modulo non caricato): Wine vanilla
ricade sulla sincronizzazione via wineserver (ogni wait/mutex è un
giro di messaggi verso il processo server): funziona tutto, ma i
programmi con molti thread — giochi — possono perdere molto. Non è
il nostro caso: 6.18 LTS è ben oltre il requisito 6.14, quindi
**nessun trade-off da fare**: restiamo su `linux-lts` (stabilità per
il target ex-Windows 4 GB), niente kernel mainline, niente DKMS
(che richiederebbe headers+compilazione a ogni aggiornamento:
fragile e contrario alla semplicità). Se un giorno si tornasse a un
LTS < 6.14, la scelta sarebbe: accettare wineserver-sync (lento nei
giochi) o passare a mainline; DKMS resta sconsigliato.

Prestazioni attese: **letteratura, non misura nostra** (VM senza GPU
non è un banco valido). A monte, ntsync elimina il collo di bottiglia
wineserver ed è semanticamente esatto (stesse primitive NT): nei
titoli CPU-bound i guadagni riportati dalla community rispetto a
wineserver-sync sono grandi (da pochi % a multipli, per titolo);
rispetto a fsync il vantaggio è soprattutto correttezza/compatibilità
più che FPS. Da misurare su hardware reale quando ci sarà; nel kit
VM si può solo verificare che `/dev/ntsync` esista e che
`tushios-windows --check` riporti «Sincronizzazione veloce (ntsync):
attiva».

## Layer completo: inventario onesto

Stato di ogni componente: **preinstallato** (set raccomandato),
**pacchetto TushiOS** da creare, **ricetta** (applicata dal wrapper,
con download dichiarato), **impossibile** per design.

| Componente | Stato | Note oneste |
|---|---|---|
| Wine 11.23 WoW64 puro | preinstallato (set raccomandato) | App 32 bit senza lib32/multilib; caveat OpenGL diretto 32 bit più lento |
| ntsync | preinstallato via kernel+autoload | Vedi sezione sopra; zero configurazione |
| esync/fsync | non in Wine vanilla | Solo Proton; irrilevanti con ntsync attivo |
| wined3d (D3D→OpenGL) | preinstallato (dentro Wine) | Fallback sempre disponibile, più lento |
| DXVK (d3d9/10/11→Vulkan) | **pacchetto TushiOS v1.1** (pinnato/firmato; solo AUR a monte) | Il wrapper lo applica già in silenzio se presente sul sistema; v1 senza = wined3d |
| vkd3d extra (WineHQ, d3d12→Vulkan) | preinstallato (0,9 MiB) | È l'implementazione di Wine stesso, **diversa** da VKD3D-Proton |
| VKD3D-Proton (d3d12 giochi) | **pacchetto TushiOS v1.1** (solo AUR a monte) | Quello che usano i giochi Proton; più completo per i titoli D3D12 |
| wine-mono (.NET open source) | preinstallato | Copre gran parte delle app .NET Framework, offline, nessuna EULA |
| .NET Framework vero Microsoft | ricetta (`dotnet48` ecc.) | Download da Microsoft al primo uso, EULA Microsoft, niente offline: solo se mono non basta (ricetta/auto-guarigione), consenso coperto dall'avviso fiducia |
| .NET moderno (Core/5+) | ricetta/installer nel prefix | Runtime Windows installabile dall'app stessa; in genere funziona |
| wine-gecko (mshtml) | preinstallato (prima valvola peso) | App con HTML incorporato |
| Media Foundation (mfplat) | parziale in Wine + ricetta `mf` | Codec base ok via GStreamer/ffmpeg già in ISO; la ricetta scarica componenti Microsoft; **DRM streaming (Netflix ecc. in app Windows) impossibile**: serve il browser nativo |
| Font core Microsoft | ricetta `corefonts` (EULA+download) | Di default NON serve: Liberation/Carlito/Caladea metrici già in ISO e copiati nel prefix dal wrapper |
| Runtime Visual C++ | ricetta on-demand (`vcrun2010…2022`) | Vedi strato 1 sotto: non nel template di ogni prefix |
| DirectX runtime (d3dx9 ecc.) | ricetta on-demand | Solo le DLL che l'analisi/log indica |
| Driver Wayland Wine | presente in Wine 11 (`winewayland.drv` nel pacchetto, verificato) | Abilitato di default da Wine 10, **ma** se XWayland è disponibile Wine preferisce il driver X11: su Plasma Wayland TushiOS le app Windows girano via XWayland (scelta v1: clipboard/scaling più maturi). Wayland nativo forzabile con `DISPLAY` vuoto o registro `HKCU\Software\Wine\Drivers\Graphics=wayland`: da valutare per-app via ricetta `env` se un titolo ne beneficia; fractional scaling e clipboard restano i punti deboli noti del driver Wayland |
| Audio | preinstallato | `winepulse`/`winealsa` nel pacchetto (verificato); PipeWire+pipewire-pulse+pipewire-alsa già in ISO |
| Stampa | preinstallato | CUPS già in ISO, optdepend cups di Wine soddisfatta: stampanti di sistema visibili, funzioni avanzate del driver Windows no |
| Controller | preinstallato | SDL2 già nella chiusura ISO (optdepend di Wine): gamepad in genere riconosciuti |
| Vulkan GPU reale | preinstallato | `vulkan-radeon`/`vulkan-intel` in ISO: DXVK/VKD3D pieni su hardware vero |
| Vulkan in VM | `vulkan-swrast` (lavapipe) in ISO | Vulkan su CPU: utile per far partire, **non** per giudicare prestazioni giochi |
| Anti-cheat kernel (Vanguard, FACEIT, EAC/BattlEye kernel) | **impossibile** | Richiedono un driver nel kernel Windows: nessun layer può fornirlo su Linux. Alcuni titoli abilitano EAC/BattlEye per Proton con scelta dello sviluppatore: è una decisione loro, non promettibile da noi |
| Driver Windows `.sys`, antivirus, VPN con driver, dongle proprietarie | **impossibile** | Un driver Windows non gira su Linux, punto |
| DRM kernel / servizi kernel | **impossibile** | Come sopra |
| App ARM64 Windows | **impossibile** | CPU x86_64, nessuna emulazione (scelta di prodotto) |

## Architettura a strati (risposta all'obiezione di Mannadi)

Mannadi, 2026-12-20: sul database ricette, «non potrà mai essere
grande abbastanza per tutti i programmi». **Ha ragione, se fosse solo
un elenco curato a mano.** Per questo il database curato è
**l'ultimo strato, non il sistema**. La maggioranza dei programmi
deve funzionare senza che nessuno abbia mai scritto una ricetta per
loro:

1. **Default intelligenti (la norma).** Ogni programma parte in un
   ambiente già ben configurato: prefix isolato, font metrici
   copiati, DXVK/VKD3D applicati se presenti sul sistema, mono/gecko
   rilevati (o disattivati in silenzio se assenti, niente finestre
   tecniche Wine), ntsync attivo dal kernel, niente voci di menu
   duplicate. Valutato il runtime Visual C++ preinstallato nel
   template di ogni prefix: **scartato**. Ogni prefix replicherebbe
   le DLL Microsoft (decine di MiB per app su disco, su PC da 4 GB
   RAM spesso con dischi piccoli), richiede il download dei
   redistributable Microsoft con la loro licenza per ogni ambiente, e
   la maggior parte delle app o lo include nel proprio installer o
   non ne ha bisogno. On-demand è meglio: winetricks scarica una
   volta sola nella cache condivisa `~/.cache/winetricks` e installa
   nel singolo prefix che ne ha bisogno, quando analisi statica o
   auto-guarigione lo indicano.
2. **Analisi statica pre-lancio (implementata).** Parser PE in
   Python puro nel pacchetto canonico (`parse_pe`): header PE,
   tabella delle DLL importate, header CLR (.NET), firme installer
   (NSIS/Inno/InstallShield/MSI). Dagli import si deducono le
   dipendenze note — `d3d9/10/11`→DXVK, `d3d12`→VKD3D,
   `vcruntime140/msvcp140`→`vcrun2022`, `msvcr120`→`vcrun2013`,
   `d3dx9_*`→`d3dx9`, `mfplat`→`mf`, .NET→mono — e si preparano da
   sole prima dell'installazione. Limite onesto: molti installer
   sono pacchetti compressi che importano quasi solo `kernel32`: lì
   l'analisi vede poco e il lavoro passa allo strato 3 (e l'analisi
   dell'eseguibile installato resta possibile in futuro). Se il
   parsing fallisce: fallback ai default, nessun errore all'utente.
3. **Auto-guarigione (implementata).** Se installazione o primo
   avvio falliscono per un componente mancante, il wrapper legge
   l'output Wine, riconosce i pattern noti (`Library X.dll not
   found` nei formati reali, runtime CRT, `mscoree`, `mfplat`),
   mappa a una correzione dalla lista consentita, la applica e
   riprova da solo: **max 3 tentativi, stesso fix mai due volte**
   (anti-loop). L'utente vede solo «Sto sistemando una dipendenza
   del programma…». Se dopo i tentativi fallisce ancora: errore
   italiano umano, dettaglio solo nei log. Limite onesto: le
   funzioni non implementate di Wine (`unimplemented function`) non
   hanno fix automatico: lì serve un aggiornamento Wine o la
   ricetta curata, e il semaforo lo deve riflettere.
4. **Ricette curate (l'eccezione).** `recipes.json` solo per app
   popolari o problematiche note (seed iniziale: 25 ricette), con
   semaforo e azioni dichiarative. È la coda lunga popolare, non la
   copertura di base.
5. **Apprendimento locale (implementato, solo locale).** Analisi,
   ricetta, semaforo e correzioni che hanno funzionato sono salvati
   nel registro dell'app (`compat`, `env`, `learned_fixes`,
   `analysis`) e riusati a reinstallazione/aggiornamento e a ogni
   avvio: il programma «impara» sul PC dell'utente senza che nessuno
   curi un database centrale. Segnalazione anonima verso TushiOS:
   **solo proposta documentata, non implementata** (nessun endpoint
   esiste). Se un giorno si farà: opt-in esplicito con consenso in
   italiano semplice («Vuoi aiutare a migliorare TushiOS segnalando
   in forma anonima quali programmi funzionano?»), mai attiva di
   default, payload minimo (hash SHA256 dell'eseguibile, correzioni
   applicate, esito; **niente** nomi file personali, percorsi o dati
   utente), coerente con `docs/PRIVACY.md` da aggiornare prima.

Copertura attesa per strato — **stime oneste, non misure** (nessuna
verifica VM ancora; da sostituire con dati reali dopo il gate e2e):
default da soli coprono la maggioranza delle utility e app da
ufficio leggere; analisi statica + auto-guarigione recuperano una
fetta ulteriore significativa dei fallimenti «componente mancante»,
che sono i più comuni; le ricette curate coprono le app popolari
problematiche note; resta un residuo **rosso impossibile** (tabella
layer sopra) che nessuno strato può spostare, e una zona grigia di
app che si avviano ma con funzioni mancanti. Non promettiamo
percentuali finché non le misuriamo: chi promette «100% dei
programmi Windows» sta mentendo, e il semaforo serve a dirlo prima,
in italiano semplice.

### Corpus community: riuso con licenze verificate

Non reinventiamo la conoscenza di compatibilità; la riusiamo dove la
licenza lo consente, altrimenti la usiamo solo come riferimento umano
per scrivere ricette nostre:

| Fonte | Cosa riusiamo | Licenza/termini | Come si aggiorna |
|---|---|---|---|
| winetricks | I **verbi eseguibili** (programma installato nel set): ricette/analisi/auto-guarigione li invocano da una lista chiusa | LGPL-2.1-or-later (verificato) | Si aggiorna col sistema dai repo Arch firmati; i componenti che scarica restano dei rispettivi produttori (Microsoft ecc.), download dichiarato all'utente |
| Bottles | Riferimento umano per quali dipendenze servono a quali app | App GPL-3.0; licenza dei dati ricette/ dipendenze non chiara a sufficienza per un import automatico | Nessun import: le nostre ricette si scrivono a mano citando la fonte nel campo `source` |
| Lutris | Riferimento umano (installer script giochi) | Client GPL-3.0; gli script vivono sul servizio lutris.net con termini propri | Nessun import automatico/scraping; riferimento umano come sopra |
| ProtonDB / WineHQ AppDB | Riferimento umano per il semaforo delle app popolari | Dati community con termini dei rispettivi siti: **niente scraping né import automatico** senza un permesso/licenza chiara | Consultazione manuale quando si aggiunge una ricetta curata; la confidenza è dichiarata nel campo `confidence` e `tested` resta false finché non verifichiamo noi |

### Ricette curate e semaforo (formato)

`packages/tushios-windows-apps/recipes.json`, installato in
`/usr/share/tushios-windows-apps/recipes.json`: dato versionato
(`schema_version: 1`), si aggiorna col pacchetto TushiOS, il codice
non cambia. Ogni ricetta: `id`, `name_it`, `match` (pattern regex sul
nome installer, `sha256` opzionale che deve combaciare davvero e
vince sul nome), `traffic_light`, `tested`, `confidence`, `source`,
`note_it` e `alternative_it` in italiano semplice, `actions`
dichiarative (`dll_override`, `env`, `winetricks` da lista chiusa,
`registry`, `runtime` dxvk/vkd3d/mono/gecko). Regole di onestà nel
codice, non solo nel dato: **verde solo se `tested=true`** (verifica
reale nostra in VM/hardware), altrimenti declassata a gialla; i
verbi winetricks fuori lista consentita vengono saltati e loggati;
le azioni con download partono solo col consenso coperto
dall'avviso di fiducia una tantum o dall'avviso compatibilità
accettato, mai in `--yes` senza quel consenso pregresso; un'azione
fallita non blocca mai l'installazione. Seed 2026-12-20: 25 ricette
(utility note, Office vecchio/recente, Adobe, anti-cheat, Steam/
Minecraft/Discord/Zoom/iTunes/Media Player, Visual Studio, SQL
Server, AutoCAD, gioco DirectX generico), **tutte `tested=false`**:
sono conoscenza generale dichiarata, non verifiche nostre. In più,
segnali dal nome senza ricetta (antivirus con driver, ARM64,
installer driver → rosso; BattlEye, VPN, dongle → giallo) e, nel
dubbio, giallo: **mai un blocco**, anche sul rosso l'utente può
provare comunque. Dialogo italiano solo per giallo/rosso specifico;
verde e programma sconosciuto procedono in silenzio (lo sconosciuto
è giallo generico nei log/registro, senza dialogo modale a ogni
doppio click: sarebbe esattamente l'esperienza incasinata da
evitare). Contributi futuri: una ricetta = una voce JSON con fonte e
confidenza; `tested=true` solo con evidenza VM allegata.

## Gaming: GE-Proton pinnato, niente ProtonUp-Qt preinstallato (S1, ISO11/v1.1)

Spunto Feed scelto da Tushi (2026-12-20): GE-Proton + ProtonUp-Qt.
Verifica reale 2026-12-20 (db sync locali `.build-env` core/extra/
multilib, API GitHub/AUR/Flathub, nessun tarball scaricato):

| Componente | Canale reale | Versione/peso | Licenza | Decisione |
|---|---|---|---|---|
| ProtonUp-Qt | **non nei repo Arch ufficiali**; AUR `protonup-qt`, Flathub `net.davidotek.pupgui2`, AppImage | AUR 2.16.0-1 (dipende da pyside6 e altri 9 pacchetti); Flathub 2.16.0, download ~65 MiB + runtime KDE | GPL-3.0(-or-later) | **Non preinstallato** (sotto) |
| GE-Proton | **non nei repo Arch**; AUR `proton-ge-custom-bin`, tarball GitHub GloriousEggroll | **11-19** (2026-12-14, hotfix): tarball x86_64 **599.002.993 byte (~571 MiB)**, SHA512 `b50f3727…e71dc5`, SHA256 asset `84f8a906…877f9f`. **11-18 ritirata** dal manutentore (patch lsteamclient/umu-helper/steam-helper/Wayland overlay mancanti): mai usarla | mista (BSD/custom/LGPL/MIT/MPL/zlib, da AUR) | **Pinnato 11-19, scaricato on-demand** |
| `umu-launcher` | **multilib ufficiale** | 1.4.4-1, 0,4 MiB download / 1,2 MiB installato, ma tira lo stack lib32 stile Steam (lib32-mesa 13,6 + lib32-llvm-libs 42,7 + lib32-gcc-libs 10,8 + lib32-icu 10,9 MiB download solo i maggiori): delta ISO stimato **100–180 MiB download, da misurare nella build ISO11** | GPL-3.0-only | **In `iso/packages.x86_64`** (runner) |
| DXVK / VKD3D-Proton | non nei repo (AUR `dxvk-bin` 3.2.0-1 zlib/libpng, `vkd3d-proton-bin` 3.2-1 LGPL) | **già inclusi in GE-Proton11-19** (note di rilascio: DXVK v3.2.1-8, dxvk-nvapi, VKD3D-Proton) | — | Nessun pacchetto separato per la modalità gioco |

Perché non ProtonUp-Qt preinstallato, pur essendo lo strumento
«standard»: (1) AUR-only su Arch = fiducia in un PKGBUILD di terzi
nella ISO, o Flatpak con runtime KDE a parte; (2) espone esattamente
ciò che TushiOS nasconde: elenchi di versioni da scegliere (inclusa
una ritirata come 11-18, se l'utente la seleziona), launcher
Steam/Lutris/Heroic, cartelle `compatibilitytools.d`; (3) gestisce
solo Steam/Lutris/Heroic, non i nostri ambienti per-app. Chi lo
vuole lo installa da Discover (Flathub già attivo): resta una scelta
da smanettoni, non il percorso di default. Stesso ragionamento per
GE-Proton da AUR di sistema: niente AUR nella ISO.

Architettura scelta — integrazione nativa nel layer esistente
(`tushios-windows` 0.3.0), zero concetti nuovi per l'utente:

- **«Supporto giochi avanzato»**, non «GE-Proton/ProtonUp-Qt»: nella
  finestra Programmi Windows un pulsante «Scarica il supporto giochi
  (circa 600 MB)» e una casella «Usa il supporto giochi avanzato per
  i nuovi giochi» (default attiva). Nessuna lista di versioni, mai.
- **Download pinnato e verificato**: solo GE-Proton11-19 dal repo
  ufficiale GloriousEggroll, dimensione + SHA512 verificati prima
  dell'estrazione, estrazione sicura (niente percorsi fuori dalla
  cartella, archivio con traversal o della 11-18 scartato), in
  `~/.local/share/tushios-windows/proton/GE-Proton11-19`. Non sta
  nell'ISO (571 MiB download, estratto non misurato: non lo abbiamo
  scaricato per verificarlo). Aggiornamento = nuovo pin nel
  pacchetto dopo verifica nostra, mai «ultima versione» automatica:
  è esattamente così che una 11-18 ritirata arriverebbe agli utenti.
  Una 11-18 già presente su disco viene segnalata in `--check`/
  `giochi stato` e **mai usata**.
- **Motore per-app** nel registro (`engine`): `standard` (Wine,
  default programmi) o `gioco` (GE-Proton via `umu-run`, ambiente
  isolato suo con layout Proton `pfx/`). Automatico: gioco
  riconosciuto da nome/ricetta dedicata (`gioco-directx-generico`
  ora `engine: gioco`)/import Direct3D 11-12 → modalità gioco;
  preferenza utente `auto|always|never` in `settings.json` (casella
  GUI = auto/never); `--gioco|--normale` per assistenza/script.
  Reinstallazione riusa il motore; cambiarlo richiede rimozione +
  reinstallazione (layout ambiente diverso, mai mescolato) con
  messaggio umano. Se umu manca o il download fallisce (offline) e
  la modalità era automatica, il gioco si installa lo stesso in
  modalità normale con avviso; esplicita = errore umano.
- **Coerenza grafica**: in modalità gioco DXVK/VKD3D-Proton sono
  quelli inclusi in GE-Proton; il wrapper **non** copia DXVK/VKD3D
  di sistema nel prefix Proton e non applica verbi winetricks/
  auto-guarigione lì dentro (solo variabili d'ambiente da ricetta).
  In modalità standard resta tutto come prima (wined3d, `vkd3d`
  extra, DXVK se un giorno pacchettizzato): il pacchetto DXVK
  nostro pinnato previsto per v1.1 serve ormai solo alla modalità
  standard, priorità da rivalutare.
- **Steam**: se una cartella dati Steam esiste già, la stessa copia
  viene collegata (symlink, mai sovrascrivendo cartelle vere) in
  `compatibilitytools.d/GE-Proton11-19`: selezionabile in
  Proprietà → Compatibilità dopo riavvio di Steam. Non creiamo
  alberi Steam dal nulla e non tocchiamo la configurazione Steam.
- **Primo avvio umu**: `umu-run` scarica anche lo Steam Linux
  Runtime suo (dimensione non misurata da noi) in
  `~/.local/share/umu`: altro download una tantum da dichiarare
  (PRIVACY.md da aggiornare all'integrazione ISO11, insieme al
  download GE-Proton da GitHub: nessun dato utente inviato, solo
  GET del tarball).
- CLI assistenza: `tushios-windows giochi stato|scarica|rimuovi`,
  `--check` riporta stato supporto giochi e versioni ritirate.

Verificato davvero (host, 2026-12-20): disponibilità/pesi/licenze
sopra da db sync + API; metadati release 11-19 (dimensione, SHA512
ufficiale, digest SHA256) senza scaricare i 571 MiB; test
`tests/test_giochi.py` con archivio finto piccolo e umu finto: pin
e 11-18 mai offerta, selezione motore, download verificato +
collegamento Steam, archivio corrotto/traversal/11-18 scartato,
11-18 su disco segnalata, rimozione, installazione+avvio modalità
gioco (`PROTONPATH`/`GAMEID=umu-default`/layout `pfx/`), errore
umano se supporto non scaricato, ripiego in modalità normale.
Suite completa: **44 pass, 1 skip** (GUI, PyQt6 assente sull'host).

**Gate pendente (hardware/KVM, non TCG)**: download vero 571 MiB +
estrazione su disco reale, primo avvio umu con download Steam
Runtime, installer+gioco Windows vero in modalità gioco su GPU
Vulkan reale (prestazioni, controller, Wayland/XWayland), gioco a
32 bit (stack lib32), selezione GE-Proton in Steam vero, screenshot
GUI pulsante/casella, delta ISO reale di `umu-launcher` nella build
ISO11. Finché il gate non passa: «implementato e testato in
logica», non «giochi dimostrati funzionanti».

## Fallback: Windows vero in macchina virtuale (solo opzione documentata)

Per le app rosse impossibili esiste una strada concettualmente
diversa, tipo WinApps/RDP RemoteApp: una macchina virtuale Windows
vera (KVM/QEMU) le cui finestre appaiono integrate nel desktop via
RDP. **Non è implementata e non è l'esperienza base**, per ragioni
precise:

- **Licenza**: serve una licenza Windows dell'utente. TushiOS non
  fornisce Windows né una licenza, e non può farlo.
- **Risorse**: Windows in VM vuole RAM e disco propri (indicativo:
  4+ GB di RAM aggiuntivi e decine di GB di disco): incompatibile
  col target base 4 GB totali. Ha senso solo su PC più dotati.
- **Complessità**: installazione Windows, aggiornamenti, driver
  virtio, rete, condivisione file: è un secondo sistema da
  mantenere, l'opposto della semplicità richiesta per la base.
- **Quando ha senso**: una singola app indispensabile e impossibile
  con Wine (gestionale con driver, Office completo con macro
  pesanti) su hardware adeguato, utente consapevole. In quel caso
  la strada supportata oggi è: virt-manager/GNOME Boxes da Discover
  + licenza propria; un'integrazione seamless stile WinApps è
  materiale da v2/valutazione separata, con il suo gate di test.

Il messaggio all'utente resta: prima l'alternativa nativa o web, poi
Wine col semaforo onesto, e solo per l'indispensabile impossibile la
VM Windows con licenza propria.

## Sicurezza e privacy

- **Wine non è una sandbox.** Un `.exe` gira con i permessi
  dell'utente e vede i suoi file (unità Z: = filesystem Linux).
  Un malware Windows può fare danni veri ai documenti. Da qui
  l'avviso al primo avvio e la regola: solo programmi da siti
  ufficiali. Mai eseguire Wine da root. Questo va detto in welcome
  e nel dialogo di conferma, in italiano semplice.
- Nessuna telemetria aggiunta da noi, nessun invio di dati
  sull'apprendimento locale (resta nel registro sul PC; eventuale
  segnalazione anonima solo opt-in futuro, vedi strato 5). Ricette,
  analisi statica e auto-guarigione possono scaricare componenti
  gratuiti ufficiali (Microsoft ecc.) tramite winetricks: il consenso
  è nell'avviso di fiducia una tantum, e va dichiarato in
  `docs/PRIVACY.md` all'integrazione in ISO, prima di abilitarle per
  gli utenti. Le app Windows stesse fanno rete come farebbero su
  Windows.
- Aggiornamenti: Wine si aggiorna con il sistema (repo Arch
  firmati). Le app Windows si aggiornano da sole come su Windows,
  o reinstallando l'installer sopra (stesso prefix).

Bozza testo welcome (sezione "Hai un programma Windows?", da
integrare nel pacchetto welcome senza rompere l'attuale; oggi la
welcome dice che i `.exe` "qui non si usano" e va aggiornata):

> **Hai un programma Windows?** Fai doppio click sul suo file
> `.exe`: TushiOS prova a farlo funzionare, senza Windows e senza
> emulazione. Molti programmi vanno bene, alcuni no — soprattutto
> giochi con anti-cheat e programmi che richiedono driver Windows.
> Prima cerca l'alternativa in Discover: è gratis, si aggiorna da
> sola ed è pensata per TushiOS. E installa solo programmi scaricati
> dal sito ufficiale: un programma Windows su TushiOS vede i tuoi
> file, proprio come su Windows.

## Testato davvero vs pendente

Testato (2026-12-20, host, senza Wine vero):

- Numeri pacchetti/chiusure dai db Arch locali (metodo sopra).
- Kernel/ntsync: verificato sul pacchetto `linux-lts` 6.18.68-2 in
  cache (modulo `ntsync.ko.zst`, provides `NTSYNC-MODULE`),
  `ntsync-autoload` e `wineserver` di wine 11.23-1 (sezione dedicata).
- Pacchetto canonico `packages/tushios-windows-apps/`:
  `python3 -m unittest discover -s tests` → **33 pass, 1 skip**
  (GUI, PyQt6 assente sull'host) con Wine/wineboot/msiexec/wineserver/
  winetricks finti: installazione .exe/.msi, avviso fiducia una
  tantum, rilevamento scorciatoia/Program Files/AppData/portatile,
  icone menu+desktop con azione Disinstalla, niente voci menu di
  Wine, attesa/chiusura ambiente, reinstallazione stesso ambiente,
  lancio, rimozione (anche con prefix già cancellato a mano), errori
  tradotti senza gergo, registro corrotto recuperato, icona estratta
  e DXVK silenziosi, CLI `install/remove --yes` e `list --json`;
  più strati 2–4: semaforo (verde non testata declassata, rosso con
  alternativa, segnali da nome), matching ricette anche per SHA256,
  seed `recipes.json` valido e tutto `tested=false`, analisi statica
  su PE sintetici (import/.NET/firme installer/fallback), azioni
  ricetta con consenso download e lista verbi chiusa, diagnosi log
  Wine e auto-guarigione con anti-loop e tetto 3 tentativi.
  `py_compile` ok. (Il prototipo logico rimosso aveva 8/8 test propri;
  la copertura equivalente è ora nei test del pacchetto.)
- Sintassi kit VM (`bash -n`), allineato all'interfaccia canonica:
  `install --yes`, slug scoperti da `list --json`, verifica
  `prefixes/<slug>`, menu/desktop/azione Disinstalla, assenza voci
  `applications/wine`, handler MIME via `xdg-mime`, tempi e disco per
  ambiente, `launch`, `remove --yes` e rimozione completa verificata.

**Pendente — test e2e VM NON eseguito**: QEMU occupato dalla
bisezione crash kwin (percorso critico); un secondo QEMU in TCG su
host ~1,5 CPU rallenterebbe entrambi. Kit pronto in
`scripts/windows-apps/vm-test-windows-apps.sh` (scarica 7-Zip e
Notepad++ solo dagli repo ufficiali GitHub ip7z/7zip e
notepad-plus-plus/notepad-plus-plus, registra URL+SHA256+dimensione,
installa via interfaccia canonica `install --yes` — l'installer
Windows vero va completato a mano in VM quando compare — verifica
handler MIME, menu, desktop, azione Disinstalla, avvio,
disinstallazione e rimozione completa; `TEST_MSI=1` aggiunge il giro
.msi di 7-Zip) e checklist screenshot in
`docs/test-evidence/windows-apps/README.md`. Nessuno screenshot
finché il test non gira davvero. In TCG/llvmpipe le
prestazioni non rappresentano hardware reale: app leggere sono il
test giusto, niente giochi 3D.

Da misurare nel test VM: tempo prima preparazione prefix, disco per
prefix vuoto/con app, RAM con app aperta, icona vera nel menu,
`.msi`, sopravvivenza al riavvio, disinstallazione completa.

## Piano di integrazione (eseguito in ISO10, 2026-12-20)

Passi 1–5 eseguiti in ISO10; passo 6 (gate e2e VM) **pendente**
per limite live TCG noto — da chiudere su installato/KVM/hardware.
Passi originali, conservati come checklist:

1. **Pacchetto locale**: `scripts/repo.sh` costruisce già ogni
   `packages/*/` con PKGBUILD, quindi `tushios-windows-apps` entra nel
   repo `[tushios]` senza modifiche allo script. Verificare che il
   `.pkg.tar.zst` risultante contenga `/usr/bin/tushios-windows`,
   `/usr/share/applications/tushios-windows.desktop` (voce menu
   «Programmi Windows»), `tushios-windows-handler.desktop` e
   `/usr/share/tushios-windows-apps/recipes.json`.
   `python-pyqt6` è già esplicito in `iso/packages.x86_64` (riga per
   tushios-welcome): nessuna dipendenza nuova da aggiungere per la GUI.
2. **`iso/packages.x86_64`**: aggiungere, con commento che cita i
   numeri di questo doc (set raccomandato, delta ISO stimato
   ~200 MiB, ISO risultante ~3,0 GB):
   ```
   wine
   wine-mono
   wine-gecko
   winetricks
   vkd3d
   icoutils
   tushios-windows-apps
   ```
   Prefetch host-side dei nuovi pacchetti prima della build, come per
   gli altri. Multilib già attivo, nessuna modifica a `pacman.conf`.
   Le `optdepends` del PKGBUILD (wine/icoutils/vkd3d/wine-mono/
   wine-gecko) risultano così soddisfatte di serie.
3. **Handler doppio click** (sostituzione di `tushios-exe-info`):
   - rimuovere `iso/airootfs/usr/local/bin/tushios-exe-info` e
     `iso/airootfs/usr/share/applications/tushios-exe-info.desktop`;
   - rimuovere la riga `["/usr/local/bin/tushios-exe-info"]` da
     `iso/profiledef.sh`;
   - in `iso/airootfs/etc/skel/.config/mimeapps.list` sostituire le
     tre righe `=tushios-exe-info.desktop` e aggiungere la quarta:
     ```
     application/x-msdownload=tushios-windows-handler.desktop
     application/x-msi=tushios-windows-handler.desktop
     application/vnd.microsoft.portable-executable=tushios-windows-handler.desktop
     application/x-ms-dos-executable=tushios-windows-handler.desktop
     ```
   - aggiornare il commento di `kdialog` in `iso/packages.x86_64`
     (oggi giustificato dall'handler exe-info: verificare se serve
     ancora ad altro, altrimenti è rimovibile — decisione separata,
     non blocca Wine);
   - nota utenti già installati: lo skel non aggiorna
     `~/.config/mimeapps.list` esistenti; se Wine arriva via
     aggiornamento a sistemi già installati, serve una migrazione
     (tushios-updater) che riscriva quelle 4 righe, altrimenti il
     doppio click continua a puntare al vecchio handler rimosso.
4. **Welcome**: in `packages/tushios-welcome/tushios-welcome.py`
   sostituire la scheda «Programmi .exe — qui non si usano…» con la
   sezione "Hai un programma Windows?" (bozza sopra, incluso l'avviso
   che il programma vede i file dell'utente) e aggiornare
   `packages/tushios-welcome/tests/test_welcome.py` di conseguenza.
5. **Documenti**: `docs/PRIVACY.md` riga su ricette/analisi/
   auto-guarigione e download componenti ufficiali (consenso
   nell'avviso fiducia; apprendimento solo locale, nessuna
   telemetria); `docs/DEFAULT-APPS.md` e FAQ aggiornate (handler
   .exe/.msi = Programmi Windows, semaforo spiegato in parole
   semplici).
6. **Gate test e2e VM** (tutti verdi, altrimenti Wine non entra e
   resta `tushios-exe-info`):
   - build ISO con il set sopra; delta peso ISO reale misurato vs
     stima ~200 MiB e totale dentro il target 2,5–3,5 GB;
   - VM dal sistema **installato** (non live), rete attiva, copia in
     VM di `scripts/windows-apps/vm-test-windows-apps.sh` ed
     esecuzione con `TEST_MSI=1`: scarica 7-Zip (.exe e .msi) e
     Notepad++ solo dai repo ufficiali GitHub, registra
     URL+SHA256+dimensione, verifica handler MIME 4/4, installa
     (installer Windows completato a mano), voce menu Start con
     icona vera + azione Disinstalla, icona desktop, nessuna voce in
     `applications/wine`, avvio, disinstallazione e rimozione
     completa (ambiente, icone, registro);
   - checklist GUI manuale con screenshot a ogni passaggio
     (`docs/test-evidence/windows-apps/README.md`): doppio click in
     Dolphin → avviso fiducia + preparazione IT, installer vero,
     menu Start, app avviata dalla voce di menu, disinstallazione
     GUI (lista Programmi Windows e azione Disinstalla), rimozione,
     .msi, riavvio VM con app ancora funzionante;
   - misure registrate nel report: tempo prima preparazione, disco
     per ambiente vuoto/con app, RAM con app aperta (anche con
     profilo 4 GB), delta ISO;
   - autotest esistenti verdi, nessuna regressione boot/desktop.
   Solo allora Wine è "in TushiOS" e si aggiorna la sezione
   "Testato davvero" con esiti, date e screenshot.
7. **Valvola peso**: se l'ISO sfora il target, la prima cosa da
   togliere è `wine-gecko` (−82,0 MiB download, −207,2 MiB
   installati; delta ISO stimato da ~200 a ~120 MiB): il wrapper
   rileva l'assenza e disattiva `mshtml` in silenzio, si perdono
   solo le app che renderizzano HTML interno. Seconda valvola:
   `icoutils` e la sua catena perl (~20 pacchetti, pochi MiB; icone
   generiche finché non arriva il parser PE/ICO in Python).
   `wine-mono` non si toglie: senza, le app .NET — categoria chiave
   per gli ex-Windows — mostrano richieste tecniche o non partono.
8. v1.1: pacchetto DXVK (e VKD3D-Proton) nostro pinnato e firmato,
   ricette di riparazione automatiche, eventuali prefix leggeri.
