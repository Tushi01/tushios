# Rebuild 6 — checklist pre-build ISO6 (inventario 2026-12-20, agg. a `c57062b` + fix run05)

ISO5 buildata da HEAD **`336bcba`** (SHA `c97b456a…`, 1069 pkg,
evidenze in `../rebuild-5/`), in test VM (installazione +
update/rollback + LUKS) al momento di questo inventario. ISO6 =
ISO5 + delta sotto. Build ISO6 eseguita 2026-12-20 da HEAD `d627072` dopo triage
host-side ISO5 (sezione bug in fondo): ISO
`out/tushios-2026.12.20-x86_64.iso`, SHA `b15e649f…`, 1073 pkg,
verifiche contenuto PASS (summary.md). Boot test VM da fare.

Boot live ISO5: PASS parziale (`e32636e`, run install-20:
GRUB/Plymouth/welcome/desktop/Start/tastiera IT); host reboot a
metà vmchecks, VM da riavviare per chiudere installazione,
update/rollback e LUKS.

## Delta post-ISO5 committato (336bcba..c57062b, 19 commit)

Classi: **ISO** = cambia contenuto ISO (airootfs/packages.x86_64/
pacchetto locale in ISO); docs/test/script-release = non entra
in ISO da solo.

| Commit | Classe | Contenuto |
|---|---|---|
| `86caa67` | test | boot-uefi-04 ISO4 PASS, evidenze |
| `db660f1` | docs | QUICKSTART/FAQ allineate a ISO5 |
| `f8e63d4` | docs | checklist VM unica ISO5 |
| `fcdaad8` | docs/test | evidenze rebuild-5 (ISO5 da 336bcba) |
| `86de055` | docs | stato allineato a ISO5 buildata |
| `4257101` | docs | DUAL-BOOT.md (mai testato, dichiarato) + link FAQ/QUICKSTART |
| `a0a9242` | docs | BACKUP.md, snapshot ≠ backup, proposta kup |
| `92aa4f7` | **ISO (airootfs)** | firstboot: dispatcher NM `99-tushios-firstboot` (retry Flathub/reflector a connessione attiva), `tushios-flathub.timer` ogni 30 min finché manca lo stamp, stamp solo a successo, appstream su installato, via `network-online`, kxkbrc IT solo in live vera |
| `6c7a961` | **ISO (packages)** | `kup` in `iso/packages.x86_64` (backup file utente KDE; prefetch da fare, sotto) + BACKUP.md |
| `3f9b018` | **ISO (pacchetto)** | NET-04: calamares-config pkgrel 11, `cups.socket` invece di `cups` su installato |
| `574a9f4` | docs/test | questa checklist (prima versione) |
| `9bddef6` | **ISO (pacchetto)** | welcome pkgrel 6: scheda «Proteggi i tuoi file» (kup, solo installato) + banner Flathub non pronto |
| `b22980b` | **ISO (pacchetti)** + docs | updater 0.1.3 (UX zero-terminale, password annullata leggibile, `--pause` ovunque) + welcome pkgrel 7 (lancia apply con `--pause`); UPDATE-ROLLBACK.md |
| `fdf54ae` | docs | RELEASE-GATES.md, hosting gratuito, gate alpha/beta |
| `e32636e` | test | ISO5 boot live PASS parziale, screenshot; VM da riavviare |
| `f461b38` | script-release + pacchetto **NON in ISO** | fix `scripts/release.sh` v0.1-alpha; scheletro `tushios-keyring` 0.1.0-1 con keyring **vuoti** (chiave vera inesistente, gate B3) |
| `5930af7` | script-release + docs | `scripts/repo.sh --sign` fail-closed, prova Required in /tmp |
| `e43e897` | docs | PRIVACY.md, LICENSES.md, TRADEMARKS.md, LICENSE GPL-3.0 completa (repo, non necessariamente ISO) |
| `c57062b` | **ISO (airootfs)** + docs | skel `PlasmaUserFeedback` con `FeedbackLevel=0` (feedback/telemetria KDE spenti di serie, riattivabili dall'utente) + PRIVACY.md |

Delta ISO6 effettivo (contenuto): `92aa4f7` firstboot,
`6c7a961` kup, `3f9b018` cups.socket, `9bddef6`+`b22980b`
welcome/updater, `c57062b` feedback KDE off, più i fix run05
sotto (calamares-config pkgrel 12, resolved mascherato). Il resto è
docs/test/script di release e non richiede rebuild da solo.

## Fix run05 (ISO5 pagine PASS, exec bloccata da reboot host)

Evidenza: `docs/test-evidence/install-20-1/NOTES-iso5.md`, TEST-REPORT
Run 05. Tutti richiedono il rebuild raggruppato ISO6:

8. **Checkbox autologin assente** (pagina Utenti): causa
   `displayAutologin` default false in 3.4.3 + chiave morta
   `setAutoLogin`. Fix `users.conf`: `displayAutologin: true`,
   `doAutologin: false` (default OFF resta); via anche
   `requireStrongPasswords`/`userShell` morti (→ `user.shell`),
   `hostname.location: EtcMachineId` → `EtcFile`.
9. **ERROR swap old/new-style** in stderr: `ensureSuspendToDisk`
   legacy con `userSwapChoices`. Rimossa; default GUI No swap +
   btrfs invariato. ESP migrata ad alias deprecati → forma `efi:`
   (512MiB, label ESP, /boot/efi); via `allowZfs` morta.
10. **xkb "Error loading new keyboard description"**: innocuo,
    `setxkbmap` hardcoded contro Xwayland (nessuna chiave per
    spegnerlo in 3.4.3); percorso autorevole locale1, pinnato
    `useLocale1: true` + `xOrgConfFileName` in `keyboard.conf`.
    Documentato nel file, nessuna azione VM oltre a layout IT ok.
11. **Requisiti welcome non mostrati**: comportamento upstream
    (elenco solo se non soddisfatti; controlli bloccanti attivi).
    Documentato in `welcome.conf`, nessuna modifica funzionale.
12. **ufw routed disabled**: atteso (ip_forward spento; policy
    forward DROP già in `etc/default/ufw`). Checklist/docs
    allineati; postinstall ora impone anche `default deny routed`.
13. **systemd-resolved enabled in live** senza symlink/preset in
    airootfs (design: DNS via NetworkManager): mask
    `iso/airootfs/etc/systemd/system/systemd-resolved.service`
    → `/dev/null` + `disable` in preset 10-tushios, come networkd.
    PRIVACY/SECURITY-AUDIT allineati.
14. **ISO test rapida** per exec in finestra host ~2h:
    `scripts/build-test-iso-fast.sh` + `docs/FAST-TEST-ISO.md`
    (lz4/256K, guest 2304, raw/cache=unsafe; stima exec 80–120
    min, 60–90 solo ottimistico). Solo test, mai release.

Pacchetto: `tushios-calamares-config` **0.1.0-11 → 0.1.0-12**
(sha256sums riallineate: keyboard/partition/users/welcome/
postinstall; YAML+schema upstream 3.4.3 validati per i moduli
toccati — partition resta con `defaultPartitionTableType` letto
dal codice ma assente dallo schema upstream).

## Fix host-side ISO5 (validazione disco installato, 2026-12-20)

Evidenza: `docs/test-evidence/install-hostside/NOTES.md` (boot
installato/SDDM/login/welcome, autotest finale 49 PASS 1 FAIL
5 WARN, snapshot GRUB, update/rollback PASS con workaround).
Bug che avverrebbero identici con Calamares, fixati per ISO6:

15. **SNAPPER_CONFIGS=""** (INST-03/11 FAIL): il pacchetto snapper
    installa già la riga vuota, il grep "aggiungi se manca" del
    postinstall non aggiungeva mai `root`. Fix: merge idempotente
    via `set_kv` (root aggiunto, altre config preservate).
    calamares-config **pkgrel 12 → 13**, sha postinstall
    riallineata. Mock shell su file campione vuoto/root/altro/
    assente/commentato/senza-virgolette, 2 giri: 7/7 PASS.
16. **`fakeroot` assente**: checkupdates lo richiede a runtime ma
    non è depends di pacman-contrib su Arch → updater
    `--check/--apply` falso "repository irraggiungibili". Fix:
    `fakeroot` in `iso/packages.x86_64` (sezione base, dopo
    pacman-contrib) + depends di tushios-updater (**0.1.3-1 →
    0.1.3-2**, sha riallineata anche per HOME sotto). Verificato
    DB core locale `.build-env`: **fakeroot 2:1.37.2-1**, pacchetto
    **già in cache** `.build-env` → nessun prefetch aggiuntivo.
17. **Orca Meta+Alt+S perso al primo login** (INST-17 FAIL): skel/
    home pre-login avevano `[orca.desktop] _launch`, dopo il primo
    login Plasma kglobalshortcutsrc riscritto senza la voce.
    Causa: `orca.desktop` upstream è `NoDisplay=true` (verificato
    nel pacchetto orca 51.2-1 in cache) e kglobalaccel non registra
    il componente `_launch` di un desktop file NoDisplay. Fix:
    launcher visibile nostro `tushios-orca.desktop` in airootfs
    `/usr/share/applications` (Exec=orca, Categories Accessibility,
    `X-KDE-Shortcuts=Meta+Alt+S`, niente NoDisplay/autostart) +
    skel `[tushios-orca.desktop]`. INST-17 aggiornato a binding +
    launcher visibile. Da riverificare in VM ISO6 (primo login).
18. **Minori**: updater `HOME` unbound con env senza HOME (default
    da passwd, fallback /tmp; `env -u HOME --version` ok, mock
    updater 14/14 PASS); script UR parse `snapper list` con
    separatore unicode `│` oltre a `|` (sed, non tr byte-wise che
    rompeva il campo Tipo; fixture unicode/ASCII, locale UTF-8 e
    C: PASS, UR-33 falso FAIL chiuso); grep INST-14 corretto
    (`Option "XkbLayout" "it"`, falso WARN chiuso); SDDM indicatore
    US al primo boot: `[X11] DisplayCommand=/etc/sddm/Xsetup-tushios`
    (airootfs, 755 in profiledef) che applica con setxkbmap il
    layout di `00-keyboard.conf` (non forza "it": legge la scelta
    Calamares; Xsetup upstream vuoto, setxkbmap già in ISO5).
19. **Autotest post-ISO5 applicato**: INST-12 cups.service/path
    enabled = FAIL (socket-only ISO6), INST-15 attesa
    `tushios-update 0.1.3`. `bash -n` su script toccati ok.

## Dettaglio delta ISO6

1. **Firstboot** (`92aa4f7`): vedi tabella. **Richiede rebuild:
   non in ISO5.**
2. **`kup` in `iso/packages.x86_64`** (`6c7a961`, sezione app
   KDE, dopo kdialog): backup grafico file utente su disco
   esterno, modalità sincronizzata rsync, niente `bup`.
   Verificato in DB `extra` locale `.build-env`: **kup 6.8.4-1**
   (2,8 MB installati / 0,6 compressi, gruppo plasma).
   `docs/BACKUP.md`: kup in arrivo in ISO6, non in ISO5; passi
   GUI da descrivere solo dopo prova VM (etichette non
   verificate = non promesse).
3. **NET-04** (`3f9b018`, `docs/SECURITY-AUDIT.md`):
   `packages/tushios-calamares-config` **pkgrel 10 → 11**,
   `services-systemd.conf`: `- name: cups` → `- name: cups.socket`
   (socket-only come in live; `cups.path`, che `Also=` del service
   abilitava, deliberatamente non abilitato: parità live).
   sha256sums riallineate e riverificate (sotto).
4. **Welcome 0.2.0-7** (`9bddef6` pkgrel 6 + `b22980b` pkgrel 7):
   scheda «Proteggi i tuoi file» solo su installato (snapshot ≠
   backup in italiano semplice, apre `systemsettings kcm_kup`;
   kup assente = dialog onesto con copia manuale Dolphin, niente
   crash); banner ambra Flathub non pronto solo installato se
   stamp `/var/lib/tushios/flathub-done` assente **e** remote
   assente in `flatpak remotes --system` (controllo in thread,
   timeout 3 s, polling max ~6 s; live/pronto/sconosciuto =
   nessun avviso, niente falsi allarmi); «Aggiorna il sistema»
   lancia `tushios-update --apply --pause` (esito leggibile,
   password annullata compresa). Id KCM ed etichetta italiana
   da verificare in VM ISO6.
5. **Updater 0.1.3-1** (`b22980b`, da 0.1.2-1): launcher
   `tushios-update.desktop` senza pkexec esterno
   (`Exec=/usr/bin/tushios-update --apply --pause`, si eleva da
   solo inoltrando `--pause`): password annullata/sbagliata non
   fa sparire la finestra, messaggio in italiano; trap SIGHUP;
   banner non chiudere/non spegnere; domande pacman spiegate;
   Flatpak per-utente aggiornato come utente invocante; `.pacnew`
   spiegati; rotazione log 1 MiB; avviso riavvio anche con esito
   Flatpak parziale. `tushios-update --version` →
   `tushios-update 0.1.3`.
6. **Feedback KDE off** (`c57062b`):
   `iso/airootfs/etc/skel/.config/PlasmaUserFeedback` con
   `[Global] FeedbackLevel=0` (NoTelemetry; stesso file che
   scrive Impostazioni > Feedback, utente può alzarlo).
   Vale per utenti creati da skel (live + installato).
7. **Privacy/licenze** (`e43e897`): `docs/PRIVACY.md`,
   `docs/LICENSES.md`, `docs/TRADEMARKS.md`, `LICENSE` nel repo.
   **Non necessariamente in ISO**: nessuna azione airootfs/
   pacchetto in questo commit; verificarne solo la presenza nel
   repo, non nello squashfs (salvo decisione esplicita futura).

## NON in ISO6 (in attesa, non applicare senza esito VM/decisione)

- **`tushios-keyring` 0.1.0-1** (`f461b38`): scheletro con
  `keyrings/tushios.{gpg,trusted,revoked}` **vuoti** perché la
  chiave vera non esiste ancora (cerimonia/gate B3 in
  `packages/tushios-keyring/README.md`). **Escluso da ISO6 e da
  `iso/packages.x86_64`** (verificato: non presente): buildarlo/
  includerlo ora darebbe fiducia vuota o `pacman-key --populate`
  senza chiave. Entra solo con chiave pubblica vera inserita e
  repo firmato (`scripts/repo.sh --sign`, `5930af7`, è pronto
  fail-closed ma è script host-side, non contenuto ISO).
- **NET-05** (nsswitch `mdns`): confermare prima in VM ISO5
  (`getent hosts <altro>.local`); applicare solo se fallisce.
- **Autotest post-ISO5: APPLICATO** (fix host-side punto 19):
  INST-12 cups.service/`cups.path` enabled = FAIL, INST-15 attesa
  `tushios-update 0.1.3`, INST-14 grep XkbLayout corretto,
  INST-17 su `tushios-orca.desktop`. Non usare più questo autotest
  su ISO5 installata (INST-12/15/17 fallirebbero per costruzione).
- Bug/fix dal test VM ISO5: sezione in fondo, da riempire.

## Pacchetti locali da rebuildare

Versioni esatte dai PKGBUILD a HEAD `c57062b` (ISO5 = PKGBUILD
a `336bcba`). sha256sums riverificate staticamente il
2026-12-20 (ricalcolo su tutti i `source=` locali): calamares-
config 30/30, welcome 4/4, updater 8/8, keyring 5/5, branding
27/27 — tutte allineate, nessuno SKIP/remoto non verificato.

| Pacchetto | ISO5 | ISO6 | Azione |
|---|---|---|---|
| tushios-calamares-config | 0.1.0-10 | **0.1.0-13** | **rebuild** (NET-04 pkgrel11 + fix run05 pkgrel12 + SNAPPER_CONFIGS pkgrel13) + repo locale aggiornato |
| tushios-welcome | 0.2.0-5 | **0.2.0-7** | **rebuild** (scheda backup/banner/`--pause`) + repo locale |
| tushios-updater | 0.1.2-1 | **0.1.3-2** | **rebuild** (UX update + depends fakeroot + HOME default) + repo locale |
| tushios-branding | 0.1.0-6 | 0.1.0-6 | invariato (diff vuoto 336bcba..HEAD), riuso repo |
| calamares | 3.4.3-1 | 3.4.3-1 | invariato, riuso repo |
| tushios-keyring | — | 0.1.0-1 scheletro | **NON rebuildare/includere** (chiave vera assente, sopra) |

Verificare comunque in pkglist ISO6 che le versioni locali siano
quelle attese (niente pacchetti stantii dal repo locale).

## Prefetch necessari (host-side, prima di mkarchiso)

Non in cache `.build-env` al 2026-12-20 (verificato), da
prefetchare con la procedura rebuild-5 (DB esistenti, niente
re-sync che sposti le versioni upstream):

- `kup 6.8.4-1` (0,56 MB compressi)
- `libgit2 1:1.9.8-1` (1,05 MB) — dipendenza di kup non in ISO5
- `llhttp 9.3.1-1` (0,03 MB) — dipendenza di libgit2 non in ISO5

Tutte le altre dipendenze di kup (KF6/Qt6, kirigami, solid, …) e di
libgit2 (libssh2, openssl, pcre2, zlib) sono già in ISO5/cache.
Incremento atteso: ~1,6 MB compressi, ~6,2 MB installati, +3 pkg
(1069 → ~1073, da confermare a build: +kup/libgit2/llhttp
+fakeroot). `fakeroot 2:1.37.2-1` (fix host-side 16) è in DB
core locale e **già in cache** `.build-env`: nessun prefetch.
Nessun altro prefetch dai delta successivi.

## Verifiche contenuto ISO6 (a build fatta, prima della VM)

- [x] pkglist: `kup 6.8.4-1`, `libgit2`, `llhttp` presenti;
      `tushios-calamares-config 0.1.0-13`, `fakeroot 2:1.37.2-1`,
      `tushios-welcome 0.2.0-7`, `tushios-updater 0.1.3-2`,
      `tushios-branding 0.1.0-6`; **`tushios-keyring` assente**;
      nessun pacchetto sparito rispetto a ISO5 senza motivo
      (diff pkglist).
- [x] Firstboot (`92aa4f7`): dispatcher
      `/etc/NetworkManager/dispatcher.d/99-tushios-firstboot`
      presente con modo **755** root:root nello squashfs
      (file_permissions in profiledef.sh; 644 = NM lo ignora);
      `tushios-flathub.timer` presente + symlink in
      `timers.target.wants`; `tushios-firstboot` 755; niente
      `Wants=network-online` residuo nelle unit firstboot/flathub.
- [x] `services-systemd.conf` in ISO (pacchetto pkgrel11+):
      contiene `cups.socket`, **non** contiene `- name: cups`.
- [x] Fix run05 in ISO (pkgrel12): `users.conf` con
      `displayAutologin: true`/`doAutologin: false`, niente
      `setAutoLogin`; `partition.conf` senza `ensureSuspendToDisk`
      e con blocco `efi:`; `keyboard.conf` con `useLocale1: true`;
      postinstall con `ufw default deny routed`.
- [x] systemd-resolved mascherato nello squashfs:
      `/etc/systemd/system/systemd-resolved.service` → `/dev/null`
      e `disable systemd-resolved.service` nel preset.
- [x] Welcome pkgrel7 nello squashfs: scheda «Proteggi i tuoi
      file» e banner Flathub nel codice installato
      (`KUP_KCM = "kcm_kup"`, controllo stamp
      `/var/lib/tushios/flathub-done`); lancio update con
      `--apply --pause`.
- [x] Updater 0.1.3: `tushios-update --version` =
      `tushios-update 0.1.3`; launcher desktop
      `Exec=/usr/bin/tushios-update --apply --pause` (**senza**
      pkexec esterno) e azione check con `--check --pause`.
- [x] Feedback KDE off: `/etc/skel/.config/PlasmaUserFeedback`
      nello squashfs con `FeedbackLevel=0`.
- [x] PRIVACY/LICENSES/TRADEMARKS/LICENSE presenti **nel repo**
      (non richiesti nello squashfs).
- [x] Autotest aggiornato (fix host-side 19): INST-12 cups FAIL,
      INST-15 attesa `0.1.3`, INST-14 grep, INST-17 orca launcher.
- [x] Fix host-side in ISO: postinstall pkgrel13 con merge
      SNAPPER_CONFIGS; `fakeroot` in pkglist; skel
      `[tushios-orca.desktop]` + `/usr/share/applications/
      tushios-orca.desktop` visibile con X-KDE-Shortcuts;
      `/etc/sddm/Xsetup-tushios` 755 + `30-tushios-keyboard.conf`
      DisplayCommand; updater 0.1.3-2 con HOME default.
- [ ] Niente regressioni (VM, non fatto in rebuild): boot live UEFI+BIOS, Plymouth, Calamares
      avvia, autotest live 0 FAIL; installazione base Btrfs +
      LUKS come da checklist ISO5 (riuso), update/rollback.

## Criteri VM ISO6 (oltre a installazione/update/LUKS ISO5)

- [ ] **kup KCM**: su installato, scheda welcome «Proteggi i
      tuoi file» apre il modulo Backup in Impostazioni di
      sistema (`kcm_kup` valido, etichetta italiana reale);
      piano su disco USB di prova, prima copia + ripristino di
      un file, comportamento a disco assente. Solo dopo: passi
      GUI in `docs/BACKUP.md`. In live: niente scheda backup.
- [ ] **Banner Flathub offline**: installato senza rete/remote
      → banner ambra nel welcome (pulsanti Wi-Fi + Ho capito),
      retry automatico a connessione attiva (dispatcher/timer)
      e banner sparito a stamp scritto; con rete e Flathub
      pronto: nessun banner, nessun falso allarme in live.
- [ ] **Update UX password annullata**: da welcome e da launcher
      menu, annullare/sbagliare password → finestra resta
      aperta con messaggio italiano ed esito leggibile
      (`--pause`); update riuscito → esito/riavvio consigliato
      leggibile prima di chiudere; niente chiusura a metà senza
      avviso (banner non chiudere/non spegnere).
- [ ] **Feedback KDE off**: nuovo utente installato (e live):
      `~/.config/PlasmaUserFeedback` con `FeedbackLevel=0`,
      Impostazioni > Feedback mostra telemetria spenta e
      riattivabile dall'utente.
- [ ] Run05 fix in VM: pagina Utenti con checkbox autologin
      visibile e OFF (attivarla → `[Autologin] User=` in
      `/etc/sddm.conf` installato; lasciarla OFF → niente User=);
      stderr Calamares senza ERROR swap old/new-style; welcome
      senza blocco requisiti se soddisfatti (atteso, non FAIL);
      `ufw status verbose` = deny/allow/disabled(routed);
      `systemctl is-enabled systemd-resolved` = masked, niente
      listen 53/5353/5355, DNS via NM funzionante.
- [ ] Fix host-side in VM ISO6: `snapper -c root list` ok senza
      workaround (INST-03/11 PASS), `tushios-update --check` senza
      shim fakeroot, INST-17 PASS dopo primo login Plasma e
      Meta+Alt+S avvia Orca, indicatore SDDM IT già al primo boot,
      INST-14 senza falso WARN XkbLayout.
- [ ] cups su installato: `systemctl is-enabled cups.socket` =
      enabled; `cups.service` **non** enabled (niente symlink in
      `multi-user.target.wants`/`printer.target.wants`, niente
      `cups.path` enabled); prima stampa attiva cupsd via socket,
      esce da idle. INST-12 PASS senza WARN cups (dopo promozione
      autotest) e INST-15 PASS con 0.1.3.

## Criteri "pronti per build ISO6"

- [ ] Test VM ISO5 chiuso (installazione, update/rollback, LUKS)
      ed esiti triagati nella sezione sotto.
- [ ] Ogni bug ISO5 classificato: fix in ISO6 (commit + riga qui)
      oppure rinviato consapevolmente con motivazione.
- [ ] NET-05 deciso dall'esito VM (applicato o scartato).
- [x] Prefetch kup/libgit2/llhttp fatto, cache completa (0 mancanti).
- [x] Repo locale con tushios-calamares-config 0.1.0-13,
      tushios-welcome 0.2.0-7, tushios-updater 0.1.3-2 buildati;
      tushios-keyring **non** nel repo/ISO.
- [x] Working tree pulito / HEAD noto al lancio di mkarchiso;
      ISO5 preservata (mv .bak) se una VM la sta ancora usando.
- [x] Promozione INST-12 cups WARN→FAIL e INST-15 0.1.2→0.1.3
      applicata dopo validazione host-side ISO5.

## Bug/esiti dal test VM ISO5 (da riempire)

Run05 chiusa come BLOCCATA da infrastruttura (reboot host ~2h,
exec TCG >150 min): pagine Calamares PASS, installazione mai
completata in VM. Finding triagati nei fix run05 sopra.

| ID | Sintomo | Evidenza | Decisione |
|---|---|---|---|
| run05-1 | Checkbox autologin assente | NOTES-iso5 §3 | Fix ISO6 pkgrel12 (displayAutologin) |
| run05-2 | ERROR swap old/new-style stderr | NOTES-iso5 §3 | Fix ISO6 pkgrel12 (via ensureSuspendToDisk) |
| run05-3 | xkb Error loading new keyboard description | NOTES-iso5 §3 | Innocuo documentato, useLocale1 pinnato |
| run05-4 | Requisiti welcome non mostrati | NOTES-iso5 §3 | Upstream atteso, documentato |
| run05-5 | ufw routed disabled vs checklist deny | serial-vmchecks-live | Checklist/docs corretti, deny routed in postinstall |
| run05-6 | systemd-resolved enabled vs docs | serial-vmchecks-live | Fix ISO6: mask+preset disable |
| run05-7 | Exec TCG non sta in finestra host 2h | NOTES-iso5, 3 tentativi | ISO test lz4 (FAST-TEST-ISO.md) + disco host-side |
| hostside-1 | SNAPPER_CONFIGS="" snapper inutilizzabile INST-03/11 | install-hostside/NOTES | Fix ISO6 pkgrel13 merge set_kv, mock 7/7 |
| hostside-2 | fakeroot assente, updater falso repo irraggiungibili | install-hostside/NOTES | Fix ISO6 packages+depends updater 0.1.3-2, già in cache |
| hostside-3 | Orca Meta+Alt+S perso primo login INST-17 | install-hostside/NOTES | Fix ISO6 launcher visibile tushios-orca.desktop, riverifica VM |
| hostside-4 | HOME unbound / UR parse │ / grep INST-14 / SDDM US primo boot | install-hostside/NOTES | Fix ISO6 minori punto 18, fixture PASS |
