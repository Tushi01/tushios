# Audit ISO13 — Area A: Performance + KDE Plasma

Audit **statico e di sola lettura** del repo `~/workspace/tushios` (HEAD
`511cb39`, post-ISO12; ultima ISO buildata documentata: ISO11, 3,53 GiB,
1184 pkg — `docs/STATUS.md` sez. ISO11; `out/` contiene una ISO da 3,6 GB).
Nessuna modifica a codice/config: questo file è l'unico output. Le cifre
RAM/boot citate sono quelle già registrate in `docs/PERF-4GB.md`,
`docs/PERF-AUDIT.md`, `docs/TEST-REPORT.md`; dove non esiste misura è detto
esplicitamente "stima" o "da misurare". **Non esiste ancora nessuna misura
di boot/RAM su hardware reale o KVM**: tutti i tempi VM sono TCG
(emulazione) e non confrontabili col reale (PERF-4GB §10).

---

## 1. Stato attuale (con evidenze)

### 1.1 Tempi di boot noti

| Dato | Valore | Fonte / caveat |
|---|---|---|
| Boot systemd live, guest 3 GB TCG | 26,6 s kernel + 3 min 3,6 s userspace | PERF-4GB §1, run `boot-uefi-02`; **TCG, non rappresentativo** |
| Plymouth visibile ISO11 live TCG 4 GiB | ~60 s, desktop nero a 180/300 s | TEST-REPORT Run ISO11; limite llvmpipe noto, non tempo prodotto |
| Greeter/ksplash CPU, software vs GL (TCG) | 2,6–4,7% vs 169–183% | PERF-4GB §4; rapporto valido, assoluti no |
| Target dichiarato HW reale | desktop ≤60 s HDD, ≤35 s SSD SATA | PERF-4GB §10; **mai misurato** |
| Initramfs | ~213 MiB, di cui ~151 MiB hook `kms` senza autodetect (105,5 MiB firmware GSP NVIDIA) | PERF-AUDIT §1; `iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf:51` HOOKS con `kms` |
| Timeout GRUB | 5 s, live e installato | `iso/grub/grub.cfg:74`, `iso/airootfs/etc/default/grub:5` |
| Firstboot prima di SDDM | cap duro 30 s, lavoro veloce, locale-gen in background | `iso/airootfs/etc/systemd/system/tushios-firstboot.service:12,22` |
| Flathub/reflector | ritardati (uptime 120 s nello script), `Nice=10`+IO idle, niente `network-online` | `tushios-flathub.service:13-23`, `tushios-reflector-live.service:18-30` |
| Squashfs | zstd livello 15, blocco 1M | `iso/profiledef.sh:33`; decompressione veloce, costo solo in build |

Punti forti già in repo: ldconfig saltato in live
(`systemd/system/ldconfig.service.d/10-tushios-live.conf`), Plymouth con
timeout di quit (`plymouth-quit*.service.d/`, 10/20 s), greeter SDDM
Wayland con QtQuick software (`etc/sddm.conf.d/20-tushios-theme.conf:20,42`,
CPU greeter 183%→1,5% in bisezione ISO6), `LP_NUM_THREADS=1` per llvmpipe
(`etc/environment.d/10-tushios-llvmpipe.conf:18`).

Costi nuovi post-ISO10, permanenti anche nell'installato (airootfs copiato
da unpackfs): **watchdog sessione** a ogni boot, poll ogni 5 s finché la
sessione non è sana, attesa greeter fino a 900 s senza autologin
(`tushios-session-watchdog.service:20-26`, script `POLL=5`,
`GREETER_WAIT=900`); **bootlog timer** con 4 dump journal/GPU a
45 s/2/5/10 min **a ogni boot, per sempre**
(`tushios-bootlog.timer:9-14`, `Nice=10`/IO idle ma scrive su disco e
prova a scrivere su USB); **getty@tty2 e getty@tty3** abilitate
(`multi-user.target.wants/`). Singolarmente economici, insieme sono
diagnostica da alpha che resta nel prodotto finito.

### 1.2 Servizi abilitati (airootfs)

Symlink in `iso/airootfs/etc/systemd/system/*.wants/` + preset
`system-preset/10-tushios.preset` (disabilita networkd/resolved, righe
10-22). Modello complessivamente sano (PERF-AUDIT §2, riverificato):

