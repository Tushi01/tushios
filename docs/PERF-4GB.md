# TushiOS — Performance su PC con 4 GB di RAM (workstream H4)

Analisi statica del profilo (niente build/QEMU in questo workstream),
2026-12-19; §4 riscritta 2026-12-20 dopo l'audit KWin statico
(commit `ebb799e`): metà del vecchio kwinrc skel era legacy
Plasma 5/X11, ignorata da Plasma 6.8. Riferimenti: spec
`docs/NOTION-SPEC.md` §"4 GB di RAM e prestazioni" e §"Peso della
ISO", `docs/PACKAGES.md`, evidenza boot
`docs/test-evidence/boot-uefi-02/` (guest 3 GB, TCG), test plan
`docs/TEST-PLAN.md` §6 (T-PERF-01…06).

Principio guida: **effetti leggeri ma belli, niente desktop spoglio**.
L'utente che arriva da Windows 11 deve vedere pannello con blur, menu
Start, overview e animazioni fluide; il risparmio si fa dove non si
vede (servizi in background, indicizzazione, fill-rate GPU, I/O disco).

## 1. Baseline misurata (unico dato reale, con caveat)

Run `boot-uefi-02`, live da ISO, guest **3072 MB**, TCG (emulazione,
tempi CPU non rappresentativi), welcome aperta + Konsole:

| Misura | Valore | Fonte |
|---|---|---|
| RAM usata a riposo | **1238 MiB** | autotest PERF-01 (`free`) |
| RAM disponibile | 1655 MiB su 2893 MiB totali | idem |
| zram | 1446 MiB (= RAM/2), zstd, priorità 100 | autotest PERF-02 |
| Boot systemd | 26,6 s kernel + 3 min 3,6 s userspace | autotest BOOT-06, **TCG: non confrontabile** con hardware reale o KVM |
| Peso ISO | **2,6 GB** (squashfs 2,45 GB, initramfs 222 MB) | `out/tushios-2026.12.19-x86_64.iso` |

Caveat sulla RAM: in quella run plasmashell era affetta dal bug B-01
(shell non caricata, ~1 core CPU) — la cifra RAM resta indicativa
(welcome+Konsole aperti la gonfiano, pannello assente la sgonfia),
non è ancora la baseline "desktop sano". Va rimisurata dopo il fix
B-01 (commit `25d3f5a`) con i criteri di §9.

## 2. RAM idle attesa su 4 GB (stima, da verificare)

Ordini di grandezza per Plasma 6 su sistema installato, desktop
caricato, welcome chiusa, nessun browser. **Stime, non misure.**

| Componente | RAM circa |
|---|---|
| Kernel + systemd + journald + udev | 180–260 MB |
| NetworkManager, bluetooth, timesyncd, ufw (oneshot, nessun demone), grub-btrfsd/inotifywait | 40–70 MB |
| SDDM (demone; il greeter Xorg esce dopo il login) | 20–40 MB |
| PipeWire + WirePlumber + pipewire-pulse | 40–70 MB |
| kwin_wayland (compositore, texture pannello/wallpaper) | 150–280 MB |
| plasmashell (pannello, tray, kickoff, icontasks, orologio) | 220–380 MB |
| kactivitymanagerd, kwalletd, xdg-desktop-portal-kde, agenti vari | 60–120 MB |
| **Totale usato atteso** | **≈ 0,75–1,2 GB** |

Su 4 GB (MemTotal reale ~3,7–3,9 GB dopo GPU integrata che si
riserva 256–512 MB — attenzione: su molti PC 4 GB la RAM visibile è
già ridotta) restano **~2,6–3,0 GB available**, più 2 GB di zram.
Carico tipo neofita (T-PERF-03: Firefox 5 schede ~0,8–1,4 GB,
LibreOffice Writer ~250–400 MB, VLC 1080p ~200–350 MB) sta in RAM
con zram che assorbe i picchi: è il profilo per cui la spec chiede
zram, e i numeri tornano. Il nemico non è l'idle, sono i processi
in background che rubano CPU/I/O (§3–§7) e il thrashing se si
aggiunge swap su disco lento (non farlo: solo zram).

## 3. Servizi abilitati e loro costo

