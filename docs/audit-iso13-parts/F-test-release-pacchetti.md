# Audit ISO13 — Area F: test/release + pacchetti/duplicazioni generali

> **Solo audit, nessun commit/build/test eseguito per questo report.**
> Lettura statica di `docs/TEST-PLAN.md`, `TEST-REPORT.md`,
> `RELEASE-GATES.md`, `RELEASE-PROCESS.md`, `STATUS.md`, `README.md`,
> `ROADMAP-CHECKLIST.md`, `PACKAGES.md`, `RELEASE-NOTES-v0.1.md`,
> `scripts/` (build/test-vm/release/autotest e sottosuite),
> `iso/packages.x86_64`, `packages/tushios-*/PKGBUILD` e inventario
> `docs/` + `docs/test-evidence/`, al 2026-12-20 sera.

## 0. Verdetto in una pagina

1. **Non esiste ancora un artefatto ISO13 da validare, né evidenza
   ISO12/13/14.** In `out/` c'è una sola ISO, con SHA256
   `0eb3722c…04b4`: è **ISO11** (3.795.337.216 byte = 3,53 GiB,
   1184 pacchetti, contenuto 45 PASS/0 FAIL, desktop live TCG non
   raggiunto). ISO12 è per ora un *fix in sorgente* (greeter SDDM
   Wayland dopo la foto ASUS X541U, `TEST-REPORT.md` in coda);
   ISO13/ISO13 non compaiono in nessun documento letto. Quindi questo
   audit è una **baseline pre-ISO13**: tutto ciò che segue va
   riverificato sull'ISO13 vera, con il suo SHA256, e nessun PASS
   ISO≤11 va ereditato come PASS ISO13.
2. **La cultura dell'evidenza è il punto forte del progetto** e va
   protetta: `STATUS.md`/`TEST-REPORT.md` distinguono già
   buildato/bootato/misurato/mai-testato, dichiarano host-side ≠
   Calamares e TCG ≠ prestazioni. Il problema non è l'onestà, è che
   **la procedura non è più eseguibile così com'è**: piano fermo a
   prima di Plymouth/Wine/gaming/emergency, matrice M1–M6 mai
   completata e in parte non eseguibile sull'host, report che è
   diventato un diario append-only di 1009 righe con le tabelle
   §3–§8 ferme alla run 03/ISO4, gate con versioni pacchetto vecchie.
3. **Release: processo ben disegnato, non ancora esercitabile
   end-to-end.** `release.sh` genera checksum/firme/note e blocca i
   casi giusti, `RELEASE-GATES.md` separa bene alpha locale →
   pubblica → beta; ma mancano chiave GPG vera, hosting, repo
   `[tushios]` attivo/firmato e `tushios-keyring` in ISO (scheletro
   pronto, chiave vuota, volutamente fuori da `packages.x86_64`).
   Il template note di `release.sh` **non** contiene ancora tutti i
   campi richiesti per un report release (vedi §2.3).
4. **Pacchetti: 180 voci esplicite, nessuna duplicata letterale, ma
   ISO fuori target e lista cresciuta per accumulo.** ISO11 a
   3,53 GiB supera il target 2,5–3,5 GB di `TEST-PLAN` T-PERF-06;
   il salto ISO10→ISO11 è +81 pacchetti (umu/lib32) e ISO9→ISO10
   +29 (Wine ~200 MiB stimati). `PACKAGES.md` stima ancora
   2,9–3,3 GB: è obsoleto. Ci sono candidati veri a
   rimozione/spostamento a opt-in o a solo-live (§4), ma vanno
   misurati sul pkglist reale prima di tagliare: oggi non esiste
   un report pesi per pacchetto generato dalla build.
5. **Duplicazioni funzionali reali tra `tushios-*`**, non di file ma
   di superfici: rollback esiste in tre posti (updater, recovery,
   emergency), reset KDE in due (recovery, emergency), gaming in
   due (tushios-gaming, windows-apps/umu), e cinque GUI PyQt6
   riscrivono lo stesso pattern (finestra, helper polkit, errori
   umani) senza una libreria comune. Welcome fa da hub che lancia
   le altre: è una scelta difendibile, ma allora le app standalone
   vanno giustificate una a una (§4.4).
6. **Documentazione: 55 file in `docs/`, di cui 11 `*AUDIT*.md`, più
   77 MB / 638 file di evidenze.** Molti documenti sono fotografie
   storiche corrette alla data ma senza marcatore "superato da",
   e le sintesi (README/STATUS/ROADMAP/RELEASE-NOTES) sono
   **disallineate tra loro di 3–7 ISO** (§5). Chi legge oggi non
   sa quale documento credere senza leggere tutti e quattro.

Priorità sintetica: **P0** = matrice di validazione ISO13 eseguibile
con esiti PASS/FAIL/NOT TESTED per-caso + fix autotest obsoleto +
report release completo generato da script; **P1** = dimagrimento
misurato e de-duplicazione superfici; **P2** = igiene documentale
con archiviazione, non cancellazione.

---

## 1. Stato delle evidenze (onesto, per area)

Legenda richiesta: **PASS** = eseguito con evidenza registrata;
**FAIL** = eseguito e fallito; **NOT TESTED** = mai eseguito o
evidenza assente/insufficiente. "Contenuto verificato" (squashfs/
pkglist) non è un PASS runtime e va tenuto separato.

