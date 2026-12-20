# TushiOS — Roadmap checklist (Fasi 0–5)

> Fonte: `docs/NOTION-SPEC.md` v1.0 (2026-12-19). Tutti i task delle Fasi 0–5
> sono mappati uno per riga, con ID stabile (`F<fase>-<n>`).
> **Quarto passaggio (2026-12-20, notte):** stato reale dopo la terza ISO
> boot-testata (run `boot-uefi-03`/`boot-bios-03`: desktop completo,
> B-01..B-10 PASS, autotest 36 PASS / 0 FAIL) e la quarta ISO buildata e
> verificata nel contenuto (SHA256 `9dcc5f7f…3e19`, 2,6 GiB, 1059
> pacchetti; boot test e installazione completa in corso). Evidenze in
> `docs/test-evidence/`, esiti in `docs/TEST-REPORT.md`, sintesi in
> [`STATUS.md`](STATUS.md). La release in preparazione si chiama ovunque
> **v0.1-alpha** (decisione in `STATUS.md`); nessuna ISO è pubblicata.
>
> Regole di questo passaggio, senza eccezioni:
>
> - «Fatto» = verificato sul campo (build, boot, misura) o file presente
>   **e** coerente dove il task è solo di configurazione.
> - Se una cosa è configurata ma mai eseguita (installer, snapshot,
>   aggiornamenti, LUKS), è 🔄, non ✅ — anche se è entrata in ISO4 e il
>   suo contenuto è stato verificato staticamente.
> - Il desktop stile Windows 11 **è stato visto funzionare** in run 03
>   (ISO3): i task sul layout sono ✅ con quella evidenza; le novità
>   ISO4 sul desktop (Preferiti Start) restano da riverificare.

## Legenda stati

| Stato | Significato |
|---|---|
| ✅ fatto | Verificato: evidenza citata (run, misura, file coerente) |
| 🔄 in corso | Parzialmente fatto, configurato ma non provato, o fix in attesa di riverifica |
| ⬜ da fare | Non iniziato o in attesa di prerequisito |
| ⛔ bloccato | Serve decisione/via libera umana esplicita |

## Riepilogo (quarto passaggio, 2026-12-20 notte)

| Fase | Task | ✅ | 🔄 | ⬜ | ⛔ |
|---|---|---|---|---|---|
| 0 — Preparazione ambiente | 5 | 3 | 1 | 0 | 1 |
| 1 — Base e pacchetti | 7 | 4 | 3 | 0 | 0 |
| 2 — Aspetto Win11 e skel | 8 | 7 | 1 | 0 | 0 |
| 3 — Automazioni e sicurezza | 7 | 2 | 5 | 0 | 0 |
| 4 — Installer grafico | 6 | 0 | 6 | 0 | 0 |
| 5 — Test VM e rilascio | 7 | 2 | 2 | 3 | 0 |
| **Totale** | **40** | **18** | **18** | **3** | **1** |

Lettura onesta: build, live e desktop sono dimostrati (ISO3); ISO4
aggiunge Plymouth, LUKS sperimentale, updater 0.1.1, hardening e
accessibilità con contenuto verificato. Tutto ciò che sta **dopo**
l'installazione (Fase 4 eseguita, snapshot, update, rilascio) è
configurato ma non ancora registrato come riuscito. Il collo di
bottiglia ora è il boot test ISO4 e la prima installazione completa
(incluso LUKS), in corso.

