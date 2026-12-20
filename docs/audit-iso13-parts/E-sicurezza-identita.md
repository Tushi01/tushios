# Audit ISO13 — Area E: Sicurezza + Identità visiva

> **Piano: ISO13** (correzione rispetto alla prima assegnazione ISO13; il percorso
> del file resta quello richiesto). Data audit: 2026-12-20. HEAD osservato:
> `511cb39`. Solo audit statico del repo `~/workspace/tushios`: nessun codice
> eseguito, nessuna build, nessuna VM, nessun commit. Le affermazioni
> "verificato" qui sotto significano *verificato leggendo file/config*, non a
> runtime, salvo dove cito evidenze già presenti in `docs/STATUS.md` /
> `docs/TEST-REPORT.md` / `docs/test-evidence/`.
>
> **Priorità esplicita di Tushi (punto 13): identità visiva/coerenza = priorità
> alta.** In questo report le proposte di identità stanno quindi allo stesso
> livello dei blocker di sicurezza pre-release, non in coda come "polish se
> resta tempo". Obiettivo dichiarato: prodotto completo e riconoscibile, non
> "Arch modificata" — l'utente deve vedere TushiOS a ogni superficie, dalla
> prima schermata di boot all'ultima finestra di dialogo.

## Verdetto in una frase

**Sicurezza:** la base è sorprendentemente matura per un'alpha (ufw deny-in,
helper pkexec con allowlist e `auth_admin_keep`, live/installato separati con
rimozione dei residui, hardening sysctl/sshd/avahi/bluetooth), ma restano tre
buchi strutturali pre-release — **repo `tushios-*` non firmato/non aggiornabile,
Secure Boot non firmato, LUKS implementato ma non provato end-to-end** — più un
rischio privacy nuovo e non documentato (**bootlog diagnostico automatico**).
**Identità:** il brand esiste ed è buono (logo squircle, gradiente
ciano→blu→viola, wallpaper bloom, palette documentata, SDDM/welcome/Calamares
in palette), ma **non arriva ovunque**: GRUB installato senza tema, lockscreen
e ksplash stock, nessun tema globale/color-scheme "TushiOS" (solo override in
skel sopra Breeze Light/Papirus/default), icone delle app `tushios-*` generiche,
app Gaming con UI stock, nessuna variante scura coordinata. È esattamente il
tipo di incoerenza che fa percepire "Arch modificata" invece di "prodotto".

## Matrice priorità (ISO13)

| Pri | Tema | Perché |
|---|---|---|
| **P0** | Identità: chiudere le superfici stock (GRUB installato, lockscreen/ksplash, tema globale TushiOS chiaro+scuro, icone app coordinate, UI Gaming, design system condiviso) + set screenshot completo di verifica | Punto 13, priorità esplicita. Senza prova visiva per superficie non è "fatto" |
| **P0** | Sicurezza pre-release: firma repo/ISO + keyring vero + `[tushios]` Required HTTPS; altrimenti dichiarare alpha non aggiornabile nella parte TushiOS | Oggi un fix di sicurezza in welcome/updater/helper non può raggiungere chi ha installato |
| **P0** | LUKS: test installazione+boot+snapshot end-to-end o dichiarazione "sperimentale" ovunque l'utente decide | Checkbox presente in installer = promessa; LUKS1/PBKDF2 e doppia passphrase vanno provati e spiegati |
| **P1** | Bootlog: permessi/consenso/redazione/documentazione privacy; revisione live (getty tty2/3, polkit prefix, avviso fisico) | Nuova superficie post-audit precedente, non coperta da PRIVACY/SECURITY-AUDIT |
| **P1** | Secure Boot: test reale procedura sbctl su hardware/VM OVMF con chiavi, o roadmap shim/UKI esplicita | Doc onesta ma mai provata; dual-boot Windows 11 è il pubblico target |
| **P1** | Backup kup: config guidata, prova ripristino, doc aggiornata (BACKUP.md è fermo a ISO5), cifratura disco esterno | kup è in ISO da ISO6 ma senza piano preconfigurato né prova GUI registrata |
| **P2** | Hardening residuo: `LocalFileSigLevel`, lock updater 0666, integrità file periodica (paccheck/scrub/smartd), KDE Connect prompt, DNS DoT | Migliorie reali, non bloccanti per ISO13 |

---

# PARTE 1 — SICUREZZA

## 1.1 Stato ed evidenze per area richiesta

### Firewall ufw — buono, con eccezioni note e documentate

- Pacchetti `ufw` + `gufw` in `iso/packages.x86_64:89-90`; servizio abilitato
  in live (symlink `multi-user.target.wants/ufw.service`) e installato
  (`services-systemd.conf` mandatory + postinstall passo 4:
  `default deny incoming / allow outgoing / deny routed`, `--force enable`).
- Policy in `iso/airootfs/etc/default/ufw`: DROP in / ACCEPT out / DROP
  forward, `IPV6=yes`; `iso/airootfs/etc/ufw/ufw.conf`: `ENABLED=yes`,
  `LOGLEVEL=low`. Permessi regole 640 forzati in `iso/profiledef.sh:62-63`.
- **Uniche regole utente**: KDE Connect 1714–1764 TCP+UDP solo da reti private
  (RFC1918 in `user.rules`, ULA `fc00::/7` + link-local `fe80::/10` in
  `user6.rules`), formato tuple canonico ufw, cancellabili da gufw. Rischio
  residuo già analizzato in `docs/SECURITY-AUDIT.md` nota J8/SEC-21: qualsiasi
  rete privata (Wi-Fi hotel/café dietro NAT, hotspot, VPN RFC1918) può
  raggiungere `kdeconnectd`; pairing con conferma+TLS pinnato mitiga, restano
  fingerprinting/spam pairing/DoS/bug pre-auth su 51 porte.
- **Eccezioni `before.rules` del pacchetto** (non sovrascritte): mDNS 5353 e
  SSDP/UPnP 1900 multicast in ingresso, ICMP echo, DHCP client. Documentate in
  `ufw.conf` e SEC-07: scelta consapevole per scoperta stampanti/dispositivi.
  Il "deny incoming" **non è assoluto** e la doc utente non deve dirlo tale
  (README dice correttamente "firewall attivo di serie", ok).
- `IPT_MODULES="nf_conntrack_ftp nf_nat_ftp nf_conntrack_netbios_ns"`: helper
  conntrack caricati ma inerti (auto-assign disattivato di default nel
  kernel). Igiene: rimuoverli riduce superficie senza costi.
- Autotest copre SVC-03/SVC-03b (servizio + `Default: deny/allow`), ma **non**
  verifica le 10 regole KDE Connect né l'assenza di altre regole: aggiungere
  controllo `ufw status numbered` con allowlist attesa.

### Servizi attivi/esposti — superficie piccola e in gran parte intenzionale