| Area | Stato | Evidenza / nota |
|---|---|---|
| Build ISO riproducibile in chroot | PASS (fino a ISO11) | 11 build registrate, SHA/dimensione/pkg in STATUS/TEST-REPORT |
| Contenuto ISO (pkglist, file in squashfs) | PASS (ISO7 63/0, ISO9 57/0, ISO10 42/0, ISO11 45/0) | `test-evidence/build/rebuild-*`; conteggi non confrontabili tra loro (suite diverse) |
| Boot live UEFI → desktop | PASS ISO3/ISO4/ISO5; **FAIL ISO6/ISO9/ISO11 in TCG** (crash-loop kwin llvmpipe / schermo nero) | run 03/04/05 vs 06/09/09c/11; limite emulatore dichiarato, non dimostrato su KVM/virgl |
| Boot live BIOS → desktop | PASS ISO3; NOT TESTED per ISO≥8 in forma completa | boot-bios-03; boot-bios-08/09 parziali |
| Greeter SDDM su hardware ibrido Intel+NVIDIA | **FAIL ISO10** (Xorg dumped core, foto X541U); fix Wayland ISO12 **NOT TESTED** | unico dato hardware reale; invalida "hardware mai testato" scritto altrove |
| Calamares: pagine fino a Riepilogo | PASS ISO5 | run 05 |
| Calamares: esecuzione end-to-end → riavvio da disco | **NOT TESTED** (mai completata: reboot host ISO5, GUI morta ISO6+, TCG) | è il buco principale, dichiarato ovunque |
| Sistema installato (costruito host-side) | PASS con caveat | autotest 49/1/5/3 (ISO5), 46/1/7/3 (ISO6), leva `glfinish,triple` 2/2 (ISO8/9); **non** prova Calamares |
| Update + snapshot + rollback | PASS host-side, prima con workaround poi senza (snapper ISO6); NOT TESTED su installato da Calamares e via repo `[tushios]` | mock/host-side ≠ canale di aggiornamento reale |
| LUKS install + boot cifrato | NOT TESTED | configurato da ISO4, mai eseguito |
| Dual-boot Windows (anche simulato) | NOT TESTED | solo audit/guida |
| Audio udibile, Wi-Fi reale, stampanti, sospensione, Bluetooth reale | NOT TESTED | VM senza device audio; hardware mai oltre la foto greeter |
| Discover/Flathub: installazione app reale | NOT TESTED | remote configurato, install mai registrata |
| App principali aperte (LibreOffice .docx default, VLC, GIMP, Kate) | NOT TESTED (Firefox/Dolphin aperti in run 02) | autotest APP-* verifica presenza, non apertura |
| Wine: installer Windows veri (.exe/.msi) | NOT TESTED | `wine cmd` in chroot ISO10; kit e2e pendente |
| Gaming/emergency/recovery/windows-apps GUI e2e | NOT TESTED in VM/hardware | suite unit host verdi (welcome 49/49 in airootfs ISO11 ecc.) |
| Prestazioni 4 GB (boot, RAM, carico) | NOT TESTED in condizioni valide | run a 3072 MB in TCG; RAM a riposo ~1,2–1,5 GB è un segnale, non il test |
| Matrice M1–M6 completa | NOT TESTED | M2/M4 (8 GB) non eseguibili sull'host; M6 VirtualBox mai |
| Firma GPG ISO/pacchetti, repo HTTPS, keyring in ISO | NOT TESTED con chiave vera | meccanismo provato in `/tmp` con chiave usa-e-getta (20/20), gate G0.5 parziale |
| ISO12/13/14 (build, boot, contenuto) | **NOT TESTED / non buildate** per quanto risulta dai documenti | vedi §0.1 |

Conclusione: i criteri di uscita `TEST-PLAN.md` §8 e i gate
`RELEASE-GATES.md` G0/G1 sono **tutti aperti** salvo G0.4
(fix versione `release.sh`). Nessuna deroga è registrata. Questo
stato è coerente con "alpha locale, niente pubblicazione" — il
rischio è solo che i documenti di sintesi lo dicano con numeri
vecchi (§5).

## 2. Test e release: gap

### 2.1 `TEST-PLAN.md` — buono scheletro, fermo a ISO≤4

- Intestazione obsoleta: "nessun test è stato ancora eseguito" e
  "niente Plymouth" (Plymouth è in ISO da ISO4 ed è in
  `packages.x86_64`). Un piano che si contraddice in riga 3–11
  perde autorità su tutto il resto.
- Copre bene T-LIVE/T-INS/T-UPD/T-PERF (32 casi con ID stabili),
  ma **non copre nulla di ciò che è entrato dopo**: Wine/
  windows-apps, gaming opt-in, emergency da live, recovery GUI,
  smart update, greeter Wayland/fallback X11, reset KDE,
  Assistant welcome, kup/backup, Orca, KDE Connect, scanner.
  Ogni feature ISO10/11/12 è entrata senza un caso di test nel piano.
- Matrice M1–M6 non eseguibile sull'host reale (8 GB impossibili,
  4 GB solo a host scarico, VirtualBox assente): il piano non
  distingue "matrice ideale" da "matrice minima per promuovere
  una ISO interna" vs "matrice per alpha pubblica". Risultato:
  ogni ISO viene promossa di fatto con criteri improvvisati
  (contenuto + un boot TCG) che non stanno scritti da nessuna parte.
