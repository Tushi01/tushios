# Run boot-bios-02 — 2026-12-19 22:37–23:08 CET (seconda ISO)

Stessa ISO e config guest della run UEFI (3072 MB file-backed, smp 2,
vga virtio, TCG, nessun disco), firmware **BIOS/SeaBIOS** (syslinux).
Chiusura pulita a t+1823 s, nessun QEMU orfano, RAM file-backed
cancellata. Diagnosi via Konsole + script HTTP host, output su seriale.

## Tempi e idle (TCG)

| t+ | Evento |
|---|---|
| 4 s | Menu syslinux con splash (`shot-0004s.png`) |
| 40–180 s | `ERROR: device '' not found. Skipping fsck.` come in UEFI |
| 300–420 s | Nero con cursore |
| **540 s** | **Welcome su sfondo nero, nessun pannello** (`shot-0540s.png`) |
| 540–1200 s | **Idle totale, nessun input: screenshot a 600/720/840/960/1080/1200 s identici (stesso md5), niente lock, niente blank** (`shot-1200s.png`) |
| ~1350 s | Konsole, diagnosi |
| ~1750 s | Logout qdbus6 → greeter SDDM (`shot-sddm2.png`) |

## Giudizio

- **Syslinux (B-03 parziale)**: splash con wallpaper TushiOS, menu in
  italiano senza mojibake ("Avvia TushiOS - prova e installa", "Grafica
  sicura (nomodeset)", "Test memoria RAM (Memtest86+)", "Riavvia",
  "Spegni"), aiuto "Premi [Tab] per modificare le opzioni di avvio"
  intero e in italiano. **Ma il countdown è ancora in inglese**:
  "Automatic boot in 9 seconds..." a schermo e in seriale.
- **Desktop**: identico alla run UEFI (welcome su nero, niente
  pannello/wallpaper/icone) e stessa causa nel journal:
  `Aborting shell load: The activity manager daemon (kactivitymanagerd)
  is not running.` Non dipende dal firmware.
- **Lock live (B-05 PASS)**: 660 s di idle senza input dopo il desktop,
  nessun lock/blank/sospensione. Config kscreenlockerrc/powerdevilrc
  live verificate in guest nella run UEFI.
- **SDDM (B-06 PASS)**: greeter tema TushiOS curato (wallpaper, logo,
  card login, Accedi/Sospendi/Riavvia/Spegni) e data in italiano:
  **"Sabato 19 dicembre"**, ora 23:08.
- Diagnosi: `systemctl --failed` 0 unità; launcher installer
  -rw-r--r-- non eseguibile come in UEFI; regola polkit live presente
  (`/etc/polkit-1/rules.d/49-tushios-live.rules`), sessione
  Active=yes/Remote=no, ma in UEFI pkexec ha comunque chiesto la
  password e `pkaction` dice che l'action id
  `com.github.calamares.calamares.pkexec.run` non esiste in guest
  (quindi si passa dal fallback `org.freedesktop.policykit.exec`).