Da `iso/airootfs/etc/systemd/` (symlink wants + preset):

| Servizio | Costo a riposo | Giudizio |
|---|---|---|
| `sddm` | demone piccolo; greeter Xorg solo alla schermata di login | OK, è la scelta di spec |
| `NetworkManager` | ~15–25 MB, wakeup rari | OK, indispensabile GUI |
| `bluetooth` | ~5 MB; senza adattatore resta inactive (visto in autotest SVC-04 WARN) | OK |
| `ufw` | oneshot: carica regole e esce, nessun demone | OK, gratis |
| `flatpak-system-helper` | attivato via D-Bus, esce da solo da inattivo | OK (vedi §5) |
| `grub-btrfsd` | `inotifywait` su `/.snapshots`, ~2 MB, zero CPU finché non cambia uno snapshot | OK; il costo è a valle (§6) |
| `systemd-timesyncd` | ~3 MB | OK |
| `cups.socket` | solo socket: cupsd parte alla prima stampa | OK, modello giusto |
| `tushios-firstboot` / `tushios-flathub` / `tushios-reflector-live` | oneshot; flathub esce subito se il remote c'è, reflector-live solo in live (`ConditionKernelCommandLine=archisolabel`) | OK, niente costo a regime |
| Timer: `fstrim` (settimanale), `reflector` (settimanale), `snapper-cleanup`/`snapper-timeline` | vedi §6–§7 | snapper è l'unico da tarare |

