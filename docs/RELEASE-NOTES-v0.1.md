# TushiOS v0.1-alpha — Note di rilascio

> ⚠️ **BOZZA NON PUBBLICABILE — aggiornata al 2026-12-20 con i fatti
> veri di build e test.** TushiOS v0.1-alpha **non è ancora uscita**:
> nessuna ISO è stata pubblicata e nessun tag è stato creato. La live
> è verificata (terza ISO: boot UEFI+BIOS, desktop completo, autotest
> 36 PASS / 0 FAIL; quarta ISO: boot UEFI completo PASS con Plymouth,
> Preferiti, Calamares, autotest 36/0/3; quinta ISO: **boot live e
> pagine Calamares PASS**, ma **esecuzione dell'installer bloccata dai
> reboot dell'host e mai completata**; sistema installato host-side
> ISO5: autotest finale **49 PASS**, rollback PASS solo con
> workaround). La sesta ISO (ISO6) in VM: **sistema PASS** (installato
> host-side autotest 46 PASS, snapper senza workaround) ma **GUI live
> crashata** (desktop mai raggiunto, coredump ksplash, segfault
> greeter su Mesa llvmpipe); la **bisezione** ha dimostrato in guest
> il fix — greeter/ksplash in rendering software, CPU greeter
> 183% → 1,5%, controllo ISO5 PASS — e la settima ISO (ISO7) lo
> contiene, buildata e verificata nel contenuto con **validazione
> GUI in VM in corso ora**: nessun boot ISO7 è dichiarato finché
> mancano evidenze registrate. Queste note restano **bozza non
> pubblicabile** finché l'installazione end-to-end da Calamares non è
> registrata con evidenze. Ogni `TODO` qui sotto è un lavoro reale
> ancora da fare, non un segnaposto da riempire a parole. Stato
> complessivo in [`STATUS.md`](STATUS.md), evidenze in
> [`TEST-REPORT.md`](TEST-REPORT.md), criteri di uscita in
> [`TEST-PLAN.md`](TEST-PLAN.md) §8.
>
> Nota sul nome file: resta `RELEASE-NOTES-v0.1.md` per non rompere i
> link esistenti; la versione della release si chiama ovunque
> **v0.1-alpha** (vedi decisione in `STATUS.md`).

