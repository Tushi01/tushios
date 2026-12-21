# TushiOS — Stato del progetto

> **Punto unico di verità sullo stato, aggiornato al 2026-12-20
> (~23:35 CET): ISO12 buildata (SHA256 `e7873948…c96`,
> 3.799.023.616 byte, contenuto verificato 11/11 check mirati).
> Evidenza hardware ASUS X541U su ISO10: greeter SDDM Xorg core dump
> (3 tentativi vt2 falliti), desktop mai arrivato; `startplasma-wayland`
> manuale FUNZIONA. Fix ISO12: greeter SDDM Wayland (kwin_wayland,
> solo GPU con display connesso), fallback `tushios.greeter=x11`,
> voci boot Senza NVIDIA/Grafica sicura/Dettagliato, watchdog fallback
> sessione, niente ldconfig bloccante in live, firstboot cap 30s,
> bootlog su USB, vulkan-nouveau. Gate finale: riprova Tushi su X541U.
> VM smoke ISO12 non eseguita (qemu assente su host dopo restart).
> Sorgenti su https://github.com/Tushi01/tushios.**
> **Naming versione (decisione 2026-12-20):** la prima release si chiama
> ovunque **v0.1-alpha** — è il nome già presente in `os-release`, nel
> branding Calamares e nei criteri di uscita di `TEST-PLAN.md` §8, quindi
> uniformiamo i documenti a quello senza toccare il codice. «v0.1» da
> solo non si usa più per la release (resta solo nel nome file storico
> `RELEASE-NOTES-v0.1.md` e nelle versioni dei singoli pacchetti, es.
> `tushios-updater 0.1.2`). Nessun tag `v0.1-alpha` è stato creato e
> nessuna ISO è stata pubblicata: v0.1-alpha è il nome della release
> **in preparazione**, non di una release avvenuta.

## ISO13 G1-G6 (2026-12-20 sera, build completata)

ISO13 `tushios-2026.12.20-230205-0679632-x86_64.iso` da commit
`0679632` (G1-G6 `029c098` + fix conflitto icona emergency/branding
trovato in build, emergency 0.1.0-3): **3.246.342.144 byte
(3,02 GiB, dentro target), 1188 pacchetti**, SHA256
`3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`,
manifest accanto alla ISO, ISO12 rimossa da `out/` dopo verifica.
Contenuto **59 PASS/0 FAIL** (greeter Wayland default, voci boot
normale/Senza NVIDIA/nomodeset/dettagliato/console soccorso, ICD
Vulkan lib32 presenti, nvidia-utils assente via check-pkglist,
versioni tushios-* nuove, temi Light/Dark, GRUB theme, Control
Center, gaming/hardware): `test-evidence/build/rebuild-13/`.
Unit **271 PASS/0 FAIL** (20 skipped). VM QEMU UEFI TCG: Plymouth
PASS ~45 s, nero dopo Plymouth = limite noto llvmpipe, desktop
NOT TESTED (`test-evidence/boot-uefi-13/`). ASUS X541U: greeter
Wayland statico PASS, hardware vero NOT TESTED (gate Tushi).
Matrice: PASS 3 / WARN 1 / NOT TESTED 39 su 43 (TEST-PLAN §8.1).

## In una frase