- Esiti ammessi nel template §9: `ok/fail/bloccato/non eseguibile`,
  diversi da quelli di `TEST-REPORT.md` §1
  (`PASS/FAIL/WARN/SKIP/BLOCCATO/NON ESEGUIBILE`) e da quelli
  dell'autotest (`PASS/FAIL/WARN/SKIP`). Tre vocabolari per la
  stessa cosa; manca **NOT TESTED** esplicito, che è l'esito più
  frequente e oggi si esprime lasciando bianco — indistinguibile
  da "dimenticato".
- Criteri §8: ISO ≤3,5 GB già violato da ISO11 senza deroga
  scritta; quickstart citato come `docs/quickstart.md` (il file è
  `QUICKSTART.md`); nessun criterio su hardware reale (sta solo
  in RELEASE-GATES G1.5) né su regressione autotest.

### 2.2 `TEST-REPORT.md` — diario prezioso, strumento rotto

- 1009 righe append-only: §3 (tabella run) ferma a ISO4, §4–§6
  (tabelle esiti) ferme a run 03 con molte celle vuote, §7 bug
  B-01..B-10 tutti PASS ma presentati come "bug aperti", §8
  criteri mai spuntati né derogati. Le run ISO5–ISO11 e la foto
  X541U stanno solo nelle note libere §9/in coda. Per sapere
  "ISO11: cosa è PASS/FAIL/NOT TESTED?" bisogna leggere ~450
  righe di prosa e ricostruirlo a mano (è la tabella §1 qui sopra).
- Intestazione ferma a ISO4 ("boot test in corso") mentre il file
  contiene run fino a ISO11+foto hardware.
- Convenzione evidenze (`test-evidence/README.md`) ottima sulla
  carta — cartella per run, `command.txt`, `iso.txt`, `summary.md`,
  "una cartella senza riga nel report è lavoro perso" — ma le
  cartelle reali si chiamano `boot-uefi-09c`, `install-hostside-08`,
  `calamares-09`, non `<data>_<matrice>_<modo>_<firmware>`, e
  diverse non hanno riga in §3. La regola esiste, l'adesione no,
  e nessuno script la verifica.
- 77 MB / 638 file di evidenze nel repo: screenshot sequenziali
  (boot-bios-08 ne ha ~20) contro la regola "solo significativi".
  Peso git destinato a crescere a ogni ISO; le evidenze binarie
  andrebbero potate o spostate fuori dalla storia principale
  prima della pubblicazione GitHub.

### 2.3 Release: `RELEASE-PROCESS.md` + `RELEASE-GATES.md` + `release.sh`

Punti forti da non perdere: separazione processo/gate, divieto
TrustAll su distribuito, sequenza firma→repo→ISO→prova update,
"mai sostituire un file pubblicato", gate con evidenza e deroghe
scritte, hosting ragionato (ISO >2 GiB ⇒ niente GitHub Releases
per il file ISO).

Gap rispetto al report release richiesto (versione/commit/SHA/
dimensione/pacchetti/test/problemi noti/hardware):

| Campo richiesto | Oggi |
|---|---|
| Versione | ✅ template `release.sh` + RELEASE-NOTES |
| Commit git | ⚠️ template sì (`GIT_HEAD`), RELEASE-NOTES attuale cita HEAD di ISO7 e ISO11 in due blocchi diversi |
| SHA256 | ✅ generato e auto-verificato |
| Dimensione | ⚠️ solo `du -h` (arrotondata); mancano byte esatti e GiB |
| Pacchetti | ❌ nessuna lista/versioni `tushios-*` né conteggio totale né pkglist allegata nel template; RELEASE-NOTES li sparge in prosa storica |
| Test | ⚠️ checklist generica 8 caselle, senza PASS/FAIL/NOT TESTED per caso, senza matrice/hardware/accel, senza link evidenze per riga |
| Problemi noti | ⚠️ sezione presente ma "(da completare)"; nessun collegamento ai bug aperti/gate |
| Hardware provato | ❌ nessuna sezione: VM (firmware/RAM/accel) e PC reali (modello/GPU) non hanno un posto nel template |

Altri gap:

- `RELEASE-GATES.md` §1/§5 cita versioni vecchie (repo indietro:
  updater 0.1.3, welcome pkgrel 7, calamares-config pkgrel 11).
  Oggi `repo/` è allineato ai PKGBUILD (branding 0.1.0-7,
  calamares-config 0.1.0-14, emergency/gaming 0.1.0-1,
  recovery/updater 0.2.0-1, welcome 0.3.0-3, windows-apps 0.3.0-1;
  manca solo `tushios-keyring`, voluto). Il gate G0.3 va
  riformulato come controllo automatico PKGBUILD↔repo↔pkglist ISO,
  non come elenco di versioni scritto a mano che invecchia in un giorno.
- `RELEASE-PROCESS.md` §2 dice ancora "pacchetto tushios-keyring
  da fare: oggi non esiste": esiste lo scheletro (RELEASE-GATES B3
  lo sa). I due documenti si contraddicono.
- Nome artefatto: ISO datata `tushios-2026.12.20-x86_64.iso` per
  ISO5…ISO11 indistinguibili dal nome (stesso nome, SHA diversi,
  `.bak` a mano in `out/`). Per ISO13 serve nome con versione o
  almeno build-id interno (`iso_version` da `profiledef.sh` è solo
  la data): due ISO diverse con lo stesso nome sono un incidente
  di release già successo in piccolo.
