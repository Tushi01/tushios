# Run09c live UEFI ISO9 A/B discriminante — nessuna variabile vince il desktop

QEMU TCG smp2, guest 3072 MiB file-backed, virtio-vga, ISO9
`175a911b…abaf0`, unico QEMU host (boot1 18:29, boot2 19:02,
boot3 19:37 CET 2026-12-20; host reboot 19:34 con perdita QEMU,
binario ripristinato da cache apt). Metodo: baseline autologin,
tty3 + script guest via HTTP host, reporter POST ogni 15 s
(`reporter.txt`), una variabile per login fresco
(`systemctl restart sddm`, autologin), revert precedente.
Criterio PASS: desktop visibile + plasmashell/kded6 vivi ≥3 min
stesso pid. Diag per stage in `diag.txt`.

## Baseline (3/3 boot)
Autologin combo `glfinish,triple`: 11 KCrash kwin, restart 1→10,
sessione chiusa, greeter. Boot2/3 occasionalmente un restart
tardo sopravvive (kwin 176–300 s, plasmashell 227 s) ma schermo
nero su VT1/VT2: stabilità senza present, non PASS visibile.
Setup: zram **attiva** live `/dev/zram0` zstd 1,4G (variabile 6
N/A); RAM used ~560 MiB, available ~2330; `kwinoutputconfig.json`
già scritta durante il primo crash loop (Virtual-1 1280x800) e
cache Mesa/font/ksycoca presenti: login successivi con
output-config+cache crashano uguale (come login2 09b) →
pre-seed output-config da solo non basta. firstboot
RemainAfterExit, reflector-live/flathub già girati/inactive
(variabile 3 senza carico in finestra; variabile 4 settle già
esclusa da login2 idle 09b).

## Variabili (login freschi, una alla volta)
| Var | Login | Esito |
|---|---|---|
| V1 welcome off (Hidden=true autostart utente) | boot1 18:39 | crash loop identico, KCrash 11→22 |
| V2 effetti off (blur/overview/scale/fade/squash/slidingpopups/dialogparent/zoom=false kwinrc) | boot1 18:45 | crash loop identico, KCrash 22→33 |
| V5 triple-only (override utente, environ kwin verificato solo `KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1`) | boot2 19:25 | crash loop, restart→10 |
| Vcomp Backend=QPainter kwinrc | boot3 19:46 | "Configured compositor not supported by Platform. Falling back to defaults", crash loop identico |
| V5 softpipe (`GALLIUM_DRIVER=softpipe`, journal leva verificato) | boot3 19:52 | **sessione stabile**: kwin 331 s, plasmashell 298 s, kded6 330 s stesso pid, 0 KCrash in sessione; **schermo nero** VT1/VT2 fino a t+6 min (output/present fail noto virtio) |

Non eseguite perché già escluse/negative a monte: glfinish-only
(installato 194 s crash, ISO8), timer mascherati e settle
(servizi già finiti, login2 idle 09b identico), zram (attiva).
Utente vergine installato (A/B-1) non eseguito in questa run:
resta il discriminante mancante home-vergine vs rootfs-live.

## Confondenti e difetti collaterali osservati
- Storm drkonqi-coredump (root) + respawn abort plasmashell nel
  manager utente tenuto vivo da tty3: load guest 11–18, typing
  tty con colpi persi. Mascherati coredump/drkonqi da boot2 in
  poi (costante A/B). In live reale è un difetto prodotto:
  coredump effimeri + storm a ogni crash sessione.
- Renderer: con manager utente persistente (login tty) l'envfile
  leva resta stale a `restart sddm` (unit non rigira): override
  utente applicato solo eseguendo `tushios-kwin-renderer` a mano.
  Nel percorso normale (primo login) non si presenta.
- Nessuno stack kwin catturato: coredump-register condizionato
  off in live, nessun core kwin (core solo client SIGABRT).

## Verdetto
**Nessuna variabile live vince il desktop visibile in TCG.**
Welcome, effetti, triple-only, QPainter esclusi come cause
necessarie; softpipe stabilizza la sessione ma non presenta.
Contrasto installato stessa leva PASS 2/2 (install-hostside-09):
limite specifico live+llvmpipe sotto TCG (race margine consumato
da squashfs/overlay/home vergine, ipotesi 1+2 H-LIVE-ONLY),
non dimostrato su KVM/virgl o hardware reale.
Mitigazioni proposte (nessuna applicata, nessuna provata):
1. A/B-1 utente vergine installato con leva (discriminante
   home-vergine vs live) prima di toccare il prodotto.
2. Cattura stack kwin (coredump abilitato in ISO test o gdb
   attach) per chiudere il meccanismo llvmpipe/fence.
3. Igiene live basso rischio: `X-KDE-autostart-after=panel`
   nello skel welcome + ritardo welcome live 20–30 s,
   drkonqi/coredump mascherati in live, reflector/flathub
   OnBootSec 90–120 s.
4. Validazione KVM+virgl/hardware reale: se lì il desktop live
   parte, dichiarare limite TCG-llvmpipe e non bloccare RC su
   questo solo ambiente; Calamares GUI resta da validare lì.
Nessun rebuild ISO9b/ISO10 giustificato da questa run.
