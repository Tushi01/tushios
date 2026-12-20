# TushiOS — Piano eseguibile test installazione completa (H1)

> Scopo: eseguire **senza improvvisazione** T-INS-01 (installazione completa
> UEFI/Btrfs disco intero) e T-INS-04 (post-installazione) di
> `docs/TEST-PLAN.md` su **questo host**: QEMU 8.2, **niente KVM, solo TCG**
> (~400 MIPS/vCPU, `docs/QEMU-HOST.md`), guest **UEFI 3072 MB RAM
> file-backed**, smp 2, vga virtio, disco qcow2 **20 GB** (caso minimo) e
> poi **60 GB** (disco ampio). Script host in `scripts/autotest/install/`
> (README lì). Config Calamares di riferimento:
> `packages/tushios-calamares-config/` (settings/modules/postinstall letti
> per questo piano). Evidenze di partenza: run `boot-uefi-01/02`,
> `boot-bios-01/02` in `docs/test-evidence/` e `docs/TEST-REPORT.md`.

## 1. Gate prima di partire (tutti obbligatori)

1. **Nessun altro QEMU, nessuna build in corso.** Host 4 vCPU/7,8 GiB RAM:
   due guest TCG o build+guest insieme = tempi inutilizzabili e rischio
   OOM. Gli script rifiutano di partire con un altro `qemu-system-x86_64`
   vivo (`--allow-concurrent` solo consapevolmente, e va dichiarato nel
   report: i tempi di quella run non valgono).
2. **QEMU+OVMF presenti**: `qemu-system-x86_64 --version`,
   `ls /usr/share/OVMF/OVMF_CODE_4M.fd`. ⚠️ Al momento della scrittura di
   questo piano (2026-12-19 sera) **QEMU non risulta installato** su questo
   host (VM sostituita dopo `docs/QEMU-HOST.md`): reinstallare con la
   ricetta mirata di QEMU-HOST §2 (update su un solo mirror + install
   `qemu-system-x86 qemu-utils ovmf`, ~24 s) prima della run.
3. **ISO identificata**: nome file + `sha256sum` registrati nel report;
   ISO costruita da un commit noto (annotare HEAD). Niente ISO "di mezzo"
   mentre un altro agente rebuilda.
4. **Spazio disco host ≥ 25 GiB liberi** nella run-dir: qcow2 cresce fino
   alla dimensione reale dell'installato (stima 8–15 GiB), `guest-ram.bin`
   3 GiB, screenshot. `df -h out/qemu-runs/`.
5. **MemAvailable**: con RAM file-backed il guest parte anche con
   MemAvailable ~1 GiB (provato nelle run 01/02), ma pagina su disco e
   rallenta. Preferire host scarico; registrare `free -m` a inizio run.
6. **Budget tempo riservato**: 2,5–3 h wall per la run 20 GB completa
   (installazione + boot da disco + autotest + snapshot, §6). Non iniziare
   se non si può arrivare in fondo: una installazione TCG interrotta a
   metà unpackfs non prova nulla e va rifatta da disco vuoto.

Matrice ridotta su questo host (il resto resta in TEST-PLAN, da fare su
KVM/hardware): M1-like = UEFI/3072 MB/20 GB (RAM sotto i 4 GB di matrice:
dichiararlo, welcome richiede 2 GiB min/4 consigliati, quindi è un test
*valido ma non M1*), M5-like = UEFI/3072 MB/60 GB. BIOS (T-INS-03),
ext4 (T-INS-02), dual-boot (T-INS-05) **fuori** da questo piano.

## 2. Strategia di automazione Calamares (decisione)

Calamares **non ha un vero unattended** (niente preseed/kickstart): utente,
password e scelta disco non sono preimpostabili da config in modo
supportato — `users.conf` non ha chiavi per nome/password preimpostati, e
inventarle rischierebbe di essere ignorate in silenzio. Quindi:

