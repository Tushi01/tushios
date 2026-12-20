# ISO9 live-only: diff statico LIVE vs INSTALLATO (percorso sessione)

Analisi statica 2026-12-20, niente QEMU/build, nessuna modifica ISO.
Fonti: `boot-uefi-09b/` NOTES+diag (f9aeb90), `install-hostside-09/`
NOTES (87492df), `install-hostside-08/` NOTES, ipotesi
`boot-uefi-08/HYPOTHESIS-{STARTUP,EFFECTS,ENV,MESA-KWIN-ENV}.md`,
airootfs/skel/systemd/sddm, `packages/tushios-{welcome,calamares-config}`,
`iso/grub/grub.cfg`, `iso/profiledef.sh`, `iso/packages.x86_64`.

## Fatto che riordina tutto: il login2 live

Il login manuale 18:13:57 (greeter idle ~8 min, load guest 0,21 prima,
firstboot/reflector/flathub già girati, cache sessione già scaldate dal
login1 nello stesso overlay) crasha **identico**: 11 KCrash,
18:14:24–18:16:12. Quindi declassati a non-necessari: autologin,
firstboot/reflector/flathub in finestra, cold-boot, contesa host.
Resta un delta **per-avvio-di-kwin** presente a ogni login live e
assente a ogni login installato (combo 2/2 fresh boot ISO8 + 2/2 ISO9,
ma sempre home tester calda/persistente: mai un primo login installato
a home vergine con la leva — il discriminante mancante, vedi A/B-1).

## Timeline crash live vs PASS installato

| | Live 09b login1 / login2 | Installato 09 boot1 / boot2 |
|---|---|---|
| kwin start unit | 18:03:38 / 18:14:11 | n/d (journal non salvato) |
| env kwin | glfinish+triple in journal, LP=1 drop-in 10-, envfile+drop-in 20- verificati | idem, environ verificato |
| probing Mesa | 2× radv/vdrm fail (18:03:44+47 / 18:14:16+17) | stesso renderer virtio senza virgl |
| primo KCrash | 18:04:02 (**24 s** da start, 15 s da 2ª probe) / 18:14:24 (**13 s**, 7 s da probe) | mai: kwin 661 s / 353 s stesso pid |
| restart | 10 restart, vita 6–9 s ciascuno, KCrash recursion=2 sempre | plasmashell 593/273 s, kded6 660/351 s |
| core kwin | **nessuno** (coredump-register condizionato off in live, vedi sotto); core solo client SIGABRT teardown | cores fermi a baseline 4 |
| thread/stack | nessun audit/stack salvato in 09b: thread ignoto (ISO7/8: `llvmpipe-0`) | — |
| RAM guest | 3072 MiB, cow tmpfs 2G | 2304 MiB, Btrfs, zram 1,1G attiva, used ~880 MiB |

Silenzio journal tra 2ª probe Vulkan e KCrash (7–15 s): nessun log
EGL/fence/output-config/shader salvato. Il crash è nella finestra
primo-frame/client-mapping, non in init DRM (backend scelto, probe
completata 2×). Senza stack 09b non si può dire se è lo stesso
`endFrame→EGLNativeFence`/JIT llvmpipe storico: catturarlo è A/B-0.

## Diff LIVE vs INSTALLATO (sessione)

