# TushiOS — Roadmap ISO13 (FASE 2)

> Base: `docs/AUDIT-ISO13.md` + report A–F in `docs/audit-iso13-parts/`.
> Sequenza Tushi: ISO13 parte **sopra ISO12 chiusa e verificata**
> (greeter Wayland, compatibilità ASUS X541U = regressione obbligatoria).
> Carta bianca Tushi 23:27: implementare per gruppi coerenti secondo
> priorità, validazione dopo ogni gruppo, documentazione, build ISO13,
> GitHub push milestone. Niente upload Drive senza nuovo ordine.
> Priorità assoluta: qualità, stabilità, affidabilità; identità visiva
> (punto 13) priorità esplicita. Ogni proposta: problema / miglioramento /
> file / rischio / impatto prestazioni-stabilità / test. Dettagli nei
> report A–F citati per ID.

## P0 — Critica (blocca qualità/release)

| ID | Proposta | Problema → miglioramento | File | Rischio / impatti | Test |
|---|---|---|---|---|---|
| C-P0 | Fallback grafico garantito | TTY fallback non commuta VT, niente voce console soccorso, installato senza fallback grafici, watchdog confonde greeter/sessione → chvt+stop sddm, voce `multi-user.target` live+installato, `/etc/grub.d/41_tushios_fallback`, watchdog distingue greeter/sessione + escalation Wayland↔X11 | iso airootfs, grub.d, watchdog (C) | Medio / stabilità + | Simulazione sessione morta, VM matrice, gate X541U |
| D1 | ICD Vulkan espliciti | nvidia-utils implicito ~455MiB, ICD lib32 Intel/AMD assenti → dichiarare provider lib32+64, controllo pkglist in build | iso/packages.x86_64, scripts build (D) | Basso / ISO −peso, gaming + | pkglist assert, vulkaninfo VM, dimensione ISO |
| E-I | Identità visiva completa (punto 13) | Brand non ovunque: GRUB installato stock, lockscreen/ksplash stock, niente tema globale chiaro/scuro, icone generiche, Gaming stock, Calamares placeholder, palette a mano → design system sorgente unica + UI condivisa, icone famiglia squircle, tema TushiOS Light/Dark, GRUB/lockscreen/ksplash/SDDM brandizzati, Calamares senza placeholder, app uniformi | packages/tushios-branding, welcome/gaming/recovery/emergency/updater UI, calamares-config, skel (E I1–I9) | Medio / stabilità neutro, identità ++ | Screenshot ogni superficie live+installato, checklist PASS/FAIL, zero stock/placeholder P0 |
| F-P0 | Validazione release onesta | Test senza NOT TESTED, autotest versione hardcodata, report release incompleto, nome ISO ambiguo → matrice eseguibile, runner unico unit+autotest, report generato (versione/commit/SHA/byte/pkg/PASS-FAIL-NOT TESTED/hardware), identità build univoca | scripts/, docs TEST-PLAN/RELEASE (F) | Basso | Dry-run report su ISO12/13 |
| A-C1 | Misure reali performance | Solo stime/TCG → protocollo misura boot/RAM/batteria KVM+HW, taratura su numeri | docs PERF, scripts (A) | Basso | Report misure; gate HW dichiarato |

## P1 — Alta

| ID | Proposta | Sintesi | Fonte |
|---|---|---|---|
| B-P0 | Benvenuto → Control Center hub | Evolvere hub esistente: Sistema/Prestazioni/Gaming/Manutenzione/Aspetto/Sicurezza/Recovery come stato+lancio riusando strumenti; niente nuova app | B |
| B-P0 | Smart Update cronologia/report | Report+cronologia JSON persistente, manutenzione sola lettura (orfani/cache/mirror/servizi falliti), driver guidati via helper invece di `sudo pacman` incollato | B |
| A5 | Profili prestazionali | ppd abilitato+applet UI; Balanced/Performance/Battery (blur/animazioni ridotti)/Gaming (ppd performance+DND), reversibili | A |
| A-KDE | KDE completo | Tema scuro/automatico, default notifiche, lockscreen brandizzata, KDE Connect opt-in, diagnostica alpha solo live/opt-in, TRIM unico | A |
| D-G | Gaming stato on/off | Modalità Gaming persistente, MangoHud/gamescope opt-in, bundle unico, rilevamento GPU unico condiviso, Vulkan da device reale | D |
| E-S | Sicurezza release | Bootlog privacy dichiarata/limitata, docs sicurezza/backup veri, percorso firma repo/Secure Boot documentato e provato dove possibile | E |
| F-P1 | Igiene pacchetti | Report pesi reale, emergency solo-live rimosso da installato, tushios-common UI/sonda, CI unit test | F |

## P2 — Media

- Welcome completa: tema, profilo, stato persistente, periferiche, voce Assistant nel menu (B).
- Profiles additivi reversibili Minimal/Gaming/Creator/Office/Laptop con manifest (D).
- Curatela Discover: collezioni, doppie vie app risolte, AppStream verificati (D).
- Rescue scopribile: icona/scheda welcome, fsck/report diagnostico (C).
- Assistant deterministico: spiega errori/log con regole, mai comandi pericolosi (B).
- Docs vivo/storico/archivio + INDEX, evidenze alleggerite (F).

## P3 — Bassa / rimandata con criteri

- Store custom: solo se curatela Discover insufficiente dimostrata.
- Assistant AI locale: riapertura solo con modello leggero offline provato su 4 GB e guardrail.
- X11 sessione: Plasma Wayland-only su Arch; X11 solo greeter fallback nomodeset.

## Gruppi implementazione (ordine)

1. **G1 Boot sicuro** (C-P0) sopra ISO12 verificata. Implementato in
   sorgente (console soccorso live+installato, fallback TTY con
   stop sddm+chvt, watchdog greeter/sessione+flip, Plymouth
   installato): `docs/ISO13-G1-BOOT-SICURO.md`; gate VM/X541U aperti.
2. **G2 Identità visiva** (E-I) + UI condivisa (abilita B/F deduplicazioni).
3. **G3 Pacchetti/Vulkan/peso** (D1, F-P1) + profili prestazioni (A5).
4. **G4 Control Center hub + Smart Update report** (B) + KDE completo (A-KDE).
5. **G5 Gaming stato + sicurezza/docs** (D-G, E-S).
6. **G6 Validazione/release** (F-P0, A-C1): build ISO13, matrice test
   PASS/FAIL/NOT TESTED, report release, screenshot identità, GitHub push.

Gate ISO13: regressione boot/desktop (greeter Wayland, voci fallback),
contenuto verificato, screenshot superfici senza FAIL P0, report onesto.
Hardware ASUS X541U resta gate finale di Tushi finché non riprova.

## Esito integrazione (2026-12-20 sera)

G1-G6 implementati e buildati in ISO13
`tushios-2026.12.20-230205-0679632-x86_64.iso` (3,02 GiB, 1188 pkg,
SHA256 `3661f9b2…e644`): contenuto 59 PASS/0 FAIL, unit 271 PASS,
VM TCG Plymouth PASS/desktop NOT TESTED, X541U NOT TESTED.
Gate residui: riprova hardware Tushi, desktop KVM/hardware,
Calamares end-to-end, screenshot superfici identità a runtime.
