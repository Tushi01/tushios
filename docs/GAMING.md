# TushiOS Gaming (I5, opt-in)

Stato: **implementato in repo** (`packages/tushios-gaming/` +
`packages/tushios-hardware/` condiviso col Benvenuto, finestra
standalone + CLI + desktop file), test unit/mock su host verdi.
**In ISO11** (1457d7c: pacchetto in ISO + scheda welcome «Giochi:
Steam e altro» su installato + desktop file menu Start).
**ISO13 G5** (audit D D2/D3/D4): modalità Gaming persistente on/off,
bundle unico, MangoHud/gamescope opt-in, Vulkan giudicato dai device
enumerati, messaggi 920MX coerenti con welcome. **Gate hardware
aperto** (sotto): niente di questo è dimostrato su GPU vera.

Idea I5 (roadmap 2026-12-20): Steam/Proton/Heroic/Lutris, rilevamento
GPU, modalità Gaming. S1 GE-Proton era già fatto in
`tushios-windows-apps`: qui se ne legge solo lo stato, senza
duplicare download/gestione.

## Principi

- **Opt-in vero**: Steam, Heroic, Lutris, GameMode, MangoHud e
  gamescope **non sono preinstallati** (peso ISO, licenze, account) e
  non sono dipendenze del pacchetto: li installa solo un clic
  esplicito, dopo conferma con fonte, versione, dimensione stimata e
  spazio libero. Il **bundle unico** («Tutto il necessario») li mette
  tutti in **una sola transazione pacman** (+ Heroic Flatpak subito
  dopo, dichiarato in conferma; se Flathub non è pronto il resto si
  installa e Heroic si aggiunge dopo).
- **Verifica prima di proporre**: disponibilità riletta a runtime
  dai repo configurati (`pacman -Si`, `flatpak remote-info` su
  Flathub). Se non c'è, pulsante spento e motivo in italiano umano:
  niente installazioni alla cieca, niente AUR.
- **Mai aggiornamenti parziali**: l'helper pkexec esegue
  `pacman -Syu --needed` completo (allowlist chiusa, niente shell);
  la conferma avvisa che si aggiorna anche il sistema e snap-pac
  (già in ISO) crea la copia di sicurezza pre-transazione.
- **Mai kill a sorpresa**: la modalità Gaming ha **stato persistente
  on/off** (`~/.config/tushios/gaming.json`, 600). Accesa applica
  subito profilo energetico «prestazioni» se power-profiles-daemon
  lo offre (profilo precedente salvato e ripristinato allo
  spegnimento, senza calpestare un cambio manuale) e «Non disturbare»
  (inibizione notifiche tenuta da un detentore che si chiude da solo
  allo spegnimento), più GameMode **per-gioco**. Il launcher
  Steam/Heroic/Lutris **non viene mai avvolto** in `gamemoderun`
  (resterebbe «da gioco» in tray): in Steam l'opzione di avvio del
  singolo gioco è `gamemoderun %command%` (con FPS:
  `mangohud gamemoderun %command%`), in Lutris il prefisso/opzione
  del gioco, per Heroic Flatpak il limite sandbox è dichiarato.
  Nessun processo viene chiuso per «liberare risorse».
- **Errori in italiano umano** con azione suggerita (password
  annullata, altro aggiornamento in corso, connessione caduta,
  repo/multilib, disco pieno, Flathub non pronto). Dettaglio tecnico
  nel registro della finestra / output CLI.

## Disponibilità reale (verificata 2026-12-20)

Fonti: db sync locali `.build-env/archroot/var/lib/pacman/sync`
(core/extra/multilib), `iso/pacman.conf`, `iso/packages.x86_64`,
`docs/WINDOWS-APPS.md`. Versioni/dimensioni = snapshot, da
riverificare alla build; a runtime l'app rilegge i valori veri.

