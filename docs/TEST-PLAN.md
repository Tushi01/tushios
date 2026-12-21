# TushiOS — Piano di test

> **Stato: vivo · Aggiornato: 2026-12-20 (ISO12) · Vale per: v0.1-alpha**
> Indice documenti: `docs/INDEX.md`.
>
> Riferimento: `docs/NOTION-SPEC.md` (Fase 5, §4 criticità) e
> `docs/ROADMAP-CHECKLIST.md`. I test **sono** stati eseguiti (ISO1–ISO12):
> risultati veri in `docs/TEST-REPORT.md`, stato corrente in `docs/STATUS.md`,
> matrice di validazione dell'ISO corrente in §8.1 di questo piano.
> Ogni esecuzione va registrata con il template in §9 (o un report bug §10).
>
> Fatti correnti (non più quelli del 2026-12-19): **Plymouth è in ISO da
> ISO4** ed è oggetto di test (T-LIVE-01); sessione Plasma **Wayland-only**
> (niente sessione X11 utente), ma da ISO12 il **greeter SDDM è Wayland**
> con fallback per-boot `tushios.greeter=x11` (foto ASUS X541U: greeter
> Xorg core dump su ibrido Intel+NVIDIA, §7 T-GREET-*).
>
> **Vocabolario unico degli esiti** (piano, report, autotest, release):
> `PASS` eseguito con evidenza · `FAIL` eseguito e fallito · `WARN`
> eseguito con riserva dichiarata · `SKIP` non applicabile a questa
> modalità · `NOT TESTED` mai eseguito o evidenza insufficiente (mai
> lasciare la cella vuota: vuoto = dimenticato) · `BLOCCATO` eseguito
> ma impedito da un limite dichiarato (es. desktop irraggiungibile in
> TCG). Un PASS di una ISO precedente **non si eredita**: contenuto
> identico ≠ runtime identico. Host-side/mock/chroot/ISO fast-test si
> etichettano col loro livello, non sono PASS runtime.

## 1. Ambienti e matrice

Combinazioni obbligatorie per `v0.1-alpha` (QEMU/KVM; VirtualBox come extra):

| # | Firmware | RAM | Disco | CPU | Uso principale |
|---|---|---|---|---|---|
| M1 | UEFI (OVMF) | 4 GB | 20 GB | 2 vCPU | Caso minimo target: live + installazione + prestazioni |
| M2 | UEFI (OVMF) | 8 GB | 60 GB | 4 vCPU | Installazione completa, upgrade/snapshot, dual-boot simulato |
| M3 | BIOS (SeaBIOS) | 4 GB | 20 GB | 2 vCPU | Boot legacy + GRUB BIOS |
| M4 | BIOS (SeaBIOS) | 8 GB | 60 GB | 4 vCPU | Installazione BIOS completa |
| M5 | UEFI | 4 GB | 60 GB | 2 vCPU | Disco ampio su RAM minima (snapshot, Flatpak) |
| M6 | VirtualBox UEFI | 4 GB | 20 GB | 2 vCPU | Compatibilità hypervisor alternativo (spec Fase 5) |

Livelli di validazione (la matrice M1–M6 è l'ideale; questi sono i
minimi dichiarati, audit ISO13 area F P0-1):

| Livello | Richiede | Serve a |
|---|---|---|
| Promozione interna | Contenuto/pkglist (T-BUILD-01) + unit `scripts/run-unit-tests.sh` (T-UNIT-01) + autotest live/installato + boot UEFI e BIOS su ambiente dichiarato (firmware/RAM/accel) | Dire «questa ISO è la corrente» senza mentire |
| Alpha locale | Promozione interna + Calamares end-to-end UEFI/Btrfs (T-INS-01) e BIOS (T-INS-03) + LUKS + update/rollback su installato vero (T-UPD-01..03) | Installarla su un PC proprio con backup |
| Alpha pubblica | Alpha locale + gate `docs/RELEASE-GATES.md` G1 (repo firmato, hardware reale, report release generato) | Darla a terzi |

Livelli economici sotto il boot GUI (P0-2): contenuto/statico e unit
girano in minuti senza VM; il boot GUI in TCG è strutturalmente
inaffidabile da ISO6 (llvmpipe) e un suo FAIL va dichiarato BLOCCATO/
limite emulatore finché KVM o hardware non lo confermano o smentiscono.