| Livello | Cosa | Quando | Valore probatorio |
|---|---|---|---|
| **1 — Stock guidato (primario)** | ISO di rilascio così com'è, Calamares guidato screenshot-by-screenshot con tastiera (§5) | Prima run su ogni ISO candidata | **È il test vero** T-INS-01: percorso utente reale, default reali |
| **2 — Config di test ridotta** | `apply-test-config.sh` nella live prima di lanciare l'installer: sequenza welcome→partition→users→finished, `prompt-install: false`, `initialPartitioningChoice: erase`, timeout postinstall 3600 s | Regressioni ripetute, o se il livello 1 si incaglia su pagine già verificate | Exec identico allo stock (stessi moduli/ordine), ma pagine locale/keyboard/summary non verificate in quella run: **non sostituisce** una run livello 1 per il criterio di uscita |
| 3 — Script replica (piano B) | Installazione via shell che replica partition/unpackfs/postinstall/bootloader (§10) | Solo diagnosi se GUI ingestibile | **Non è un PASS** T-INS-01 in nessun caso |

Perché il livello 1 è fattibile senza eroismi: i default stock sono già
quelli voluti — locale Europe/Rome→it_IT senza geoip, tastiera `it`,
filesystem default **btrfs**, swap default **none** (zram), ESP 512 MiB,
nessun autologin preselezionato, hostname `tushios-pc`. Le uniche pagine
con input vero sono **partition** (scegliere "cancella disco":
`initialPartitioningChoice: none` è una scelta prodotto consapevole) e
**users** (nome/utente/password). Locale/keyboard/summary sono "Avanti"
con verifica visiva.

Regole di interazione (imparate dalle run 01/02):

- **Tastiera prima del mouse.** I click via tablet nelle run precedenti
  non hanno funzionato (welcome "Chiudi" mai chiuso). Causa probabile:
  `mouse_move` HMP con device assoluto vuole coordinate **0..32767**, non
  pixel — `monitor.py click` converte, ma va comunque calibrato con uno
  shot prima/dopo il primo click di ogni run. Finché non è calibrato:
  Tab/Shift-Tab/frecce/Invio, con shot di verifica a ogni cambio pagina.
- **Mai sequenze cieche**: ogni azione = attesa proporzionata (§6) + shot
  nominato + confronto con l'atteso di §5. In TCG la GUI risponde con
  secondi–decine di secondi di ritardo: un Invio "perso" di solito è solo
  lento, **non** reinviare subito (doppio Avanti = pagina saltata).
- **Risoluzione attesa 1280×800** (virtio-vga, run 01/02). Se lo shot ha
  altra risoluzione, le coordinate di §5 non valgono: ricalibrare o usare
  solo tastiera e annotarlo.
- Finestra Calamares attesa circa x 125–1155, y 125–665; bottoni in basso
  a destra: Indietro ≈ (935,645), **Avanti ≈ (1010,645)**, Annulla ≈
  (1100,645) (misurati su `shot-calamares3.png` run uefi-02; la finestra
  può spostarsi se welcome/Konsole sono aperte: chiuderle prima, §5 P3).

## 3. Parametri fissi del test

| Voce | Valore | Perché |
|---|---|---|
| Utente | `tester` | Non collide con l'utente live `tushios` (già esistente in `/etc/passwd` copiato da unpackfs: non selezionabile, uid nuovo sarà 1001, cosmetico) |
| Nome completo | `Utente Test` | `doFullName: true`; verificare che l'autosuggest username venga sovrascritto con `tester` |
| Password | `<password-di-test>` | 15 caratteri, maiuscole+minuscole+cifre: supera `requireStrongPasswords`/`allowWeakPasswords: false`. **Nessun simbolo**: sendkey invia scancode posizione-US, i simboli cambiano col layout guest IT; lettere (QWERTY) e cifre unshifted coincidono. Non contiene lo username |
| Hostname | `tushios-pc` (default, non toccare) | Template `users.conf` |
| Autologin | **deselezionato** (default `setAutoLogin: false`, verificare visivamente) | Post-install deve chiedere password a SDDM (T-INS-04) |
| Lingua/locale | Italiano (Italia), Europe/Rome | Default stock; verifica T-INS-07 nella run livello 1 |
| Tastiera | Italiana, pc105 | Default stock |
| Partizionamento | Cancella disco intero, GPT, ESP 512 MiB FAT32 `/boot/efi`, root **btrfs** resto del disco, swap **nessuno** | `partition.conf`; atteso §7 |
| Rete | NAT QEMU attiva (installazione offline-capable: unpackfs da squashfs, `packages` senza update) | L'avviso "non connesso" in welcome è stato rimosso dal check (falso positivo run uefi-02); se ricompare è un bug da riportare, non un blocco |

