# SECURITY-AUDIT — audit di sicurezza TushiOS (workstream H3)

Data: 2026-12-19; **aggiornato 2026-12-20 (ISO13 G5)** con le
superfici aggiunte dopo (helper emergency/gaming/recovery,
windows-apps/Wine/GE-Proton, bootlog, watchdog/getty di soccorso,
kup) e gli stati superati (LUKS offerto, SECURE-BOOT.md, cups.socket).
Perimetro: revisione statica del repo (niente QEMU, niente build):
«verificato» = letto in file/config, non provato su hardware, salvo
evidenze citate in `docs/TEST-REPORT.md`. Fix applicati solo nei percorsi assegnati a H3:
`docs/SECURITY-AUDIT.md`, `iso/airootfs/etc/ufw/**`,
`iso/airootfs/etc/sudoers.d/**`, `iso/airootfs/etc/ssh/**`,
`iso/airootfs/etc/sysctl.d/**`. Tutto il resto è segnalato con severità
e proposta, senza toccare file di altri workstream.

Letti: `docs/NOTION-SPEC.md` (Fase 3, "Sicurezza e gestione dei
privilegi"), `docs/AUDIT-A1.md`, regola polkit live, `postinstall.sh`
Calamares, `users.conf`/`partition.conf`/`services-systemd.conf`/
`packages.conf`, entrambi i `pacman.conf`, `tushios-update` + timer +
policy polkit, `scripts/gen-gpg-key.sh`, `scripts/repo.sh`,
`scripts/release.sh`, profilo archiso (`profiledef.sh`,
`packages.x86_64`, symlink systemd in airootfs). I default dei
pacchetti citati (ufw `before.rules`, cupsd, bluez, sshd, avahi) sono
stati verificati sui pacchetti reali in cache di build
(`ufw 0.36.2-7`, `cups 2:2.4.21-1`, `bluez 5.88-1`,
`openssh 10.6p2-1`, `avahi 1:0.9rc5-2`), non a memoria.

Severità: **Alta** = da chiudere prima di una release pubblica;
**Media** = rischio reale o gap di processo da pianificare;
**Bassa** = hardening/igiene; **Info** = verificato OK o scelta
consapevole da documentare.

## Tabella finding

| ID | Finding | Severità | Stato |
|----|---------|----------|-------|
| SEC-01 | LUKS **offerto** (`enableLuksAutomatedPartitioning: true`, hook `encrypt` condizionale, `docs/LUKS.md`) ma **non provato end-to-end**; LUKS1/PBKDF2 pinnato per GRUB, doppia passphrase, niente recovery key | Alta se dichiarato supportato | Aperto in validazione: test VM completo o etichetta «sperimentale» in installer (audit E S2) |
| SEC-02 | Repo `[tushios]` non firmato/non pubblico: TrustAll solo in build (ok), ma l'installato non riceve aggiornamenti dei pacchetti `tushios-*`; chiave GPG non ancora generata, firma ISO opzionale | Media (Alta pre-release) | Aperto (processo) |
| SEC-03 | Secure Boot non firmato (niente shim/sbctl di serie): procedura sbctl **documentata** in `docs/SECURE-BOOT.md` ma **mai provata** su hardware/VM con chiavi; initramfs non firmato anche con sbctl | Media | Chiuso lato doc, aperto lato test (audit E S5) |
| SEC-04 | `openssh` installato (server incluso), sshd spento ma con default "login via password" se attivato a mano | Media | **Fixato in H3** (drop-in key-only) |
| SEC-05 | Live: password vuota + autologin + sudo NOPASSWD + polkit YES (da spec). Mitigazioni verificate; rischio residuo = accesso fisico alla sessione live | Media (accettata) | Documentato |
| SEC-06 | Caso limite installazione: se l'utente sceglie username `tushios`, l'account live viene tenuto — da verificare in VM che la password venga davvero impostata (non vuota) | Media | Da verificare |
| SEC-07 | ufw `before.rules` del pacchetto lascia passare mDNS (5353) e UPnP/SSDP (1900) multicast + ICMP echo nonostante deny-in | Bassa | Accettato + documentato in `ufw.conf` |
| SEC-08 | Avahi presente come dipendenza transitiva (cups), non abilitato ma attivabile via D-Bus (cups Browsing dnssd, vlc-plugin-avahi) | Bassa | **Mitigato 2026-12-20** (config publish esplicita, sezione sotto) |
| SEC-09 | CUPS socket-activated, ascolta solo su localhost:631, admin `@SYSTEM` | Info | OK |
| SEC-10 | Bluetooth abilitato live+installato, controller acceso di serie (`AutoEnable` default true), non discoverable di default | Bassa | **Mitigato 2026-12-20** (timeout discoverable/pairable espliciti, sezione sotto) |
| SEC-11 | Nessun hardening sysctl (kptr/dmesg/ptrace/BPF/redirect…) | Bassa | **Fixato in H3** (`98-tushios-hardening.conf`) |
| SEC-12 | sudoers: wheel con password ok, live NOPASSWD rimosso da postinstall ok; mancavano `use_pty`/timeout timestamp | Bassa | **Fixato in H3** |
| SEC-13 | Password policy `users.conf` forte, root bloccato, faillock e yescrypt di default Arch | Info | OK |
| SEC-14 | Aggiornamenti: controllo ogni 12 h solo-notifica, apply manuale con pkexec `auth_admin_keep`, `-Syu` completo + snapshot; nessun auto-update di sicurezza (da spec) | Bassa (accettata) | Documentato |
| SEC-15 | Segreti nel repo: nessuno trovato (grep pattern chiavi/token + history) | Info | OK |
| SEC-16 | GRUB senza password: con accesso fisico si edita la cmdline (`init=/bin/bash`); mitigato solo per chi attiva LUKS (SEC-01) o password firmware | Bassa | Aperto/accettato, da dichiarare in FAQ |
| SEC-17 | Polkit live: allowlist chiusa, solo utente live/wheel in sessione locale attiva, rimossa sull'installato | Info | OK |
| SEC-18 | Permessi file sensibili in ISO (shadow 600, sudoers 440, ufw rules 640 via `profiledef.sh`) | Info | OK |
| SEC-19 | `LocalFileSigLevel = Optional`: `pacman -U` accetta pacchetti locali non firmati | Bassa | Aperto (valutare) |
| SEC-20 | Commento in `profiledef.sh` impreciso: anche `before.rules`/`before6.rules`/`after*.rules`/`sysctl.conf` di ufw sono backup file (verificato in `.PKGINFO`) | Info | Segnalato |
| SEC-21 | KDE Connect (J8): porte 1714–1764 TCP+UDP aperte in ingresso, ma solo da LAN privata RFC1918 / ULA / link-local; qualsiasi rete privata (anche Wi-Fi pubblico dietro NAT) è fidata | Bassa (accettata) | **Implementato in J8** (nota sotto) |

| SEC-22 | Bootlog diagnostico automatico: dump journal/dmesg su USB FAT non cifrata, prima 0644 world-readable e non dichiarato in PRIVACY | Bassa-Media (privacy/fiducia) | **Mitigato ISO13 G5**: automatico solo in live (timer condizionato + gate installato sano), `/run` 0700/dump 0600, redazione minima, opt-out `tushios.nobootlog`/`/etc/tushios/no-bootlog`, dichiarato in PRIVACY/issue/motd, retention un file sovrascritto; residuo: FAT senza permessi, redazione best-effort |
| SEC-23 | Helper pkexec aggiunti dopo H3 (recovery/emergency/gaming): allowlist chiuse, `auth_admin_keep`, niente shell, override test ignorati sotto pkexec, conferme testuali anti-click | Info | OK statico; residui: finestra `auth_admin_keep` di pochi minuti, emergency potente per design (chroot/mount/GRUB) raggiungibile in live senza password (modello live, SEC-05), lock updater 0666 (DoS locale minore) |
| SEC-24 | Windows-apps/Wine/GE-Proton: programmi Windows senza sandbox con accesso ai file utente; GE-Proton pinnato con SHA512, safe-extract, download solo su richiesta | Media (applicativa, dichiarata) | Accettato e dichiarato in PRIVACY/welcome; mai installare .exe da fonti non ufficiali |
| SEC-25 | Backup kup in ISO da ISO6: sync rsync senza cifratura né versioni, nessun piano preconfigurato, prova GUI/ripristino non registrata | Bassa | Documentato in `docs/BACKUP.md` (aggiornato ISO13 G5); gate prova VM aperto |
| SEC-26 | Console di soccorso getty@tty2/tty3 + watchdog sessione + `/etc/issue`/`motd` con credenziali live dichiarate | Bassa (accettata, modello live) | Inventariato: in installato login TTY normale con password; in live si somma a SEC-05 |

## Fix applicati in H3

1. **`iso/airootfs/etc/sysctl.d/98-tushios-hardening.conf`** (nuovo,
   SEC-11). Vale live e installato (airootfs copiato da Calamares).
   `kptr_restrict=2`, `dmesg_restrict=1`, `yama.ptrace_scope=1`,
   `unprivileged_bpf_disabled=1`, `bpf_jit_harden=2`,
   `perf_event_paranoid=3`, `mmap_min_addr=65536`,
   `unprivileged_userfaultfd=0`, `suid_dumpable=0`,
   `protected_hardlinks/symlinks=1`, `protected_fifos/regular=2`,
   `kexec_load_disabled=1`, `ldisc_autoload=0`, syncookies,
   `tcp_rfc1337`, redirect/source-route off (v4+v6), broadcast ICMP
   ignorati. Scelte deliberate: **niente** `max_user_namespaces=0`
   (romperebbe sandbox Firefox/Flatpak) e **niente** `rp_filter`
   ripetuto (lo applica già ufw da `/etc/ufw/sysctl.conf`; ripeterlo
   in sysctl.d impedirebbe di aggirarlo disattivando ufw in caso di
   VPN con routing asimmetrico). Il file `99-tushios.conf` (tuning
   zram) è intatto.
2. **`iso/airootfs/etc/ssh/sshd_config.d/10-tushios-hardening.conf`**
   (nuovo, SEC-04). `PermitRootLogin no`, `PasswordAuthentication no`,
   `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no`,
   `MaxAuthTries 3`, `LoginGraceTime 30`, `X11Forwarding no`,
   keepalive. sshd resta **spento** di serie; il drop-in copre
   l'attivazione manuale e, in live, impedisce login di rete
   sull'utente a password vuota anche se sshd partisse per errore.
   Nel file è spiegato come riabilitare la password (file `05-*.conf`,
   sshd usa il primo valore ottenuto). Modo file 644 root dalla copia
   airootfs: accettabile per sshd (vietato solo group/world-writable),
   nessuna voce `file_permissions` necessaria.
3. **`iso/airootfs/etc/sudoers.d/05-tushios-wheel`** (SEC-12):
   aggiunti `Defaults use_pty` e `Defaults timestamp_timeout=5`
   (default sudo 15). Validato con `visudo -cf` (anche
   `10-tushios-live`). Nessun nuovo file sudoers: un file nuovo senza
   voce in `profiledef.sh` arriverebbe 644 e sudo lo ignorerebbe.
4. **`iso/airootfs/etc/ufw/ufw.conf`** (SEC-07): solo commento che
   documenta le eccezioni multicast/ICMP delle `before.rules` del
   pacchetto, così il "deny incoming" non viene letto come assoluto.

## Dettaglio finding aperti / verifiche

### SEC-01 — LUKS offerto ma non provato end-to-end (Alta se supportato)

`partition.conf`: `enableLuksAutomatedPartitioning: false`. Il
partizionamento manuale di Calamares permetterebbe in teoria LUKS per
partizione (`cryptsetup` è in `packages.x86_64`, `fstab.conf` ha già
`crypttabOptions: luks`), ma `postinstall.sh` passo 1c scrive gli
HOOKS dell'installato **senza** `encrypt` (né `sd-encrypt`):
`base udev microcode modconf kms keyboard keymap consolefont block
filesystems fsck`. Una root cifrata così non si sbloccherebbe al boot.
Risultato: oggi **non esiste un percorso di cifratura disco
funzionante**, per un pubblico che arriva da Windows/BitLocker è il
gap di sicurezza più rilevante. Proposta (workstream Calamares):
`enableLuksAutomatedPartitioning: true`; aggiungere `encrypt` prima
di `filesystems` negli HOOKS postinstall (o sempre: su root non
cifrata l'hook è inerte, ma va verificato che non chieda passphrase a
vuoto); verificare che Calamares scriva `cryptdevice=` nella cmdline
GRUB (modulo grubcfg) e che snapshot Btrfs/snapper/grub-btrfs
convivano con LUKS; UX: avviso "passphrase dimenticata = dati persi",
niente recovery key stile BitLocker. Test installazione VM con LUKS
prima di dichiararlo supportato. In alternativa, dichiarare
esplicitamente in FAQ/release notes "cifratura disco non supportata
in v0.1-alpha" — oggi non è detto da nessuna parte.

### SEC-02 — Firma pacchetti/repo e aggiornamenti `tushios-*` (Media)

Verificato: `SigLevel = Optional TrustAll` + `Server = file://…`
esistono **solo** in `iso/pacman.conf` (build, mai copiato nella
live). L'airootfs/installato ha `SigLevel = Required
DatabaseOptional` per core/extra/multilib e il blocco `[tushios]`
**commentato**. Quindi nessun TrustAll distribuito: corretto.
Conseguenza: i pacchetti `tushios-*` installati dalla ISO (welcome,
updater, branding) **non ricevono aggiornamenti** finché non esiste
il repo pubblico firmato — incluse eventuali fix di sicurezza
dell'updater stesso. L'infrastruttura è pronta (`gen-gpg-key.sh`
rifiuta keyring dentro il repo, `repo.sh --sign`, `release.sh`
checksum + firma detached), ma nel repo non c'è nessuna chiave
pubblica PGP: la chiave non risulta ancora generata/distribuita, e
`release.sh` senza `TUSHIOS_GPG_KEY` produce ISO **non firmata** con
solo un warning. Piano produzione (da eseguire, in ordine):

1. Generare la chiave con `scripts/gen-gpg-key.sh` (passphrase forte,
   backup offline + certificato di revoca), esportare la pubblica e
   committarla nel repo (la pubblica si può versionare).
2. Firmare pacchetti e db: `TUSHIOS_GPG_KEY=<fpr> scripts/repo.sh
   --sign`; in `iso/pacman.conf` passare `[tushios]` a
   `SigLevel = Required` e importare la chiave nel keyring di build.
3. Pubblicare il repo su HTTPS; in `airootfs/etc/pacman.conf`
   decommentare `[tushios]` con `SigLevel = Required` e Server HTTPS;
   distribuire la chiave pubblica nella ISO (pacchetto
   `tushios-keyring` stile archlinux-keyring, o import in
   postinstall/firstboot con `pacman-key --add` + `--lsign-key`).
4. Rendere la firma ISO obbligatoria per le release pubbliche
   (`release.sh --sign` nel processo, o fallire se manca la chiave
   quando si tagga una release), pubblicare `.sha256` + `.sig` +
   fingerprint su un canale separato dalla ISO.

Finché i punti 1–3 non sono chiusi, ogni ISO è di fatto una
snapshot non aggiornabile nella parte TushiOS: accettabile per
alpha interne, **bloccante per una release pubblica** (da qui
"Alta pre-release").

### SEC-03 — Secure Boot (Media: doc chiusa, test aperto)

La v0.1-alpha non è firmata per Secure Boot ed è **dichiarato** in
`README.md`, `docs/FAQ.md`, `docs/RELEASE-NOTES-v0.1.md` ("potrebbe
servire disattivarlo"). Manca però ciò che la spec chiede
(`NOTION-SPEC.md`: "Documentare come firmare con `sbctl` per chi lo
vuole"): `grep sbctl` trova solo spec e commenti Calamares, nessuna
guida. Rilevante perché disattivare Secure Boot indebolisce anche il
Windows in dual-boot e può far chiedere la chiave di ripristino
BitLocker (già segnalato in FAQ). Proposta: sezione in FAQ/quickstart
con procedura `sbctl` post-installazione (enroll chiavi proprie,
firmare GRUB/kernel, avvisi su firmware che richiedono setup mode e
su dbx/Windows) oppure shim firmato Microsoft in futuro. Fuori scope
H3 (docs utente), ma è un buco rispetto alla spec.

### SEC-05/06 — Live senza password e residui sull'installato

Da spec: utente `tushios` password vuota (`etc/shadow` campo vuoto),
autologin SDDM (`10-tushios-live.conf`), sudo NOPASSWD
(`10-tushios-live`), polkit YES su allowlist (SEC-17), screen lock
disattivato in skel live. Mitigazioni verificate: ufw deny-in attivo
anche in live (symlink `multi-user.target.wants/ufw.service`),
sshd spento + ora key-only (SEC-04), root bloccato (`!` in shadow),
home live 750. `postinstall.sh` rimuove sull'installato: sudoers
live (glob `*live*`), polkit live, autologin SDDM, launcher e config
lock/power live da skel/home, account live se esiste un altro utente,
e fa `passwd -l root`. L'autotest copre già sudo NOPASSWD residuo
(USER-03) e root bloccato (INST-06b). Rischio residuo accettato:
chi ha accesso fisico alla sessione live è admin e può leggere i
dischi interni — inerente a ogni live; vale la pena dirlo in
quickstart ("non lasciare la live incustodita, non usarla come
sistema quotidiano").

**SEC-06 da verificare in VM**: se in Calamares l'utente sceglie
username `tushios`, postinstall passo 3 tiene l'account (è l'unico)
dando per scontato che il modulo users gli abbia impostato la
password scelta. Se Calamares non imposta la password su un utente
già esistente, l'installato partirebbe con utente wheel a password
vuota. Aggiungere all'autotest installato un controllo "nessun utente
con password vuota in shadow" e un test installazione con username
`tushios`. Nota minore: l'utente creato normalmente ha uid 1001
(1000 occupato dal live) e il gruppo `autologin` resta definito;
cosmetico.

### SEC-07/08/09/10 — Servizi esposti

- **ufw**: `ENABLED=yes`, servizio abilitato live e installato
  (symlink + `services-systemd` mandatory + postinstall passo 4 che
  reimpone `default deny incoming / allow outgoing / deny routed`
  e `--force enable`), policy DROP in / ACCEPT out / DROP forward
  (status: `disabled (routed)` finché ip_forward è spento, run05), IPv6 attivo
  con stesse policy, regole utente vuote. Eccezioni reali delle
  `before.rules` del pacchetto (verificate): loopback, established,
  ICMP utili + echo-request, DHCP client, **mDNS 5353 e UPnP 1900
  multicast in ingresso** (anche v6: `ff02::fb`, `ff02::f`). Sono le
  eccezioni standard ufw per la scoperta servizi; chiuderle
  richiederebbe sovrascrivere `before.rules` in airootfs (è backup
  file, sopravviverebbe: SEC-20) e mantenere una copia divergente a
  ogni update ufw, rompendo scoperta stampanti/Chromecast. Scelta:
  tenere e documentare (fatto in `ufw.conf`). Gufw presente per la
  gestione grafica, azione polkit in allowlist live.
- **Avahi**: non in `packages.x86_64` ma installato come dipendenza
  (log build: `extra/avahi 1:0.9rc5-2`, tirato da cups; c'è anche
  `vlc-plugin-avahi`). Nessun symlink/preset lo abilita, ma il
  pacchetto fornisce attivazione D-Bus
  (`org.freedesktop.Avahi.service`): CUPS con `Browsing Yes` /
  `BrowseLocalProtocols dnssd` (default pacchetto) e le app di
  scoperta possono avviarlo, e allora ascolta mDNS — traffico che
  ufw lascia passare (SEC-07). È il comportamento normale per
  stampanti di rete; se si vuole superficie minima: `Browsing No`
  in un `cupsd.conf` proprio e/o mask di `avahi-daemon.service` +
  socket, accettando niente scoperta stampanti. Da decidere
  consapevolmente, non per inerzia. Verificare su installato con
  `ss -ulnp` dopo aver aperto print-manager.
- **CUPS**: `cups.socket` socket-activated in live, servizio
  abilitato sull'installato; default pacchetto `Listen
  localhost:631` + socket unix, `WebInterface Yes` ma solo
  localhost, `/admin` richiede `@SYSTEM`, `IdleExitTimeout 60`.
  Nessuna esposizione di rete finché l'utente non attiva la
  condivisione stampanti. OK.
- **Bluetooth**: `bluetooth.service` abilitato live (symlink) e
  installato (`services-systemd`), nessuna config in airootfs →
  default bluez: controller acceso all'avvio (`#AutoEnable=true`),
  non discoverable di default, `AlwaysPairable=false`. Superficie
  radio sempre accesa (BlueBorne & co.) in cambio di mouse/tastiera
  BT funzionanti al login, come si aspetta chi arriva da Windows.
  Bassa; valutare `AutoEnable=false` in `etc/bluetooth/main.conf`
  (fuori scope H3) o documentare come spegnerlo.

### SEC-13 — Password, root, PAM (OK)

`users.conf`: `requireStrongPasswords: true`,
`allowWeakPasswords: false`, `setRootPassword: false`,
`setAutoLogin: false`, `sudoersGroup: wheel`, gruppi default
ragionevoli (wheel/audio/video/storage/optical/network/lp/scanner/
power). Root bloccato in live (`!`) e ri-bloccato in postinstall.
Default Arch verificati nel chroot di build: `pam_faillock` attivo
in `system-auth` (lockout tentativi), `ENCRYPT_METHOD YESCRYPT` in
`login.defs`. Residui minori: `doReusePassword: true` è inerte senza
password root; `pam_unix nullok` è il default Arch ed è ciò che rende
possibile la live a password vuota — sull'installato conta che
nessun account resti con password vuota (SEC-06). Consigliato
verificare in autotest che l'hash dell'utente installato inizi con
`$y$` (yescrypt) e non `$6$`.

### SEC-14 — Aggiornamenti di sicurezza

Meccanismo sano: timer utente ogni ~12 h (`OnBootSec=15min`,
`RandomizedDelaySec=1h`, Persistent) che fa **solo** `--check
--notify` senza privilegi; `--apply` manuale via pkexec con policy
`org.tushios.update` = `auth_admin_keep` (mai `yes` fuori dalla live
allowlist), snapshot pre/post (snap-pac), `pacman -Syu` completo mai
parziale, `flatpak update`, avviso riavvio kernel/KDE. Mirror solo
HTTPS (geo mirror + reflector `--protocol https`), firme pacchetti
`Required`. `fwupd` presente (firmware via Discover). Limiti noti:
(1) da spec niente aggiornamenti forzati → la finestra di esposizione
dipende dall'utente che clicca; Arch non ha canale "solo sicurezza",
ogni ritardo accumula CVE. Valutare escalation della notifica dopo
N giorni / per pacchetti critici (kernel, browser). (2) I pacchetti
`tushios-*` non si aggiornano affatto (SEC-02). (3) `DatabaseOptional`:
db repo non firmati accettati (standard Arch, i pacchetti restano
firmati `Required`).

### SEC-15 — Segreti nel repo (OK)

`git grep` su tutto l'albero per pattern `BEGIN … PRIVATE KEY`,
`AKIA…`, `ghp_…`, `github_pat_…`, `xox…`, `sk-…`, `AIza…` e
assegnazioni `password/api_key/secret/token = …`: nessun segreto
(solo nomi di variabili/opzioni). `git log --all -S 'PRIVATE KEY'`
(29 commit): vuoto. `.gitignore` copre `*.key/*.pem/*.asc/.env/
credentials*` ecc.; `etc/shadow` versionato contiene solo root
bloccato e utente live a password vuota (da spec). `gen-gpg-key.sh`
rifiuta di generare la chiave dentro il repo.

### Altro verificato OK

- **Polkit live (SEC-17)**: YES solo per utente `tushios`/wheel,
  sessione locale attiva, allowlist chiusa di azioni/namespace noti,
  fallback pkexec solo per programmi elencati con path esatti (niente
  suffissi), fuori `org.freedesktop.systemd1.*` e pkexec generico.
  In live non concede nulla oltre il sudo NOPASSWD già presente;
  rimossa da postinstall sull'installato, dove vale `auth_admin`.
- **Permessi ISO (SEC-18)**: `profiledef.sh` forza shadow/gshadow
  600, sudoers.d 750, sudoers 440, ufw user rules 640, home live 750,
  polkit live 644. I nuovi file H3 (sysctl, sshd drop-in) sono 644
  root: corretti per i rispettivi demoni.
- **Kernel/boot**: microcode Intel+AMD in initramfs, nessuna
  `mitigations=off` in cmdline live/installato, `os-prober` attivo
  (necessario dual-boot; esegue probe sui dischi da root a ogni
  `grub-mkconfig`, superficie nota e standard). GRUB senza password:
  SEC-16, mitigabile davvero solo con LUKS (SEC-01) o password
  firmware; una password GRUB da sola bloccherebbe anche il recovery
  degli snapshot per utenti neofiti — non consigliata di default.
- **Firefox**: policy con telemetria/studi/Pocket disattivati,
  tracking protection attiva. **Welcome**: comandi privilegiati via
  pkexec (Calamares) o stringa `sudo pacman -Syu …` mostrata
  all'utente per NVIDIA — sull'installato sudo chiede la password.
- **firstboot/flathub/reflector**: servizi root best-effort, remote
  Flathub aggiunto via HTTPS (chiave GPG Flathub nel `.flatpakrepo`,
  TOFU standard), reflector solo HTTPS.

### Nota J8 — KDE Connect e ufw (SEC-21, Bassa accettata)

`kdeconnect` è in `packages.x86_64` (parità "Collegamento al
telefono") ma con la policy deny-incoming il pairing fallirebbe in
silenzio: KDE Connect scopre il telefono con pacchetti UDP in
broadcast e poi parla su TCP, sempre nell'intervallo 1714–1764
(profilo gufw `kde-connect` del pacchetto: `1714:1764/tcp|udp`).
J8 apre quindi quell'intervallo **in ingresso, TCP e UDP, solo da
sorgenti private**:

- `iso/airootfs/etc/ufw/user.rules`: 6 regole, sorgenti
  `192.168.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12` (RFC1918);
- `iso/airootfs/etc/ufw/user6.rules`: 4 regole, sorgenti `fc00::/7`
  (ULA, equivalente RFC1918) e `fe80::/10` (link-local, non
  instradabile). Nessuna sorgente globale, v4 o v6: da Internet
  resta tutto DROP come prima.

Le regole sono scritte nel formato canonico che ufw stesso genera
(riga `### tuple ### allow … comment=<hex>` + riga `-A … -m
multiport --dports 1714:1764 -s <rete> -j ACCEPT`), verificato
contro il codice ufw del pacchetto in cache di build: compaiono in
`ufw status numbered` con commento "KDE Connect (solo LAN
privata)", sono cancellabili da CLI/gufw e sopravvivono alla
riscrittura dei file da parte di ufw (il blocco di commento libero
in testa ai file no, le tuple sì). Solo ingresso: l'uscita è già
allow e le risposte le copre il conntrack delle `before.rules`.
Vale live e installato (airootfs copiato da Calamares; il
postinstall reimpone solo le policy di default, non fa `ufw
reset`, quindi le regole restano). Permessi 640 già in
`profiledef.sh` (SEC-18).

**Rischio residuo, da conoscere.** Il filtro per sorgente privata
non è autenticazione e non distingue la LAN di casa da qualsiasi
altra rete privata: su Wi-Fi di hotel/café/ufficio, hotspot o VPN
con indirizzi RFC1918, ogni altro client di quella rete può
raggiungere le porte 1714–1764 di `kdeconnectd` (in LAN la sorgente
è anche spoofabile). Il pairing resta protetto da conferma
esplicita dell'utente e TLS con certificato pinnato, quindi un
dispositivo non accoppiato non controlla il PC; restano però
esposti, a chiunque stia sulla stessa rete privata: fingerprinting
del servizio, spam di richieste di pairing, DoS e eventuali bug
pre-autenticazione del protocollo KDE Connect su un intervallo di
51 porte. È lo stesso compromesso di ogni distro che pre-apre KDE
Connect, ristretto qui alle sole reti private invece che a
`Anywhere` come farebbe il profilo gufw di serie. In live il
rischio è marginalmente più alto (sessione senza password, SEC-05):
non accoppiare telefoni in live su reti non fidate.

**Come chiuderle** (chi non usa KDE Connect): da gufw cancellare le
regole col commento sopra, oppure per ciascuna rete/protocollo
`sudo ufw delete allow from 192.168.0.0/16 to any port 1714:1764
proto tcp` (idem `udp`, `10.0.0.0/8`, `172.16.0.0/12`, `fc00::/7`,
`fe80::/10`). Da valutare in futuro, fuori scope J8: aprire solo
alla prima apertura di KDE Connect (prompt stile Windows Firewall)
invece che di serie, e aggiornare il commento in
`etc/ufw/ufw.conf` che dice ancora "user.rules vuote".

## Verifiche consigliate (prossima ISO / autotest)

1. Installazione VM con username `tushios` → password impostata,
   niente password vuote in shadow (SEC-06); aggiungere controllo
   autotest permanente + hash `$y$`.
2. `ufw status verbose` live e installato: active, deny/allow/disabled(routed)
   (forwarding spento; policy DROP, run05);
   `ss -tulnp` a desktop avviato e dopo apertura print-manager
   (avahi/cups, SEC-08). `ufw status numbered`: presenti le 10
   regole KDE Connect J8 (SEC-21) solo da reti private, pairing
   telefono riuscito in LAN.
3. `systemctl is-enabled sshd` = disabled; attivandolo a mano,
   login password rifiutato, chiave accettata (SEC-04).
4. `sysctl kernel.kptr_restrict kernel.yama.ptrace_scope
   kernel.unprivileged_bpf_disabled` = 2/1/1 su live e installato;
   Firefox/Flatpak si avviano (sandbox intatte).
5. `sudo -l` e timestamp: seconda invocazione dopo 6 minuti richiede
   di nuovo la password sull'installato.
6. Prima di una release pubblica: chiudere SEC-01 (o dichiarare LUKS
   non supportato), SEC-02 punti 1–4, SEC-03 guida sbctl.

## Superficie di rete/servizi — audit statico 2026-12-20

Perimetro: inventario statico di tutto ciò che ascolta o può ascoltare,
live e installato. Fonti: symlink `airootfs/etc/systemd/**`,
`services-systemd.conf` + `postinstall.sh` Calamares (sola lettura),
config in airootfs, `packages.x86_64` e default reali dei pacchetti in
cache di build (`.build-env`, estratti in /tmp: cups 2.4.21, bluez
5.88, ufw 0.36.2, openssh 10.6p2, avahi 0.9rc5, kdeconnect 26.12,
ModemManager/fwupd/power-profiles/flatpak/NM/smartmontools).
**Statico ≠ runtime**: nessun QEMU/build in questo audit; l'ultima
sottosezione elenca cosa va confermato in VM sulla prossima ISO
(ISO5). `nss-mdns` e `sane-airscan`, appena aggiunti a
`packages.x86_64`, non erano ancora in cache: i loro default sono
dichiarati da conoscenza upstream e marcati "da verificare".

### Tabella superficie

| Servizio | Ascolto | Live | Installato | ufw | Verdetto |
|---|---|---|---|---|---|
| ufw | — (nft/iptables) | attivo (symlink) | attivo (services-systemd mandatory + postinstall `default deny in / allow out / --force enable`) | DROP in / ACCEPT out / DROP fwd, IPv6 on, `LOGLEVEL=low` | OK; eccezioni before.rules sotto |
| NetworkManager + wpa_supplicant | D-Bus locale; client DHCP UDP 68, Wi-Fi | attivo | attivo | DHCP reply in before.rules | OK; niente dnsmasq in ISO → hotspot senza DHCP server |
| DNS | client UDP/TCP 53 verso resolver DHCP | NM scrive `/etc/resolv.conf` | idem (networkcfg copia resolv.conf live, NM lo riscrive) | out allow | Plain DNS, niente DoT (NET-06) |
| systemd-resolved | 53/5353/5355 in run05 | **enabled in ISO5** (run05, in ascolto) senza symlink/preset in airootfs: abilitazione da meccanismo di build non tracciato — scarto dal design (DNS via NM). **Fix ISO6**: mask in airootfs + preset disable, come networkd | idem (mask copiato) | nessuna regola: listen solo localhost/link-local | Fix in ISO6, verificare `is-enabled` = masked e niente listen 53/5353/5355; NSS `resolve` cade su files/dns |
| systemd-timesyncd | client NTP UDP 123 out, nessun listen | attivo (symlink sysinit) | attivo (symlink copiato) | out allow | OK; niente NTS (timesyncd non lo supporta) |
| sshd (openssh) | TCP 22 **solo se attivato a mano** | spento; drop-in key-only | spento; drop-in copiato | nessuna regola → DROP anche se avviato | OK (SEC-04); niente `sshd.socket` nel pacchetto Arch, host key assenti da airootfs (generate da `sshdgenkeys` al primo avvio, mai condivise tra installazioni) |
| CUPS | TCP 631 **solo localhost** + unix socket (`Listen localhost:631` default pacchetto verificato); `WebInterface Yes` ma localhost, `/admin` `@SYSTEM`, `Browsing Yes` dnssd | `cups.socket` socket-activated (symlink sockets.target.wants), cupsd esce dopo 60s idle | `cups.socket` anche da services-systemd (NET-04 chiuso: niente cupsd residente) | nessuna regola 631 → DROP da LAN anche con condivisione attiva finché `Listen` resta localhost | OK esposizione, live/installato allineati |
| Avahi (dep cups, +nss-mdns) | mDNS UDP 5353 multicast tutte le interfacce, quando parte | non abilitato, **attivazione D-Bus** (`org.freedesktop.Avahi`) da cups/sane-airscan/app scoperta | idem | before/before6 lasciano passare 5353 multicast (SEC-07) | Mitigato NET-01: publish ridotto al minimo |
| nss-mdns | — (libreria NSS, query mDNS out) | pacchetto appena aggiunto | idem | — | Probabilmente **inerte**: nessuna riga `mdns` in nsswitch (NET-05, da verificare) |
| sane-airscan | solo client: scoperta eSCL via mDNS + WSD (UDP 3702 multicast out, risposte effimere) | presente (skanpage) | idem | risposte coperte da conntrack/multicast before | OK, nessun listen (default da verificare, pacchetto non in cache) |
| KDE Connect | TCP+UDP 1714–1764 tutte le interfacce, daemon utente autostart XDG (`org.kde.kdeconnect.daemon`) | attivo in sessione live | attivo in sessione utente | in solo da RFC1918 / ULA `fc00::/7` / link-local `fe80::/10` (10 regole tuple verificate) | Bassa accettata SEC-21; pairing con conferma+TLS pinnato |
| Bluetooth (bluez) | radio BR/EDR+LE, D-Bus `org.bluez`; non discoverable di default | `bluetooth.service` attivo, controller AutoEnable | idem (services-systemd) | n/a (non IP) | Mitigato NET-02; AutoEnable accettato (periferiche al login) |
| ModemManager | D-Bus `org.freedesktop.ModemManager1`, nessun listen IP | non abilitato, attivazione D-Bus (NM lo chiama se c'è un modem) | idem | — | OK; azioni protette da polkit |
| fwupd | D-Bus `org.freedesktop.fwupd`; download metadata HTTPS LVFS su richiesta Discover | non abilitato, D-Bus; `fwupd-refresh.timer` **non** abilitato (nessun wants nel pacchetto) | idem | out allow | OK; niente check periodico residente (notifier Discover mascherato in skel) |
| power-profiles-daemon, switcheroo-control, udisks2, accountsservice, polkit, flatpak-system-helper | solo D-Bus di sistema, nessun listen IP | attivazione D-Bus | idem | — | OK; nessun PackageKit in ISO (escluso di proposito), niente geoclue/colord/rtkit in cache |
| PipeWire/PulseAudio, Plasma, SDDM | unix socket sessione; greeter SDDM su Xorg senza `-listen tcp` esplicito (default Xorg moderno: nolisten) | attivi | attivi | — | OK, da confermare `ss -tlnp` in VM (niente 6000) |
| Samba | — | **assente**: nessun pacchetto server; in cache solo `smbclient` (libreria client, dep kio-extras/vlc) | idem | nessuna regola 137-139/445 | OK confermato; niente gvfs-smb, niente NFS/rpcbind |
| Unit transitive inerti | — | `snmpd`/`snmptrapd` (dep net-snmp di cups), `cups-lpd.socket` (515), `smartd`, `sshdgenkeys`: presenti su disco, **non abilitate**, nessuna attivazione D-Bus/socket | idem | — | Info: superficie solo se l'utente le abilita a mano |
| Reflector | client HTTPS | oneshot solo-live (`ConditionKernelCommandLine=archisolabel`), `--protocol https` | `reflector.timer` settimanale (services-systemd + symlink timers) | out allow | OK, solo HTTPS |
| Flatpak/Discover | client HTTPS `dl.flathub.org` | remote aggiunto da `tushios-flathub.service` (oneshot, chiave GPG nel `.flatpakrepo`) | idem + postinstall passo 7 | out allow | OK; notifier autostart mascherato in skel (niente polling) |
| pacman / tushios-updater | client HTTPS mirror | `SigLevel=Required`, mirror geo HTTPS | idem; check 12h solo-notifica, apply pkexec `auth_admin_keep` | out allow | OK (SEC-02/14 per i limiti noti) |
| archlinux-keyring-wkd-sync.timer | client HTTPS settimanale | wants shipped dal pacchetto systemd | idem | out allow | OK |
| grub-btrfsd, snapper timer, fstrim, oomd, plymouth | locali (inotify/D-Bus) | attivi/condizionati a config | attivi | — | OK, nessuna rete |

**ufw in dettaglio.** Ordine effettivo: `before.rules` (loopback,
established/related, ICMP utili + echo-request, DHCP client, mDNS
5353 multicast, SSDP 1900 multicast; v6 anche RA/NS/NA e DHCPv6) →
`user.rules` (sole 10 regole KDE Connect LAN) → policy DROP.
`IPT_MODULES="nf_conntrack_ftp nf_nat_ftp nf_conntrack_netbios_ns"`
in `etc/default/ufw`: i moduli helper vengono caricati ma
l'assegnazione automatica degli helper conntrack è disattivata di
default nel kernel da anni (`nf_conntrack_helper=0`), quindi inerti
finché nessuno li aggancia con regole CT esplicite; rimuoverli è
igiene possibile, non urgente (proposta sotto). Logging `low` attivo.

**sysctl** (`98-tushios-hardening.conf`, H3): rp_filter **non** è nel
file ma lo applica ufw da `/etc/ufw/sysctl.conf` del pacchetto
(verificato: `rp_filter=1` all/default) finché ufw è attivo; scelta
documentata per le VPN asimmetriche. syncookies, redirect/source-route
off v4+v6, `kptr_restrict=2`, `dmesg_restrict=1`, `ptrace_scope=1`,
BPF non privilegiato off, `perf_event_paranoid=3` presenti.
`user.max_user_namespaces` **lasciato aperto di proposito**: chiuderlo
romperebbe sandbox Firefox/Flatpak/bubblewrap, il guadagno su un
desktop monoutente non ripaga. Giudizio confermato.

### Live vs installato

- Live: utente `tushios` password vuota, autologin SDDM, sudo
  NOPASSWD, polkit YES su allowlist chiusa solo sessione locale
  attiva (SEC-05/17). **SSH in live non è un rischio**: sshd spento,
  nessuna regola ufw per la 22, e anche avviandolo a mano il drop-in
  impone key-only + `PermitEmptyPasswords no` + `PermitRootLogin no`
  → login di rete sull'utente senza password impossibile. Non
  critico, verificato staticamente su tre livelli indipendenti.
- Installato: postinstall rimuove sudoers live (glob `*live*`),
  polkit live, autologin SDDM, launcher/config lock live da
  skel/home, account live se esiste un altro utente, `passwd -l
  root`; `users.conf` password forte obbligatoria, niente autologin
  preselezionato. Residuo noto SEC-06 (username scelto = `tushios`).
- `unpackfs` esclude `home/tushios`, cache pacman e `var/log`:
  niente home/log live sull'installato. `networkcfg` copia invece le
  connessioni NM live (password Wi-Fi in chiaro nelle keyfile root
  600, voluto e documentato) e `resolv.conf`.
- Servizi solo-live residui sull'installato: `tushios-reflector-live`
  resta ma la condizione cmdline `archisolabel` è falsa → saltato;
  `tushios-firstboot`/`tushios-flathub` idempotenti/marker. Nessun
  servizio dev/test trovato (niente debug-shell, niente getty
  autologin, niente telnet/ftp).

### Finding e fix di questo audit (richiede rebuild ISO5)

- **NET-01 (Bassa) — Avahi pubblicava coi default impliciti.**
  Fix: nuovo `iso/airootfs/etc/avahi/avahi-daemon.conf` (backup file
  del pacchetto, sopravvive a pacstrap/Calamares):
  `publish-workstation=no`, `publish-hinfo=no` (già default, ora
  fissati), `publish-domain=no`, `enable-wide-area=no`,
  `enable-reflector=no`, `allow-point-to-point=no`;
  `publish-addresses=yes` tenuto per `<hostname>.local`. La scoperta
  stampanti/scanner in ingresso non cambia.
- **NET-02 (Bassa) — Bluetooth pairable senza timeout.**
  Default bluez `PairableTimeout=0` (per sempre) e
  `DiscoverableTimeout` 180 solo implicito. Fix: nuovo
  `iso/airootfs/etc/bluetooth/main.conf` (backup file bluez):
  entrambi 180s, `AlwaysPairable=false`, `JustWorksRepairing=never`
  fissati, `AutoEnable=true` esplicito e motivato.
- **NET-03 (Bassa, privacy) — IPv6 senza privacy extensions.**
  Fix: `ipv6.ip6-privacy=2` in
  `airootfs/etc/NetworkManager/conf.d/10-tushios.conf` (indirizzi
  temporanei in uscita come Windows; stabile resta per la LAN).
- Commento stale in `airootfs/etc/ufw/ufw.conf` ("user.rules vuote",
  segnalato in nota J8) corretto con le regole KDE Connect e il
  logging. Solo commento, nessuna regola toccata.
- **NET-04 (Bassa, proposta non applicata — tocca calamares-config):**
  sull'installato `services-systemd.conf` abilita `cups` (service,
  cupsd sempre attivo) mentre la live usa `cups.socket`
  socket-activated con uscita idle. Allineare all'installato
  socket-only: in `packages/tushios-calamares-config/files/etc/
  calamares/modules/services-systemd.conf` sostituire
  `- name: cups` con `- name: cups.socket` (e valutare
  `cups.path`, che `Also=` del service abilitava). Esposizione
  invariata (localhost), meno processo residente su PC 4 GB.
- **NET-05 (Bassa, proposta — funzionalità/privacy):** `nss-mdns`
  senza riga `mdns` in `/etc/nsswitch.conf` (nessun file in airootfs,
  default glibc `hosts: mymachines resolve [!UNAVAIL=return] files
  myhostname dns`) è probabilmente inerte per la risoluzione
  `.local` (la scoperta stampanti via D-Bus avahi funziona comunque).
  Se in VM `getent hosts <altro>.local` fallisce, aggiungere
  `iso/airootfs/etc/nsswitch.conf` (verificare che sia backup file
  glibc) con `hosts: mymachines files mdns_minimal [NOTFOUND=return]
  myhostname dns`. Tradeoff noto: nomi `.local` spoofabili da chi è
  sulla LAN, standard su Ubuntu/Fedora; `files` prima di mdns
  protegge i nomi in `/etc/hosts`.
- **NET-06 (Info, proposta):** DNS in chiaro dal DHCP, niente
  resolved/DoT, policy Firefox senza pinning DoH (il rollout Mozilla
  potrebbe attivare DoH da solo). Per un alpha va bene così
  (captive portal e nomi LAN intatti); valutare in futuro
  systemd-resolved con `MulticastDNS=no` + DoT opportunistico, o
  policy `DNSOverHTTPS` esplicita in `etc/firefox/policies/`.

### Rischi accettati (motivati)

Eccezioni multicast/ICMP di ufw before.rules (SEC-07, scoperta
dispositivi); KDE Connect da qualsiasi rete privata (SEC-21, pairing
confermato); Bluetooth AutoEnable (SEC-10, periferiche al login);
avahi `publish-addresses` (nome `.local`); uscita tutta aperta
(desktop, non server); DNS plain (NET-06); userns non privilegiati
aperti (sandbox browser/Flatpak); rp_filter solo via ufw (VPN
asimmetriche); moduli helper conntrack caricati ma inerti.

### Checklist VM (ISO5, live e installato)

1. `ss -tulnp` a desktop avviato, poi dopo apertura print-manager/
   skanpage: attesi solo KDE Connect 1714–1764 (utente), cupsd
   127.0.0.1:631/`[::1]:631` a richiesta, avahi UDP 5353; **niente**
   22, 445, 515, 6000, 161 in ascolto.
2. `sudo ufw status verbose` + `numbered`: active, deny/allow/disabled(routed),
   logging low, 10 regole KDE Connect solo reti private; da altro
   host LAN: `nmap -Pn <ip>` → tutto filtered tranne eventuale
   1714–1764; ping risponde (accettato).
3. `systemctl is-enabled sshd avahi-daemon cups cups.socket
   bluetooth systemd-resolved systemd-networkd` live e installato;
   confronto con la tabella sopra (in particolare cups service vs
   socket, NET-04).
4. SSH: `sudo systemctl enable --now sshd`, da altro host login con
   password rifiutato (`Permission denied (publickey)`), con chiave
   accettato; in live stesso test sull'utente `tushios`.
5. Bluetooth: `bluetoothctl show` → `Discoverable: no` a riposo;
   aprendo Impostazioni Bluetooth diventa discoverable e torna `no`
   dopo ~3 minuti (NET-02).
6. Avahi: da altro host `avahi-browse -a` / `dns-sd -B`: nessun
   record `_workstation._tcp` del PC; stampante/scanner di rete
   scoperti e funzionanti (NET-01 non rompe la scoperta).
7. `getent hosts <hostname-altro>.local` (NET-05) e
   `cat /etc/resolv.conf` + `resolvectl status` (resolved giù).
8. IPv6: `ip -6 addr` → indirizzo temporaneo presente e usato in
   uscita (`curl -6 ifconfig.me` ≠ indirizzo stabile) (NET-03).
9. Installato: `sudo -l` chiede password, niente file `*live*` in
   `/etc/sudoers.d`, `/etc/polkit-1/rules.d`, `/etc/sddm.conf.d`;
   nessun utente con password vuota in shadow (SEC-06).
