# TushiOS — Report di test (scheletro da compilare con risultati veri)

> Stato: run 01 (prima ISO), 02 (seconda ISO) e **boot-uefi-03/bios-03
> (terza ISO, re-test B-01..B-10: desktop Win11 finalmente visto,
> B-01..B-10 PASS)** registrate. Esiti §4-§5 aggiornati alla run 03
> dove indicato. Questo file si
> compila solo con esiti reali: ogni PASS/FAIL deve rimandare a
> un'evidenza in `docs/test-evidence/<run>/` (vedi il README lì) o a
> uno screenshot. Niente esiti a memoria, niente PASS senza evidenza.
>
> **ISO4 (2026-12-20 notte): buildata e verificata nel contenuto**
> (SHA256 `9dcc5f7fb790791b89801a97349c9be1b4aa1989f3ac05749ecab99f52ac3e19`,
> 2,6 GiB, 1059 pacchetti, Plymouth in initramfs; evidenze
> `test-evidence/build/rebuild-4/`). Boot test e installazione completa
> **in corso**: nessuna riga di run ISO4 è ancora registrata qui sotto e
> nessun esito ISO3 va letto come esito ISO4.
>
> Riferimenti: piano e matrice in `docs/TEST-PLAN.md`, limiti host
> QEMU/TCG in `docs/QEMU-HOST.md`, harness in `scripts/autotest/`
> (metodo di iniezione e lettura risultati nel suo README).

## 1. Come compilare

1. Per ogni run: crea `docs/test-evidence/<data>_<matrice>_<modo>_<firmware>/`
   con `serial.log`, output del parser (`summary.md`), screenshot,
   `command.txt` e SHA256 dell'ISO.
2. Aggiungi una riga alla tabella run (§3) e compila le tabelle §4–§6
   per quella run (una copia delle tabelle per run, o colonna per run
   se le run sono poche: dichiarare la scelta nella prima run).
3. Esiti ammessi: `PASS`, `FAIL`, `WARN` (con motivazione), `SKIP`
   (non applicabile), `BLOCCATO` (prerequisito mancante, dire quale),
   `NON ESEGUIBILE` (es. audio senza device in VM). Mai lasciare
   bianco un controllo eseguito; bianco = non ancora eseguito.
4. I FAIL aprono una riga in §7 (bug) con gravità e riferimento.
5. Tempi/RAM solo con contesto: accel (TCG/KVM), RAM guest, carico
   host. In TCG i tempi di boot **non** sono prestazioni reali.

## 2. Contesto host e limiti noti (da QEMU-HOST.md)

- Host: Ubuntu 24.04, 4 vCPU, ~8 GiB RAM totali, **niente `/dev/kvm`**:
  emulazione TCG ~400 MIPS/vCPU, boot al desktop plausibilmente
  5–20+ minuti. Non dichiarare boot fallito prima di ~10 min a
  macchina scarica.
- Matrice TEST-PLAN §1 su questo host: M1/M3/M5 (4 GB) solo con
  `MemAvailable` host ≥ ~4,7 GB; **M2/M4 (8 GB) non eseguibili qui** —
  servono altro host o deroga scritta nei criteri di uscita (§8).
- QEMU 8.2.2, OVMF 2024.02 (pflash 4M, VARS copiata per-run), SeaBIOS
  1.16.3, `-vga std` (qxl non disponibile; provare `VGA=virtio` se
  KWin/Wayland è nero/lento).
- Seriale: senza `console=ttyS0,115200n8` nella voce di boot di test
  il `serial.log` resta vuoto anche a boot riuscito — non è un FAIL.

## 3. Run eseguite

| Run | Data | ISO (nome + SHA256) | Matrice | Firmware/RAM/disco | Accel | Modo | Tester | Evidenze | Esito autotest |
|---|---|---|---|---|---|---|---|---|---|
| boot-uefi-01 | 2026-12-19 20:34 CET | tushios-2026.12.19-x86_64.iso `ffed2516…ff7c` | — (3072 MB, non M1 4 GB) | UEFI OVMF/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente boot test | `test-evidence/boot-uefi-01/` | autotest non presente (parser exit 2); desktop+welcome a t+420 s, desktop rotto B-01 |
| boot-bios-01 | 2026-12-19 21:03 CET | stessa ISO | — (3072 MB) | BIOS SeaBIOS/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente boot test | `test-evidence/boot-bios-01/` | autotest non presente; desktop+welcome a t+360 s, greeter SDDM dopo logout |
| boot-uefi-02 | 2026-12-19 21:40 CET | tushios-2026.12.19-x86_64.iso `256132af…b5fa` (2a build, HEAD 6cbf450) | — (3072 MB) | UEFI OVMF/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente re-test | `test-evidence/boot-uefi-02/` | **autotest iniettato via NAT: 35 PASS, 0 FAIL, 4 WARN**; GRUB tema ok, welcome t+540 s su desktop nero senza pannello (B-01 causa nuova) |
| boot-uefi-03 | 2026-12-19 23:41 CET | tushios-2026.12.19-x86_64.iso `9e205338…755c` (3a build, HEAD 25d3f5a) | — (3072 MB) | UEFI OVMF/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente re-test 3 | `test-evidence/boot-uefi-03/` | **autotest via NAT: 36 PASS, 0 FAIL, 3 WARN**; desktop Win11 centrato+Start+Calamares senza password, B-01..B-10 PASS |
| boot-bios-03 | 2026-12-20 00:06 CET | stessa ISO 3a build | — (3072 MB) | BIOS SeaBIOS/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente re-test 3 | `test-evidence/boot-bios-03/` | syslinux countdown italiano, desktop completo t+~570 s |
| boot-bios-02 | 2026-12-19 22:37 CET | stessa ISO 2a build | — (3072 MB) | BIOS SeaBIOS/3072 MB/nessun disco, vga virtio | TCG tb-size=256 | live | subagente re-test | `test-evidence/boot-bios-02/` | syslinux splash ok (countdown inglese), welcome t+540 s, idle 660 s senza lock/blank, greeter SDDM data italiana |
| build-iso4 (non è una run) | 2026-12-20 ~00:32 CET | tushios-2026.12.19-x86_64.iso `9dcc5f7f…3e19` (4a build) | — | — | — | verifica contenuto | subagente rebuild-4 | `test-evidence/build/rebuild-4/` | 1059 pacchetti, Plymouth in initramfs, LUKS luks1 in partition.conf; **boot/installazione in corso, nessun esito runtime** |

## 4. Controlli automatici (autotest in VM)

Criterio = quando l'harness stampa PASS. La colonna Esito si compila
dal `summary.md` del parser, non a mano. ID TEST-PLAN = test del piano
che il controllo copre (parzialmente: vedi note).

### 4.1 Boot e sistema

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| BOOT-01 | Target di default | `get-default` = `graphical.target` | T-LIVE-01 | | |
| BOOT-02 | graphical.target raggiunto | `is-active graphical.target` = active dopo `--wait` | T-LIVE-01, T-INS-01 | PASS | sessione desktop+welcome raggiunta in entrambe le run (UEFI t+420 s, BIOS t+360 s, TCG) |
| BOOT-03 | Sessione Plasma utente | `plasmashell` in esecuzione per l'utente (live: obbligatorio; installato prima del login: WARN) | T-LIVE-01/02 | PASS (run 03) | shell caricata e renderizzata (wallpaper/pannello/Start), nessun "Aborting shell load" nel journal; run 02 era FAIL (B-01) |
| BOOT-04 | Unità systemd fallite | `systemctl --failed` vuoto (allowlist documentata = WARN) | T-LIVE-01, T-INS-04 | PASS (run 02) | 0 unità fallite in UEFI e BIOS (autotest + diagnosi); run 01 era FAIL networkd-wait-online |
| BOOT-05 | Kernel LTS | `uname -r` con suffisso `-lts` | T-UPD-06 | PASS | `6.18.68-2-lts` (welcome + uname in serial.log) |
| BOOT-06 | Tempo di boot | `systemd-analyze time` registrato (nessuna soglia in TCG) | T-PERF-01 | WARN | TCG 3072 MB: welcome a 360-420 s; nessun valore systemd-analyze raccolto, tempi non reali |
| SYS-01 | os-release | `ID=tushios` in `/etc/os-release` | — | PASS | `ID=tushios`, PRETTY_NAME "TushiOS 0.1-alpha" (commenti interni QA nel file: B-08) |
| SYS-02 | Locale italiano | `LANG=it_IT.UTF-8` e locale generata | T-INS-07 | WARN | UI desktop/welcome/Konsole in italiano, ma data greeter SDDM in inglese ("Saturday 19 December"): B-06 |
| SYS-03 | Tastiera/fuso default | `KEYMAP=it`, TZ `Europe/Rome` (diverso = WARN) | T-INS-07 | PASS | tastiera italiana verificata digitando in Konsole; orologio Europe/Rome corretto |

### 4.2 Servizi e rete

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| SVC-01 | SDDM | `sddm.service` active+enabled | T-LIVE-09 | PASS | autologin live + greeter dopo logout (run BIOS) |
| SVC-01b | Tema SDDM | `Current=tushios` | T-LIVE-09 | PASS | tema TushiOS visivo nel greeter, `shot-sddm1.png` (config non letta) |
| SVC-02 | NetworkManager | active+enabled | T-LIVE-04 | | |
| SVC-02b | Rete connessa | `nmcli` full/limited (offline dichiarato = WARN) | T-LIVE-04, T-INS-08 | PASS | enp0s2 UP 10.0.2.15/24 NAT; ma vedi BOOT-04 networkd-wait-online |
| SVC-03 | Servizio ufw | active+enabled | T-LIVE-06 | | |
| SVC-03b | Regole ufw | `Status: active`, deny incoming / allow outgoing | T-LIVE-06, T-INS-04 | | riga `Default:` registrata |
| SVC-04 | Bluetooth | active; senza adattatore hci in VM: enabled+inattivo = WARN motivato | §7 piano (hardware) | WARN | journal: `org.bluez` unknown unit in VM senza adattatore (atteso in VM) |
| SVC-05 | PipeWire+WirePlumber utente | unità `--user` active per l'utente target | T-LIVE-03 | WARN | pipewire/wireplumber avviati, errori RTKit ServiceUnknown nel journal |
| SVC-05b | Server audio | `pactl info` dichiara PipeWire | T-LIVE-03 | | audio udibile resta test manuale |
| SVC-06 | Remote Flathub | remote di sistema `flathub` → flathub.org | T-LIVE-05 | | se FAIL: log `tushios-flathub.service` |

### 4.3 Utente, skel, desktop

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| USER-01 | Utente target | esiste, uid/shell/home coerenti (live: `tushios` uid 1000) | T-LIVE-10 | PASS | utente live `tushios`, home e sessione Plasma |
| USER-02 | Gruppi | live: wheel video audio storage network power autologin; installato: almeno wheel | T-LIVE-10, T-INS-04 | | |
| USER-03 | sudo | live: NOPASSWD funziona; installato: password richiesta e nessun sudoers live residuo | T-LIVE-10, T-INS-04 | PASS | sudo NOPASSWD in live verificato (diagnosi su seriale) |
| SKEL-01 | File chiave skel in home | appletsrc, kdeglobals, baloofilerc, mimeapps.list, user-dirs, autostart welcome presenti | T-LIVE-02, T-INS-01 | | |
| SKEL-02 | Wallpaper | `Image=` punta a asset tushios esistente | T-LIVE-02 | Resa desktop Win11 (pannello centrato, Start, tray, icone) | PASS (run 03) | wallpaper, pannello flottante centrato, Start italiano con Super, tray+orologio, icona installer; appunti: Preferiti Start vuoto, popup Start spostato a sinistra, icona Dolphin generica (notes boot-uefi-03) |
| SKEL-03 | Pannello Win11 (config) | panel+kickoff+icontasks+systemtray+digitalclock, `location=4` | T-LIVE-02 | Resa desktop Win11 (pannello centrato, Start, tray, icone) | PASS (run 03) | wallpaper, pannello flottante centrato, Start italiano con Super, tray+orologio, icona installer; appunti: Preferiti Start vuoto, popup Start spostato a sinistra, icona Dolphin generica (notes boot-uefi-03) |
| SKEL-04 | Tema/icone | BreezeLight + Papirus in kdeglobals (diverso = WARN) | T-LIVE-02 | Resa desktop Win11 (pannello centrato, Start, tray, icone) | PASS (run 03) | wallpaper, pannello flottante centrato, Start italiano con Super, tray+orologio, icona installer; appunti: Preferiti Start vuoto, popup Start spostato a sinistra, icona Dolphin generica (notes boot-uefi-03) |

