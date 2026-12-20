# Audit firstboot / primo avvio — 2026-12-20

Audit **statico** (lettura di `iso/airootfs`, `iso/profiledef.sh` e, in sola
lettura, `packages/tushios-calamares-config` + `packages/tushios-welcome`).
Nessun boot eseguito qui: l'unico QEMU è dell'agente VM su ISO5. Le
affermazioni marcate "da verificare in VM" sono inferenze da unit/script,
non osservazioni runtime. I fix qui sotto **richiedono rebuild ISO** per
essere veri in live/installato; ISO5 non li contiene.

## 1. Inventario: cosa gira al primo boot

| Componente | Quando | Rete | Stamp/condizione | Se fallisce | Retry |
|---|---|---|---|---|---|
| `tushios-firstboot.service` (locale-gen fallback, home live da skel, kxkbrc live, user-dirs) | ogni boot finché manca il marker; `Before=sddm` (**unico che può ritardare il login**, `TimeoutStartSec=120`) | no | `/var/lib/tushios/firstboot-done`, scritto solo a successo; in live effimero → gira a ogni boot live (voluto) | exit 0 sempre, log solo journal; marker assente | boot successivo |
| `tushios-flathub.service` (remote Flathub `--system` + appstream su installato) | boot, parallelo al login (nessun `Before=display-manager`) | sì: attesa rotta default ≤60 s (v4 **e** v6), `remote-add` timeout 60 s, appstream timeout 120 s | `/var/lib/tushios/flathub-done` solo a successo + `ConditionPathExists` | exit 0, journal only; Discover senza Flathub | **dispatcher NM a connessione attiva, timer ogni 30 min, boot successivo** (prima: solo reboot) |
| `tushios-flathub.timer` (nuovo) | `*:0/30` + delay casuale 5 min, finché manca lo stamp | — | `ConditionPathExists=!flathub-done` sul timer stesso | — | — |
| Dispatcher NM `99-tushios-firstboot` (nuovo) | eventi `up` / `connectivity-change` | — | unit condizionate: a regime costo nullo | exit 0 sempre, `--no-block` | — |
| `tushios-reflector-live.service` (mirrorlist, solo live) | boot live, parallelo al login | sì: attesa rotta ≤60 s, reflector timeout 150 s | `ConditionKernelCommandLine=archisolabel` + stamp `/run/tushios/reflector-done` solo a successo (una volta a sessione) | resta geo mirror; journal only | **dispatcher NM a connessione attiva** (prima: mai in sessione) |
| `reflector.timer` (pacchetto, installato) | settimanale, `Persistent=true`, delay casuale 12 h | sì | drop-in nuovo: `ConditionKernelCommandLine=!archisolabel` su `reflector.service` (niente duplicati in live lunga / riscrittura mirrorlist durante installazione) | unit failed nel journal, mirrorlist vecchio resta | settimana successiva (vedi proposte) |
| Welcome autostart (`tushios-welcome --autostart`, skel maschera `/etc/xdg/autostart` del pacchetto) | primo login; live sempre, installato una volta | no | `~/.config/tushios-welcome/welcome-done`, scritto **dopo** `win.show()` (buono: crash prima → riprova al login dopo) | finestra assente, nessun segnale | login successivo se stamp assente |
| Discover notifier | **mascherato** in skel (`Hidden=true`, perf I1) | — | — | niente check aggiornamenti Flatpak/fwupd in background; Discover si aggiorna all'apertura | — |
| Snapper timeline/cleanup timer | giornaliero (tarato postinstall), cleanup giornaliero | no | `ConditionPathExists=/etc/snapper/configs/root` (config creata dal postinstall Calamares solo con root Btrfs; in live/ext4 saltati in silenzio) | journal | scadenza successiva |
| `grub-btrfsd` | demone inotify | no | `ConditionPathExists=/.snapshots` + `inotifywait` (in live/ext4 non parte) | journal | — |
| `fstrim.timer` | settimanale `Persistent` | no | nessuna: in sessione live lunga può scattare (trim su overlay/montaggi: innocuo, al più lento) | journal | settimana successiva |
| `systemd-timesyncd` | sysinit, demone | NTP quando c'è rete | — | RTC sbagliata resta finché non c'è rete | continuo |
| NetworkManager, bluetooth, ufw, systemd-oomd, cups.socket, Plymouth | boot (symlink wants in airootfs, copiati nell'installato; services-systemd + postinstall come rete di sicurezza) | NM sì | bluetooth condizionato all'adattatore upstream | journal | — |
| machine-id | live: nessun file in airootfs → generato da systemd nell'overlay (effimero); installato: modulo Calamares `machineid` | no | — | — | da verificare in VM (autotest INST-13 lo controlla) |
| Chiavi host SSH | **mai di serie**: openssh installato ma sshd non abilitato (niente symlink/preset/Calamares), nessuna chiave in airootfs → le installazioni non condividono chiavi. Se l'utente abilita sshd, la generazione avviene lì (Arch: `ExecStartPre=ssh-keygen -A`, da verificare in VM) | no | hardening drop-in già presente | — | — |
| Cache font/icone, appstream di sistema | **non al firstboot**: hook pacman in build/aggiornamento; cache font utente al primo uso. Appstream Flatpak: ora scaricato da `tushios-flathub` su installato (best-effort); in live no (overlay in RAM), lo scarica Discover se aperto | appstream sì | stamp legato al remote, non all'appstream | Discover aggiorna all'apertura | — |
| Postinstall Calamares (installazione, non boot) | chroot: rimozione config live (autologin, polkit, sudoers), skel nelle home, snapper config, tentativo `flatpak remote-add` timeout 60 s | tenta | nessuno stamp: se riesce, al primo boot `tushios-flathub` fa appstream+stamp; se fallisce (installazione offline, comune) ci pensa il firstboot | log Calamares only | firstboot come sopra |

**Login bloccato dalla rete?** No. `NetworkManager-wait-online` non è
abilitato (niente symlink/preset/Calamares; `systemd-networkd-wait-online`
è mascherato), quindi `network-online.target` era raggiunto subito; in più
flathub/reflector non hanno `Before=graphical/sddm`, quindi anche i loro
180–300 s massimi scorrono in parallelo al login. Con i fix il
`Wants=network-online.target` è rimosso del tutto (rilievo perf §3.7:
prima flathub lo tirava a ogni boot per sempre, anche a remote presente).
L'unico ritardo possibile al login è `tushios-firstboot` (locale/home,
≤120 s, solo finché manca il marker; in live a ogni boot ma con locale già
generata in build il passo è un controllo `locale -a`).

