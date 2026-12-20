# Forense regressione ISO6 — sessione Plasma / greeter SDDM (2026-12-20)

Analisi solo su evidenze esistenti (niente QEMU/build in questo
workstream): `NOTES-iso6-live.md`, `diag06.txt` (live boot1 2560 MiB),
`diag06-3072.txt` + `journal-live.txt` + `vmchecks-live.txt` +
`autotest-live.log` + `mem-live.txt` (live boot2 3072 MiB),
`../install-hostside-06/NOTES.md` + `journal-grep.txt` (installato
host-side), controllo ISO5 (`shot-04d-iso5.png`,
`../boot-uefi-05/serial-vmchecks-live.log`,
`../install-hostside/NOTES.md`), pkglist rebuild-5/6, diff git
`336bcba` (HEAD ISO5) .. `d627072` (HEAD ISO6), TEST-REPORT Run 06.
Orari CET (journal guest). Limite: i journal salvati sono filtrati
(`journal err` + journal sddm; `journal-live.txt` parte da 09:40:23):
mancano le righe info di kwin_wayland/startplasma e lo stack
dell'installato, quindi alcuni passaggi sono inferiti dai timestamp.

## Fatto centrale: stesso crash, tre volte, stesso offset

Il thread di rendering QtQuick muore con SIGSEGV dentro Mesa, in
`QRhi::endFrame` (libQt6Gui +0x435a97 ← libQt6Quick +0x4c3919),
con la catena libgallium-26.3.2-arch1.1.so
+0x323997 → +0x322146 → +0x9871a0 → +0x81e8ad → +0x81e356 →
+0x81df57 → +0x826b38 → +0x87f7b6 → +0x87eb69 → frame #0
`n/a (n/a + 0x0)` (indirizzo in regione non mappata a una libreria:
compatibile con codice JIT llvmpipe, o con puntatore a funzione
corrotto). Offset **identici** in:

1. `ksplashqml` live boot2, 09:38:03, SIGSEGV (coredumpctl);
2. `sddm-greeter-qt6` live boot1, core 09:14:37;
3. `sddm-greeter-qt6` live boot2, core 09:40:39, SIGSEGV
   (journal-live.txt, stesso stack byte per byte negli offset).

Quindi ksplash (sessione Wayland) e greeter (X11/Xorg vt2) non sono
due bug: è lo stesso percorso di rendering QtQuick/QRhi/OpenGL su
Mesa gallium (virtio-vga QEMU, TCG, niente GL host dichiarato in
command.txt: `-vga virtio` senza virgl/gl=on → rendering software
llvmpipe è l'ipotesi coerente, ma nessun log salvato stampa il
renderer: da confermare, vedi test discriminanti).

Eccezione parziale: ksplash boot1 (core 09:12:06) ha stack diverso
nei thread salvati: thread 1223 in `QFactoryLoader::instance` ←
`QImageReader::supportedImageFormats` (libQt6Core +0x4c0ff2 in cima),
main thread in `_XDefaultIOError`/`exit` via libGLX_mesa (connessione
X persa). Segnale boot1 non registrato (niente coredumpctl boot1).
Può essere lo stesso crash catturato in fase di teardown, o un
secondo punto fragile (caricamento plugin immagine); non cambia la
catena causale sotto.

## Timeline live boot2 (3072 MiB, la più completa)

