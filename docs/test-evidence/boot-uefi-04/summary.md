Autotest TushiOS — modo live, utente tushios, kernel 6.18.68-2-lts, 2026-12-20T00:50:16+01:00

| ID | Esito | Controllo | Evidenza |
|---|---|---|---|
| BOOT-01 | PASS | target di default | get-default=graphical.target |
| BOOT-02 | PASS | graphical.target raggiunto | is-active=active |
| BOOT-03 | PASS | sessione Plasma utente | plasmashell attivo per tushios, kwin_wayland |
| BOOT-04 | PASS | nessuna unita' systemd fallita | systemctl --failed: 0 unita' |
| BOOT-05 | PASS | kernel linux-lts | uname -r=6.18.68-2-lts |
| BOOT-06 | PASS | tempo boot registrato | Startup finished in 20.701s (kernel) + 3min 5.569s (userspace) = 3min 26.270s |
| SYS-01 | PASS | os-release TushiOS | ID=tushios PRETTY_NAME=TushiOS 0.1-alpha |
| SYS-02 | PASS | locale italiano | LANG=it_IT.UTF-8, it_IT.UTF-8 generata |
| SYS-03 | PASS | tastiera IT e fuso Europe/Rome | KEYMAP=it TZ=Europe/Rome |
| PERF-01 | PASS | RAM a riposo | usata=1356MiB disponibile=1536MiB totale=2893MiB |
| PERF-02 | PASS | zram attiva e dimensionata | zram0=1446MiB attesi~1446MiB algo=zstd swap: /dev/zram0 partition 1.4G 100 |
| SVC-01 | PASS | servizio SDDM | sddm.service active/enabled |
| SVC-01b | PASS | tema SDDM TushiOS | Current=tushios in /etc/sddm.conf.d |
| SVC-02 | PASS | servizio NetworkManager | NetworkManager.service active/enabled |
| SVC-02b | PASS | rete connessa | nmcli=connected (site only):limited indirizzi: enp0s2           UP             10.0.2.15/24 fec0::95c1:d679:f02d:6318/64 fe80::aeb1:d036:23ed:3e61/64 ; |
| SVC-03 | PASS | servizio ufw | ufw.service active/enabled |
| SVC-03b | PASS | regole ufw | Status: active; Default: deny (incoming), allow (outgoing), disabled (routed) |
| SVC-04 | WARN | servizio Bluetooth | bluetooth enabled ma is-active=inactive e nessun adattatore hci (normale in QEMU senza device BT; verificare su hardware) |
| SVC-05 | PASS | PipeWire/WirePlumber utente | pipewire/wireplumber/pipewire-pulse active per tushios |
| SVC-05b | PASS | server audio PipeWire | Server Name: PulseAudio (on PipeWire 1.6.12) |
| SVC-06 | PASS | remote Flathub | system: flathub	https://dl.flathub.org/repo/ |
| USER-01 | PASS | utente tushios | uid=1000 shell=/bin/bash home=/home/tushios |
| USER-02 | PASS | gruppi utente | tushios in: tushios wheel network video audio storage power autologin |
| USER-03 | PASS | sudo utente (live NOPASSWD) | sudo -n true come tushios: ok |
| SKEL-01 | PASS | skel applicato (file chiave) | presenti in /home/tushios: .config/plasma-org.kde.plasma.desktop-appletsrc .config/kdeglobals .config/baloofilerc .config/mimeapps.list .config/user-dirs.dirs .config/autostart/tushios-welcome.desktop |
| SKEL-02 | PASS | wallpaper TushiOS | Image=file:///usr/share/backgrounds/tushios/default.png (file presente) |
| SKEL-03 | WARN | pannello Windows 11 (config) | widget presenti ma location=? (atteso 4=basso; utente puo' averlo spostato) |
| SKEL-04 | WARN | tema BreezeLight + icone Papirus | kdeglobals senza Theme=Papirus/ColorScheme=BreezeLight (skel non applicato o tema cambiato) |
| APP-01 | PASS | Firefox presente | binario=/usr/bin/firefox launcher=firefox.desktop |
| APP-02 | PASS | LibreOffice presente | binario=/usr/bin/soffice launcher=libreoffice-startcenter.desktop |
| APP-03 | PASS | VLC presente | binario=/usr/bin/vlc launcher=vlc.desktop |
| APP-04 | PASS | GIMP presente | binario=/usr/bin/gimp launcher=gimp.desktop |
| APP-05 | PASS | Discover presente | binario=/usr/bin/plasma-discover launcher=org.kde.discover.desktop |
| APP-06 | PASS | Calamares presente (live) | binario=/usr/bin/calamares launcher=calamares.desktop |
| APP-07 | PASS | tushios-welcome --check | rc=0: tushios-welcome 0.2.0 |
| APP-08 | PASS | tushios-update --dry-run | rc=0: 2026-12-20 00:52:27 [INFO] [dry-run] Piano di aggiornamento (nessuna modifica verrà fatta): |
| LIVE-01 | PASS | marcatore sessione live | /run/archiso presente |
| LIVE-02 | PASS | autologin live SDDM | User=tushios Session=plasma |
| LIVE-03 | PASS | launcher installer sul desktop | /home/tushios/Desktop/installa-tushios.desktop presente, Exec verso calamares |
| INST-01 | SKIP | filesystem radice installato | modalita' live |
| INST-02 | SKIP | subvolumi Btrfs | modalita' live |
| INST-03 | SKIP | config snapper root | modalita' live |
| INST-04 | SKIP | GRUB e voci snapshot | modalita' live |
| INST-05 | SKIP | fstab e partizioni | modalita' live |
| INST-06 | SKIP | niente autologin / residui live | modalita' live |

**Risultato: PASS** — PASS 36, FAIL 0, WARN 3, SKIP 6, durata autotest 137s