Assenze che contano (già corrette, non reintrodurre): **niente
PackageKit** (escluso in PACKAGES.md: niente `packagekitd` che
controlla aggiornamenti in background e rischia update parziali su
Arch), **niente snapd**, niente telemetria, `systemd-networkd`
mascherato (niente doppio gestore rete), ModemManager e fwupd non
abilitati (partono via D-Bus solo se servono), Akonadi assente.
**Aggiornamento I2 (2026-12-19): oomd verificato e abilitato.** Su
Arch `systemd-oomd` **non** è attivo di default: il preset upstream
`90-systemd.preset` non lo elenca, `99-default.preset` di Arch è
`disable *` e Arch non applica i preset all'installazione. Abilitato
quindi esplicitamente: symlink in
`multi-user.target.wants/` in airootfs (live + copiato
nell'installato), `enable systemd-oomd.service` nel preset
`10-tushios.preset` (policy, da sola insufficiente su Arch),
`services-systemd.conf` e `systemctl enable` in postinstall. Il demone
da solo non monitora nulla: il postinstall scrive anche gli opt-in
`ManagedOOMSwap=kill` sulla root slice `-.slice` e
`ManagedOOMMemoryPressure=kill` (limite 50%) su `user.slice`, più
`oomd.conf.d/10-tushios.conf` con soglie 4 GB + zram
`SwapUsedLimit=85%`, `DefaultMemoryPressureLimit=50%`,
`DefaultMemoryPressureDurationSec=20s` (default upstream 90/60/30:
a zram quasi piena o PSI sopra il 50% per 20 s il desktop è già
inutilizzabile, meglio uccidere il cgroup peggiore che congelare
tutto) e `DefaultMemoryAccounting=true`. In live oomd parte ma senza
opt-in sulle slice (scritti solo nell'installato, fuori scope I2 per
airootfs) resta inerte salvo default upstream presenti: da verificare
in VM con `oomctl`. Su 4 GB un OOM killer proattivo evita il freeze
totale da thrashing meglio dell'OOM killer del kernel.
`earlyoom`/`nohang` solo se oomd si rivela inefficace: sono pacchetti
in più e fuori dallo scope di questo workstream.

**preload: no.** Legge il disco a ogni boot per precaricare in RAM
app "probabili": su HDD rallenta proprio l'avvio, consuma RAM che su
4 GB serve alle app vere, e con page cache + zram il beneficio è
minimo. systemd-readahead è stato rimosso upstream per gli stessi
motivi. Non aggiungere.

## 4. Effetti KWin e GPU debole

Config: `iso/airootfs/etc/skel/.config/kwinrc` (+ `breezerc`,
`kdeglobals`), ripulita in `ebb799e` (2026-12-20). **Correzione
rispetto alla prima stesura di questa sezione**: le leve citate in
H4 come applicate — `GLTextureFilter`, `WindowsBlockCompositing`,
`AnimationSpeed` — sono chiavi Plasma 5/X11 che KWin 6.8 ignora:
non hanno mai avuto effetto, né in VM né su hardware. Idem gli
effetti allora elencati come attivi `morphingpopups`,
`snaphelper`, `minimizeanimation`, `desktopgrid`, `contrast`:
in Plasma 6.8 non esistono più. Chi ritocca lo skel non li
reintroduca. Elenco completo delle chiavi morte rimosse:
`AnimationSpeed`, `GLCore`, `GLPreferBufferSwap`,
`GLTextureFilter`, `HiddenPreviews`, `OpenGLIsUnsafe`,
`WindowsBlockCompositing`, `XRenderSmoothScale`, gli ID effetto
con prefisso `kwin4_effect_`, `CornerRadius` in breezerc.

Leve reali in Plasma 6.8, stato attuale dello skel:

- `[Compositing] Backend=OpenGL`, `Enabled=true`,
  `AllowTearing=false`: sono le sole chiavi di compositing che
  contano. `AllowTearing=false` = vsync sempre, più sicuro su
  VM/GPU deboli, al prezzo di un possibile frame di latenza in
  più (stimato, non misurato).
- Effetti attivi (`[Plugins]`, ID senza prefisso): `blur`,
  `dialogparent`, `fade`, `scale`, `squash`, `slidingpopups`,
  `overview`, `zoom`. Sono trasformazioni/opacità composte:
  a riposo costano zero, in animazione poco (stimato; nessun
  frame-time misurato nelle evidenze). Overview e zoom restano:
  funzioni da prodotto (Task View, accessibilità), non vetrina.
  Spenti: wobblywindows, magiclamp, translucency, diminactive,
  dimscreen, login (login effect off da `ebb799e`) e gli altri
  effetti da vetrina elencati nel file.
- **Blur: è il costo reale principale.** `[Effect-blur]
  BlurStrength=4` (8 → 6 in H4, 6 → 4 in `ebb799e`),
  `NoiseStrength=0`. Pannello, menu Start/Kickoff e tooltip
  traslucidi ridisegnano il blur a ogni frame sotto finestre in
  movimento: su iGPU vera è fill-rate GPU, su renderer software
  (llvmpipe: VM senza virgl, o fallback su hardware senza
  driver GL) è CPU pura e continua finché qualcosa si muove
  sopra il pannello. Quanto costa in ms/frame a 4 vs spento:
  **da misurare** (nessun dato nelle evidenze; T-PERF-04 su
  hardware reale, §10). La leva successiva se T-PERF-04
  fallisce è abbassare ancora `BlurStrength` o
  `blurEnabled=false` via profilo che rileva RAM/GPU (spec:
  "script che rileva la RAM e propone il profilo"), workstream
  a parte, non a sorpresa in skel.
- `AnimationDurationFactor=0.7` in `kdeglobals` `[KDE]`: la
  leva vera sulla durata animazioni (l'`AnimationSpeed` di
  kwinrc è morta). Animazioni più brevi = meno frame composti
  e percezione di reattività; effetto percettivo stimato, non
  misurato.
- `BorderlessMaximizedWindows=true`: meno decorazione da
  ridisegnare a finestra massimizzata. `breezerc`:
  `RoundedCorners=true` (il vecchio `CornerRadius` era morto),
  ombre contenute (`ShadowSize=ShadowMedium`,
  `ShadowStrength=128`).
- Tema Plasma `default` (Breeze) in `plasmarc`: niente SVG di
  terze parti pesanti da rasterizzare a ogni ridisegno del
  pannello; tooltip con ritardo 0,7 s (niente anteprime con
  blur accidentali al passaggio sulla barra).

Compositing on/off: su Wayland KWin è il display server, non
esiste l'equivalente X11 "compositing spento = solo window
manager". `Enabled=false`/effetti off tolgono blur, ombre,
animazioni e overview: il desktop resta usabile ma perde
l'identità Win11 che la spec chiede (blur moderato, niente
desktop spoglio). Comportamento esatto di `Enabled=false` su
kwin_wayland 6.8: **da verificare in VM** (è uno dei test
discriminanti in `docs/test-evidence/FORENSIC-KWIN.md`); non
usarlo come "ottimizzazione" di default.