TushiOS v0.1-alpha **esiste, si avvia e mostra il desktop completo**:
la terza ISO (ISO3) è stata boot-testata in QEMU su UEFI e BIOS con
desktop stile Windows 11 renderizzato (pannello centrato, menu Start,
sfondo, icone), bug B-01..B-10 tutti PASS e autotest in VM
**36 PASS / 0 FAIL / 3 WARN**; la **quarta ISO (ISO4)** ha superato il
boot test UEFI completo (Plymouth a schermo, desktop, Preferiti nel
menu Start, Calamares, autotest **36 PASS / 0 FAIL / 3 WARN**,
evidenze [`test-evidence/boot-uefi-04/`](test-evidence/boot-uefi-04/)).
La **quinta ISO (ISO5)** ha superato il **boot live UEFI e le pagine
Calamares** (run 05: desktop, Plymouth, Preferiti, autotest live
36 PASS / 0 FAIL / 3 WARN, pagine fino al Riepilogo), ma la sua
**esecuzione Calamares è rimasta bloccata dai reboot dell'host** e non
è mai stata completata. Un sistema installato costruito **host-side**
(fuori da Calamares, replicandone la configurazione) ha invece
bootato da disco con autotest finale **49 PASS / 1 FAIL / 5 WARN /
3 SKIP** e update/rollback reale riuscito **solo con workaround
dichiarati** per bug poi corretti in ISO6: è evidenza sul sistema
installato, **non** un'installazione Calamares end-to-end. La **sesta ISO (ISO6)** è stata
buildata da HEAD `d627072`, verificata nel contenuto e poi provata in
VM: il **sistema è PASS** (installato host-side: autotest root
**46 PASS / 1 FAIL / 7 WARN / 3 SKIP**, snapper senza workaround,
firstboot e sicurezza PASS), ma la **GUI live è crashata** in due
boot (desktop mai raggiunto, coredump ksplash, segfault del greeter
SDDM; autotest live 33 PASS / 3 FAIL). La **bisezione** ha isolato
il percorso: crash intermittente QtQuick/QRhi/OpenGL su Mesa
gallium/**llvmpipe** (virtio-vga in TCG), non un delta ISO6
deterministico e senza contesa firstboot dimostrata — controllo
ISO5 desktop+welcome PASS, baseline ISO6 installato PASS
(greeter+sessione 5 min), greeter in rendering **software** PASS con
CPU **183% → 1,5%** e RSS 340 → 146 MiB. La **settima ISO (ISO7)**
contiene quel fix (greeter e ksplash `QT_QUICK_BACKEND=software`,
plasmashell/kwin restano GL): buildata da HEAD `fb00134`, SHA256
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`,
1073 pacchetti (pkglist identica a ISO6), **contenuto verificato
63 PASS / 0 FAIL**; la sua **validazione GUI in VM è in corso ora**
e finché non ci sono evidenze registrate **non si dichiara alcun
boot ISO7**. **Non è ancora rilasciabile**: esecuzione Calamares
end-to-end, installazione/avvio LUKS, dual boot e hardware fisico
non sono **mai** stati dimostrati. Nessuna ISO è stata pubblicata.
Screenshot veri e dichiarati: ISO3 in [`screenshots/`](screenshots/),
boot ISO4 in [`test-evidence/boot-uefi-04/`](test-evidence/boot-uefi-04/),
live ISO5 in [`test-evidence/boot-uefi-05/`](test-evidence/boot-uefi-05/);
di ISO6 esistono solo screenshot GRUB/Plymouth/diagnostica e di
bisezione (greeter/sessione su installato host-side) in
[`test-evidence/boot-uefi-06/`](test-evidence/boot-uefi-06/) —
**nessuno screenshot del desktop live ISO6** (mai raggiunto) e
**nessuno screenshot ISO7** finora.

## ISO11 I1-I5+S1+S2 (2026-12-20 sera, build completata)

ISO11 buildata da HEAD `8993780` (integrazione `1457d7c`: gaming +
emergency in `iso/packages.x86_64`, allowlist polkit live
`org.tushios.emergency/.gaming/.recovery`, scheda welcome «Giochi:
Steam e altro» solo su installato, welcome 0.3.0-2; fix lsb-release
`0b1706e`/`8993780`). SHA256
`0eb3722cf43ee865cbe29ed5a4e9dce93dd42e5ab566649a203dcd7ae1a904b4`,
**3.795.337.216 byte (3,53 GiB, sopra target 2,5–3,5 GB per delta
umu/lib32), 1184 pkg** (+81 vs ISO10), contenuto **45 PASS/0 FAIL** +
squashfs reale, evidenze `test-evidence/build/rebuild-11/`. In ISO:
Smart Update updater 0.2.0 (I1), reset KDE in recovery 0.2.0 (I2/S2),
Assistant welcome 0.3.0 (I3), Emergenza 0.1.0 (I4), Gaming 0.1.0
opt-in senza Steam/Heroic/Lutris/GameMode preinstallati (I5),
windows-apps 0.3.0 + umu-launcher GE-Proton S1. Test: suite host
verdi, welcome 49/49 in airootfs ISO11. **VM live TCG**: Plymouth a
60 s, schermo nero 180/300 s = limite noto llvmpipe ISO9/10, desktop
non dichiarato (`test-evidence/boot-uefi-11/`). Gate KVM/hardware
aperto per I1-I5/S1/S2 e2e. Push GitHub non fatto (coordinatore).

## ISO10 Wine + igiene live (2026-12-20 sera, build completata)

RC ISO9 chiusa dal coordinatore (prodotto, non perfezione
emulatore): niente altro A/B live TCG. ISO10 contiene il set Wine
raccomandato (`wine` 11.23-1, mono, gecko, winetricks, vkd3d,
icoutils, `tushios-windows-apps 0.2.0-1`), handler doppio click
`.exe`/`.msi` vero (4 MIME, `tushios-exe-info` rimosso), scheda
welcome «Hai un programma Windows?» (welcome 0.2.0-8) e igiene
live: welcome `X-KDE-autostart-after=panel` in skel + ritardo 25 s
solo live, drkonqi popup soppresso solo live (drop-in
condizionale), reflector/flathub `Nice=10`. SHA256
`eaad029786d4ac2ba2a8646948b11966c9de2dfd3a9c577b85a32492af5d4aeb`,
**3.077.603.328 byte (2,87 GiB, target 2,5–3,5 GB), 1103 pkg**
(+29 vs ISO9), contenuto **42 PASS/0 FAIL** + squashfs reale,
evidenze [`test-evidence/build/rebuild-10/`](test-evidence/build/rebuild-10/).
ISO9 preservata in `out/…iso.175a911b.bak-iso9`. Test veri
nell'airootfs ISO10 (chroot, non VM): welcome GUI 37/37,
windows-apps 34/34, `wine cmd` eseguito (prefix 200 MiB).
**Non dimostrato**: boot live/installato ISO10, desktop in VM,
installer Windows veri 7-Zip/Notepad++ (kit e2e pendente, gate
su installato/KVM/hardware; live TCG resta il limite noto).

## Piano RC ISO9 (2026-12-20: discriminante chiuso, build completata)

**Aggiornamento ~16:55 CET — fatti veri finora.** Il discriminante A/B
su installato ISO8 (evidenze `test-evidence/install-hostside-08/`,
`TEST-REPORT.md` Run 08 cont.) ha dichiarato la leva vincente
**`glfinish,triple`** condizionale al renderer software: login1 fresh
boot desktop visibile, kwin 318 s + plasmashell 278 s stesso pid;
login2 fresh boot desktop riprodotto (kwin 211 s, plasmashell 183 s,
0 failed) — **PASS 2/2**. Baseline freddo crash ~47 s, `glfinish` da
solo 194 s senza desktop, `softpipe` sopravvive ma output buffer
fail/schermo nero su virtio (non usabile). Leva applicata in repo
(`iso/airootfs/etc/tushios/kwin-software-renderer.conf`,
`TUSHIOs_KWIN_LEVER=glfinish,triple`, commit `2c57b50`; riproduzione
`8190ae7`) e **build ISO9 RC completata** 16:54–17:09 CET da
`8190ae7` (`FORCE=1 CLEAN_WORK=1`, rc=0): SHA256
`175a911bb61535531e5a1ad8c748ec56db97afe59932cf02a3661a9a04eabaf0`,
2.789.687.296 byte, pkglist 1074 identica a ISO8, gate
`glfinish,triple`+drop-in+renderer 755 verificati in squashfs reale
(57 PASS/0 FAIL, evidenze `test-evidence/build/rebuild-9/`); ISO8
preservata in `out/…iso.4802c7da.bak-iso8`. **Validazione live ISO9
pendente**: nessun boot/desktop live ISO9 è dichiarato finché non ci
sono evidenze registrate (caveat A/B: installato, 2 login, contesa
host). Il testo sotto è il piano delle 16:05, conservato come
riferimento per delta/checklist/comandi.

Delta ISO9 vs ISO8 **già in repo, zero pacchetti nuovi** (pkglist
attesa identica: 1074): drop-in kwin `LP_NUM_THREADS=1`
(`057c6a3`, garanzia oltre `environment.d`) + meccanismo leva
condizionale renderer software (`28331b9`, 44 test PASS riverificati;
gate `TUSHIOs_KWIN_LEVER=none` in
`iso/airootfs/etc/tushios/kwin-software-renderer.conf`,
`docs/KWIN-SOFTWARE-RENDERER.md`). **Attivazione = una riga**: quando
l'A/B VM dichiara la leva vincente (criterio: ≥3 login ≥10 min,
stesso pid kwin, zero coredump) si cambia quella riga in
`softpipe`/`glfinish`/`triple`/combo, commit pathspec, build. Al
16:05 CET l'A/B softpipe era appena partito (greeter ~16:04): nessun
vincitore dichiarato, **niente GO build finché il discriminante non
chiude** (build con `lever=none` = ISO8 + drop-in, non risolve
l'intermittenza dimostrata su ISO8 live e installato).

**Wine FUORI da ISO9 RC, dentro la build subito dopo (ISO10).**
Motivo: non è solo aggiungere pacchetti — integrazione completa
(`docs/WINDOWS-APPS.md` «Piano di integrazione» passi 1–6) richiede
build pacchetto `tushios-windows-apps` (non ancora in `repo/`),
sostituzione handler `.exe`/`.msi` + `mimeapps.list`, scheda welcome
nuova (rebuild `tushios-welcome`), PRIVACY/FAQ e **gate e2e VM**
(installer Windows veri, `TEST_MSI=1`) mai eseguito: non sta nella
finestra RC ~1 h insieme ad A/B 3×10 min + validazione ISO9, e
inquinerebbe la variabile unica del fix grafico (se ISO9 crasha,
deve essere colpa di una cosa sola). Il set è già prefetched in
cache (wine 11.23-1, mono, gecko, winetricks, vkd3d, icoutils,
ntsync-autoload: ~205 MiB download, delta ISO stimato ~200 MiB →
~3,0 GB, dentro target), quindi ISO10 parte in minuti dopo il gate
ISO9 senza attese di rete; tempo extra build stimato +3–5 min
(squashfs +~1 GB installato), validazione e2e a parte.

**Build readiness verificata 16:05 CET**: cache pacchetti completa
(1074/1074 pkglist ISO8 presenti in cache/repo locale, sync DB
core/extra/multilib presenti, niente re-sync/prefetch per ISO9);
disco 113 GiB liberi; RAM disponibile ~4,1 GiB; in `out/` resta solo
ISO8 (backup ISO7 rimosso in cleanup) e ISO9 avrà **lo stesso nome
file** (`iso_version` da data): preservare ISO8 prima della build.
Workdir mkarchiso con marker `_run_once`: serve `CLEAN_WORK=1`,
quindi build piena ~15 min come rebuild-8 (13:16:39–13:31:15 UTC),
niente scorciatoia incrementale sicura. Comando esatto al GO:

```sh
cd ~/workspace/tushios
# 1. leva vincente (una riga) + commit pathspec
sed -i 's/^TUSHIOs_KWIN_LEVER=.*/TUSHIOs_KWIN_LEVER=<leva>/' \
  iso/airootfs/etc/tushios/kwin-software-renderer.conf
