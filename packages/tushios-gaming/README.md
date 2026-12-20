# tushios-gaming — TushiOS Gaming (opt-in)

Finestra «TushiOS Gaming» (+ CLI `tushios-gaming`) per giocare su
TushiOS **solo se lo vuoi tu**: niente Steam/Heroic/Lutris/GameMode
preinstallati, niente processi chiusi a sorpresa, niente terminale.

## Cosa fa

- **Scheda grafica**: produttore, modello e driver rilevati
  (`lspci -nnk`, fallback `/sys/class/drm`), più stato Vulkan dai
  file ICD installati: vero sulla GPU, solo software (lavapipe,
  tipico in VM) o assente. NVIDIA senza Vulkan completo → rimando
  alla scheda «Driver NVIDIA» del Benvenuto (qui non si installano
  driver). Portatili ibridi: nota su quale scheda usa il gioco.
- **Installazione 1-click opt-in** di Steam, Heroic, Lutris e della
  modalità Gaming (GameMode), con verifica reale prima di proporla:
  `pacman -Si` (repo Arch) o `flatpak remote-info` su Flathub.
  Se il repo non lo offre, il pulsante resta spento e il motivo è
  spiegato in italiano. Conferma con fonte, versione, download e
  spazio stimati (dipendenze mancanti incluse, calcolate in sola
  lettura) e spazio libero; disco insufficiente = blocco prima di
  partire. Errori tradotti in italiano umano con azione suggerita.
- **Modalità Gaming**: se GameMode c'è, le app si avviano con
  `gamemoderun` (spunta disattivabile); se non c'è, avvio normale
  con avviso. `tushios-gaming run -- <comando>` fa lo stesso per
  qualunque gioco. **Mai kill**: nessun processo viene chiuso.
- **GE-Proton (S1)**: solo stato in lettura, dalla CLI canonica
  `tushios-windows giochi stato` (fallback: file noti). Scaricarlo
  e gestirlo resta compito di «Programmi Windows»: pulsante per
  aprirla, nessuna duplicazione del download pinnato.

## Da dove arriva cosa (verificato 2026-12-20)

Sui db sync locali (`.build-env/archroot/var/lib/pacman/sync`) e
`docs/WINDOWS-APPS.md`; a runtime si rilegge dai repo veri:

| App | Fonte | Snapshot verificato | Download / installato (solo pacchetto) |
|---|---|---|---|
| Steam | Arch **multilib** (attivo in `iso/pacman.conf`) | 1.0.0.87-3 | 19,4 MiB / 19,5 MiB (+ stack lib32, in gran parte già in ISO via umu-launcher; componenti Steam al primo avvio esclusi) |
| Lutris | Arch **extra** | 0.5.23-2 | 2,5 MiB / 14,2 MiB (chiusura sopra ISO stimata in docs/WINDOWS-APPS.md: +19,5 MiB download / +102 MiB installati) |
| Heroic | **non nei repo Arch** → Flatpak/Flathub `com.heroicgameslauncher.hgl` (remoto di sistema già configurato al primo avvio) | — (verifica live con `remote-info`) | mostrati dalla verifica Flathub prima della conferma (+ runtime condivisi se mancano) |
| GameMode | Arch **extra** + `lib32-gamemode` multilib | 1.8.2-3 / 1.8.2-1 | ~89 KiB / ~315 KiB totali |

## Sicurezza delle installazioni

- GUI/CLI girano come utente normale. Solo
  `/usr/lib/tushios-gaming/tushios-gaming-helper` diventa root via
  pkexec (policy `org.tushios.gaming`, `auth_admin_keep`) e sa fare
  una cosa: `pacman -Syu --needed --noconfirm -- <allowlist>`
  (steam / lutris / gamemode+lib32-gamemode). Niente shell, niente
  nomi pacchetto dall'utente, niente AUR.
- `-Syu` completo sempre: **mai aggiornamenti parziali**. La
  conferma lo dice prima («aggiorna anche tutto il sistema»);
  lo snapshot pre-transazione lo crea snap-pac, già in ISO.
- Heroic: `flatpak install --system -y flathub …`, autorizzazione
  gestita da flatpak/polkit come in Discover.
- Override di test dell'helper onorati solo fuori da pkexec
  (`PKEXEC_UID` presente = percorso vero, ambiente ignorato).

## Comandi (assistenza/script; l'utente usa la finestra)

```
tushios-gaming                      # finestra (o stato, senza display)
tushios-gaming stato [--json]
tushios-gaming installa steam|heroic|lutris|gamemode [--yes] [--dry-run]
tushios-gaming avvia steam|heroic|lutris [--senza-gamemode] [--dry-run]
tushios-gaming run [--dry-run] -- <comando> [argomenti]
tushios-gaming --check | --version
```

`--dry-run` mostra conferma e comando esatto senza eseguire niente.
Import Qt pigro: `stato`/`--check`/`--dry-run` funzionano senza
PyQt6 e senza display.

## Test e gate

`python3 -m unittest discover -s packages/tushios-gaming/tests -v`
— logica e helper con mock (GPU ibrida, Vulkan hardware/software,
stime con dipendenze, Flathub assente, dry-run, conferma negata,
disco pieno, errori italiani, allowlist helper, nessun kill).
Gate hardware residuo in `docs/GAMING.md`: installazione vera e
gioco vero su GPU Vulkan.
