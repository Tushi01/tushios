# NOTE run ISO8 live (boot-uefi-08, 2026-12-20) — in corso

ISO8 `tushios-2026.12.20-x86_64.iso` 2.789.687.296 B, SHA256
`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`
riverificata host-side, 1074 pkg, HEAD buildato 32aaca2.
QEMU UEFI OVMF, TCG, smp2, 3072 MiB file-backed, vga virtio,
disco qcow2 24G vuoto (command.txt). Boot 13:35:06 UTC.
Host up 1:00 al via (reboot ~2h: finestra corta), load ~1,2-2,5.

## Esiti live (preliminari, milestone)

- GRUB IT PASS (shot-01-boot), Plymouth TushiOS PASS (shot-02-2min).
- **Sessione Plasma live MUORE 2/2 nonostante LP_NUM_THREADS=1**
  (autologin 14:38:26 CET e login GUI manuale vuoto ~14:42 CET,
  schermo nero, ritorno al greeter shot-06-9min/shot-09-login4min).
  Desktop/Start/welcome/Calamares NON raggiunti: criterio chiave
  >=10 min NON soddisfatto in live ISO8.
- Causa journal (diag-live.txt): `kwin_wayland` SIGSEGV a ciclo,
  restart count 1->6+ ogni ~10 s dal 14:39:17 CET, thread
  crashante ora **`llvmpipe-0`** (singolo thread: LP_NUM_THREADS=1
  attivo, verificato in `systemctl --user show-environment` e
  /etc/environment.d/10-tushios-llvmpipe.conf). Quindi il fix
  bisezione ISO7 (installato, 3/3 >=10 min) **non basta in live
  ISO8**: crash JIT llvmpipe anche serializzato, o delta ISO8
  (mesa/kwin bump, vulkan-swrast/lavapipe presente, skel kwin)
  riapre il percorso. Coredump kwin assenti in coredumpctl
  (solo ksplashqml/kded6/kactivitymanagerd SIGABRT "no Qt platform
  plugin" a sessione morta): stack kwin non disponibile da core.
- Greeter SDDM IT PASS stabile: indicatore tastiera **IT**,
  Plasma Wayland, ora CET corretta; CPU greeter **2,1%** lifetime
  a elapsed 284 s, RSS ~103 MiB (checks-live.txt): fix software
  confermato. ksplash CPU in sessione viva non misurabile
  (muore con kwin; drop-in software presente).
- Autotest live (tty3, post-morte sessione): **33 PASS, 3 FAIL,
  3 WARN, 17 SKIP** (autotest-live.log), identico a ISO6/ISO7.
  FAIL BOOT-03 (plasmashell assente), BOOT-04 (3x
  drkonqi-coredump-processor failed), SVC-05 (PipeWire inactive):
  conseguenza morte sessione. WARN noti SVC-04, SKEL-03, SKEL-04.
- `systemctl --failed`: solo i 3 drkonqi sopra; user: 0.
  ss: nessun listen. Firstboot: stamp firstboot/flathub presenti,
  servizio exited SUCCESS (non piu' attivo in parallelo a regime).
- Vulkan: ICD `lvp_icd.json` presente, `vulkaninfo` rc=0,
  device **llvmpipe (LLVM 23.1.7)** lavapipe; kwin resta
  OpenGL/llvmpipe (journal backend drm, probing radv/vdrm fail).
- Coredump cap effettiva: Storage=external, Compress=yes,
  ProcessSizeMax=1G, ExternalSizeMax=256M, **MaxUse=512M**
  (systemd-analyze cat-config, diag-live.txt).
- Lock screen live: `kscreenlockerrc` Autolock=false, Timeout=0,
  LockOnResume=false: in live non si riproduce per config.
  La lock nera/lenta in bisezione era su installato (default
  Plasma, timeout ~5 min): impatto UX installato in TCG/VM
  software-rendering; su hardware atteso normale, non dimostrato.
  Fix banale proposto (non applicato): valutare Timeout piu'
  lungo / lock senza blur su fallback software, solo con evidenza
  installato ISO8.

## NON dimostrato (fin qui)

Desktop/Start/welcome live, stabilita' >=10 min, pagine
Calamares, installato, BIOS. Prossimo passo in questa run:
variabile singola in guest (KWIN_DISABLE_VULKAN=1) e/o
installato host-side ISO8 per distinguere live vs delta ISO8.

## A/B una variabile in guest live (2026-12-20 pomeriggio)

Baseline live ISO8: kwin SIGSEGV ciclo ~10 s, thread llvmpipe-0,
LP_NUM_THREADS=1 in user show-environment (H-A improbabile).
- Var1 `KWIN_DISABLE_VULKAN=1` (environment.d utente, journal
  "KWIN environment variables: QList(KWIN_DISABLE_VULKAN=1)"):
  **FAIL**, crash 14:53:46 CET e restart 1-4 (diag-var1.txt).
  H-B lavapipe come causa unica: **morta** in questa forma.
- Var2 `KWIN_DRM_NO_DIRECT_SCANOUT=1`: **FAIL**, 3 crash
  (diag-var2.txt), ritorno greeter ~6 min.
- Var3 `GALLIUM_NOSSE=1`: **FAIL**, greeter a 2 min
  (shot-18-var3-2min).
- B1 tutti effetti off (26 Enabled=false verificati a schermo
  shot-25-var4set, LP=1 attivo): login in corso, poller environ
  kwin attivo; esito da registrare. Nota: primo tentativo B1
  invalidato da digitazione fusa su tty3 (var4.sh mai eseguito,
  shot-24-now), rifatto e verificato VAR4-SET.
- **Sessione baseline sopravvissuta >=10 min**: login ~15:09 CET
  (effetti ancora on all'avvio; B1 applicato a sessione viva
  15:17), kwin pid **4966** etimes 578 s a 15:20 CET,
  plasmashell pid 5082 vivo, 2 thread llvmpipe-0
  (diag-var4.txt, kwin-env-var4.txt poller pid costante).
  Schermo nero 15:13-15:21 = VT3/DRM master sottratto dai miei
  switch (journal EACCESS output layer), non crash.
  **Welcome live raggiunta** shot-31-sess 15:22 CET: "Benvenuto
  in TushiOS", SESSIONE LIVE, scheda Wi-Fi e rete, kernel
  6.18.68-2-lts, RAM 2.8 GiB; sfondo nero (output placeholder
  post VT-switch), dialogo "Installazione gia' aperta".
  Interpretazione: crash kwin live ISO8 intermittente
  carico/timing startup, LP riduce ma non elimina; una sessione
  su 6 login ha superato 10 min. Non e' PASS affidabile.
- Run2 live 14:27:38 UTC (host up 1:52, load ~12): GRUB/Plymouth
  di nuovo, sessione autologin schermo nero+cursore a 7 min
  (shot-35..38), esito in corso. A/B pronti: softpipe,
  glFinish present, no-triple-buffering (criterio PASS >=3 login
  >=10 min, baseline 1/6).
- Run2 uccisa da reboot host ~14:39 UTC (up 2:01, QEMU/OVMF da
  reinstallare via apt replay): sessione autologin nera fino a
  13 min, "Display output is not active" dopo switch VT
  (shot-39..42), nessun discriminante A/B ancora. Rilancio in
  finestra fresca appena QEMU ripristinato.
- A/B softpipe login1: GALLIUM_DRIVER=softpipe verificato
  (shot-56), login 15:04:23 UTC, schermo nero continuo
  2-17 min (shot-58..66), niente greeter ne' desktop, poller
  pid mai caricato, tty3 non raggiungibile: sessione appesa/
  lentissima, NON PASS utilizzabile (discriminante: niente
  crash-loop visibile, ma niente desktop). Reset VM per
  glFinish.
