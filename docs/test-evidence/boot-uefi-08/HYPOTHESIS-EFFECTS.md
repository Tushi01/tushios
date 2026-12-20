# H-C: effetti ora reali + bump kwin/mesa come innesco crash ISO8

Analisi statica (niente QEMU/build), 2026-12-20. Fonti: `git show ebb799e`,
`boot-uefi-08/NOTES.md`+`diag-live.txt`, bisezione ISO7
`install-hostside-07/bisect-kwin/NOTES-bisect-kwin.md` (T0–T7),
`build/rebuild-8/summary.md`, metadata effetti e `kwin.kcfg` nel rootfs
`.build-env` ISO8.

## Correzione alla premessa: quasi nessun effetto è "nuovo"

Confronto skel kwinrc ISO7 (`ebb799e^`) vs ISO8 (`ebb799e`), incrociato con
`EnabledByDefault` in `/usr/share/kwin/effects/*/metadata.json` del rootfs.
Una chiave morta (`kwin4_effect_*`) non spegne l'effetto: vale il default.

| Effetto | ISO7 | ISO8 | Reale delta? |
|---|---|---|---|
| blur | `blurEnabled=true` (ID già corretto), BlurStrength 6 | true, strength **4** | No: già attivo in T6 PASS; carico *ridotto* |
| overview, slidingpopups, zoom | ID corretti, true | true | No |
| dialogparent | ID morto, default **true** | true | No: già girava |
| scale, squash | ID morti, default **true** | true | No: già giravano |
| **fade** | ID morto, default **false** | `fadeEnabled=true` | **Sì: unico effetto nuovo** |
| minimizeanimation, snaphelper | true | chiave rimossa | Minore/default |
| AllowTearing | assente = default **true** (`kwin.kcfg`) | **false** | **Sì: vsync/fence path cambiato** |
| breezerc | `CornerRadius=8` (prob. morto), ShadowLarge | `RoundedCorners=true`, ShadowMedium | Sì, minore: alpha angoli decorazione |

Quindi "effetti veri mai testati con LP=1" è vero solo per **fade +
AllowTearing=false + RoundedCorners**. Blur pannello continuo su llvmpipe
single-thread era già in T6/T6b/T7: PASS 3/3 ≥10 min con blur on a
strength 6; ISO8 lo ha a 4. Overview/scale/squash transitori idem già
presenti in T6. T3 (tutti effetti off, **senza** LP) FAIL ~35 s prova che
gli effetti non sono *necessari* al crash senza LP; la combinazione
LP=1+fade/tearing resta non testata, ma il carico effetti totale ISO8 ≈
ISO7, non un salto.

Perché fade/tearing restano sospetti nonostante ciò: fade anima ogni
apertura/chiusura finestra — burst esattamente allo startup (plasmashell,
welcome, Calamares in live) e a ogni restart kwin (client che rimappano).
AllowTearing=false forza il percorso vsync/fence: lo stack T0 ha il main
thread in `ItemRendererOpenGL::endFrame` → `EGLNativeFence` wait, worker
`llvmpipe-1` in JIT. Cambiare pacing/fence può riaprire una race che
LP=1 aveva solo reso improbabile.

## Timing/stack ISO8 vs bisezione

- ISO8 live: kwin start 14:38:40, SIGSEGV `llvmpipe-0` 14:39:17 (**37 s**);
  restart morti in ~9 s (14:39:22→31), ciclo ~10 s. Nessun coredump kwin
  (cap) → nessuno stack ISO8: non confrontabile con T0 oltre al thread.
- ISO7 live: primo crash 49 s, restart 7–12 s. T0 installato 59 s, T3
  effetti-off ~35 s, T6 LP=1 PASS ≥10 min x3.
- Lettura: stessa famiglia e stessa finestra temporale; ISO8 non è un
  crash "nuovo" (niente init immediato tipo T2 ~10 s OutputLayer), è il
  crash noto che LP=1 non ha fermato in live. Il primo crash a sistema
  scarico (37 s, prima della cascata drkonqi) esclude il carico cascata
  come innesco, come in ISO7.

## Bump kwin/mesa: pkgrel, non upstream

ISO7→ISO8: mesa `1:26.3.2-1 → -2`, kwin `6.8.4-2 → -3` (rebuild-8
summary). Stessa versione upstream; builddate rootfs: kwin 2026-12-19
11:02 UTC, mesa 11:09 UTC, stesso packager: pattern da mass-rebuild Arch
(dipendenza), nessun changelog nei pacchetti locali (niente `.CHANGELOG`
nel db pacman rootfs) e nessuna evidenza di patch funzionale. Un rebuild
può però spostare timing/codegen di una race intermittente (vite kwin
ISO7 7–80 s, un restart ≥88 s): non escludibile staticamente, ma è
l'ipotesi con meno meccanismo. `vulkan-swrast`/lavapipe nuovo: kwin resta
OpenGL/llvmpipe (journal ISO8), probing radv fallisce come prima;
discriminante separato (KWIN_DISABLE_VULKAN=1, già in NOTES come prossimo
passo) fuori da H-C.