| Ora | Evento | Lettura |
|---|---|---|
| 09:33:00–02 | sddm parte, Xorg vt2, Xsetup-tushios eseguito | normale |
| 09:33:18 | autologin tushios OK, sessione plasma.desktop (Wayland) | normale |
| 09:33:23 | `Session started true` | sessione viva |
| 09:35:59 | `kwin-6.1-remove-gridview-expose-shortcuts`: kglobalaccel `ServiceUnknown` | kwin vivo a 2m36s; errore D-Bus, vedi sotto |
| 09:38:03 | **ksplashqml SIGSEGV** (gallium/QRhi endFrame) | **primo crash causale**, 4m40s dopo start sessione |
| 09:38:07 | `Failed to start Splash screen` | conseguenza |
| 09:38:25 | `Failed to start Portal service` | sessione in degrado |
| 09:39:15–16 | portal-kde failed; **python3 (welcome) SIGSEGV** in `QWaylandDisplay::reconnect` → `QWaylandShmBuffer` | compositor già morto/irraggiungibile: il client tenta reconnect e crasha |
| 09:39:24–39 | xembedsniproxy, plasmashell, kaccess, kded6, gmenudbusmenuproxy, portal-kde, polkit agent: `no Qt platform plugin could be initialized` (plugin elencati: wayland, xcb, … presenti) | **conseguenza**: riavvii systemd-user senza display Wayland/X raggiungibile; abort SIGABRT (QMessageLogger::fatal), non plugin mancanti |
| 09:39:30 | `sddm-helper exited successfully` | sessione autologin finita (6m07s), uscita "pulita" del leader, non crash sddm |
| 09:39:37–52 | nuovo display, Xorg vt2, Xsetup, tema tushios, greeter start | normale |
| 09:40:11 | greeter `Connect` | greeter vivo |
| 09:40:39–40 | **sddm-greeter-qt6 SIGSEGV** gallium/QRhi; `sddm-helper exited with 11`, `Greeter stopped HelperExitStatus(11)` | stesso crash di ksplash, 28s dopo Connect |
| dopo | sddm e Xorg restano vivi (diag 09:53: PID 748/1722), schermo nero, tty3 OK | niente crash kernel/Xorg/sddm daemon |

Nessun coredump di kwin_wayland: il compositor è uscito senza core
(exit pulito o SIGTERM da teardown sessione) tra 09:38:25 e
09:39:16; il suo exit è ciò che uccide i client, ma il primo evento
anormale registrato è ksplash. Se kwin fosse morto prima di ksplash
per causa propria, ci si aspetterebbe il reconnect-crash dei client
prima/simultaneo, non 73s dopo ksplash. Resta un buco: senza journal
info non si vede l'exit code di kwin/startplasma.

## Timeline live boot1 (2560 MiB)

09:07:49 sessione start → 09:09:27 `Failed to start KDE Daemon 6`
(primo errore, 1m38s; in boot2 kded6 fallisce solo dopo, 09:39:33,
per Qt platform: quindi kded non è innesco comune) → 09:12:06 core
ksplashqml (4m17s) → 09:12:09 splash failed → 09:13:05 portal
failed → 09:13:26 helper exited successfully (5m37s) → 09:13:34–45
kaccess/xembedsniproxy/kactivitymanagerd Qt platform + plasmashell
kglobalaccel ServiceUnknown (qui è conseguenza, post-morte) →
09:13:59 greeter Connect → 09:14:38 helper exited 11 (39s).
Stessa sequenza di boot2, compressa. RAM diversa, esito identico;
mem-live boot2: 2302 MiB available, swap 0 usata, nessun OOM-kill
nei log: **OOM escluso**.

## Timeline installato host-side (3072 MiB, niente autologin)

Da journal-grep.txt (boot 10:22:45): firstboot completato 10:23:08,
Flathub pronto 10:23:15 (firstboot PASS, non coinvolto), user
manager UID sddm (627) 10:23:24 → chiuso 10:24:06 (greeter morto,
~25–40s dopo Connect secondo NOTES), restart sddm con Xsetup
disabilitato: user manager 739 10:28:22 → chiuso 10:29:00, crash
identico. Quindi: greeter crasha anche senza sessione Plasma prima,
senza autologin, senza Xsetup, su disco installato. Questo esclude
come cause necessarie: autologin, ksplash, welcome, kup-daemon in
sessione, skel utente, firstboot. Il denominatore comune residuo
tra greeter installato, greeter live e ksplash live è solo:
QtQuick/QRhi + Mesa gallium software su virtio-vga TCG + tema/QML
TushiOS (branding 0.1.0-6, invariato da ISO5) + delta ISO6 sotto.

## Confronto ISO5 (controllo)

