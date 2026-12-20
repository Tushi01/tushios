# Autotest TushiOS in VM (workstream E2)

Harness che gira **dentro** la VM (live da ISO o sistema installato),
verifica in sola lettura servizi, utente, skel, app, zram, locale,
RAM/boot e — se installato — Btrfs/snapper/GRUB, e scrive una riga
`[PASS|FAIL|WARN|SKIP] <ID> … :: <evidenza>` per controllo su stdout,
su file e sulla seriale (`ttyS0`), così l'host QEMU raccoglie tutto in
`serial.log` senza dover leggere screenshot.

| File | Ruolo |
|---|---|
| `tushios-autotest.sh` | Lo script guest (bash, sola lettura). `--help` per le opzioni |
| `tushios-autotest.service` | Template unità systemd per la **ISO di test** (metodo A) |
| `parse-autotest-log.py` | Lato host: da `serial.log` a tabella Markdown/JSON per il report |

Contesto host: QEMU 8.2 + OVMF, **niente KVM, solo TCG** (~400 MIPS/vCPU),
boot fino al desktop plausibilmente 5–20+ minuti, guest 4 GB solo a host
scarico, 8 GB impossibile su questo host — tutto in `docs/QEMU-HOST.md`.
Criteri e tabella da compilare: `docs/TEST-REPORT.md`. Piano generale:
`docs/TEST-PLAN.md`.

## Metodo scelto: A (servizio temporaneo in ISO di test)

È l'unico metodo che copre **tutta** la suite senza intervento manuale
e senza dipendere da login/password live: l'autotest parte da solo
quando la sessione è pronta, aspetta quanto serve in TCG e lascia
l'evidenza sulla seriale anche se il desktop non si vede mai.

**Questo workstream non modifica `iso/`**: la modifica del profilo la
fa l'ondata di test quando costruisce la build di prova. Servono tre
aggiunte, **solo nella build di test, mai nella ISO di rilascio**:

1. `scripts/autotest/tushios-autotest.sh` →
   `iso/airootfs/usr/local/bin/tushios-autotest` (permesso 755;
   aggiungerlo a `file_permissions` in `profiledef.sh` se serve).
2. `scripts/autotest/tushios-autotest.service` →
   `iso/airootfs/etc/systemd/system/tushios-autotest.service`, più il
   symlink di abilitazione
   `iso/airootfs/etc/systemd/system/graphical.target.wants/tushios-autotest.service`
   → `../tushios-autotest.service`.