| Componente | Live | Installato (tester host-side) | Rilevanza |
|---|---|---|---|
| Home | vergine a ogni boot: skel copiato da firstboot in overlay tmpfs; **niente `kwinoutputconfig.json`, niente cache Mesa/font/icone/ksycoca/QML** | persistente, decine di login: output config salvata, shader cache calda | **Alta**: unico delta che si ripresenta a ogni boot live ma non al login2 — però al login2 cache/output restano quelle del login1 (mai desktop raggiunto: output config forse mai scritta) |
| Rootfs | squashfs zstd-15/1M su loop+sr0, `copytoram=no`, overlay tmpfs `cow_spacesize=2G`: prime letture = decompressione CPU sulle 2 vCPU TCG; scritture cache in RAM | Btrfs compress=zstd:1 su disco virtio | Alta come amplificatore timing; login2 caldo la riduce ma non la azzera (file sessione riletti da squashfs/page-cache sotto pressione overlay) |
| Utente | `tushios` uid1000, gruppi wheel/network/**video**/audio/storage/power/**autologin**, password vuota (kwallet PAM: "empty password, doing nothing") | `tester`, gruppi Calamares (wheel/audio/video/storage/optical/network/lp/scanner/power), password vera, kwallet sbloccabile | Bassa-media: kwalletd/kded percorso diverso; video presente in entrambi |
| kwinrc/breezerc | skel intatto: OpenGL, blur on strength 4, fade/scale/squash/slidingpopups/overview/zoom on, AllowTearing=false; breezerc RoundedCorners+ShadowMedium. Verificato in guest 09b | stesso skel in origine, ma home tester può averlo riscritto (kwin scrive kwinrc/output config a regime) | Media: delta effettivo ignoto finché non si dumpa `~/.config/kwinrc`+`kwinoutputconfig.json` tester |
| Welcome | autostart **sempre** (`is_live()`→mostra, niente welcome-done) | una volta: boot1 mostrata PASS, boot2 assente PASS | **Media-alta**: unico client GUI live-only a ogni login; PyQt6 900×690 che mappa mentre kwin fa i primi frame. Nota: lo skel `~/.config/autostart/tushios-welcome.desktop` maschera quello di pacchetto e **perde `X-KDE-autostart-after=panel`**: parte in fase autostart, non dopo il pannello (anche installato primo login) |
| Installer | icona Desktop `installa-tushios.desktop` (folder containment la renderizza), Calamares presente non autostart | icona rimossa da postinstall, Calamares rimosso | Bassa: solo icona/thumbnail nel containment |
| kscreenlocker/powerdevil | skel live-only: Autolock=false Timeout=0; niente dim/suspend idle | rimossi da postinstall → default Plasma | Bassa (live ha *meno* attività) |
| kxkbrc | scritto da firstboot solo live (layout it) | da scelta Calamares | Trascurabile |
| SDDM | autologin VT1 + greeter Xorg VT2 software; login2 manuale identico crash → autologin escluso | login manuale, stesso greeter software | Escluso come necessario |
| firstboot | gira ogni boot (marker effimero), Before=sddm: locale-gen check, copia skel, xdg-user-dirs | marker su disco → saltato | Escluso in finestra (finito prima, login2) |
| reflector-live | solo live (`archisolabel`), attesa rotta+rate-test, stamp /run | reflector.timer settimanale | Escluso login2 (stamp presente); possibile solo login1 |
| flathub | remote-add ogni boot (niente appstream in live), timer retry 30 min | stamp → saltato (boot1 tester: già fatto) | Idem sopra |
| coredump/drkonqi | `systemd-coredump{,d,register}` **condizionati off** `ConditionPathExists=!/run/archiso`; cap MaxUse 512M. Eppure core client presenti e storm drkonqi-processor/launcher SIGABRT dopo teardown (load 18 a fine prova) | coredump normale, 0 failed | Amplificatore restart/teardown, non primo crash; spiega assenza core kwin live (niente stack!) |
| resolved/networkd | mascherati (`/dev/null`) + preset disable, NM unico gestore | idem (airootfs copiato) | Nullo: non è un delta |
| Discover notifier | mascherato skel Hidden=true | idem | Nullo se maschera rispettata |
| Baloo | Indexing-Enabled=false skel | idem | Nullo atteso |
| Akonadi/PackageKit | assenti da packages | assenti | Nullo |
| kdeconnect/kup/orca | pacchetti presenti; kdeconnectd visto nei core teardown live (parte), kup-daemon da verificare, orca non autostart | identici | Bassa; kdeconnect è un client in più nella finestra, ma c'è anche installato |
| kactivitymanagerd/kded6/ksplash/powerdevil/portal/pipewire | unit+drop-in identici (ksplash software, timeout 300, kactivity Type=dbus) | identici | Uguali, ma a freddo da squashfs e con home vergine in live |
| zram | config+pacchetto in airootfs; autotest ISO8 live: **attiva 1,4G** (PERF-02 PASS). In 09b non catturata; la nota "live assente Run08" in install-hostside-09 contraddice l'autotest (probabile lettura "swap used 0") | attiva 1,1G | **Non è un delta dimostrato**: verificare `zramctl` nel prossimo boot live prima di farne un'ipotesi |
| Kernel cmdline | `archisolabel copytoram=no cow_spacesize=2G fsck.mode=skip splash` | `quiet splash loglevel=3…` (etc/default/grub) | Bassa: nessun parametro grafico diverso |
| Env sessione | environment.d LP=1 + drop-in kwin 10/15/20, envfile runtime; greeter QT_QUICK_BACKEND=software | identica catena, environ verificato entrambi | Nullo dimostrato |
| machine-id/hostname | hostname `tushios`, machine-id generato in overlay a ogni boot | `tushios-pc`, stabile | Trascurabile |
| Timers user/system | flathub.timer, reflector.timer (condizionato off live), snapper condizionati a config (non girano live), fstrim | snapper giornaliero Nice=10, reflector settimanale | Installato ha più carico potenziale, non in finestra login |

## Ipotesi ordinate (probabilità indicative, sovrapposte)

1. **Home vergine / primo-avvio sessione mai completato (~35%)**:
   niente output-config salvata + shader/QML/font cache fredde a ogni
   boot live; l'installato PASS non ha mai fatto un primo login vergine
   con la leva (ISO8 freddo senza leva crashò a 47 s anche installato).
   Il login2 non la smentisce: desktop mai raggiunto, output config e
   cache complete mai scritte. Meccanismo: burst JIT shader + negoziazione
   output/mode-set + mapping client simultaneo nella finestra 0–15 s.
2. **Race llvmpipe residua, margine consumato dal percorso live (~30%)**:
   glfinish+triple alza la soglia (installato 4/4) ma squashfs/overlay/
   client live la riabbassano sotto. Coerente con determinismo 22/22
   live vs 0/4 installato solo se il delta live è sistematico, non rumore.
3. **Welcome sempre + autostart anticipato (~15%)**: unico client
   live-only; perde `after=panel` per maschera skel. Boot1 installato
   con welcome PASS lo indebolisce, ma lì cache/output erano caldi.
4. **Contesa CPU/I-O squashfs+overlay nella finestra kwin (~10%)**:
   login2 a sistema idle la riduce; resta decompressione prime letture
   sessione sulle stesse 2 vCPU del raster single-thread.
5. **Delta config effettivo tester vs skel (~5%)**: kwinrc/output
   riscritti nella home tester (effetti auto-disattivati da kwin dopo
   crash storici? `kwinrc` può contenere chiavi di compositing
   disabilitato). Da chiudere con un dump, costo zero.
6. **zram/coredump-register/gruppi/kwallet/cmdline (~5% insieme)**:
   zram probabilmente presente anche live; il resto amplificatori o
   cosmetici. Autologin/firstboot/reflector/flathub: esclusi dal login2.

## A/B discriminanti (per agente VM, una variabile, PASS = kwin stesso pid ≥10 min + desktop)

- **A/B-0 cattura**: journal completo non filtrato 0–3 min, audit
  `comm=` thread crashante, `coredumpctl info` (se core esiste),
  dump `~/.config/{kwinrc,kwinoutputconfig.json}` live post-login1 e
  tester installato, `zramctl`, `ps` a kwin+5/10/20 s.
- **A/B-1 inverso installato vergine**: utente nuovo su installato
  (home da skel, cache fredde) login con leva. Crash → ipotesi 1
  confermata, non è "live" ma "primo login". PASS → delta è nel
  rootfs live (squashfs/overlay/welcome-sempre).
- **A/B-2 welcome off live**: Hidden=true su autostart welcome,
  boot freddo. PASS ×2 → ipotesi 3.
- **A/B-3 output config pre-seedata live**: copiare
  `kwinoutputconfig.json` tester in home live prima del login
  (o generarla da un login softpipe). Separa output-config da cache.
- **A/B-4 effetti ridotti solo software**: blur+fade+transitori off
  via kwinrc utente live (leva già condizionale renderer: estenderla).
  PASS → carico effetti su llvmpipe è il margine mancante.
- **A/B-5 copytoram=yes** (solo VM 3072): separa decompressione
  squashfs da overlay. Diagnostico, non prodotto (target 4 GB).

## Fix live-specifici basso rischio, pronti (nessuno applicato)

In ordine, da agganciare all'A/B che li indica; nessuno è
"evidentemente sicuro" senza discriminante, tranne il n.2 come
allineamento a intento già dichiarato nel pacchetto:

1. **Ritardo welcome live ~20–30 s** (solo `--autostart` live):
   desktop/pannello prima, welcome dopo; installer resta su icona.
2. **`X-KDE-autostart-after=panel` nello skel welcome**: ripristina
   l'intento del desktop file di pacchetto, perso per maschera XDG.
   Sicuro in sé, ma cambia timing sessione: applicare fuori dalla
   finestra A/B in corso e dichiararlo.
3. **Effetti ridotti condizionali renderer software** (estensione
   tushios-kwin-renderer): blur off/strength 2 + fade off solo
   llvmpipe, skel intatto su GPU vera.
4. **Cache pregenerate in immagine** (fontconfig sistema, icon cache;
   shader Mesa utente è fragile da pre-seedare): meno burst primo login.
5. **Reflector/flathub OnBootSec 90–120 s + Nice=10/IO idle**:
   fuori dalla finestra login anche al primo boot (login1).
6. **drkonqi launcher mascherato in live**: niente storm coredump su
   sistema effimero; contro: si perde il segnale crash utente.
   Decisione prodotto, ultima.
7. **zram live**: nessuna azione finché `zramctl` 09b non smentisce
   l'autotest ISO8; se davvero assente, indagare generator in live
   prima di aggiungere unit.

Non fare: disabilitare welcome/installer in live, effetti off globali,
copytoram di default, ritardare firstboot (serve prima di SDDM).