Renderer software QtQuick, misurato in VM TCG (ISO7,
`boot-uefi-07/` e `install-hostside-07/`):
`QT_QUICK_BACKEND=software` su greeter SDDM e ksplash ha portato
la CPU dal **169–183% (GL/llvmpipe) al 2,6–4,7%**, stabile e
senza segfault del greeter. Caveat: TCG, numeri assoluti non
trasferibili a hardware reale, ma il rapporto è il dato. La
stessa env **non è applicabile a kwin** (non è una scena
QtQuick, è compositing GL: resta su OpenGL/llvmpipe in VM) e
non è applicata a plasmashell, che resta GL: se un backend
software per plasmashell aiuti o peggiori su GPU deboli è
**da misurare**, non assunto. Contesto crash kwin/llvmpipe
ISO7: forense in `docs/test-evidence/FORENSIC-KWIN.md` — è un
problema di stabilità del percorso GL software, non una leva
di tuning performance, e che il blur lo inneschi è un'ipotesi
(H2) non dimostrata: non spegnere il blur "per il crash" senza
l'esito della bisezione.

Classificazione dei dati di questa sezione: **misurato in VM
TCG** = CPU greeter/ksplash software vs GL (sopra), RAM §1.
**Stimato** = costo ~zero a riposo degli effetti
trasformazione/opacità, fill-rate blur su iGPU vecchia
(HD 4000/5000, AMD pre-Vega) a 1080p, latenza da
`AllowTearing=false`, percezione da `AnimationDurationFactor`.
**Da verificare su hardware** = frame-time blur 4 vs off e
fluidità sotto carico tipo (T-PERF-04), comportamento
`Enabled=false`, backend software per plasmashell.

## 5. Baloo, Discover, Flatpak

- **Baloo**: spento di serie (`Indexing-Enabled=false`), come da
  spec. H4 aggiunge in `baloofilerc`: se l'utente lo riattiva,
  `only basic indexing=true` (solo nomi file, niente estrazione
  contenuti) e `folders[$e]=$HOME/` (solo Home, mai dischi esterni
  o la partizione Windows montata). Baloo acceso con contenuti è la
  classica causa di CPU/I/O continui post-installazione su HDD.
  La ricerca per nome in Dolphin/KRunner funziona anche da spento.