git commit -m "kwin: leva <leva> attiva (A/B PASS)" -- \
  iso/airootfs/etc/tushios/kwin-software-renderer.conf
# 2. preserva ISO8 (stesso nome file)
cp -a out/tushios-2026.12.20-x86_64.iso \
  out/tushios-2026.12.20-x86_64.iso.4802c7da.bak-iso8
# 3. build (FORCE solo se RAM disponibile < 2048 MB)
FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh
```

Checklist contenuto rebuild-9 (da `rebuild-8/content-checks.txt`,
adattata): pkglist 1074 identica a ISO8; drop-in
`plasma-kwin_wayland.service.d/10-` (LP) e `15-` (EnvironmentFile)
identici ad airootfs; `tushios-kwin-renderer` 755 in squashfs +
unit/symlink wants/preset presenti; gate conf con leva vincente
(non `none`); anti-regressione ISO8 (LP environment.d, coredump cap,
skel kwinrc/breezerc, lavapipe ICD, greeter software); Wine assente;
boot UEFI/BIOS; `sha256sum -c out/SHA256SUMS` + `airootfs.sha512`;
niente segreti/docs in ISO. Poi validazione VM: live+installato
3 login ≥10 min stesso pid kwin, journal renderer «leva applicata»,
environ kwin con la variabile, Calamares/BIOS secondo gate RC.

## ISO corrente (ISO9 RC, build di sviluppo non pubblicata)

| Voce | Valore |
|---|---|
| File | `out/tushios-2026.12.20-x86_64.iso` (stesso nome di ISO8, stessa data; ISO8 preservata in `out/tushios-2026.12.20-x86_64.iso.4802c7da.bak-iso8`, SHA verificata) |
| Dimensione | 2.789.687.296 byte (**2,6 GiB**, identica a ISO8, dentro l'obiettivo 2,5–3,5 GB) |
| SHA256 | `175a911bb61535531e5a1ad8c748ec56db97afe59932cf02a3661a9a04eabaf0` (`sha256sum -c out/SHA256SUMS` OK, `airootfs.sha512` OK) |
| Pacchetti | **1074** nel sistema live, **pkglist identica a ISO8** (zero pacchetti nuovi), di cui 5 pacchetti locali TushiOS/Calamares invariati. **Wine NON incluso** (ISO10) |
| Componenti chiave | Kernel `linux-lts 6.18.68-2`, Plasma 6.8.4 (Wayland, kwin 6.8.4-3), Mesa 1:26.3.2-2, Calamares 3.4.3-1, `tushios-branding 0.1.0-6`, `tushios-welcome 0.2.0-7`, `tushios-updater 0.1.3-2`, `tushios-calamares-config 0.1.0-13` |
| Fix ISO9 | Leva condizionale renderer software `TUSHIOs_KWIN_LEVER=glfinish,triple` (A/B installato ISO8 PASS 2/2) + drop-in kwin `10-` `LP_NUM_THREADS=1` e `15-` EnvironmentFile + `tushios-kwin-renderer` 755/unit/wants/preset; invariati da ISO8: LP `environment.d`, `vulkan-swrast`, cap coredump, skel kwinrc/breezerc, greeter/ksplash software |
| Sorgente build | HEAD `8190ae7` (durante la build HEAD avanzato a `83ce8a8` solo docs/scripts, `git diff 8190ae7 HEAD -- iso/` vuoto) |
| Evidenze build | [`test-evidence/build/rebuild-9/`](test-evidence/build/rebuild-9/) (`summary.md`, `content-checks.txt`, log, `pkglist.x86_64.txt`) |
| Verifica contenuto | ✅ **57 PASS / 0 FAIL**: delta ISO9 identico a `iso/airootfs` (prova su squashfs reale), Wine assente, anti-regressione ISO8, boot UEFI/BIOS file presenti, niente segreti/docs in ISO |
| Boot/GUI/install/update/LUKS | ⚠️ **live ISO8 instabile** (Run 08); installato ISO8 con leva `glfinish,triple` desktop **PASS 2/2** fresh boot. ISO9 RC buildata: **validazione live ISO9 pendente**, nessun claim finché mancano le evidenze |

ISO precedente (ISO8): SHA256
`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`,
2.789.687.296 byte, 1074 pacchetti, build da `32aaca2`, evidenze
build [`test-evidence/build/rebuild-8/`](test-evidence/build/rebuild-8/),
preservata in `out/tushios-2026.12.20-x86_64.iso.4802c7da.bak-iso8`.

ISO precedente (ISO7): SHA256
`fb5fc1b95bbfda54389dd492e4a3cfeaf9731dc367b6e387dff4e890e6ad71e1`,
2.786.983.936 byte, 1073 pacchetti, build da `fb00134`, evidenze
build [`test-evidence/build/rebuild-7/`](test-evidence/build/rebuild-7/).
Greeter/ksplash software verificati in VM, ma **kwin crash-loop
llvmpipe su virtio** (desktop mai stabile): bisezione ha isolato il
worker multithread llvmpipe e il fix `LP_NUM_THREADS=1` (3/3 PASS
≥10 min in guest, evidenze `test-evidence/install-hostside-07/bisect-kwin/`,
`TEST-REPORT.md` Run 07) — fix entrato in ISO8, da riverificare nella
live ISO8.
ISO precedente (ISO6): SHA256
`b15e649f24c13597306bebd359e0600ef0decbab8d9e2a90beffe058735177f8`,
2.786.983.936 byte, 1073 pacchetti, build da `d627072`, evidenze
build [`test-evidence/build/rebuild-6/`](test-evidence/build/rebuild-6/).
**Sistema PASS, GUI live crash**: live UEFI due boot senza mai
raggiungere desktop/welcome/Start (GRUB e Plymouth PASS, coredump
ksplash, segfault greeter, autotest live **33 PASS / 3 FAIL / 3 WARN /
17 SKIP**, sicurezza live PASS) — evidenze
[`test-evidence/boot-uefi-06/`](test-evidence/boot-uefi-06/);
installato host-side con autotest root **46 PASS / 1 FAIL / 7 WARN /
3 SKIP**, INST-01..13,15,17 PASS (snapper senza workaround,
cups.socket, updater 0.1.3, Orca pre-login), firstboot/Flathub PASS,
login GUI inizialmente bloccato dallo stesso segfault greeter —
evidenze [`test-evidence/install-hostside-06/`](test-evidence/install-hostside-06/);
**bisezione** con controllo ISO5 e fix software PASS in guest —
evidenze [`test-evidence/boot-uefi-06/bisect/`](test-evidence/boot-uefi-06/bisect/).
ISO precedente (ISO5): SHA256 `c97b456a…c105613`, 1069 pacchetti,
**boot live UEFI PASS e pagine Calamares PASS** (run 05, evidenze
[`test-evidence/boot-uefi-05/`](test-evidence/boot-uefi-05/)), ma
**exec Calamares bloccata dai reboot host e mai completata**;
sistema installato costruito host-side con autotest finale
**49 PASS** e rollback PASS con workaround (evidenze
`test-evidence/install-hostside/`), build in
[`test-evidence/build/rebuild-5/`](test-evidence/build/rebuild-5/).
ISO precedente (ISO4): SHA256 `9dcc5f7f…ac3e19`, 1059 pacchetti, boot
UEFI **PASS completo** (Plymouth, desktop, Preferiti Start, Calamares,
autotest 36 PASS / 0 FAIL / 3 WARN), evidenze
[`test-evidence/boot-uefi-04/`](test-evidence/boot-uefi-04/) e build in
[`test-evidence/build/rebuild-4/`](test-evidence/build/rebuild-4/).
Prima ancora ISO3: SHA256 `9e205338…755c`, boot UEFI+BIOS PASS,
evidenze `test-evidence/boot-uefi-03/` e `boot-bios-03/`.

## Cosa è verificato (con evidenza: boot ISO3/ISO4/ISO5, pagine ISO5, sistema ISO5/ISO6 host-side, bisezione ISO6, contenuto ISO7)

Run `boot-uefi-01/02/03` e `boot-bios-01/02/03`, 2026-12-19/20, QEMU in
emulazione TCG, guest 3072 MB (dettagli, screenshot e log in
`docs/test-evidence/`, esiti in [`TEST-REPORT.md`](TEST-REPORT.md)):

- **Boot UEFI (OVMF) e BIOS (SeaBIOS)** fino ad autologin SDDM e
  sessione Plasma Wayland, utente live `tushios`, senza password.
- **Desktop completo stile Windows 11 visto funzionare** (run 03):
  pannello flottante centrato, menu Start Kickoff in italiano (anche
  con tasto Super), tray, orologio, sfondo, icona installer.
  **Bug B-01..B-10 tutti PASS** nella run 03 (dettagli in
  `TEST-REPORT.md` §7).
- **Autotest in VM (ISO3): 36 PASS, 0 FAIL, 3 WARN**; zero unità
  systemd fallite.
- Kernel `6.18.68-2-lts`, Plasma 6.8.4, `ID=tushios` in os-release,
  italiano di serie (lingua, tastiera, fuso Europe/Rome, data del
  greeter SDDM in italiano).
- Finestra «Benvenuto in TushiOS» si apre da sola in live, in italiano.
- Rete via NAT attiva (NetworkManager), **zram zstd attiva** (1,4 GB su
  guest 3072 MB), RAM usata a riposo ~1,24–1,48 GB a seconda della run.
- Tema GRUB TushiOS in UEFI; splash syslinux in BIOS con countdown in
  italiano (run 03).
- Niente blocco schermo/spegnimento display automatici in live
  (verificato con 660 s di idle, run 02).
- Dolphin e Firefox si aprono (in italiano); Calamares si apre **senza
  password** in live e mostra la prima pagina con branding italiano
  (pagine oltre la prima: verificate su ISO5, sotto).
- **Boot ISO4 (UEFI) PASS completo**: Plymouth a schermo, desktop con
  Preferiti nel menu Start, Calamares aperto, autotest **36 PASS /
  0 FAIL / 3 WARN** (evidenze
  [`test-evidence/boot-uefi-04/`](test-evidence/boot-uefi-04/)).
- **Boot live ISO5 (UEFI) PASS** (run 05): GRUB italiano, Plymouth,
  welcome con scheda Wi-Fi, desktop, Start con Preferiti, tastiera IT,
  autotest live **36 PASS / 0 FAIL / 3 WARN / 17 SKIP**, zero unità
  fallite (evidenze
  [`test-evidence/boot-uefi-05/`](test-evidence/boot-uefi-05/)).
- **Pagine Calamares ISO5 PASS** fino al Riepilogo (locale, tastiera,
  partizioni Btrfs con checkbox LUKS presente e deselezionata, utenti,
  conferma in italiano); exec avviata tre volte senza errori Calamares
  osservati ma **mai completata**: host riavviato ripetutamente, QEMU
  ucciso a ogni reboot. Non è un FAIL prodotto, ma non è nemmeno
  un'installazione dimostrata.
- **Sistema installato host-side** (costruito fuori da Calamares
  replicandone la configurazione ISO5): boot da disco, SDDM senza
  autologin, welcome una volta sola, secondo boot pulito, snapshot
  snapper + voci GRUB, grub-install reale, autotest finale
  **49 PASS / 1 FAIL (Orca) / 5 WARN / 3 SKIP**; update/rollback reale
  **PASS solo con workaround** per i bug `SNAPPER_CONFIGS` vuoto e
  `fakeroot` assente, corretti in ISO6. Evidenza sul sistema
  installato, **non** sull'esecuzione di Calamares.
- **Contenuto ISO6 verificato** in build (evidenze
  [`test-evidence/build/rebuild-6/`](test-evidence/build/rebuild-6/)).
- **ISO6 in VM: sistema PASS, GUI live crash** (run 06, evidenze
  [`test-evidence/boot-uefi-06/`](test-evidence/boot-uefi-06/) e
  [`test-evidence/install-hostside-06/`](test-evidence/install-hostside-06/)):
  live UEFI GRUB+Plymouth PASS ma desktop/welcome/Start **mai
  raggiunti** in due boot (2560 e 3072 MiB), coredump ksplash e
  segfault greeter SDDM, autotest live **33 PASS / 3 FAIL / 3 WARN /
  17 SKIP** (FAIL: plasmashell assente, coredump, PipeWire), sicurezza
  live PASS (ufw, resolved mascherato, feedback KDE off). Installato
  host-side ISO6: firstboot/Flathub PASS, autotest root **46 PASS /
  1 FAIL (oomd/timesyncd primo boot) / 7 WARN / 3 SKIP**, snapper
  **senza workaround** (`SNAPPER_CONFIGS="root"`), snapshot + submenu
  GRUB reali, updater 0.1.3 con fakeroot, kup presente — ma login GUI
  bloccato dallo stesso segfault greeter. Non è un'installazione
  Calamares: è evidenza sul sistema, come per ISO5.
- **Bisezione ISO6 + controllo ISO5** (evidenze
  [`test-evidence/boot-uefi-06/bisect/`](test-evidence/boot-uefi-06/bisect/)):
  controllo ISO5 stessa config desktop+welcome live PASS (n=2,
  8–10 min); baseline installato ISO6 greeter+sessione PASS 5 min
  (CPU greeter 169%); rimozione rete firstboot non discriminante
  (unit già skipped da stamp: contesa firstboot **non dimostrata**);
  carico CPU guest non riproduce il crash; **greeter software PASS**
  (CPU 169–183% → **1,5%**, RSS ~340 → 146 MiB, screenshot
  identico); fix combinato greeter+ksplash software: desktop
  raggiunto, PASS parziale (host reboot a ~3 min). Causa dichiarata:
  crash intermittente del percorso QtQuick/QRhi/OpenGL su Mesa
  gallium/**llvmpipe** in TCG, non regressione deterministica del
  delta ISO6.
- **Contenuto ISO7 verificato** in build (tabella sopra, evidenze
  [`test-evidence/build/rebuild-7/`](test-evidence/build/rebuild-7/),
  63 PASS / 0 FAIL): è una verifica di contenuto, **non** un boot
  test ISO7.
- Peso ISO: **2,6 GiB** anche per ISO7 (identico a ISO6), dentro l'obiettivo della spec.

## Cosa è in verifica adesso (GUI ISO7, in VM)

- 🔄 **Boot live ISO7** (UEFI e BIOS): GRUB, Plymouth, ksplash
  software senza SIGSEGV, desktop/welcome/Start raggiunti, greeter
  con CPU ~1,5% attesa (non 169–183%), Preferiti Start, welcome
  pkgrel7, Orca `Meta+Alt+S`, autotest live senza regressioni
  (obiettivo: tornare ai 36 PASS di ISO5). È la verifica che chiude
  il crash GUI ISO6 sulla ISO vera, non solo in guest bisezione.
- 🔄 **Prima installazione completa** in QEMU su ISO7 (esecuzione
  Calamares end-to-end: partizionamento Btrfs, GRUB su disco, primo
  avvio installato con greeter software, rimozione residui live),
  inclusa la variante **LUKS**: su ISO5 l'exec è rimasta bloccata dai
  reboot host, su ISO6 la GUI live crashava prima, quindi resta
  tutta da dimostrare.
- 🔄 **Update/rollback** con `tushios-updater 0.1.3` su sistema
  installato da ISO7, **senza workaround** (snapshot pre/post e
  rollback vero, anche da GRUB) e dual boot: configurati e auditati
  staticamente, esiti non ancora noti.

## Novità entrate in ISO7 (contenuto verificato, GUI in verifica VM)

Changelog vero rispetto a ISO6 (HEAD `d627072` → `fb00134`, delta
contenuto ISO esatto: 3 file, +29 righe; dettaglio in
[`test-evidence/build/rebuild-7/summary.md`](test-evidence/build/rebuild-7/summary.md)):

- **Fix crash GUI ISO6 — rendering software per greeter e ksplash**:
  `QT_QUICK_BACKEND=software` per il greeter SDDM via
  `GreeterEnvironment` in `etc/sddm.conf.d/20-tushios-theme.conf`
  (unica via: il drop-in systemd di `sddm.service` non si propaga al
  greeter, dimostrato in bisezione T2) e per ksplash via drop-in
  user `plasma-ksplash.service.d/20-tushios-software.conf`. Solo
  greeter/ksplash: **plasmashell e kwin restano GL**. Incondizionato,
  niente detection VM: scena statica, costo trascurabile su hardware
  reale, si evita il percorso GL/driver al login/splash. In guest
  bisezione: greeter CPU 169–183% → 1,5%, RSS ~340 → 146 MiB,
  desktop raggiunto col fix combinato; **nella live ISO7 è in
  verifica ora**.
- **Skel Discover**: `Exec=/usr/lib/DiscoverNotifier --check-delay 20`
  nella maschera autostart (`Hidden=true` invariato: resta spento).
- **Nient'altro**: `iso/packages.x86_64` e `packages/` invariati,
  nessun rebuild dei pacchetti locali (stesse versioni di ISO6),
  pkglist identica (1073), dimensione identica (2.786.983.936 byte).
  Gli altri commit sono forense/bisezione/controllo ISO5 (docs/test).

## Novità entrate in ISO6 (contenuto e sistema verificati; GUI live crash, fix in ISO7)

Changelog vero rispetto a ISO5 (HEAD `336bcba` → `d627072`, dettaglio
in [`test-evidence/build/rebuild-6/summary.md`](test-evidence/build/rebuild-6/summary.md)):

- **Fix dai bug host-side ISO5**: `SNAPPER_CONFIGS` impostato dal
  postinstall (set_kv), `fakeroot` incluso e dichiarato come depends
  dell'updater, launcher Orca visibile con scorciatoia `Meta+Alt+S`
  che sopravvive al primo login, minori (HOME non impostata, parsing
  `snapper list`, indicatore tastiera SDDM).
- **`tushios-calamares-config 0.1.0-13`**: `cups.socket` invece del
  servizio cups sull'installato, checkbox autologin visibile ma
  disattivata di default, impostazioni swap new-style, LUKS `luks1`
  confermata, `ufw default deny routed` nel postinstall.
- **`tushios-updater 0.1.3-2`**: UX aggiornamenti zero-terminale,
  launcher `--apply --pause` senza pkexec esterno, azione di controllo.
- **`tushios-welcome 0.2.0-7`**: scheda «Proteggi i tuoi file» (backup
  utente con **kup**, nuovo in ISO con `libgit2`/`llhttp`), avviso
  Flathub non pronto, lancio update con `--pause`.
- **Firstboot robusto**: retry Flathub/reflector in sessione
  (dispatcher NetworkManager + timer), stamp solo a successo, via la
  dipendenza da `network-online`.
- **Privacy**: feedback KDE spento esplicitamente in skel
  (`FeedbackLevel=0`); `systemd-resolved` mascherato.
- `tushios-branding 0.1.0-6` invariato; scheletro `tushios-keyring`
  **non** incluso in ISO; pacchetti 1069 → **1073**.

## Novità entrate in ISO5 (contenuto, live e pagine verificati; exec mai completata)

- **Calamares**: fix audit B1–B7, `tushios-calamares-config 0.1.0-10`
  (mount/displaymanager, unpackfs kernel, `kernel_params`, LUKS
  automatico `luks1`).
- **Updater 0.1.2** (`tushios-updater 0.1.2-1`): rollback vero
  (`--rollback`) oltre ai fix 0.1.1; dimostrato solo host-side e con
  workaround (vedi sopra), poi evoluto in 0.1.3 in ISO6.
- **Welcome pkgrel5** (`tushios-welcome 0.2.0-5`): sezione Wi-Fi in live.
- **Polish visivo**: accento `#2563EB`, avatar di default, sfondo GRUB
  1920×1080 (`tushios-branding 0.1.0-6`).