Note:

- Disco sempre vuoto/nuovo salvo dual-boot simulato (§5), formato qcow2.
- Rete: NAT per i test base; un giro con rete disconnessa (installazione
  offline deve riuscire o fallire con messaggio chiaro, mai bloccarsi).
- Registrare per ogni run: nome ISO, SHA256, data, host, versione QEMU/OVMF.
- Comandi di riferimento (da allineare a `scripts/test-vm.sh`):
  - UEFI: `qemu-system-x86_64 -m 4096 -enable-kvm -cpu host -smp 2 -bios <OVMF.fd> -cdrom out/tushios-*.iso -drive file=disk.qcow2,format=qcow2,if=virtio`
  - BIOS: stesso comando senza `-bios`.
  - Audio in VM: `-audiodev` + `-device intel-hda -device hda-output` (o
    equivalente); senza device audio il test T-LIVE-03 è «non eseguibile», non «superato».

### Contenuto e unit (senza VM, a ogni build)

| ID | Test | Verifica | Atteso |
|---|---|---|---|
| T-BUILD-01 | Contenuto ISO | pkglist dentro la ISO (`scripts/release-report.py`), file critici in squashfs, versioni `tushios-*` = PKGBUILD/repo, niente TrustAll nel pacman.conf distribuito, dimensione vs target | Conteggio pacchetti e versioni registrati con SHA256; scostamenti = FAIL |
| T-UNIT-01 | Unit pacchetti | `scripts/run-unit-tests.sh` (tutti i `tushios-*`) | 0 pacchetti FAIL; gli skipped (es. GUI senza PyQt6) dichiarati, non PASS silenziosi |

## 2. Test live (da ISO, senza installare) — T-LIVE

Eseguire su M1 e M3 almeno; T-LIVE-01/02 su tutta la matrice.

| ID | Test | Passi / verifica | Atteso |
|---|---|---|---|
| T-LIVE-01 | Boot live | Avvio da ISO, menu GRUB/syslinux, timeout | Desktop raggiunto senza intervento, nessun errore bloccante a schermo |
| T-LIVE-02 | Desktop Win11 | Barra in basso centrata, menu Start, tray, orologio, sfondo, icone; aprire/chiudere finestre | Layout come da spec Fase 2; nessun widget mancante/rotto |
| T-LIVE-03 | Audio PipeWire | `pactl info` (server PipeWire), riprodurre audio (VLC/file di prova), regolare volume da tray | Audio udibile, device corretto, niente fallback silenzioso |
| T-LIVE-04 | Rete NetworkManager | `nmcli general status`, navigare in Firefox, icona tray; Wi-Fi se disponibile in VM/host | Connessione automatica via cavo/NAT; applet funzionante |
| T-LIVE-05 | Discover + Flathub | Aprire Discover, verificare remoto Flathub presente, cercare un'app, installarne una piccola | Flathub già configurato (F3-6), installazione Flatpak riuscita |
| T-LIVE-06 | Firewall ufw | `systemctl status ufw`, `ufw status verbose` (sudo live) | Attivo, `deny (incoming)`, `allow (outgoing)` |
| T-LIVE-07 | zram | `zramctl`, `free -h`, `swapon --show` | `/dev/zram0` attivo, dimensione ≈ `min(RAM/2, 4 GB)`, algoritmo zstd |
| T-LIVE-08 | App di base | Firefox, LibreOffice (nuovo doc → salvataggio predefinito `.docx`), VLC, Dolphin, Kate, GIMP si aprono | Nessun crash; formato predefinito Office Open XML |
| T-LIVE-09 | Sessione SDDM | Logout → schermata SDDM: tema TushiOS, sessione Plasma (Wayland) presente, rientro live; app X11 via XWayland | Tema coerente; login Wayland funzionante. Nessuna sessione X11 attesa in v0.1-alpha (Plasma 6.8 Wayland-only) |
| T-LIVE-10 | Utente live | `whoami`, `sudo -n true`, icona installer presente sul desktop | Utente `tushios`, sudo senza password solo in live, launcher Calamares visibile |
| T-LIVE-11 | Spegnimento/riavvio live | Riavvia e spegni da menu | Nessun hang; prompt rimozione supporto se previsto |