**Live vs installato.** Live: utente `tushios` autologin, polkit YES per
azioni note (regola 49, rimossa dal postinstall), sudo NOPASSWD, tutto
effimero (stamp compresi: flathub/reflector rifatti a ogni boot live,
appstream escluso di proposito). Installato: utente wheel con password,
polkit default — installare un Flatpak di sistema da Discover chiede la
password admin (`org.freedesktop.Flatpak.*`, default upstream da verificare
in VM): è il comportamento atteso per un ex-Windows? Vedi proposte.
Il remote è `--system` (root service, niente polkit per crearlo); nessun
remote utente viene creato.

**Idempotenza / spegnimento a metà.** Stamp solo a successo ovunque;
`remote-add --if-not-exists`; reflector scrive il mirrorlist solo a fine
corsa; copia skel ora no-clobber con marker `~/.config/tushios-skel-done`
(prima: copia solo se `~/.config` mancava → copia interrotta a metà =
layout parziale per sempre) e come utente, senza `chown -R` sull'intera
home a ogni retry (prima: home grande/disco lento → timeout 120 s prima di
SDDM a ogni boot senza mai scrivere il marker). Dispatcher+timer+boot
possono chiedere la stessa unit insieme: systemd serializza.

**Log e utente zero-terminale.** Tutti i fallimenti firstboot sono exit 0 +
journal (`journalctl -u tushios-flathub.service` ecc.): nessuna unit
"failed", nessuna notifica. L'utente vede solo il sintomo (Discover vuoto,
mirror lenti). È una scelta coerente col "mai bloccare il boot", ma senza
un segnale in GUI il sintomo è inspiegabile per un neofita → proposta
welcome qui sotto.

## 2. Scenari killer