| App | Fonte reale | Snapshot | Peso pacchetto (download / installato) |
|---|---|---|---|
| Steam | Arch **multilib** (attivo in build e installato) | 1.0.0.87-3 | 19,4 MiB / 19,5 MiB; dipendenze lib32 in gran parte già in ISO via `umu-launcher`; componenti Steam scaricati al primo avvio esclusi |
| Lutris | Arch **extra** (già censita in WINDOWS-APPS.md) | 0.5.23-2 | 2,5 MiB / 14,2 MiB; chiusura sopra ISO stimata lì: +19,5 MiB / +102 MiB |
| Heroic Games Launcher | **assente da core/extra/multilib** → Flatpak/Flathub `com.heroicgameslauncher.hgl`; `flatpak`+Discover in ISO, remoto Flathub di sistema aggiunto al primo avvio (`tushios-firstboot`) | verifica live obbligatoria (`remote-info`) prima della conferma | da Flathub al momento della conferma (+ runtime condivisi se mancano) |
| GameMode | Arch **extra** `gamemode` + multilib `lib32-gamemode` | 1.8.2-3 / 1.8.2-1 | ~89 KiB / ~315 KiB totali |
| MangoHud | Arch **extra** `mangohud` + multilib `lib32-mangohud` | 0.8.4-1 | 2,0+1,6 MiB / 10,1+6,7 MiB (+ matplotlib/numpy: chiusura reale in conferma); overlay **spento di serie**, spunta «Mostra gli FPS» |
| gamescope | Arch **extra** | 3.17.2-1 | 1,3 MiB / 4,7 MiB; mai imposto, opzione per-gioco `gamescope -f -- %command%` |
| Bundle | una transazione pacman (steam+lutris+gamemode+lib32+mangohud+lib32+gamescope) + Heroic Flathub | — | totale stimato in conferma unica |
| GE-Proton | S1 in `tushios-windows-apps` (pinnato 11-19, on-demand ~600 MB) | già implementato | qui solo stato in lettura |

Il pacchetto `tushios-gaming` stesso: Python stdlib + PyQt6 (già in
ISO) + `tushios-hardware`, nessun download, peso trascurabile
(decine di KiB). Non tira dentro nessuno degli opt-in sopra.

## Rilevamento GPU / Vulkan

- `lspci -nnk` (pciutils in ISO): classi VGA/3D/Display, vendor da
  ID PCI (NVIDIA/AMD/Intel/virtuali), modello pulito, driver in uso;
  fallback `/sys/class/drm` senza pciutils.
- Vulkan **dai device enumerati** (`vulkaninfo --summary`,
  `vulkan-tools` in ISO), non dai file ICD: un ICD installato senza
  device (es. `nvidia-utils` senza modulo kernel) non è «pronto».
  ICD 64+32 bit `vulkan-intel/radeon/nouveau/swrast` +
  `lib32-vulkan-*` espliciti in ISO (ISO13 G3, audit D1: prima il
  provider lib32 implicito era `lib32-nvidia-utils` scelto da
  pacman, con `nvidia-utils` in ISO e giochi 32-bit su Intel/AMD
  senza ICD; guardia `scripts/check-pkglist.sh`); ICD NVIDIA solo se
  il driver opt-in è installato. Esiti: **hardware** (device GPU
  enumerato, nome mostrato), **solo software** lavapipe, **assente**
  (zero device), **non-verificato** (vulkaninfo assente, dichiarato).
- Rilevamento **condiviso** col Benvenuto (`tushios-hardware`, una
  sola verità): generazione NVIDIA unica, abbinamento device
  per-scheda. Su ibrido Intel+NVIDIA l'avviso dGPU scatta anche con
  iGPU a posto; **920MX e altre pre-Turing mai indirizzate a
  nvidia-open** (non le supporta): resta nouveau/NVK, legacy AUR
  dichiarato non supportato. Turing+ senza device Vulkan → rimando
  alla scheda driver del Benvenuto. Nessuna installazione driver da
  qui (scelta già presa in FAQ).