Abilitati via symlink airootfs (live, copiati nell'installato) +
`services-systemd.conf` (installato): SDDM, NetworkManager, ufw, bluetooth,
`cups.socket` (socket-activation, **non** più `cups.service`: NET-04 chiuso),
grub-btrfsd, snapper timeline/cleanup timer, reflector timer, fstrim,
systemd-oomd, timesyncd, plymouth-*, firstboot/flathub/reflector-live
(oneshot condizionati/marker), session-watchdog, **bootlog timer**,
**getty@tty2 e getty@tty3** (nuovi, workstream J: console di soccorso).

- **Nessun server di rete esposto di serie**: sshd spento (openssh presente,
  drop-in key-only `etc/ssh/sshd_config.d/10-tushios-hardening.conf`:
  `PermitRootLogin no`, `PasswordAuthentication no`,
  `PermitEmptyPasswords no`, `MaxAuthTries 3`; nessuna regola ufw per la 22,
  quindi anche avviato a mano resta DROP da LAN finché l'utente non apre).
  Niente Samba/NFS/telnet/ftp; `systemd-resolved` e `systemd-networkd`
  mascherati (`-> /dev/null` + preset disable), DNS da NetworkManager.
- **CUPS**: `Listen localhost:631` default pacchetto, admin `@SYSTEM`,
  socket-activated con uscita idle. OK.
- **Avahi** (dep transitiva di cups + nss-mdns): non abilitato, attivazione
  D-Bus; config propria `etc/avahi/avahi-daemon.conf` con publish ridotto
  (niente workstation/HINFO/dominio/wide-area/reflector, niente
  point-to-point). Resta pubblicato `<hostname>.local` e ascolto mDNS 5353
  quando parte (ufw lo lascia passare, vedi sopra). NET-01/SEC-08 mitigato.
  Dubbio residuo NET-05: `nss-mdns` senza riga `mdns` in `nsswitch.conf` è
  probabilmente inerte per risoluzione `.local` — funzionalità, non sicurezza,
  ma va deciso e provato (`getent hosts <altro>.local`).
- **Bluetooth**: abilitato + `AutoEnable=true` (periferiche al login, scelta
  da prodotto), non discoverable di default, timeout discoverable/pairable
  180s, `AlwaysPairable=false`, `JustWorksRepairing=never`
  (`etc/bluetooth/main.conf`). SEC-10 mitigato; superficie radio sempre accesa
  resta un rischio accettato da dichiarare.
- **KDE Connect**: daemon utente autostart, ascolto 1714–1764 tutte le
  interfacce, filtrato da ufw alle reti private (vedi sopra).
- **D-Bus di sistema senza listen IP**: ModemManager, fwupd (timer refresh
  **non** abilitato, download LVFS solo su richiesta Discover),
  power-profiles-daemon, switcheroo-control, udisks2, accountsservice,
  polkit, flatpak-system-helper. Niente PackageKit/geoclue/colord/rtkit.
  Unit transitive inerti su disco (snmpd, cups-lpd, smartd, sshdgenkeys):
  presenti ma non abilitate.
- **Client in uscita**: pacman/mirror HTTPS, reflector solo HTTPS, Flathub
  HTTPS, NTP UDP 123 senza NTS, DNS in chiaro da DHCP (NET-06, dichiarato in
  PRIVACY), archlinux-keyring-wkd-sync settimanale, Firefox/uBlock al primo
  avvio, GE-Proton da GitHub su richiesta con verifica SHA512 (vedi §1.3),
  winetricks/ricette Windows su consenso. Uscita tutta aperta: corretto per
  desktop, da non vendere come "firewall" in senso uscente.
- **getty@tty2/tty3 + `/etc/issue`/`/etc/motd`**: login testuale sempre
  disponibile, con istruzioni di soccorso e — in live — credenziali dichiarate
  ("utente tushios senza password"). In installato è il normale login TTY
  (password vera), utile e standard. In live si somma ad autologin/NOPASSWD:
  chi è fisicamente davanti alla macchina è admin (già vero, §1.4). Da
  registrare in SECURITY-AUDIT (che diceva "niente getty autologin": vero,
  ma ora i getty ci sono e vanno inventariati).

### Integrità file / firma pacchetti — il buco strutturale

- **Build**: `iso/pacman.conf:75-77` ha `[tushios] SigLevel = Optional
  TrustAll` + `Server = file:///mnt/tushios/repo`. È **solo** il pacman.conf
  di build (mai copiato nella live): corretto e documentato ("Mai distribuire
  TrustAll"). Il rischio è di processo: chi builda/distribuisce a mano può
  confondere i due file; la guardia è solo documentale + checklist release.
- **Distribuito**: `iso/airootfs/etc/pacman.conf` ha `SigLevel = Required
  DatabaseOptional` per core/extra/multilib, blocco `[tushios]`
  **commentato** con template `SigLevel = Required` + Server HTTPS
  `repo.example.org`. Quindi: pacchetti Arch firmati e verificati, pacchetti
  `tushios-*` **congelati alla versione in ISO, mai aggiornati** — inclusi
  updater e helper privilegiati. È SEC-02, ancora aperto.
- **`tushios-keyring` è uno scheletro**: `keyrings/tushios.{gpg,trusted,revoked}`
  sono file vuoti (0 byte), pacchetto non in `iso/packages.x86_64`. Il PKGBUILD
  è ben fatto (fail-closed: rifiuta materiale segreto, incoerenze
  trusted↔chiavi), ma la chiave vera non esiste ancora nel repo.
- **Infrastruttura pronta ma non esercitata in produzione**:
  `scripts/gen-gpg-key.sh`, `scripts/repo.sh --sign` (firma pacchetti+db,
  `gpg --verify` fail-closed, symlink `.db.sig`), `scripts/release.sh`
  (SHA256SUMS + firma detached ISO/checksum, blocco rilascio firmato se repo
  non firmato salvo `--allow-unsigned-repo`). Però `release.sh` in modalità
  auto senza `TUSHIOS_GPG_KEY` produce ISO **non firmata con solo warning**:
  per una release pubblica deve fallire, non avvisare.
- **Residui minori**: `LocalFileSigLevel = Optional` (pacman -U accetta
  pacchetti locali non firmati, SEC-19); `DatabaseOptional` (db non firmati
  accettati, standard Arch, pacchetti restano Required).
- **Integrità a runtime**: nessuna verifica periodica dei file installati
  (niente aide/paccheck/`pacman -Qk` schedulato), niente fs-verity/IMA.
  Mitigazioni esistenti: snapshot snapper pre/post update + rollback,
  `snap-pac`, grub-btrfs, coredump con tetti disco. `smartmontools` è in ISO
  ma `smartd` non è abilitato: nessun avviso disco morente. Btrfs scrub non
  schedulato. Per un desktop alpha è accettabile, ma "integrità" oggi =
  firme pacman in installazione + snapshot, non rilevamento manomissioni.
- **SHA256 nei PKGBUILD** `tushios-*`: sorgenti elencate con sha256 reali
  (niente SKIP) in tutti i pacchetti — buona igiene di build locale, non
  sostituisce la firma del repo.

### Backup config (kup) — presente, non configurato, doc stantia

- `kup` in `iso/packages.x86_64:272` (da ISO6, con libgit2/llhttp), welcome
  0.3.0 ha scheda "Proteggi i tuoi file" che apre `kcm_kup` e gestisce
  onestamente l'assenza di kup. **Nessuna configurazione in skel, nessun piano
  preconfigurato** (scelta dichiarata: la destinazione dipende dal disco
  dell'utente), modalità sincronizzata rsync (file normali, niente `bup`
  versionato, **niente cifratura**, cancellazioni propagate dalla sync).
- **`docs/BACKUP.md` è fermo a ISO5**: dice "nella ISO attuale (ISO5) non c'è
  ancora un programma grafico di backup, kup arriverà con ISO6" e descrive
  solo la copia manuale Dolphin. Utente che legge la guida oggi riceve
  un'informazione falsa e non trova i passi GUI reali di kup.
- **Evidenza**: TEST-REPORT registra kup presente + `kcm_kup` in italiano, ma
  "GUI installata/welcome/kup NON dimostrata" in più run; nessuna prova
  registrata di prima copia su disco USB + ripristino file + comportamento a
  disco assente (la checklist in BACKUP.md appendice §3).
- Snapshot ≠ backup è spiegato bene in BACKUP.md/PRIVACY (snapshot stesso
  disco, Home esclusa, non cifrati senza LUKS). Manca il pezzo prodotto:
  promemoria quando il disco di backup non viene collegato da X giorni,
  verifica periodica, cifratura semplice del disco esterno (oggi solo
  workaround archivio Ark 7z con password).

### Permessi / helper pkexec nei pacchetti tushios-* — il pezzo migliore

Quattro superfici privilegiate, tutte con lo stesso pattern corretto:

| Pacchetto | Helper root | Policy | Superficie |
|---|---|---|---|
| tushios-updater | `/usr/bin/tushios-update` (si auto-eleva) | `org.tushios.update` | `--apply`/`--rollback`: pacman -Syu completo, snapshot, mai parziale |
| tushios-recovery | `/usr/lib/tushios-recovery/tushios-recovery-helper` | `org.tushios.recovery` | `list` / `restore <n>` (n intero validato, delega a tushios-update) |
| tushios-emergency | `/usr/lib/tushios-emergency/tushios-emergency-helper` | `org.tushios.emergency` | scan/snapshots/rollback/grub-repair/kde-reset/unlock LUKS da live |
| tushios-gaming | `/usr/lib/tushios-gaming/tushios-gaming-helper` | `org.tushios.gaming` | `install steam\|lutris\|gamemode` (allowlist chiusa → pacman -Syu) |

- Tutte le policy: `allow_any=auth_admin`, `allow_inactive=auth_admin`,
  `allow_active=auth_admin_keep`, annotazione `exec.path` esatta, niente
  `allow_gui`, mai `yes` (fuori dalla live, §1.4). GUI sempre utente normale,
  helper fuori PATH in `/usr/lib/tushios-*/`, installati 755 root, policy 644,
  desktop 644 (verificato nei `package()` dei PKGBUILD).
- **Niente shell**: subprocess con argv separati ovunque; gaming usa `--`
  prima dei pacchetti allowlist; recovery valida `restore` come intero
  1..999999; emergency valida device contro elenco lsblk corrente, esclude il
  disco live, rifiuta device già montati per le scritture, monta
  `nosuid,nodev` (+`noexec` in lettura/ESP), passphrase LUKS da stdin mai
  argv, conferme testuali esplicite (RIPRISTINA/RIPARA/REIMPOSTA — non sono
  autenticazione, sono anti-click-accidentale, correttamente sopra pkexec).
- **Override di test** (`TUSHIOS_*_TEST=1` + binari mock) ignorati quando
  `PKEXEC_UID` è presente in recovery/emergency/gaming, con test dedicati.
  L'updater ha override env senza quella guardia esplicita, affidandosi al
  fatto che pkexec/sudo non passano variabili arbitrarie: vero di default,
  ma la guardia esplicita degli altri tre è il pattern da uniformare anche
  lì (difesa in profondità, coerenza).
- **Residui**: `auth_admin_keep` lascia una finestra di pochi minuti in cui
  la stessa azione non richiede password (scelta UX consapevole, da
  dichiarare); helper emergency è potente per design (chroot, mount,
  grub-install, reset config altrui) — in live è raggiungibile senza
  password via allowlist polkit, coerente col modello live ma da tenere
  presente (§1.4); lock updater `/run/lock/tushios-update.lock` 0666 via
  tmpfiles (qualsiasi utente locale può tenerlo flockato e bloccare
  check/apply: DoS locale minore, documentato nel file ma da valutare:
  lock separati check/apply o 0644 con gruppo dedicato); log updater 0644
  leggibile da tutti (contiene nomi pacchetti/orari, basso rischio).
- Welcome/windows-apps/gaming GUI non hanno helper propri oltre quelli sopra;
  welcome lancia `pkexec calamares` (azione Calamares) e mostra comandi
  `sudo pacman -Syu …` per NVIDIA/Broadcom (sull'installato sudo chiede
  password; resta un attrito UX/identità, vedi Parte 2).

### Secure Boot — dichiarato onestamente, non supportato, doc non provata

- `docs/SECURE-BOOT.md` è esemplare per onestà: ISO/GRUB/kernel **non
  firmati**, niente `shim`, niente `sbctl` di serie, per installare va
  disattivato Secure Boot (con avviso BitLocker e chiave di ripristino),
  procedura sbctl post-installazione con `--microsoft`, rischi brick,
  initramfs non firmato (catena incompleta), memtest non firmato, chiavi
  sbctl non cifrate su disco. SEC-03 ("procedura non documentata") è quindi
  **chiuso lato doc**, ma la doc stessa dice: **mai testata su hardware
  fisico con TushiOS**.
- Nel codice: nessun riferimento a shim/sbctl/mokutil in pacchetti/config
  (solo commento in `bootloader.conf`: "fuori scope v1"). Coerente con la doc.
- Impatto prodotto: pubblico Windows 11 = Secure Boot attivo di fabbrica,
  anti-cheat che lo richiedono, BitLocker. Disattivarlo indebolisce anche
  Windows in dual-boot. Per ISO13 serve almeno: test procedura sbctl in VM
  OVMF con chiavi (enroll, sign GRUB+kernel, reboot, update kernel con
  re-sign hook, recovery) e screenshot; a medio termine decisione shim
  firmato Microsoft vs UKI+sbctl guidato da installer/welcome.

### Diagnostica — utile, nuova, con un problema privacy

- **tushios-bootlog** (timer 45s/2/5/10 min, oneshot idle, timeout ovunque,
  exit sempre 0): raccoglie data, kernel, cmdline, modello DMI, GPU/DRM,
  processi grafici, stato unit, unit fallite, sessioni, blame, dischi
  (label incluse), memoria, journal SDDM/firstboot, coda dmesg, coda journal
  completo (cap 2 MiB). Scrive `/run/tushios/bootlog.txt` **0644** e, se
  possibile, `tushios-bootlog.txt` su partizione `TUSHIOS-LOG`, cowspace
  persistente, o partizione FAT dello stesso disco live (ESP USB). Nato dal
  bug ASUS X541U: razionale forte.
  - **Problemi**: (1) gira anche sul **sistema installato** a ogni boot
    (timer copiato da airootfs, nessuna condizione live/fallimento): dump
    journal completo world-readable in `/run` anche quando tutto va bene;
    (2) copia **automatica e silenziosa** su supporto rimovibile FAT non
    cifrato: journal/dmesg possono contenere hostname, username, SSID Wi-Fi,
    IP, seriali, label dischi; (3) **non è menzionato in PRIVACY.md** né in
    SECURITY-AUDIT (posteriore a entrambi); (4) nessun avviso all'utente né
    opt-out documentato, nessuna redazione, nessuna scadenza/cancellazione
    del file sulla USB. Severità bassa-media privacy, alta come fiducia:
    è l'opposto del messaggio "niente telemetria, tutto locale e dichiarato"
    se l'utente lo scopre da solo sulla chiavetta.
- **Watchdog sessione** (fallback Intel→software→greeter senza autologin,
  messaggio soccorso tty2/tty3 una volta per boot): buona diagnostica
  d'emergenza, coerente con issue/motd. Da inventariare in SECURITY-AUDIT.
- **Coredump**: tetti disco sensati (`etc/systemd/coredump.conf.d`: 1G/256M/
  512M totali), disattivati in live, drkonqi popup soppresso in live ma
  attivo installato con invio solo manuale (dichiarato in PRIVACY). OK.
- **Log locali**: journal, `/var/log/pacman.log`, `/var/log/tushios-update.log`
  (rotazione 1 generazione), log windows-apps in home. Dichiarati in PRIVACY
  salvo bootlog. Nessun invio automatico trovato nel codice dei pacchetti
  `tushios-*` (welcome apre solo URL su click; windows-apps scarica GE-Proton
  pinnato con SHA512 e safe-extract `filter="data"` + controlli symlink —
  ben fatto; ricette winetricks con allowlist verbi).

### Config rischiose

- **Sudo live NOPASSWD + autologin + password vuota + polkit YES**: §1.4.
- **TrustAll build**: solo build, §integrità. Rischio processo, non runtime.
- **Autologin installato**: default OFF, checkbox visibile non preselezionata
  (`users.conf`: `displayAutologin: true`, `doAutologin: false`), password
  forte obbligatoria, root bloccato, sudo wheel con password +
  `use_pty` + `timestamp_timeout=5`. Se l'utente attiva autologin consapevolmente
  è una sua scelta; la welcome/installer dovrebbero spiegare il trade-off
  (chi accende il PC entra) come fa Windows.
- **GRUB senza password + cmdline editabile** (`init=/bin/bash` con accesso
  fisico): SEC-16, mitigabile davvero solo con LUKS/firmware password.
  Con LUKS ora offerto, il discorso cambia per chi lo attiva; per chi non lo
  attiva va detto in FAQ in una riga onesta.
- **LUKS**: `enableLuksAutomatedPartitioning: true`, generazione **LUKS1
  pinnata** (GRUB non sblocca LUKS2+Argon2id, Calamares non offre
  LUKS2+PBKDF2: KDF più debole, compromesso documentato in `docs/LUKS.md`),
  hook `encrypt` condizionale in postinstall, guard sintassi grubcfg
  (`fix-mkinitcpio-conf.sh`), `/boot` dentro root cifrata → passphrase GRUB +
  passphrase initramfs (doppia richiesta, da spiegare in installer), niente
  recovery key stile BitLocker, niente backup header guidato. Stato doc:
  "sperimentale finché il test VM non è eseguito e registrato". **Questo è
  il punto**: la checkbox è già davanti all'utente.
- **Hardening presente**: sysctl (kptr/dmesg/ptrace/BPF/perf/mmap/protected_*/
  kexec/redirect/source-route/syncookies; user namespaces lasciati aperti di
  proposito per sandbox Firefox/Flatpak), sshd key-only, avahi/bluetooth
  sopra, Firefox policy (telemetria/studi/Pocket off, tracking protection,
  uBlock da AMO al primo avvio, Google ricerca default modificabile),
  KUserFeedback `FeedbackLevel=0` in skel, IPv6 privacy extensions,
  permessi file sensibili via profiledef (shadow/gshadow 600, sudoers 440,
  ufw rules 640, home live 750, polkit live 644).
- **Windows-apps/Wine**: programmi Windows girano **senza sandbox** con accesso
  ai file utente (come su Windows, dichiarato in PRIVACY e nell'avviso di
  fiducia una tantum). Ricette/winetricks scaricano componenti ufficiali su
  consenso. È il rischio applicativo più grande per l'utente target e va
  tenuto in primo piano in welcome, non solo in PRIVACY.

## 1.2 Dichiarato vs reale (docs/SECURITY-AUDIT.md, PRIVACY.md, BACKUP.md)

| Documento | Dichiarato | Reale a HEAD | Scarto |
|---|---|---|---|
| SECURITY-AUDIT SEC-01 | "LUKS non offerto" (Alta) | Checkbox LUKS attiva, hook encrypt, guard grubcfg, docs/LUKS.md | **Stale**: finding superato in codice, aperto in validazione. Aggiornare stato/severità |
| SECURITY-AUDIT SEC-03 | "procedura sbctl non documentata" | docs/SECURE-BOOT.md completa | **Stale**: chiuso doc, aperto test hardware |
| SECURITY-AUDIT SEC-08/10, NET-04 | Avahi/Bluetooth da mitigare, cups service da allineare | Config avahi/bluetooth presenti, cups.socket ovunque | **Stale**: mitigati, tabella finding non aggiornata |
| SECURITY-AUDIT (perimetro) | Audit 2026-12-19 + superficie 2026-12-20 mattina | Dopo: emergency/gaming/recovery helper, windows-apps/Wine/GE-Proton, bootlog, watchdog, getty tty2/3, greeter Wayland, kup/welcome 0.3 | **Perimetro superato**: nuove superfici privilegiate/diagnostiche non auditate lì (questo report le copre staticamente) |
| PRIVACY | Elenco connessioni, niente telemetria, log locali dichiarati | Bootlog automatico su USB non menzionato; download Steam/Heroic/Lutris via Gaming non menzionati (GE-Proton sì); emergency scan dischi non menzionato | **Incompleto**: aggiungere bootlog (cosa, dove, come disattivare), Gaming store, chiarire che scan emergenza è solo locale |
| PRIVACY | "Verifica in VM feedback KDE resta da fare a ogni release" | Ancora da fare per ISO13 | Gate da eseguire, non solo dichiarare |
| BACKUP | "kup arriverà con ISO6, copia manuale Dolphin" | kup in ISO da ISO6, scheda welcome presente | **Falso oggi**: riscrivere con passi GUI reali dopo prova VM |
| README/FAQ/release notes | Secure Boot da disattivare, alpha | Coerente | OK; aggiungere LUKS sperimentale + repo tushios non aggiornabile finché non firmato, se non già detto con la stessa chiarezza |

Regola proposta: SECURITY-AUDIT/PRIVACY/BACKUP hanno una data e un perimetro;
a ogni ISO che aggiunge helper/servizi/diagnostica, l'aggiornamento dei tre
file è parte del workstream, non un follow-up. Gate G1.8 già lo prevede per
PRIVACY: estenderlo agli altri due.

## 1.3 Rischi prioritizzati (sicurezza)

1. **E-SEC-01 (Alta pre-release)** — Pacchetti `tushios-*` non aggiornabili:
   chiave assente, keyring scheletro, `[tushios]` commentato, release non
   firmata possibile con warning. Un bug negli helper pkexec resterebbe
   installato per sempre.
2. **E-SEC-02 (Alta se dichiarato supportato)** — LUKS offerto ma non provato
   end-to-end (installazione, boot doppia passphrase, snapshot GRUB con LUKS,
   recovery da live/emergency unlock, update kernel). LUKS1/PBKDF2 debole
   rispetto a LUKS2/Argon2id: dichiararlo in installer, non solo in docs/LUKS.
3. **E-SEC-03 (Media)** — Secure Boot non firmato + procedura sbctl mai
   provata: attrito e rischio dual-boot/BitLocker/anti-cheat per il pubblico
   target; catena initramfs non firmata anche con sbctl.
4. **E-SEC-04 (Media, accettata ma da governare)** — Live = admin fisico:
   password vuota, autologin, sudo NOPASSWD, polkit YES su prefissi ampi
   (NetworkManager/udisks2/Flatpak/fwupd/cups/accounts/timedate/hostname/
   locale/login1/kcontrol + azioni singole incl. emergency/gaming/recovery),
   lock schermo disattivato, getty tty2/3 con credenziali in `/etc/issue`.
   Mitigazioni reali: ufw attivo, sshd spento/key-only, root bloccato,
   rimozione residui postinstall + autotest USER-03/INST-06/INST-13.
   Residuo SEC-06 da chiudere con test: username scelto = `tushios` →
   password davvero impostata, nessun account a password vuota in shadow,
   hash yescrypt `$y$`.
5. **E-SEC-05 (Bassa-Media privacy)** — Bootlog automatico non dichiarato
   (vedi sopra).
6. **E-SEC-06 (Bassa, accettata)** — KDE Connect da qualsiasi rete privata;
   mDNS/SSDP/ICMP via before.rules; Bluetooth sempre acceso; avahi D-Bus.
7. **E-SEC-07 (Bassa)** — Backup senza cifratura/versioni, doc stantia,
   nessuna prova ripristino; snapshot non cifrati senza LUKS.
8. **E-SEC-08 (Bassa)** — `LocalFileSigLevel=Optional`, lock updater 0666,
   log 0644, DNS in chiaro, NTP senza NTS, niente integrità runtime/smartd/
   scrub, GRUB editabile senza LUKS.

## 1.4 Proposte sicurezza per ISO13 (con criteri di accettazione)

**P0**
- **S1. Firma e repo aggiornabile** (o dichiarazione esplicita di alpha non
  aggiornabile in README/installer/welcome): cerimonia chiave offline,
  pubblica in `tushios-keyring` vero + pacchetto in ISO, `repo.sh --sign`,
  build con `[tushios] SigLevel=Required`, airootfs con `[tushios]` HTTPS
  Required, `release.sh` fail-closed senza firma per tag release.
  *Accettazione*: VM installata riceve un update `tushios-*` di prova da repo
  HTTPS; pacchetto manomesso/senza firma rifiutato; ISO+SHA256SUMS firmati e
  verificati da download di prova.
- **S2. LUKS provato o etichettato sperimentale in installer**: test VM
  completo (checkbox → installazione → boot con passphrase → login →
  snapshot/rollback da GRUB → update kernel → unlock da emergency live) +
  testo installer su doppia passphrase, passphrase dimenticata = dati persi,
  LUKS1. *Accettazione*: evidenza registrata in TEST-REPORT; senza, la
  checkbox porta la parola "sperimentale".
- **S3. Chiusura SEC-06 + autotest sicurezza**: installazione con username
  `tushios`; controlli permanenti: nessun password vuota in shadow, hash
  `$y$`, `ufw status numbered` = sole 10 regole KDE Connect, sshd disabled,
  sysctl attesi, niente residui live (sudoers/polkit/autologin/getty ok ma
  login con password), bootlog presente solo dove previsto (S4).

**P1**
- **S4. Bootlog governato**: `/run` 0600 root (o 0640 gruppo adm), su
  installato solo su fallimento sessione o avvio manuale (non a ogni boot),
  in live scrittura USB dichiarata in welcome/issue ("il rapporto
  diagnostico viene salvato sulla chiavetta: contiene log di sistema"),
  redazione minima (hostname/SSID/seriali se fattibile), opt-out
  `tushios.nobootlog` in cmdline + unit disabilitabile, sezione PRIVACY.
  *Accettazione*: boot installato sano = nessun file USB, dump non
  world-readable; boot live fallito = file presente e dichiarato.
- **S5. Secure Boot provato**: run OVMF con chiavi sbctl seguendo
  SECURE-BOOT.md alla lettera, inclusi update kernel e recovery; correggere
  la doc con ciò che si rompe. Decisione registrata su shim/UKI post-ISO13.
- **S6. Backup kup completo**: prova GUI VM (configura disco USB, prima
  copia, ripristino file, disco assente, promemoria), BACKUP.md riscritto con
  passi reali e screenshot, guida cifratura disco esterno (o scelta
  consapevole documentata), avviso sync≠versioni nella welcome.
- **S7. Docs sicurezza allineate**: SECURITY-AUDIT aggiornato (SEC-01/03/08/10,
  NET-04, nuove superfici emergency/gaming/windows/bootlog/getty), PRIVACY
  con bootlog+Gaming, data/perimetro in testa a ciascuno.

**P2**
- **S8.** `LocalFileSigLevel=Required` valutato con eccezione guidata per
  pacchetti locali; rimozione IPT_MODULES helper; lock updater non 0666;
  guardia PKEXEC_UID anche in tushios-update; smartd abilitato con notifica
  KDE; timer scrub Btrfs mensile + `pacman -Qk` on-demand in recovery
  ("controlla integrità sistema") invece di demone AIDE; prompt KDE Connect
  alla prima apertura invece di regole sempre attive; DoT opportunistico o
  policy DoH Firefox esplicita (con captive portal gestito).

---

# PARTE 2 — IDENTITÀ VISIVA (priorità alta, punto 13)

## 2.1 Cosa esiste già ed è buono (da non rifare, da completare)

- **Marchio**: logo squircle gradiente firma ciano `#22D3EE` → blu `#2563EB` →
  viola `#7C3AED` (135°), T bianca connessa, punto `#67E8F9`; SVG canonico +
  PNG 512 + icone hicolor 16/22/24/32/48/64/128/256 in `tushios-branding`.
  Logo Calamares identico byte-per-byte a quello branding (verificato md5).
  Avatar Start `.face.icon` 256px = logo. Icona Start Kickoff `icon=tushios`,
  launcher installer e welcome `Icon=tushios`.
- **Palette documentata**: `packages/tushios-branding/branding/palette.json`
  (26 colori con ruoli, tinte derivate registrate, gradiente, tipografia
  Inter, raggi card 24/controlli 12/pillola) + `palette.css`, installate in
  `/usr/share/tushios/branding/`. Navy `#0B1533`, navyDeep `#070B1E`,
  light `#F4F7FF`, muted su scuro `#A8B3C7`, muted su chiaro `#52607A`.
- **Wallpaper bloom** originale (petali a destra, sinistra calma per icone,
  dithering anti-banding), SVG + PNG 1920×1080 + 3840×2160, pacchetto
  wallpaper Plasma `TushiOS`, usato da desktop (skel appletsrc), SDDM
  (background), GRUB live (scurito 1920×1080), syslinux (640×480).
- **Boot live**: GRUB gfxmenu brandizzato (titolo, sottotitolo IT, pannello
  navy, selezione blu, countdown ciano IT, footer IT, font pf2 DejaVu con
  Latin-1), syslinux vesamenu in palette con testi IT ASCII-safe, Plymouth
  tema tushios attivo (logo 168px, wordmark, barra gradiente, prompt
  password LUKS, `Theme=tushios`, hook in initramfs live+installato).
- **Login SDDM**: tema Qt6 proprio (orologio/data IT, card vetro scuro raggio
  24, avatar gradiente con iniziale, focus ciano, Mostra/Nascondi password,
  avviso Bloc Maiusc, selettore sessione, Sospendi/Riavvia/Spegni, Inter,
  scala responsiva, rendering software per stabilità). Superficie più matura.
- **Installer Calamares**: sidebar navy, passo corrente blu, corpo `#F4F7FF`,
  QSS completo (primario gradiente blu→viola, focus ciano, progress
  gradiente, input/liste/tabelle in palette, Inter), logo corrente, welcome
  SVG + 3 slide SVG in palette con copy IT, titolo senza parola "Calamares",
  versione 0.1-alpha coerente con os-release.
- **Welcome**: header gradiente, logo, badge SESSIONE LIVE, card con chip in
  tinte palette, Inter, italiano curato, layout verificato a più risoluzioni
  (evidenze `docs/test-evidence/welcome/`). Recovery/emergency/windows-apps
  condividono costanti palette (NAVY/BLUE/CYAN/VIOLET/LIGHT/TEXT_MUTED/BORDER)
  e stylesheet chiari simili; recovery ha screenshot propri in
  `docs/screenshots/recovery-*.png`.
- **Desktop**: pannello basso con Start+task centrati (spacer), tray/orologio
  a destra, Preferiti Kickoff popolati, Breeze Light con accento/selezione
  `#2563EB` (non più `#0067C0` stock), titoli `#F4F7FF`, icone Papirus,
  cursore breeze_cursors coerente KDE+GTK3/4, font Inter ovunque in
  kdeglobals/GTK, doppio click come Windows, blur leggero, decorazioni
  Breeze con pulsanti a destra.
- **Identità sistema**: os-release/lsb-release TushiOS (LOGO=tushios),
  GRUB_DISTRIBUTOR=TushiOS, hostname `tushios-pc`, profilo Konsole "TushiOS".

Il problema non è la qualità di questi pezzi: è che **il percorso utente
attraversa superfici dove il brand non arriva** (già detto in
`docs/POLISH-REVIEW.md` per ISO2, in parte ancora vero) e che la coerenza è
tenuta insieme da **copie manuali di costanti** in ogni app/config, non da un
design system con sorgente unica generata. Ogni nuovo workstream può
introdurre un grigio/blu/icona stock senza che nulla lo segnali (è successo
con Gaming).

## 2.2 Stato per superficie (evidenze e buchi)

| Superficie | Stato | Buchi concreti |
|---|---|---|
| GRUB live UEFI | Buono | Niente logo (solo titolo testuale); selezione squadrata vs raggi 12–24 ovunque; sottotitolo/footer muted su petalo viola = contrasto debole; font DejaVu ≠ Inter (limite tecnico, ma resa diversa) |
| syslinux BIOS | Accettabile, più debole | 640×480 bitmap, niente logo, crop wallpaper diverso da GRUB, voci tecniche in primo livello vs GRUB (architettura informativa diversa tra firmware) |
| Plymouth | Tema pronto e attivo da ISO4, visto a schermo in run ISO4/5/6 | Wordmark/barra da riverificare a ogni ISO (mock ≠ prova); transizione Plymouth→SDDM/desktop (lampo nero/blu su ibridi) è parte dell'identità percepita |
| GRUB **installato** | **Stock** | `etc/default/grub` lo dice: "il tema live gfxmenu sta sull'ISO, non viene installato su disco in v0.1-alpha"; solo colori testo navy. **Ogni boot dell'utente installato** — la superficie più vista — è GRUB generico, mentre la live è brandizzata: inversione di priorità |
| SDDM login | Molto buono | Doppia T in live (logo + avatar "T"); campo utente `tushios` minuscolo da sistema; selettore "Plasma (Wayland)" = gergo; pulsanti power solo testo; nessuno screenshot reale recente del greeter installato (mock + run vecchie) |
| Lockscreen | **Stock** | Nessuna config greeter lockscreen in skel/branding (kscreenlockerrc live solo per disattivare autolock, rimosso in installato): default Breeze, wallpaper/utente secondo default Plasma. Superficie quotidiana non brandizzata (già P1 in POLISH-REVIEW, ancora aperta) |
| Ksplash (avvio sessione) | **Stock** | Nessun tema ksplash TushiOS; splash Breeze tra login e desktop rompe la sequenza Plymouth→SDDM→desktop |
| Desktop/pannello/Start | Buono in config, evidenza datata | Tema Plasma `default`, color scheme BreezeLight con override accento in skel, widgetStyle Breeze: in Impostazioni l'utente vede "Breeze Light/Papirus/default", non "TushiOS". Popup Start ancorato a sinistra (limite Kickoff accettato e documentato). Screenshot desktop/Start in `docs/screenshots/` sono ISO3 |
| Installer Calamares | Buono | URL `https://example.invalid/tushios*` in branding.desc (visibili in "Informazioni su"/link: placeholder da prodotto non finito); slideshow API 1 "da verificare"; spinner/artefatti stock da riverificare; pagine interne (partition/users) mai fotografate in set completo recente |
| Welcome | Molto buona | Icone card = glifi tipografici (↓ ↻ + ◆ ?) con pesi ottici incoerenti; dialoghi secondari QMessageBox stock; comando `sudo pacman…` in prosa (NVIDIA/Broadcom) contro promessa "senza terminale"; footer kernel/RAM tecnico |
| App tushios-* | **Disomogenee** | Vedi §2.3: Gaming stock, icone generiche, niente header/logo comune, finestre/dimensioni diverse, dialoghi stock |
| Icone/cursori | Papirus + breeze_cursors | Coerenti tra loro ma non "TushiOS": cartelle/app di terze parti Papirus, cursore Breeze. Solo logo/welcome/installer sono marchio proprio |
| Chiaro/scuro | **Solo chiaro desktop, solo scuro boot/login** | Nessun color scheme TushiOS Dark, GTK `prefer-dark=0`, app PyQt con stylesheet chiaro forzato: se l'utente attiva Breeze Dark, desktop scuro + app TushiOS chiare a isola + SDDM/Plymouth scuri + Calamares chiaro. Nessuna scelta guidata chiaro/scuro/auto in welcome |
| Wallpaper | Uno, buono | Nessuna variante chiara/lockscreen, nessun set (2–3 sfondi coordinati), PNG 4K 5,6 MB; desktop punta a `default.png` 1080p anche su 4K (il pacchetto Plasma ha il 4K ma appletsrc fissa il file 1080p) |
| Firefox/Konsole/Dolphin | Parziali | Firefox: homepage policy presente, new-tab stock, niente pagina iniziale TushiOS; Konsole profilo TushiOS ma ColorScheme=Breeze (grigio, non navy); Dolphin "Home" in inglese già segnalato |

## 2.3 Coerenza UI app tushios-* (toolkit, stili)

Toolkit uniforme: **PyQt6** per welcome/recovery/emergency/gaming/windows-apps
(import pigro, logica testabile senza Qt), bash per updater (notifiche +
terminale), QML per SDDM, QSS per Calamares. La divergenza è nello stile:

- **Welcome** (2042 righe): stylesheet completo, Inter scelto esplicitamente,
  header gradiente+logo, card, focus viola, scala font, icona finestra.
  Riferimento di fatto.
- **Recovery** (793) ed **Emergency** (667): costanti palette condivise a mano,
  stylesheet chiaro simile, Inter (recovery sì, emergency da verificare in
  screenshot), finestre 680×640 / 720×680, niente header gradiente/logo
  comune: sembrano "sorelle minori" della welcome, non la stessa famiglia.
- **Windows-apps** (2373): palette presente, stylesheet solo su alcune
  finestre/dialoghi, icona fallback `application-x-msdownload`.
- **Gaming** (1052): **nessuno stylesheet, nessun Inter, nessuna icona
  finestra, QGroupBox/QPushButton stock Breeze, log testuale a vista**.
  È la superficie che più dice "script con finestra" invece di prodotto.
- **Icone .desktop**: welcome/installer `tushios`; recovery `edit-undo`,
  emergency `system-reboot`, gaming `applications-games`, windows
  `application-x-msdownload`, updater `system-software-update`. In Start/
  taskbar le app TushiOS non si riconoscono come famiglia: icone Papirus
  generiche, nessuna coordinazione (stessa squircle, glifo diverso).
- **Dialoghi**: QMessageBox stock ovunque (icona blu generica, pulsanti Qt),
  conferme distruttive senza stile comune (recovery/emergency hanno testi
  buoni, resa stock).
- **Dimensioni/raggi/spaziature**: ogni app decide da sé (900×690, 680×640,
  720×680, 760×720, 720×520), raggi e padding non derivati da token comuni
  se non per copia-incolla delle costanti colore.

Causa radice: **palette.json esiste ma nessuno la consuma a runtime/build**.
Ogni superficie ricopia hex a mano (QML, QSS, Python, theme.txt, syslinux,
kdeglobals). Finché è così, la coerenza dipende dalla disciplina di chi
scrive il prossimo workstream.

## 2.4 Proposte identità per ISO13 — concrete, per superficie

Priorità **P0 identità** = da fare in ISO13 per il punto 13. Ogni proposta
ha file da toccare e criterio di verifica visiva (screenshot, §2.5).

### I1. Design system con sorgente unica (P0, abilita tutto il resto)
- `palette.json` diventa sorgente generatrice: script in
  `packages/tushios-branding/tools/` che genera/aggiorna palette.css, QSS
  Calamares (variabili), costanti Python condivise, colori GRUB/syslinux/
  SDDM QML, color scheme KDE (I3). Check CI/autotest statico: nessun hex
  fuori palette nei file UI (allowlist semantici: warning ambra, errore,
  tinte derivate registrate).
- Modulo UI Python condiviso (es. pacchetto `tushios-ui` o
  `/usr/share/tushios/ui.py` da branding): header con logo+titolo+sottotitolo,
  card, pulsante primario gradiente, dialoghi conferma/errore in stile,
  scelta font Inter, icona finestra. Welcome/recovery/emergency/gaming/
  windows lo importano; niente più stylesheet copiati.
- *Verifica*: grep hex fuori palette = 0; screenshot famiglia app (§2.5)
  con stesso header/raggi/pulsanti.

### I2. Icone coordinate famiglia TushiOS (P0)
- Set icone app su stessa squircle gradiente con glifo bianco semplice:
  welcome (T), recovery (freccia indietro), emergency (salvagente/croce),
  gaming (controller), windows-apps (finestra/quadrati), updater (freccia
  su), installer (T + freccia giù). SVG canonici in branding, PNG multi-size
  hicolor come il logo, nomi `tushios-recovery`, `tushios-emergency`, ecc.;
  aggiornare tutti i `.desktop` e icone finestra.
- *Verifica*: screenshot Start con Preferiti + ricerca "TushiOS": famiglia
  riconoscibile a 32px e 16px; nessun `edit-undo`/`system-reboot` residuo.

### I3. Tema globale TushiOS chiaro + scuro (P0)
- Color scheme KDE `TushiOS Light` e `TushiOS Dark` in branding
  (`/usr/share/color-schemes/`), derivati da palette (accento #2563EB,
  selezione, titoli, tooltip, OSD), tema Plasma `tushios` (anche solo
  metadati + colori pannello/menu coerenti, base Breeze), global theme
  (look-and-feel) `TushiOS` che imposta in un click: scheme, icone Papirus,
  cursore, font Inter, wallpaper, lockscreen (I5), ksplash (I5).
- Scelta chiaro/scuro/auto offerta in welcome installata (una scheda, anteprima
  vera) e rispettata da app PyQt (stylesheet light/dark da design system,
  niente isole chiare su desktop scuro) e GTK (prefer-dark coerente).
- Fallback mai stock: default di sistema in `/etc/xdg` (kdeglobals/plasmarc)
  oltre allo skel, così anche se appletsrc/skel fallisce il desktop resta
  TushiOS (P1 già in POLISH-REVIEW).
- *Verifica*: screenshot desktop chiaro e scuro, Impostazioni > Aspetto con
  "TushiOS" selezionato, app TushiOS in entrambe le modalità senza testi
  illeggibili.

### I4. Boot completo: GRUB installato, Plymouth, transizioni (P0)
- Installare tema GRUB anche su disco: asset tema in branding
  (`/usr/share/grub/themes/tushios/`), postinstall copia in `/boot/grub/themes/`
  + `GRUB_THEME=` in `/etc/default/grub`, voci con logo/classe icona,
  selezione arrotondata/inset se gfxmenu lo consente, contrasto
  sottotitolo/footer alzato (velo scuro dietro testi), countdown in palette.
  Stessa architettura voci live/installato/BIOS per quanto possibile.
- Plymouth: riverifica a schermo ISO13 (logo, wordmark, barra, prompt LUKS,
  messaggio), transizione senza lampo nero/bianco verso SDDM (sfondo navy
  continuo GRUB→Plymouth→SDDM→desktop).
- Syslinux: stesso crop wallpaper, padding selezione, niente barra vuota.
- *Verifica*: sequenza screenshot temporizzata UEFI+BIOS live e installato
  (menu → Plymouth → SDDM → desktop) senza frame stock/neri lunghi.

### I5. Login, lockscreen, ksplash (P0)
- SDDM: nome visualizzato utente ("TushiOS Live" in live), sessione con
  etichetta umana ("Desktop TushiOS", fallback "Modalità compatibilità") o
  nascosta se unica, icone power, niente doppia T in live, screenshot reale
  greeter installato (non mock) a 1366×768 e 1920×1080, errori password/
  Bloc Maiusc fotografati.
- Lockscreen Plasma brandizzata: wallpaper bloom (variante scurita),
  orologio/data IT, avatar, campo password con focus ciano, in tema chiaro
  e scuro; ksplash TushiOS (logo su navy, barra sottile gradiente) tra
  login e desktop.
- *Verifica*: screenshot lockscreen installata + ksplash + rientro; in live
  lock resta disattivata (niente trappola password vuota).

### I6. Installer Calamares (P0)
- Via `example.invalid`: URL reali o rimozione link finché il sito non esiste
  (mai placeholder visibile all'utente). Screenshot di **ogni pagina**
  (welcome, locale, tastiera, partizioni incl. LUKS, utenti incl. autologin,
  riepilogo, installazione con slideshow, fine) a 1280×720 e 1920×1080;
  fix rendering bande errore, spinner stock, testi IT ("È", non "E'").
- Slideshow: verificare API 1 a schermo durante installazione vera; slide
  con screenshot veri del desktop ISO13 invece di sole illustrazioni SVG.
- *Verifica*: set screenshot pagine + confronto palette/logo con welcome che
  lo lancia (stesso blu, stesso logo, stesso font).

### I7. Welcome + app tushios-* uniformi (P0)
- Gaming riscritta sul design system I1 (header, card per Steam/Heroic/
  Lutris/GameMode con icona/stato/dimensione, log collassato in "Dettagli",
  niente QGroupBox stock). Recovery/emergency/windows adottano header/logo/
  dialoghi comuni; welcome icone card vere (set I2 o Papirus coerenti) al
  posto dei glifi, dialoghi secondari in stile, via comando sudo in prosa
  (azione guidata con pkexec o spiegazione senza terminale), footer senza
  kernel/RAM (spostato in Aiuto>Dettagli).
- Nomi utente coerenti e italiani ovunque (Benvenuto, Ripristina, Emergenza,
  Gaming, Programmi Windows, Aggiornamenti): titoli finestra, .desktop,
  Start, notifiche updater con icona TushiOS.
- *Verifica*: contact sheet famiglia app stessa dimensione, chiaro+scuro,
  1280×720: stesso header, raggi, pulsanti primari, dialoghi conferma.

### I8. Desktop/pannello/Start/wallpaper/cursori (P1, con pezzi P0)
- Wallpaper: puntare desktop al pacchetto Plasma `TushiOS` (scelta risoluzione
  automatica 1080p/4K) invece del file fisso 1080p; variante chiara per tema
  chiaro e variante lockscreen scurita; 2 sfondi alternativi coordinati
  (stessa famiglia bloom) in Impostazioni.
- Pannello/Start: screenshot ISO13 desktop+Start+ tray+orologio (evidenza
  attuale ISO3); avatar/nome Start corretti; Preferiti popolati; icone tray
  senza doppioni/rotti su hardware con batteria/Bluetooth.
- Cursore: mantenere breeze_cursors dichiarato come scelta (coerente, non
  stock casuale) o variante con accento blu; dimensione coerente login/
  desktop/GTK. Icone sistema Papirus dichiarate; valutare Papirus-Dark per
  tema scuro in automatico col global theme.
- Firefox pagina iniziale/new-tab TushiOS (logo, ricerca, link utili locali),
  Konsole color scheme navy TushiOS, Dolphin "Home" in italiano e cartelle
  utente create davvero.
- *Verifica*: screenshot desktop/Start/Firefox/Konsole/Dolphin chiaro+scuro.

### I9. Evidenze e regressione visiva (P0, gate ISO13)
- Set screenshot completo §2.5 archiviato in `docs/test-evidence/iso13-visual/`
  con contact sheet e checklist firmata superficie per superficie; screenshot
  in `docs/screenshots/` aggiornati a ISO13 (oggi ISO3 + recovery).
- Autotest statici: logo identico tra branding/Calamares/SDDM (hash), nessun
  hex fuori palette, nessun `example.invalid`, icone .desktop esistenti,
  tema SDDM/Plymouth/GRUB installato presenti nei path attesi.

## 2.5 Criteri di verifica visiva (checklist confronto)

**Principio (da POLISH-REVIEW): lo screenshot è il test.** Un fix in HEAD
senza screenshot non chiude un P0 visivo. Mock e rendering offscreen sono
utili in sviluppo, non sono evidenza di chiusura.

### Set minimo screenshot ISO13 (live + installato)
1. GRUB UEFI live; GRUB installato (dual-boot con Windows se possibile);
   syslinux BIOS live.
2. Plymouth avvio; Plymouth prompt passphrase LUKS; Plymouth spegnimento.
3. SDDM login installato (utente normale, password errata, Bloc Maiusc);
   SDDM dopo logout; greeter fallback X11 se raggiungibile.
4. Ksplash; desktop primo avvio (welcome aperta); desktop pulito;
   Start aperto; tray aperta; orologio/calendario; lockscreen; rientro.
5. Welcome live e installata (chiaro/scuro, 1280×720 e 1920×1080, minimo).
6. Calamares ogni pagina + slideshow installazione + fine/riavvio.
7. Ogni app TushiOS: recovery, emergency, gaming, windows-apps, updater
   (notifica + finestra/terminale), dialoghi conferma distruttiva e errore.
8. Dolphin, Firefox primo avvio, Konsole, Impostazioni (Aspetto, Backup kup,
   Bluetooth, Stampanti), Discover.
9. Desktop tema scuro completo (pannello, Start, app TushiOS, lockscreen).
10. Risoluzioni: 1366×768 (target PC lenti), 1920×1080, 1280×720 (VM),
    scaling 125%/150% se fattibile; 4K solo wallpaper/GRUB nitidezza.

### Checklist per ogni screenshot (PASS/FAIL espliciti)
- [ ] Logo squircle corrente (gradiente + T + punto ciano), non vecchio/
      generico; dimensione leggibile, non deformato.
- [ ] Palette: navy/light/blu #2563EB/gradiente firma; nessun grigio stock
      Breeze, nessun arancio KDE, nessun blu #0067C0; semantici (errore/
      warning) solo dove servono.
- [ ] Tipografia Inter (bootloader escluso per limite tecnico dichiarato);
      italiano completo, niente gergo (Plasma/Wayland/Calamares/kernel) in
      faccia all'utente, niente placeholder/example.invalid.
- [ ] Raggi/spaziature coerenti (card 24, controlli 12, pillole), pulsanti
      primari gradiente, focus visibile da tastiera, contrasto testo ≥ WCAG
      AA per corpo testo (muted su viola/navy verificato, non a occhio).
- [ ] Nessun elemento stock riconoscibile: dialoghi, spinner, icone
      generiche, wallpaper default, avatar generico, "Home" inglese.
- [ ] Confronto incrociato: stessa superficie in live e installato sembra lo
      stesso prodotto; sequenza boot→login→desktop senza salti di tema.
- [ ] File nominati `iso13-<superficie>-<live|installato>-<risoluzione>.png`,
      contact sheet unica per revisione rapida, difetti registrati come
      finding con screenshot allegato (non descrizione a memoria).

### Gate proposto
ISO13 non è "visivamente pronta" finché: set §2.5 completo, zero FAIL P0
(GRUB installato, lockscreen, ksplash, Gaming, icone famiglia, tema
chiaro/scuro, Calamares senza placeholder), e `docs/screenshots/` aggiornati.
È il criterio che trasforma il punto 13 da intenzione a verifica.

---

# PARTE 3 — PIANO ISO13 CONSOLIDATO (Area E)

| Ordine | Lavoro | Tipo | Evidenza di chiusura |
|---|---|---|---|
| 1 | I1 design system sorgente unica + modulo UI condiviso | Identità P0 | grep hex, contact sheet app |
| 2 | I2 icone famiglia + I7 Gaming/welcome/dialoghi uniformi | Identità P0 | screenshot Start + app chiaro/scuro |
| 3 | I3 tema globale TushiOS Light/Dark + fallback /etc/xdg | Identità P0 | screenshot desktop chiaro/scuro, Impostazioni |
| 4 | I4 GRUB installato + I5 lockscreen/ksplash/SDDM rifiniture | Identità P0 | sequenza boot→login→lock→desktop |
| 5 | I6 Calamares senza placeholder, pagine fotografate | Identità P0 | set pagine installer |
| 6 | S1 firma repo/ISO o dichiarazione alpha non aggiornabile | Sicurezza P0 | update tushios-* in VM da repo firmato |
| 7 | S2 LUKS end-to-end o etichetta sperimentale | Sicurezza P0 | evidenza TEST-REPORT |
| 8 | S3 SEC-06 + autotest sicurezza permanenti | Sicurezza P0 | autotest installato verde |
| 9 | S4 bootlog governato + S7 docs allineate | Sicurezza/privacy P1 | boot sano senza dump USB, PRIVACY aggiornata |
| 10 | S5 sbctl provato, S6 kup completo + BACKUP.md | Sicurezza P1 | run OVMF, prova backup/ripristino |
| 11 | I8 wallpaper set/Firefox/Konsole/Dolphin, S8 hardening residuo | P1/P2 | screenshot, autotest |
| 12 | I9 set visivo completo + gate screenshot | Identità P0 (gate) | contact sheet ISO13 firmata |

**Nota di scope**: questo audit non ha eseguito codice né VM; le proposte
S1/S2/S5/S6 e il gate I9 richiedono build, VM e in parte hardware/chiavi
offline di Tushi. Tutto il resto è lavoro su file esistenti nei percorsi
citati. Nessun commit effettuato, come richiesto.
