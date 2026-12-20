# NOTE run ISO5 install-20 (agente VM, 2026-12-20 notte)

ISO: tushios-2026.12.19-x86_64.iso SHA256 c97b456a...613 verificata, 2784280576 B, build 336bcba.
Host: MemAvailable ~1,4-1,9 GB (guest 3072 file-backed, paging), TCG, smp2.

## §1 Preflight PASS (SHA ok, disco vuoto 20G, QEMU 8.2.2, OVMF, 131G liberi; RAM WARN)
## §2 Boot live (1a VM, avvio 00:09:32 UTC)
- GRUB 00-boot-0010s PASS (bloom, IT, blu, countdown 8s)
- Plymouth 00-boot-0060s PASS; nero 180-360s atteso; welcome ~540s
- 01-desktop-welcome PASS (badge LIVE, Installa primaria, Wi-Fi e rete, no NVIDIA, kernel 6.18.68-2-lts)
- 02-desktop PASS (pannello centrato chiaro, no showdesktop scuro, icona Installa)
- 03-start PASS (avatar logo, TushiOS Live, Preferiti popolati, IT)
- §2.2 tastiera IT PASS: echo àèéìòù@@ in Konsole, nessun errore xkb visibile
- §2.3 vmchecks live iniziato: ufw regole KDE Connect 1714:1764 solo LAN privata (10 regole);
  is-enabled: sshd disabled, avahi disabled, cups disabled, cups.socket enabled,
  bluetooth enabled, systemd-resolved ENABLED (checklist attendeva disabled/masked: scarto da verificare),
  networkd masked; is-active: sshd/avahi inactive, cups active, bluetooth inactive.
- 00:23 UTC circa: HOST VM REBOOT (uptime azzerato), QEMU ucciso, disco intatto vuoto.
  Evidenze §2.1-2.2 committate e32636e in docs/test-evidence/boot-uefi-05/.
  QEMU/OVMF spariti col rootfs nuovo: ripristino apt in corso (replay intent).
- Da rifare su 2a VM: vmchecks live completo, autotest live, poi §3 Calamares.

## §2 completata su 2a VM (avvio 00:34:53 UTC, welcome ~600s, host RAM scarsa)
- vmchecks live (seriale): ss solo kdeconnect 1716+effimere, cupsd localhost:631,
  resolved 53/5353/5355; niente 22/445/515/6000/161. ufw active deny-in/allow-out,
  routed disabled, logging low, 10 regole KDE solo LAN privata. is-enabled:
  sshd/avahi/cups disabled, cups.socket+bluetooth enabled, resolved ENABLED
  (checklist attendeva disabled: scarto doc, resolved e' il resolver di design),
  networkd masked. bluetooth inactive, bluetoothctl show appeso >3,5min senza
  controller (ctrl-c) = WARN SVC-04. systemctl --failed 0, coredump nessuno.
  Locale it_IT, keymap it pc105, TZ Europe/Rome, zram 1,4G zstd.
- Autotest live: pass=36 fail=0 warn=3 skip=17 result=PASS (92s guest).
  WARN = SVC-04, SKEL-03, SKEL-04 (tutti noti). Seriale autotest non arrivato
  (summary a schermo + log guest); vmchecks su seriale invece ok.

## §3 Calamares (2a VM) — pagine completate, exec avviata 01:25:28 UTC
- P2 pkexec senza password, welcome IT, requisiti non mostrati (nessun blocco).
- Metodo: mouse tablet NON funzionante (click sempre su orologio/pannello,
  cursore fermo basso-destra; info mice: tablet absolute attivo) -> solo
  tastiera Tab+spc, frecce per radio. Key repeat TCG: username/password
  ridigitati lentamente (typeit 0.45s).
- P4 Europe/Rome IT PASS; P5 Italian/Default 105-key, nessun warning xkb
  (diagramma tasti senza etichette, cosmetico); P6 Cancellare disco,
  default No swap + btrfs, checkbox "Criptare il sistema" presente OFF,
  anteprima ESP 512MiB + Btrfs 19,5GiB PASS; P7 utenti: NESSUNA checkbox
  autologin visibile (B6 attendeva checkbox OFF: assente = non attivabile,
  verificare installato); P8 tester/tushios-pc/password ok; P9 riepilogo
  coerente (spaziatura testi "nuova512MiB" cosmetica); dialogo conferma IT.
- 18-install-inizio: 1% flag boot /dev/vda1, slideshow IT.
- Exec progresso: 1% 01:26, 7% 01:31 (207M), 9% 01:36 (310M), 10% 01:46 (1.1G),
  11% 01:56 (2.0G), 14% 02:06 (2.4G), 16% 02:16 (2.8G) unpackfs.
- 02:22 UTC circa: SECONDO host reboot, QEMU ucciso a ~57min exec, qcow2 3.0G
  parziale inutilizzabile. Run NON conclusiva per infrastruttura, non FAIL
  prodotto. Si riparte: dpkg cache, disco nuovo, pagine note, exec da capo.
- 3a VM 02:23 boot, Calamares chiuso accidentalmente da sequenza tasti a
  Partizioni (focus combo/alt-tab), rilanciato; stderr nohup: "Error loading
  new keyboard description" xkb Xwayland (non visibile in GUI), ERROR swap
  config old/new-style (default comunque No swap+btrfs).
- Exec ripartita 02:54:36 UTC su disco nuovo, stesse scelte.
- Exec 3b: 11% 03:19 (1.8G), 14% 03:34 (2.6G), 18% 03:49 (3.1G), 22% 04:04
  (3.4G), 29% 04:18 (3.4G). 04:20 circa TERZO host reboot, QEMU ucciso a
  ~87min exec. Pattern reboot host ~ogni 1,5-2h: exec TCG completa non
  sta in una finestra. Retry con RAM guest 2560 (meno paging) + renice -10.
- Exec ripartita 04:48 UTC circa, RAM guest 2560, renice negato.
- Exec 4a VM (RAM 2560): 582M +20m, 1.7G +40m, 2.4G +60m, 2.9G/16% +80m,
  3.1G a 06:19 UTC quando QUARTO host reboot uccide QEMU (~91min exec).
- Reboot host osservati: ~00:23, ~02:22, ~04:20, ~06:19 UTC = periodo ~2h.
  Boot live+pagile Calamares ~30min, exec TCG stimata >150min (unpackfs
  oltre 90min): installazione completa IMPOSSIBILE in una finestra host.
  Tre tentativi exec (57/87/91min) senza alcun errore Calamares osservato.
  Chiusura documentale: §4-§7 non eseguibili senza sistema installato.