## Verdetto probabilità (sovrapposte, non sommano a 100)

1. **Live vs installato / carico startup live — ~30%.** T6 PASS era
   installato host-side; ISO8 testata solo live autologin (firstboot,
   welcome, Calamares, più client/shader compile nei primi 37 s). ISO7
   crashava in entrambi, ma con LP=1 il margine può bastare installato e
   non live.
2. **Delta skel reale (fade + AllowTearing=false + RoundedCorners) —
   ~25%.** Unico delta funzionale kwinrc; meccanismo plausibile via
   burst animazioni startup e fence/vsync. Blur/overview/scale: ~5%
   (già in T6 PASS, blur persino alleggerito).
3. **LP=1 non è una cura, solo riduce la race — ~25%.** Crash anche
   serializzato (`llvmpipe-0`): JIT/fence su virtio senza virgl resta
   fragile; 3/3 PASS installato vs 2/2 FAIL live può essere margine
   statistico/timing, non interruttore.
4. **Bump pkgrel mesa/kwin — ~15%.** Stesso upstream, mass-rebuild;
   possibile solo come spostamento di timing.
5. Altro delta ISO8 (coredump cap, lavapipe): ~5% in H-C (cap non tocca
   kwin; lavapipe vedi discriminante Vulkan separato).

## A/B esatti per agente VM (ordinati per informazione/costo)

Regole: una variabile per login, LP_NUM_THREADS=1 sempre (verificare
environ kwin), live ISO8 stessa config QEMU, PASS = desktop ≥10 min
stesso pid kwin, nessun nuovo coredump; a ogni FAIL salvare
`coredumpctl info` kwin (stack assente in ISO8: serve) e journal.

1. **A1 skel ISO7 integrale su ISO8** (splitta skel vs resto in un test):
   in guest, `~/.config/kwinrc` e `breezerc` da `git show ebb799e^:...`
   (o rimuovere fade/AllowTearing/RoundedCorners), relogin.
   PASS → causa in skel, vai A2/A3. FAIL → skel innocente, vai B.
2. **A2 fade off solo** (skel ISO8, `kwriteconfig6 --file kwinrc --group
   Plugins --key fadeEnabled false`), relogin.
3. **A3 AllowTearing default** (rimuovere chiave o `true`, fade on),
   relogin. Se A2 e A3 PASS entrambi, serve A2+A3 combinato per
   attribuire; se entrambi FAIL ma A1 PASS → RoundedCorners/breezerc.
4. **B1 tutti effetti off con LP=1** (mai testato: T3 era senza LP):
   tutti `[Plugins] *=false`, relogin. PASS → carico effetti aggregato
   innesca anche serializzato; FAIL → effetti fuori causa, punta a
   live/bump/race residua.
5. **B2 blur off solo** (`blurEnabled=false`, resto ISO8): atteso FAIL
   (blur già in T6 PASS a strength 6), conferma economica.
6. **B3 transitori off, blur on** (fade/scale/squash/slidingpopups/
   overview/zoom/dialogparent false): separa burst animazioni da blur
   continuo se B1 PASS e B2 FAIL.
7. **C1 installato ISO8 host-side, skel ISO8 intatto, LP=1**: se PASS
   ≥10 min x2 e live FAIL → ipotesi live/startup confermata, skel e
   bump declassati.

## Fix prodotto candidati (solo se A/B li indica; nessuna modifica ora)

- Se fade/tearing: `fadeEnabled=false` in skel (perdita visiva minima) e/o
  rimuovere `AllowTearing=false` (torna default true): zero costo identità
  Win11, anche su hardware.
- Se blur/carico effetti su software rendering: **condizionale**, non
  globale — al firstboot/session-start, se renderer llvmpipe (assenza
  render node GPU o `glxinfo` llvmpipe), scrivere override utente
  blur off (o BlurStrength 2) ed effetti transitori ridotti; su GPU vera
  skel intatto, identità Win11 piena. Mai spegnere blur per tutti: T6
  prova che regge anche in VM quando la race non scatta.
- Se live-only: alleggerire startup live (ritardare welcome/Calamares
  autostart di qualche secondo) come mitigazione, non fix.
- Se B1 FAIL e C1 FAIL: LP=1 insufficiente → serve altra leva
  (KWIN_DRM_NO_DIRECT_SCANOUT=1, KWIN_DISABLE_VULKAN=1, GALLIUM_NOSSE=1
  già elencate in bisezione) prima di toccare gli effetti.