3. Parametri kernel della voce di boot di test (GRUB/syslinux della
   build di prova, oppure editando la voce al boot con `e`):
   `console=tty0 console=ttyS0,115200n8`
   L'ultimo `console=` è quello primario per systemd; lo script scrive
   comunque esplicitamente su `/dev/ttyS0` (`--serial` nell'unità).

Poi, lato host, il solito `boot-test.sh` di `docs/QEMU-HOST.md` §5
(seriale già su file, screenshot a intervalli larghi). Esempio UEFI:

```sh
./boot-test.sh --iso out/tushios-<build-di-test>.iso --firmware uefi \
  --ram 4096 --smp 2 --disk /tmp/tushios-disk.qcow2 --disk-size 20G \
  --shots 60,300,600,900,1200 --out ~/workspace/tushios/out/qemu-runs/<run>
# a run finito (o a desktop raggiunto + qualche minuto):
python3 scripts/autotest/parse-autotest-log.py \
  ~/workspace/tushios/out/qemu-runs/<run>/serial.log
```

Tempi: non dichiarare "boot fallito" prima di ~10 minuti a macchina
scarica (QEMU-HOST §3). L'unità usa `--wait 900`: lo script stampa un
`[INFO] attesa…` ogni ~60 s sulla seriale, così dal `serial.log` si
distingue "sta ancora bootando" da "è morto". Se il blocco
`TUSHIOS-AUTOTEST-BEGIN…END` non compare affatto, il parser esce con
codice 2: è un problema di boot/seriale, non un FAIL dei controlli.

### Perché non `systemd.unit=…` sulla cmdline

`systemd.unit=multi-user.target` (o rescue/emergency) **sostituisce**
il target di default: SDDM, sessione Plasma, PipeWire utente e
autologin non partono, e mezza suite fallirebbe per costruzione.
Utile solo per un sottoinsieme precoce di diagnosi, es. aggiungendo a
mano alla cmdline `systemd.unit=multi-user.target` e poi, da console
seriale, `tushios-autotest --wait 0 --only SYS` (os-release, locale).
Per la suite completa serve il desktop vero: metodo A, B o C.

## Metodo B: sistema installato (dopo Calamares)

Dopo l'installazione e il riavvio da disco, con login effettuato:

```sh
# copiare lo script nel guest (scp, disco USB/virtio, 9p: vedi metodo C)
sudo ./tushios-autotest.sh --mode installed --wait 120
echo "exit=$?"   # 0 = nessun FAIL
```

Da root perché regole ufw, `btrfs subvolume list`, snapper e stato di
root richiedono privilegi; da utente normale quei controlli degradano
a WARN esplicito (mai richiesta password interattiva: solo `sudo -n`).
In alternativa installare il template `.service` a mano per un run
singolo (`systemctl enable --now tushios-autotest`) e rimuoverlo dopo:
**non lasciarlo abilitato** sul sistema installato.

Nota: INST-04 (voci snapshot in GRUB) è WARN finché non esiste almeno
uno snapshot. Sequenza completa: installa → autotest → crea snapshot
(`sudo snapper -c root create -d "primo"`, o un `tushios-update`) →
riavvia → autotest di nuovo → screenshot del menu GRUB con la voce
snapshot. Solo allora INST-04 può diventare PASS.

## Metodo C: manuale via seriale / share 9p (nessuna rebuild)

Per una ISO già costruita senza il servizio di test:

1. Avviare QEMU con seriale su file (boot-test.sh lo fa già) e, per
   portare lo script nel guest senza rete, una share 9p/virtfs:
   `EXTRA_QEMU_ARGS="-virtfs local,path=$PWD/scripts/autotest,mount_tag=autotest,security_model=none"`.
   Nel guest: `sudo mount -t 9p -o trans=virtio,version=9p2000.L autotest /mnt`
   (supporto 9p nel kernel Arch: da verificare alla prima run; se
   manca, usare un secondo disco qcow2/raw con lo script, o `scp`
   via rete NAT con port-forward).
2. Aggiungere `console=tty0 console=ttyS0,115200n8` alla voce di boot
   (tasto `e` in GRUB): systemd avvia `serial-getty@ttyS0`, si fa
   login sulla seriale dall'host… ma `boot-test.sh` scrive la seriale
   su **file**, non è interattiva. Per il login seriale serve
   `-serial unix:<sock>,server,nowait` o `-serial stdio` al posto del
   file (variante manuale dei comandi in QEMU-HOST §4). Password
   dell'utente live: da confermare col workstream airootfs — se il
   login seriale non è possibile, restano desktop+Konsole via
   screenshot/sendkey, oppure il metodo A.
3. Nel guest: `sudo /mnt/tushios-autotest.sh --serial /dev/ttyS0`.

È il metodo più fragile (interazione, password, 9p): usarlo per
diagnosi su ISO già fatte, non come percorso principale della matrice.

## Come leggere i risultati

- **FAIL** = criterio violato: va nel report con evidenza e, se è un
  bug, un report bug (TEST-PLAN §10). Non "aggiustare" a mano.
- **WARN** = da triagare e motivare nel report. WARN attesi e legittimi
  in VM: SVC-04 senza adattatore Bluetooth, SVC-02b in run offline,
  INST-04 prima del primo snapshot, BOOT-03/SVC-05 se l'autotest gira
  prima del login su sistema installato.
- **SKIP** = non applicabile al modo (controlli INST in live e viceversa).
- `systemctl --failed` (BOOT-04): se un'unità fallisce solo in VM per
  hardware assente, documentarla e rilanciare con
  `AUTOTEST_ALLOW_FAILED="unit.service"` → diventa WARN tracciato,
  non un PASS silenzioso.
- Tempi di boot e RAM (BOOT-06, PERF-01): registrare sempre accel
  (TCG/KVM), RAM guest e carico host. Confronti validi solo tra run
  omogenee; in TCG i minuti non dicono nulla sulle prestazioni reali
  su PC da 4 GB (servono KVM o hardware, TEST-PLAN §6–7).
- Gli screenshot restano obbligatori per ciò che lo script non può
  provare: resa del pannello/sfondo (SKEL-02/03 provano la config,
  non i pixel), SDDM, welcome, Calamares, menu GRUB snapshot.

## Sicurezza e limiti

- Sola lettura: nessuno stato modificato nel guest oltre al log
  (`/var/log/tushios-autotest.log` via servizio, `/tmp/…` a mano; in
  live è tmpfs e si perde al riavvio — l'evidenza durevole è il
  `serial.log` lato host).
- Niente rete, niente installazioni, timeout per ogni comando esterno
  (`AUTOTEST_CMD_TIMEOUT`, default 30 s: in TCG anche `flatpak remotes`
  può essere lento).
- Non prova: apertura reale delle app GUI (T-LIVE-08), audio udibile,
  Wi-Fi/Bluetooth reali, dual-boot, rollback completo, prestazioni su
  hardware. Quelli restano test manuali/screenshot da TEST-PLAN.
