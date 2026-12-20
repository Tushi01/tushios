# TushiOS

**Linux con un desktop che riconosci già.** TushiOS è una distribuzione
basata su [Arch Linux](https://archlinux.org/) con desktop
[KDE Plasma](https://kde.org/plasma-desktop/) configurato come Windows 11:
barra in basso centrata, menu Start, icone e finestre dove te le aspetti.
È pensata per chi passa da Windows a Linux — anche su un PC con 4 GB di RAM —
e vuole usare il computer senza imparare il terminale.

> ⚠️ **Stato: v0.1-alpha in sviluppo, non ancora rilasciata** (aggiornato
> al 2026-12-20). La live è verificata: la terza ISO si avvia in QEMU su
> UEFI e BIOS fino al desktop completo stile Windows 11 (autotest in VM
> 36 PASS / 0 FAIL, bug B-01..B-10 chiusi), la quarta ISO ha superato
> il boot test UEFI completo (Plymouth, desktop, Preferiti nel menu
> Start, Calamares, autotest 36 PASS / 0 FAIL / 3 WARN) e la quinta ISO
> (ISO5) ha superato **boot live UEFI e pagine Calamares** fino al
> Riepilogo — ma la sua **esecuzione dell'installer è rimasta bloccata
> dai reboot dell'host di test e non è mai stata completata**. Un
> sistema installato costruito host-side (fuori da Calamares) ha
> bootato da disco con autotest finale **49 PASS** e rollback riuscito
> solo con workaround dichiarati: evidenza sull'installato, non
> sull'installer. La sesta ISO (ISO6) — fix di quei bug, updater
> 0.1.3-2, welcome pkgrel7 con backup kup, calamares-config pkgrel13,
> firstboot con retry — è stata provata in VM: **sistema PASS**
> (installato host-side, autotest 46 PASS, snapper senza workaround)
> ma **GUI live crashata** (desktop mai raggiunto: coredump ksplash e
> segfault del greeter SDDM sul percorso OpenGL/Mesa llvmpipe in
> emulazione). La bisezione ha dimostrato il fix in guest — greeter e
> ksplash in rendering **software**, CPU del greeter 183% → 1,5%,
> controllo ISO5 PASS — e la settima ISO (ISO7) lo contiene. L'ottava
> ISO (ISO8, 2,6 GiB, 1074 pacchetti) ha però mostrato la sessione
> live **instabile** in VM (desktop raggiunto 1 volta su 6 login):
> il discriminante su sistema installato ha isolato la leva
> `glfinish,triple` per il renderer software, con desktop visibile
> **PASS 2/2** a fresh boot. La **nona ISO (ISO9) è la release
> candidate** con quella leva: build lanciata, **validazione live
> pendente** — finché non è registrata con evidenze, non dichiariamo
> alcun boot live ISO9. **Wine/programmi Windows sono
> integrati in ISO10** (buildata 2026-12-20 sera, 1103 pacchetti,
> 2,87 GiB): doppio click su `.exe`/`.msi`, icona nel menu Start,
> disinstallazione grafica; boot VM ISO10 e installer Windows veri
> non ancora dimostrati (limite live in emulazione TCG, vedi stato).
> **Nessuna ISO è stata pubblicata**: non c'è ancora nulla da scaricare,
> e installazione end-to-end da Calamares, LUKS, dual boot e hardware
> fisico non sono **mai** stati dimostrati. Stato reale e dettagli in
> [`docs/STATUS.md`](docs/STATUS.md) e nelle
> [note di rilascio](docs/RELEASE-NOTES-v0.1.md). Non installarla come
> unico sistema su un PC con dati importanti senza un backup completo.

![Desktop live di TushiOS (ISO4): barra centrata in basso, sfondo e icona installer](docs/test-evidence/boot-uefi-04/shot-desktop.png)

![Menu Start di TushiOS (ISO4) con Preferiti, aperto dal desktop live](docs/test-evidence/boot-uefi-04/shot-start-preferiti.png)

![Installer Calamares di TushiOS (ISO4), prima pagina con branding italiano](docs/test-evidence/boot-uefi-04/shot-calamares.png)

*Screenshot veri della sessione live di **ISO4** (boot test UEFI in
QEMU, evidenze in `docs/test-evidence/boot-uefi-04/`), non mockup:
desktop, menu Start con Preferiti e prima pagina dell'installer.
Screenshot della live **ISO5** sono in
`docs/test-evidence/boot-uefi-05/`; di **ISO6** esistono solo
screenshot GRUB/Plymouth/diagnostica e di bisezione (greeter/sessione
su installato host-side) in `docs/test-evidence/boot-uefi-06/` — il
desktop live ISO6 non è mai stato raggiunto per il crash GUI — e
**nessuno screenshot live ISO9/ISO10 esiste** (desktop live in
emulazione TCG mai visibile, limite documentato): quelli qui
sopra restano dichiarati ISO4.*

## Perché TushiOS

Arch Linux è un'ottima base — pacchetti aggiornati, documentazione
eccellente — ma di serie si installa e si configura da riga di comando.
TushiOS aggiunge quello che manca a chi arriva da Windows:

- **Desktop familiare**: KDE Plasma con barra centrata in basso, menu Start
  (widget Kickoff integrato in Plasma), angoli arrotondati, tema e icone
  liberi (Breeze, Papirus, font Inter). Nessuna risorsa Microsoft: l'aspetto
  è *ispirato* a Windows 11, non copiato.
- **Zero terminale per l'uso normale**: installare app, aggiornare il
  sistema e cambiare le impostazioni di base si fa da interfaccia grafica.
  Il terminale resta disponibile per chi vuole imparare: sotto il cofano è
  Arch, con `pacman` e l'[Arch Wiki](https://wiki.archlinux.org/) come su
  qualsiasi Arch.
- **Aggiornamenti con rete di sicurezza**: kernel `linux-lts`, snapshot
  Btrfs automatici prima e dopo ogni aggiornamento (`snapper` + `snap-pac`)
  e rollback dal menu di avvio GRUB (`grub-btrfs`) se qualcosa va storto.
  Mai aggiornamenti parziali, mai aggiornamenti forzati: decide l'utente
  quando aggiornare, dal pulsante **«Aggiorna TushiOS»**.
- **Software pronto**: Firefox, LibreOffice (salva di default in `.docx`,
  `.xlsx`, `.pptx`), VLC con i suoi codec, GIMP, e Discover con Flatpak e
  Flathub già configurato per installare altre app.
- **Leggera**: `zram` attivo di serie, effetti moderati, niente servizi
  inutili in background. L'obiettivo dichiarato è funzionare bene con
  4 GB di RAM — obiettivo da confermare: le run finora sono a 3072 MB di RAM guest, vedi stato qui sotto.
- **Sicurezza di base senza pensieri**: firewall `ufw` attivo di serie
  (connessioni in entrata bloccate, in uscita libere), gestibile da
  interfaccia grafica con Gufw.
- **Italiano di serie**: lingua, tastiera e fuso orario italiani già
  impostati; l'installer permette comunque di cambiarli.

### Cosa TushiOS non è (v0.1-alpha)

- Non è un clone di Windows. Da ISO10 esegue molti programmi
  `.exe` di Windows via Wine (doppio click su `.exe`/`.msi`, icona
  nel menu Start, disinstallazione grafica), senza emulazione;
  non tutti funzionano (anti-cheat kernel e driver Windows no) e
  l'e2e con installer veri in VM è ancora da dimostrare.
- Non è pensata per il gaming competitivo con anti-cheat che rifiuta Linux.
- Non offre supporto aziendale o certificazioni.
- Ha un solo desktop (KDE Plasma, sessione Wayland) e un solo bootloader
  (GRUB, UEFI e BIOS legacy).

## Requisiti

### Per provare e installare TushiOS

| Componente | Minimo | Consigliato |
|---|---|---|
| Processore | x86_64 (64 bit) | x86_64 recente |
| RAM | 4 GB (con zram attivo) | 8 GB |
| Disco | 20 GB liberi | 60 GB, meglio SSD |
| Firmware | UEFI o BIOS legacy | UEFI |
| Grafica | GPU con driver open (Intel, AMD, NVIDIA recenti) | — |
| Per la live | Chiavetta USB da almeno 8 GB | USB 3 |

L'ultima ISO buildata e verificata nel contenuto (ISO8, interna)
pesa **2,6 GiB** (2.789.687.296 byte, 1074 pacchetti nel live,
SHA256 `4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`),
dentro l'obiettivo 2,5–3,5 GB della spec; la RC ISO9 è in build e
non è ancora validata in VM. I driver NVIDIA proprietari **non** sono inclusi: di serie
si usa il driver open; la finestra di benvenuto spiega come installare
`nvidia-open-lts` se serve (vedi [`docs/FAQ.md`](docs/FAQ.md)).

### Per buildare la ISO da sorgente

- Una macchina **Arch Linux** (fisica o VM) con `archiso`, `base-devel`,
  `git`, `gnupg` e, per i test in VM, `qemu-full` ed `edk2-ovmf`.
- Almeno ~15 GB di disco libero per workdir e ISO, e permessi sudo
  (`mkarchiso` richiede root).
- Su host non-Arch (es. Ubuntu) la build gira in un chroot Arch dedicato
  in `.build-env/archroot/` — vedi
  [`scripts/README.md`](scripts/README.md#host-non-arch-il-chroot-build-envarchroot).

## Provare la live (senza installare niente)

La sessione live gira dalla chiavetta USB e **non tocca il disco**: è il
modo giusto per verificare che Wi-Fi, audio, schermo e tastiera funzionino
sul tuo PC prima di decidere.

1. Scarica la ISO e il file `.sha256` dalla pagina di rilascio
   *(link da aggiungere alla pubblicazione della v0.1-alpha)* e verifica
   l'integrità: su Linux `sha256sum -c tushios-*.iso.sha256`, su Windows
   confronta l'hash con `Get-FileHash` in PowerShell.
2. Scrivi la ISO su una chiavetta USB (attenzione: il contenuto della
   chiavetta viene cancellato). Strumenti noti: [Ventoy](https://www.ventoy.net/)
   (copi la ISO e basta), [balenaEtcher](https://etcher.balena.io/), oppure
   Rufus in modalità **DD**.
3. Riavvia il PC e apri il menu di avvio (di solito `F12`, `F8`, `Esc` o
   `F2` all'accensione, dipende dal produttore), poi scegli la chiavetta
   USB. Se il PC rifiuta l'avvio, potrebbe servire disattivare il
   *Secure Boot* nelle impostazioni UEFI: la v0.1-alpha non è firmata per
   Secure Boot.
4. Arrivi direttamente al desktop, senza password (utente live `tushios`).
   Apri Firefox, connettiti al Wi-Fi dall'icona di rete in basso a destra,
   prova audio e video. Nulla di quello che fai in live viene salvato al
   riavvio.

### Provare in macchina virtuale (QEMU)

Per provare la ISO buildata in locale senza chiavetta, dalla radice del
repository (serve `qemu-system-x86_64` e, per UEFI, OVMF):

```bash
scripts/test-vm.sh                          # QEMU UEFI, 4 GiB, disco 20 GiB
scripts/test-vm.sh --bios --ram 8 --disk 60 # variante BIOS / 8 GiB / 60 GiB
```

Il comando QEMU manuale esatto usato nelle run di test (UEFI, 4 GB,
2 vCPU, disco qcow2 da 20 GiB) è in
[`docs/QEMU-HOST.md`](docs/QEMU-HOST.md) §4; in breve:

```sh
qemu-img create -f qcow2 disk.qcow2 20G   # una tantum
cp /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/OVMF_VARS.fd
nice -n 10 qemu-system-x86_64 \
  -machine q35 -accel tcg,thread=multi,tb-size=512 -cpu max -smp 2 -m 4096 \
  -display none -vga std \
  -monitor unix:/tmp/tushios-monitor.sock,server,nowait \
  -serial file:/tmp/tushios-serial.log \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0,romfile= \
  -device qemu-xhci -device usb-tablet -rtc base=utc -no-reboot \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file=/tmp/OVMF_VARS.fd \
  -drive file=out/tushios-2026.12.20-x86_64.iso,format=raw,media=cdrom,readonly=on,if=ide,index=2 \
  -drive file=disk.qcow2,format=qcow2,if=virtio \
  -boot order=d,menu=on
```

È la configurazione headless dei test automatici (niente finestra:
screenshot via monitor QEMU). Per provarla a mano con una finestra,
togli `-display none` e le righe `-monitor`/`-serial`, e se hai KVM usa
`-accel kvm -cpu host` al posto di `-accel tcg,... -cpu max`: in
emulazione TCG senza KVM l'avvio al desktop richiede minuti e i tempi
**non** sono prestazioni reali. Per il BIOS togli le due righe
`if=pflash` (SeaBIOS è il default).

## Installare

Dalla live, fai doppio clic su **«Installa TushiOS»** sul desktop (o dal
pulsante nella finestra di benvenuto). L'installer grafico
[Calamares](https://calamares.io/) guida in pochi passi: lingua, tastiera,
disco, nome utente e password.

Prima di iniziare:

- **Fai un backup** dei dati importanti. L'installazione su un disco
  intero cancella tutto ciò che c'è sopra.
- Per il **dual boot con Windows**: prima riduci la partizione di Windows
  da *Gestione disco* di Windows stesso, lasciando spazio non allocato;
  poi in Calamares scegli di installare nello spazio libero. GRUB rileva
  Windows e lo aggiunge al menu di avvio (`os-prober`). Dettagli e rischi
  onesti in [`docs/FAQ.md`](docs/FAQ.md#posso-tenere-windows-e-tushios-sullo-stesso-pc-dual-boot).
- Il partizionamento consigliato è **Btrfs** con subvolumi
  (`@`, `@home`, `@snapshots`, `@var_log`): è quello che abilita snapshot
  e rollback degli aggiornamenti. Lo swap è gestito da zram, senza
  partizione dedicata.
- La cifratura del disco (**LUKS**) è disponibile nell'installer ma
  **sperimentale** in v0.1-alpha (generazione luks1, vedi
  [`docs/LUKS.md`](docs/LUKS.md)): se la attivi, conserva la passphrase,
  senza di essa i dati sono irrecuperabili.
- Scegli una **password vera**: serve per aggiornare il sistema e per le
  operazioni amministrative. Segnala da qualche parte: recuperarla è
  possibile ma non banale (vedi FAQ).

Al primo avvio del sistema installato si apre la finestra **«Benvenuto in
TushiOS»** con le azioni essenziali. Da lì in poi:
[`docs/QUICKSTART.md`](docs/QUICKSTART.md) — i primi 10 minuti per chi
arriva da Windows.

## Buildare da sorgente

Tutto il sistema è descritto da file versionati in questo repository: il
profilo archiso in `iso/`, i pacchetti TushiOS in `packages/`, gli script
in `scripts/`. Su Arch:

```bash
# Prerequisiti (una tantum)
sudo pacman -S archiso base-devel qemu-full edk2-ovmf gnupg git

git clone <url-del-repository> tushios
cd tushios

# 1. Pacchetti TushiOS (calamares, tushios-*) -> repo locale [tushios]
scripts/repo.sh

# 2. ISO dal profilo archiso (build.sh la lancia anche da solo se manca)
scripts/build.sh --clean

# 3. Test in QEMU: UEFI, 4 GiB di RAM, disco da 20 GiB (il minimo da spec)
scripts/test-vm.sh
scripts/test-vm.sh --bios --ram 8 --disk 60   # variante BIOS / 8 GiB / 60 GiB
```

La ISO finisce in `out/`. Per checksum, firma GPG e note di rilascio:
`scripts/release.sh` (non pubblica nulla da solo). Ogni script ha
`--help` e `--dry-run`; il dettaglio completo — incluso il chroot per host
non-Arch e la gestione della chiave GPG — è in
[`scripts/README.md`](scripts/README.md) e in
[`docs/BUILD-ENV.md`](docs/BUILD-ENV.md) (ambiente di build su host
non-Arch: setup, limiti e flusso offline verificati).

Note oneste sulla build:

- `calamares` non è nei repo ufficiali Arch: lo pacchettizziamo noi in
  `packages/calamares/` e finisce nel repo locale `[tushios]`. Se quel
  repo è incompleto, `build.sh` si ferma con un errore chiaro invece di
  produrre una ISO senza installer.
- La chiave privata GPG di firma non sta mai nel repository: si genera con
  `scripts/gen-gpg-key.sh` e si custodisce fuori dal repo, con backup
  offline.

## Struttura del repository

```
tushios/
├── iso/            # Profilo archiso: profiledef.sh, packages.x86_64,
│                   # pacman.conf, airootfs/ (sistema live + /etc/skel)
├── packages/       # PKGBUILD: calamares, tushios-branding,
│                   # tushios-welcome, tushios-updater,
│                   # tushios-calamares-config
├── repo/           # Repo pacman locale [tushios] (pacchetti compilati,
│                   # non versionati)
├── scripts/        # build.sh, repo.sh, test-vm.sh, release.sh, ...
├── docs/           # Spec, pacchetti, roadmap, quickstart, FAQ, release
├── README.md
└── LICENSE         # GPL-3.0-or-later
```

Documenti utili: [`docs/QUICKSTART.md`](docs/QUICKSTART.md) (primi passi),
[`docs/FAQ.md`](docs/FAQ.md), [`docs/PACKAGES.md`](docs/PACKAGES.md)
(perché ogni pacchetto è nella ISO),
[`docs/ROADMAP-CHECKLIST.md`](docs/ROADMAP-CHECKLIST.md) (stato reale dei
lavori), [`docs/NOTION-SPEC.md`](docs/NOTION-SPEC.md) (specifica originale).

## Stato del progetto

Versione **v0.1-alpha, in sviluppo, non ancora rilasciata** (2026-12-20).
Il punto unico e aggiornato è [`docs/STATUS.md`](docs/STATUS.md); in
sintesi:

- ✅ **Verificato in QEMU** (emulazione TCG, guest 3072 MB): live
  UEFI e BIOS fino al **desktop completo** stile Windows 11 su ISO3
  (pannello centrato, menu Start, sfondo, icone, installer senza
  password; **autotest 36 PASS / 0 FAIL / 3 WARN**, bug B-01..B-10
  tutti PASS), **boot UEFI completo di ISO4** (Plymouth a schermo,
  desktop, Preferiti nel menu Start, Calamares, autotest
  36 PASS / 0 FAIL / 3 WARN, zero unità systemd fallite) e **boot
  live + pagine Calamares di ISO5** (run 05, autotest live 36/0/3,
  pagine fino al Riepilogo; exec bloccata dai reboot host, mai
  completata). Sistema installato costruito **host-side** fuori da
  Calamares: boot da disco, autotest finale **49 PASS / 1 FAIL /
  5 WARN / 3 SKIP**, snapshot/GRUB reali, update/rollback PASS **solo
  con workaround** per bug corretti in ISO6. **ISO6: sistema PASS,
  GUI live crash** — installato host-side autotest root **46 PASS /
  1 FAIL**, snapper senza workaround, firstboot/sicurezza PASS, ma
  live senza mai raggiungere il desktop (coredump ksplash, segfault
  greeter su Mesa llvmpipe, autotest live 33 PASS / 3 FAIL);
  **bisezione** con controllo ISO5 PASS e fix software
  greeter/ksplash dimostrato in guest (CPU greeter 183% → 1,5%).
  Rete, zram e italiano di serie funzionanti. Evidenze in
  [`docs/TEST-REPORT.md`](docs/TEST-REPORT.md) e `docs/test-evidence/`
  (boot ISO4 in `docs/test-evidence/boot-uefi-04/`, live ISO5 in
  `docs/test-evidence/boot-uefi-05/`, crash+bisezione ISO6 in
  `docs/test-evidence/boot-uefi-06/`; screenshot qui sopra dichiarati
  ISO4, nessuno desktop live ISO6, nessuno live ISO9 ancora).
- ⚠️ **ISO7/ISO8: greeter risolto, sessione live ancora instabile.**
  ISO7 contiene il fix greeter/ksplash software; ISO8 (1074
  pacchetti, SHA256 in testa) aggiunge `LP_NUM_THREADS=1` e
  lavapipe, ma in VM la sessione live è morta 5 volte su 6 login
  (welcome raggiunta 1/6). Il discriminante su installato ISO8 ha
  dichiarato la leva **`glfinish,triple`** (renderer software):
  desktop visibile **PASS 2/2** a fresh boot; `softpipe` scartata
  (schermo nero su virtio).
- 🔄 **RC ISO9 in build** con la leva `glfinish,triple` in repo:
  **validazione live pendente**, nessun boot ISO9 dichiarato.
  **Wine fuori da ISO9, dentro ISO10** dopo il gate.
- ⬜ **Mai testati**: esecuzione Calamares end-to-end, installazione
  e avvio LUKS, dual boot reale con Windows, hardware fisico, Wi-Fi
  reale, GPU NVIDIA, Secure Boot firmato (non supportato in
  v0.1-alpha), guest con 4 GB pieni e 8 GB, firma GPG, pubblicazione.

Tradotto: la live si avvia davvero e mostra il desktop promesso; il
resto è configurato e in verifica, non ancora dimostrato. Non
promettiamo niente che i test non abbiano ancora provato — le
[note di rilascio v0.1-alpha](docs/RELEASE-NOTES-v0.1.md) elencano
esplicitamente cosa è stato testato e cosa no.

## Licenza e crediti

TushiOS è distribuita sotto licenza **GPL-3.0-or-later** — vedi
[`LICENSE`](LICENSE). I singoli pacchetti inclusi nella ISO restano sotto
le rispettive licenze upstream.

TushiOS è costruita sul lavoro di altri, e lo diciamo volentieri:

- [Arch Linux](https://archlinux.org/) e lo strumento
  [archiso](https://wiki.archlinux.org/title/Archiso): base del sistema,
  pacchetti, [Arch Wiki](https://wiki.archlinux.org/).
- [KDE Plasma](https://kde.org/plasma-desktop/): desktop, widget, Discover.
- [Calamares](https://calamares.io/): installer grafico.
- Tema Breeze, icone [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme),
  font [Inter](https://rsms.me/inter/) e Noto, Kvantum: aspetto del desktop.
- [Flatpak](https://flatpak.org/) e [Flathub](https://flathub.org/):
  installazione delle applicazioni.
- `snapper`, `snap-pac`, `grub-btrfs`: snapshot e rollback.

Windows è un marchio dei rispettivi proprietari. TushiOS non è affiliata,
sponsorizzata né approvata da Microsoft, e non contiene loghi, font, sfondi
o icone Microsoft.
