# Screenshot welcome app — verifica visiva eseguita (D3b, 2026-12-19)

Screenshot **reali** della welcome 0.2.0, renderizzati con PyQt6 in
modalità offscreen (`QT_QPA_PLATFORM=offscreen`, `grab()`) dopo
l'autorizzazione esplicita di Mannadi a eseguire/testare il codice del
repo. Ogni PNG è stato guardato e i difetti trovati sono stati corretti
nel codice e ri-renderizzati (dettagli in `docs/POLISH-WELCOME.md`).

## File

| File | Cosa mostra |
|---|---|
| `after-live-1280x720.png` | Sessione live, finestra 900×660 centrata su schermo 1280×720 |
| `after-installed-1280x720.png` | Sistema installato, 1280×720 (checkbox "Non mostrare più") |
| `after-live-1920x1080.png` | Sessione live, 1920×1080 |
| `after-installed-1920x1080.png` | Sistema installato, 1920×1080 |
| `after-primi-passi.png` | Dialog "Primi passi in TushiOS" (640×530, nessuno scroll) |
| `after-driver-nvidia.png` | Dialog Driver NVIDIA (nessuna scheda rilevata sull'host) |
| `after-aggiorna-in-live.png` | Dialog "Aggiornamenti dopo l'installazione" da live |
| `after-live-min-720x560.png` | Live a finestra minima 720×560 (scrollbar visibile, testi integri) |
| `after-installed-max.png` | Installato a dimensione massima 1024×760 (tetto anti-vuoto) |

Gli screenshot "prima" (0.1.0) **non sono riproducibili**: il repo non
ha ancora commit git e la 0.1.0 non esiste più su disco.

## Come sono stati generati (riproducibilità)

- Host Ubuntu, venv in `/tmp` con PyQt6 da pip (+ pacchetti di sistema
  `libegl1`, `fonts-inter` per avere il font Inter come sulla ISO).
- Harness usa-e-getta in `/tmp` (non nel repo): importa
  `packages/tushios-welcome/tushios-welcome.py`, forza live/installato
  con monkeypatch di `is_live`, punta `ICON_PATHS` al logo in
  `packages/tushios-branding/assets/tushios.png` (simula il branding
  installato; senza, si vede il fallback monogramma "T", verificato
  pulito), intercetta `QApplication.exec`/`QDialog.exec` per fare
  `grab()` e uscire. Le finestre sono composte centrate su una tela
  1280×720 / 1920×1080 con sfondo navy (non è il desktop Plasma vero).
- Kernel/RAM nel piè di pagina sono quelli dell'host di test, non
  della ISO.

## Esiti dell'ispezione visiva

- Nessun glifo tofu: ↓ ↻ + ◆ ? › → · « » e accenti resi da Inter
  (verifica copertura con `QRawFont.supportsCharacter` + occhio).
  Il vecchio ◈ mancava in Inter/Noto e arrivava minuscolo da un font
  di ripiego: sostituito con ◆.
- Nessun testo tagliato, nessun overflow; a 900×660 niente scroll in
  entrambe le modalità (`scrollMax=0`); a 720×560 lo scroll c'è, la
  scrollbar è visibile e il banner suggerimento è sotto la piega.
- Gradiente header, logo, badge "SESSIONE LIVE", chip e anello di
  focus da tastiera (viola) corretti.
- Difetti trovati e corretti in D3b: dialog Primi passi con sfondo
  grigio e banda vuota (ora righe separate, sfondo trasparente,
  nessuno scroll), banda vuota sopra il suggerimento in modalità
  installata (schede che si allungano, testi centrati), finestra
  massimizzata mezza vuota (tetto 1024×760).

## Contrasto header/badge/scheda primaria — prima/dopo (J7, 2026-12-19)

Fix accessibilità da `docs/I18N-A11Y.md` §2.2 (welcome pkgrel 3):
gradiente header scurito (teal `#0E7490` → blu `#1D4ED8` → viola
`#6D28D9`, titolo/sottotitolo chiari 5.1–6.8:1 invece di 1.7:1 sul
ciano), badge «SESSIONE LIVE» e chip scheda su velo navy scuro invece
che bianco, testo scheda primaria bianco pieno (5.2:1 sul blu, 5.7:1
sul viola; prima `#E0EAFF` a 4.3:1). Tutti i testi interessati ≥4.5:1.

| File | Cosa mostra |
|---|---|
| `a11y-contrast-before-live.png` | Prima del fix: sessione live 900×660, titolo sul ciano chiaro |
| `a11y-contrast-after-live.png` | Dopo il fix: stessa finestra, gradiente scurito e badge scuro |

Generati offscreen come sopra (PyQt6, `grab()`, live forzata con
monkeypatch); sull'host di test manca Inter, quindi il font è il
fallback Noto/DejaVu — identico in entrambe, il confronto resta valido.
