# TushiOS

**Linux con un desktop che riconosci già.** TushiOS è una distribuzione
basata su [Arch Linux](https://archlinux.org/) con desktop
[KDE Plasma](https://kde.org/plasma-desktop/) configurato come Windows 11:
barra in basso centrata, menu Start, icone e finestre dove te le aspetti.
È pensata per chi passa da Windows a Linux — anche su un PC con 4 GB di RAM —
e vuole usare il computer senza imparare il terminale.

> ⚠️ **Stato: v0.1-alpha in sviluppo, non ancora rilasciata** (aggiornato
> al 2026-12-21). Ultima ISO: **ISO13**
> (`tushios-2026.12.20-230205-0679632-x86_64.iso`, 3,02 GiB, 1188
> pacchetti, SHA256
> `3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`):
> contenuto squashfs **59 PASS / 0 FAIL**, test unitari **271 PASS /
> 0 FAIL**. ISO13 nasce sopra ISO12, che corregge il login grafico
> (greeter SDDM Wayland: su ASUS X541U ibrido Intel+NVIDIA il greeter
> Xorg crashava, il desktop Plasma Wayland funzionava) e aggiunge
> identità visiva coerente, Control Center, boot sicuro con console
> di soccorso, profili prestazionali e Smart Update con cronologia.
> **NOT TESTED, dichiarati**: desktop live ISO13 in VM (emulazione
> TCG: Plymouth PASS, poi nero, limite llvmpipe noto), boot live su
> hardware fisico (gate sul laptop di riferimento), installazione
> Calamares end-to-end, LUKS, dual boot, firma GPG. Matrice release:
> PASS 3 / WARN 1 / NOT TESTED 39 su 43, senza PASS ereditati.
> **Nessuna ISO è pubblicata** per il download pubblico. Storia
> ISO3–ISO12 e dettagli in [`docs/STATUS.md`](docs/STATUS.md),
> [`docs/TEST-REPORT.md`](docs/TEST-REPORT.md) e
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
**nessuno screenshot live ISO9–ISO13 esiste** (desktop live in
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

L'ultima ISO buildata e verificata nel contenuto (ISO13, interna)
pesa **3,02 GiB** (3.246.342.144 byte, 1188 pacchetti nel live,
SHA256 `3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`),
dentro l'obiettivo 2,5–3,5 GB della spec; desktop live in VM e su
hardware fisico restano NOT TESTED (vedi Stato). I driver NVIDIA proprietari **non** sono inclusi: di serie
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

Versione **v0.1-alpha, in sviluppo, non ancora rilasciata** (2026-12-21, ISO13).
Il punto unico e aggiornato è [`docs/STATUS.md`](docs/STATUS.md); in
sintesi:

- ✅ **PASS**: contenuto ISO13 (59/59), test unitari (271 PASS),
  Plymouth in VM UEFI, greeter Wayland presente (verifica statica),
  storia verificata ISO3–ISO5 (desktop live QEMU, autotest 36 PASS,
  pagine Calamares fino al Riepilogo) e sistema installato host-side
  (boot da disco, snapshot/rollback). Evidenze in
  [`docs/TEST-REPORT.md`](docs/TEST-REPORT.md).
- ⚠️ **Limite noto**: desktop live in emulazione TCG mai visibile
  da ISO9 a ISO13 (renderer software llvmpipe); non è prova sul
  ferro vero, dove il desktop Plasma Wayland è stato avviato a mano
  su ASUS X541U e il greeter Xorg era la causa del blocco (fix
  ISO12/ISO13).
- ⬜ **NOT TESTED**: boot live ISO13 su hardware fisico,
  esecuzione Calamares end-to-end, LUKS, dual boot reale con
  Windows, Wi-Fi/GPU reali, Secure Boot firmato, firma GPG
  (vedi [`docs/GPG-SIGNING.md`](docs/GPG-SIGNING.md)), pubblicazione.

Tradotto: la distro esiste ed è verificata nel contenuto; il resto
è configurato e in verifica, non ancora dimostrato. Non
promettiamo niente che i test non abbiano ancora provato.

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