La password è di test e **non è più scritta in chiaro in questo piano**
(segnaposto `<password-di-test>`: valore forte senza simboli, annotato
fuori repo; nessuna procedura automatizzata dipende dal valore nei
documenti): mai riusarla altrove, e la VM non va esposta (hostfwd ssh
solo su 127.0.0.1 host). Nota: il valore storico resta nella storia
GitHub già pubblicata — è una password usa-e-getta da VM di test, da
considerare bruciata e mai riusare.

## 4. Preparazione (host)

```sh
cd ~/workspace/tushios
# gate §1: pgrep -a qemu-system-x86_64 (vuoto), df -h, free -m, sha256sum ISO
scripts/autotest/install/make-disk.sh --size 20 \
    --out out/qemu-runs/install-20/disk.qcow2
scripts/autotest/install/run-install.sh \
    --iso out/tushios-<data>-x86_64.iso \
    --disk out/qemu-runs/install-20/disk.qcow2 \
    --run-dir out/qemu-runs/install-20
```

- `run-install.sh` lascia la VM viva in background (pid in
  `out/qemu-runs/install-20/qemu.pid`, comando esatto in
  `command-install.txt`, seriale in `serial-install.log`). Interazione:
  `scripts/autotest/install/monitor.py --run-dir out/qemu-runs/install-20 …`
  (sotto: `mon` = quel prefisso).
- `-no-reboot` attivo: al riavvio finale di Calamares QEMU **esce** da
  solo. Se invece si deseleziona "riavvia ora" nella pagina finished,
  chiudere con `mon quit` dopo lo shot finale.
- Screenshot di boot a t+60/240/420/600 s (`mon shot 00-boot-<t>s`):
  atteso GRUB con tema entro ~10 s, poi nero lungo (niente Plymouth),
  welcome/desktop a **360–540 s** (misurato run 01/02). Non dichiarare
  hang prima di 15 min a host scarico.
- Solo livello 2: prima di lanciare Calamares, in Konsole guest
  (`ctrl-alt-t`, attesa ~70 s per la finestra) applicare l'overlay via
  HTTP NAT (metodo provato run uefi-02):
  host `cd scripts/autotest && python3 -m http.server 18080` (altro
  terminale, chiuderlo dopo), guest
  `curl -O http://10.0.2.2:18080/install/apply-test-config.sh`,
  `curl -O http://10.0.2.2:18080/install/test-config/settings.conf`,
  `sudo bash apply-test-config.sh ./settings.conf`.
  Prima però `diff` dell'exec contro lo stock (drift = run non valida,
  vedi header di `test-config/settings.conf`).

## 5. Sequenza Calamares screenshot-by-screenshot (livello 1)

Tempi = attesa dopo l'azione prima dello shot, TCG a host scarico.
"Avanti" = prima provare `key ret` (bottone di default), shot di verifica;
se la pagina non cambia dopo 60 s, `key tab` + shot per vedere il focus,
ripetere fino ad Avanti, poi `key ret` (o `key spc`). In alternativa,
dopo calibrazione, `click 1010 645`. Registrare nel report quale metodo
ha funzionato a ogni pagina: è l'informazione che rende la run successiva
ripetibile.

