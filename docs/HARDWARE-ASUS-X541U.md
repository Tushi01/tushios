# Hardware reale: ASUS X541U, live ISO10 nero dopo Plymouth

Stato 2026-12-20 notte: **primo boot su hardware fisico, FAIL**.
Questo documento è forense e protocollo di discriminazione, non un
fix: nessuna causa è ancora dimostrata, perché dal boot reale non
abbiamo ancora né journal né `lspci`. Finché mancano, ogni ipotesi
sotto è marcata con l'esperimento che la proverebbe o la ucciderebbe.

## Evidenza (video di Tushi, ISO10 live)

| Fase | Osservato | Lettura |
|---|---|---|
| Menu GRUB | OK, leggibile, navigabile | firmware GOP, USB bootabile, ISO integra abbastanza da caricare kernel+initramfs; Secure Boot non sta bloccando il boot |
| Schermo blu ~25 s | dopo la scelta della voce, prima di Plymouth | framebuffer firmware/`gfxpayload=keep` (sfondo navy GRUB) mentre kernel e initramfs caricano da USB: 25 s è lungo, suggerisce lettura lenta da chiavetta o attesa device, non un crash grafico (non c'è ancora nessun driver KMS a schermo) |
| Plymouth ~70 s | splash visibile a lungo | Plymouth gira sul framebuffer (simpledrm/efifb o KMS già attivo) e resta finché il display manager non è pronto: 70 s su hardware vero è anomalo quanto in TCG (ISO9 live VM: Plymouth t45 s–t2 min, `TEST-REPORT.md` Run 09 cont.). Qualcosa sta aspettando: device, driver, servizio o I/O lento |
| Nero | dopo Plymouth, desktop/greeter mai visti | il passaggio Plymouth → SDDM (greeter Xorg) → sessione Plasma Wayland (kwin DRM) non produce un frame visibile, oppure la sessione muore/stalla prima di presentarlo |

Non sappiamo ancora (da osservare al prossimo boot, §Protocollo):
retroilluminazione accesa o pannello spento nel nero, LED disco,
risposta a Caps Lock e a Ctrl+Alt+F2, se aspettando 5–10 minuti il
desktop arriva, se un monitor HDMI esterno mostra qualcosa.

## La macchina (da confermare sull'unità di Tushi)

La famiglia X541U/X541UV (VivoBook Max 15.6", 1366×768) è venduta in
molte varianti; quelle con dGPU montano **NVIDIA GeForce 920MX 2 GB**
(GM108, Maxwell prima generazione, chip `N16V-GMR1-S-A2`) in
configurazione **Optimus**: il pannello interno è cablato alla GPU
Intel integrata, la NVIDIA non ha uscite proprie e serve solo a
renderizzare (PRIME offload). CPU tipiche: Intel Skylake-U
(i3-6006U, i5-6198DU/6200U, i7-6500U) con **Intel HD Graphics 520**
(driver `i915`); esistono anche varianti Kaby Lake (i7-7500U, HD 620)
e varianti senza dGPU (solo Intel). RAM tipica 4–8 GB, disco SATA.
Quindi il suffisso esatto sull'etichetta e un `lspci -k` contano:
"X541U" da solo non garantisce la 920MX.

Fonti specifiche: scheda X541UV i3-6100U + HD 520 + 920MX
<https://www.manua.ls/asus/x541uv/manual?p=3>; confronto varianti
X541UV/X541U (i3-6006U, 920MX vs solo Intel)
<https://www.91mobiles.com/laptops/compare/asus/x541uv-xo029d-106286/vs/asus/x541u-dm846d-114853.html>;
scheda madre X541UV rev 2.0 con i3-6006U + 920MX N16V-GMR1-S-A2
<https://www.elvikom.pl/asus-vivobook-x541u-mb-x541uv-rev-2-0-t60610.html?lang=en>.

Problemi noti pertinenti, dalla letteratura (nessun report specifico
"X541U + Linux schermo nero" è emerso dalla ricerca: il modello non
ha una quirk nota dedicata, i rischi sono quelli generici della
piattaforma Skylake + 920MX Optimus):

- **Optimus/nouveau**: su Arch la via nouveau per Optimus è quella
  con prestazioni peggiori e possibili problemi di sleep/hibernate;
  i metodi Optimus sono mutuamente esclusivi e configurazioni miste
  danno comportamenti indefiniti (Arch Wiki, NVIDIA Optimus)
  <https://wiki.archlinux.org/index.php?oldid=630897>. Il runtime
  power management di nouveau su Optimus spegne la dGPU inutilizzata
  dopo pochi secondi; con `nouveau.runpm` di default sono documentati
  desktop neri dopo il login su alcune generazioni, e forzare
  `nouveau.runpm=0` ha a sua volta dato rallentamenti/lockup anche
  con iGPU in uso <https://bugs.launchpad.net/kiwilinux/+source/nvidia-prime/+bug/1765363/comments/16>.
  Le FAQ optimus-manager descrivono lockup completi (nemmeno TTY)
  per ACPI Optimus di alcuni produttori quando si tocca la dGPU
  spenta <https://github.com/Askannz/optimus-manager/wiki/FAQ,-common-issues,-troubleshooting>.
  Su Arch, `module_blacklist=nouveau` sulla cmdline è il modo che
  funziona sempre per impedire il caricamento anche se il modulo è
  nell'initramfs <https://bbs.archlinux.org/viewtopic.php?id=295724>.
- **i915 Skylake / PSR**: Panel Self Refresh su Skylake/HD 520 è
  documentato come causa di lag e mancati refresh (implementazione
  immatura in hardware e software dell'epoca); disattivarlo con
  `i915.enable_psr=0` ha risolto su un i5-6200U/HD 520
  <https://www.gaelanlloyd.com/blog/fix-freebsd-lag-issues-intel-i915/>.
  Sintomo tipico PSR: flicker/frame neri brevi o immagine congelata
  a schermo statico, non necessariamente nero permanente dal boot.
- **Driver NVIDIA proprietario**: i moduli kernel *open* NVIDIA
  supportano solo Turing e successivi; Maxwell/Pascal/Volta ne sono
  esclusi e richiedono i moduli proprietari (ramo legacy R580)
  <https://www.tomshardware.com/pc-components/gpu-drivers/nvidia-transitioning-to-open-source-gpu-kernel-modules-for-linux?rand=12330>.
  Conseguenza per noi: la 920MX (Maxwell) **non** è supportata da
  `nvidia-open-lts`, che è ciò che la welcome propone come
  installazione guidata (`STATUS.md`, limiti noti). La riga in
  STATUS "schede pre-GTX 900 non supportate dal driver open"
  sottostima: anche GTX 900/10xx e 920MX sono fuori. Da correggere
  nel workstream welcome/driver, qui è solo segnalato.
- **Plymouth su ibrido**: esiste almeno un caso documentato di hang
  a schermo nero su laptop ibrido (iGPU che pilota il pannello +
  dGPU senza display) innescato dalla combinazione `splash`
  (Plymouth) + greeter, con race nell'handoff del framebuffer tra
  Plymouth e greeter; rimuovere `splash` bootava in modo affidabile
  <https://github.com/omarchy/omarchy/issues/6518>. Hardware e stack
  diversi dai nostri (AMD+NVIDIA, CachyOS), ma la forma del sintomo
  — Plymouth ok, poi nero, niente TTY — è la stessa famiglia.

## Cosa era già noto dal repo, e perché "solo emulatore" è caduta

Fino a ISO10 tutto il testing grafico era QEMU TCG, `-vga virtio`
senza virgl: rendering interamente software (Mesa llvmpipe). La
forense (`docs/test-evidence/FORENSIC-KWIN.md`, non in `docs/`:
il riferimento in `iso/packages.x86_64` va letto con quel path) ha
dimostrato che il thread in SIGSEGV è un worker llvmpipe
(`comm="llvmpipe-0"`), in live e su installato, con greeter/ksplash
già messi in rendering software da ISO7. La leva vincente
`glfinish,triple` (installato ISO8, PASS 2/2, `TEST-REPORT.md`
Run 08 cont.) è applicata **solo condizionale al renderer software**
(`docs/KWIN-SOFTWARE-RENDERER.md`): il classificatore sysfs tratta
`i915` e `nouveau` come hardware e su hardware vero non imposta
nessuna variabile. `LP_NUM_THREADS=1` è letto solo da llvmpipe e
ignorato dai driver hardware. In altre parole: **tutto l'armamentario
anti-crash costruito finora è, per costruzione, inerte sull'X541U**
se i driver KMS si legano correttamente.

L'ipotesi "il nero è un limite dell'emulatore TCG, su hardware vero
andrà" (`STATUS.md`: "limite emulatore TCG documentato, non
dimostrato KVM/virgl/hardware"; "hardware fisico non è mai stato
dimostrato") è caduta con questo boot: su hardware vero il sintomo
superficiale è lo stesso (Plymouth lungo, poi nero) ma il meccanismo
non può essere llvmpipe/TCG, salvo il caso in cui entrambi i driver
KMS falliscano e si ricada su simpledrm+llvmpipe — che è una delle
ipotesi da discriminare, non un'assunzione. Restano veri e rilevanti
dal repo:

- Sessione **Wayland-only** (Plasma 6.8, niente sessione X11 di
  riserva): se kwin DRM non presenta, non c'è fallback grafico.
- Greeter SDDM su **Xorg** (default SDDM; `iso/airootfs/etc/sddm.conf.d/10-tushios-live.conf`),
  rendering QtQuick software, autologin live utente `tushios`:
  la catena è Plymouth → Xorg greeter → kwin_wayland, tre proprietari
  DRM in sequenza sullo stesso pannello, con switch di VT.
- Initramfs con hook `kms` (`iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf`):
  `i915` e `nouveau` fanno early KMS già in initramfs; Plymouth è
  agganciato dopo `udev`, prima di `kms`.
- Pacchetti grafici: `mesa`, `vulkan-intel`, `vulkan-radeon`,
  `vulkan-swrast`, **niente `vulkan-nouveau`**, nessun driver NVIDIA
  proprietario, nessun `xf86-video-*` (Xorg usa modesetting).
  Quindi kwin su questa macchina renderizza con Mesa iris (i915) o
  nvc0 (nouveau) in OpenGL, e il probing Vulkan trova solo
  intel/lavapipe.
- Voce di fallback esistente: "Opzioni avanzate → Grafica sicura
  (nomodeset)" con `nomodeset plymouth.enable=0`
  (`iso/grub/grub.cfg`, speculare in syslinux).
- Tempi VM non trasferibili: Plymouth 45–120 s e nero per minuti in
  TCG erano attesi; gli stessi tempi su hardware sono un sintomo,
  non la normalità.

## Ipotesi ordinate per probabilità

### H1 — nouveau/Optimus interferisce col percorso display (più probabile)

La dGPU 920MX non pilota nessun display ma viene comunque inizializzata:
early KMS in initramfs, runtime-PM che la spegne dopo pochi secondi,
probing da parte di Plymouth, Xorg modesetting (PRIME) e kwin/EGL
(Mesa può scegliere nvc0 come device EGL). Un hang o timeout in uno
di questi passaggi spiega sia Plymouth lungo (attesa) sia il nero
finale, ed è la classe di problema storicamente dominante sugli
Optimus con nouveau.

Discriminanti:
- Boot con **solo** `module_blacklist=nouveau` aggiunto alla voce
  normale (resto identico): se arriva il desktop, H1 è dimostrata
  nella forma "senza nouveau funziona" e la fix prodotto è una voce
  solo-Intel / blacklist di default su Optimus Maxwell.
- Journal: errori/timeout `nouveau`, `VGA switcheroo`, runtime PM,
  o kwin che enumera la scheda NVIDIA come primaria.
- Se anche solo-Intel è nero, H1 da sola è uccisa (resta possibile
  in combinazione, ma il colpevole principale è altrove).

### H2 — Handoff Plymouth → greeter Xorg → kwin Wayland

Tre proprietari DRM in sequenza, autologin che fa partire la sessione
mentre il greeter Xorg sta ancora rilasciando il framebuffer: race
nell'handoff (famiglia del caso Omarchy citato sopra) o Xorg
modesetting che si lega alla scheda sbagliata in PRIME e lascia il
pannello senza CRTC attivo quando kwin prende il controllo.

Discriminanti:
- Boot dettagliato senza Plymouth (`plymouth.enable=0
  disablehooks=plymouth`, via `quiet splash`): se il desktop arriva,
  è l'handoff/Plymouth; se si ferma nero con ultime righe visibili,
  le righe dicono dove.
- Nel nero, Ctrl+Alt+F2 dà un TTY leggibile: sistema vivo, è solo il
  percorso display (H1/H2/H3), non un hang totale.
- Journal SDDM/Xorg: `Cannot find any crtc`, errori modesetting,
  greeter partito e sessione mai partita o viceversa.

### H3 — i915 Skylake: PSR/FBC o link training eDP

Il pannello 1366×768 è su eDP/i915. PSR immaturo su Skylake può
lasciare il pannello in self-refresh con frame nero/congelato dopo
un modeset; anche FBC e il link training sono candidati. Meno
probabile di H1/H2 come nero permanente dal primo frame, ma è il
test più economico dopo solo-Intel.

Discriminanti:
- Boot con solo `i915.enable_psr=0`: desktop = PSR dimostrato.
  Solo dopo, separatamente, `i915.enable_fbc=0`.
- Monitor HDMI esterno mostra il desktop mentre il pannello è nero:
  problema specifico eDP/PSR, non sessione.
- TTY testuale nero anche lui dopo KMS (ma GRUB/Plymouth visibili):
  modeset i915, non kwin.

### H4 — kwin/Mesa crasha o stalla su GPU vera (iris o nvc0)

Analogo hardware del crash-loop VM ma con driver veri: compositing
OpenGL con effetti/blur su iris Skylake o nvc0 Maxwell, probing
Vulkan (intel+lavapipe, niente nouveau), EGL che sceglie la dGPU.
La leva `glfinish,triple` non si applica (classificata hardware),
quindi un eventuale stall di present su hardware non ha nessuna
mitigazione attiva.

Discriminanti:
- Journal utente: coredump `kwin_wayland` ripetuti, restart count
  crescente, errori EGL/GBM; sistema vivo su TTY mentre la sessione
  muore a ciclo.
- Solo-Intel (H1 test) risolve → era nvc0/EGL su nouveau.
  Solo-Intel non risolve + coredump kwin → iris/kwin.
- Greeter SDDM visibile e stabile ma sessione nera dopo autologin:
  il problema è a valle del greeter, cioè kwin/sessione.

### H5 — Non è morto: boot live lentissimo (I/O USB + attese)

Blu 25 s + Plymouth 70 s su un i3 Skylake con chiavetta USB lenta
(posizione/porta USB2, stick economico) e squashfs da decomprimere
possono essere in gran parte I/O; il "nero" potrebbe essere la
sessione che sta ancora partendo, o un timeout di servizio
(90 s è il default systemd per molte unità) non ancora scaduto
quando il video finisce. In VM i tempi erano dello stesso ordine
per tutt'altro motivo: non assumere, misurare.

Discriminanti:
- Aspettare **10 minuti** nel nero senza spegnere, LED disco/chiavetta
  attivo, poi desktop o greeter: era lentezza/timeout.
- `systemd-analyze blame` e timestamp journal dal TTY: chi ha
  aspettato e quanto.
- Stessa chiavetta in porta USB3 (blu) vs USB2 cambia i tempi in
  modo netto: I/O.

### H6 — Ricaduta su simpledrm/llvmpipe o guasto più a monte (meno probabile)

Se `i915` e `nouveau` entrambi falliscono il binding, si ricade su
simpledrm + llvmpipe: in quel caso la leva `glfinish,triple` si
applicherebbe (classe software) e il desktop dovrebbe comunque
comparire, lento. Nero anche in "Grafica sicura (nomodeset)"
sposterebbe il sospetto su ACPI/firmware, RAM, o supporto di
installazione — ma menu GRUB e Plymouth visibili rendono queste
cause secondarie.

Discriminanti:
- "Grafica sicura (nomodeset)" arriva al desktop (lento, bassa
  risoluzione): lo stack KMS è il problema (H1–H4), sistema e
  supporto sono sani.
- Nomodeset nero anche lui + TTY irraggiungibile + Caps Lock morto:
  hang totale, guardare firmware/ACPI (`acpi=off` solo come test
  diagnostico, mai come fix prodotto).

## Protocollo per Tushi al prossimo boot

Regole: alimentatore collegato; **una variabile per boot**, in
quest'ordine; video continuo col telefono (inquadra schermo e LED)
o almeno foto a ogni cambio di fase con l'orario; non spegnere nel
nero prima di 10 minuti al primo boot. In GRUB la tastiera è mappata
US: il tasto `=` è quello con `ì` (a sinistra di Backspace), `_` è
Maiusc + tasto `-` (a destra del punto), `-` è il tasto con `'`.
Per modificare una voce: frecce per selezionarla, `e`, scendi alla
riga che inizia con `linux`, vai in fondo alla riga, aggiungi il
parametro, poi `Ctrl+X` (o F10) per partire. La modifica vale solo
per quel boot, non rompe niente.

0. **Foto etichetta** sotto il portatile (modello completo con
   suffisso, es. X541UV-…) e annota: porta USB usata (blu USB3 o
   nera USB2), monitor esterno collegato sì/no.
1. **Boot normale, aspetta**: voce "Avvia TushiOS", cronometro.
   Annota i tempi di blu, Plymouth, nero. Nel nero: retroilluminazione
   accesa (nero "luminoso" di lato) o pannello spento? LED disco
   lampeggia? Caps Lock accende il suo LED? Aspetta 10 minuti pieni.
   Poi prova `Ctrl+Alt+F2`, aspetta 10 s, foto di cosa c'è.
   Se compare un login testuale: utente `tushios`, password vuota
   (Invio); se la rifiuta, foto e vai al passo 2. Se entri, vai
   diretto a "Recuperare i log" sotto, poi continua dal passo 2.
2. **Solo-Intel** (test H1, il più importante): riavvia, voce normale,
   `e`, aggiungi in fondo alla riga `linux`:
   `module_blacklist=nouveau` e parti. Desktop sì/no, tempi, foto.
3. **Dettagliato senza Plymouth** (test H2): riavvia, voce normale,
   `e`, dalla riga `linux` cancella `quiet splash` e aggiungi
   `plymouth.enable=0 disablehooks=plymouth systemd.show_status=true`.
   Scorrono righe di testo: foto/video delle **ultime righe** quando
   si ferma o va nero, e annota dopo quanti secondi.
4. **PSR off** (test H3): riavvia, voce normale, `e`, aggiungi solo
   `i915.enable_psr=0`. Desktop sì/no, tempi, foto.
5. **Grafica sicura** (test H6): riavvia, "Opzioni avanzate" →
   "Grafica sicura (nomodeset)", aspetta 10 minuti (sarà lento e a
   bassa risoluzione, è normale). Desktop sì/no, foto.
6. Se hai un monitor/TV HDMI: un boot normale col monitor collegato
   **prima** dell'accensione, foto di entrambi gli schermi nel nero.

### Recuperare i log (da fare appena un TTY o un desktop è raggiungibile)

La live vive in RAM: **al riavvio i log spariscono**. Prima di
riavviare, con una seconda chiavetta inserita (o dal desktop, se
arriva), apri un terminale e lancia:

```sh
mkdir -p ~/log-x541u && cd ~/log-x541u
lspci -k > lspci.txt 2>&1
lsmod > lsmod.txt
cat /proc/cmdline > cmdline.txt
sudo journalctl -b --no-pager > journal-boot.txt 2>&1
sudo dmesg > dmesg.txt 2>&1
journalctl --user -b --no-pager -u plasma-kwin_wayland.service > kwin.txt 2>&1
systemctl status sddm --no-pager > sddm.txt 2>&1
coredumpctl list --no-pager > coredump.txt 2>&1
systemd-analyze blame --no-pager > blame.txt 2>&1
cp /var/log/Xorg.0.log . 2>/dev/null; ls -la
```

Poi copia la cartella `log-x541u` sulla seconda chiavetta (dal file
manager, o dimmi cosa vedi in `lsblk` e ti dico il comando esatto).
Se `sudo` chiede una password o un comando dà errore: foto dello
schermo, non insistere. Mandami: foto/video dei passi 1–6 con i
tempi, foto etichetta, e la cartella dei log.

## Cosa farà il repo con gli esiti (non ora, nessun codice in questo workstream)

- Solo-Intel PASS → voce di boot solo-Intel di serie e/o blacklist
  nouveau su Optimus Maxwell; correggere la proposta
  `nvidia-open-lts` della welcome (920MX non supportata dai moduli
  open: o nouveau, o ramo proprietario legacy, o niente dGPU).
- Senza Plymouth PASS → handoff da sistemare (ordine servizi,
  greeter Wayland, o splash condizionale su ibrido).
- PSR PASS → `i915.enable_psr=0` mirato Skylake/Kaby Lake.
- Solo nomodeset PASS → lo stack KMS è il colpevole, i log decidono
  tra H1/H3/H4.
- Tutto nero, TTY morto → firmware/ACPI, servono i log del boot
  dettagliato e la versione BIOS.