- **Accessibilità/layout**: Orca con scorciatoia `Meta+Alt+S`, layout
  tastiera italiano in live.
- **Scanner e file**: Skanpage (+ `sane-airscan`, `nss-mdns`,
  `kdialog`), mimeapps VLC, handler informativo per `.exe`/`.msi`.
- **Sicurezza rete**: avahi senza pubblicazione hinfo/workstation/
  domain, Bluetooth discoverable/pairable con timeout 180 s, IPv6
  privacy (`ipv6.ip6-privacy=2`) in NetworkManager.

## Novità entrate in ISO4 (contenuto verificato; boot UEFI verificato)

- **Plymouth**: splash di avvio con tema TushiOS attivo (hook in
  initramfs live e installato, fallback `plymouth.enable=0` per
  `nomodeset`). In ISO3 lo splash non c'era: boot con schermo nero.
- **LUKS sperimentale**: checkbox di cifratura nel partizionamento
  automatico, generazione **luks1** pinnata (GRUB deve sbloccare la
  root che contiene `/boot`; vedi [`LUKS.md`](LUKS.md)), hook
  `encrypt` condizionale nel postinstall. **Sperimentale**: mai
  installato né avviato cifrato finora; passphrase persa = dati persi,
  ibernazione non supportata.
- **Updater 0.1.1**: audit e fix su rete giù, lock unico, spazio disco,
  precheck, dedupe notifiche (vedi [`UPDATE-ROLLBACK.md`](UPDATE-ROLLBACK.md)).