- Live ISO5 stesso host/config 3072 MiB: desktop+welcome a ~8 min
  (shot-04d-iso5). Run05: autotest live 36/0/3/17, vmchecks
  coredumpctl `No coredumps found`, kdeconnectd/plasmashell vivi.
- Installato ISO5 host-side: greeter IT PASS, login tester PASS,
  welcome PASS, secondo boot PASS, post-rollback desktop PASS.
- **Stack grafico identico**: diff pkglist ISO5→ISO6 = solo
  +fakeroot, +kup, +libgit2, +llhttp, calamares-config 10→13,
  updater 0.1.2→0.1.3-2, welcome 0.2.0-5→7. Mesa 1:26.3.2-1,
  qt6-base 6.12.1-2, kwin 6.8.4-2, plasma-workspace 6.8.4-1,
  sddm 0.21.0-7, libdrm, kernel 6.18.68-2-lts: **stesse versioni**.
  Warning mkarchiso identici. DB sync invariati (2026-12-19).
- Delta airootfs ISO6 (diff 336bcba..d627072): Xsetup-tushios +
  30-tushios-keyboard.conf, skel PlasmaUserFeedback
  (FeedbackLevel=0), kglobalshortcutsrc Orca→tushios-orca.desktop
  + launcher Orca visibile, resolved masked + preset, firstboot
  dispatcher/timer/reflector, profiledef file_permissions.
  Nessuno tocca env grafiche (QT_*/QSG_*/MESA_*/LIBGL_*), temi,
  font, wallpaper, sddm theme, ksplash.

## Ipotesi ordinate

### H1 (più probabile): crash latente Mesa llvmpipe/QRhi, innescato da carico/timing, non da un file delta specifico
Pro: stesso offset gallium in 3 crash su 2 contesti (Wayland/X11);
versioni grafiche identiche ISO5; nessun delta tocca il rendering;
crash dopo decine di secondi/minuti di rendering animato continuo
(splash/greeter QML) sotto TCG lentissimo — compatibile con
corruzione accumulata/JIT llvmpipe; ISO5 "PASS" è un campione
piccolo (1 live controllo + installato) e potrebbe non aver
accumulato abbastanza frame/tempo nelle stesse condizioni (host
carico, finestre reboot ~2h). Contro: ISO6 fallisce 4/4
(2 live, installato, restart) e ISO5 0/N nelle stesse condizioni
dichiarate: una pura lotteria timing dovrebbe mostrare più varianza;
qualcosa nel delta alza probabilità/carico anche se non è "grafico".

### H2: un delta ISO6 cambia carico/timing di sessione e greeter quanto basta a far emergere H1
Candidati in ordine: (a) firstboot nuovo (dispatcher NM, timer
flathub, reflector live con wait route/timeout fino a 240–300s):
attività CPU/rete in parallelo alla sessione live; ma installato
firstboot finisce 10:23:08 prima del greeter morto ~10:24, e al
restart 10:28 non gira più → non spiega installato/restart.
(b) kup+libgit2: file KCM/daemon nuovi; greeter pre-login non li
esegue → spiega al massimo la live, non installato.
(c) welcome7: spiega solo il python3 in sessione, che però crasha
dopo ksplash in reconnect (vittima). (d) resolved masked: cambia
DNS/timing D-Bus; nessun legame plausibile con gallium.
(e) PlasmaUserFeedback/Orca launcher: file inerti per greeter.
Pro H2: spiega il 4/4 vs 0/N. Contro: nessun candidato copre
tutti e tre i contesti (live ksplash, live greeter, installato
greeter) tranne resolved/kup come presenza su disco.

### H3: regressione di contenuto build non visibile in pkglist (permessi/owner/cache generate)
Pro: mkarchiso rigenera cache (ldconfig, icon/font cache) e copia
airootfs; un file tema/QML/font corrotto o con permessi sbagliati
potrebbe far prendere a QtQuick un path diverso. Contro: content
checks PASS, warning build identici, tema branding stesso pacchetto
riusato, crash dentro gallium e non in caricamento QML/risorse
(greeter arriva a Connect e renderizza ~30s; ksplash renderizza
~4,5 min sotto TCG).