| Scenario | Prima dei fix | Dopo i fix (rebuild) |
|---|---|---|
| Primo login senza Wi-Fi, rete collegata dopo (ore o una settimana, senza reboot) | **Discover senza Flathub per tutta la sessione**; retry solo al reboot. Idem mirrorlist live | Dispatcher NM ritenta a connessione attiva; timer 30 min come backstop. Discover si popola (se già aperto vuoto, potrebbe servire riaprirlo/refresh: da verificare in VM) |
| Installazione offline, primo boot installato offline, Wi-Fi il giorno dopo senza reboot | come sopra | come sopra |
| Captive portal (rotta presente, internet no) | `remote-add`/reflector falliscono, retry al reboot | Dispatcher `up` può scattare prima del login al portale e fallire; timer riprova entro ~30 min. `connectivity-change` potrebbe non scattare: NM non ha `[connectivity]` configurato in airootfs (check di connettività non attivo di serie; abilitarlo è una scelta privacy/superficie di rete, non fatta qui) |
| RTC sbagliata (dual-boot Windows, batteria CMOS) | TLS reflector/flathub fallisce se l'errore è grande (mesi/anni; 1–2 h da RTC locale di solito innocui per i certificati); retry al reboot, quando timesyncd ha già corretto | timesyncd corregge appena c'è rete; dispatcher può precedere la correzione, timer riprova dopo. Nessun ordinamento forzato su `time-sync.target` (bloccherebbe offline) |
| IPv6-only | **Bug**: controllo rotta solo IPv4 (`ip route`) → attesa 60 s e rinuncia anche con rete v6 funzionante | controllo anche `ip -6 route`; dl.flathub.org e mirror https restano da verificare su rete v6-only reale |
| Disco quasi pieno | remote-add/appstream falliscono in silenzio, retry al reboot | stamp non scritto → retry dispatcher/timer; appstream best-effort non blocca lo stamp del remote (niente riscaricamenti a vuoto ogni 30 min). Discover continuerà a fallire gli install finché non si libera spazio: nessun segnale GUI dedicato |
| Mirror Arch lento/giù | live: reflector falliva al boot senza Wi-Fi e non riprovava; installato: `reflector.timer` settimanale, se fallisce offline si aspetta una settimana, mirrorlist vecchio resta (geo fallback in live) | live: attesa rotta + retry dispatcher + timeout espliciti 5 s/5 s in `reflector.conf`. Installato: invariato (proposta sotto) |
| Remote aggiunto, appstream mai scaricato | Discover vuoto/lento alla prima apertura; notifier mascherato = nessun preload; prima apertura offline = vuoto senza spiegazione | appstream scaricato da firstboot su installato appena c'è rete; in live resta a Discover |

## 3. Fix applicati (airootfs + profiledef, richiedono rebuild)

1. `usr/local/bin/tushios-firstboot`: modalità `flathub` con stamp solo a
   successo, rotta v4+v6, appstream su installato; nuova modalità
   `reflector` (attesa rotta, stamp `/run` solo a successo, solo live);
   skel no-clobber con marker e copia come utente (via `chown -R`);
   kxkbrc italiano solo in live vera (cmdline archiso), non più imposto a
   un installato il cui utente si chiama "tushios" sopra la scelta
   Calamares; marker non scritto = log esplicito.
2. `tushios-flathub.service`: via `Wants=network-online.target`,
   `ConditionPathExists=!flathub-done`, timeout 300 s.
3. `tushios-flathub.timer` nuovo (+ symlink `timers.target.wants`):
   retry ogni 30 min finché manca lo stamp.
4. `etc/NetworkManager/dispatcher.d/99-tushios-firstboot` nuovo
   (+ `0:0:755` in `profiledef.sh`, altrimenti NM lo ignora in silenzio):
   retry immediato a connessione attiva.
5. `tushios-reflector-live.service`: via `network-online`, script con
   attesa/retry/stamp, timeout 240 s.
6. `reflector.service.d/10-tushios-live.conf` nuovo: niente
   `reflector.service` da timer in live.
7. `etc/xdg/reflector/reflector.conf`: `--connection-timeout 5
   --download-timeout 5` espliciti.

Validazione statica: `bash -n` su script/dispatcher/profiledef OK;
`systemd-analyze verify` (host Ubuntu, systemd 255, `SYSTEMD_UNIT_PATH`
su airootfs) sulle 4 unit: nessun errore di sintassi, solo ExecStart
assente sull'host (atteso); drop-in reflector verificato contro unit
stub; `systemd-analyze calendar '*:0/30'` valido. Limiti: niente
verifica di ordinamento/condizioni a runtime, niente flatpak/reflector
reali, `cp -rn --preserve=mode,timestamps` come utente non provato in
guest (permessi host non lo permettevano): tutto nella checklist VM.

