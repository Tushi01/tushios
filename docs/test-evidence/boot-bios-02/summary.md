# Summary autotest

Autotest completo eseguito nella run UEFI gemella (boot-uefi-02,
35 PASS / 0 FAIL / 4 WARN): stessa ISO e stessa config guest.
In questa run BIOS diagnostica mirata via Konsole su seriale
(vedi notes.md e serial.log): systemctl --failed 0 unità,
shell abort kactivitymanagerd come in UEFI, idle 660 s senza
lock/blank, greeter SDDM con data in italiano.