### 4.4 Applicazioni

Presenza = binario + launcher. L'apertura reale delle GUI è T-LIVE-08
manuale con screenshot (§5): in TCG avviarle tutte per prova costa
minuti e crea profili, l'harness non lo fa di proposito.

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| APP-01 | Firefox | binario + launcher | T-LIVE-08 | | versione da `pacman -Q` nelle evidenze |
| APP-02 | LibreOffice | `soffice` + launcher | T-LIVE-08 | | formato .docx predefinito: test manuale |
| APP-03 | VLC | binario + launcher | T-LIVE-08 | | |
| APP-04 | GIMP | binario + launcher | T-LIVE-08 | | |
| APP-05 | Discover | `plasma-discover` + launcher | T-LIVE-05 | | ricerca/installazione Flatpak: manuale |
| APP-06 | Calamares | presente in live; **assente** su installato | T-LIVE-10, T-INS-04 | | |
| APP-07 | `tushios-welcome --check` | exit 0 | — | PASS | welcome si apre da sola in live, UI italiana completa (check CLI non eseguito) |
| APP-08 | `tushios-update --dry-run` | exit 0, nessun privilegio richiesto | T-UPD-01 (parziale) | | output completo nelle evidenze |

### 4.5 Prestazioni e memoria

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| PERF-01 | RAM a riposo | `free` usata ≤ 2048 MiB (WARN oltre, FAIL oltre 3200 MiB; app chiuse) | T-PERF-02 | PASS | guest 2893 MB totali, usati 1216 MB con welcome+Konsole aperti, disponibili 1677 MB |
| PERF-02 | zram | `/dev/zram0` swap attiva, dimensione ≈ min(RAM/2, 4 GiB) ±15%, algoritmo zstd | T-LIVE-07 | PASS | zram0 zstd 1,4 GB attiva su guest 3072 MB |

### 4.6 Solo live

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| LIVE-01 | Marcatore archiso | `/run/archiso` presente | T-LIVE-01 | PASS | /run/archiso/bootmnt e cowspace 2,0 GB (30 MB usati) da df |
| LIVE-02 | Autologin SDDM live | `User=tushios`, `Session=plasma` | T-LIVE-09/10 | PASS | autologin tushios/plasma in entrambe le run, greeter mai visto al boot |
| LIVE-03 | Launcher installer | `~/Desktop/installa-tushios.desktop` presente → Calamares | T-LIVE-10 | PASS (run 03) | presente, eseguibile -rwxr-xr-x, Icon=tushios senza badge, `pkexec calamares` senza password |

### 4.7 Solo installato (post-Calamares, riavvio da disco)

| ID | Controllo | Criterio PASS | TEST-PLAN | Esito | Evidenza/note |
|---|---|---|---|---|---|
| INST-01 | Radice Btrfs | fstype btrfs, `subvol=@` (ext4/xfs = WARN, alternativa spec) | T-INS-01/02/06 | | |
| INST-02 | Subvolumi | `@ @home @snapshots` presenti, `/home` e `/.snapshots` montati dai subvolumi giusti (`@var_log` raccomandato) | T-INS-06 | | output `btrfs subvolume list` se FAIL |
| INST-03 | Snapper | config `root` presente, `snapper -c root list` ok | T-UPD-02 | | numero snapshot registrato |
| INST-04 | GRUB + snapshot | grub.cfg con menuentry/root=/subvol=@ e voci snapshot (prima del primo snapshot: WARN atteso, rieseguire dopo) | T-UPD-03 | | screenshot menu GRUB con snapshot |
| INST-04b | ESP (UEFI) | `/boot/efi` vfat montata | T-INS-01/06 | | BIOS: non applicabile |
| INST-05 | fstab | voci subvol `@ @home @snapshots` | T-INS-06 | | |
| INST-06 | Niente autologin/residui live | nessun `[Autologin] User=`, nessun launcher installer, nessun account live residuo | T-INS-04 | | aggiungere al controllo: assenti `~/.config/kscreenlockerrc` e `~/.config/powerdevilrc` live-only (B-05/F3) in home e in `/etc/skel/.config/`, lock automatico ai default Plasma |
| INST-06b | Root bloccato | `passwd -S root` stato `L` | T-INS-04 | | |

## 5. Test manuali / screenshot (non coperti dall'harness)

Da TEST-PLAN: compilare per run con riferimento allo screenshot.

| ID piano | Test | Esito | Evidenza/note |
|---|---|---|---|
| T-LIVE-02 | Resa desktop Win11 (pannello centrato, Start, tray, icone) | PASS (run 03) | wallpaper, pannello flottante centrato, Start italiano con Super, tray+orologio, icona installer; appunti: Preferiti Start vuoto, popup Start spostato a sinistra, icona Dolphin generica (notes boot-uefi-03) |
| T-LIVE-03 | Audio udibile + volume da tray (serve device audio in VM) | | NON ESEGUIBILE senza `-audiodev` |
| T-LIVE-05 | Discover: cerca e installa una app Flatpak piccola | | |
| T-LIVE-08 | Apertura Firefox/LibreOffice (.docx default)/VLC/Dolphin/Kate/GIMP | WARN (run 02) | Dolphin (~70 s TCG, italiano) e Firefox (~180 s TCG, italiano) aperti da Konsole con screenshot; da pannello/Start non provabile (B-01); LibreOffice/VLC/Kate/GIMP non aperti |
| T-LIVE-09 | Logout → greeter SDDM tema TushiOS → rientro Wayland | PASS parziale (run 02) | logout e greeter tema TushiOS OK, data in italiano "Sabato 19 dicembre" (B-06 PASS); rientro non provato |
| T-LIVE-11 | Riavvio/spegnimento da menu senza hang | | tempi in TCG registrati |
| T-INS-01…09 | Scenari Calamares (sequenza, BIOS, offline, errori utente, dual-boot) | | una riga per scenario eseguito |
| T-UPD-01…06 | Update con snapshot pre/post, rollback da GRUB, interruzione rete, notifica | | snapshot list prima/dopo |
| T-PERF-03…06 | Carico tipico 4 GB, effetti, Baloo, peso ISO/disco | | validi solo KVM/hardware per i tempi |

## 6. Misure di prestazione registrate

| Run | Accel/RAM guest | Boot → desktop (cronometro) | `systemd-analyze` | RAM a riposo | Peso ISO | Disco post-install |
|---|---|---|---|---|---|---|
| boot-uefi-01 / boot-bios-01 | TCG / 3072 MB | welcome a 420 s / 360 s (desktop rotto) | non raccolto | 1216 MB usati (welcome+Konsole) | 2,6 GB | — (live) |
| boot-uefi-03 / boot-bios-03 | TCG / 3072 MB | desktop completo 480 s / ~570 s (GRUB dilatato da carico host in UEFI) | 2min 39s totali (autotest BOOT-06) | 1512 MiB usati, 1381 disponibili | 2,6 GB | — (live) |
| boot-uefi-02 / boot-bios-02 | TCG / 3072 MB | welcome a 540 s / 540 s (desktop nero, B-01) | 3min 30s totali (autotest BOOT-06) | 1238 MiB usati, 1655 disponibili | 2,6 GB | — (live) |

Regressione >20% tra build omogenee = bug (TEST-PLAN T-PERF-01).
Confronti TCG↔KVM o TCG↔hardware: vietati, annotare solo il contesto.

## 7. Bug aperti da queste run

