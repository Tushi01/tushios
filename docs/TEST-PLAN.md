# TushiOS — Piano di test

> Riferimento: `docs/NOTION-SPEC.md` (Fase 5, §4 criticità) e
> `docs/ROADMAP-CHECKLIST.md`. Nessun test è stato ancora eseguito: serve la
> prima ISO avviabile (task F1-6; build-env e repo `[tushios]` con Calamares
> compilato da AUR sono i prerequisiti, vedi `docs/QA-NOTES.md` R1–R2).
> Ogni esecuzione va registrata con il template in §9 (o un report bug §10).
>
> Allineamento v0.1-alpha (2026-12-19): **niente sessione X11** (Plasma 6.8
> Wayland-only, `plasma-x11-session` rimosso da Arch) e **niente Plymouth**
> (rimosso dai pacchetti, tema dormiente): nessuno dei due è oggetto di test
> né criterio di uscita per questa versione.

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

## 7. Test non coperti da VM (da pianificare a parte)

- Hardware fisico: laptop + PC 4 GB con Wi-Fi reale (F5-4) — driver, sospensione, tasti Fn, batteria.
- GPU NVIDIA reale: comportamento Wayland (nessun fallback X11 in v0.1-alpha), `nvidia-open`/`nvidia-open-lts` dal benvenuto, parametri KWin/mesa in caso di problemi.
- Secure Boot (non richiesto v1): solo documentazione `sbctl` da verificare.
- Stampanti (`print-manager`/`system-config-printer`), Bluetooth (`bluez`).

## 8. Criteri di uscita v0.1-alpha

Tutti obbligatori, salvo deroga scritta nelle note di rilascio:

- [ ] T-LIVE-01/02 superati su M1–M4; T-LIVE-03…T-LIVE-08 superati su M1.
- [ ] T-INS-01 (UEFI/Btrfs) e T-INS-03 (BIOS) superati; T-INS-04 senza regressioni.
- [ ] T-INS-05 dual-boot simulato superato (variante dichiarata nel report).
- [ ] T-UPD-01, T-UPD-02, T-UPD-03 superati almeno una volta su M2.
- [ ] T-PERF-01…T-PERF-03 registrati su M1; ISO entro 3,5 GB (o deroga motivata).
- [ ] Nessun bug bloccante aperto (boot/installazione/login/dati); bug noti elencati nelle note di rilascio.
- [ ] SHA256 pubblicato; firma GPG se chiave disponibile (F0-4), altrimenti deroga esplicita.
- [ ] `docs/quickstart.md` presente e coerente con la ISO rilasciata.

## 9. Template report esecuzione test

```markdown
### Run <data> — ISO <nome file> — SHA256 <hash>
- Matrice: M<n> (firmware/RAM/disco) · Host: <...> · QEMU: <versione>
- Tester: <nome/agente>
| ID test | Esito (ok/fail/bloccato/non eseguibile) | Note/evidenza |
|---|---|---|
| T-LIVE-01 | | |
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
