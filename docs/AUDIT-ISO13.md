# TushiOS — Audit completo pre-ISO13 (FASE 1)

> Data: 2026-12-20 notte. Base: repo post-ISO11 + fix ISO12 in sorgente
> (greeter SDDM Wayland, watchdog, fallback TTY, ldconfig live) in build da
> altro workstream. Audit in 6 aree parallele, dettagli con evidenze
> file:linea in `docs/audit-iso13-parts/` (A performance/KDE, B control
> center/update/welcome, C boot/hardware/rescue, D gaming/store/profiles,
> E sicurezza/identità, F test/release/pacchetti; ~3250 righe).
> Nessun codice modificato in questa fase. Piano in `docs/ROADMAP-ISO13.md`.
> Regola: qualità/stabilità prima delle feature; PASS/FAIL/NOT TESTED onesti.

## Verdetto generale

La base è solida e più completa di quanto sembri da fuori: zram/sysctl/oomd
tarati 4 GB, servizi quasi tutti socket/timer, effetti KDE leggeri, Smart
Update corretto sul critico (mai parziale, mai auto senza consenso),
helper pkexec con allowlist chiuse, gaming opt-in con GE-Proton pinnato,
rete anti-schermo-nero seria (voci boot sicure, watchdog, bootlog, TTY).
I problemi veri sono di **completamento e coerenza**, non di fondamenta:

1. **Boot/hardware non garantito** — causa X541U dimostrata (greeter Xorg
   core dump su ibrido, Wayland manuale OK), cura ISO12 giusta ma non
   validata su hardware; fallback TTY non commuta il VT; nessuna voce
   console di soccorso; installato senza voci fallback grafiche; watchdog
   confonde kwin greeter/sessione.
2. **Identità visiva incompleta (punto 13, priorità Tushi)** — brand buono
   ma non arriva ovunque: GRUB installato stock, lockscreen/ksplash stock,
   nessun tema globale TushiOS chiaro/scuro, icone app generiche, Gaming UI
   stock, Calamares con `example.invalid`, palette ricopiata a mano.
3. **Provider Vulkan impliciti sbagliati** — `nvidia-utils`+lib32 in ISO
   senza modulo kernel (~455 MiB), ICD 32-bit Intel/AMD/nouveau assenti:
   giochi 32-bit/Proton rotti su iGPU, rilevamento Vulkan falsato.
4. **Nessun centro di gestione** — 6 finestre TushiOS + Discover/
   Impostazioni/gufw; il Benvenuto è l'hub de facto ma non si presenta così.
5. **Energia laptop non governata** — power-profiles-daemon in ISO ma non
   abilitato; PowerDevil default upstream; profili prestazionali inesistenti.
6. **Zero misure reali** — boot/RAM/batteria sono stime o TCG.
7. **Release non esercitabile** — repo tushios-* non firmato/aggiornabile,
   Secure Boot non firmato, LUKS mai provato e2e, ISO 3,53 GiB sopra target.
8. **Documentazione disallineata** — 55 file, README/STATUS/ROADMAP indietro
   di 3–7 ISO, BACKUP.md falso, SECURITY-AUDIT stale, bootlog privacy non
   dichiarata in PRIVACY.md.

## Stato per area (sintesi; evidenze nei report A–F)

- **Performance/KDE (A):** idle stimata 0,75–1,2 GB; Baloo spento, cups
  socket; KDE Connect sempre in autostart con porte LAN aperte senza pairing;
  diagnostica alpha permanente nell'installato; doppio TRIM; solo tema
  chiaro, niente default notifiche, lockscreen non brandizzata,
  multi-monitor mai provato.
- **Control/Update/Welcome (B):** Smart Update cieco fuori dal critico
  (niente cronologia/report, orfani, cache, mirror); Welcome senza tema/
  profilo/stato persistente; privilegi buoni con 2 eccezioni (updater bash
  root senza guardia PKEXEC_UID; Welcome insegna `sudo pacman` per driver);
  palette duplicata in 5 file; Assistant AI locale sconsigliato ora.
- **Boot/hardware/rescue (C):** vedi punto 1; Emergency reale ma gate mai
  passato, non scopribile; NVIDIA proprietario mai provato; initramfs
  211 MiB senza fallback preset.
- **Gaming/store/profiles (D):** architettura opt-in giusta; modalità
  Gaming on/off non esiste come stato; rilevamento GPU duplicato e
  contraddittorio su 920MX; Store custom sconsigliato (curatela su
  Discover); profili inesistenti ma fattibili additivi reversibili.
- **Sicurezza/identità (E):** ufw/helper solidi, nessun server esposto;
  blocker pre-release firma/Secure Boot/LUKS; bootlog privacy; identità
  vedi punto 2 con verifica visiva screenshot proposta.
- **Test/release/pacchetti (F):** TEST-PLAN fermo a pre-Wine/gaming,
  TEST-REPORT diario con tabelle ferme a ISO4, autotest con versione
  hardcodata, 212 unit test senza runner/CI, template release incompleto,
  nome ISO datato identico ISO5–11, duplicazioni rollback/reset/gaming.

## Cosa NON fare (decisioni audit)

- Niente Store custom: curatela e integrazione sopra Discover.
- Niente Assistant AI locale ora: regole deterministiche + report diagnostico.
- Niente TLP insieme a power-profiles-daemon.
- Niente nuove app dove esiste già un hub da evolvere (Benvenuto → Control
  Center di stato/lancio, non settima finestra).
- Niente dichiarazioni hardware senza prova su hardware.