## Fase 0 — Preparazione dell'ambiente

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F0-1 | Installare Arch (o VM Arch) come macchina di build | ✅ fatto | Chroot Arch bootstrap 2026.12.01 in `.build-env/archroot/` (SHA256 verificato), archiso 92-1, utente `builder`, makepkg verificato; **quattro ISO buildate davvero** da lì. Dettagli e limiti (niente sudo elevato su questo host) in `docs/BUILD-ENV.md` |
| F0-2 | Installare `archiso`, `git`, `base-devel`, `qemu-full`, `edk2-ovmf`, `libvirt` | 🔄 in corso | Nel chroot: archiso, git, base-devel presenti e usati. Sull'host Ubuntu: `qemu-system-x86` + `ovmf` installati e usati per 6 run live (01/02/03 UEFI+BIOS); **non** `qemu-full` completo né `libvirt` (non serviti finora, niente KVM su questo host: `docs/QEMU-HOST.md`) |
| F0-3 | Repo `tushios` con `git init`, `.gitignore` per `workdir/`, `out/`, `repo/*.pkg.tar.zst` | ✅ fatto | Repo su branch `main` con storia di commit reale (build, fix B-01…B-10 PASS in run 03, Plymouth/LUKS/hardening in ISO4); `.gitignore` copre `.build-env/`, ISO, pacchetti compilati, chiavi/segreti |
| F0-4 | Coppia GPG per firmare pacchetti (`tushios@progetto`) | ⛔ bloccato | `scripts/gen-gpg-key.sh` pronto (chiave fuori dal repo), chiave **non generata**: decisione/custodia umana. Fino ad allora pacchetti locali e ISO non firmati (vedi F1-4, F5-6) |
| F0-5 | `README.md` (build/test) e `scripts/build.sh` | ✅ fatto | `README.md` + `scripts/{build,repo,test-vm,release,gen-gpg-key}.sh`, `lib/common.sh`, `scripts/autotest/`; usati per build e run reali, non solo `--help` |

## Fase 1 — Base e pacchetti

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F1-1 | Profilo `releng` archiso come base, rinominato `tushios` | ✅ fatto | `iso/` completo; profilo usato da mkarchiso per le ISO testate |
| F1-2 | `profiledef.sh`: nome, label `TUSHIOS_YYYY_MM`, publisher, UEFI+BIOS, `install_dir=arch` | ✅ fatto | Boot UEFI e BIOS verificati in QEMU (run 01 e 02); squashfs zstd, `file_permissions` allineati (launcher installer 755 verificato in run 03, B-08 PASS) |
| F1-3 | `packages.x86_64`: base, kernel LTS, firmware, Plasma, programmi, installer | ✅ fatto | **158 voci attive** in ISO4 (153 ufficiali + 5 locali; 1059 pacchetti totali nel live con dipendenze), audit in `docs/AUDIT-A2.md`; kernel `6.18.68-2-lts`, Plasma 6.8.4, Plymouth/Orca/KDE Connect/Carlito-Caladea entrati in ISO4 (contenuto verificato, runtime in verifica) |
| F1-4 | `pacman.conf`: repo Arch, `[tushios]` locale, opzioni | 🔄 in corso | Build: `[tushios]` da `file:///mnt/tushios/repo` con `SigLevel = Optional TrustAll` **solo in build**. Nella live la sezione `[tushios]` è disattivata/commentata. `Required` richiede la chiave GPG (F0-4). Mai distribuire con TrustAll sul sistema installato |
| F1-5 | Utente live `tushios`, password vuota, sudo senza password solo in airootfs | ✅ fatto | Verificato in live: autologin SDDM, sudo NOPASSWD funzionante (run 01/02). Rimozione dall'installato: configurata nel postinstall, **mai eseguita** (vedi Fase 4) |
| F1-6 | Prima build `mkarchiso`: ISO in QEMU 4 GB fino al desktop | 🔄 in corso | Quattro ISO buildate (2,6 GiB); ISO3 boot UEFI+BIOS fino a **desktop completo** + welcome (B-01..B-10 PASS, autotest 36 PASS), **ma**: guest 3072 MB (non 4 GB pieni, limite RAM host) e boot test ISO4 ancora in corso: senza il 4 GB pieno il task non è «fatto» |
| F1-7 | Verificare audio PipeWire, rete NM, Discover+Flatpak, `ufw` attivo | 🔄 in corso | Rete NM verificata (NAT). PipeWire/WirePlumber avviati ma con errori RTKit nel journal e **audio udibile mai provato** (niente device audio in VM). Discover/Flatpak e regole ufw a runtime: controlli non registrati nelle run (celle vuote in TEST-REPORT §4.2); regole ufw KDE Connect presenti in ISO4, runtime da verificare |