| # | Azione | Attesa | Shot | Atteso / verifica |
|---|---|---|---|---|
| P1 | (boot) nessuno | fino a desktop, §4 | `01-desktop` | Desktop Win11 con pannello (se sfondo nero senza pannello: B-01 non risolto su questa ISO — **fermarsi**, il test installazione su desktop rotto non è rappresentativo; riportare e basta) |
| P2 | Chiudi welcome: `key alt-f4` con welcome a fuoco (click su titolo se serve) | 30 s | `02-desktop-pulito` | Solo desktop, icona installer visibile, niente finestre |
| P3 | Doppio click icona installer **oppure** `key ctrl-alt-t`, attesa Konsole, `type pkexec calamares`, `key ret` | 60–180 s | `03-calamares-avvio` | Finestra "TushiOS Programma di installazione". Se compare dialogo autenticazione pkexec: password **vuota** + Invio (comportamento run uefi-02; con fix B-10 potrebbe non comparire: annotare quale) |
| P4 | Nessuna (pagina Benvenuto) | — | `04-welcome` | Titolo senza parola "Calamares", lingua "italiano (Italia)", requisiti **tutti verdi**: spazio ≥12 GiB (disco 20/60), RAM 2,8 GiB ≥2 richiesti. Rosso su disco = disco non attaccato/rilevato: stop, diagnosi host. Avviso internet = bug (check rimosso) |
| P5 | Avanti | 30–60 s | `05-locale` | Mappa/fuso Europe/Rome, formato italiano. Non toccare nulla |
| P6 | Avanti | 30–60 s | `06-keyboard` | Layout italiano selezionato; campo di prova vuoto (non digitare: eviterebbe solo confusione layout) |
| P7 | Avanti → pagina Partizioni. Selezionare **"Cancella disco"** (frecce/Tab+spc, o click calibrato sulla riga) | 60–120 s dopo selezione | `07-partition` | Barra anteprima: ESP 512 MiB + root btrfs resto disco; dropdown filesystem = **btrfs**; swap = **nessuno**; disco = /dev/vda 20 (o 60) GiB. Se btrfs/swap differiscono: correggerli dai dropdown e annotare (default sbagliato = bug config) |
| P8 | Avanti | 30–60 s | `08-users` | Pagina utenti vuota, autologin deselezionato |
| P9 | Compilare in ordine con Tab tra i campi, shot dopo ogni campo critico: Nome completo `Utente Test` → username (cancellare autosuggest: `key ctrl-a`, `type tester`) → hostname verificare `tushios-pc` → password `<password-di-test>` → conferma identica. **Non** toccare autologin | 15–30 s/campo | `09-users-compilato` | Nessun indicatore rosso (password forte accettata, username valido); autologin ancora deselezionato. Rosso su password = annotare messaggio esatto (T-INS-09), correggere solo se è un errore di digitazione |
| P10 | Avanti → Riepilogo | 30–60 s | `10-summary` | Riepilogo coerente: disco intero, ESP+btrfs, utente tester, locale IT. **Ultimo punto di non ritorno**: ricontrollare disco/size prima di procedere |
| P11 | "Installa" + conferma dialogo `prompt-install` | 60 s | `11-install-inizio` | Progress bar/slideshow partiti, percentuale >0 o fase partition/mount |
| P12 | Nessuna interazione. Shot ogni ~5 min | vedi §6 | `12-install-<min>m` | Fasi in ordine: partition/mount → **unpackfs (la lunga)** → … → postinstall/mkinitcpio → grubcfg/bootloader → packages (rimozione) → umount. Annotare % e fase a ogni shot nel log tempi |
| P13 | Pagina finale: "riavvia ora" preselezionato (`finished.conf`), confermare (Invio/click Fine) | 60–180 s | `13-finished` | QEMU esce da solo (`-no-reboot`): verificare pid morto lato host. Se resta in live: shot, poi `mon quit` |

Livello 2: saltare P5/P6/P10 (pagine assenti), P7 con "cancella disco"
già preselezionato (verificare comunque barra/filesystem/swap), P11
senza dialogo di conferma. Tutto il resto identico.

Errori durante exec: Calamares mostra dialogo con messaggio — **shot
prima di cliccare qualsiasi cosa**, poi recuperare il log guest
`/root/.cache/calamares/session.log` (Konsole live, copiarlo via HTTP
inverso o leggerlo a schermo a pezzi; la seriale non lo contiene).
Un errore exec = run FAIL (§9), non si "riprova Avanti".

## 6. Tempi stimati TCG e soglie di intervento

Stime da misure run 01/02 (boot→welcome 360–540 s, finestra Konsole
~70 s, Dolphin ~70 s, Firefox ~180 s) e ordini di grandezza TCG
(~10× più lento del nativo). Da sostituire con i tempi reali alla prima
run completata.