- **Hardening**: drop-in sysctl, sshd solo-chiave, sudo con `use_pty` e
  timeout (vedi [`SECURITY-AUDIT.md`](SECURITY-AUDIT.md)).
- **Accessibilità e italiano**: Orca + speech-dispatcher + espeak-ng,
  `qt6-translations` (pulsanti Qt in italiano), greeter SDDM navigabile
  da tastiera, contrasto welcome ≥ 4,5:1 (vedi [`I18N-A11Y.md`](I18N-A11Y.md)).
- **KDE Connect** incluso, con regole ufw 1714–1764 tcp+udp solo da LAN
  privata.
- **Font di compatibilità** Carlito/Caladea (sostituti metrici di
  Calibri/Cambria) e sostituzioni font Microsoft in LibreOffice;
  Firefox con policy italiana e uBlock Origin.
- **Menu Start**: Preferiti Kickoff popolati (in run 03 erano vuoti);
  Calamares con palette navy/ciano, QSS e slideshow a 3 slide;
  ottimizzazioni prestazioni per 4 GB (blur KWin ridotto, Baloo
  limitato, notifier Discover mascherato: [`PERF-4GB.md`](PERF-4GB.md)).

## Cosa NON è mai stato testato (elenco esplicito)

- **Esecuzione Calamares end-to-end** (partition/mount/unpackfs/
  bootloader/packages eseguiti da Calamares fino a installazione
  completata e riavvio da disco): su ISO5 bloccata dai reboot host,
  su ISO6 irraggiungibile per il crash GUI live, su ISO7 in verifica
  VM ora. Le pagine ISO5 e l'installato host-side ISO5/ISO6 non la
  sostituiscono.