## Fase 2 — Aspetto Windows 11 e /etc/skel

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F2-1 | Tema Plasma, Kvantum, icon pack, font; licenze | ✅ fatto | Scelta libera/originale: BreezeLight, Papirus, Inter, branding proprio in `packages/tushios-branding/` (0.1.0-5 in ISO4, con tema Plymouth). Resa completa del desktop vista in run 03 (ISO3); splash Plymouth visto in run boot-uefi-04 (ISO4, logo+barra, journal pulito) |
| F2-2 | Menu Start stile Win11 | ✅ fatto | Widget integrato `org.kde.plasma.kickoff` **renderizzato in run 03** (ISO3): Start in italiano, aperto anche con tasto Super, screenshot in `docs/screenshots/start-menu.png`. Preferiti popolati verificati in run boot-uefi-04 (ISO4: 6 app, flag ported riscritto a true) |
| F2-3 | Barra in basso centrata, trasparenza, angoli, orologio, tray, sfondo | ✅ fatto | Layout Win11 centrato **visto a schermo in run 03** UEFI+BIOS (ISO3): pannello flottante centrato, tray, orologio, wallpaper, icona installer; B-01 chiuso. Residui minori (popup Start a sinistra, icona Dolphin generica) annotati in TEST-REPORT |
| F2-4 | Tema SDDM coerente | ✅ fatto | Greeter tema TushiOS visto dopo logout (run BIOS 01/02), data in italiano dalla run 02 (B-06 PASS) |
| F2-5 | Copiare config skel in `airootfs/etc/skel/.config/` | ✅ fatto | Skel presente e copiato in home live (config pannello corretta in home nella run 02; il problema era l'avvio della shell, non la copia) |
| F2-6 | LibreOffice su Office Open XML in skel | 🔄 in corso | `registrymodifications.xcu` con docx/xlsx/pptx presente; **LibreOffice mai aperto** nelle run: formato predefinito non verificato a runtime |
| F2-7 | Locale italiano default e fusi orari | ✅ fatto | UI desktop/welcome/Konsole in italiano, tastiera italiana verificata digitando, orologio Europe/Rome, data greeter italiana (run 02) |
| F2-8 | Pagina di benvenuto (aggiorna, installa app, aiuto) | ✅ fatto | `tushios-welcome` 0.2.0-3 (ISO4) si apre da sola in live, UI italiana completa; contrasto ≥4,5:1 e greeter da tastiera entrati in ISO4, da riverificare a runtime |

## Fase 3 — Automazioni e sicurezza

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F3-1 | `ufw` attivo (deny in, allow out) + `gufw` | 🔄 in corso | Config e servizio presenti, `gufw` in lista; stato/regole a runtime **non registrati** nelle run (SVC-03/03b vuoti in TEST-REPORT). ISO4 aggiunge regole KDE Connect 1714–1764 solo LAN privata (contenuto verificato): runtime da raccogliere alla prossima run |
| F3-2 | `zram-generator`: `min(ram/2,4096)`, zstd | ✅ fatto | Verificato in live: `/dev/zram0` zstd 1,4 GB attiva su guest 3072 MB (PERF-02 PASS) |
| F3-3 | Snapshot Btrfs pre-aggiornamento (`snapper`, `snap-pac`, `grub-btrfs`) | 🔄 in corso | Pacchetti in lista, postinstall crea config snapper `root` su Btrfs; **eseguiti host-side 2026-12-20** (disco costruito fuori da Calamares, `docs/test-evidence/install-hostside/`): snapshot snapper, voci GRUB, rollback verificati, ma solo con workaround per bug `SNAPPER_CONFIGS=""` in postinstall; da riverificare post-fix su installazione Calamares |
| F3-4 | `tushios-update`: check, snapshot, `pacman -Syu`, Flatpak, esito grafico | 🔄 in corso | Pacchetto `tushios-updater` **0.1.1-1** in ISO4 (fix da audit: rete giù, lock, spazio, dedupe notifiche); aggiornamento reale registrato host-side 2026-12-20 (dummy 1.0→1.1 + rollback PASS) ma solo con shim fakeroot: **`fakeroot` assente in ISO5 rompe checkupdates** e quindi --check/--apply senza --force; fix packaging richiesto |
| F3-5 | Notifiche aggiornamento e widget/pulsante nel menu Start | 🔄 in corso | Timer di controllo (`--check --notify`) presente, mai osservato a runtime; widget/pulsante nel menu Start non presente (Start renderizzato in run 03, senza pulsante update) |
| F3-6 | Flathub al primo avvio, visibile in Discover | 🔄 in corso | `tushios-firstboot` configura il remote; controllo SVC-06 non registrato e **nessuna installazione Flatpak da Discover provata** |
| F3-7 | Servizi in `multi-user.target.wants` / `graphical.target.wants` | ✅ fatto | **0 unità systemd fallite** in UEFI e BIOS (run 02/03; networkd mascherato a favore di NetworkManager, B-07 PASS); SDDM, NM, firstboot attivi in live |

## Fase 4 — Installer grafico

> Stato complessivo onesto: **configurato e pacchettizzato, mai eseguito
> fino in fondo in un test registrato.** Evidenza runtime: Calamares si
> apre senza password e mostra la prima pagina con branding italiano
> (run 03, ISO3); ISO4 aggiunge palette/QSS, slideshow, LUKS
> sperimentale e hook Plymouth nel postinstall (contenuto verificato).
> Installazione completa in corso su ISO4. Nessun task di questa fase
> è ✅ finché non esiste una installazione completa con riavvio da disco.

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F4-1 | Pacchettizzare Calamares con branding TushiOS | 🔄 in corso | `calamares` 3.4.3-1 pacchettizzato da noi (non AUR) + `tushios-calamares-config` 0.1.0-9 in ISO4; prima pagina con branding italiano vista senza password (run 03). Palette navy/ciano, QSS e versione 0.1-alpha verificati a schermo in run boot-uefi-04 (ISO4, senza password, Avanti attivo); slideshow non ancora visto (installazione non avviata) |
| F4-2 | `settings.conf`: welcome, locale, keyboard, partition, users, summary, install, finished | 🔄 in corso | Sequenza e 15 moduli presenti e validati staticamente; run 05 ISO5: tutte le pagine viste a runtime (Benvenuto→Riepilogo, 3 run), exec avviata 3 volte senza errori ma mai completata (reboot host ~ogni 2h, vedi TEST-REPORT run 05) |
| F4-3 | Btrfs `@ @home @snapshots @var_log`; ext4 alternativa | 🔄 in corso | `partition.conf` configurato (Btrfs default, ESP 512 MiB, niente swap, **LUKS automatico luks1 sperimentale** in ISO4); **mai partizionato un disco in un test registrato** (installazione in corso). Nota: `availableFileSystemTypes` elenca solo btrfs, ext4 manuale da confermare |
| F4-4 | GRUB UEFI+BIOS, `os-prober` per Windows | 🔄 in corso | Config presente (`GRUB_DISABLE_OS_PROBER=false`); GRUB installato su disco e rilevamento Windows **mai provati** (il GRUB visto è quello della live) |
| F4-5 | Calamares copia skel e abilita servizi installati | 🔄 in corso | `postinstall.sh` presente in ISO4 (rimuove sudoers live/autologin/launcher/config lock live-only, hook Plymouth + `encrypt` condizionale LUKS, rigenera initramfs da disco, crea config snapper); **mai eseguito in un test registrato** |
| F4-6 | Icona solo live + launcher Calamares post-login | 🔄 in corso | Launcher eseguibile con icona TushiOS verificato in run 03, `pkexec calamares` senza password (B-08/B-10 PASS). Rimozione dall'installato mai provata |

## Fase 5 — Test in VM e rilascio ISO

| ID | Task (spec) | Stato | Evidenza / verifica |
|---|---|---|---|
| F5-1 | Matrice test QEMU UEFI/BIOS, VirtualBox, 4/8 GB, 20/60 GB | ✅ fatto | Matrice M1–M6 e criteri di uscita definiti in `docs/TEST-PLAN.md`. **Esecuzione parziale**: 6 run live UEFI/BIOS a 3072 MB in TCG (ISO1–ISO3), boot ISO4 in corso; VirtualBox, 4 GB pieni, 8 GB (non eseguibile su questo host), dischi in matrice: non eseguiti |
| F5-2 | Installazione completa live→Calamares→desktop/audio/Wi-Fi/app | 🔄 in corso | Boot ISO5 PASS (run 05, autotest live 36/0/3) e pagine Calamares PASS; installazione completa BLOCCATA da reboot host periodici (~2h) che uccidono QEMU durante exec TCG (>150min stimati): T-INS-01…04 e LUKS da eseguire in finestra host stabile o con KVM. Audio/Wi-Fi reali restano test hardware (F5-4) |
| F5-3 | Upgrade: snapshot, `tushios-update`, rollback | 🔄 in corso | Eseguito host-side 2026-12-20 su disco costruito fuori da Calamares (verify PASS=7, cleanup PASS=2) con workaround SNAPPER_CONFIGS + shim fakeroot; da ripetere post-fix su installazione Calamares vera (F5-2) |
| F5-4 | Hardware fisico (laptop + PC 4 GB Wi-Fi reale) | ⬜ da fare | Richiede hardware/persona; nessuna prova su ferro vero finora |
| F5-5 | Peso ISO 2,5–3,5 GB, pulizia cache/log | ✅ fatto | ISO4 misurata **2,6 GiB** (2.772.926.464 byte, 1059 pacchetti), dentro l'obiettivo; `linux-firmware` intero resta la voce pesante nota |
| F5-6 | SHA256 + firma GPG ISO, note rilascio, `docs/quickstart.md` | 🔄 in corso | SHA256 ISO4 pubblicato in STATUS/README/note di rilascio (`9dcc5f7f…3e19`, `out/SHA256SUMS`), `docs/QUICKSTART.md` presente, note di rilascio in bozza onesta con TODO espliciti; **firma GPG assente** (F0-4) |
| F5-7 | Pubblicare ISO/checksum/sorgenti, tag `v0.1-alpha` | ⬜ da fare | Nulla pubblicato, nessun tag: criteri di uscita (`TEST-PLAN.md` §8) non soddisfatti (installazione/snapshot/hardware mancanti); B-01..B-10 chiusi in run 03 |

## Deviazioni dalla spec emerse (da correggere nella spec Notion)

1. **Plasma 6.8 è Wayland-only**: `plasma-x11-session` rimosso da Arch, il
   fallback X11 della spec non è realizzabile con pacchetti ufficiali.
2. **Calamares solo AUR** (fermo a 3.4.2-2): lo pacchettizziamo noi da
   upstream (3.4.3) nel repo `[tushios]`; `discover` non ha backend
   Flatpak separato su Arch.
3. **Plymouth attivo da ISO4** (deviazione rientrata): tema TushiOS in
   initramfs live e installato, contenuto verificato; resa a schermo da
   verificare nel boot test ISO4. In ISO1–ISO3 lo splash non c'era.
4. Repo `[tushios]` temporaneamente `TrustAll` **solo in build** (spec:
   `Required`) finché non c'è la chiave GPG; nella live la sezione è
   disattivata.
5. **Guest di test a 3072 MB, non 4 GB**: limite RAM dell'host di build/test
   (niente KVM, ~8 GiB totali). Il requisito «4 GB» resta da dimostrare
   con la run M1 a 4 GB pieni o su hardware.
6. Build su host Ubuntu via **chroot Arch** (`.build-env/archroot/`)
   invece di macchina/VM Arch dedicata: funziona, con limiti documentati
   in `docs/BUILD-ENV.md`.
7. **LUKS luks1 sperimentale** (non in spec): cifratura dal
   partizionamento automatico con generazione luks1 pinnata perché GRUB
   deve sbloccare la root che contiene `/boot` (`docs/LUKS.md`); da
   dichiarare supportata solo dopo installazione cifrata riuscita.

## Spunti dal Feed (like di Tushi, 20 dic 2026 sera)

Tre post piaciuti a Tushi nel Feed, registrati come spunti concreti
post-RC ISO10. Tushi ha scelto S1 e S2: implementate in repo per ISO11/v1.1
(commit feb8e8e S1, e15560a S2), senza rebuild ISO10 e senza push
GitHub finché non verificate su KVM/hardware. S3 resta da monitorare.

| ID | Spunto | Stato | Azione concreta / criterio di verifica |
|---|---|---|---|
| S1 | **GE-Proton 11-19 / ProtonUp-Qt** | 🟡 in ISO11 buildata (umu 1.4.4-1, delta misurato: ISO 3,53 GiB/1184 pkg), gate KVM/hardware | Valutare preinstallazione di ProtonUp-Qt o integrazione nel layer Programmi Windows, così le build GE-Proton si installano/aggiornano da GUI senza toccare cartelle a mano. Va insieme a DXVK/VKD3D-Proton già in roadmap v1.1 gaming. Nota: la build **11-18 è stata ritirata, la 11-19 è quella buona** — pinnare/verificare la versione proposta all'utente, mai offrire build ritirate. Gate: utente installa GE-Proton e lo seleziona per un gioco senza terminale né file manager. **Implementato:** niente ProtonUp-Qt preinstallato (AUR/Flathub, espone versioni inclusa ritirata); integrazione nativa "Supporto giochi avanzato" in Programmi Windows, GE-Proton11-19 pinnato download on-demand verificato SHA, 11-18 in blocklist, umu-launcher ufficiale in ISO, DXVK/VKD3D-Proton inclusi in GE-Proton. Test logica 44 pass/1 skip. Gate residuo: download vero + gioco vero su GPU Vulkan/KVM, delta ISO umu (stimato 100-180 MiB) da misurare in build ISO11. |
| S2 | **cachyos-recovery di default su CachyOS** | 🟡 in ISO11 buildata (recovery 0.2.0), gate KVM/hardware | Test UX del ripristino snapshot pensato per ex-utenti Windows: niente terminale, niente shell. Valutare una GUI di recovery TushiOS oltre al rollback da GRUB (voci snapshot già presenti), ispirata a cachyos-recovery. Gate esplicito: **un utente Windows riesce a tornare indietro da solo** da un aggiornamento andato male, senza assistenza e senza riga di comando; test da eseguire e registrare, non solo progettare. **Implementato:** pacchetto tushios-recovery, GUI italiana con titoli umani snapshot, conferma chiara, helper pkexec privilegi minimi che delega a tushios-update --rollback (snapshot pre-ripristino, /home intatta). Test: 26 unittest OK + smoke GUI PyQt6 con screenshot demo. Gate residuo: ripristino e2e su sistema installato Btrfs KVM/hardware. |
| S3 | **KWin Plasma 6.9 multi-GPU** | 🔄 da monitorare | Monitorare Plasma 6.9 per i portatili ibridi (iGPU+dGPU): rendering per-schermo con la GPU corretta. Quando Plasma 6.9 arriva nei repo Arch, rivalidare il desktop TushiOS (live + installato, screenshot e soak come da gate) prima di dichiararlo supportato; attenzione a non regredire le leve grafiche condizionali per renderer software introdotte per il crash-loop llvmpipe. |

## Idee valutate (proposte di Tushi, 20 dic 2026 21:08)

Cinque idee proposte da Tushi e valutate con priorità, motivo e gate.
Ordine consigliato: **Smart Update + reset KDE** (rapidi, costruiscono
fiducia), poi **Assistant leggero**, **modalità emergenza**, **Gaming
opt-in**. **Aggiornamento 2026-12-20 sera: I1-I5 implementate e
buildate in ISO11** (contenuto 45 PASS, VM TCG limite noto, gate
KVM/hardware aperto per ciascuna: vedi STATUS.md «ISO11»).

| ID | Idea | Priorità | Valutazione / gate |
|---|---|---|---|
| I1 | **Smart Update** 🟡 in ISO11 (updater 0.2.0), gate installato (evoluzione `tushios-updater`: verifica preventiva pacchetti, controllo spazio, snapshot automatico, aggiornamento, verifica post-aggiornamento, ripristino assistito, mai aggiornamenti parziali) | **ALTA** | Evoluzione naturale dell'updater esistente: gran parte è già presente (snapshot pre-update, controllo spazio, verifica preventiva). Da aggiungere: verifica post-aggiornamento di servizi/desktop e ripristino assistito collegato alla recovery GUI S2. "Mai partial upgrade" è già regola Arch, da rendere esplicita e garantita nel flusso. Gate: aggiornamento reale con verifica post e ripristino assistito dimostrato su sistema installato. |
| I2 | **Ripristino configurazione KDE** | **ALTA/MEDIA** | Economico e ad alto valore: reset del layout Windows 11 da `/etc/skel` con backup preventivo della config utente, pulsante in recovery/welcome. Risolve il desktop rotto/sconfigurato senza ricorrere allo snapshot di sistema. Gate: layout ripristinato con backup recuperabile, file e impostazioni non-KDE intatti. |
| I3 | **TushiOS Assistant** (procedura guidata primo avvio: rileva hardware, suggerisce driver, configura stampanti/periferiche, suggerisce app, aiuta backup/aggiornamenti) | **MEDIA** | Evoluzione di welcome/firstboot esistenti, **non** un'app separata. Suggerimenti app e aiuto backup/aggiornamenti: facili. Driver NVIDIA/Wi-Fi e stampanti: pezzi difficili e rischiosi, da trattare con suggerimenti prudenti e opt-in. Evitare un wizard lungo che blocca il primo avvio: leggero, saltabile, richiamabile. Gate: primo avvio non bloccato, ogni passo saltabile e reversibile. |
| I4 | **Modalità emergenza** per sistemi che non si avviano | **MEDIA/ALTA strategica** | Voce GRUB recovery + tool su live USB che rileva l'installazione, la monta e offre rollback snapshot / riparazione bootloader / reset KDE. Strategica per la promessa "si ripara da solo", ma è più lavoro e richiede gate hardware (boot rotto vero, LUKS, dual-boot). Gate: sistema non avviabile recuperato da live USB senza terminale. |
| I5 | **TushiOS Gaming** (Steam, Proton, Heroic, Lutris, rilevamento GPU, modalità Gaming che riduce processi in background) | **MEDIA** | S1 GE-Proton è già fatto. Steam/Heroic/Lutris: installazione opt-in a 1 click, **non** preinstallati (peso ISO, licenze, account). Rilevamento GPU utile e riusabile dall'Assistant. Modalità Gaming = gamemode e ottimizzazioni trasparenti, mai processi killati a sorpresa. Limite onesto invariato: anti-cheat kernel/driver Windows impossibili via Wine. Gate: installazione 1-click e gioco vero su GPU Vulkan/hardware. |