| Fase | Stima TCG | Soglia "qualcosa non va" |
|---|---|---|
| Boot ISO → desktop | 6–10 min | >15 min senza desktop (host scarico) |
| Lancio Calamares → welcome | 1–3 min | >5 min |
| Pagine P4–P10 (con shot) | 10–20 min | — (dipende dall'operatore) |
| partition+mount+mkfs.btrfs | 1–3 min | >10 min |
| **unpackfs** (squashfs ~2,6 GiB ISO → ~8–10 GiB su disco, decompressione emulata) | **20–60 min** | % ferma >20 min **e** qcow2 non cresce (`ls -lh disk.qcow2` ogni 5 min lato host) e CPU QEMU bassa |
| machineid/fstab/locale/keyboard/users/networkcfg/hwclock/services | 2–5 min totali | >15 min |
| shellprocess postinstall (include **mkinitcpio -P**: initramfs zstd per linux-lts, eventuale secondo kernel) | 5–15 min | ⚠️ Timeout stock **900 s**: se mkinitcpio TCG lo supera, l'installazione fallisce per limite d'ambiente. Livello 2 lo alza a 3600 s. Su hardware reale 900 s sono larghi: un timeout solo-TCG va riportato come tale, non come bug prodotto, ma la run livello 1 resta FAIL/non conclusiva |
| grubcfg+bootloader (grub-install UEFI + grub-mkconfig + os-prober) | 2–6 min | >15 min |
| packages (pacman rimuove calamares/config/live-only) | 2–8 min | >15 min |
| **Totale exec P11→P13** | **35–90 min** | >2 h: abortire con shot+log, run non conclusiva |
| Boot da disco → SDDM | 4–9 min | >15 min |
| Login SDDM → desktop | 2–5 min | >10 min |
| Autotest installed completo | 3–8 min | timeout per-comando già nello script |

Durante unpackfs l'host può verificare avanzamento senza disturbare il
guest: crescita `disk.qcow2`, CPU del pid QEMU (`top -p`), shot ogni
5 min. Non aprire altre VM/build "nel frattempo" (gate §1 vale per
tutta la run).

## 7. Verifiche post-installazione (fase 2)

```sh
scripts/autotest/install/run-disk.sh \
    --disk out/qemu-runs/install-20/disk.qcow2 \
    --run-dir out/qemu-runs/install-20
```

Stessa run-dir = stessa `OVMF_VARS.fd` (boot entry EFI "TushiOS" creata
da grub-install; fallback EFI attivo in config). **Nessuna ISO
attaccata**: se parte una live, è un errore di procedura.

| # | Verifica | Come | Atteso |
|---|---|---|---|
| V1 | Menu GRUB | Shot ravvicinati nei primi ~30 s (timeout GRUB 5 s, in TCG la finestra è più larga); se serve fermarlo: `key down` appena compare, poi `key up`+`ret` per partire | Voci TushiOS (linux-lts) + opzioni avanzate; niente voce live/ISO. Shot `20-grub` |
| V2 | Boot da disco senza ISO | Attesa §6, shot | SDDM tema TushiOS, **richiesta password** (niente autologin), utente tester presente. Shot `21-sddm` |
| V3 | Login con password | Click/Tab su campo password, `type <password-di-test>`, `key ret` | Desktop Win11, skel applicato (pannello centrato, sfondo, icone), **nessuna icona installer**, nessuna welcome live. Shot `22-desktop-installato` |
| V4 | Autotest installed | Konsole `ctrl-alt-t`; portare lo script via HTTP NAT come in §4 (`curl -O http://10.0.2.2:18080/tushios-autotest.sh` servendo `scripts/autotest/`), poi `sudo bash tushios-autotest.sh --mode installed --wait 120 --serial /dev/ttyS0` (password sudo = quella di tester: **deve chiederla**) | Exit 0, nessun FAIL. In particolare INST-01 root btrfs `subvol=@`, INST-02 subvolumi `@ @home @snapshots` (+`@var_log`), INST-03 snapper config root, INST-05 fstab coerente, INST-06 niente autologin/residui live, INST-06b root bloccato. INST-04 WARN atteso finché non c'è uno snapshot (V7). Parser host su `serial-disk.log` |
| V5 | Residui live (mirati) | In Konsole: `pacman -Q calamares tushios-calamares-config` (assenti), `ls /etc/sudoers.d/` (niente `*live*`, sì regola wheel), `ls /etc/sddm.conf.d/` (niente `10-tushios-live.conf`), `id tushios` (assente), `hostname` (`tushios-pc`), `localectl`/`timedatectl` (it_IT, Europe/Rome), `zramctl` (~1,4 GiB zstd su 3072 MB), `sudo ufw status` (deny incoming), `flatpak remotes` (flathub; se assente per timeout rete in postinstall: WARN documentato, riprovare a mano), `df -h /` (spazio utile su 20 GB) | Come atteso a sinistra; ogni scarto = bug o WARN motivato nel report |
| V6 | Partizionamento reale | `lsblk -f`, `btrfs subvolume list /`, `findmnt / /home /.snapshots /var/log /boot/efi` | GPT: vda1 ESP 512 MiB vfat `/boot/efi`, vda2 btrfs resto disco; subvolumi `@ @home @snapshots @var_log` montati ai rispettivi mountpoint, opzioni `compress=zstd:1,noatime` |
| V7 | Snapshot + GRUB | `sudo snapper -c root create -d "primo"` (o `tushios-update`), `snapper -c root list`, poi riavvio guest (`sudo reboot`, QEMU resta vivo) e shot menu GRUB come V1 | Snapshot elencato; al riavvio voce/sottomenu snapshot grub-btrfs presente. Shot `23-grub-snapshot`. Rieseguire autotest `--only INST`: INST-04 deve diventare PASS |
| V8 | Secondo boot pulito | Login di nuovo dopo V7 | Desktop come V3, `systemctl --failed` vuoto (o unità VM-only documentate) |

Chiusura: spegnimento pulito dal menu o `mon powerdown`, attesa uscita
QEMU, `rm out/qemu-runs/install-20/guest-ram.bin`. **Conservare** disco
qcow2 e run-dir finché il report non è chiuso (serve per diagnosi);
cancellarli è una decisione esplicita successiva.

Run 60 GB: identica, `--size 60`, run-dir `install-60`. Da fare **dopo**
un PASS 20 GB (in TCG ogni run costa ore): verifica che nulla assuma i
20 GB, spazio snapshot/Flatpak, stessi criteri. Non farle in parallelo.

### 7.1 Autotest installed rafforzato (audit Calamares B1–B7)

Oltre a INST-01…06, l'autotest `--mode installed` esegue INST-07…17
(aggiunti 2026-12-20 dai fix `4388686` e dagli audit perf/default-apps/
i18n). In live sono tutti SKIP. Come leggerli:

| ID | Prova | FAIL vs WARN |
|---|---|---|
| INST-02 (rafforzato) | subvolumi `@ @home @snapshots @var_log` | `@var_log` assente ora è FAIL (mount.conf B3), non più solo nota |
| INST-07 | `/boot/vmlinuz-linux-lts` + `initramfs-linux-lts.img` >1 MiB, preset mkinitcpio coerente (B1) | FAIL se manca/è vuoto o preset punta altrove |
| INST-08 | cmdline voce GRUB default: `root=`, `rootflags=subvol=/@`, `quiet splash loglevel=3 rd.udev.log_level=3 systemd.show_status=false vt.global_cursor_default=0`; niente `archisobasedir/cowspace/copytoram/rd.luks.*`; `cryptdevice=`+`GRUB_ENABLE_CRYPTODISK=y` solo se root LUKS (B2/B5) | FAIL su grub.cfg; WARN se solo `/etc/default/grub` è disallineato (il prossimo grub-mkconfig perderebbe i parametri) |
| INST-09 | fstab per mountpoint: subvolume esatto, `compress=zstd:1,noatime`, ESP `umask=0077` (B3) | FAIL entry/subvol/compress/umask; WARN compress con livello diverso da `:1` |
| INST-10 | mount reali `/ /home /.snapshots /var/log` dai subvolumi attesi con compress/noatime | FAIL se non montato o subvolume sbagliato (su ext4/xfs SKIP) |
| INST-11 | snapper config `root` (`SUBVOLUME=/`, `FSTYPE=btrfs`) + `snapper list` leggibile | FAIL config incoerente/lista rotta; 0 snapshot è PASS qui (INST-04 resta WARN pre-snapshot) |
| INST-12 | `is-enabled`: NetworkManager, sddm, ufw, grub-btrfsd, snapper-*.timer, reflector.timer, fstrim.timer, systemd-oomd, bluetooth, cups.socket; niente `flatpak-system-helper` in `multi-user.wants` (B4/perf) | FAIL se un'unità non è enabled o flatpak-helper è in wants; **WARN atteso** finché `cups.service` resta enabled da services-systemd (finding perf: atteso solo `cups.socket`, cupsd non residente) |
| INST-13 | hostname `tushios-pc`, machine-id 32-hex rigenerato (non `uninitialized`), utente live `tushios` assente, polkit `49-tushios-live.rules` assente | FAIL su ciascuno; WARN se hostname manca in `/etc/hosts` o dbus machine-id diverge. Hostname cambiato consapevolmente in Calamares = FAIL da triagare, non bug. Il confronto machine-id con la live resta manuale (§4 audit) |
| INST-14 | `LANG=it_IT.UTF-8`, `KEYMAP=it`, TZ `Europe/Rome`; layout sessione `kxkbrc`/X11 `it` | FAIL su LANG/KEYMAP/TZ (default installazione); WARN sul layout di sessione, che dipende da Calamares (I18N-A11Y §4.3) |
| INST-15 | `tushios-update --version` = `0.1.2`, `--rollback` in `--help` | FAIL se versione diversa (allineare qui a ogni bump) o rollback non documentato |
| INST-16 | mimeapps utente: pdf=Okular, docx=LibreOffice Writer, mp4=`vlc.desktop` (non `org.videolan.VLC`), zip=Ark, heif=Gwenview; desktop file dichiarati esistenti; incrocio `xdg-mime` come utente (pdf/mp4/heic) | FAIL default sbagliato o desktop file assente; WARN se solo `xdg-mime` non concorda (es. alias heic non risolto) |
| INST-17 | binding `[orca.desktop] _launch=Meta+Alt+S` in `kglobalshortcutsrc` utente + orca installato | FAIL se binding assente/diverso; l'attivazione reale e la voce IT restano prova manuale in VM |

Restano solo screenshot/manuali in VM: menu GRUB e voce snapshot
(INST-04 prova le voci in `grub-btrfs.cfg`, non i pixel), SDDM che
chiede password / autologin checkbox ON (B6), layout tastiera
digitando `àèéìòù`, Orca che parla, doppio click reale sui file
campione (DEFAULT-APPS checklist), resa pannello/wallpaper.

## 8. Evidenza da salvare

Nella run-dir (`out/qemu-runs/install-<size>/`): `command-*.txt`,
`started-*.txt`, `serial-*.log`, `qemu-*.log`, `shots/*.png` (nomi §5/§7),
`OVMF_VARS.fd`, `disk.qcow2`. Nel report (`docs/TEST-REPORT.md`, template
TEST-PLAN §9): ISO+SHA256+commit, livello 1/2 (+deviazioni: timeout
3600, click vs tastiera), tempi per fase (§6 riempita coi reali),
tabella T-INS-01/04/07, output parser autotest, bug aperti. Gli shot
chiave vanno copiati in `docs/test-evidence/install-<size>-<n>/` come per
le run boot.

## 9. Criteri PASS / FAIL

**PASS T-INS-01** (tutti): Calamares stock (livello 1) completa
welcome→finished senza errori né interventi correttivi non previsti da
§5; partizionamento come §3/V6; riavvio senza ISO → GRUB → SDDM →
login con password → desktop con skel e senza icona installer.
**PASS T-INS-04**: V4 senza FAIL, V5/V6 conformi, V7 snapshot+voce GRUB
funzionanti. WARN ammessi solo se previsti qui (INST-04 pre-snapshot,
Flathub da rete, unità VM-only) e motivati.

**FAIL** (uno basta): errore exec Calamares; desktop live rotto (P1);
requisiti welcome rossi con disco corretto; default partition diversi da
btrfs/swap-none; password di test rifiutata senza motivo; boot da disco
impossibile o solo via menu OVMF manuale (boot entry assente e fallback
non funzionante); autologin attivo; sudo senza password; account live
residuo; calamares ancora installato; subvolumi/snapper assenti su root
btrfs; autotest FAIL non spiegato. **Non conclusiva** (né PASS né FAIL
prodotto): timeout shellprocess 900 s solo-TCG, abort per tempi §6,
contesa host scoperta a posteriori, drift config livello 2. Ogni FAIL →
report bug TEST-PLAN §10 con shot e log Calamares.

## 10. Piano B — se la GUI Calamares è ingestibile via sendkey

Trigger: dopo 2 tentativi livello 1 (o 1 livello 1 + 1 livello 2) non si
riesce a superare in modo affidabile una pagina (focus imprevedibile,
click non calibrabili, digitazione persa), **oppure** i tempi TCG
rendono ogni iterazione >2 h. In ordine:

1. **B1 — Livello 2 spinto**: overlay §2 + eventuale rimozione anche
   della pagina welcome dal `show` (resta il controllo requisiti?
   no: senza welcome si perde la verifica requisiti — accettabile solo
   in diagnosi). Riduce l'interazione a partition+users.
2. **B2 — Diagnosi via script replica** (archinstall-like, scritto al
   momento in `scripts/autotest/install/` se serve, **solo diagnosi**):
   da live, via Konsole/HTTP, script root che replica fedelmente
   l'exec Calamares: sgdisk GPT (ESP 512 MiB + root), mkfs.vfat/btrfs,
   subvolumi `@ @home @snapshots @var_log`, mount con
   `compress=zstd:1,noatime`, `unsquashfs` di
   `/run/archiso/bootmnt/arch/x86_64/airootfs.sfs` escludendo
   `home/tushios`, fstab da UUID, useradd tester/wheel + password,
   hostname/locale/keyboard, servizi enable, **lo stesso**
   `/etc/calamares/scripts/postinstall.sh` in chroot, grub-install
   UEFI `--bootloader-id=TushiOS` + grub-mkconfig con os-prober,
   rimozione pacchetti live. Poi fase 2 §7 identica.
   Valore: isola se unpackfs/postinstall/bootloader/sistema installato
   funzionano, separando i bug prodotto dai bug di automazione GUI.
   **Non** valida: pagine Calamares, modulo partition/users, prompt,
   errori utente. Nel report va scritto "installazione via replica,
   T-INS-01 NON superato".
3. **B3 — Cambiare canale di interazione**: host con KVM (tempi ÷10,
   GUI fluida, click affidabili) o hardware fisico 4 GB — che è comunque
   richiesto da TEST-PLAN §7 prima della release. Se B1/B2 mostrano che
   il prodotto installa, B3 è la via per chiudere T-INS-01, non altri
   giri di sendkey in TCG.

## 11. Rischi noti specifici di questa run

- **Timeout postinstall 900 s** (§6): il rischio singolo più probabile
  di fallimento livello 1 in TCG.
- **pkexec/password vuota** (P3) e **desktop B-01** (P1): dipendono dai
  fix nell'ISO in rebuild; verificare dai primi shot, non assumere.
- **os-prober** in grub-mkconfig può essere lento in TCG anche senza
  altri OS; è dentro la stima bootloader §6.
- **Flatpak remote-add** in postinstall ha timeout 60 s non fatale:
  in TCG/rete NAT può fallire → V5 lo ricontrolla, non è un FAIL da solo.
- **uid 1001** per tester e nome `tushios` non selezionabile: attesi
  (postinstall rimuove l'account live), non bug.
- **RAM 3072 < matrice 4 GB**: welcome la segnala come sotto i 4
  consigliati ma sopra i 2 richiesti; zram ~1,4 GiB. Dichiarare nel
  report; il giudizio prestazioni 4 GB resta T-PERF su KVM/hardware.