**Versione:** v0.1-alpha *(in preparazione; tag non ancora creato)*
**Data di rilascio:** TODO — dopo validazione GUI in VM di ISO7 con
installazione completa da Calamares registrata e criteri di uscita di
`TEST-PLAN.md` §8
**ISO più recente buildata (ISO7, interna, non pubblicata):**
`tushios-2026.12.20-x86_64.iso` — 2.786.983.936 byte (**2,6 GiB**,
dimensione identica a ISO6), **1073 pacchetti** nel sistema live
(pkglist identica a ISO6), build da HEAD `fb00134`
**SHA256 (ISO7):**
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`
(verificato con `sha256sum -c out/SHA256SUMS`, OK per ISO5+ISO7;
evidenze in `test-evidence/build/rebuild-7/`; ISO6 preservata in
`out/tushios-2026.12.20-x86_64.iso.b15e649f.bak`, SHA256
`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`).
Lo SHA256 della ISO di rilascio va
ripubblicato insieme alla ISO: se la ISO cambia, cambia anche lui.
**ISO11 interna (2026-12-20 sera, non pubblicata):** I1-I5+S1+S2
(Smart Update, reset KDE, Assistant, Emergenza live, Gaming opt-in,
GE-Proton, recovery GUI), SHA256 `0eb3722c…04b4`, 3,53 GiB, 1184 pkg,
contenuto 45 PASS; desktop live in TCG non dimostrato (limite noto),
gate KVM/hardware aperto. Vedi STATUS.md.
**Firma GPG:** **assente.** Nessuna chiave TushiOS è stata ancora
generata (decisione/custodia umana): pacchetti locali e ISO di sviluppo
non sono firmati. TODO: generare la chiave, firmare, pubblicare il
fingerprint — oppure dichiarare esplicitamente una deroga motivata
prima di pubblicare. Senza firma non si pubblica in silenzio.

## Cos'è questa release

Prima ISO pubblica di TushiOS: distribuzione basata su Arch Linux con
desktop KDE Plasma in stile Windows 11, installer grafico Calamares,
aggiornamenti guidati con snapshot Btrfs e rollback. È una **alpha**:
serve a provare il sistema — idealmente in live o su un PC secondario —
e a raccogliere riscontri. Non è consigliata come unico sistema su un
PC con dati importanti senza backup.

Obiettivo della v0.1-alpha: dimostrare end-to-end il percorso
live → installazione → aggiornamento con rete di sicurezza, in italiano
di serie e su hardware modesto (4 GB di RAM). Al 2026-12-20 è
dimostrata la prima parte (live che si avvia in UEFI e BIOS con
desktop completo su ISO3, boot UEFI completo su ISO4, boot live e
pagine Calamares su ISO5, sistema installato host-side ISO5/ISO6 —
su ISO6 senza workaround per snapper — e bisezione del crash GUI
ISO6 con fix software dimostrato in guest); la GUI di ISO7 è in
verifica in VM ora, mentre esecuzione Calamares end-to-end, LUKS e
dual boot **non sono mai stati registrati come riusciti**.

## Changelog di sviluppo (ondate vere, 2026-12-19 → 20)

Non c'è una versione precedente pubblicata: questo è il percorso dalla
prima ISO buildata alla ISO7, per chi vuole capire cosa è cambiato tra
le build interne. Dettagli in `TEST-REPORT.md` §7 e nella storia git.

### Prima e seconda ISO — la live si avvia, il desktop no

- Prima ISO buildata end-to-end nel chroot Arch e avviata in QEMU
  UEFI+BIOS fino a sessione Plasma e finestra di benvenuto in italiano.
- Bug trovati sul campo **B-01..B-10**: desktop live rotto (B-01,
  pannello dichiarato con un plugin inesistente, poi corsa con
  `kactivitymanagerd`), tema GRUB con tofu e footer inglese (B-02),
  menu syslinux con mojibake e countdown inglese (B-03), errori fsck a
  schermo in live (B-04), lock/blank automatici in live (B-05), data
  greeter SDDM in inglese (B-06), networkd in conflitto con
  NetworkManager (B-07), commenti QA in os-release e launcher installer
  non eseguibile (B-08), timeout dei servizi Plasma su macchine lente
  (B-09), `pkexec calamares` che chiedeva la password in live (B-10,
  action id polkit sbagliato nella regola).
- Autotest in VM introdotto: 35 PASS / 0 FAIL sulla seconda ISO.

### Terza ISO (ISO3) — desktop verificato

- Fix B-01..B-10 applicati e **riverificati in VM (run
  boot-uefi-03/boot-bios-03): tutti PASS**. Desktop stile Windows 11
  finalmente visto renderizzato: pannello flottante centrato, menu
  Start in italiano, tray, orologio, sfondo, icona installer;
  Calamares si apre senza password.
- **Autotest 36 PASS / 0 FAIL / 3 WARN**, zero unità systemd fallite.
- Screenshot veri in [`screenshots/`](screenshots/) (desktop, menu
  Start, installer).

### Quarta ISO (ISO4) — contenuto verificato, boot UEFI verificato

- **Plymouth attivo**: splash di avvio con tema TushiOS in live e
  nell'installato (hook in initramfs verificato con `lsinitcpio`,
  fallback `plymouth.enable=0`). Prima: schermo nero lungo al boot.
- **LUKS sperimentale**: cifratura del disco dal partizionamento
  automatico di Calamares, generazione **luks1** (GRUB sblocca la root
  che contiene `/boot`; compromesso documentato in
  [`LUKS.md`](LUKS.md)), hook `encrypt` condizionale nel postinstall.
  Mai installato/avviato cifrato finora.
- **Updater 0.1.1** (`tushios-updater 0.1.1-1`): fix da audit su rete
  giù, lock unico, controllo spazio e precheck, dedupe notifiche.
- **Hardening**: sysctl, sshd solo-chiave, sudo `use_pty`/timeout;
  regole ufw per KDE Connect solo da LAN privata.
- **Accessibilità e italiano**: Orca + speech-dispatcher + espeak-ng,
  `qt6-translations`, greeter SDDM da tastiera, contrasto welcome
  ≥ 4,5:1.
- **KDE Connect** incluso; **font Carlito/Caladea** (compatibili con
  Calibri/Cambria) e sostituzioni font Microsoft in LibreOffice;
  Firefox con policy italiana e uBlock Origin; mimeapps ampliati.
- **Menu Start**: Preferiti Kickoff popolati, via l'avvio precoce di
  `kactivitymanagerd` che crashava in run 03.
- **Calamares**: palette navy/ciano, stylesheet QSS, slideshow a
  3 slide, versione 0.1-alpha coerente, timeout postinstall allungato
  per PC lenti.
- **Prestazioni 4 GB**: blur KWin ridotto, Baloo limitato alla Home,
  thumbnailer potati, notifier Discover mascherato (obiettivo, non
  ancora misurato a 4 GB pieni).
- Pacchetti locali aggiornati: `tushios-branding 0.1.0-5`,
  `tushios-welcome 0.2.0-3`, `tushios-calamares-config 0.1.0-9`,
  `tushios-updater 0.1.1-1`, `calamares 3.4.3-1`.
- **Boot test UEFI PASS completo** (evidenze
  `test-evidence/boot-uefi-04/`): Plymouth a schermo, desktop,
  Preferiti nel menu Start, Calamares aperto, autotest
  **36 PASS / 0 FAIL / 3 WARN**.

### Quinta ISO (ISO5) — live e pagine verificati, exec bloccata dall'host

- **Calamares**: fix audit B1–B7 (`tushios-calamares-config 0.1.0-10`:
  mount/displaymanager, unpackfs kernel, `kernel_params`, LUKS
  automatico `luks1`).
- **Updater 0.1.2** (`tushios-updater 0.1.2-1`): rollback vero
  (`--rollback`); da dimostrare su sistema installato.
- **Welcome pkgrel5** (`tushios-welcome 0.2.0-5`): Wi-Fi in live.
- **Polish**: accento `#2563EB`, avatar di default, GRUB 1920×1080
  (`tushios-branding 0.1.0-6`).