- **Installazione e avvio con LUKS** (mai installato né avviato
  cifrato), **dual boot reale con Windows** (os-prober/ESP/BitLocker:
  solo audit statico e guida [`DUAL-BOOT.md`](DUAL-BOOT.md)).
- **Hardware fisico** di qualsiasi tipo; **Wi-Fi reale**, audio udibile,
  stampanti, sospensione/ibernazione.
- **GPU NVIDIA** e installazione guidata di `nvidia-open-lts`.
- **Secure Boot firmato**: la ISO non è firmata per Secure Boot, va
  disattivato nel firmware (guida con sbctl in
  [`SECURE-BOOT.md`](SECURE-BOOT.md), mai provata su hardware).
- Guest con **4 GB pieni** (le run sono a 3072 MB per limiti RAM
  dell'host) e con **8 GB** (non eseguibile su questo host),
  VirtualBox, dischi 20/60 GB in matrice completa.
- Installazione di un'app Flatpak da Discover/Flathub; apertura di
  LibreOffice (formato `.docx` predefinito), VLC, GIMP, Kate; rientro
  dal greeter SDDM dopo logout (greeter visto, rientro no).
- Tempi di boot misurati solo in TCG (desktop a ~8–9 minuti): **non
  sono prestazioni reali** e non vanno citati come tali.

## Come buildare

Prerequisiti: Arch Linux, oppure host non-Arch con il chroot dedicato
in `.build-env/archroot/` (bootstrap Arch, archiso 92; setup e limiti in
[`BUILD-ENV.md`](BUILD-ENV.md)). Dettaglio script in
[`../scripts/README.md`](../scripts/README.md).

```bash
scripts/repo.sh            # pacchetti locali (calamares + tushios-*) -> repo/ [tushios]
scripts/build.sh --clean   # ISO dal profilo iso/ -> out/
```

- `calamares` non è nei repo ufficiali Arch: lo pacchettizziamo noi
  (3.4.3) in `packages/calamares/`; se il repo locale è incompleto la
  build si ferma con errore chiaro.
- La build corrente in `out/` è ISO7 (tabella sopra): contenuto
  verificato, validazione GUI in VM in corso (ISO6 preservata in
  `out/*.b15e649f.bak`).

## Come testare

```bash
scripts/test-vm.sh                          # QEMU UEFI, 4 GiB, disco 20 GiB
scripts/test-vm.sh --bios --ram 8 --disk 60 # variante BIOS / 8 GiB / 60 GiB
```

Comando QEMU manuale esatto (UEFI 4 GB, come usato nelle run):
[`QEMU-HOST.md`](QEMU-HOST.md) §4. Matrice e criteri di uscita:
[`TEST-PLAN.md`](TEST-PLAN.md); risultati veri:
[`TEST-REPORT.md`](TEST-REPORT.md); harness automatico in VM:
`scripts/autotest/` (36 controlli PASS nella run 03).

Limiti dell'host di test attuale (Ubuntu, **niente KVM**, ~8 GiB RAM
totali, emulazione TCG): guest 8 GB non eseguibile, guest 4 GB solo a
macchina scarica, tempi non rappresentativi. Dettagli in
[`QEMU-HOST.md`](QEMU-HOST.md).

