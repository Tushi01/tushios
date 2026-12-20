# Run09b live UEFI ISO9 senza contesa — desktop visibile NO, crash loop kwin

Boot 2026-12-20 18:00:03 CET, QEMU TCG smp2, guest 3072 MiB
file-backed, virtio-vga, disco qcow2 20 GiB, ISO9 SHA
`175a911b…abaf0`. Slot atteso: boot BIOS parallelo finito prima
dell'avvio; unico QEMU sull'host per tutta la prova (load host
2,5 in calo a 0,18 a t10min). Comando in `command.txt`,
diagnostica testuale guest→host (curl su rete user) in
`diag-prelogin.txt` e `diag-login2.txt`.

## Timeline autologin
- t45s/t2min Plymouth (`shot-01`, `shot-02`); t4min/t6min nero
  puro (`shot-03`, `shot-04`); t8min/t10min **greeter SDDM
  visibile** (`shot-05`, `shot-06`), desktop/welcome/Start mai.
- Journal: autologin tushios 18:03:22, leva applicata 18:03:37
  (`renderer software (card1 virtio-pci senza virgl (llvmpipe)):
  leva 'glfinish,triple'`), kwin pid 858 con environ
  `KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1` +
  `KWIN_DRM_FORCE_GL_FINISH_PRESENT=1` (journal renderer).
- **Crash loop kwin**: KCrash 18:04:02, poi restart count 1→10,
  11 KCrash totali, ultimo 18:05:41; sessione chiusa 18:05:43,
  greeter riavviato 18:06:04. A t10min solo sddm (744) + Xorg
  greeter (1222): nessun kwin/plasmashell/kded6 (`shot-08`,
  load guest 0,21). Envfile runtime rimosso con la sessione.
- Coredump teardown: kactivitymanagerd, ksplashqml, kded6,
  drkonqi SIGABRT 18:05:52–18:06:02; nessun core kwin.

## Login manuale (diagnostico, non PASS)
Enter con password vuota dal greeter 18:13:57: nero t1/t2/t3min
(`shot-16`–`shot-18`), ritorno al greeter entro t5min
(`shot-19`). Journal identico: leva 18:14:10, kwin 1530,
11 KCrash 18:14:24–18:16:12 (restart 1→10). Totale boot:
22 KCrash, 2/2 login falliti allo stesso modo.
Envfile presente dopo login2 (`/run/user/1000/tushios/
kwin-software-renderer.env`, entrambe le variabili), drop-in
utente 20- e `LP_NUM_THREADS=1` (drop-in 10-) confermati da
`systemctl --user cat`. kwinrc: `Backend=OpenGL`,
`blurEnabled=true`, `BlurStrength=4`. kscreen-doctor da tty3
non utilizzabile senza sessione Wayland (plugin xcb, abort).
VT switch ctrl-alt-f3/f2 funzionante (tty3 login senza
password PASS, ritorno greeter). Restart plasmashell non
tentato: sessione morta, non un problema di shell; a fine
prova load guest 18 per storm drkonqi/coredump con respawn
plasmashell/kded6 in abort nel manager utente.

## Verdetto live ISO9
FAIL desktop visibile in live senza contesa: la leva
glfinish+triple è applicata e presente nell'environ di kwin,
ma kwin crasha in loop entro ~10 s dall'avvio a ogni login
(autologin e manuale). Il nero dei boot contesi (boot-uefi-09)
era la stessa sessione in crash loop/chiusura, non rendering
lento. Greeter X11 visibile ≠ desktop. Welcome, Start,
autotest live e pagine GUI Calamares (autologin OFF/LUKS/
swap/riepilogo) restano bloccati dal desktop mai raggiunto.
Contrasto: installato ISO9 stessa leva PASS (vedi TEST-REPORT
Run09); il guasto è specifico del percorso live.