| ID | Gravità | Titolo | Run/controllo | Stato | Riferimento |
|---|---|---|---|---|---|
| B-01 | **bloccante** | Desktop live rotto: applet error a tutto schermo, niente pannello/Start/wallpaper/icone. **Causa esatta (F1, 2026-12-19): il containment pannello dichiarava `plugin=org.kde.plasma.panel`, plugin inesistente** — il pannello Plasma 6.8 e' `org.kde.panel` (verificato: `contents/defaults` della shell e `org.kde.panel.so` in plasma-desktop 6.8.4; nessun `org.kde.plasma.panel.so`). Containment con plugin invalido = vista desktop con AppletError a tutto schermo (`error when loading applet ""`), pannello mai creato, desktop coperto. Errori secondari corretti: `extraItems` della tray nel gruppo sbagliato (`[Configuration][General]` invece di `[General]` sotto l'applet systemtray, struttura annidata Plasma 6.8 vista nel `serial.log`), wallpaper SVG senza `file://` (ora `file:///usr/share/backgrounds/tushios/default.png`), mancava `[ActionPlugins][1]` del pannello. Fix: appletsrc riscritto modellato su config reale Plasma 6 + layout template ufficiali estratti dai pacchetti 6.8.4 in cache; pannello basso `location=4`, spacer espandibili per centrare Start+icontasks (firefox/dolphin/discover/konsole), tray annidata, orologio, showdesktop. Validazione statica: parsing INI rigoroso, 16 plugin tutti esistenti nei pacchetti 6.8.4, id 1–17 univoci, AppletOrder coerente, tray=extraItems. **Da riverificare in VM dopo rebuild** (SKEL-02/03, T-LIVE-02): resa centrata, icona kickoff `tushios`, wallpaper, tray popolata | boot-uefi-01, boot-bios-01 / SKEL-02, SKEL-03, T-LIVE-02 | **PASS run 03 (UEFI+BIOS)**: desktop Win11 centrato renderizzato, nessun "Aborting shell load", wallpaper/activityId conservati. Residuo minore: primo avvio kactivitymanagerd da graphical-session-pre crasha (Qt wayland non ancora disponibile, coredump) e systemd lo riavvia; valutare After=kwin o togliere avvio precoce (notes boot-uefi-03). Storico run 02: applet error sparito e config pannello corretta in home, ma plasmashell abortisce il caricamento (`kactivitymanagerd is not running`, demone partito 4 s dopo) e resta a ~1 core senza renderizzare desktop/pannello/wallpaper/icone in UEFI+BIOS; restart manuale shell: ancora nero. Plasma riscrive containment desktop perdendo wallpaper Image=. Causa verificata nei pacchetti 6.8.4: nessuna unit vuole `plasma-kactivitymanagerd.service` (niente `[Install]`/Wants, solo attivazione D-Bus) e plasmashell non lo attiva, lo esige gia' attivo; in piu' la unit e' Type=simple nonostante `BusName=org.kde.ActivityManager`. Fix G1: drop-in plasmashell Wants+After kactivitymanagerd, drop-in kactivitymanagerd Type=dbus+TimeoutStartSec=300, symlink in graphical-session-pre.target.wants, attivita' pre-seedata stabile in skel (`kactivitymanagerdrc` + activityId coerente nel containment desktop, wallpaper non piu' perso alla riscrittura). Dettagli nota G1 §9. Riverifica VM: shell carica, pannello/wallpaper/icone visibili, layout Win11, nessun "Aborting shell load" nel journal | `test-evidence/boot-uefi-02/shot-desktop-stock.png`, `shot-start-super.png`, serial.log; run01: `test-evidence/boot-uefi-01/shot-show-desktop.png`, `shot-default-config-desktop2.png`, journal in `serial.log` (`error when loading applet ""`) |
| B-02 | media | GRUB UEFI senza tema e con tofu (bordi, "—"), footer inglese | boot-uefi-01 | **PASS run 03** (box GRUB 216px a misura delle 4 voci, screenshot boot-uefi-03) | tema gfxmenu `iso/grub/themes/tushios/` (wallpaper, font pf2 DejaVu subset, footer/countdown italiani), voci ASCII-safe, submenu Opzioni avanzate, timeout 10 s; sintassi ok con grub-script-check, placeholder intatti. mkarchiso 92 copia i non-.cfg di `iso/grub/` in `/boot/grub/` (verificato nel sorgente) |
| B-03 | media | Syslinux: "—" mojibake `ΓÇö`, aiuto tagliato e in inglese | boot-bios-01 | **PASS run 03** (countdown "Avvio automatico tra 6 secondi..." in italiano, shot boot-bios-03). Storico: splash/menu/aiuto italiani senza mojibake, countdown inglese perche' la direttiva usata (`MENU TIMEOUTMSG`) non esiste in syslinux 6.04 e veniva ignorata in silenzio; sostituita con `MENU AUTOBOOT Avvio automatico tra # second{o,i}...` (sintassi documentata, `#`=secondi, `{o,i}`=singolare/plurale) | menu solo ASCII, `splash.png` 640x480 navy, TABMSG/AUTOBOOT italiani, aiuto corto, layout 72+4 colonne, timeout 10 s |
| B-04 | media | Boot senza splash: nero lungo con errori visibili nonostante quiet (`ERROR: device '' not found. Skipping fsck.`, `[DEPEND] Kernel Core Pattern Register`) | entrambe | **PASS run 03** (nessun errore fsck in nessuno screenshot UEFI/BIOS, HOOKS live senza fsck verificati in ISO e in guest). Storico: [DEPEND] coredump sparito, ma `ERROR: device '' not found. Skipping fsck.` ancora a schermo t+50-180 s in UEFI+BIOS nonostante fsck.mode=skip in cmdline (non silenzia hook mkinitcpio). G3: hook `fsck` rimosso dagli HOOKS live (`etc/mkinitcpio.conf.d/tushios.conf`); installato intatto perche' postinstall passo 1c riscrive il drop-in con `... block filesystems fsck` prima di mkinitcpio -P (letto e verificato, non modificato). fsck.mode=skip resta in cmdline live per systemd-fsck. Nero lungo senza splash resta; Plymouth rinviato | cause: hook fsck mkinitcpio senza `root=` in live -> `fsck.mode=skip` solo live; coredumpd fallisce su overlay live -> drop-in `ConditionPathExists=!/run/archiso` (installato: attivo). Parametri identici GRUB/syslinux: `quiet loglevel=3 rd.udev.log_level=3 systemd.show_status=false vt.global_cursor_default=0`. Plymouth NON attivato: fuori pacchetti v0.1 per decisione coordinatore; attivazione = pacchetto `plymouth` + hook `plymouth` in mkinitcpio.conf.d + `splash` in cmdline + test VM dedicato |
| B-05 | media | Lock+blank automatici in sessione live dopo pochi minuti; password vuota non comunicata all'utente | boot-uefi-01 | **PASS run 02** (idle 660 s BIOS senza lock/blank) + residuo postinstall da verificare su installato (run 03 non ri-testata idle lunga) | `shot-0540s.png`, `shot-wake1.png`; fix e residuo obbligatorio in nota F3 §9: senza rimozione postinstall l'installato eredita niente autolock/blank/sospensione |
| B-06 | bassa | Data greeter SDDM in inglese ("Saturday 19 December") con UI altrimenti italiana | boot-bios-01 | **PASS run 02** ("Sabato 19 dicembre" nel greeter) | tema QML con `Qt.locale("it_IT")` esplicito + drop-in `sddm.service.d` Environment LANG/LANGUAGE it_IT |
| B-07 | media | `systemd-networkd-wait-online.service` failed (rete up via NAT): networkd e NetworkManager entrambi in gioco? | boot-uefi-01 / BOOT-04 | **PASS run 02** (0 unità fallite UEFI+BIOS) | si': `90-systemd.preset` abilita networkd+wait-online. Ora preset `/etc/systemd/system-preset/10-tushios.preset` disable + mask di networkd/wait-online (NM unico gestore; unmask per tornare indietro). Preset verificato con `systemctl --root preset --dry-run` |
| B-08 | bassa | Commenti interni QA in `/etc/os-release` visibili all'utente; icona launcher installer generica con badge "!" | boot-uefi-01 | **PASS run 03**: launcher -rwxr-xr-x senza badge "!" a desktop, os-release pulito in guest. Storico fix: commenti QA rimossi da `iso/airootfs/etc/os-release` (solo campi prodotto); launcher 755 via `file_permissions` in `iso/profiledef.sh` (`/etc/skel/Desktop/installa-tushios.desktop` 0:0:755, mkarchiso copiava airootfs a 644 ignorando il modo git) + `chmod 0755` in `tushios-firstboot` dopo copia skel/chown (copre home gia' esistenti). Icon=tushios gia' da F3 | `boot-uefi-02/serial.log`, `boot-uefi-02/notes.md` (-rw-r--r-- in guest); riverifica: `ls -l ~/Desktop/installa-tushios.desktop` = -rwxr-xr-x, badge "!" assente, `cat /etc/os-release` senza commenti |
| B-09 | bassa | `plasma-plasmashell.service`/`plasma-ksplash.service` start timeout al primo avvio in TCG (poi attivi): su PC lenti da 4 GB verificare TimeoutStartSec | boot-uefi-01 | **PASS run 03**: nessun start timeout nel journal utente (plasmashell/ksplash/powerdevil attivi entro i nuovi timeout anche in TCG) | drop-in user `TimeoutStartSec=300` plasmashell e ksplash, `180` powerdevil (`/etc/systemd/user/*.service.d/`) |

| B-10 | media | `pkexec calamares` in live chiede la password (vuota, non comunicata) nonostante regola 49-tushios-live.rules presente e sessione locale attiva; prompt con testo principale in inglese | boot-uefi-02 / LIVE-03 | **PASS run 03**: `pkexec calamares` senza nessuna password, prima pagina sidebar navy/titolo senza Calamares/niente avviso internet (shot-calamares2 boot-uefi-03). Causa esatta storica: action id sbagliato nella regola — la policy installata dal pacchetto calamares 3.4.3 (`/usr/share/polkit-1/actions/io.calamares.calamares.policy`, INSTALL_POLKIT=ON, presente in repo/ e nell'airootfs buildato) dichiara `io.calamares.calamares.pkexec.run` con annotazione `exec.path=/usr/bin/calamares` e `allow_active=auth_admin`; la regola concedeva solo il vecchio `com.github.calamares.calamares.pkexec.run`. pkexec quindi selezionava l'azione specifica io.calamares.* (messaggio inglese dello screenshot = `<message>` di quella policy) e il fallback `org.freedesktop.policykit.exec`/`lookup("program")` non scattava mai; subject (tushios+wheel, Active=yes/Remote=no), permessi regola (644 root:root, dir root:polkitd 750) e sintassi JS erano a posto. Fix: id io.calamares.* aggiunto alla regola (vecchio id tenuto per build pre-rinomina), fallback policykit.exec robusto (path assoluto o nome nudo per i soli programmi in elenco, lookup undefined/throw gestito, niente match per suffisso), guardia in `packages/calamares/PKGBUILD` che fa fallire la build se policy/action-id mancano o cambiano. Validazione: `node --check` ok, harness mock 15/15 (YES io.calamares/wheel/locale/attiva; NOT_HANDLED non-wheel, inattiva, remota, /tmp/calamares, pkexec generico) | `test-evidence/boot-uefi-02/shot-calamares2.png`, `boot-bios-02/serial.log` (regola e sessione), policy estratta da `repo/calamares-3.4.3-1-x86_64.pkg.tar.zst`; riverifica: `pkaction --action-id io.calamares.calamares.pkexec.run`, `pkexec calamares` senza prompt in live |

## 8. Criteri di uscita v0.1-alpha (da TEST-PLAN §8)

Compilare solo a run concluse; ogni casella rimanda a run/evidenze.

- [ ] T-LIVE-01/02 su M1–M4; T-LIVE-03…08 su M1
- [ ] T-INS-01 (UEFI/Btrfs) e T-INS-03 (BIOS); T-INS-04 senza regressioni
- [ ] T-INS-05 dual-boot simulato (variante dichiarata)
- [ ] T-UPD-01/02/03 almeno una volta (M2: **non eseguibile su questo
      host**, serve altro host o deroga scritta qui sotto)
- [ ] T-PERF-01…03 registrati su M1; ISO ≤ 3,5 GB o deroga motivata
- [ ] Nessun bug bloccante aperto; bug noti nelle note di rilascio
- [ ] SHA256 pubblicato; firma GPG o deroga esplicita
- [ ] Quickstart presente e coerente con l'ISO rilasciata

Deroghe: _nessuna registrata._

## 9. Note di run (testo libero, datato)

### 2026-12-19 — boot-uefi-01 e boot-bios-01 (prima ISO)

Prima ISO bootata davvero in QEMU (TCG, guest 3072 MB file-backed per
il vincolo RAM host, vga virtio, ISO stock senza autotest ne'
console seriale: parser exit 2 atteso). Entrambi i firmware arrivano
ad autologin SDDM, sessione Plasma e welcome in italiano (UEFI
t+420 s, BIOS t+360 s in TCG). Il desktop stock pero' e' rotto in
entrambe (B-01): la welcome ben fatta galleggia su un applet error,
senza pannello ne' wallpaper. Diagnosi in guest via Konsole/sendkey
con output su `/dev/ttyS0` (in `serial.log` della run UEFI): una sola
unita' systemd fallita, RAM/zram/rete a posto, e isolamento della
causa nell'appletsrc di skel (rimosso in guest -> desktop default
funzionante). Greeter SDDM tema TushiOS verificato dopo logout nella
run BIOS. Non provati in questo giro: guest 4096 MB pieno (RAM host),
Calamares/installazione, apertura app, audio, rientro da greeter,
menu Start (assente per B-01). Dettagli e tempi nelle `notes.md`
delle due cartelle evidenza.

### 2026-12-19 — F3: lock live (B-05) + icona installer (B-08/LIVE-03)

Fix applicato in skel, **non ancora riverificato in boot** (nessun PASS
dichiarato). Scelta: config in skel + rimozione nel postinstall
Calamares, perché la config è già nella home prima dell'avvio sessione
(firstboot copia skel prima di SDDM: effetto garantito, nessuna
incertezza di reload a sessione avviata come con un autostart
live-only) e il postinstall già rimuove i residui live con lo stesso
pattern (launcher installer passo 6, autologin/polkit passo 1b).

- Nuovo `iso/airootfs/etc/skel/.config/kscreenlockerrc`:
  `[Daemon] Autolock=false, LockOnResume=false, Timeout=0` ("Mai").
  Lock manuale resta possibile.
- Nuovo `iso/airootfs/etc/skel/.config/powerdevilrc` (Plasma 6;
  `powermanagementprofilesrc` era Plasma 5): per AC/Battery/LowBattery
  `DimDisplayWhenIdle=false`, `TurnOffDisplayWhenIdle=false`
  (timeout `-1` = mai) e `[…][SuspendAndShutdown] AutoSuspendAction=0`
  (niente sospensione da inattività). Coperchio, pulsante accensione e
  azione critica batteria scarica non toccati.
- `installa-tushios.desktop`: `Icon=tushios` (tushios-branding installa
  `/usr/share/icons/hicolor/scalable/apps/tushios.svg` + PNG 16–256;
  stessa icona della welcome, pacchetto in `packages.x86_64`), al posto
  di `system-software-install`. `Exec=pkexec calamares` confermato
  (regola polkit live concede `com.github.calamares.calamares.pkexec.run`
  e fallback pkexec su `/usr/bin/calamares`, senza password: tolto dal
  Comment il fuorviante "chiede la password"), `TryExec=calamares`,
  `Categories=System;`, `X-KDE-SubstituteUID=false`, Name/GenericName/
  Comment italiani, Keywords. Bit eseguibile preservato (755 in git).

**Residuo obbligatorio per il workstream calamares-config** (fuori
scope F3, senza questo l'installato eredita niente autolock/blank/
sospensione da skel): in `postinstall.sh` passo 6 aggiungere le due
righe `kscreenlockerrc`/`powerdevilrc` a entrambe le `rm -f` esistenti
(skel prima del `cp -rn`, home dopo: l'utente creato da Calamares può
averli già ricevuti da skel alla creazione):