## 4. Proposte non applicate (toccano `packages/` o scelte di prodotto)

- **Welcome (packages/tushios-welcome)**: controllo salute al primo
  avvio — se manca il remote Flathub o Discover è vuoto, mostrarlo in
  italiano semplice con pulsante "Configura le app" (che riavvia
  `tushios-flathub` via polkit/pkexec o spiega di collegare il Wi-Fi).
  È l'unico modo perché un utente zero-terminale capisca un fallimento
  firstboot. Stesso discorso per spazio disco quasi pieno.
- **Postinstall Calamares (packages/tushios-calamares-config)**:
  `flatpak remote-add --system` esplicito (oggi implicito da root in
  chroot: funziona, ma è fragile da leggere). Non scrivere lì lo stamp
  flathub: salterebbe l'appstream del primo boot.
- **Reflector installato**: retry in sessione se il timer settimanale
  fallisce offline (es. dispatcher con stamp settimanale proprio, o
  `OnFailure=` che riprogramma). Oggi: fino a una settimana di mirror
  vecchi; di solito innocuo, killer solo se il mirror in lista muore.
- **Discover/polkit installato**: decidere se installare Flatpak di
  sistema deve chiedere la password ogni volta (default upstream) o
  `auth_admin_keep`/regola per wheel; per un ex-Windows la richiesta
  ripetuta sembra un errore. Da verificare prima il comportamento reale.
- **NM connectivity check**: abilitarlo renderebbe `connectivity-change`
  affidabile sui captive portal, al costo di ping periodici a un URI
  esterno (privacy/superficie di rete): decisione da audit rete, non qui.

## 5. Checklist VM (dopo rebuild con questi fix)

Live, NAT scollegata all'avvio:
- [ ] Boot live senza rete: login/autologin non ritardato da
      flathub/reflector; `systemctl status tushios-flathub
      tushios-reflector-live` = success (exit 0) con log "nessuna rete";
      Discover aperto = vuoto senza crash.
- [ ] Collegare NAT/Wi-Fi **senza reboot**: entro ~1 min
      `flatpak remotes --system` mostra flathub e
      `/etc/pacman.d/mirrorlist` è riscritto da reflector
      (`journalctl -u tushios-flathub -u tushios-reflector-live`);
      stamp `/var/lib/tushios/flathub-done` e `/run/tushios/reflector-done`
      presenti; scollegare/ricollegare la rete non rilancia reflector.
- [ ] Discover riaperto (o refresh) dopo il collegamento: catalogo
      Flathub popolato; annotare se serve riavvio di Discover.
- [ ] Sessione live lunga (>1 h): `reflector.service` non scatta da
      timer (`systemctl status reflector.service` skipped/inactive).

Installato (installazione fatta offline se possibile):
- [ ] Primo boot senza rete: login normale, welcome mostrata una volta
      sola, niente attese rete al login.
- [ ] Collegare Wi-Fi senza reboot: Flathub + appstream entro ~2 min,
      Discover popolato alla prima apertura; `tushios-flathub.timer`
      inattivo ai boot successivi (`systemctl list-timers`).
- [ ] Reboot a rete attiva: flathub unit skipped per condizione,
      nessun `network-online.target` tirato da unit TushiOS
      (`systemctl list-dependencies` / journal).
- [ ] Utente installato chiamato "tushios" con layout tastiera non-IT
      scelto in Calamares: kxkbrc non imposto, layout scelto rispettato.
- [ ] Installare un'app Flatpak da Discover: annotare richieste
      password polkit (prima e seconda app).
- [ ] `systemctl enable --now sshd` (solo test): chiavi host generate
      al momento, login solo a chiave.
- [ ] Ora RTC indietro di 2 anni + rete: flathub/reflector falliscono,
      timesyncd corregge, retry timer/dispatcher riesce senza reboot
      (o annotare il tempo reale di recupero).
- [ ] Disco quasi pieno (riempire fino a ~200 MB liberi): boot e login
      OK, nessun loop di download appstream, log chiari nel journal.