## Limiti noti e decisioni aperte

| Tema | Stato reale |
|---|---|
| Emulazione TCG | Tutti i test finora sono in TCG senza KVM: validi per correttezza, **non** per prestazioni. Servono KVM o hardware per i tempi veri |
| RAM 4 GB | Obiettivo di prodotto, **non ancora dimostrato**: run a 3072 MB, RAM a riposo ~1,24–1,48 GB è un segnale buono ma non è il test a 4 GB pieni |
| NVIDIA | Driver **non inclusi** nella ISO; di serie driver open Mesa/Nouveau, installazione guidata di `nvidia-open-lts` dalla welcome (mai testata su hardware). Schede pre-GTX 900 non supportate dal driver open. Primo boot hardware reale (ASUS X541U, ISO10 live): Plymouth ~70 s poi nero, forense e protocollo in [`HARDWARE-ASUS-X541U.md`](HARDWARE-ASUS-X541U.md) |
| Secure Boot | **Non supportato** in v0.1-alpha: la ISO non è firmata per Secure Boot, potrebbe servire disattivarlo nel firmware |
| LUKS | **Sperimentale** (luks1, da ISO4): configurato anche in ISO7, installazione cifrata mai eseguita (in verifica VM su ISO7), mai registrata come riuscita |
| Firma GPG | **Nessuna chiave generata** (decisione/custodia umana, F0-4): pacchetti locali e ISO non firmati. Il repo `[tushios]` è `Optional TrustAll` **solo** nel `pacman.conf` di build; nella live la sezione è disattivata. Mai distribuire una ISO con TrustAll attivo sul sistema installato |
| Plymouth | Splash **attivo da ISO4**, visto a schermo nei boot ISO4, ISO5 e ISO6 (live e installato) PASS; in ISO7 contenuto riverificato, resa da riverificare nel boot ISO7 in corso |
| Sessione grafica | Plasma 6.8 è **Wayland-only**: nessuna sessione X11 di riserva, app X11 via XWayland. Greeter SDDM e ksplash in rendering **software** da ISO7 (crash llvmpipe ISO6, bisezione); plasmashell/kwin restano GL — su hardware reale il greeter software è da riverificare a vista |
| Pubblicazione | Nessuna ISO pubblicata, nessun tag `v0.1-alpha`: criteri di uscita in `TEST-PLAN.md` §8 non ancora soddisfatti |