## 3. Test installazione Calamares — T-INS

| ID | Scenario | Matrice | Verifiche chiave |
|---|---|---|---|
| T-INS-01 | Installazione completa Btrfs, disco intero | M1, M2 | Sequenza welcome→locale→keyboard→partition→users→summary→install→finished senza errori; riavvio senza ISO → SDDM → login → desktop Win11 (skel applicato) |
| T-INS-02 | Installazione ext4 (alternativa spec) | M2 o M4 | Come T-INS-01; snapshot Btrfs non promessi/assenti senza errori in updater |
| T-INS-03 | Installazione BIOS | M3/M4 | GRUB BIOS installato, boot da disco, niente voce EFI richiesta |
| T-INS-04 | Post-installazione completa | dopo T-INS-01 | Audio, rete, Firefox, LibreOffice, VLC, Discover+Flathub, ufw attivo, zram attivo, servizi abilitati, icona installer assente, sudo richiede password, utente senza password impossibile da creare in Calamares |
| T-INS-05 | Dual-boot Windows simulato | M2 | Vedi §5 |
| T-INS-06 | Partizionamento manuale | M2 | `/boot/efi` ≥ 300 MB (spec §4), root Btrfs con subvolumi `@ @home @snapshots @var_log` (`btrfs subvolume list /`), fstab coerente, smontaggio pulito a fine installazione |
| T-INS-07 | Lingua/locale | M1 | Italiano selezionabile/default, tastiera IT, fuso orario corretto post-install |
| T-INS-08 | Installazione offline | M1, rete off | Completa senza rete oppure messaggio chiaro; al primo avvio con rete, Flathub/updater si attivano |
| T-INS-09 | Errori utente | M1 | Password debole/mismatch, nome utente non valido, disco troppo piccolo (< minimo dichiarato): messaggi comprensibili, nessun crash installer |

## 4. Test upgrade, snapshot, rollback — T-UPD

Su sistema installato Btrfs (T-INS-01), snapshot di VM prima di iniziare.

| ID | Test | Passi | Atteso |
|---|---|---|---|
| T-UPD-01 | `tushios-update` felice | Avviare updater grafico con aggiornamenti disponibili (o simulati) | Snapshot pre creato, `pacman -Syu` completo (mai `-Sy` solo), Flatpak aggiornato, esito grafico chiaro |
| T-UPD-02 | Snapshot pre/post | `snapper list` prima/dopo T-UPD-01 | Snapshot pre e post presenti e datati |
| T-UPD-03 | Rollback da GRUB | Riavvio → menu GRUB (grub-btrfs) → snapshot pre-update → avvio; poi rollback definitivo secondo procedura documentata | Sistema parte dallo snapshot; procedura completabile senza terminale o con istruzioni a schermo |
| T-UPD-04 | Aggiornamento interrotto | Interrompere rete durante download (non durante scrittura pacchetti) | Errore gestito, sistema ancora avviabile, updater riprovabile |
| T-UPD-05 | Notifica aggiornamenti | Attendere/forzare controllo periodico | Notifica non invasiva, rimandabile; avviso riavvio se kernel/KDE aggiornati |
| T-UPD-06 | Kernel | `uname -r` post-install e post-update | `linux-lts` di default; eventuale `linux` solo da opzioni avanzate |

## 5. Dual-boot Windows simulato (T-INS-05)

1. Su M2, installare prima un «Windows simulato»: partizione EFI + partizione
   NTFS con bootloader fittizio (o Windows vero se licenza disponibile);
   in alternativa una seconda installazione Linux come sistema preesistente
   per validare solo il rilevamento os-prober — dichiarare nel report quale
   variante è stata usata (il simulato non valida BitLocker/Secure Boot).
2. Avviare live TushiOS, Calamares, opzione «installa a fianco».
3. Verifiche: Windows rilevato e nominato in Calamares; partizione NTFS non
   formattata; spazio ridotto senza perdita dati (file sentinella intatto);
   GRUB finale con voci TushiOS **e** Windows; entrambe avviabili;
   orologio di sistema non sballato dopo i due avvii (UTC vs ora locale).