- Nessuno script verifica i gate: `release.sh` blocca firma/repo/
  tag duplicato, ma non sa nulla di test, dimensione target,
  TrustAll nella ISO, versioni pacchetti, working tree sporco
  (solo avviso). La checklist §5 è interamente manuale.
- `scripts/README.md` non documenta `build-test-iso-fast.sh`,
  `github-snapshot.sh`, `autotest/install/`, `autotest/update-rollback/`,
  `tests/`, `windows-apps/`: metà degli script è scopribile solo
  leggendo le cartelle.

### 2.4 Script: copertura e inefficienze

| Script | Copertura | Inefficienze / rischi |
|---|---|---|
| `build.sh` (339) + `lib/common.sh` (415) | pre-flight repo locale, chroot/host, SHA a fine build | nessuna verifica contenuto post-build integrata (le suite "45 PASS" vivono fuori, in evidenze); nessun manifest (pkglist+versioni+pesi) emesso; `--clean` manuale, workdir chroot condivisa ⇒ build parallele impossibili (documentato solo in build-test-iso-fast); nice/ionice opt-in |
| `repo.sh` (461) | build pacchetti, ordine calamares-first, firma fail-closed provata in /tmp | rebuild di tutto a ogni giro (nessun controllo "PKGBUILD invariato ⇒ salta"); `MAKEFLAGS=-j2` fisso; nessun confronto automatico versioni repo↔PKGBUILD in output |
| `test-vm.sh` (200) | UEFI/BIOS, RAM/disco matrice, KVM auto | **solo avvia QEMU**: niente seriale su file, screenshot, autotest, timeout, raccolta evidenze, esito. Le run vere usano harness ad hoc (`boot-test.sh` citato in QEMU-HOST/autotest README, non in `scripts/`). Disco/OVMF_VARS riusati in `.vm/` ⇒ run non pulite di default; `-cpu max` in TCG e smp da `nproc` rendono le run non confrontabili; niente audio device (T-LIVE-03 strutturalmente NON ESEGUIBILE), niente rete off, niente dual-boot |
| `autotest/tushios-autotest.sh` (1563) | ~55 controlli BOOT/SYS/SVC/USER/SKEL/APP/PERF/LIVE/INST, sola lettura, parser host con exit 0/1/2 | **INST-15 hardcoda `tushios-update 0.1.3`: con updater 0.2.0 è un FAIL falso garantito**; APP-* = presenza, non apertura; nessun controllo per welcome schede nuove, windows-apps, gaming, emergency, recovery, greeter Wayland, Plymouth, kup, Orca, KDE Connect; WARN ammessi senza tetto (exit 0 con WARN illimitati salvo `--strict` mai imposto); iniezione in ISO di test manuale (metodo A non automatizzato da build.sh) |
| `autotest/install/` (7 file) | make-disk/run-install/run-disk/monitor HMP, guard anti-QEMU concorrente | guida Calamares via screenshot/tasti: fragile e lenta in TCG (1–2 h), è il motivo per cui T-INS-01 non è mai chiuso; config test ridotta ≠ config release (dichiarato, ma l'evidenza va etichettata) |
| `autotest/update-rollback/` | mock + test reale host-side | non collegato a una run ISO identificata da SHA nel report |
| `tests/test-tushios-kwin-renderer.sh`, `windows-apps/vm-test-*.sh`, unit `packages/*/tests/` (212 `def test`) | buona copertura unit delle GUI | **nessun runner unico e nessuna CI** (`.github/workflows` assente): le suite girano quando un agente se ne ricorda; risultati citati in prosa ("49/49") senza log allegato standard |
| `release.sh` (460) | vedi §2.3 | template incompleto; niente gate test/dimensione; note mai sovrascritte senza `--force` ⇒ rischio note vecchie con SHA nuovo |
| `build-test-iso-fast.sh` (113) | variante lz4/zstd3 per TCG, nome non confondibile | duplica una build intera per un test; l'evidenza su ISO fast non vale per la ISO zstd-15 (va detto nel report ogni volta) |

Inefficienza trasversale: **il ciclo build→boot TCG→screenshot è
il collo di bottiglia** (boot 5–20 min, install 1–2 h, host senza
KVM con ~8 GiB). Finché la validazione richiede il desktop live
in TCG — che da ISO6 è strutturalmente inaffidabile — ogni ISO
costerà ore e produrrà FAIL ambigui (prodotto o emulatore?).
Servono livelli di validazione più economici sotto il boot GUI
(§6, P0-2/P0-3) e un ambiente KVM/hardware per il livello GUI.

## 3. Pacchetti ISO: peso, ridondanze, inutili

### 3.1 Fatti

- 180 voci attive in `iso/packages.x86_64`, **nessun duplicato
  letterale**; commenti di motivazione eccellenti e rari da vedere
  (ogni aggiunta recente ha perché, versione verificata, peso).
  Il file è il contratto della ISO e funziona.
- Crescita: ISO4 1059 pkg/2,6 GiB → ISO9 1074 → ISO10 1103
  (Wine) → ISO11 **1184 pkg/3,53 GiB** (umu/lib32 +81).
  Target 2,5–3,5 GB superato; `PACKAGES.md` (stima 2,9–3,3 GB,
  totale installato ~6,9 GB) è precedente a Wine/umu/gaming/
  emergency/recovery e non è più una base per decidere.
- `tushios-keyring` assente dalla lista (voluto, chiave vuota);
  `bootstrap_packages.x86_64` inutilizzato (buildmode solo iso):
  tenerlo è gratis ma va marcato come tale o rimosso.
- Rimozione post-install (`packages.conf` Calamares): rimossi
  calamares + config; try_remove archiso, mkinitcpio-archiso,
  arch-install-scripts, syslinux, squashfs-tools. **Restano
  installati** diversi strumenti da live/installer (sotto).

### 3.2 Candidati a revisione (misurare prima, tagliare dopo)

Ordinati per rapporto peso/utilità atteso; nessuno va rimosso
senza il report pesi P1-1 e un caso di test che lo giustifichi o
lo condanni. Accessibilità (Orca ~24 MB compressi) e italiano
(qt6-translations, hunspell-it, Carlito/Caladea) sono requisiti
di prodotto dichiarati: **non** sono "inutili" anche se pesano.

| Candidato | Osservazione |
|---|---|
| `umu-launcher` (+stack lib32, +81 pkg) | il singolo delta più grande; GE-Proton scaricato a parte (~600 MB). Valutare opt-in al primo uso gaming invece che preinstallato: è già il modello di tushios-gaming per Steam/Heroic/Lutris |
| `wine`+mono+gecko+winetricks+vkd3d (~200 MiB ISO stimati) | promessa di prodotto ISO10, ma e2e NOT TESTED: o si valida o si sposta a installazione guidata al primo .exe; tenerlo senza test è peso senza prova |
| `linux-firmware` (meta completo) + `sof-firmware` | necessario in live per partire ovunque; valutare split firmware per vendor o rimozione post-install dei blob non usati (rischio: cambio hardware) |
| `gimp`, `libreoffice-fresh`, `vlc-plugins-all`, `gst-plugins-bad/ugly`, `ffmpeg` | il blocco app/codec è ~1,9 GB installati da stima PACKAGES; VLC+GStreamer+ffmpeg triplicano i codec (servono a stack diversi, ma `vlc-plugins-all` "tutti" è la scelta massima, non minima) |
| `papirus-icon-theme` + breeze + kvantum | PACKAGES stesso indica Papirus→solo Breeze ≈ −150 MB ISO come leva |
| `noto-fonts` + emoji + liberation + dejavu + inter + jetbrains-mono + carlito/caladea | 8 famiglie; dejavu/liberation in parte ridondanti come fallback; jetbrains-mono è gusto, non requisito neofita |
| `memtest86+` **e** `memtest86+-efi` | diagnostica doppia BIOS/UEFI: tenere, ma è peso da live, non da installato |
| `xfsprogs`, `exfatprogs`, `ntfs-3g`, `dosfstools` | utili in live/emergency per dischi altrui; su installato Btrfs/ext4 sono quasi solo ntfs-3g (dual-boot) a servire |
| `modemmanager`, `gvfs-mtp`, `switcheroo-control`, `power-profiles-daemon`, `fwupd`, `smartmontools`, `btrfs-assistant` | ognuno difendibile, insieme sono "tutto ciò che potrebbe servire": serve una regola (preinstallato solo se la welcome lo espone o l'hardware target lo richiede) |
| `plasma-browser-integration`, `kdeplasma-addons`, `drkonqi`, `kwalletmanager`, `aurorae`, `filelight`, `kmenuedit`, `kinfocenter`, `plasma-disks`, `plasma-systemmonitor` | sottoinsieme Plasma cresciuto: verificare quali sono raggiunti da un utente ex-Windows e quali sono solo "Plasma completo" |
| `kdialog` | il commento stesso dice: giustificazione originale caduta con handler PyQt6, "rimozione decisione separata" — decidere |
| `gufw` + `ufw`, `print-manager` + `system-config-printer`, `skanpage`+`sane-airscan`+`nss-mdns` | coppie GUI+backend corrette, ma stampa/scansione sono NOT TESTED: peso senza evidenza |
| `openssh`, `rsync`, `arch-install-scripts` (try_remove), `squashfs-tools` (try_remove) | strumenti live/diagnosi che restano o possono restare su installato; openssh con hardening è una scelta, va dichiarata in privacy/sicurezza |
| `xorg-server`+`xorg-xauth` espliciti | già dipendenze sddm, costo zero oggi; restano come fallback greeter X11 — coerente finché il fallback esiste |
| Espliciti già-dipendenze (`plasma-workspace`, `kwin`, `layer-shell-qt`, `python-pyqt6`, `fakeroot`, `inotify-tools`) | non sono ridondanza dannosa: sono contratto anti-rimozione-silenziosa. Tenerli, ma marcarli in un blocco "espliciti perché dipendenza diretta" per non farli sembrare peso aggiuntivo nelle stime |

### 3.3 Solo-live che resta installato (duplicazione di ruolo)

`tushios-emergency` serve dalla **live USB** per riparare un
installato che non parte; installato sul sistema riparato è
superficie in più (helper polkit, arch-chroot) senza caso d'uso
dichiarato. Stesso ragionamento, più debole, per memtest,
syslinux (già try_remove), strumenti filesystem esotici.
Proposta: lista `try_remove` post-install estesa e motivata
(emergency in testa), verificata da autotest INST-* (assenza
attesa, come già APP-06 per Calamares). Attenzione: emergency
dipende da `arch-install-scripts`/`grub`, quindi la rimozione va
provata in installazione vera, non solo dichiarata.

### 3.4 Duplicazioni tra `tushios-*`

| Sovrapposizione | Stato | Giudizio |
|---|---|---|
| Rollback: `tushios-updater --rollback` (motore), `tushios-recovery` (GUI che lo chiama, depends updater), `tushios-emergency` (helper proprio 666 righe + core 561, rollback/GRUB su target da live) | recovery riusa bene; emergency reimplementa per necessità (target spento, chroot) | accettabile se emergency condivide la logica snapshot con updater invece di duplicarla; oggi sono due implementazioni da mantenere allineate a mano |
| Reset KDE: `tushios_kde_reset.py` in recovery (459 righe) e funzione equivalente in emergency | due copie concettuali | estrarre in libreria comune o far chiamare recovery da emergency quando il target è montato |
| Gaming: `tushios-gaming` (Steam/Heroic/Lutris/GameMode opt-in) vs `tushios-windows-apps` (Wine/umu/GE-Proton, ricette giochi) | due finestre "giochi", due rilevamenti GPU, due helper polkit | confine da scrivere in una frase per l'utente ("giochi Steam" vs "programmi/giochi Windows") o unire la scheda welcome; il rilevamento hardware esiste anche in welcome (Assistant) ⇒ tre copie |
| Welcome hub (2042 righe) lancia update/windows/recovery/gaming e contiene Assistant/hardware/Wi-Fi/backup | hub + app standalone con .desktop propri | scelta difendibile (scopribilità), ma ogni superficie doppia raddoppia test GUI e testi; decidere: welcome = unico ingresso, standalone solo per handler/emergency; oppure standalone pieni e welcome sottile |
| Cinque GUI PyQt6 (welcome, windows 2373, gaming 1052, recovery 793, emergency 667) + updater bash 1828 | stesso pattern finestra/errori umani/helper polkit riscritto 5 volte, nessuna `tushios-common` | la duplicazione più costosa nel tempo: fix UX/a11y/i18n da replicare; estrarre modulo comune (tema, dialoghi errore, lancio helper, rilevamento) è P1, non cosmetica |
| Branding vs airootfs | copie canoniche os-release/lsb in branding, config in airootfs, skel in airootfs | rischio drift noto e gestito a commenti; un controllo automatico di coerenza (come già per polkit action-id in calamares PKGBUILD) chiuderebbe la classe |
| Postinstall Calamares vs firstboot airootfs vs welcome primo avvio | tre momenti "primo avvio" con responsabilità divise | documentato ma fragile: tabella unica "chi fa cosa quando" + autotest INST che la verifica |

Peso dei pacchetti locali in repo: trascurabile (branding 14 MB
per wallpaper 4K duplicato in due path — `backgrounds/` e
`wallpapers/TushiOS/contents/images/` — gli altri 22–42 KB).
Il problema non è il loro peso, è il numero di superfici da
testare: 8 pacchetti utente + calamares + config + keyring.

## 4. Documentazione: doppioni, obsoleta, coerenza

### 4.1 Inventario

55 `.md` in `docs/` (~700 KB) + README + scripts/README +
evidenze 77 MB. Famiglie:

- **Sintesi/stato** (devono essere poche e allineate): README,
  STATUS, ROADMAP-CHECKLIST, RELEASE-NOTES, TEST-REPORT.
- **Processo**: TEST-PLAN, INSTALL-TEST-PLAN, ISO5-VM-CHECKLIST,
  RELEASE-PROCESS, RELEASE-GATES, QEMU-HOST, FAST-TEST-ISO,
  BUILD-ENV, GITHUB-PUBLISH-PLAN.
- **Audit datati** (fotografie): AUDIT-A1..A4, BOOT-CHAIN,
  CALAMARES, CRASH-CASCADE, FIRSTBOOT, PERF, SECURITY, VULKAN-ICD
  + QA-NOTES, POLISH-*, VISUAL-QA, I18N-A11Y, DEFAULT-APPS/
  APP-DEFAULTS (doppione di nome e tema), PACKAGES.
- **Prodotto/utente**: QUICKSTART, FAQ, PRIVACY, LICENSES,
  TRADEMARKS, WINDOWS-APPS, GAMING, EMERGENCY-MODE, BACKUP,
  DUAL-BOOT, LUKS, SECURE-BOOT, UPDATE-ROLLBACK, SMART-UPDATE
  (sovrapposto a UPDATE-ROLLBACK), ASSISTANT, KDE-RESET
  (sovrapposto a EMERGENCY/recovery), HARDWARE-ASUS-X541U,
  INITRAMFS, KWIN-SOFTWARE-RENDERER, NOTION-SPEC (spec storica).

### 4.2 Incoerenze concrete trovate

| Documento | Dice | Realtà / altro documento |
|---|---|---|
| TEST-PLAN intestazione | nessun test eseguito; niente Plymouth | 11 ISO testate; Plymouth da ISO4 |
| STATUS intestazione | aggiornato ~20:20, ISO10 ultima; "build corrente in out/ è ISO7"; prossimi passi = boot ISO7 | contiene sezione ISO11; out/ = ISO11; ISO12 fix in TEST-REPORT |
| STATUS "mai testato" | hardware fisico mai | foto X541U ISO10 (FAIL greeter) in TEST-REPORT/HARDWARE-ASUS |
| README stato | ferma a ISO10, "hardware mai dimostrati", screenshot ISO4 | ISO11 buildata, hardware provato con FAIL; screenshot vecchi dichiarati (bene) ma sono l'unica vetrina |
| ROADMAP | quarto passaggio, ISO4 in corso, 158 voci/1059 pkg, updater 0.1.1 | ISO11, 180 voci/1184 pkg, updater 0.2.0; conteggi ✅/🔄 fermi |
| RELEASE-NOTES | ISO7 "più recente" + blocco ISO11 appeso; validazione ISO7 "in corso ora" | due "ultime ISO" nello stesso file |
| RELEASE-GATES | repo indietro (versioni ISO6) | repo allineato a ISO11 |
| RELEASE-PROCESS §2 | tushios-keyring non esiste | scheletro esiste, chiave vuota |
| PACKAGES | ISO 2,9–3,3 GB | ISO11 3,53 GiB |
| scripts/README | 5 script | 7 script + 4 sottosuite non documentate |
| autotest INST-15 | updater atteso 0.1.3 | updater 0.2.0 ⇒ FAIL falso |
| TEST-REPORT §3–§8 | run fino a ISO4, bug "aperti" B-01..B-10 | run fino a ISO11, B-01..B-10 PASS |

Pattern: **ogni documento è onesto alla sua data, nessuno viene
chiuso quando viene superato.** Le sintesi accumulano sezioni
nuove in testa senza riscrivere coda e intestazione, quindi lo
stesso file si contraddice (STATUS è l'esempio perfetto: testa
ISO10, corpo ISO11, coda ISO7/8).

### 4.3 Proposta documentale (senza perdere storia)

- Tre classi esplicite con intestazione standard
  (`Stato: vivo|storico|superato-da <link> · Aggiornato: <data> ·
  Vale per: ISO<n>/vX`): **vivi** (README, STATUS, TEST-PLAN,
  TEST-REPORT, RELEASE-*, PACKAGES, QUICKSTART, FAQ, PRIVACY…),
  **storici** (audit datati, ISO5 checklist, NOTION-SPEC,
  POLISH-*: spostare in `docs/archive/` con banner, mai
  cancellare: sono l'evidenza delle decisioni), **evidenze**
  (test-evidence, con potatura screenshot).
- STATUS riscritto a ogni ISO come pagina singola (stato attuale
  + tabella ISO + NOT TESTED + prossimi gate), storia demandata
  a TEST-REPORT/CHANGELOG: smette di essere tre documenti in uno.
- ROADMAP: o si aggiorna a ogni ISO o si dichiara storica
  (Fasi 0–5 chiuse/superate) e si sostituisce con gate RELEASE-GATES
  come unico elenco "cosa manca". Oggi entrambi dicono "cosa
  manca" con numeri diversi.
- Un `docs/INDEX.md` che dice per ogni file: classe, a chi serve,
  documento che lo supera. 55 file senza indice = nessuno li legge
  tutti, tutti ne citano uno vecchio.

## 5. Proposte prioritizzate complete

### P0 — prima di dichiarare ISO13 validata o promuoverla

**P0-1. Matrice di validazione ISO13 eseguibile, con NOT TESTED.**
Aggiornare TEST-PLAN: rimuovere intestazione obsoleta/Plymouth;
aggiungere casi per Wine, gaming, emergency, recovery, greeter
Wayland+X11 fallback, smart update, kup, Orca; definire tre
livelli — (a) *promozione interna*: contenuto + autotest live/
installato + boot UEFI/BIOS su ambiente dichiarato; (b) *alpha
locale*: + Calamares e2e UEFI/Btrfs e BIOS, LUKS, update/rollback
su installato vero; (c) *alpha pubblica*: gate G1 esistenti.
Vocabolario unico PASS/FAIL/WARN/SKIP/**NOT TESTED**/BLOCCATO in
piano, report, autotest, release. *Accettazione:* ogni caso del
piano ha una riga con esito per ISO13, vuoti vietati.

**P0-2. Livelli di test economici sotto il boot GUI.**
(1) Statico/contenuto automatizzato in build: pkglist+versioni,
file critici in squashfs, coerenza branding/airootfs/polkit,
TrustAll assente, dimensione vs target — un solo comando, log
allegato alla build (oggi le suite "45 PASS" sono artigianali).
(2) Unit: runner unico per le 212 unit + script tests, eseguito
a ogni build pacchetti. (3) VM headless con seriale+autotest
senza dipendere dal desktop visibile. (4) GUI/hardware solo dove
serve (KVM o X541U). *Accettazione:* una ISO si può bocciare in
minuti senza un boot TCG da 20 minuti.

**P0-3. `test-vm.sh` diventa l'harness di run, o viene sostituito.**
Seriale su file, screenshot a tempi, iniezione autotest, timeout,
cartella evidenze conforme a test-evidence/README, `iso.txt` con
SHA+commit, esito finale PASS/FAIL/BLOCCATO, disco/OVMF freschi
di default, opzioni audio/rete-off. Assorbire `boot-test.sh`
citato ma assente da `scripts/`. *Accettazione:* una run ISO13
si lancia con un comando e produce evidenza completa senza
passi manuali non registrati.

**P0-4. Fix autotest obsoleto + copertura nuove superfici.**
INST-15 senza versione hardcodata (o letta da manifest build);
controlli per greeter Wayland, Plymouth, welcome schede,
windows-apps handler MIME, gaming/emergency/recovery presenza e
assenza post-install, kup, Orca shortcut; tetto ai WARN
(`--strict` di default in promozione). *Accettazione:* autotest
su ISO11/14 non produce FAIL falsi noti.

**P0-5. Report release generato completo.**
Estendere template `release.sh` con: byte esatti+GiB, conteggio
pacchetti, versioni `tushios-*`+calamares+kernel/Plasma da
pkglist, tabella test PASS/FAIL/NOT TESTED con matrice e link
evidenze, sezione hardware (VM: firmware/RAM/accel/GPU; reali:
modello/GPU/esito), problemi noti collegati a gate/bug, nome
artefatto univoco per build. `release.sh` blocca se: dimensione
> target senza deroga, test P0 assenti, note con "(da completare)".
*Accettazione:* il report ISO13 si genera dai dati, non si scrive
a mano in prosa.

**P0-6. Identità univoca di build.**
Nome ISO con versione/build-id, manifest build (commit, data,
pkglist, SHA, dimensione, script versioni) emesso da `build.sh`
e citato da STATUS/TEST-REPORT/release. Fine `.bak` manuali e
ISO omonime. *Accettazione:* da un SHA si risale a commit e
pacchetti senza leggere la prosa.

### P1 — qualità prodotto e manutenzione

**P1-1. Report pesi per pacchetto dalla build reale.**
Da pkglist ISO: peso compresso/installato per voce esplicita +
dipendenze esclusive, delta vs ISO precedente, top-30. Solo
dopo decidere i tagli §3.2 (umu/Wine opt-in, Papirus, codec,
font, Plasma extra) con obiettivo dichiarato: rientrare ≤3,5 GB
o derogare il target scrivendo perché. *Accettazione:*
PACKAGES.md rigenerato dai numeri, non stimato.

**P1-2. Solo-live rimosso dall'installato.**
Estendere `try_remove` (emergency, memtest, strumenti live) con
prova in installazione e autotest di assenza. Dichiarare openssh/
rsync se restano.

**P1-3. Libreria comune `tushios-common` + confini superfici.**
Estrarre pattern GUI/helper/rilevamento hardware; decidere
welcome-hub vs standalone; una frase di confine gaming vs
windows-apps; logica snapshot/rollback condivisa updater/
emergency; reset KDE unico. *Accettazione:* un fix UX si fa in
un posto solo; ogni .desktop ha un caso d'uso scritto.

**P1-4. CI leggera.**
Workflow che a ogni push gira unit, shellcheck, coerenze statiche
P0-2(1) su sorgenti (non build ISO intera). Senza CI, le 212 unit
sono un'intenzione.

**P1-5. Gate automatici dove possibile.**
Controllo PKGBUILD↔repo↔pkglist, versioni in documenti vivi,
link interni, intestazioni stato/data. I gate G0/G1 restano
umani nella decisione, automatici nell'evidenza.

### P2 — igiene

**P2-1.** Classificazione documenti vivo/storico/archivio +
`docs/INDEX.md` + banner "superato da" (§4.3); STATUS a pagina
singola per ISO; ROADMAP aggiornata o archiviata.
**P2-2.** Potatura evidenze: screenshot significativi, sequenze
fuori da git o in release asset; regola di ritenzione per ISO.
**P2-3.** `scripts/README.md` completo (tutti gli script e le
sottosuite); rimozione/marcatura `bootstrap_packages` inutilizzato;
decisione `kdialog`.
**P2-4.** Screenshot vetrina README aggiornati all'ISO corrente
o rimossi finché non esiste un desktop ISO13 da mostrare:
dichiarare ISO4 è onesto, ma è la prima cosa che vede un utente.

## 6. Cosa NON fare (trappole già visibili)

- Non ereditare PASS tra ISO: contenuto identico ≠ runtime
  identico (ISO6/7 pkglist uguale, esiti GUI opposti).
- Non chiamare PASS un host-side, un mock, un chroot o una ISO
  fast-test: etichettare sempre il livello (P0-2).
- Non tagliare pacchetti a occhio per rientrare nel target:
  prima P1-1, poi tagli con caso di test.
- Non cancellare audit/evidenze storiche per "pulizia": archiviare
  con banner conserva la tracciabilità che rende credibili i PASS.
- Non pubblicare alpha senza repo firmato dichiarandola
  aggiornabile: RELEASE-GATES §1 ha già scritto la frase giusta,
  va mantenuta finché G1 non chiude.

## 7. Limiti di questo audit

Solo lettura statica: nessun build, boot, test o misura di peso
per pacchetto eseguiti; pesi citati sono quelli dichiarati nei
documenti (PACKAGES, commenti in `packages.x86_64`, STATUS).
Versioni pacchetti da PKGBUILD e nomi file in `repo/`/`out/` al
momento della lettura; se ISO12–14 sono state buildate fuori da
questo repo o dopo, le sezioni §0–§1 vanno aggiornate con i loro
SHA prima di usare questo report come base di promozione.