## Milestone raggiunti / in corso / prossimi passi

**Raggiunti:** ambiente di build riproducibile (chroot Arch); sette
ISO buildate; live UEFI+BIOS con desktop completo verificato (ISO3,
B-01..B-10 PASS, autotest 36 PASS); boot ISO4 UEFI PASS completo
(Plymouth, Preferiti, Calamares, autotest 36/0/3); boot live e pagine
Calamares ISO5 PASS (run 05, autotest live 36/0/3); sistema installato
host-side ISO5 con autotest finale 49 PASS e rollback PASS con
workaround; ISO6 con contenuto verificato e **sistema PASS**
(installato host-side autotest root 46/1/7/3, snapper senza
workaround) ma **GUI live crash** (desktop mai raggiunto, autotest
live 33/3); **bisezione ISO6** con controllo ISO5 PASS e fix
software greeter/ksplash dimostrato in guest (CPU 183% → 1,5%);
screenshot veri dichiarati (ISO3 in `screenshots/`, ISO4 in
`test-evidence/boot-uefi-04/`, live ISO5 in
`test-evidence/boot-uefi-05/`, ISO6 solo GRUB/Plymouth/diagnostica/
bisezione in `test-evidence/boot-uefi-06/`, nessuno ISO7); ISO7
buildata da `fb00134` con contenuto verificato 63 PASS / 0 FAIL
(SHA256 `fb5fc1b9…ad71e1`, 1073 pacchetti).

**In corso:** ISO8 validazione live Run08: kwin intermittente
(5/6 login morti nonostante LP_NUM_THREADS=1, 1 sessione >=10 min
con welcome), Calamares/installato/BIOS pendenti; gate Wine/GitHub
bloccato da stabilita' sessione (TEST-REPORT Run 08).

**Prossimi passi, in ordine:**

1. Boot test ISO7 UEFI+BIOS registrato in `TEST-REPORT.md` (desktop/
   welcome/Start raggiunti, ksplash senza SIGSEGV, greeter CPU ~1,5%,
   autotest live senza regressioni) con screenshot ISO7 dichiarati.
2. **Esecuzione Calamares end-to-end** su ISO7 (UEFI/Btrfs e BIOS),
   riavvio da disco, controlli post-installazione (residui live,
   autolock, GRUB, snapper): è il buco principale, su ISO5 bloccata
   dai reboot host e su ISO6 dal crash GUI.
3. Installazione con LUKS e avvio cifrato su ISO7; poi aggiornamento
   con snapshot pre/post e rollback (updater 0.1.3 / GRUB) **senza
   workaround**, almeno una volta; dual boot reale con Windows.
4. Matrice completa dove l'host lo consente (4 GB pieni; 8 GB richiede
   altro host o deroga scritta), poi hardware fisico (Wi-Fi, audio,
   NVIDIA, Secure Boot, greeter software su GPU vera).
5. Chiave GPG, firma pacchetti/ISO, tag `v0.1-alpha` e pubblicazione
   (processo in [`RELEASE-PROCESS.md`](RELEASE-PROCESS.md)).

Stato task per task: [`ROADMAP-CHECKLIST.md`](ROADMAP-CHECKLIST.md).
Note di rilascio (bozza onesta, non pubblicabile finché restano TODO):
[`RELEASE-NOTES-v0.1.md`](RELEASE-NOTES-v0.1.md).
