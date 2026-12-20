# TushiOS Gaming (I5, opt-in)

Stato: **implementato in repo** (`packages/tushios-gaming/`, finestra
standalone + CLI + desktop file), test unit/mock su host verdi.
**In ISO11** (1457d7c: pacchetto in ISO + scheda welcome «Giochi:
Steam e altro» su installato + desktop file menu Start) e **gate
hardware aperto** (sotto).

Idea I5 (roadmap 2026-12-20): Steam/Proton/Heroic/Lutris, rilevamento
GPU, modalità Gaming. S1 GE-Proton era già fatto in
`tushios-windows-apps`: qui se ne legge solo lo stato, senza
duplicare download/gestione.

## Principi

- **Opt-in vero**: Steam, Heroic, Lutris e GameMode **non sono
  preinstallati** (peso ISO, licenze, account) e non sono dipendenze
  del pacchetto: li installa solo un clic esplicito, dopo conferma
  con fonte, versione, dimensione stimata e spazio libero.
- **Verifica prima di proporre**: disponibilità riletta a runtime
  dai repo configurati (`pacman -Si`, `flatpak remote-info` su
  Flathub). Se non c'è, pulsante spento e motivo in italiano umano:
  niente installazioni alla cieca, niente AUR.
- **Mai aggiornamenti parziali**: l'helper pkexec esegue
  `pacman -Syu --needed` completo (allowlist chiusa, niente shell);
  la conferma avvisa che si aggiorna anche il sistema e snap-pac
  (già in ISO) crea la copia di sicurezza pre-transazione.
- **Mai kill a sorpresa**: la modalità Gaming è GameMode
  (`gamemoderun` per-gioco, spunta disattivabile). Nessun processo
  viene chiuso per «liberare risorse».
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
| GE-Proton | S1 in `tushios-windows-apps` (pinnato 11-19, on-demand ~600 MB) | già implementato | qui solo stato in lettura |

Il pacchetto `tushios-gaming` stesso: Python stdlib + PyQt6 (già in
ISO), nessun download, peso trascurabile (decine di KiB). Non tira
dentro nessuno dei quattro sopra.

## Rilevamento GPU / Vulkan

- `lspci -nnk` (pciutils in ISO): classi VGA/3D/Display, vendor da
  ID PCI (NVIDIA/AMD/Intel/virtuali), modello pulito, driver in uso;
  fallback `/sys/class/drm` senza pciutils.
- Vulkan dai file ICD (`/usr/share/vulkan/icd.d`): `vulkan-intel`,
  `vulkan-radeon`, `vulkan-swrast` in ISO; ICD NVIDIA solo se il
  driver è installato. Esiti distinti: **hardware** (pronto),
  **solo software** lavapipe (VM: giochi pesanti lenti/impossibili),
  **assente**. `vulkaninfo` usato solo se presente (vulkan-tools
  non è in ISO: non diventa dipendenza per questo).
- NVIDIA senza Vulkan completo → rimando alla scheda driver del
  Benvenuto; ibridi iGPU+dGPU → nota sulla scheda usata dal gioco.
  Nessuna installazione driver da qui (scelta già presa in FAQ).

## Flusso utente

1. Menu Start → **TushiOS Gaming**: scheda grafica e Vulkan in
   parole semplici, stato GE-Proton, quattro schede con stato.
2. **Installa…** → conferma (fonte, versione, download/spazio
   stimati con dipendenze mancanti, spazio libero, avviso
   aggiornamento sistema + password per i pacchetti Arch; account
   richiesto per Steam/Heroic) → progresso nel registro → «Fatto».
3. **Avvia** (con modalità Gaming se presente e spunta attiva), o
   dal menu Start come ogni app. `tushios-gaming run -- <gioco>`
   per avviare qualunque comando con GameMode.

Limite onesto, detto anche in finestra/CLI: anti-cheat kernel o che
rifiuta Linux = gioco impossibile su TushiOS come su ogni Linux;
per quei titoli serve Windows in dual boot (vedi FAQ).

## Test eseguiti (host, mock)

`python3 -m unittest discover -s packages/tushios-gaming/tests -v`:
parsing GPU ibrida Intel+NVIDIA e fallback sysfs, Vulkan
hardware/software/assente, avviso driver NVIDIA, stima chiusura
dipendenze (già installate escluse, virtuali saltate), pacchetto
assente dai repo non proposto, Heroic solo da Flathub (mai pacman)
e Flathub non pronto, comandi esatti allowlist, dry-run senza
esecuzione, conferma negata, disco insufficiente, errori italiani,
helper (allowlist, `-Syu`, uso errato, non-root, override test
ignorati sotto pkexec), wrap GameMode con/senza, stato GE-Proton da
CLI canonica e fallback sola lettura, packaging (niente
preinstallati nelle dipendenze, policy auth_admin_keep, nessun
kill/shell nel codice).

## Gate hardware residuo (non dimostrato)

Su PC/VM KVM con GPU Vulkan vera (non lavapipe/TCG):

1. `tushios-gaming` in ISO11 (aggiunta a `iso/packages.x86_64` +
   repo) e finestra aperta dal menu, screenshot.
2. Installazione 1-click vera di Steam (multilib), Lutris, GameMode
   via pkexec e di Heroic via Flathub, con dimensioni reali a
   confronto con le stime mostrate.
3. Gioco vero avviato da Steam/Proton e da Heroic/Lutris, con e
   senza GameMode (stato `gamemoded -s` attivo durante il gioco).
4. GE-Proton S1 selezionabile in Steam dopo installazione da
   «Programmi Windows» (gate S1 già aperto, si chiude insieme).
5. NVIDIA reale: rilevamento + rimando driver, poi Vulkan hardware
   dopo installazione driver opzionale.