```bash
rm -f /etc/skel/.config/autostart/installa-tushios.desktop \
      /etc/skel/Desktop/installa-tushios.desktop \
      /etc/skel/.config/kscreenlockerrc \
      /etc/skel/.config/powerdevilrc 2>/dev/null || true
# …e nel loop sulle home:
  rm -f "$home/.config/autostart/installa-tushios.desktop" \
        "$home/Desktop/installa-tushios.desktop" \
        "$home/.config/kscreenlockerrc" \
        "$home/.config/powerdevilrc" 2>/dev/null || true
```

Alternativa valutata e scartata per ora: meccanismo live-only in
`tushios-firstboot` (scrivere i due file nella home live solo se
`/run/archiso` esiste, dopo la copia skel e prima di SDDM) eviterebbe
il residuo postinstall, ma firstboot è fuori scope F3 e B-05 resterebbe
aperto fino a quel merge; se il coordinatore la preferisce, i file in
skel vanno rimossi contestualmente. I due file in skel portano un
commento "SOLO LIVE" con questo avviso.

Da verificare alla prossima run: (1) live ferma >10 min senza
lock/blank/sospensione; (2) icona installer = logo TushiOS e badge "!"
sparito — se il badge resta, è l'emblem KDE di .desktop non
autorizzato: controllare in guest `ls -l ~/Desktop/installa-tushios.desktop`
(bit eseguibile/proprietario; in git è 755, firstboot fa `cp -a` +
`chown -R`): se il bit si perde nell'ISO, fix fuori scope F3 =
`file_permissions` in `iso/profiledef.sh` per
`/etc/skel/Desktop/installa-tushios.desktop` (`0:0:755`) o `chmod +x`
in firstboot dopo la copia skel; (3) su installato, INST-06 esteso
come in §4.7 (niente file live-only, lock ai default).

### 2026-12-19 — workstream F2 polish boot (fix B-02/B-03/B-04/B-06/B-07/B-09)

Nessuna nuova run: fix applicati e validati staticamente, esiti da
riverificare alla prossima ISO (UEFI+BIOS). GRUB: tema gfxmenu
italiano con font pf2 propri (niente tofu/footer inglese), submenu
Opzioni avanzate, timeout 10 s. Syslinux: ASCII-only, splash navy,
aiuto/countdown italiani, layout non tagliato. Boot pulito: cause
rimosse alla radice (fsck.mode=skip solo live, coredump condizionato
a !/run/archiso, networkd disabilitato+mascherato a favore di
NetworkManager) piu' show_status=false e cursore VT off, parametri
identici nei due bootloader e allineati in etc/default/grub
(installato senza fsck.mode=skip). SDDM: data it_IT esplicita nel
tema + LANG nel servizio. Plasma: TimeoutStartSec 300/180 per PC
lenti. Plymouth resta spento per decisione coordinatore (fuori
pacchetti v0.1): passi di attivazione nella riga B-04. Validazioni:
grub-script-check ok su cfg con placeholder sostituiti, placeholder
mkarchiso intatti, parametri GRUB=syslinux (confronto automatico),
preset/mask/drop-in parsati da systemd-analyze/systemctl --root
dell'archroot, QML rivisto a vista (nessun qmllint disponibile).

### 2026-12-19 — re-test seconda ISO: boot-uefi-02 e boot-bios-02

Seconda ISO (SHA256 `256132af…b5fa`, verificato) bootata UEFI e BIOS
con lo stesso metodo della run 01. Autotest iniettato via NAT
(http.server host → curl in guest, output su seriale): **35 PASS,
0 FAIL, 4 WARN** (Bluetooth in VM, SKEL-02/03/04). Verdetti B-01..B-09
nella tabella §7: PASS B-02 (GRUB tema), B-05 (idle 660 s senza
lock/blank), B-06 (data SDDM italiana), B-07 (0 unità fallite);
PARZIALI B-03 (countdown syslinux inglese), B-04 (fsck error ancora
a schermo, coredump sparito), B-08 (icona ok ma .desktop non
eseguibile, commenti os-release), B-09 (ksplash/powerdevil timeout).
**B-01 resta bloccante con causa nuova**: niente applet error e config
pannello corretta in home, ma plasmashell abortisce il caricamento
perché kactivitymanagerd non è ancora attivo, resta a ~1 core e non
renderizza wallpaper/pannello/Start/tray/orologio/icone (UEFI e BIOS,
anche dopo restart manuale della shell); Plasma riscrive il
containment desktop perdendo il wallpaper. Il layout Win11 centrato
non è quindi mai stato visto. Nuovo B-10: pkexec calamares chiede la
password vuota in live. Dolphin e Firefox aperti da Konsole (italiano,
~70 s e ~180 s in TCG); Calamares prima pagina con branding italiano
(requisiti rossi attesi senza disco), chiuso senza installare.
Dettagli in `test-evidence/boot-uefi-02/notes.md` e
`boot-bios-02/notes.md`.

### 2026-12-19 — workstream G2: polkit (B-10) + launcher/os-release (B-08)

Nessuna nuova run: fix applicati e validati staticamente, esiti da
riverificare alla prossima ISO. B-10 causa esatta nella riga §7:
action id `io.calamares.calamares.pkexec.run` (policy del pacchetto
calamares 3.4.3, gia' nell'ISO) contro vecchio
`com.github.calamares...` nella regola live; non era un problema di
lookup/subject/permessi/sintassi. Residuo fuori scope G2: il commento
in `iso/airootfs/etc/skel/Desktop/installa-tushios.desktop` cita ancora
il vecchio action id (solo commento, Exec invariato) — da allineare
da chi tocca skel. B-08: os-release senza commenti QA, launcher 755
via profiledef + firstboot.

### 2026-12-19 — workstream G3 boot polish 2 (B-03/B-04, GRUB, Calamares)

