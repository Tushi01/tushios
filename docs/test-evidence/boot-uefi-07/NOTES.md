# NOTE run ISO7 live (boot-uefi-07, 2026-12-20)

ISO7 `tushios-2026.12.20-x86_64.iso` SHA256
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`
(verificata), 1073 pkg, fix greeter/ksplash software `ac0197e`.
QEMU UEFI OVMF, TCG, smp2, 3072 MiB file-backed, vga virtio,
disco qcow2 24G vuoto (command.txt). Boot 10:53:33 UTC.

## Esiti

- GRUB IT PASS (shot-01-boot), Plymouth TushiOS PASS
  (shot-03-now, ~2,5 min).
- **Fix greeter VERIFICATO**: dopo la morte della sessione
  autologin il greeter SDDM IT è rimasto vivo e stabile
  (shot-06-8min 12:01 CET, shot-10-greeter2 12:05 CET; indicatore
  tastiera **IT**, sessione Plasma Wayland, ora CET corretta).
  CPU greeter **4,7%** lifetime a elapsed 296 s, RSS 106 MiB
  (checks-live-prelogin.txt) e **4,1%**/102 MiB a elapsed 527 s
  nel secondo greeter (diag-live.txt): contro 169–183%/~340 MiB
  del backend GL ISO6. `GreeterEnvironment=QT_QUICK_BACKEND=software`
  presente in `20-tushios-theme.conf`; drop-in ksplash software
  presente. Nessun segfault greeter in tutta la run (~26 min).
- **Sessione Plasma live MUORE 2/2** (autologin e login GUI
  manuale vuoto alle 12:05 CET, schermo nero shot-11..14):
  `kwin_wayland` crash-loop da 11:57:52 CET (`KCrash ...
  crashRecursionCounter = 2`, restart count 1→4 in ~40 s,
  diag-live.txt), poi ksplash/kded6/kactivitymanagerd/plasmashell
  SIGABRT `no Qt platform plugin could be initialized` (socket
  Wayland sparito), sessione terminata, ritorno al greeter.
  Loop drkonqi/coredump con load guest 11–17. Desktop/Start/
  welcome/Calamares **NON raggiunti** in live ISO7.
  Nota: su disco installato ISO6 (bisezione T0/T4) la stessa
  sessione Wayland raggiungeva il desktop: il crash kwin live
  resta da isolare (differenze live: overlay cow, firstboot/
  flathub in parallelo — stamp firstboot/flathub presenti 11:56,
  `tushios-firstboot.service` ancora `active` a 12:20).
- Autotest live (tty3, pre-login GUI, autotest-live-prelogin.txt):
  **33 PASS, 3 FAIL, 3 WARN, 17 SKIP**, identico a ISO6.
  FAIL BOOT-03 (plasmashell assente), BOOT-04 (3x
  drkonqi-coredump-processor failed), SVC-05 (PipeWire inactive):
  tutti conseguenza della morte sessione. WARN noti SVC-04,
  SKEL-03, SKEL-04.
- `ss -tulnp` vuoto in checks (nessun listen), free guest
  543 MiB usati / 2349 disponibili a greeter.

## NON dimostrato

Desktop/Start/welcome live ≥10 min, ksplash CPU in sessione viva
(ksplash muore con kwin prima), pagine Calamares (checkbox
autologin OFF, Partizioni senza ERROR swap), autotest live con
sessione viva. Blocco: crash-loop kwin_wayland live, non il
greeter (fix software efficace). Prossimo passo suggerito:
bisezione live kwin (env KWIN / backend drm vs virtio, firstboot
in parallelo) o verifica su KVM/hardware dove il percorso
Mesa/virtio TCG non è in gioco.