- **Orca** con scorciatoia `Meta+Alt+S` e layout tastiera italiano in
  live; **scanner** Skanpage (+ `sane-airscan`, `nss-mdns`, `kdialog`
  nuovi in ISO, 1069 pacchetti totali); mimeapps VLC e handler
  informativo per `.exe`/`.msi`.
- **Sicurezza rete**: avahi senza pubblicazione hinfo/workstation/
  domain, Bluetooth con timeout discoverable/pairable 180 s, IPv6
  privacy in NetworkManager.
- Build da HEAD `336bcba`, evidenze `test-evidence/build/rebuild-5/`.
- **Boot live UEFI PASS** (run 05) e **pagine Calamares PASS** fino al
  Riepilogo (autotest live 36 PASS / 0 FAIL / 3 WARN); **exec mai
  completata**: host riavviato ripetutamente, QEMU ucciso a ogni
  reboot, nessun errore Calamares osservato. Non un FAIL prodotto,
  non un'installazione dimostrata.
- **Installato host-side** (fuori da Calamares): boot da disco,
  autotest finale **49 PASS / 1 FAIL / 5 WARN / 3 SKIP**, snapshot e
  GRUB reali, update/rollback PASS **solo con workaround** per i bug
  `SNAPPER_CONFIGS` vuoto, `fakeroot` assente e scorciatoia Orca persa
  al primo login — corretti in ISO6.

### Sesta ISO (ISO6) — sistema PASS in VM, GUI live crashata, bisezione