## 6. Test prestazioni 4 GB — T-PERF (M1, sistema installato)

Misure indicative da registrare (non soglie rigide finché non c'è baseline):

| ID | Misura | Come | Riferimento |
|---|---|---|---|
| T-PERF-01 | Tempo boot → desktop | cronometro da GRUB a desktop usabile; `systemd-analyze` | Registrare; regressioni >20% tra build = bug |
| T-PERF-02 | RAM a riposo | `free -h` dopo login, 2 min di attesa | Desktop + servizi base ben sotto 2 GB |
| T-PERF-03 | Carico tipico neofita | Firefox (5 schede), LibreOffice Writer, VLC 1080p insieme | Nessun freeze; `zramctl` mostra compressione attiva; swap su disco assente/minimo |
| T-PERF-04 | Effetti KDE | Blur/trasparenze attivi durante T-PERF-03 | UI fluida o profilo leggero proposto (spec §4) |
| T-PERF-05 | Baloo/indicizzazione | `balooctl status`, CPU a riposo | Indicizzazione limitata a Home o disattivata su 4 GB |
| T-PERF-06 | Peso ISO e disco | `ls -lh out/*.iso`, `df -h` post-install | ISO 2,5–3,5 GB (spec §4); installazione base lascia spazio utile su 20 GB |

## 7. Superfici ISO10–ISO12 e test non coperti da VM

Ogni feature entrata dopo ISO4 ha qui il suo caso (prima di ISO13
entravano senza): presenza binari è coperta da autotest APP-09/APP-10,
questi casi chiedono l'uso vero.

| ID | Test | Verifica | Atteso |
|---|---|---|---|
| T-GREET-01 | Greeter Wayland su ibrido | Boot live/installato su Intel+NVIDIA (ASUS X541U): SDDM Wayland, autologin live, layout tastiera IT | Greeter e desktop raggiunti; niente core dump Xorg (FAIL ISO10) |
| T-GREET-02 | Fallback greeter X11 | Boot con `tushios.greeter=x11` e voce nomodeset/Grafica sicura | Greeter X11 usato solo per quel boot; boot successivo torna Wayland |
| T-WIN-01 | App Windows (.exe) | Doppio clic su un installer .exe vero → handler tushios-windows → Wine | Installazione guidata in italiano, app avviabile, errori umani |
| T-WIN-02 | Giochi Windows/umu | Ricetta gioco o .exe gioco via umu/GE-Proton | Avvio o errore dichiarato; niente configurazione tecnica esposta |
| T-GAME-01 | Gaming opt-in | tushios-gaming: installazione guidata Steam/Heroic/Lutris + GameMode | Installa solo su richiesta; niente preinstallato silenzioso |
| T-EMERG-01 | Emergency da live | Dalla live USB: riparazione/rollback/GRUB su installato che non parte | Sistema riparato o errore chiaro; target non corrotto |
| T-REC-01 | Recovery GUI | tushios-recovery su installato: rollback snapshot e reset KDE | Rollback/reset completati da GUI, dati utente intatti |
| T-A11Y-01 | Orca | Scorciatoia Orca da tastiera, sintesi vocale attiva | Screen reader parte e legge; disattivabile |
| T-BACKUP-01 | Backup (kup) | Configurazione backup da welcome/kup, primo backup e ripristino file | Backup creato e file ripristinato |

Non coperti da VM (da pianificare a parte):

- Hardware fisico: laptop + PC 4 GB con Wi-Fi reale (F5-4) — driver, sospensione, tasti Fn, batteria.
- GPU NVIDIA reale: greeter Wayland (T-GREET-01) e sessione, `nvidia-open`/`nvidia-open-lts` dal benvenuto, parametri KWin/mesa in caso di problemi.
- Secure Boot (non richiesto v1): solo documentazione `sbctl` da verificare.
- Stampanti (`print-manager`/`system-config-printer`), Bluetooth (`bluez`), scanner, KDE Connect.

## 8. Matrice di validazione ISO corrente e criteri di uscita

### 8.1 Matrice ISO13 (2026-12-20 sera)

ISO `tushios-2026.12.20-230205-0679632-x86_64.iso`, SHA256
`3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`,
3.246.342.144 byte (3,02 GiB), 1188 pacchetti (pkglist dentro la ISO).
Contenuto 59 PASS/0 FAIL (`test-evidence/build/rebuild-13/`), unit
271 PASS. VM smoke QEMU UEFI TCG: Plymouth PASS, nero dopo Plymouth
(limite noto llvmpipe), desktop NOT TESTED. Riprova ASUS X541U in attesa: perciò quasi tutto il runtime è onestamente NOT TESTED, anche
dove ISO precedenti avevano PASS. Questa tabella è la fonte che
`scripts/release-report.py` legge per il report di release: a ogni
nuova ISO si riscrive, celle vuote vietate.

| ID | Esito | Evidenza/note |
|---|---|---|
| T-BUILD-01 | PASS | ISO13 contenuto 59 PASS/0 FAIL (greeter Wayland, voci boot, ICD lib32, temi, versioni tushios-*); pkglist 1188 pkg; check-pkglist ok, nvidia-utils assente |
| T-UNIT-01 | PASS | Sorgenti 2026-12-20: `scripts/run-unit-tests.sh` 271 test, 20 skipped (GUI, PyQt6 assente sull'host), 0 FAIL. Non è runtime ISO |
| T-LIVE-01 | WARN | ISO13 QEMU UEFI TCG: Plymouth a schermo ~45 s, poi nero (limite llvmpipe noto ISO9-11); desktop non raggiunto in TCG |
| T-LIVE-02 | NOT TESTED | Desktop ISO13 mai raggiunto (TCG); serve KVM/hardware |
| T-LIVE-03 | NOT TESTED | Audio mai udibile in VM (nessun device) |
| T-LIVE-04 | NOT TESTED | Rete/Wi-Fi ISO12 mai provati |
| T-LIVE-05 | NOT TESTED | Discover/Flathub: installazione app reale mai registrata |
| T-LIVE-06 | NOT TESTED | ufw ISO12 non verificato a runtime |
| T-LIVE-07 | NOT TESTED | zram ISO12 non verificato a runtime |
| T-LIVE-08 | NOT TESTED | App principali mai aperte su ISO12 |
| T-LIVE-09 | NOT TESTED | Logout/greeter ISO12 mai provati (vedi T-GREET-01) |
| T-LIVE-10 | NOT TESTED | Utente live ISO12 non verificato a runtime |
| T-LIVE-11 | NOT TESTED | Spegnimento/riavvio live ISO12 mai provati |
| T-INS-01 | NOT TESTED | Calamares end-to-end mai completata su nessuna ISO (buco principale) |
| T-INS-02 | NOT TESTED | Installazione ext4 mai eseguita |
| T-INS-03 | NOT TESTED | Installazione BIOS mai completata |
| T-INS-04 | NOT TESTED | Post-installazione da Calamares mai verificata |
| T-INS-05 | NOT TESTED | Dual-boot Windows (anche simulato) mai eseguito |
| T-INS-06 | NOT TESTED | Partizionamento manuale mai eseguito |
| T-INS-07 | NOT TESTED | Locale post-installazione mai verificato da Calamares |
| T-INS-08 | NOT TESTED | Installazione offline mai eseguita |
| T-INS-09 | NOT TESTED | Errori utente Calamares mai provati |
| T-UPD-01 | NOT TESTED | Update su installato da Calamares mai eseguito (host-side ISO5/6 non conta) |
| T-UPD-02 | NOT TESTED | Snapshot pre/post su installato vero mai verificati |
| T-UPD-03 | NOT TESTED | Rollback da GRUB su installato vero mai completato |
| T-UPD-04 | NOT TESTED | Aggiornamento interrotto mai provato |
| T-UPD-05 | NOT TESTED | Notifica aggiornamenti mai registrata |
| T-UPD-06 | NOT TESTED | Kernel post-installazione ISO12 non verificato (pkglist: linux-lts 6.18.68-2) |
| T-PERF-01 | NOT TESTED | Tempo boot ISO12 mai misurato in condizioni valide |
| T-PERF-02 | NOT TESTED | RAM a riposo ISO12 mai misurata |
| T-PERF-03 | NOT TESTED | Carico tipico 4 GB mai provato su ISO12 |
| T-PERF-04 | NOT TESTED | Effetti KDE sotto carico mai provati |
| T-PERF-05 | NOT TESTED | Baloo su 4 GB mai verificato |
| T-PERF-06 | PASS | ISO13 3.246.342.144 byte = 3,02 GiB, dentro target 2,5–3,5 GB (zstd squashfs + niente nvidia-utils) |
| T-GREET-01 | NOT TESTED | Fix greeter Wayland in ISO12/13 (statico PASS), riprova X541U in attesa (ISO10: FAIL core dump Xorg) |
| T-GREET-02 | NOT TESTED | Fallback `tushios.greeter=x11`/nomodeset solo test host-side |
| T-WIN-01 | NOT TESTED | Installer .exe veri mai provati (solo `wine cmd` in chroot ISO10) |
| T-WIN-02 | NOT TESTED | umu/GE-Proton mai provati a runtime |
| T-GAME-01 | NOT TESTED | Gaming GUI e2e mai provata in VM/hardware |
| T-EMERG-01 | NOT TESTED | Emergency da live mai provata su target vero |
| T-REC-01 | NOT TESTED | Recovery GUI e2e mai provata (unit verdi) |
| T-A11Y-01 | NOT TESTED | Orca mai provata a runtime |
| T-BACKUP-01 | NOT TESTED | Backup kup mai eseguito |

Lettura: ISO12 è **buildata e verificata nel contenuto**, non
validata a runtime. Promozione interna (§1) non ancora raggiunta:
mancano boot UEFI/BIOS e autotest su questa ISO.

### 8.2 Criteri di uscita v0.1-alpha

Tutti obbligatori, salvo deroga scritta nelle note di rilascio:

- [ ] T-LIVE-01/02 superati su M1–M4; T-LIVE-03…T-LIVE-08 superati su M1.
- [ ] T-INS-01 (UEFI/Btrfs) e T-INS-03 (BIOS) superati; T-INS-04 senza regressioni.
- [ ] T-INS-05 dual-boot simulato superato (variante dichiarata nel report).
- [ ] T-UPD-01, T-UPD-02, T-UPD-03 superati almeno una volta su M2.
- [ ] T-GREET-01 superato su hardware ibrido reale (o deroga con fallback dichiarato).
- [ ] T-BUILD-01 e T-UNIT-01 PASS sull'ISO rilasciata; autotest senza FAIL e WARN sotto tetto dichiarato (`--strict` in promozione).
- [ ] T-PERF-01…T-PERF-03 registrati su M1; ISO entro 3,5 GB (o deroga motivata: oggi FAIL, vedi T-PERF-06).
- [ ] Nessun bug bloccante aperto (boot/installazione/login/dati); bug noti elencati nelle note di rilascio.
- [ ] SHA256 pubblicato; firma GPG se chiave disponibile (F0-4), altrimenti deroga esplicita.
- [ ] Report di release generato con `scripts/release-report.py` (versione/commit/SHA/byte/pacchetti/test/hardware/problemi noti).
- [ ] `docs/QUICKSTART.md` presente e coerente con la ISO rilasciata.

## 9. Template report esecuzione test

```markdown
### Run <data> — ISO <nome file> — SHA256 <hash> — build-id <id>
- Matrice: M<n> (firmware/RAM/disco) · Host: <...> · QEMU: <versione> · Accel: KVM/TCG
- Tester: <nome/agente>
| ID test | Esito (PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO) | Note/evidenza |
|---|---|---|
| T-XXX-00 | NOT TESTED | (esempio: mai lasciare vuoto) |
- Bug aperti da questa run: <link/ID>
```

## 10. Template report bug

```markdown
### [BUG] <titolo breve>
- **Gravità:** bloccante / alta / media / bassa
- **ISO:** <nome file + SHA256> · **Ambiente:** matrice M<n>, live o installato
- **Passi per riprodurre:** 1. … 2. … 3. …
- **Atteso:** …
- **Osservato:** … (messaggio d'errore testuale, screenshot se possibile)
- **Log utili:** `journalctl -b -p err`, output comando specifico (es. `zramctl`, `ufw status`)
- **Frequenza:** sempre / a volte / una volta
- **Workaround:** nessuno / descrizione
```