- Profilo Gaming di sistema: `tushios-profile set gaming`
  (power-profiles-daemon=performance, blur/animazioni ridotti,
  reversibile con `restore`); la modalità Gaming qui sopra è lo
  stato utente persistente (ppd + Non disturbare + GameMode
  per-gioco), non un secondo profilo di sistema.

## Flusso utente

1. Menu Start → **TushiOS Gaming**: scheda grafica e Vulkan in
   parole semplici, stato modalità Gaming persistente, stato
   GE-Proton, schede con stato (bundle, Steam, Heroic, Lutris,
   GameMode, MangoHud, gamescope).
2. **Installa…** → conferma (fonte, versione, download/spazio
   stimati con dipendenze mancanti, spazio libero, avviso
   aggiornamento sistema + password per i pacchetti Arch; account
   richiesto per Steam/Heroic) → progresso nel registro → «Fatto».
3. **Modalità Gaming on/off** (spunta persistente, o
   `tushios-gaming modalita on|off|stato`): profilo prestazioni +
   «Non disturbare» subito, GameMode per-gioco. **Avvia** apre il
   launcher senza avvolgerlo e ricorda l'opzione Steam
   `gamemoderun %command%`; `tushios-gaming run -- <gioco>` avvia un
   singolo gioco secondo la modalità (con `--fps`/`--senza-gamemode`
   per il singolo avvio).

Limite onesto, detto anche in finestra/CLI: anti-cheat kernel o che
rifiuta Linux = gioco impossibile su TushiOS come su ogni Linux;
per quei titoli serve Windows in dual boot (vedi FAQ).

## Test eseguiti (host, mock)

`python3 -m unittest discover -s packages/tushios-gaming/tests -v`
e `.../tushios-hardware/tests -v`: parsing GPU ibrida e fallback
sysfs, Vulkan dai device (ICD senza device = assente, solo CPU =
software, senza vulkaninfo = non-verificato), 920MX mai driver
opzionale e Turing senza device avvisato anche con iGPU ok, stima
chiusura dipendenze, pacchetto assente non proposto, Heroic solo da
Flathub, bundle una transazione + Heroic (e Heroic non pronto non
blocca), comandi esatti allowlist, dry-run, conferma negata, disco
insufficiente, errori italiani, helper (allowlist bundle/mangohud/
gamescope, `-Syu`, uso errato, non-root, override guardati),
modalità persistente (ppd prestazioni/ripristino/senza calpestare
scelta manuale, DND spawn, dichiarazioni senza ppd/GameMode),
launcher mai avvolto, wrap solo sul gioco, stato GE-Proton,
packaging (niente preinstallati, policy auth_admin_keep, nessun
kill/shell).

## Gate hardware residuo (non dimostrato)

Su PC/VM KVM con GPU Vulkan vera (non lavapipe/TCG):

1. `tushios-gaming` in ISO11 (aggiunta a `iso/packages.x86_64` +
   repo) e finestra aperta dal menu, screenshot.
2. Installazione 1-click vera di Steam (multilib), Lutris, GameMode
   via pkexec e di Heroic via Flathub, con dimensioni reali a
   confronto con le stime mostrate.
3. Gioco vero avviato da Steam/Proton e da Heroic/Lutris, con e
   senza GameMode (stato `gamemoded -s` attivo **solo durante il
   gioco**, inattivo a gioco chiuso con Steam aperto in tray);
   modalità on/off vera (profilo ppd cambia e si ripristina,
   «Non disturbare» inibisce e rilascia, stato sopravvive a
   chiusura finestra/riavvio sessione); bundle in una transazione;
   MangoHud on/off in gioco; gamescope per-gioco.
4. GE-Proton S1 selezionabile in Steam dopo installazione da
   «Programmi Windows» (gate S1 già aperto, si chiude insieme).
5. NVIDIA reale: rilevamento + rimando driver, poi Vulkan hardware
   dopo installazione driver opzionale.