### H4: kglobalaccel ServiceUnknown come causa
Contro (quasi esclusa): in boot1 l'errore è post-morte sessione
(09:13:40, helper uscito 09:13:26); in boot2 è del processo di
migrazione kwin a sessione viva e ksplash crasha 2m dopo in
gallium; greeter installato crasha senza sessione/kwin. È rumore
Plasma 6.8 (servizio non attivabile via D-Bus) o conseguenza.

### Escluse con evidenza
Xsetup/setxkbmap (disabilitato nel guest installato, crash
identico; inoltre gira prima del greeter e il greeter vive 25–40s);
OOM/RAM (2560 e 3072 identici, available 2,3 GiB, swap 0, nessun
oom-kill; oomd/timesyncd failed installato è transitorio noto ISO5);
plugin Qt mancanti (elencati come disponibili; errore solo dopo la
morte del compositor); sddm daemon/Xorg/kernel (restano vivi, tty3
e autotest sistema PASS 33/3 live, 46/1 installato); sicurezza/
resolved/ufw (PASS e senza legame col rendering); host/config QEMU
in sé (controllo ISO5 PASS stesso host/config — ma vedi caveat H1
sul campione).

## Causa radice più probabile (sintesi)

Morte primaria = SIGSEGV del rendering QtQuick (QRhi/OpenGL) in
Mesa libgallium 26.3.2, verosimilmente llvmpipe software su
virtio-vga/TCG, prima in ksplashqml (live) e indipendentemente nel
greeter SDDM (live e installato). Tutto il resto (portal/kded
failed, Qt platform plugin, kglobalaccel, python3 welcome, drkonqi
timeout 5 min, BOOT-03/04, SVC-05) è cascata. Il delta ISO6 non
contiene un colpevole grafico evidente e le versioni Mesa/Qt/KWin/
SDDM sono identiche a ISO5: o il delta sposta carico/timing fino a
rendere deterministico un crash latente upstream (H1+H2), o il
campione ISO5 è troppo piccolo per dichiarare ISO5 immune. Non è
dimostrato che su hardware reale/KVM il crash avvenga; è dimostrato
che in questa configurazione QEMU TCG ISO6 è inutilizzabile in GUI.

## Test discriminanti minimi (in ordine, uno alla volta)

1. **Renderer + software rendering forzato** (1 boot live ISO6):
   raccogliere `glxinfo -B`/`eglinfo`/journal kwin (conferma
   llvmpipe) e provare `LIBGL_ALWAYS_SOFTWARE=1` già implicito vs
   `QSG_RHI_BACKEND=software` (o `QT_QUICK_BACKEND=software`) per
   greeter+ksplash: se il desktop arriva, causa = path GL/gallium
   confermata e workaround immediato per VM/4GB.
2. **ISO5 stress uguale** (1 boot live ISO5, stessa RAM, lasciare
   greeter/splash o sessione ≥15 min, coredumpctl): se ISO5 crasha
   con stesso offset → H1 pura, delta innocente; se regge, H2 sale.
3. **Greeter a tema stock** su installato ISO6 (theme=breeze o
   sddm-greeter con QML minimale, niente altro cambiato): separa
   tema TushiOS (blur/animazioni/wallpaper) da stack Qt/Mesa.
4. **Bisect delta su installato** (greeter è il riproduttore più
   rapido, ~40s): rimuovere/mascherare in sequenza kup, resolved
   unmask, firstboot timer/dispatcher, PlasmaUserFeedback/Orca —
   un cambiamento per restart sddm. Atteso negativo su tutti se H1.
5. **Journal completo** al prossimo crash: `journalctl -b -o
   short-iso` senza filtro err (exit kwin/startplasma, righe
   Mesa/EGL/QRhi, coredumpctl info con segnale+exe ksplash boot1)
   e `coredumpctl info` greeter installato per confrontare offset.
6. Solo dopo: `-vga std`/virgl con GL host o KVM, per dire se è
   specifico TCG+llvmpipe (rilevante per release, non per bisect).