Nessuna nuova run: fix statici da riverificare alla prossima ISO
(UEFI+BIOS+prima pagina installer). B-04: hook fsck fuori dalla
live, installato verificato con fsck via postinstall (vedi riga
B-04). B-03: countdown syslinux con `MENU AUTOBOOT` italiano
(TIMEOUTMSG inesistente, vedi riga B-03). GRUB: box menu da
height 40% (320px a 1280x800, run uefi-02) a 216px fissi
(4 voci x38 + spacing/padding = 204). Calamares prima pagina
(shot-calamares3 run uefi-02): sidebar nera perche' le chiavi
style lowercase (`sidebarBackground` ecc.) sono ignorate da
Calamares 3.4.3, che vuole PascalCase (`SidebarBackground`,
`SidebarText`, `SidebarTextCurrent`, `SidebarBackgroundCurrent`,
come nel suo branding default installato in archroot): ora navy
#102f4d, passo corrente blu #2563eb. Titolo: `welcomeStyleCalamares:
true` inseriva la parola Calamares ("...programma di installazione
Calamares di TushiOS 0.1"), ora false = solo TushiOS (productName
gia' TushiOS). Avviso internet falso con NAT attiva: rimosso il
check `internet` da welcome.conf (installazione offline da
squashfs, rete non richiesta; requisiti rossi senza disco restano
attesi). calamares-config pkgrel 4, sha256 aggiornati e riverificati
su tutti i 24 sorgenti. Validazioni: YAML branding/welcome/settings
parsati, HOOKS live senza fsck e installato con fsck confrontati
automaticamente, cfg syslinux solo ASCII, PKGBUILD bash -n.
grub-script-check non eseguibile su host (lib archroot
incompatibili) ma in grub.cfg sono cambiati solo commenti.

### 2026-12-19 — workstream G1: fix B-01 seconda causa (kactivitymanagerd) + B-09 powerdevil

Nessuna nuova run: diagnosi sui pacchetti reali 6.8.4 (airootfs
buildato in `.build-env` + cache pacchetti), fix applicato e
validato staticamente, esito da riverificare alla prossima ISO.

**Causa.** `plasma-plasmashell.service` upstream dichiara solo
`After=plasma-ksmserver.service` (WantedBy `plasma-core.target`) e
**nessuna unit vuole `plasma-kactivitymanagerd.service`**: la unit
del demone non ha `[Install]`, non e' nei Wants di
`plasma-core`/`plasma-workspace`, parte solo per attivazione D-Bus
(`org.kde.ActivityManager`, `SystemdService=`). plasmashell al
caricamento esige il demone gia' attivo senza attivarlo: persa la
corsa (TCG run 02: abort 21:45:48, demone 4 s dopo; su PC lenti/4 GB
la corsa si puo' perdere anche fuori TCG) abortisce la shell, resta
a ~1 core, niente desktop/pannello/wallpaper. In piu' la unit del
demone dichiara `BusName=org.kde.ActivityManager` ma non `Type=`:
Type=simple, quindi un semplice `After=` ordinerebbe solo il fork,
non l'acquisizione del nome sul bus. Wallpaper perso perche' il
containment desktop skel aveva `activityId=` vuoto: Plasma lo ha
scartato e ricreato (id 23, activityId UUID casuale) senza `Image=`.

**Fix** (solo `iso/airootfs/etc/systemd/user/**` e skel):
drop-in plasmashell `Wants+After=plasma-kactivitymanagerd.service`
(Wants, non Requires: se il demone fallisce la shell parte comunque
come oggi); drop-in kactivitymanagerd `Type=dbus` (BusName gia'
dichiarato: systemd aspetta il nome, l'After= diventa garanzia) +
`TimeoutStartSec=300` + `Before=plasma-plasmashell.service`;
symlink `graphical-session-pre.target.wants/plasma-kactivitymanagerd.service`
per l'avvio precoce in parallelo a KWin/ksmserver; attivita'
pre-seedata stabile in skel `kactivitymanagerdrc` (UUID
`f4101a54-c241-4767-af5a-3973949accf5`, "Predefinita",
current/running) con lo stesso UUID come `activityId` del
containment desktop nell'appletsrc (pannello resta vuoto = tutte le
attivita'), cosi' la riscrittura non perde il wallpaper. Vale anche
su installato (skel copiato da Calamares, file non live-only: non
va rimosso dal postinstall). `tushios-firstboot` non toccato: la
copia skel precede gia' SDDM, l'attesa giusta e' l'ordering systemd.
B-09 stessa radice: nuovo drop-in powerdevil `TimeoutStartSec=180`
(Type=dbus senza timeout proprio, ucciso dal default in TCG) e
ksplash 180→300 s come plasmashell.

**Validazioni statiche.** Nomi unit/bus verificati nell'airootfs
buildato 6.8.4; `systemd-analyze verify` (binario Arch 262
dell'airootfs, root temporanea con unit reali + drop-in nuovi) su
plasmashell/kactivitymanagerd/powerdevil/ksplash/
graphical-session-pre/plasma-core: nessun errore di parsing ne'
ciclo di ordering (solo ExecStart non risolti, artefatto dei symlink
della root temporanea); INI skel parsati rigorosamente, UUID
coerente in 5 occorrenze, target del symlink presente nei pacchetti.

**Da riverificare in VM** (prossima ISO, UEFI+BIOS): nessun
"Aborting shell load" nel journal utente, kactivitymanagerd attivo
prima di plasmashell, desktop con wallpaper TushiOS + pannello
Win11 centrato + icone, appletsrc riscritto con `Image=` conservata,
ksplash/powerdevil senza start timeout (o solo oltre i nuovi
timeout in TCG), logout/login e secondo avvio installato con
attivita' "Predefinita" stabile.

### 2026-12-19/20 — re-test terza ISO: boot-uefi-03 e boot-bios-03

Terza ISO (SHA256 `9e205338…755c`, HEAD 25d3f5a, calamares-config
0.1.0-4 rebuildato e repo-add; contenuto verificato in
`test-evidence/build/iso-verify-3.txt`: drop-in systemd user G1,
kactivitymanagerdrc, regola polkit io.calamares, HOOKS senza fsck,
launcher 755, os-release pulito) bootata UEFI e BIOS, stesso metodo
run 01/02. **B-01..B-10 tutti PASS**: desktop Win11 centrato visto
per la prima volta (wallpaper, pannello flottante, Start italiano
con Super, tray, orologio, icona installer senza badge), nessun
errore fsck, countdown syslinux italiano, `pkexec calamares` senza
password con sidebar navy/titolo pulito/niente avviso internet,
autotest **36 PASS, 0 FAIL, 3 WARN** (Bluetooth VM, parser
SKEL-03/04). Residui minori da prodotto (notes boot-uefi-03):
Preferiti dello Start vuoto, popup Start spostato a sinistra,
primo avvio kactivitymanagerd crasha e viene riavviato da systemd
(journal sporco, shell ok), "Informazioni su" Calamares basso
contrasto su navy, icona Dolphin generica, nero lungo senza splash.
Non provati in questo giro: installazione completa, idle lunga
B-05, logout/greeter, app GUI oltre Konsole/Calamares.

### 2026-12-20 — workstream K2: Start polish (Preferiti/popup) + crash kactivitymanagerd

Nessuna nuova run: fix statici sui residui run 03, da riverificare
alla prossima ISO (UEFI+BIOS, screenshot Start + journal utente).

**Preferiti Start vuoti.** Causa: Kickoff legge i preferiti da
KActivitiesStats; la lista `favorites=` in appletsrc viene importata
(`portOldFavorites`) solo al primo avvio con
`favoritesPortedToKAstats=false`, poi il flag viene riscritto a
true. Lo skel aveva `favoritesPortedToKAstats=true` senza
`favorites=`: import mai avvenuto, griglia vuota. Fix in
`iso/airootfs/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc`
(applet kickoff `[4]`): `favorites=applications:firefox.desktop,
applications:org.kde.dolphin.desktop,applications:org.kde.discover.desktop,
applications:org.kde.konsole.desktop,applications:libreoffice-startcenter.desktop,
applications:systemsettings.desktop` (Firefox, Dolphin, Discover,
Konsole, LibreOffice Start Center, Impostazioni di sistema; id
verificati in `/usr/share/applications` dell'airootfs 6.8.4) e
`favoritesPortedToKAstats=false`. Dopo il primo avvio i preferiti
vivono nel DB KAStats utente: lo skel non li sovrascrive piu'.

**Popup Start centrato: non configurabile.** In Kickoff 6.8.4 non
esiste chiave appletsrc per centrare il popup sullo schermo: il
placement e' `BottomPosedLeftAlignedPopup` cablato nel QML
dell'applet (stringhe di `org.kde.plasma.kickoff.so` 6.8.4), popup
ancorato a sinistra dell'icona Start nel gruppo centrato, come visto
in run 03. Nessuna modifica: centrarlo richiede applet alternativo
o patch upstream, fuori scope. Documentato anche in testa
all'appletsrc skel.

**Crash primo avvio kactivitymanagerd.** Evidenza run 03
(serial.log/notes): avvio precoce da
`graphical-session-pre.target.wants/` alle 23:44:49, prima di
KWin/`WAYLAND_DISPLAY`; il demone e' una QGuiApplication e abortisce
("Failed to create wl_display", plugin Qt wayland/xcb non
caricabili, coredump 23:45:18); riavvio pulito a display attivo
(ExecMain 23:45:31), shell caricata, nessun "Aborting shell load".
Scelta tra le due opzioni: **rimosso l'avvio precoce** (symlink
eliminato), non solo `After=plasma-kwin_wayland.service`: la unit
KWin 6.8.4 dichiara `BusName=org.kde.KWinWrapper` senza `Type=`
(Type=simple, come kactivitymanagerd prima del drop-in G1), quindi
un After= ordinerebbe solo il fork di `kwin_wayland_wrapper`, non
socket Wayland pronto ne' `WAYLAND_DISPLAY` importato: crash ancora
possibile su PC lenti. Il demone ora parte solo dal
`Wants+After=plasma-kactivitymanagerd.service` gia' presente nel
drop-in plasmashell (invariato, fuori scope K2), a valle di KWin
(plasmashell After=ksmserver, ksmserver After=kwin, plasma-core
After=kwin+graphical-session-pre), con `Type=dbus`+
`TimeoutStartSec=300` invariati nel drop-in kactivitymanagerd, a
cui e' aggiunto `After=plasma-kwin_wayland.service` come ordering
difensivo (non tira KWin; attivazione D-Bus invariata). Nome file
drop-in `10-tushios-early.conf` mantenuto per non rompere i
riferimenti esistenti, commento aggiornato.

**Validazioni statiche.** appletsrc parsato INI rigoroso
(configparser strict), 6 id favorites presenti in airootfs;
`systemd-analyze verify` su root temporanea con unit reali 6.8.4 +
drop-in (kactivitymanagerd/plasmashell/plasma-core/
plasma-workspace-wayland): nessun errore di parsing ne' ciclo di
ordering (solo ExecStart non risolti, artefatto della root
temporanea). **Da riverificare in VM**: Preferiti popolati con le 6
app e flag riscritto a true, nessun crash/coredump
kactivitymanagerd nel journal, un solo avvio del demone prima di
plasmashell, desktop/pannello/Start come run 03, secondo avvio e
logout/login senza regressioni.

### 2026-12-20 — boot-uefi-04 (quarta ISO): Plymouth, Preferiti, Calamares QSS PASS; installazione fermata per B1

Quarta ISO (SHA256 `9dcc5f7f…3e19`, HEAD 5a70d5e,
calamares-config 0.1.0-9) bootata UEFI con disco qcow2 20 GB vuoto
attaccato (run combinata boot+installazione, guest 3072 MB
file-backed, TCG; evidenze `docs/test-evidence/boot-uefi-04/`).
**Boot PASS su tutti i punti nuovi**: splash Plymouth tema tushios
visibile a t+60–180 s (logo+barra; journal plymouth-start→quit
senza errori; resta nero t+240–420 s di caricamento sessione),
desktop completo a ~540 s come run 03, **Preferiti Start popolati**
con le 6 app K2 e `favoritesPortedToKAstats=true`, **nessun crash
kactivitymanagerd** (un solo avvio, zero coredump: fix K2
verificato), `pkexec calamares` senza password con nuova QSS
(sidebar navy+logo, "Informazioni su" leggibile, titolo
0.1-alpha, italiano, Avanti attivo col disco rilevato),
`systemctl --failed` 0 unità sistema/utente, autotest live
**36 PASS, 0 FAIL, 3 WARN** (Bluetooth VM, parser SKEL-03/04,
come run 03). In guest confermati orca/kdeconnect/carlito/caladea/
qt6-translations, updater 0.1.1, hardening sysctl/sshd spot.
Appunto minore: finestra Calamares nera ~60 s in caricamento +
`Error loading new keyboard description` in Konsole (xkb,
cosmetico; ricontrollare pagina Tastiera su ISO5).

**Installazione ISO4 non completata per B1 noto, fix in 4388686,
da ritestare su ISO5**: a desktop verificato il coordinatore ha
fermato la fase installazione perché l'audit Calamares statico
(`docs/CALAMARES-AUDIT.md`) ha trovato che `/boot` nello squashfs
ISO4 è vuota e unpackfs non copiava il kernel (postinstall
`mkinitcpio -P` destinato a fallire), più altri 6 bug già fixati
nello stesso commit. Calamares solo aperto/chiuso, disco intatto;
non è un FAIL nuovo di questa run. Variante LUKS/BIOS non
eseguita per la stessa ragione: su ISO5, dopo l'installazione base
(T-INS-01/04), LUKS è la priorità (checklist `docs/LUKS.md`).

## Run 05 — ISO5 boot live PASS, installazione BLOCCATA da host (2026-12-20)

ISO5 `tushios-2026.12.19-x86_64.iso` SHA256
`c97b456a20e6429810bac104821f95eb5aceb8a668b642bad57034341c105613`
(2.784.280.576 byte, 1069 pacchetti, HEAD buildato 336bcba), UEFI
OVMF, guest 3072 MB file-backed (ultimo tentativo 2560), smp2, vga
virtio, TCG senza KVM, disco qcow2 20 GB. Checklist
`docs/ISO5-VM-CHECKLIST.md`; evidenze `test-evidence/boot-uefi-05/`
e `test-evidence/install-20-1/` (note complete in `NOTES-iso5.md`).

**§2 Boot live PASS**: GRUB italiano con countdown, Plymouth navy
logo+barra senza log, welcome con badge SESSIONE LIVE, card
Installa TushiOS primaria, scheda Wi-Fi e rete presente (pkgrel5),
nessuna scheda NVIDIA in live, kernel `6.18.68-2-lts`, desktop
bloom con pannello flottante centrato senza blocco scuro
showdesktop, Start con avatar logo e Preferiti popolati, tastiera
IT verificata in Konsole (àèéìòù@). Sicurezza live: nessuna porta
22/445/515/6000/161 in ascolto (solo kdeconnectd, cupsd localhost,
systemd-resolved), ufw attivo deny incoming con regole KDE Connect
solo reti private, sshd/avahi/cups disabled, 0 unità fallite,
nessun coredump, locale it_IT.UTF-8, TZ Europe/Rome, zram attiva.
WARN: ufw routed disabled (checklist attendeva deny), resolved
enabled (resolver di design, scarto documentale),
`bluetoothctl show` appeso senza controller (SVC-04 noto).
Autotest live: **36 PASS, 0 FAIL, 3 WARN, 17 SKIP** (WARN noti
SVC-04, SKEL-03, SKEL-04).

**§3 Calamares pagine PASS, exec BLOCCATA (infrastruttura)**:
pagine Benvenuto/Posizione (Europe/Rome, italiano)/Tastiera
(Italian 105-key Default)/Partizioni (cancella disco, No swap,
btrfs, checkbox Criptare il sistema presente e deselezionata,
anteprima ESP 512MiB + Btrfs)/Utenti/Riepilogo verificate in tre
run complete delle pagine; dialogo conferma italiano; exec partita
tre volte senza alcun errore Calamares osservato (unpackfs fino a
29% / qcow2 3,4G). Deviazioni: requisiti non mostrati in pagina
Benvenuto; nessuna checkbox autologin in Utenti (autologin non
attivabile dall'installer, da verificare su installato); spazi
mancanti cosmetici nel Riepilogo; stderr `Error loading new
keyboard description` (xkb Xwayland, non visibile in GUI) e
`Partition-module configuration mixes old- and new-style swap
settings` (default GUI comunque corretti).

**Causa blocco**: host riavviato 4 volte in ~6 ore (circa 00:23,
02:22, 04:20, 06:19 UTC, periodo ~2h), QEMU ucciso a ogni reboot
(rootfs azzerato, QEMU/OVMF ripristinati da cache apt). Boot live
+ pagine ~30 min, exec TCG stimata >150 min (unpackfs oltre
90 min): l'installazione completa non sta in una finestra host.
Tentativi exec interrotti a 57/87/91 min. Non è un FAIL prodotto.

**§4–§7 NON ESEGUITE**: boot da disco, SDDM, welcome installato,
autotest installed INST-01..17, snapshot/voce GRUB, update/
rollback, LUKS, BIOS, Orca, doppio click — tutte richiedono un
sistema installato o tempo host non disponibile. Da eseguire alla
prima finestra host stabile ≥3h o su host con KVM/hardware reale.

## Run host-side 2026-12-20 — sistema installato costruito fuori da Calamares

**Non è un'installazione Calamares end-to-end** (exec resta bloccata
dai reboot host, vedi sopra). Disco installato costruito host-side a
velocità nativa replicando `tushios-calamares-config` (partizioni
ESP 512MiB + Btrfs @/@home/@snapshots/@var_log compress=zstd:1,
unpackfs squashfs ISO5 + kernel, fstab, utente tester, SDDM senza
autologin, servizi, `postinstall.sh` reale in chroot, rimozione
pacchetti live; GRUB via grub-mkimage + cfg manuale, poi
grub-install/grub-mkconfig reali nel guest). Metodo, deviazioni ed
evidenze: `docs/test-evidence/install-hostside/NOTES.md`.

Esiti (QEMU UEFI TCG, guest 3072 MiB, nessun ISO):
- Boot da disco, Plymouth, SDDM IT senza autologin, login tester,
  welcome installato una volta sola, secondo boot pulito
  (`systemctl --failed` 0; al primo boot oomd/timesyncd 200/CHDIR
  transitori).
- Autotest installed: primo run 40/7/8/3 (harness pre-login, HOME
  non impostata); post-login 46/3/6/3; finale post-rollback
  **49 PASS, 1 FAIL (INST-17 Orca), 5 WARN, 3 SKIP**.
- Snapshot snapper + voci GRUB snapshot (grub-btrfsd), grub-install
  reale con entry NVRAM TushiOS, menu GRUB con submenu snapshots.
- Update/rollback reale (dummy 1.0→1.1, snapshot pre/post snap-pac
  + updater, rollback, verify PASS=7, cleanup PASS=2) **solo con
  workaround dichiarati** per i bug sotto.

Bug prodotto trovati (succederebbero anche con Calamares):
1. `SNAPPER_CONFIGS=""` nel pacchetto: postinstall non lo corregge
   → snapper root inutilizzabile (INST-03/11 FAIL) finché non si
   imposta `SNAPPER_CONFIGS="root"` + restart snapperd.
2. `fakeroot` assente: checkupdates inutilizzabile →
   `tushios-update --check/--apply` falliscono sempre con falso
   messaggio "repository irraggiungibili" (serve `--force`).
3. Scorciatoia Orca Meta+Alt+S presente in skel/home pre-login ma
   persa dopo il primo login Plasma (INST-17 FAIL).
4. Minori: `tushios-update` muore con `HOME: unbound variable` se
   HOME non è impostata; script UR parsa `snapper list` con `|`
   invece di `│`; grep INST-14 XkbLayout falso WARN; greeter SDDM
   indicatore US al primo boot (IT dal secondo).

Resta NON dimostrato: exec Calamares end-to-end
(partition/mount/unpackfs/bootloader/packages eseguiti da
Calamares), LUKS, BIOS legacy, dual-boot Windows/os-prober reale,
hardware reale (Wi-Fi/audio/GPU), Orca che parla. Da chiudere su
KVM/hardware/finestra host stabile, dopo fix bug 1-2 e rebuild ISO.

## Run 06 — ISO6 live+installato host-side: REGRESSIONE sessione/greeter (2026-12-20)

ISO6 `tushios-2026.12.20-x86_64.iso` SHA256
`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`
(1073 pkg, HEAD `d627072`), QEMU UEFI TCG 2560/3072 MiB.
Evidenze `test-evidence/boot-uefi-06/` (NOTES-iso6-live.md) e
`test-evidence/install-hostside-06/` (NOTES.md, disco host-side
replicando metodo ISO5, NON Calamares end-to-end).

**FAIL bloccante**: desktop/welcome/Start live mai raggiunti
(2 boot): sessione Plasma autologin muore dopo ~6 min
(ksplashqml coredump, kglobalaccel ServiceUnknown, plasmashell
Qt platform plugin), greeter SDDM segfault
(`sddm-helper exited with 11`) live e installato. Controllo ISO5
stesso host/config: desktop+welcome PASS a ~8 min → regressione
nel delta ISO6 (firstboot, kup, welcome7, updater0.1.3,
calamares-config13, fakeroot, feedback off, resolved masked,
Orca launcher, Xsetup). Xsetup escluso (disabilitato nel guest
installato, crash identico). Causa da isolare/fixare prima di
release; pagine Calamares e GUI installata non verificabili.

Verificato nonostante il blocco:
- Live: GRUB/Plymouth IT PASS; autotest live **33/3/3/17**
  (FAIL BOOT-03/04, SVC-05, tutti da crash sessione); sicurezza
  PASS (ss solo cupsd localhost, ufw deny/allow/disabled,
  resolved masked, niente 53/5353/5355); feedback KDE
  FeedbackLevel=0 in live e installato.
- Installato host-side: autotest root pre-login **46/1/7/3**
  (FAIL BOOT-04 oomd/timesyncd primo boot); INST-01..13,15,17
  PASS: snapper senza workaround (SNAPPER_CONFIGS="root"),
  cups.socket only, updater 0.1.3, Orca binding pre-login;
  snapshot+submenu GRUB snapshot PASS; firstboot/Flathub stamp
  PASS; kup 6.8.4-1 + kcm_kup `Name[it]=Copie di sicurezza`;
  `tushios-update --check` senza shim fakeroot (rc=7 rete NAT).
- NON dimostrato: GUI installata/welcome/kup/update-UX/Orca
  post-login, Calamares pagine+exec, LUKS, BIOS, update/rollback
  ISO6. Host reboot 08:27 UTC a metà run (finestra ~2h).

**Bisezione Fase A guest (2026-12-20, evidenze
`test-evidence/boot-uefi-06/bisect/NOTES-bisect.md`)**: su overlay
del disco installato ISO6, baseline greeter+sessione+welcome
**PASS 5min** (crash non deterministico; greeter GL 169–183% CPU
continuo, scena statica senza vsync su llvmpipe/TCG). Rimozione
rete firstboot (flathub/reflector/dispatcher): PASS identico,
CPU 183% — su installato le unit sono già skipped da stamp,
contesa firstboot non necessaria/non dimostrata (in live resta
aggravante plausibile). Carico guest 2x`yes`+greeter GL: crash
non riprodotto. `QT_QUICK_BACKEND=software` al greeter via
`GreeterEnvironment` (drop-in systemd non propagato da
sddm-helper/PAM): **PASS 5min, CPU 1,5%, RSS 146 vs 340 MiB**,
aspetto identico; +ksplash software: login/desktop PASS
(host reboot a ~3min). Fix applicato in sorgente:
GreeterEnvironment software in `20-tushios-theme.conf` +
drop-in `plasma-ksplash.service.d/20-tushios-software.conf`,
incondizionato (scena statica, niente detection VM, sessione
Plasma GL invariata). Da riverificare dopo rebuild ISO: live
autologin/ksplash, greeter installato, pagine Calamares.

## Run 07 — ISO7 live+installato host-side: greeter fix PASS, sessione kwin crash-loop (2026-12-20)

ISO7 `tushios-2026.12.20-x86_64.iso` SHA256
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`
(1073 pkg, fix greeter/ksplash software `ac0197e`), QEMU UEFI TCG
3072 MiB. Evidenze `test-evidence/boot-uefi-07/` e
`test-evidence/install-hostside-07/` (disco host-side, NON Calamares
end-to-end).

**Fix greeter/ksplash software VERIFICATO**: greeter SDDM IT stabile
live e installato, indicatore tastiera IT, CPU **2,6–4,7%** lifetime
RSS ~102–114 MiB (GL ISO6: 169–183%, ~340 MiB), nessun segfault
greeter; ksplash CPU 0,6–4,3%. GRUB/Plymouth IT PASS live.

**FAIL bloccante sessione**: `kwin_wayland` SIGSEGV a ciclo in live
(autologin e login manuale, 2/2) e su installato (2 login, restart
count fino a 10, coredump ~9 MiB ogni 40–100 s): desktop/Start/
welcome/Calamares live e GUI installata (welcome backup/banner, kup
GUI, update UX password annullata, Orca GUI) NON raggiunti in questa
finestra. In bisezione ISO6 la sessione installata aveva raggiunto
il desktop: crash intermittente carico/timing TCG su virtio, da
isolare (stack kwin/backend) o riverificare KVM/hardware.

Verificato nonostante il blocco:
- Live: autotest **33/3/3/17** (FAIL BOOT-03/04, SVC-05 da morte
  sessione, identico ISO6); ss vuoto a greeter.
- Installato host-side: autotest root post-login **47/2/6/3**
  (FAIL BOOT-04 oomd/timesyncd primo boot, INST-17 Orca binding
  Meta+Alt+S assente post-login); BOOT-03 PASS; firstboot/Flathub
  stamp PASS; snapshot snapper creato ma `grub-btrfs.cfg` assente a
  ~3 min nonostante grub-btrfsd active (da riverificare a regime);
  kup 6.8.4-1, updater 0.1.3 `--check` rc=7 rete NAT, welcome
  `--check` installato/flathub pronto/kup presente, feedback
  FeedbackLevel=0, ufw deny/allow/disabled.
- NON dimostrato: desktop/Start/welcome ≥10 min, pagine Calamares
  ISO7, GUI installata completa, autotest 0 FAIL, voci snapshot
  GRUB, update/rollback ISO7, exec Calamares, LUKS, BIOS.

**Bisezione kwin ISO7 (2026-12-20, evidenze
`test-evidence/install-hostside-07/bisect-kwin/`): causa e fix.**
Overlay su disco installato host-side pristine, QEMU UEFI TCG
3072 MiB, una variabile per login, PASS = desktop stabile
≥10 min stesso pid kwin, nessun nuovo coredump. Baseline virtio
FAIL (kwin SIGSEGV ~59 s; stack: thread `llvmpipe-1` in JIT
libgallium Mesa 26.3.2, main in `ItemRendererOpenGL::endFrame`/
`EGLNativeFence`). FAIL anche QT_QUICK_BACKEND=software globale
(~34 s), KWIN_COMPOSE=Q (~10 s, OutputLayer/DrmGpu init; KWin
6.8 Wayland senza renderer QPainter), effetti/blur off (~35 s),
LIBGL_ALWAYS_SOFTWARE=1 (~45 s, già llvmpipe). PASS con vga std
≥10 min (desktop+welcome) e, su virtio, con
**`LP_NUM_THREADS=1` 3/3 login ≥10 min** (desktop raggiunto,
load a regime 0,1–0,2, nessun coredump), incluso il meccanismo
sorgente esatto `/etc/environment.d`. Causa: worker multithread
llvmpipe nel compositing OpenGL kwin su virtio-gpu senza
virgl/TCG. Fix in sorgente incondizionato
`iso/airootfs/etc/environment.d/10-tushios-llvmpipe.conf`
(LP_* letto solo da llvmpipe, ignorato dai driver hardware;
costo solo nel fallback software). Da riverificare dopo rebuild
ISO: live autologin ≥10 min, Calamares GUI, installato completo;
KVM/hardware reale per fluidità. Lock screen nera/lenta su TCG
osservata a sessione stabile: tema separato.

### 2026-12-20 — Rebuild 8 (ISO8): build + contenuto, VM da fare

ISO8 buildata da HEAD `32aaca2` (HEAD avanzato durante la build solo
docs/windows-apps, `iso/` invariato): `out/tushios-2026.12.20-x86_64.iso`,
2.789.687.296 byte, SHA256
`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`,
**1074 pacchetti** (+`vulkan-swrast 1:26.3.2-2`; bump mesa/kwin/cracklib/
libdisplay-info/libnvme/tesseract da refresh sync DB 13:01). ISO7
preservata in `out/*.fb5fc1b9.bak-iso7` (SHA riverificata). Contenuto
verificato 0 FAIL reali (evidenze `test-evidence/build/rebuild-8/`):
`LP_NUM_THREADS=1` in `etc/environment.d` (fix bisezione Run 07),
coredump cap, skel kwinrc BlurStrength 4/breezerc RoundedCorners,
ICD lavapipe presente, greeter/ksplash software invariati, **Wine
assente** (post-gate), boot UEFI/BIOS file presenti, niente segreti.
Primo tentativo fallito per `cracklib 2.10.4-1` mancante in cache
(scaricato host-side, secondo tentativo rc=0). **Nessun test VM in
questo rebuild**: live ≥10 min, Calamares e installato sono il passo
separato successivo; nessun esito VM ISO8 dichiarato qui.

## Run 08 — ISO8 live UEFI: kwin intermittente, welcome raggiunta 1/6 (2026-12-20)

ISO8 SHA256 `4802c7da…09922` riverificata, 1074 pkg, QEMU UEFI
TCG smp2 3072 MiB virtio-vga, disco 24G vuoto. Evidenze
`test-evidence/boot-uefi-08/` (commit 973a6f6, e107475, a6f6071).
Host up 1:00 al via, load elevato swarm: tempi TCG non sono
prestazioni reali.

**Criterio chiave NON affidabile**: sessione live morta 5/6 login
(autologin + manuali) con `kwin_wayland` SIGSEGV a ciclo ~10 s,
thread `llvmpipe-0`, nonostante `LP_NUM_THREADS=1` attivo in
environment.d e user show-environment. Una sessione (login
~15:09 CET) ha superato **≥10 min stesso pid kwin 4966** con
plasmashell vivo e welcome live raggiunta (scheda Wi-Fi,
shot-31-sess): crash intermittente carico/timing startup, LP
riduce ma non elimina in live ISO8 (bisezione installato ISO7
era 3/3). A/B una variabile FAIL: `KWIN_DISABLE_VULKAN=1`
(H-B lavapipe morta in questa forma), `KWIN_DRM_NO_DIRECT_SCANOUT=1`,
`GALLIUM_NOSSE=1`. B1 effetti off applicato a sessione gia' viva,
non discriminante pulito.

PASS: GRUB IT, Plymouth, greeter SDDM IT stabile CPU 2,1%
tastiera IT, firstboot/flathub stamp, vulkaninfo lavapipe
llvmpipe rc=0 (kwin resta OpenGL), coredump cap MaxUse=512M
effettiva, lock live disattivata da config (Autolock=false,
Timeout=0; lock nera bisezione = installato default, da
riverificare). Autotest live post-morte sessione **33/3/3/17**
identico ISO6/ISO7 (FAIL BOOT-03/04, SVC-05 da sessione morta);
autotest con sessione viva NON eseguito.

NON dimostrato Run08: desktop/Start completi e stabili in modo
affidabile, pagine Calamares (checkbox autologin OFF/LUKS/swap:
installer risultava gia' aperto ma finestra non interagibile in
questa finestra), exec Calamares (non avviata, >150 min TCG),
installato host-side ISO8, secondo boot, snapshot/GRUB, kup GUI,
updater, Orca, BIOS legacy, hardware reale/NVIDIA/Wi-Fi/4GB.
Gate Wine/GitHub: bloccati da stabilita' sessione live non
affidabile; prossimo discriminante installato ISO8 skel intatto
(live-vs-installato) e/o fix startup-load, poi ISO9.

### Run 08 (cont.) — Discriminante installato ISO8: leva `glfinish,triple` PASS 2/2 (2026-12-20)

Evidenze `test-evidence/install-hostside-08/NOTES.md` (commit
`2c57b50`, `8190ae7`). Installato host-side ISO8, fresh boot per
login, una variabile per volta. Baseline freddo: kwin morto ~47 s
(SIGSEGV llvmpipe, come live: discriminante NON live-only,
`LP_NUM_THREADS=1` non basta al primo login freddo). `glfinish` da
solo: sopravvissuto 194 s, poi SIGSEGV, desktop mai raggiunto.
`softpipe`: kwin+plasmashell sopravvivono ma "Preparing test buffer
failed"/schermo nero su virtio — non usabile come leva prodotto.
Combo **`glfinish,triple`**: login1 desktop visibile (kwin 318 s,
plasmashell 278 s, stesso pid, cores fermi), login2 fresh boot
desktop riprodotto (kwin 211 s, plasmashell 183 s, kded6 211 s,
0 failed) — **PASS 2/2**. Leva applicata in repo condizionale al
renderer software (`TUSHIOs_KWIN_LEVER=glfinish,triple`,
`docs/KWIN-SOFTWARE-RENDERER.md`). Caveat: installato (non live),
2 login, contesa host dichiarata.

## Run 09 — ISO9 RC: build completata, validazione live pendente (2026-12-20)

Build ISO9 RC completata 16:54–17:09 CET da `8190ae7`
(`FORCE=1 CLEAN_WORK=1`, rc=0, QEMU installato residuo fermato
prima: contendeva RAM, evidenze già salvate): SHA256
`175a911bb61535531e5a1ad8c748ec56db97afe59932cf02a3661a9a04eabaf0`,
2.789.687.296 byte, pkglist **1074 identica a ISO8**, ISO8
preservata `.4802c7da.bak-iso8` (SHA verificata). Verifica
contenuto **57 PASS / 0 FAIL** (`test-evidence/build/rebuild-9/`):
gate `glfinish,triple`, drop-in LP/envfile, renderer 755 +
unit/wants/preset in squashfs reale, anti-regressione ISO8, Wine
assente, boot UEFI/BIOS file presenti, niente segreti/docs.
Leva `glfinish,triple` in repo;
**Wine fuori da ISO9, dentro ISO10** (vedi `STATUS.md` «Piano RC
ISO9»). Al momento di questa nota **nessun esito VM ISO9 è
registrato**: boot live, desktop ≥10 min stesso pid kwin, Calamares,
installato e BIOS restano da validare con evidenze prima di
qualsiasi claim. Il push GitHub di milestone segue la validazione
ISO9 (preparazione in `docs/GITHUB-PUBLISH-PLAN.md`).

### Run 09 (cont.) — Live UEFI ISO9: sessione viva, desktop visibile NO (2026-12-20)

Evidenze `test-evidence/boot-uefi-09/NOTES.md`,
`test-evidence/calamares-09/notes.md`. Due boot UEFI virtio
TCG smp2 guest 3072 MiB, contesa host dichiarata (VM parallele,
reboot host 17:33 CET tra boot1 e boot2). PASS: GRUB IT,
Plymouth, autologin SDDM, login tty3 senza password, leva
`glfinish,triple` scritta in envfile renderer in 2/2 boot,
kwin/plasmashell/kded6 vivi (boot1 pid 1067/1194/1039,
boot2 plasmashell 1173/kded6 932 a up 16 min), nessun crash
kwin osservato. FAIL/non dimostrato: desktop visibile
(nero+cursore 12-18 min boot2), welcome, Start, autotest
live, pagine Calamares ed exec (bloccate dal desktop).
Environ kwin e journal renderer non raccolti. Sotto TCG
conteso non distinguibile rendering lentissimo vs desktop
nero live; installato con stessa leva resta il discriminante.

### Run 09 (cont.) — Installato ISO9 PASS 2/2, BIOS greeter pendente (2026-12-20)

Evidenze `test-evidence/install-hostside-09/NOTES.md`,
`test-evidence/boot-bios-09/notes.md`. Installato: riuso dichiarato
disco C1 ISO8 + soli file delta leva ISO9 iniettati pre-login
(hash verificati, env A/B tester rimossa), UEFI TCG smp2 2304 MiB
virtio, contesa dichiarata. Leva `glfinish,triple` applicata dal
meccanismo di sistema in 2/2 boot (journal + environ kwin).
Boot1 stesso pid kwin 661 s/plasmashell 593 s/kded6 660 s, cores
fermi, welcome IT una volta (shot), autotest installed
48 PASS/1 FAIL (INST-17 Orca noto)/6 WARN/3 SKIP, snapshot
snapper #1 + grub-btrfsd active, RAM used ~885 MiB, zram 1,1G
presente installato (live assente). Boot2 kwin 353 s/plasmashell
273 s/kded6 351 s, welcome assente, 0 failed. Pannello desktop
non catturato (present nero TCG), welcome renderizzata.
**Installato ISO9: PASS stabilità.**
BIOS legacy ISO9 virtio 2304 smp2: syslinux+Plymouth PASS,
greeter/desktop non raggiunto entro t+13 min TCG conteso,
criterio 3 min non valutabile/pendente (non FAIL prodotto).

### Run 09 (cont.) — Live UEFI ISO9 senza contesa: desktop NO, crash loop kwin (2026-12-20)

Evidenze `test-evidence/boot-uefi-09b/NOTES.md` (+ journal
testuali `diag-prelogin.txt`, `diag-login2.txt`). Boot unico
QEMU sull'host (slot BIOS atteso), UEFI virtio TCG smp2 guest
3072 MiB: Plymouth t45s–t2min, nero t4/t6min, greeter SDDM
visibile t8/t10min, desktop/welcome/Start mai. Causa
identificata dal journal: leva `glfinish,triple` applicata
(renderer software virtio senza virgl) e presente nell'environ
di kwin, ma **kwin crasha in loop** (KCrash ~10 s dall'avvio,
restart 1→10, 11 crash) e la sessione autologin si chiude a
18:05:43 tornando al greeter; login manuale identico (altri
11 KCrash, totale 22, 2/2 login). Il nero dei boot contesi era
questa sessione in crash, non rendering lento. Autotest live e
pagine GUI Calamares restano bloccati dal desktop.
**Live ISO9: FAIL desktop** (installato stessa leva PASS sopra:
guasto specifico del percorso live, da correggere prima di RC).

### Run 09c — Live A/B discriminante: nessuna variabile vince (2026-12-20)

Evidenze `test-evidence/boot-uefi-09c/NOTES.md` (+ `diag.txt`,
`reporter.txt`, shot). Tre boot live UEFI TCG smp2 3072 MiB,
login freschi una variabile alla volta, criterio desktop
visibile + plasmashell/kded6 ≥3 min. Baseline 3/3: 11 KCrash
kwin combo `glfinish,triple`, greeter; zram live attiva 1,4G,
output-config+cache già presenti dopo login1 e crash identico
ai login seguenti. **Welcome off: crash loop identico.
Effetti/blur off: identico. Triple-only (environ verificato):
identico. Backend=QPainter: non supportato su piattaforma DRM,
fallback OpenGL, identico. Softpipe: sessione stabile
kwin 331 s/plasmashell 298 s/kded6 330 s, 0 KCrash, ma schermo
nero (present fail virtio).** Timer/settle già esclusi
(servizi finiti, login2 idle 09b), glfinish-only già negativo
installato. Verdetto: limite live+llvmpipe sotto TCG, nessuna
fix provata, nessun rebuild giustificato; prossimi passi
A/B-1 utente vergine installato, cattura stack kwin, igiene
live (welcome after=panel+ritardo, drkonqi mascherato in live
per storm load 11–18 osservato), validazione KVM/virgl o
hardware reale per Calamares GUI. **Live ISO9 desktop: FAIL
in TCG, installato PASS invariato.**

## Run ISO11 (2026-12-20 sera)

Build HEAD `8993780`, ISO SHA256 `0eb3722c…04b4`, 3.795.337.216 byte,
1184 pkg, contenuto 45 PASS/0 FAIL
(`test-evidence/build/rebuild-11/`). Suite: updater 18, recovery 43,
emergency 22/1 skip, gaming 26, windows-apps 45/1 skip, welcome 49/49
in airootfs ISO11. Boot live UEFI TCG 4 GiB (`boot-uefi-11/`):
Plymouth 60 s PASS, desktop nero 180/300 s = limite noto llvmpipe
ISO9/10, autotest BLOCCATO (desktop non raggiungibile in TCG).
Gate KVM/hardware: I1-I5/S1/S2 e2e non dimostrati.

## Foto ASUS X541U (2026-12-20 sera) — greeter Xorg core, fix ISO12

Evidenza foto Tushi su ASUS X541U (Intel+NVIDIA 920MX/nouveau,
ibrido Optimus): `sddm` **active**, greeter Xorg
`/usr/bin/X -nolisten tcp -seat seat0 vt2` **dumped core**,
"Attempt 2/3: Display server vt2 failed", "Could not start
Display server". Diagnosi: non e' la sessione Plasma Wayland ne'
il watchdog — Xorg del greeter crasha sull'ibrido prima
dell'autologin. In VM virtio/std Xorg funzionava, quindi i test
VM non potevano vederlo. Questo smentisce la scelta precedente
(greeter Xorg esplicito, motivata in 20-tushios-theme.conf) e il
watchdog da solo non basta: al livello 3 ripresenta lo stesso
greeter Xorg morto.

Fix ISO12 (workstream K): greeter SDDM **Wayland** di default,
coerente con Plasma Wayland-only —
`DisplayServer=wayland`,
`GreeterEnvironment=QT_QUICK_BACKEND=software,QT_WAYLAND_SHELL_INTEGRATION=layer-shell`,
`CompositorCommand=/bin/sh /etc/sddm/tushios-greeter-compositor`
(wrapper: `KWIN_DRM_DEVICES`=solo schede con display connesso,
nouveau render-only esclusa; `XKB_DEFAULT_*` da
00-keyboard.conf; exec `kwin_wayland --drm --no-lockscreen
--no-global-shortcuts --locale1`). Sintassi ArchWiki SDDM#Wayland
verificata 2026-12-20. Pacchetti: kwin/qt6-wayland/xorg-xwayland
gia' presenti; `layer-shell-qt` esplicito (gia' dipendenza
plasma-workspace); `xorg-server`/`xorg-xauth` espliciti (gia'
dipendenze sddm 0.21.0-7) per il fallback per-boot
`tushios.greeter=x11` (ExecStartPre drop-in sddm.service.d/30-*,
override generato rimosso al boot senza parametro). Autologin
live invariato. Test host-side: parse config sddm.conf.d PASS,
wrapper dry-run Optimus (`KWIN_DRM_DEVICES=/dev/dri/card0`,
layout it) e nessuna-connessa (nessun vincolo) PASS, select
x11/normale/wayland PASS, `systemd-analyze verify` drop-in PASS.
**Non ancora validato**: boot VM greeter Wayland (tema layer-shell,
autologin, layout) e hardware X541U restano il gate ISO12; SDDM
dichiara il greeter Wayland sperimentale.

## ISO13 (2026-12-20 sera)

Build `2026.12.20-230205-0679632`, SHA256 `3661f9b2…e644`,
3.246.342.144 byte, 1188 pkg. Contenuto 59 PASS/0 FAIL
(`test-evidence/build/rebuild-13/validate-iso13.txt`), check-pkglist
ok, unit 271 PASS/0 FAIL. VM QEMU UEFI TCG (2 vCPU, 3072 MiB,
virtio-vga): Plymouth PASS ~45 s, schermo nero dopo Plymouth
(limite noto llvmpipe ISO9-11), greeter/desktop NOT TESTED
(`test-evidence/boot-uefi-13/`). ASUS X541U NOT TESTED.
Report: `test-evidence/build/rebuild-13/RELEASE-REPORT-ISO13.md`
(PASS 3 / WARN 1 / NOT TESTED 39).

## Hardware reale ISO13: Acer PASS, ASUS X541U FAIL (2026-12-21)

Evidenza Tushi 2026-12-21 17:06: live ISO13 su **Acer** (modello
ignoto) funziona tutto bene, desktop **PASS**. Il problema desktop
resta specifico dell'**ASUS X541U** ibrido Intel+NVIDIA Maxwell
(920MX/nouveau): desktop **FAIL**, non dichiarato funzionante.
La ISO successiva non deve regredire Acer. Debug statico
2026-12-21: `tushios-greeter-compositor` includeva in
`KWIN_DRM_DEVICES` tutte le schede con connettore `connected`
senza classificare il driver (nouveau poteva entrare/essere
prima, Intel eDP `unknown` esclusa); fix a basso rischio
(driver da `device/driver`: Intel eDP/LVDS = greeter solo Intel,
non-NVIDIA prima di NVIDIA, solo NVIDIA connessa mantenuta,
nessuna connessa + i915 = solo Intel; ordine analogo in
`tushios-kwin-renderer` sessione) con test fixture
`scripts/tests/test-greeter-compositor.sh` 9/9 e
`test-tushios-kwin-renderer.sh` 48/48. Il fix NON e' nella ISO
candidata `2026.12.21-155144-9e786a5-dirty` (airootfs gia'
impacchettato quando il debug e' arrivato): serve rebuild e
nuova prova su ASUS; Acer da riprovare sulla nuova ISO.

## ISO13 Calamares E2E — run install-13-20/21/22 (2026-12-21)

ISO `tushios-2026.12.20-230205-0679632-x86_64.iso` SHA256
`3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`.
QEMU 8.2.2/OVMF UEFI, solo TCG, vga std, disco virtio 20 GiB
vuoto, Btrfs disco intero, utente tester, autologin OFF.
Desktop live default: nero/instabile in TCG (kwin crash-loop
llvmpipe, watchdog restart, sessione morta) = FAIL ambiente TCG,
coerente ISO9-13; Plymouth/GRUB PASS. Calamares GUI stock
eseguita da voce Console di soccorso + Xorg manuale + input
Xlib/XTest, config livello2 con exec identica stock (deviazione
dichiarata, niente replica shell).
Run20: exec 49% unpackfs, host reboot ~2h, disco scartato.
Run21: prima fase exec completata, Posizione Europe/Rome e
Tastiera Italian PASS, host reboot in exec finale 7%.
Run22 (RAM 3072, iothread): prima fase 83% a +97 min,
Posizione/Tastiera PASS, exec finale locale/users/services OK,
poi **FAIL prodotto**: `shellprocess@postinstall` exit 1,
`mkinitcpio -P`: `ERROR: /proc must be mounted!`. Causa:
`mount.conf` stock senza `extraMounts` (log: "No extra mounts
defined"), target senza bind proc/sys/dev nel chroot.
Bootloader/packages/umount saltati: ESP vuota, niente
initramfs/GRUB, disco non avviabile. Primo boot/login/desktop
da disco NOT TESTED. Evidenze `test-evidence/install-13-20/`,
`install-13-21/`, `install-13-22/` (screenshot, session-tail,
target-state). T-INS-01 FAIL, T-INS-04 FAIL, T-INS-07 WARN
(locale/keymap in target corretti, installazione fallita dopo).
Fix richiesto prima di nuova ISO: extraMounts proc/sys/dev/run
(+ efivars) in mount.conf o mount proc in postinstall, poi
riverifica E2E completa; controllare anche fstab subvolumi.

## Diagnostica ASUS X541U via SSH/Tailscale (2026-12-21 17:28 CET)

ISO13 live, voce **Console di soccorso** (multi-user, niente desktop
per design). Avviando `sddm` a mano da remoto: autologin Plasma
Wayland **OK**, kwin+plasmashell attivi, 0 unit failed, RAM
1.1/7.6 GiB, zram 3.8 G, WiFi+audio OK, eDP Intel connesso.
Esiti onesti: **sessione desktop ASUS avviata via sddm manuale PASS**;
**boot normale (voce principale -> desktop) ancora da riverificare**
su ASUS; Acer ISO13 PASS invariato. Il desktop ASUS NON e' dichiarato
funzionante al boot normale finche' Tushi non riprova la nuova ISO.

Bug trovati e fix nella rebuild post-6afafb8:
1. Keyring pacman live assente/non scrivibile, install impossibile:
   manca `/etc/pacman.d/gnupg` e nessuna unit lo inizializzava
   (releng ha pacman-init, TushiOS no). Fix: `pacman-init.service`
   (init+populate archlinux, solo se pubring assente, dopo graphical).
2. Boot userspace 3min33: `tushios-reflector-live` 3min5s +
   `tushios-flathub` 1min55s in critical chain. Fix:
   `After=multi-user.target graphical.target` (background dopo
   desktop, timeout invariati).
3. Inondazione console PCIe AER (ath9k/nouveau). Fix: `pci=noaer`
   voci principali live GRUB/syslinux + installato
   (`etc/default/grub`); voci dettagliata/soccorso senza, per
   diagnosi. Rischio: maschera solo la reportistica AER.
4. `nouveau` MMIO FAULT PRIVRING ripetuti: documentato, nessun fix
   diretto; il greeter solo-Intel di 6afafb8 evita nouveau nel
   greeter/sessione, la voce "Senza NVIDIA" resta il fallback.
5. Screenshot Spectacle via SSH fallito in silenzio: **NOT TESTED**,
   non bloccante, da riverificare in sessione interattiva.
Test regressione: `scripts/tests/test-asus-x541u-fixes.sh` 13/13,
greeter 9/9, kwin-renderer 48/48.

## Riverifica E2E ISO e86aca7 (2026-12-21, install-14-01/02/03)

ISO `tushios-2026.12.21-163231-e86aca7-dirty-x86_64.iso` SHA256
`2486101357ef990a86a079163ac317c6808a0650ddbc219adb5a425e79cba61f`,
3246342144 byte, 1188 pacchetti, calamares 3.4.3-1,
tushios-calamares-config 0.1.0-19. Contiene 6afafb8 (greeter
driver-aware), 9e786a5 (extraMounts), fix ASUS e86aca7; verifica
squashfs PASS (extraMounts, wrapper greeter, pacman-init,
reflector/flathub dopo graphical, pci=noaer).
Binario A stock: desktop live FAIL in TCG (watchdog -> TTY soccorso),
come ISO9-13; non e' evidenza su hardware (Acer ISO13 PASS, ASUS
boot normale NOT TESTED finche' Tushi non riprova).
Binario B dichiarato (rescue+Xorg vt2, livello2 exec stock, SSH
guest, cache=unsafe): run01 e run02 NON CONCLUSIVE (host reboot in
exec, dischi scartati). Run03 completa fino a esito reale:
GRUB menu/fallback PASS, gate mount.conf extraMounts PASS,
Welcome/Partitions/Users/Posizione Europe-Rome it_IT/Tastiera
Italian PASS, prima fase exec PASS, exec finale locale..services e
**shellprocess postinstall mkinitcpio PASS** (initramfs 223 MB:
fix extraMounts del FAIL run22 verificato), grubcfg PASS,
**bootloader FAIL**: `grub-mkconfig` exit 1 per grub-btrfs
"No snapshots found" alla prima installazione
(`41_snapshots-btrfs` print_error), `grub.cfg` mai scritto,
packages/umount saltati. Boot da disco FAIL (GRUB shell),
login/desktop installato/autotest/snapshot NOT TESTED.
T-INS-01 resta FAIL (causa nuova, non piu' /proc). Da fixare prima
di nuova ISO: grub-btrfs senza snapshot non deve far fallire
grub-mkconfig (snapshot iniziale in postinstall o exit 0), e fstab
target senza `subvol=/@` e senza righe @home/@snapshots/@var_log
(subvolumi creati e montati correttamente in installazione).
Evidenze `test-evidence/install-14-01/`, `install-14-02/`,
`install-14-03/` (session.log completo in run03).

## Riverifica E2E ISO 4b43b79 + fix 6e88285 (2026-12-22, install-15)

ISO testata `tushios-2026.12.21-231755-4b43b79-x86_64.iso` SHA256
`e153121dc4633da503f9c768a146b58d0f9487f4c201612158cddf40df4f3399`
(merge revamp-de 8f4ab1e, fix grub-btrfs/fstab b3199ed, suite unit
323 PASS). Verifica squashfs PASS (extraMounts, greeter solo-Intel,
keyring/reflector/flathub dopo graphical, pci=noaer, revamp
desktoptheme/icone/cursori).
Binario A stock: desktop live FAIL in TCG (nero 5/10 min), come
ISO9-14. Binario B dichiarato: GRUB/extraMounts/Welcome/Partitions/
Users PASS in install-15-01 e install-15-02, ma exec Calamares NON
CONCLUSIVA in entrambe (restart host/runtime a ~60 e ~55 min, dischi
cache=unsafe scartati): T-INS-01 completo NOT TESTED, nessun PASS
dichiarato per l'exec.
Replica livello 3 dichiarata (install-15-03-replica, dettaglio in
`test-evidence/install-15-03-replica/NOTES.md`): postinstall vero
RC0 con fstab rotta 14-03 riparata (subvol=/@ + righe
@home/@snapshots/@var_log), wrapper grub-btrfs installato, boot
disco Plymouth+SDDM revamp no-autologin PASS, login tester PASS,
desktop Plasma FAIL in TCG (ritorna a SDDM).
**Bug nuovo**: `41_tushios_fallback` set -u moriva nel source di
grub-mkconfig_lib (`grub_probe` unbound), grub-mkconfig falliva senza
scrivere grub.cfg. Fix 6e88285 + regressione test-session-fallback
66 PASS. Dopo fix nel guest: grub-mkconfig RC0 senza snapshot
(wrapper: "No snapshots found" exit 0), snapshot snapper creato e
voce snapshot in grub-btrfs.cfg, reboot da grub.cfg generato PASS.
Autotest installed: 51 PASS, 4 FAIL (BOOT-04 drkonqi TCG, APP-10
greeter X11 in VM senza Intel, INST-15, INST-17), 7 WARN, 3 SKIP.
ISO finale ricostruita col fix:
`tushios-2026.12.22-061654-6e88285-x86_64.iso` SHA256
`b97f5ecbce7f1051a1ee68096fa9ad6be27c167f6ed6bd426032cde2d1a26501`,
3246342144 byte, squashfs verificato (fix presente, extraMounts,
revamp). Boot/installazione di QUESTA ISO: NOT TESTED (contenuto
identico alla 4b43b79 salvo il fix 41_tushios_fallback validato nel
guest installato).
Hardware: Acer ISO13 PASS non ritestato, ASUS sddm manuale PASS,
boot normale ASUS NOT TESTED. BIOS/LUKS/dual-boot NOT TESTED.