- **Discover**: nessun backend PackageKit (vedi §3): gestisce
  Flatpak + fwupd. Il costo in background è il **notifier**
  (`org.kde.discover.notifier`, autostart upstream del pacchetto
  `discover`): resta residente (~30–60 MB con Qt) e controlla
  periodicamente aggiornamenti Flatpak/fwupd (rete + CPU a raffiche,
  proprio mentre l'utente usa il PC). **Applicato in I1
  (2026-12-19)**: autostart mascherato in skel
  (`iso/airootfs/etc/skel/.config/autostart/org.kde.discover.notifier.desktop`
  con `Hidden=true`, override XDG standard rispettato da Plasma 6).
  Nome e contenuto verificati nel pacchetto in cache
  `discover-6.8.4-1`: `/etc/xdg/autostart/org.kde.discover.notifier.desktop`,
  `Exec=/usr/lib/DiscoverNotifier --check-delay 20`, `OnlyShowIn=KDE`.
  Gli aggiornamenti di sistema passano da `tushios-updater`, quindi
  il notifier copriva solo app Flatpak/fwupd: valore basso rispetto
  al costo su 4 GB. Discover resta avviabile a mano; cancellare il
  file in `~/.config/autostart/` riattiva il notifier. Da confermare
  in VM: nessun processo `DiscoverNotifier` dopo il login (§10).
- **flatpak-system-helper**: D-Bus, inattivo esce; costo trascurabile.
  Nessun `flatpak update` automatico in background: corretto così
  (spec: aggiornamenti consigliati, mai forzati; li fa l'updater).

## 6. Snapper timeline su disco lento

Timer abilitati ma condizionati (`ConditionPathExists` config root):
in live e su ext4 non girano. Su Btrfs installato, la config viene
copiata dal template upstream in `postinstall.sh` senza ritocchi:
`TIMELINE_CREATE=yes` con limiti default (orari 10, giornalieri 10,
settimanali 0… a seconda della versione snapper) e
`snapper-timeline.timer` upstream **orario**. Su HDD lento ogni
snapshot orario = scritture di metadati Btrfs + `grub-btrfsd` che
rigenera `grub.cfg` a ogni nuovo snapshot: raffiche di I/O/CPU ogni
ora, per sempre, su un PC che magari sta già swappando in zram.
Gli snapshot pre/post di `snap-pac` a ogni transazione pacman sono
invece il cuore della promessa di rollback: quelli non si toccano.

**Applicato in I2 (2026-12-19, `postinstall.sh`):** nella config
snapper generata limiti timeline bassi
`TIMELINE_LIMIT_HOURLY="5"`, `TIMELINE_LIMIT_DAILY="7"`,
`TIMELINE_LIMIT_WEEKLY="2"`, `TIMELINE_LIMIT_MONTHLY="0"`,
`TIMELINE_LIMIT_YEARLY="0"`, più `NUMBER_LIMIT="10"` /
`NUMBER_LIMIT_IMPORTANT="5"` per i pre/post snap-pac (default 50/10:
troppi da scansionare/pulire su HDD, 5 importanti = 5 aggiornamenti
di rollback). Drop-in `snapper-timeline.timer.d/10-tushios-daily.conf`
con `OnCalendar=daily`, `Persistent=true`,
`RandomizedDelaySec=30min` (snapshot di recupero dopo il boot spalmato,
non in faccia al login); cleanup con solo ritardo casuale; servizi
timeline/cleanup e `grub-btrfsd` con `Nice=10` +
`IOSchedulingClass=idle` (il `grub-mkconfig` figlio eredita le
priorità). Rigenerazione grub-btrfs: niente debounce upstream, la
frequenza la governa chi crea snapshot — timeline giornaliera = al
massimo una rigenerazione/giorno da timeline, quelle snap-pac
pre/post restano immediate di proposito (menu pronto se
l'aggiornamento rompe il boot); menu limitato con
`GRUB_BTRFS_LIMIT="15"`. Tradeoff esplicito: rollback "a un'ora fa" è
un lusso; rollback pre-aggiornamento + giornaliero copre i casi reali
del neofita senza martellare il disco. Anche `snapper-cleanup` con
molti snapshot su HDD è lento: meno snapshot = cleanup più leggero.

## 7. Reflector, font cache, thumbnailer

- **Reflector**: già giusto. In installato gira dal timer
  settimanale del pacchetto (non a ogni boot), in live una volta
  sola e best-effort. `--latest 20 --sort rate` scarica file di test
  da 20 mirror: qualche MB e secondi di rete una volta a settimana,
  accettabile. Non aumentare la frequenza.
- **Font cache**: `fc-cache` gira via trigger pacman all'installazione
  dei font; il rischio è il primo login che rigenera cache utente
  (fontconfig) e cache icone Papirus (grande) con CPU/I/O mentre il
  desktop si carica. Verificare in VM che `~/.cache/fontconfig` e la
  cache icone esistano già dopo il primo avvio senza picchi lunghi;
  se il primo login è lento, la leva è pre-generare le cache in
  immagine/firstboot (fuori scope H4), non togliere font.
- **Thumbnailer Dolphin**: **applicato in I1 (2026-12-19)**.
  `dolphinrc` abilitava una lista lunga di plugin anteprima
  (ffmpegthumbs, blender, kraora, windows exe/image, ebook, djvu,
  exr…). Costo solo su richiesta, ma la prima apertura di una
  cartella con molti file esotici su HDD = CPU/I/O al massimo per
  minuti (poi cachato in `~/.cache/thumbnails`). Ora
  `[PreviewSettings] Plugins=` tiene solo `audiothumbnail`,
  `ebookthumbnail`, `ffmpegthumbs`, `imagethumbnail`,
  `jpegthumbnail`, più `opendocumentthumbnail` (documenti
  LibreOffice: anteprima quasi gratis dal pacchetto zip, utilissima
  per il neofita) e `svgthumbnail`; potati blender/kraora/windows*/
  exr/djvu/comicbook/appimage/cursor. Nomi verificati nei pacchetti
  in cache `kio-extras`/`ffmpegthumbs` 26.12.0
  (`usr/lib/qt6/plugins/kf6/thumbcreator/*.so`). Nessun
  `MaximumSize` impostato: unità/default non verificati, e un
  limite sbagliato spegnerebbe le anteprime video. Riattivazione
  da Dolphin → Impostazioni → Generale → Anteprime.

## 8. zram e swappiness

`iso/airootfs/etc/systemd/zram-generator.conf`: **non modificato,
è già a spec** — `zram-size = min(ram / 2, 4096)`, zstd, priorità
100. Su 4 GB → 2 GB di device; a rapporto di compressione tipico
2,5–3:1 (pagine anonime di browser/office) tiene ~5–6 GB di pagine
occupando ~0,7 GB di RAM reale quando è pieno. Ingrandirlo (es.
`min(ram, 8192)` stile Fedora) su 4 GB darebbe più margine teorico
ma, quando si riempie, la zram stessa mangia RAM e la CPU passa il
tempo a comprimere/decomprimere: thrashing CPU invece che disco.
La spec ha scelto ram/2: si tiene, si verifica con T-PERF-03.
zstd vs lz4: zstd comprime meglio (più pagine nello stesso device)
a costo CPU maggiore; su CPU deboli lz4 è più leggero ma il device
si riempie prima. zstd è la scelta di spec e i core anche vecchi lo
reggono per swap: tenere. Niente parametri `zstd(level=…)` nel file:
il supporto dipende dalla versione di zram-generator e un parse
fallito = niente zram in silenzio, rischio non ripagato.

Sysctl già tarato in `iso/airootfs/etc/sysctl.d/99-tushios.conf`
(fuori scope, verificato in lettura): `vm.swappiness=100`
(preferisci comprimere in zram che buttare page cache — corretto
con zram, sbagliato sarebbe con swap su disco), `vm.page-cluster=0`
(niente readahead su zram), watermark boost/scale in linea con le
raccomandazioni Fedora/Arch Wiki per zram. Nessuna modifica
necessaria; in verifica controllare che i valori siano effettivi
(`sysctl vm.swappiness vm.page-cluster`).

## 9. Peso ISO: leve se si supera 3,5 GB

Oggi **2,6 GB**, dentro il target 2,5–3,5 GB con ~0,9 GB di margine
(squashfs zstd livello 15, blocco 1M in `profiledef.sh`: già
aggressivo; la decompressione zstd resta veloce anche su CPU deboli,
il livello alto costa tempo di build, non di boot). Se future
aggiunte sforano, leve in ordine (le prime tre da PACKAGES.md):

1. `linux-firmware` meta → split essenziali (via `-nvidia`,
   `-radeon`: ~−150 MB in ISO; solo `-nvidia` è 109 MB installati).
   Attenzione: la live deve partire su hardware ignoto, tagliare con
   giudizio.
2. **initramfs da 222 MB**: è la seconda voce più grande dell'ISO.
   Verificare hook/moduli mkinitcpio (firmware incluso nell'initramfs
   per GPU/storage) e compressione; snellire qui vale più di
   limare app piccole, ma tocca il boot: test dedicato.
3. `papirus-icon-theme` → sole icone Breeze.
4. `noto-fonts` ridotto (mai via emoji/italiano).
5. `gst-plugins-ugly/bad` ridotti ai codec che servono davvero.
6. Mai come prima leva: Firefox/LibreOffice/VLC/GIMP sono la
   promessa di prodotto, e niente app Flatpak preinstallate resta
   la regola (spec).

## 10. Criteri di verifica (VM KVM o hardware reale)

I tempi TCG **non sono confrontabili** con nulla: emulazione pura,
ordini di grandezza sopra il reale. Confrontare solo stessa
accelerazione, stessa RAM, stessa immagine disco; i giudizi di
fluidità e boot si danno su KVM o hardware fisico 4 GB (TEST-PLAN
T-PERF, matrice M1). Comandi e soglie proposte (da registrare, le
soglie autotest attuali PERF-01 warn 2048/fail 3200 MiB sono troppo
larghe per un profilo 4 GB: proporre warn 1400 / fail 1800 MiB a
desktop sano, welcome chiusa):

```bash
free -h                      # usato idle atteso 0,75–1,2 GB; available ≥ 2,4 GB su 4 GB
zramctl                      # zram0 = min(RAM/2, 4G), zstd; dopo T-PERF-03 DATA compresso > 0
cat /proc/pressure/memory    # some avg60 basso a riposo; full ~0 sotto carico tipo
systemd-analyze              # solo confronti omogenei; target HW reale: desktop ≤ 60 s HDD, ≤ 35 s SSD SATA
systemd-analyze blame | head -20
systemd-analyze critical-chain graphical.target
systemctl --failed           # 0 unità
systemctl status systemd-oomd # attivo? (vedi §3)
balooctl status              # indicizzazione disattivata
sysctl vm.swappiness vm.page-cluster   # 100 / 0
ps -eo rss,comm --sort=-rss | head     # plasmashell/kwin in testa, nessun notifier Discover se mascherato
snapper -c root list         # timeline: conteggio coerente coi limiti §6 dopo 48 h
```

Procedura: boot → login → 2 min di attesa → welcome chiusa →
misure idle; poi T-PERF-03 (Firefox 5 schede + Writer + VLC 1080p)
con blur attivo (T-PERF-04): nessun freeze, UI fluida, swap solo
zram. Regressioni boot >20% tra build = bug (già in TEST-PLAN).
La baseline 1238 MiB del §1 va sostituita dalla prima misura a
desktop sano post-fix B-01.

## 11. Riepilogo H4

Applicato (file consentiti): `kwinrc` blur 8→6 con razionale in
commento (il texture filter allora citato era una chiave morta
Plasma 5, vedi correzione §4); `baloofilerc`
riattivazione limitata a Home + solo nomi file; `plasmarc` razionale
in commento (nessuna chiave cambiata). `zram-generator.conf`
intatto: già a spec, motivazione in §8.

Proposte fuori scope, per i rispettivi proprietari:
pre-generazione cache font/icone (§7); soglie autotest
PERF-01 più strette (§10); profilo RAM/GPU adattivo per blur solo
se T-PERF-04 fallisce su hardware reale (§4).

**I1 (2026-12-19)**: applicate le due proposte skel — notifier
Discover mascherato via autostart `Hidden=true` (§5) e thumbnailer
Dolphin potati agli utili/economici (§7), nomi verificati dai
pacchetti in cache `.build-env` (discover 6.8.4, kio-extras/
ffmpegthumbs 26.12.0). Verifica runtime rimandata alla prossima VM:
nessun `DiscoverNotifier` a riposo, anteprime foto/video/documenti
funzionanti in Dolphin.

**I2 (2026-12-19)**: applicate le proposte §6/§3 — limiti timeline
snapper bassi (5/7/2/0/0, `NUMBER_LIMIT` 10/5), cadenza giornaliera
con ritardo casuale, servizi snapper/grub-btrfsd a bassa priorità e
`GRUB_BTRFS_LIMIT=15` in postinstall; `systemd-oomd` verificato non
attivo di default su Arch (preset upstream non lo elenca) e abilitato
con opt-in slice root/utente e soglie 4 GB + zram (85% swap,
pressione 50%/20s). Verifica runtime rimandata alla prossima VM
installata: `oomctl`, `systemctl status systemd-oomd`,
`systemctl list-timers snapper-*`, `snapper -c root list`.

**Audit KWin (2026-12-20, `ebb799e`)**: skel kwinrc/breezerc
ripuliti dalle chiavi legacy Plasma 5/X11 (elenco in §4), ID
effetti corretti senza prefisso `kwin4_effect_`, login effect
off, `BlurStrength` 6→4, `AllowTearing=false`,
`RoundedCorners=true`. §4 riscritta sulle sole leve reali
Plasma 6.8, con dati classificati misurato/stimato/da
verificare; include il dato ISO7 greeter/ksplash software
(CPU 2,6–4,7% vs 169–183% GL in TCG). Da misurare su hardware:
frame-time blur e T-PERF-04.