- **Demoni residenti**: `sddm`, `NetworkManager`, `bluetooth`
  (condizionato all'adattatore), `systemd-timesyncd`, `systemd-oomd`,
  `grub-btrfsd` (condizionato `/.snapshots`,
  `grub-btrfsd.service.d/10-tushios.conf`), watchdog (transitorio).
- **Oneshot/socket/timer (costo ~zero a regime)**: `ufw`, `cups.socket`
  (solo socket, anche nell'installato:
  `packages/tushios-calamares-config/.../services-systemd.conf:30-32` —
  il vecchio finding "cupsd residente" di PERF-AUDIT §3.3 è **già
  corretto**), Plymouth, firstboot/flathub/reflector-live condizionati.
- **Timer**: `fstrim.timer`, `reflector.timer`, `snapper-cleanup/timeline`
  (condizionati a config root; cadenza giornaliera + limiti bassi scritti
  dal postinstall, `postinstall.sh:259-313`), `tushios-bootlog.timer`,
  `tushios-flathub.timer` (ogni 30 min finché Flathub non è configurato,
  poi condizione falsa: `tushios-flathub.timer:11-17`).
- **Assenze corrette**: niente PackageKit, snapd, Akonadi, telemetria
  (`skel/.config/PlasmaUserFeedback:10` FeedbackLevel=0), networkd e
  resolved mascherati, ModemManager/fwupd/switcheroo-control presenti come
  pacchetti (`iso/packages.x86_64:78,92,124`) ma non abilitati (D-Bus).
- **User session**: PipeWire/WirePlumber socket-activated, kactivitymanagerd
  ordinato prima di plasmashell (drop-in `plasma-*.service.d/`),
  `tushios-kwin-renderer` oneshot pre-kwin con timeout 15 s
  (`etc/systemd/user/tushios-kwin-renderer.service:18-23`), Discover
  notifier mascherato in skel (`autostart/org.kde.discover.notifier.desktop:17`
  Hidden=true, −30–60 MB stimati), Baloo spento
  (`skel/.config/baloofilerc:8`, riattivazione limitata a Home+solo nomi,
  righe 15-16).

**Autostart upstream non governati** (verificati nei pacchetti in cache
`.build-env`): `kdeconnect` installa
`/etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop` — il demone parte a
ogni login e ascolta in LAN (porte 1714-1764 aperte in
`etc/ufw/user.rules:18-25`) anche per chi non ha mai accoppiato un
telefono; non c'è maschera in skel. `plasma-workspace` porta in autostart
`gmenudbusmenuproxy` e `xembedsniproxy` (proxy per menu globale GTK e tray
XEmbed: utilità marginale su sessione Wayland-only) e
`plasma-fallback-session-restore`. Nessuno è censito nei doc perf.

### 1.3 RAM idle stimata

- Stima desktop sano installato: **0,75–1,2 GB** usati, ~2,6–3,0 GB
  available su 4 GB (PERF-4GB §2; kwin 150–280 MB, plasmashell 220–380 MB
  le voci grosse).
- Misure reali esistenti, entrambe con caveat: **1238 MiB** live con
  welcome+Konsole e plasmashell guasta (PERF-4GB §1); **~885 MiB** usati
  installato ISO9, guest 2304 MiB TCG (TEST-REPORT Run 09 cont.).
- Soglie autotest PERF-01 (warn 2048/fail 3200 MiB) dichiarate troppo
  larghe dagli stessi doc; proposta warn 1400/fail 1800 mai applicata
  (PERF-4GB §10).
- Welcome autostart: ritardo pre-Qt 25 s live / 8 s installato, dopo il
  pannello (`skel/.config/autostart/tushios-welcome.desktop:10,14`); a
  finestra chiusa non deve restare residente (da verificare con `ps`).

### 1.4 zram, sysctl, oomd, TRIM, mount

- **zram**: `etc/systemd/zram-generator.conf:5-7` —
  `min(ram/2, 4096)`, zstd, priorità 100. Su 4 GB → 2 GiB. Verdetto
  PERF-AUDIT §5: coerente, non toccare. Niente swap su disco, quindi
  niente ibernazione (scelta consapevole).
- **Sysctl**: `etc/sysctl.d/99-tushios.conf:4-10` — swappiness=100,
  page-cluster=0, watermark tarati per zram, inotify watches 524288.
  Hardening `98-...` senza costi perf rilevanti.
- **oomd**: abilitato con soglie 4 GB (SwapUsedLimit 85%, pressione
  50%/20 s) e opt-in slice scritti dal postinstall
  (`postinstall.sh:316-364`); in live parte senza opt-in (inerte o quasi).
- **TRIM SSD**: `fstrim.timer` abilitato in live e installato
  (`timers.target.wants/fstrim.timer`, `services-systemd.conf:33-35`)
  **e contemporaneamente** opzioni discard in fstab da
  `mount.conf:32-39`: Btrfs `discard=async`, ext4/xfs `discard` sincrono.
  Doppio meccanismo: su Btrfs async+fstrim è innocuo ma ridondante; su
  ext4 il discard sincrono può costare latenza in delete e il fstrim
  settimanale da solo basterebbe (modello Fedora/Ubuntu).
- **Mount**: Btrfs `compress=zstd:1,noatime` (`mount.conf:32`), noatime
  ovunque: buone scelte per HDD/4 GB.

### 1.5 Gestione energetica laptop

- **power-profiles-daemon è in ISO** (`iso/packages.x86_64:125`) ma
  **non è abilitato** da nessuna parte: nessun symlink wants, nessuna voce
  in preset o `services-systemd.conf` (grep su airootfs+calamares-config:
  zero occorrenze). Il pacchetto è D-Bus-activatable
  (`net.hadess.PowerProfiles` / `org.freedesktop.UPower.PowerProfiles`,
  verificato nel pacchetto 0.30 in cache), quindi applet batteria e
  PowerDevil *possono* svegliarlo on-demand — ma non è verificato in
  nessun test, e senza abilitazione non c'è garanzia che il profilo
  scelto sopravviva/ venga applicato dal boot. PERF-AUDIT §2 lo elenca tra
  i "non abilitati, partono via D-Bus" come scelta corretta: vero per il
  costo, ma il rovescio è che **i profili energetici non sono un prodotto
  testato**.
- **TLP assente** (corretto: confligge con ppd — `Conflicts=tlp.service`
  nella unit ppd — e duplicherebbe PowerDevil). Niente thermald,
  auto-cpufreq, powertop-tuning. Scelta giusta: un solo gestore (ppd +
  PowerDevil).
- **PowerDevil installato = default Plasma puri**: lo skel
  `powerdevilrc` è solo-live (niente dim/sospensione, righe 19-44) e il
  postinstall lo **cancella** da skel e home (`postinstall.sh:160-179`),
  insieme a `kscreenlockerrc`. Quindi sull'installato non esiste nessuna
  taratura TushiOS: timeout schermo/sospensione AC vs batteria, azione
  coperchio, batteria critica, luminosità: tutto default upstream, mai
  dichiarato né testato su laptop vero.
- Applet batteria e luminosità presenti in tray
  (`appletsrc:142-143,157-163`): l'interfaccia per i profili c'è già.

### 1.6 App preinstallate pesanti / duplicazioni

180 pacchetti espliciti (`iso/packages.x86_64`). Pesi da PERF-AUDIT §1
(ISO4, ordini di grandezza ancora validi) + delta successivi:

- Promesse spec, intoccabili senza decisione di prodotto: LibreOffice
  (~169 MiB sottoalbero), Firefox (~88 MiB), GIMP (~42 MiB), VLC+plugins.
- **Wine+umu-launcher** (`packages.x86_64:390-401`): delta ISO10 ~200 MiB,
  umu/lib32 ha spinto ISO11 a **3,53 GiB, sopra il target 2,5–3,5 GB**
  (STATUS ISO11). È oggi la voce che sfora, non le app classiche.
- Costi "di contorno": `qt6-webengine` 94,9 MiB solo per Discover;
  `webkit2gtk-4.1` 38,2 MiB solo per `gufw`; firmware totale 419 MiB
  (21%, prezzo live su HW ignoto); `linux-firmware-nvidia` 99,3 MiB +
  105,5 MiB in initramfs (gated su test HW, PERF-AUDIT §3.1).
- Duplicazioni minori già censite e giudicate non convenienti da tagliare
  (<2 MiB ciascuna): `print-manager`+`system-config-printer`,
  `filelight` vs `plasma-disks`/`kinfocenter`, `kwalletmanager`.
  Icone Breeze+Papirus entrambe necessarie (fallback). `xorg-server`
  tenuto per fallback greeter X11 (costo zero, già dipendenza SDDM).
- Wallpaper branding duplicato su disco (~17,6 MB installati, dedup in
  squashfs): `packages/tushios-branding/PKGBUILD:118-150` installa lo
  stesso PNG 1920 in 4 path e il 3840 in 2. Fix noto (symlink), mai fatto.
- Solo-live copiati nell'installato (calamares, syslinux, ecc., ~25 MiB):
  PERF-AUDIT §3.4, mai applicato.

### 1.7 KDE Plasma: tema, pannello, effetti, skel

Tutto in `iso/airootfs/etc/skel/.config/` (26 file). Stato:

- **Tema chiaro unico**: Breeze Light + accento #2563EB + icone Papirus +
  Inter (`kdeglobals:5-20`), GTK coerente chiaro
  (`gtk-3.0/settings.ini:4,11,14` e gtk-4.0 identico), cursori
  `breeze_cursors` 24 (`kcminputrc:2-3`, GTK idem), tema Plasma `default`
  (`plasmarc:6-7`). **Nessun preset scuro, nessuna commutazione
  automatica chiaro/scuro, nessuna luce notturna** configurata: chi vuole
  il dark deve scoprirlo in Impostazioni e GTK/cursori/sfondo non lo
  seguiranno in modo coordinato (i settings.ini GTK forzano
  `prefer-dark=0`).
- **Pannello/menu**: basso, flottante, 48 px, sempre visibile
  (`plasmashellrc:3-10`); Kickoff con icona tushios, preferiti pre-seedati
  (Firefox, Dolphin, Discover, Konsole, LibreOffice, Impostazioni),
  icontasks centrata con 4 launcher (`appletsrc:86-124`); tray con rete,
  volume, bluetooth, batteria, luminosità, clipboard, device notifier,
  notifiche (righe 141-175); orologio 24h con data (184-189). Niente
  widget sul desktop, niente showdesktop. Popup Start non centrabile
  (limite Kickoff documentato in `appletsrc:34-40`).
- **Effetti/animazioni**: blur attivo forza 4, noise 0
  (`kwinrc:14-15,41-47`); attivi solo dialogparent/fade/scale/squash/
  slidingpopups/overview/zoom; spenti wobbly/magic-lamp/translucency/
  diminactive/login (righe 16-39); `AnimationDurationFactor=0.7`
  (`kdeglobals:23`); `AllowTearing=false` (`kwinrc:10`); ombre medie,
  angoli arrotondati (`breezerc:3-6`); tooltip ritardo 0,7 s
  (`plasmarc:9-10`). È il profilo "leggero ma bello" di PERF-4GB §4,
  già ripulito dalle chiavi morte Plasma 5. Frame-time blur mai misurato.
- **Notifiche**: solo l'applet in tray. **Nessun `plasmanotifyrc`** in
  skel: durata popup, cronologia, DND, suoni, notifiche a schermo
  bloccato = default upstream non dichiarati.
- **Lockscreen**: in live disattivata (`kscreenlockerrc:14-18`, solo-live,
  cancellata dal postinstall). Installato: default Plasma, **nessuno
  sfondo/branding lockscreen** in skel, timeout default non scelto.
  Il greeter SDDM invece è brandizzato (tema tushios, sfondo PNG 1920).
- **Wallpaper**: `default.png` 1920×1080, 1,5 MB (`appletsrc:60-62`,
  FillMode=2); versione 3840 disponibile nel selettore ma non default:
  scelta giusta per RAM/fill-rate. Nessuna variante scura.
- **Multi-monitor**: nessuna config kscreen in skel (pacchetto presente,
  `packages.x86_64:135`); containment desktop e pannello con
  `lastScreen=0` (`appletsrc:52,68`), icontasks
  `showOnlyCurrentScreen=false` (riga 123). Conseguenza attesa: secondo
  monitor senza pannello (comportamento Plasma di serie) e layout mai
  testato/documentato; scaling frazionario, refresh misti, monitor
  primario: tutto da verificare su HW.
- **Scorciatoie** stile Windows complete (`kglobalshortcutsrc`: Meta,
  Meta+1..5, Meta+E, Meta+D, Meta+L, Meta+Shift+S, Alt+Tab/F4…).
- **Altro skel**: Dolphin thumbnailer potati (`dolphinrc:42`), doppio
  click (`kdeglobals:25`), Konsole profilo TushiOS, mimeapps, user-dirs.
  **Assenti**: `kscreenrc`/output config, config Night Color
  (`kwinrc` senza `[NightColor]`), `plasmanotifyrc`, preset dark,
  `powerdevilrc` per installato, config session-restore (default:
  ripristino sessione? da verificare — con 4 GB riaprire Firefox+LO al
  login è un costo nascosto).

### 1.8 Profili prestazionali: cosa esiste, cosa manca

| Profilo | Esiste | Manca |
|---|---|---|
| Balanced | Di fatto: default attuale (blur 4, anim 0,7, zram, oomd). ppd "balanced" se attivato via D-Bus | Dichiarazione/test; ppd non abilitato né verificato |
| Performance | Solo GameMode opt-in per-gioco (sotto) | Profilo sistema: ppd performance, `AllowTearing` per giochi, niente sospensione |
| Battery / risparmio | Applet batteria; PowerDevil default | ppd power-saver collegato ad AC/batteria, dim/suspend tarati, blur/animazioni ridotti, niente servizi rinviabili |
| Gaming | `tushios-gaming` (ISO11): finestra opt-in installa Steam/Heroic/Lutris/GameMode su clic, `gamemoderun` per-gioco con spunta, rilevamento GPU/Vulkan, GE-Proton letto da windows-apps (`docs/GAMING.md`). Niente preinstallato, niente kill | Integrazione col profilo energetico (ppd performance durante il gioco), DND notifiche in gioco, verifica e2e su GPU vera (gate aperto) |

Non esiste nessuno switch unico "profilo" né rilevamento RAM/GPU che
proponga un profilo leggero (ipotizzato in PERF-4GB §4 solo se T-PERF-04
fallisce su HW). Le leve sono sparse: ppd (energia), kwinrc (effetti),
kdeglobals (animazioni), baloo/discover (background), GameMode (gioco).

---

## 2. Problemi / duplicazioni / inefficienze (sintesi)

1. **Nessuna misura reale**: boot, RAM idle, frame-time blur, batteria
   sono stime o TCG. Ogni decisione perf è al buio finché non c'è un giro
   KVM/HW con i criteri PERF-4GB §10.
2. **ppd presente ma non abilitato/verificato** + PowerDevil installato
   senza taratura: su laptop i profili energetici sono un'incognita.
3. **KDE Connect demone sempre attivo** + porte LAN aperte, anche senza
   pairing; autostart proxy X11/GTK non censiti.
4. **Diagnostica alpha permanente**: bootlog 4 dump/boot e watchdog a
   ogni boot anche su installato sano; getty tty2+tty3.
5. **Doppio TRIM** (discard in fstab + fstrim.timer), con discard sincrono
   su ext4/xfs.
6. **ISO sopra target** (3,53 GiB) per Wine+umu/lib32; initramfs 213 MiB
   con firmware NVIDIA gated.
7. **KDE incompleto come prodotto**: niente dark/automatico/night-color,
   niente default notifiche, lockscreen installata non brandizzata e non
   tarata, multi-monitor mai provato, session-restore non deciso.
8. **Profili prestazionali inesistenti come concetto utente**: solo
   gaming opt-in; Balanced/Battery/Performance non selezionabili in modo
   coerente.
9. Micro: wallpaper duplicati su disco, solo-live nell'installato,
   GRUB 5 s, cache font/icone primo login non pre-generate (PERF-4GB §7),
   soglie autotest PERF troppo larghe.

---

## 3. Proposte (per priorità)

Formato: problema → miglioramento; file; rischio; impatto; test.

### Critica

**C1. Misura reale prima di qualsiasi tuning.**
Problema: zero dati HW/KVM (boot, RAM, blur, batteria). Miglioramento:
giro di misura su KVM (virgl) + almeno un laptop 4 GB vero (X541U) con
protocollo PERF-4GB §10: `systemd-analyze`, blame, critical-chain,
`free` a desktop sano (welcome chiusa, +2 min), `ps` RSS top, PSI,
T-PERF-03 (Firefox 5 schede+Writer+VLC), frame-time blur on/off,
`powerprofilesctl get` e consumo a riposo. File: solo evidenze
`docs/test-evidence/` + aggiornamento PERF-4GB §1/§10, soglie autotest
PERF-01 → warn 1400/fail 1800. Rischio: nessuno (solo misura). Impatto:
sblocca tutte le decisioni sotto; stabilità invariata. Test: è esso
stesso il test; ripetere a ogni ISO e registrare regressioni >20%.

### Alta

**A1. Abilitare e verificare power-profiles-daemon.**
Problema: ppd in ISO ma non abilitato; profili batteria/performance
affidati ad attivazione D-Bus mai provata (§1.5). Miglioramento:
symlink `graphical.target.wants/power-profiles-daemon.service` in
airootfs + voce in `services-systemd.conf` (mandatory=false) + preset;
default balanced, power-saver automatico su batteria se PowerDevil/ppd
lo supportano nella versione in ISO (verificare). Niente TLP (conflitto
dichiarato nella unit ppd). File: `iso/airootfs/etc/systemd/`,
`packages/tushios-calamares-config/.../services-systemd.conf`,
`docs/PERF-4GB.md`. Rischio: basso (demone piccolo, D-Bus già possibile
oggi; su desktop senza batteria resta inerte). Impatto: profili reali da
applet batteria, autonomia laptop; RAM +pochi MB. Test: laptop vero o VM
con batteria emulata: `powerprofilesctl`, cambio profilo da applet,
persistenza dopo reboot, AC↔batteria, nessun conflitto con PowerDevil.

**A2. Taratura PowerDevil per l'installato (non solo cancellazione live).**
Problema: postinstall cancella `powerdevilrc` → default upstream non
scelti (§1.5). Miglioramento: il postinstall scrive un `powerdevilrc`
installato TushiOS (es. AC: dim 10 min/schermo off 15/sospensione mai;
Batteria: dim 3/schermo off 5/sospensione 15; coperchio = sospensione;
batteria critica = ibernazione esclusa, spegnimento/sospensione) e un
`kscreenlockerrc` installato (autolock 10 min, lock on resume, sfondo
TushiOS). File: `postinstall.sh` passo 6, eventuale template in
calamares-config. Rischio: medio-basso (chiavi Plasma 6 da verificare
nella versione in ISO; un valore sbagliato = sospensione a sorpresa).
Impatto: autonomia e sicurezza percepita; zero costo RAM. Test: installato
in VM + laptop: idle AC/batteria, coperchio, resume, lock.

**A3. KDE Connect: demone solo se serve.**
Problema: demone autostart + porte LAN aperte per tutti, anche senza
telefono accoppiato (§1.2). Miglioramento: maschera autostart in skel
come Discover notifier, con riattivazione guidata dalla welcome
("Collega il telefono" → rimuove maschera/avvia demone); in alternativa
lasciare attivo ma documentare costo e chiudere le porte finché non c'è
pairing (più complesso). File: `skel/.config/autostart/org.kde.kdeconnect.daemon.desktop`
(Hidden=true), welcome, `etc/ufw/user.rules`. Rischio: basso; chi lo usa
deve fare un clic in più la prima volta. Impatto: −1 demone residente
(stima 20–50 MB, da misurare in C1), superficie LAN ridotta. Test:
login senza processo kdeconnectd; attivazione da welcome; pairing vero.

**A4. Diagnostica alpha a scadenza: bootlog/watchdog/getty.**
Problema: bootlog 4 dump a ogni boot per sempre, watchdog e 2 getty
extra anche su installato sano (§1.1). Miglioramento: bootlog solo in
live (ConditionKernelCommandLine=archisolabel) o solo primi N boot /
finché esiste un marker "sessione sana"; watchdog resta (è rete di
sicurezza) ma esce subito a sessione sana verificata (già così) e va
documentato il costo; getty tty3 resta, tty2 valutare. File:
`tushios-bootlog.timer/.service`, `tushios-session-watchdog.service`,
wants getty. Rischio: basso se la condizione live è corretta; perdere
evidenze su installato che si rompe dopo (mitigabile: bootlog manuale da
recovery/emergency). Impatto: meno I/O nei primi 10 min, boot più pulito.
Test: boot live (dump presente), boot installato (assente), recovery.

**A5. Profili utente Balanced / Battery / Performance / Gaming (design).**
Problema: leve sparse, nessun concetto unico (§1.8). Miglioramento in due
passi: (1) appoggiarsi a ppd+applet batteria come UI dei tre profili
energetici (niente UI nuova), collegando Battery→blur ridotto o spento +
AnimationDurationFactor più basso via script utente che scrive kwinrc/
kdeglobals e ricarica KWin; (2) Gaming = GameMode esistente + ppd
performance temporaneo + DND durante il gioco, dentro `tushios-gaming`.
Niente demone nuovo, niente kill di processi. File: `packages/tushios-gaming/`,
eventuale `tushios-profile` script + skel, docs/GAMING.md, PERF-4GB.
Rischio: medio (scrivere config utente da script: idempotenza, rispetto
delle modifiche manuali, rollback al profilo precedente). Impatto:
prestazioni/autonomia percepibili e vendibili ("modalità Batteria/Gaming"
come Windows). Test: cambio profilo avanti/indietro senza perdere
impostazioni utente, gioco vero con `gamemoded -s` + ppd performance,
batteria con blur off misurato (C1).

**A6. ISO rientro target / initramfs.**
Problema: 3,53 GiB > target; initramfs 213 MiB (§1.6). Miglioramento:
decisione di prodotto su umu/lib32 (on-demand come GE-Proton invece che
in ISO?) e test boot dedicato per hook `kms`/firmware NVIDIA in
initramfs (PERF-AUDIT §3.1, INITRAMFS §5): −105 MiB initramfs ≈ secondi
da USB2/HDD. File: `iso/packages.x86_64`, `mkinitcpio.conf.d/tushios.conf`.
Rischio: alto senza test HW Intel/AMD/NVIDIA (nouveau senza GSP). Impatto:
boot da supporti lenti, download ISO. Test: matrice boot HW/VM per GPU,
installato con driver NVIDIA opzionale.

### Media

**M1. Tema scuro + automatico + luce notturna.**
Problema: solo chiaro forzato anche in GTK (§1.7). Miglioramento: preset
Breeze Dark coordinato (kdeglobals, GTK settings, cursori, wallpaper
scuro) selezionabile da welcome/Impostazioni, commutazione automatica
tramite le impostazioni Plasma 6.8 se supportata (verificare chiavi),
Night Color con orari di default spento ma proposto. File: skel
(`kdeglobals`, `gtk-*/settings.ini`, `kwinrc` [NightColor]), welcome,
branding (wallpaper dark). Rischio: basso (config), medio visivo
(contrasti accento su scuro da rivedere). Impatto: prodotto completo
stile Win11, zero costo perf. Test: screenshot chiaro/scuro, app GTK/Qt,
SDDM/lockscreen coerenti, riavvio sessione.

**M2. Default notifiche e lockscreen installata.**
Problema: nessun `plasmanotifyrc`, lockscreen default non brandizzata
(§1.7). Miglioramento: skel installato con durata popup, cronologia,
DND di default off ma scorciatoia, notifiche su lockscreen nascoste;
sfondo lockscreen TushiOS. Attenzione alla separazione live/installato
(come powerdevilrc: file live ≠ file installato, gestiti dal postinstall).
File: skel, `postinstall.sh`. Rischio: basso. Impatto: UX/privacy.
Test: notifica di prova, DND, lock/unlock, resume.

**M3. Multi-monitor: decidere e provare.**
Problema: pannello solo su schermo 0, mai testato (§1.7). Miglioramento:
decisione prodotto (pannello replicato su ogni monitor stile Windows o
solo primario), eventuale config kscreen di default prudente, icontasks
per-schermo coerente con la decisione. File: `appletsrc`, eventuale
skel kscreen, docs. Rischio: medio (appletsrc riscritto da Plasma,
UUID/activity). Impatto: utenti con docking/secondo schermo. Test:
VM 2 display + HW: hotplug, primario, scaling 100/125/150%, pannello e
wallpaper su entrambi, sospensione/risveglio.

**M4. TRIM unico: via discard sincrono ext4/xfs.**
Problema: doppio TRIM (§1.4). Miglioramento: tenere `fstrim.timer`
settimanale per tutti; Btrfs `discard=async` può restare (o via anche
lui per uniformità), ext4/xfs senza `discard`. File:
`packages/tushios-calamares-config/.../mount.conf:32-39`. Rischio: basso
(modello Fedora). Impatto: latenza delete su SSD ext4, wear prevedibile.
Test: installazione ext4 e Btrfs, `findmnt` opzioni, `systemctl status
fstrim.timer`, `fstrim -v` manuale.

**M5. Autostart proxy e session-restore: censire e decidere.**
Problema: `gmenudbusmenuproxy`, `xembedsniproxy`,
`plasma-fallback-session-restore` partono senza decisione (§1.2);
session-restore default non noto. Miglioramento: misurare RSS in C1;
mascherare i proxy se inutili su Wayland-only (verificare tray app
X11/Wine e menu globale GTK prima), impostare esplicitamente
session-restore (consigliato: non riaprire tutto su 4 GB, o chiedere).
File: skel autostart maschere, `ksmserverrc` in skel. Rischio: medio
(tray di app Wine/X11 potrebbe rompersi senza xembedsniproxy). Impatto:
pochi MB e meno processi; login più leggero se niente restore. Test:
login, tray app X11/Wine, logout/login con app aperte.

**M6. Primo login: cache font/icone pre-generate.**
Problema: possibile picco CPU/I/O al primo login per cache fontconfig e
Papirus (PERF-4GB §7, mai misurato). Miglioramento: verificare in C1;
se reale, pre-generare in immagine/firstboot a bassa priorità. File:
firstboot o build. Rischio: basso. Impatto: primo desktop più reattivo.
Test: primo login cronometrato, `~/.cache/fontconfig` presente.

### Bassa

**B1. GRUB timeout 5 s → 3 s** (installato; live tenere 5 per scelta
fallback). File: `etc/default/grub:5`. Rischio: basso (menu comunque
richiamabile). Impatto: −2 s percepiti a ogni boot. Test: boot normale e
accesso recovery/snapshot.

**B2. Wallpaper branding: symlink invece di copie** (−10 MB disco,
PERF-AUDIT §3.6). File: `packages/tushios-branding/PKGBUILD:118-150`
(pkgrel). Rischio: nullo visivo. Test: selettore wallpaper, SDDM, desktop.

**B3. Rimozione post-install dei solo-live** (~25 MiB, PERF-AUDIT §3.4)
con `|| log WARN`. File: `postinstall.sh`. Rischio: medio-basso.
Test: giro installazione completo.

**B4. Duplicazioni GUI minori** (`system-config-printer`, `filelight`,
`kwalletmanager`): risparmio <2 MiB l'una, già giudicate non convenienti
(PERF-AUDIT §1). Solo se si fa una revisione app di prodotto. Rischio:
feature in meno per neofiti. Test: stampa/scansione, gestione wallet.

**B5. `gufw`/webkit2gtk e Discover/qt6-webengine**: −41/−95 MiB solo
rinunciando a GUI firewall o Discover (spec). Rivalutare solo se ISO
sfora ancora dopo A6. Rischio: prodotto. Test: n/a finché non deciso.

---

## 4. Verdetto

La base performance è **già buona e coerente** per 4 GB: zram/sysctl/oomd
tarati, Baloo e Discover notifier spenti, servizi quasi tutti
socket/timer/condizionati, effetti KDE leggeri ma presenti, niente
doppioni grossi. I buchi non sono di tuning ma di **prodotto e misura**:
nessun dato reale, energia laptop non governata (ppd non abilitato,
PowerDevil senza taratura), profili prestazionali inesistenti come
concetto, KDE senza dark/notifiche/lockscreen/multi-monitor decisi, e
diagnostica da alpha che resta accesa nell'installato. Ordine consigliato:
C1 (misura) → A1+A2 (energia) → A3+A4 (background) → A5 (profili) →
M1-M3 (KDE completo) → A6 (peso ISO, gated HW).