- **Fix bug host-side**: `SNAPPER_CONFIGS` impostato dal postinstall,
  `fakeroot` incluso (depends dell'updater), launcher Orca visibile
  `Meta+Alt+S`, minori (HOME, parsing snapper, tastiera SDDM).
- **`tushios-calamares-config 0.1.0-13`**: `cups.socket` su installato,
  checkbox autologin visibile ma off di default, swap new-style, LUKS
  `luks1`, `ufw default deny routed`.
- **`tushios-updater 0.1.3-2`**: UX zero-terminale, launcher
  `--apply --pause` senza pkexec esterno.
- **`tushios-welcome 0.2.0-7`** + **kup** (backup file utente, con
  `libgit2`/`llhttp`): scheda «Proteggi i tuoi file», avviso Flathub.
- **Firstboot con retry** Flathub/reflector (dispatcher NetworkManager
  + timer, stamp solo a successo); **feedback KDE spento** in skel;
  `systemd-resolved` mascherato; `tushios-branding 0.1.0-6` invariato;
  scheletro `tushios-keyring` non incluso. Pacchetti 1069 → **1073**
  (+`fakeroot`, +`kup`, +`libgit2`, +`llhttp`).
- Build da HEAD `d627072`, evidenze `test-evidence/build/rebuild-6/`.
- **VM (run 06): sistema PASS, GUI live crash.** Live UEFI due boot
  (2560/3072 MiB): GRUB e Plymouth PASS, desktop/welcome/Start **mai
  raggiunti**, coredump ksplash, segfault greeter SDDM, autotest live
  **33 PASS / 3 FAIL / 3 WARN / 17 SKIP**, sicurezza live PASS
  (evidenze `test-evidence/boot-uefi-06/`; screenshot solo
  GRUB/Plymouth/diagnostica, nessuno del desktop live). Installato
  host-side: firstboot/Flathub PASS, autotest root **46 PASS / 1 FAIL
  / 7 WARN / 3 SKIP**, snapper senza workaround, snapshot/submenu
  GRUB reali, updater 0.1.3, kup presente; login GUI bloccato dallo
  stesso segfault (evidenze `test-evidence/install-hostside-06/`).
- **Bisezione** (evidenze `test-evidence/boot-uefi-06/bisect/`):
  controllo ISO5 desktop+welcome PASS (n=2); baseline ISO6 installato
  greeter+sessione PASS 5 min (CPU greeter 169%); contesa firstboot
  **non dimostrata** (unit già skipped da stamp); carico CPU guest
  non riproduce il crash; **greeter software PASS** (CPU 169–183% →
  1,5%, RSS ~340 → 146 MiB); fix combinato greeter+ksplash: desktop
  raggiunto (PASS parziale, host reboot a ~3 min). Causa: crash
  intermittente QtQuick/QRhi/OpenGL su Mesa gallium/**llvmpipe** in
  TCG, non regressione deterministica del delta ISO6.

### Settima ISO (ISO7) — fix software greeter/ksplash, contenuto verificato, GUI in verifica

- **Fix crash GUI ISO6**: greeter SDDM e ksplash in rendering
  software QtQuick (`QT_QUICK_BACKEND=software`): `GreeterEnvironment`
  in `etc/sddm.conf.d/20-tushios-theme.conf` (il drop-in systemd non
  si propaga al greeter, dimostrato in bisezione) + drop-in user
  `plasma-ksplash.service.d/20-tushios-software.conf`. Solo
  greeter/ksplash: plasmashell/kwin restano GL. Incondizionato,
  niente detection VM.
- **Skel Discover**: `Exec=` nella maschera autostart
  (`Hidden=true` invariato).
- **Nient'altro**: pacchetti locali e pkglist invariati da ISO6
  (1073 pacchetti, stesse versioni, nessun rebuild), dimensione
  identica (2.786.983.936 byte). Delta contenuto: 3 file, +29 righe.
- Build da HEAD `fb00134`, evidenze `test-evidence/build/rebuild-7/`,
  contenuto **63 PASS / 0 FAIL** (fix presente/unico, prova su
  squashfs reale, anti-regressione checklist rebuild-6);
  **validazione GUI in VM in corso ora**: nessun boot, desktop o
  screenshot ISO7 dichiarato finché non è registrato.

## Novità / cosa include

Contenuto di ISO7 (1073 pacchetti nel live, dipendenze incluse, di
cui 5 locali invariati da ISO6: `tushios-branding 0.1.0-6`,
`tushios-welcome 0.2.0-7`, `tushios-updater 0.1.3-2`,
`tushios-calamares-config 0.1.0-13`, `calamares 3.4.3-1`; in più il
fix software greeter/ksplash, vedi changelog ISO7):

- Desktop KDE Plasma 6.8.4 (Wayland) con barra centrata, menu Start
  Kickoff con Preferiti, tema Breeze, icone Papirus, font Inter;
  login SDDM con tema TushiOS; splash Plymouth con tema TushiOS.
  Resa del desktop, splash Plymouth e Preferiti verificati nei boot
  ISO4 e ISO5; su ISO6 Plymouth visto ma desktop live mai raggiunto
  (crash GUI, poi bisezione); su ISO7 contenuto verificato, resa GUI
  in verifica VM ora. Greeter e ksplash in rendering software da
  ISO7 (plasmashell/kwin GL).
- Installer Calamares 3.4.3 (pacchettizzato da noi: non è nei repo
  ufficiali Arch) con branding TushiOS: lingua/tastiera,
  partizionamento Btrfs consigliato (`@`, `@home`, `@snapshots`,
  `@var_log`), cifratura LUKS **sperimentale** (luks1), GRUB su UEFI e
  BIOS con rilevamento di Windows (`os-prober`). ⚠️ Pagine verificate
  su ISO5 fino al Riepilogo, ma **esecuzione mai completata** (ISO5:
  blocco host; ISO6: GUI live crashata prima): installazione
  completa su ISO7 in verifica VM, nessun esito registrato finora;
  dual boot reale mai testato.
- Kernel `linux-lts` 6.18.68; firmware completo (`linux-firmware`,
  microcode Intel/AMD); NetworkManager, PipeWire, Bluetooth.
- App pronte: Firefox, LibreOffice (formati `.docx`/`.xlsx`/`.pptx`
  configurati di default in skel, da verificare a runtime), VLC con
  codec (mimeapps predefiniti), GIMP, Dolphin, Kate, Okular, Gwenview,
  Spectacle, KCalc, Filelight, Monitor di sistema, KDE Connect, Orca
  (lettore schermo, `Meta+Alt+S`), Skanpage per lo scanner.
- Discover con Flatpak; remote Flathub configurato al primo avvio
  (installazione di una app da Discover non ancora provata).
- «Aggiorna TushiOS» 0.1.3: aggiornamento completo guidato
  (`pacman -Syu` + Flatpak) con snapshot pre/post, rollback vero e
  notifica periodica; mai aggiornamenti parziali o forzati. ⚠️ La
  0.1.2 è riuscita solo su installato host-side ISO5 e con
  workaround; su installato host-side ISO6 la 0.1.3 è presente con
  snapper senza workaround, ma update/rollback completi su installato
  da ISO7 restano in verifica VM.
- Finestra «Benvenuto in TushiOS» al primo avvio (installa, aggiorna,
  app, backup kup, driver NVIDIA opzionali, aiuto) — verificata in
  live fino a ISO5 (pkgrel5), in italiano; pkgrel7 (ISO6/ISO7) a
  runtime GUI ancora da registrare (su ISO6 la GUI live crashava).
- Firewall `ufw` configurato attivo di serie (+ Gufw; regole a runtime
  da registrare nei test), `zram` zstd attivo e verificato, italiano
  di serie (lingua, tastiera, fuso orario Europe/Rome).

## Requisiti

| Componente | Minimo | Consigliato |
|---|---|---|
| Processore | x86_64 (64 bit) | x86_64 recente |
| RAM | 4 GB | 8 GB |
| Disco | 20 GB | 60 GB SSD |
| Firmware | UEFI o BIOS legacy | UEFI |
| Live | Chiavetta USB ≥ 8 GB | USB 3 |

Onestà sui minimi: il «4 GB» è l'obiettivo di progetto, **non ancora
dimostrato** — le run di test sono a 3072 MB di RAM guest (limite
dell'host, emulazione TCG senza KVM), con ~1,24–1,48 GB usati a
riposo; gli 8 GB non sono eseguibili sull'host attuale. TODO:
confermare RAM 4 GB e disco 20 GB con la matrice completa e/o hardware
fisico; se l'esperienza è troppo lenta, alzare i minimi dichiarati
invece di promettere.

## Come provare e installare

*(Valido alla pubblicazione; oggi non c'è nulla da scaricare.)*

1. Scarica ISO e `.sha256` da TODO (link di pubblicazione) e verifica
   l'hash: `sha256sum -c tushios-*.iso.sha256`.
2. Scrivi la ISO su chiavetta USB (Ventoy, balenaEtcher, o Rufus in
   modalità DD). Nota: la v0.1-alpha non è firmata per Secure Boot;
   potrebbe servire disattivarlo nelle impostazioni UEFI.
3. Avvia dalla chiavetta: arrivi al desktop live senza password. Prova
   Wi-Fi, audio, video prima di installare.
4. Per installare: «Installa TushiOS» sul desktop. **Backup prima**,
   soprattutto in dual boot con Windows (vedi `docs/FAQ.md`). Se attivi
   la cifratura LUKS (sperimentale), conserva la passphrase: senza,
   i dati sono irrecuperabili.

Guida ai primi passi: [`QUICKSTART.md`](QUICKSTART.md) ·
Domande frequenti: [`FAQ.md`](FAQ.md)

## Test effettuati (fatti verificati al 2026-12-20)

Ambiente: QEMU 8.2.2 su host Ubuntu **senza KVM** (emulazione TCG),
guest 3072 MB, vga virtio, nessuna unità disco nelle run live.
Dettagli, screenshot e log in `docs/test-evidence/` e
[`TEST-REPORT.md`](TEST-REPORT.md). I tempi in TCG non sono prestazioni
reali.

| Test | Ambiente | Esito |
|---|---|---|
| Avvio live fino a desktop completo + welcome | QEMU UEFI (OVMF), 3072 MB, ISO3 | ✅ desktop Win11 centrato, Start italiano, B-01..B-10 PASS (run boot-uefi-03) |
| Avvio live fino a desktop completo + welcome | QEMU BIOS (SeaBIOS), 3072 MB, ISO3 | ✅ desktop completo, countdown syslinux italiano (run boot-bios-03) |
| Autotest automatico in VM | ISO3, iniettato via rete | ✅ **36 PASS, 0 FAIL, 3 WARN** |
| Unità systemd fallite | UEFI + BIOS | ✅ zero |
| Italiano (UI, tastiera, fuso, data greeter SDDM) | Live | ✅ verificato |
| Rete (NetworkManager, NAT) | Live | ✅ attiva |
| zram attiva (`zramctl`) | Live, guest 3072 MB | ✅ zstd 1,4 GB |
| RAM a riposo | Live, welcome aperta | ✅ ~1,24–1,48 GB usati a seconda della run |
| Niente lock/blank automatici in live | BIOS, 660 s idle | ✅ verificato (run 02) |
| Greeter SDDM tema TushiOS dopo logout | BIOS | ✅ verificato (rientro non provato) |
| Apertura Dolphin e Firefox | Live, da Konsole | ✅ si aprono, in italiano (tempi TCG non significativi) |
| Calamares senza password, prima pagina | Live, ISO3 | ✅ aperta, branding italiano; oltre non si è andati |
| Peso e contenuto ISO4 | Build 2026-12-20 | ✅ 2,6 GiB, 1059 pacchetti, Plymouth in initramfs |
| Boot test ISO4 (Plymouth, desktop, Preferiti, Calamares) | QEMU UEFI | ✅ PASS, autotest 36 PASS / 0 FAIL / 3 WARN (`test-evidence/boot-uefi-04/`) |
| Peso e contenuto ISO5 | Build da `336bcba` | ✅ 2,6 GiB, 1069 pacchetti, verifiche contenuto PASS (`test-evidence/build/rebuild-5/`) |
| Boot live ISO5 + pagine Calamares | QEMU UEFI, run 05 | ✅ PASS, autotest live 36/0/3/17, pagine fino al Riepilogo (`test-evidence/boot-uefi-05/`) |
| Esecuzione Calamares ISO5 | QEMU UEFI | ⛔ bloccata dai reboot host, mai completata (nessun errore Calamares osservato) |
| Installato host-side (fuori da Calamares) | QEMU UEFI, disco da ISO5 | ✅ boot da disco, autotest finale **49 PASS / 1 FAIL / 5 WARN / 3 SKIP**; update/rollback PASS solo con workaround |
| Peso e contenuto ISO6 | Build da `d627072` | ✅ 2,6 GiB, 1073 pacchetti, verifiche contenuto PASS (`test-evidence/build/rebuild-6/`) |
| Boot live ISO6 (GUI) | QEMU UEFI, run 06, 2560/3072 MiB | ❌ GRUB+Plymouth PASS, desktop mai raggiunto (coredump ksplash, segfault greeter llvmpipe), autotest live 33 PASS / 3 FAIL (`test-evidence/boot-uefi-06/`) |
| Installato host-side ISO6 (sistema) | QEMU UEFI, disco da ISO6 | ✅ firstboot PASS, autotest root **46 PASS / 1 FAIL / 7 WARN / 3 SKIP**, snapper senza workaround; login GUI bloccato dal segfault greeter (`test-evidence/install-hostside-06/`) |
| Bisezione crash ISO6 + controllo ISO5 | QEMU UEFI, disco installato ISO6 / live ISO5 | ✅ controllo ISO5 desktop+welcome PASS (n=2); baseline ISO6 PASS; **greeter software PASS** CPU 183% → 1,5%, RSS 340 → 146 MiB; fix combinato desktop raggiunto (`test-evidence/boot-uefi-06/bisect/`) |
| Peso e contenuto ISO7 | Build da `fb00134` | ✅ 2.786.983.936 byte (2,6 GiB), 1073 pacchetti, SHA256 sopra, contenuto **63 PASS / 0 FAIL** (`test-evidence/build/rebuild-7/`) |
| Boot/GUI/installazione ISO7 (+ LUKS, update/rollback) | QEMU | 🔄 validazione GUI in VM in corso ora, esito non ancora registrato; nessun claim di boot/desktop ISO7 |

### Non testato (elenco esplicito, non omissioni)

- 🔄 **GUI di ISO7** (boot live UEFI/BIOS, ksplash/greeter software
  senza SIGSEGV, desktop/welcome/Start, Preferiti, welcome pkgrel7,
  Orca `Meta+Alt+S`, kup a runtime): validazione VM in corso ora. Su
  ISO6 la GUI live è crashata e il desktop non è mai stato raggiunto.
- 🔄 **Esecuzione Calamares end-to-end** → riavvio da disco → login,
  in UEFI e in BIOS; partizionamento Btrfs/ext4; **LUKS**; **dual
  boot reale con Windows**: mai completata (ISO5 bloccata dall'host,
  ISO6 GUI crashata, ISO7 in verifica), nessun esito registrato.
- 🔄 Aggiornamento con snapshot pre/post e rollback (updater 0.1.3 /
  menu GRUB) su ISO7 installata **senza workaround**: in verifica;
  la 0.1.2 è riuscita solo host-side ISO5 con workaround.
- Guest **4 GB pieni** e 8 GB (matrice M1/M2), dischi 20/60 GB, VirtualBox.
- **Hardware fisico** di qualsiasi tipo, **Wi-Fi reale**, audio udibile,
  stampanti, sospensione/ibernazione.
- Discover + installazione app Flatpak da Flathub; apertura
  LibreOffice (formato .docx predefinito), VLC, GIMP, Kate.
- **GPU NVIDIA** e installazione guidata `nvidia-open-lts`;
  **Secure Boot firmato** (non supportato in v0.1-alpha).
- Regole `ufw` a runtime, remote Flathub a runtime (controlli non
  registrati nelle run).

## Problemi noti

- ❌/🔄 **Crash GUI ISO6, fix in ISO7 da riverificare in live**: su
  ISO6 desktop live mai raggiunto (coredump ksplash, segfault greeter
  sul percorso QtQuick/QRhi/OpenGL Mesa llvmpipe in TCG); bisezione e
  fix software greeter/ksplash dimostrati in guest, ISO7 li contiene
  con validazione GUI in VM in corso. Finché la live ISO7 non
  registra desktop+autotest senza regressioni, il crash non è
  dichiarato chiuso.
- 🔄 **Installazione e LUKS non ancora dimostrati**: finché la
  validazione VM di ISO7 non registra un'esecuzione Calamares
  completata con riavvio da disco (su ISO5 bloccata dai reboot host,
  su ISO6 dalla GUI crashata), la v0.1-alpha non esce. LUKS è dichiarato **sperimentale** (luks1,
  KDF PBKDF2: compromesso documentato in `LUKS.md`); passphrase
  dimenticata = dati persi, nessuna recovery key, ibernazione non
  supportata.
- Residui minori visti in run 03 e affrontati in ISO4 (boot ISO4 e
  live ISO5 PASS; da riverificare su ISO7):
  Preferiti del menu Start vuoti, popup Start spostato a sinistra,
  icona Dolphin generica, crash al primo avvio di `kactivitymanagerd`
  (poi riavviato da systemd).
- Plasma 6 è **Wayland-only**: non esiste sessione X11 di riserva; le
  app X11 girano via XWayland.
- Driver NVIDIA non inclusi nella ISO: installazione guidata dalla
  finestra di benvenuto (`nvidia-open-lts`, mai testata su hardware);
  schede pre-GTX 900 non supportate dal driver open.
- Secure Boot non supportato in v0.1-alpha: potrebbe servire
  disattivarlo (guida in [`SECURE-BOOT.md`](SECURE-BOOT.md)).
- Pacchetti locali e ISO **non firmati** (nessuna chiave GPG ancora):
  il repo `[tushios]` è `TrustAll` solo in build e disattivato nella
  live; da risolvere o derogare esplicitamente prima della pubblicazione.

## Cosa non c'è (rimandato)

- Supporto Secure Boot firmato (shim/firma UEFI).
- Recovery key per LUKS e ibernazione su disco cifrato.
- Ottimizzazioni gaming dedicate; anti-cheat che rifiuta Linux resta
  fuori obiettivo.
- Desktop alternativi, supporto aziendale.
- TODO: aggiornare con le decisioni prese durante i test di
  installazione e su hardware.

## Aggiornamento da versioni precedenti

Non applicabile: v0.1-alpha è la prima release.

## TODO residui prima di pubblicare (checklist di uscita)

- [x] Boot test ISO4 UEFI registrato (Plymouth, Preferiti Start,
      Calamares, autotest 36/0/3) con evidenze in
      `docs/test-evidence/boot-uefi-04/`
- [x] Boot live ISO5 UEFI e pagine Calamares registrati (run 05,
      autotest live 36/0/3) con evidenze in
      `docs/test-evidence/boot-uefi-05/`; exec bloccata dall'host
- [x] Installato host-side ISO5: autotest finale 49 PASS, rollback
      PASS con workaround dichiarati (bug corretti in ISO6)
- [x] ISO6 in VM registrata: sistema PASS (installato host-side
      autotest root 46 PASS, snapper senza workaround), GUI live
      crash (autotest live 33/3), bisezione con controllo ISO5 PASS e
      fix software greeter/ksplash dimostrato in guest
      (`docs/test-evidence/boot-uefi-06/`)
- [x] ISO7 buildata da `fb00134` col fix software, contenuto
      63 PASS / 0 FAIL (`docs/test-evidence/build/rebuild-7/`)
- [ ] Boot/GUI test ISO7 UEFI+BIOS registrato (desktop raggiunto,
      autotest live senza regressioni) con evidenze e screenshot
      ISO7 dichiarati in `docs/test-evidence/`
- [ ] **Esecuzione Calamares end-to-end** su ISO7 UEFI/Btrfs e BIOS,
      riavvio da disco, controlli post-installazione (residui live,
      lock, GRUB, snapper) — **finché manca, queste note restano bozza
      non pubblicabile**
- [ ] Installazione con LUKS su ISO7 e avvio cifrato riusciti, o LUKS
      tolto/dichiarato non supportato nelle note; dual boot reale
- [ ] Aggiornamento con snapshot pre/post e rollback (updater 0.1.3 /
      GRUB) su ISO7 **senza workaround**, almeno una volta
- [ ] Matrice 4 GB pieni (8 GB: altro host o deroga scritta in TEST-REPORT §8)
- [ ] Nessun bug bloccante aperto; bug noti aggiornati qui sopra
- [ ] Chiave GPG generata, pacchetti/ISO firmati, fingerprint pubblicato
      (o deroga esplicita e motivata)
- [ ] SHA256 della ISO di rilascio pubblicato; link di download inserito
- [x] Screenshot veri: ISO3 in `docs/screenshots/`, ISO4 (desktop,
      Start con Preferiti, Calamares, Plymouth) in
      `docs/test-evidence/boot-uefi-04/` e nel README (dichiarati
      ISO4), live ISO5 in `docs/test-evidence/boot-uefi-05/`, ISO6
      solo GRUB/Plymouth/diagnostica/bisezione in
      `docs/test-evidence/boot-uefi-06/` (nessun desktop live ISO6);
      nessuno screenshot ISO7 ancora
- [ ] Tag `v0.1-alpha` e data di rilascio in testa a questo file

## Licenza e crediti

GPL-3.0-or-later (vedi `LICENSE`); i pacchetti inclusi restano sotto le
rispettive licenze upstream. Basata su Arch Linux e archiso, desktop KDE
Plasma, installer Calamares. Windows è un marchio dei rispettivi
proprietari; TushiOS non è affiliata a Microsoft e non contiene risorse
Microsoft.
