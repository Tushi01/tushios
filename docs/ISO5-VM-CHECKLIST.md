# TushiOS ISO5 — Checklist VM unica (boot live → installazione → update/rollback → LUKS)

Runbook eseguibile in ordine per l'agente VM, senza rileggere gli 8 documenti
sorgente. Sintetizza: `INSTALL-TEST-PLAN.md` (H1), `QEMU-HOST.md`,
`VISUAL-QA.md`, `SECURITY-AUDIT.md` (checklist VM), `I18N-A11Y.md` §4.3,
`DEFAULT-APPS.md`, `UPDATE-ROLLBACK.md`, `LUKS.md`. In caso di dubbio il doc
sorgente vince; i conflitti noti tra sorgenti sono in §0.3.

Contesto: QEMU 8.2 **TCG senza KVM**, guest UEFI **3072 MB file-backed**,
smp 2, vga virtio, disco qcow2 **20 GB**. Boot live ISO4 PASS (Plymouth,
desktop, Preferiti, Calamares, autotest 36/0/3 — `test-evidence/boot-uefi-04/`).
ISO5 aggiunge: fix Calamares B1–B7, updater 0.1.2 con rollback vero, welcome
pkgrel5, polish visivo V-01…V-08, i18n/Orca, default-apps + scanner,
hardening rete (avahi/bluetooth/IPv6). **L'installazione completa non è mai
stata eseguita**: è il cuore di questa checklist (su ISO4 fu fermata per B1).

## 0. Regole globali

### 0.1 Convenzioni

- Ogni voce: `- [ ] **PASS / FAIL / WARN** — …` → spuntare e cerchiare
  l'esito (o annotarlo nel report). 📸 = screenshot obbligatorio con quel nome.
- `mon` = `scripts/autotest/install/monitor.py --run-dir out/qemu-runs/install-20`
  (sottocomandi `shot <nome>`, `key …`, `type …`, `click x y`, `info`,
  `powerdown`, `quit`). Shot salvati in `<run-dir>/shots/<nome>.png`.
- **Mai sequenze cieche**: ogni azione = attesa + shot di verifica. In TCG la
  GUI risponde con secondi–decine di secondi di ritardo; un Invio "perso" di
  solito è solo lento, **non** reinviarlo subito (doppio Avanti = pagina
  saltata). Tastiera prima del mouse; click solo dopo calibrazione con shot
  prima/dopo (coordinate 1280×800, Avanti Calamares ≈ 1010,645).
- `type` accetta solo lettere/cifre/spazio (sendkey = scancode US, simboli
  diversi col layout IT): utente/password di test sono senza simboli apposta.
- Comandi nel guest: Konsole `ctrl-alt-t` (~70 s per la finestra) oppure
  script via HTTP NAT: host `cd scripts/autotest && python3 -m http.server 18080`
  (chiuderlo dopo), guest `curl -O http://10.0.2.2:18080/<script>`.
  Output lungo → seriale: autotest con `--serial /dev/ttyS0`, letto lato host
  in `<run-dir>/serial-*.log` + parser `scripts/autotest/parse-autotest-log.py`.
- **Un solo QEMU alla volta, nessuna build in parallelo** (host 4 vCPU /
  7,8 GiB). Gli script rifiutano un secondo QEMU: `--allow-concurrent` solo
  consapevolmente e dichiarato (tempi di quella run non valgono).
- Budget: run completa fasi 1–4 ≈ **2,5–3 h wall** a host scarico; fase 5
  aggiunge ~1 boot; fase 6 è una seconda installazione completa. Non iniziare
  una fase se non si può arrivare in fondo.
- Evidenze finali (copiare shot chiave + log, come per le run boot):
  live → `docs/test-evidence/boot-uefi-05/`; installazione+installato →
  `docs/test-evidence/install-20-<n>/` (prossimo numero libero);
  update/rollback → `docs/test-evidence/update-rollback/`;
  LUKS → `docs/test-evidence/luks-01/`; BIOS → `docs/test-evidence/boot-bios-05/`.
  Report in `docs/TEST-REPORT.md` (template TEST-PLAN §9): ISO+SHA256+commit,
  tempi per fase, esiti PASS/FAIL/WARN, bug aperti.

### 0.2 Criterio di stop generale

Un FAIL **bloccante** (desktop live rotto, requisiti Calamares rossi con disco
corretto, errore exec, boot da disco impossibile, autologin attivo, sudo senza
password) ferma la sequenza: shot + log prima di toccare altro, report bug
(TEST-PLAN §10), niente "riprova Avanti". FAIL non bloccanti e WARN noti si
annotano e si prosegue. Timeout postinstall 900 s solo-TCG e abort per tempi
= run **non conclusiva**, non FAIL prodotto (INSTALL-TEST-PLAN §6/§9).

### 0.3 Conflitti tra doc sorgente (verificati al 2026-12-20, tenerne conto)

1. **`test-evidence/build/rebuild-5/CHECKLIST.md` è stantia** (inventario a
   `b4c8491`): welcome pkgrel4→**5**, `tushios-calamares-config` "riuso" ma i
   fix B1–B7 lo modificano, `packages.x86_64` "invariato" ma default-apps
   aggiunge `skanpage sane-airscan nss-mdns kdialog`. Fidarsi del summary
   rebuild-5 finale + HEAD di build, non dell'inventario.
2. **INSTALL-TEST-PLAN §1.2** dice QEMU non installato (VM sostituita);
   QEMU-HOST e la run ISO4 provano il contrario. Verificare, non reinstallare
   alla cieca.
3. **INSTALL-TEST-PLAN P1/P3** attese superate da ISO4: desktop OK (B-01
   chiuso), `pkexec calamares` **senza** password (non "password vuota").
4. **SECURITY-AUDIT SEC-01** (tabella + dettaglio) dice LUKS non offerto /
   hook `encrypt` assente: stantio rispetto a `LUKS.md` (implementato
   2026-12-19, postinstall passo 1c). In VM verificare la checkbox cifratura
   in pagina Partizioni: se manca, vince l'osservazione, è un FAIL.
5. **VISUAL-QA** parla di screenshot ISO4 "appena arrivano": esistono
   (`boot-uefi-04/`), ma i fix V-01…V-08 (commit `7205ed1`) sono **solo in
   ISO5**: ISO5 è la prima verifica visiva del polish.
6. **Conteggi autotest live cambiano**: ISO4 = 36 PASS/0 FAIL/3 WARN/6 SKIP.
   In ISO5 gli INST-07…17 sono SKIP in live (SKIP ≈ 17): criterio = **0 FAIL**
   e WARN solo quelli noti (§2.4), non il conteggio esatto.
7. **UPDATE-ROLLBACK** segnala welcome che lancia `--apply` senza `--pause`:
   welcome pkgrel5 potrebbe averlo corretto; verificare in fase 5, WARN se no.
8. **RAM guest 3072 MB ≠ matrice 4 GB** (QEMU-HOST M1): test valido ma non
   M1, dichiararlo; welcome segnalerà RAM sotto i 4 GiB consigliati (≥2
   richiesti: non è un errore).
9. **DEFAULT-APPS checklist** include hardware reale (chiavette, SMB,
   stampante/scanner, cuffie BT): in QEMU NAT non provabile → §7, non FAIL.
10. **I18N-A11Y §1.6/§2.1 stantie** (qt6-translations/orca "mancanti"):
    presenti da ISO4, vedi §4 dello stesso doc.

---

## 1. Preflight host

- [ ] **PASS / FAIL** — Nessun altro QEMU/build: `pgrep -a qemu-system-x86_64`
      vuoto. Se occupato: aspettare, non partire in contesa.
- [ ] **PASS / FAIL** — ISO5 identificata: nome file + `sha256sum` confrontato
      col **summary rebuild-5** (`docs/test-evidence/build/rebuild-5/`) e
      commit di build annotato. SHA diverso = ISO sbagliata/di mezzo: STOP.
      (Al momento della scrittura il summary non esisteva ancora: se manca,
      ricavare SHA dal file e farlo confermare dal coordinatore prima di partire.)
- [ ] **PASS / FAIL** — QEMU+OVMF presenti: `qemu-system-x86_64 --version`
      (atteso 8.2.2), `ls /usr/share/OVMF/OVMF_CODE_4M.fd
      /usr/share/OVMF/OVMF_VARS_4M.fd`. Se mancano: ricetta mirata QEMU-HOST §2.
- [ ] **PASS / FAIL / WARN** — Risorse host registrate nel report:
      `free -m` (MemAvailable; guest file-backed parte anche con ~1 GiB ma
      pagina e rallenta — preferire host scarico), `df -h out/qemu-runs/`
      (≥25 GiB liberi: qcow2 cresce a 8–15 GiB + `guest-ram.bin` 3 GiB).
- [ ] **PASS / FAIL** — Run-dir `out/qemu-runs/install-20/` predisposta ma
      contiene artefatti della run ISO4 (disco vuoto 196 KiB, `OVMF_VARS.fd`,
      shot, serial): **archiviare** shot/log ISO4 (es. rinomina
      `shots-iso4/`) per non mescolare evidenze; disco vuoto riutilizzabile
      (`qemu-img info` → virtual 20 GiB, disk size ~196 KiB) oppure ricreare:
      `scripts/autotest/install/make-disk.sh --size 20 --out out/qemu-runs/install-20/disk.qcow2`
      (rifiuta sovrascrittura senza `--force`: se il disco non è vuoto, è di
      un'altra run — fermarsi e chiarire). OVMF_VARS: gli script la ricopiano
      per-run; non riusare quella ISO4 con boot entry vecchie se lo script
      non la sovrascrive (verificare timestamp).
- [ ] **PASS / FAIL** — Parametri fissi pronti (INSTALL-TEST-PLAN §3):
      utente `tester`, nome `Utente Test`, password `<password-di-test>`,
      hostname default `tushios-pc`, autologin **OFF**, disco intero Btrfs,
      swap nessuno, **no LUKS in questa run** (fase 6 separata).

**Stop**: SHA non corrispondente, disco non vuoto inspiegato, host in contesa.

## 2. Boot live ISO5

Avvio (una sola VM per fasi 2–3, disco attaccato):

```sh
cd ~/workspace/tushios
scripts/autotest/install/run-install.sh \
    --iso out/tushios-<data>-x86_64.iso \
    --disk out/qemu-runs/install-20/disk.qcow2 \
    --run-dir out/qemu-runs/install-20
```

`-no-reboot` attivo: al riavvio finale di Calamares QEMU esce da solo.
Shot di boot a t+10/60/180/360/540 s (`mon shot 00-boot-<t>s`).
Tempi attesi a host carico (misurati ISO4): GRUB ~10 s, Plymouth 60–180 s,
nero post-Plymouth, welcome ~510 s, desktop ~540 s. **Non dichiarare hang
prima di 15 min a host scarico.**

### 2.1 Boot e superfici visive (VISUAL-QA essenziali + novità ISO5)

- [ ] **PASS / FAIL** — 📸 `00-boot-0010s` GRUB live: sfondo bloom nitido
      (1920×1080, V-05), titolo/sottotitolo italiano, selezione blu `#2563EB`,
      countdown "Avvio automatico tra N secondi", hint frecce italiano.
      FAIL: nero/stirato, tofu □, inglese, selezione grigia.
- [ ] **PASS / FAIL** — 📸 `00-boot-0060s` Plymouth: fondo navy, logo
      squircle centrato, wordmark "TushiOS", barra gradiente che avanza,
      nessun log kernel/systemd. Nero lungo *dopo* lo splash (caricamento
      sessione TCG) è atteso, non FAIL.
- [ ] **PASS / FAIL** — 📸 `01-desktop-welcome` Welcome live: header
      gradiente, badge "SESSIONE LIVE", card "Installa TushiOS" primaria,
      testi italiani, footer kernel LTS reale (non "-generic").
      **Novità pkgrel5**: scheda **Wi-Fi/Impostazioni** presente, **nessuna
      scheda NVIDIA in live**, doppio clic su una card non la lancia due volte.
- [ ] **PASS / FAIL** — 📸 `02-desktop` Desktop (chiudere welcome con
      `mon key alt-f4`, attesa 30 s): wallpaper bloom, icona "Installa
      TushiOS" in alto a sinistra, pannello flottante chiaro centrato
      (Start+Firefox/Dolphin/Discover/Konsole), tray+orologio 24h gg/mm/aa.
      **Novità polish**: accento/selezione blu `#2563EB` (non `#0067C0`,
      V-01), **nessun blocco scuro showdesktop** a destra dell'orologio
      (V-03), nessuna dialog crash/notifica errore.
      Sfondo nero senza pannello = regressione B-01: **STOP**, non installare.
- [ ] **PASS / FAIL** — 📸 `03-start` Menu Start (`mon key meta_l` o Super):
      **avatar = logo TushiOS** (non "TL" menta, V-02), nome "TushiOS Live",
      Preferiti **popolati** (Firefox, Dolphin, Discover, Konsole,
      LibreOffice, Impostazioni), categorie/azioni in italiano, accento blu.
      Popup ancorato a sinistra = limite accettato, non FAIL.

### 2.2 Tastiera e lingua (I18N-A11Y §4.3)

- [ ] **PASS / FAIL** — Layout IT in sessione Wayland: in Konsole
      (`mon key ctrl-alt-t`, attesa ~70 s) digitare via sendkey i tasti di
      `àèéìòù` e `@` (tasti fisici posizioni IT: à è é ì ò ù sono tasti
      dedicati; `@` = AltGr+ò) e 📸 `04-konsole-tastiera` con la riga
      risultante. Atteso: caratteri corretti (valida fix kxkbrc live).
      Se escono `[ ] ; ' \` ecc. = layout US: FAIL i18n, annotare.
      Nota: `mon type` rifiuta i simboli — usare `mon key` con i nomi
      scancode, uno alla volta, shot di verifica.
- [ ] **PASS / FAIL / WARN** — Riga Konsole `Error loading new keyboard
      description` (xkb, vista in ISO4): annotare se ricompare; cosmetica in
      live, ma **ricontrollare in pagina Tastiera Calamares** (§3 P6): lì un
      warning/error xkb visibile è FAIL da riportare.

### 2.3 Sicurezza rete live (SECURITY-AUDIT checklist VM, punti 1–5,7–8)

In Konsole guest (output su seriale o shot terminale 📸 `05-sicurezza-live`):

- [ ] **PASS / FAIL** — `ss -tulnp`: attesi solo KDE Connect 1714–1764
      (utente), cupsd `127.0.0.1:631`/`[::1]:631` a richiesta, avahi UDP 5353.
      **Niente** 22/445/515/6000/161 in ascolto. Ripetere dopo aver aperto
      print-manager/Skanpage se si aprono in §7.
- [ ] **PASS / FAIL** — `sudo ufw status verbose` (+ `numbered`): active,
      deny incoming / allow outgoing / **disabled (routed)** (run05:
      ip_forward spento; policy forward resta DROP in etc/default/ufw,
      `disabled` è lo stato atteso, non `deny`), logging low, 10 regole
      KDE Connect solo reti private.
- [ ] **PASS / FAIL / WARN** — `systemctl is-enabled sshd avahi-daemon cups
      cups.socket bluetooth systemd-resolved systemd-networkd`: sshd
      disabled, avahi non enabled (D-Bus), cups.socket enabled, bluetooth
      enabled, networkd masked; resolved: ISO5 enabled (scarto noto
      run05, fix mask in ISO6), ISO6+ masked. Scarti = annotare vs
      tabella SECURITY-AUDIT (cups service vs socket = NET-04 noto).
- [ ] **PASS / FAIL / WARN** — Bluetooth non discoverable: `bluetoothctl show`
      → `Discoverable: no` a riposo. In QEMU senza device BT atteso
      "no controller"/inactive (WARN noto SVC-04): in quel caso il check
      vero è su hardware; **non** è PASS, è WARN motivato. Se controller
      presente: aprire Impostazioni Bluetooth → discoverable → torna `no`
      dopo ~3 min (NET-02, timeout 180 s).

### 2.4 Autotest live

```sh
# guest, via HTTP NAT (host: cd scripts/autotest && python3 -m http.server 18080)
curl -O http://10.0.2.2:18080/tushios-autotest.sh
sudo bash tushios-autotest.sh --mode live --wait 120 --serial /dev/ttyS0
# host: parser su out/qemu-runs/install-20/serial-install.log
```

- [ ] **PASS / FAIL / WARN** — Exit 0, **0 FAIL**. WARN ammessi solo noti:
      SVC-04 Bluetooth VM, SKEL-03 location pannello, SKEL-04 chiavi tema.
      INST-* tutti SKIP (atteso ~17 SKIP con INST-07…17). Ogni FAIL o WARN
      nuovo: evidenza nel summary, triage prima di installare (se tocca
      desktop/servizi base → STOP; se cosmetico → annotare e proseguire).
- [ ] **PASS / FAIL** — `systemctl --failed` vuoto (BOOT-04) e
      `coredumpctl list` vuoto (regressione kactivitymanagerd).

**Stop fase 2**: desktop rotto, welcome assente/inglese, autotest FAIL su
boot/servizi, porte in ascolto inattese (22 aperta = STOP sicurezza).

## 3. Installazione Calamares (livello 1, stock guidato)

Sequenza completa e coordinate: INSTALL-TEST-PLAN §5. Qui la versione
operativa. Chiudere welcome/Konsole prima (finestra Calamares ~x125–1155,
y125–665 a 1280×800; se risoluzione diversa, solo tastiera e annotare).
"Avanti" = `mon key ret`, shot verifica; se dopo 60 s la pagina non cambia,
`mon key tab` + shot per vedere il focus, fino ad Avanti, poi `ret`/`spc`.
Registrare nel report il metodo che ha funzionato a ogni pagina.

| # | Azione | Attesa | 📸 Shot | Verifica PASS |
|---|---|---|---|---|
| P1 | Desktop pulito (§2.1) | — | `02-desktop` (già) | Icona installer visibile, niente finestre |
| P2 | Doppio click icona installer **oppure** Konsole `pkexec calamares` | 60–180 s (finestra nera ~60 s attesa) | `10-calamares-avvio` | "TushiOS Programma di installazione", **nessuna password pkexec** (ISO4); se dialogo auth compare: annotare (regressione) |
| P3 | Pagina Benvenuto, nessuna azione | — | `11-calamares-welcome` | Sidebar navy `#0B1533`, passo corrente blu, logo, corpo `#F4F7FF`, "Informazioni su" leggibile, titolo "…TushiOS 0.1-alpha" senza "Calamares", lingua italiano (Italia), requisiti **tutti verdi** (disco 20 GiB ≥12, RAM 2,8≥2), nessun avviso internet |
| P4 | Avanti → Locale | 30–60 s | `12-calamares-locale` | Europe/Rome, formato italiano, non toccare |
| P5 | Avanti → Tastiera | 30–60 s | `13-calamares-tastiera` | Layout **italiano** selezionato (pc105); **nessun warning/errore xkb** (ricontrollo ISO4 §2.2); campo prova: digitare `àèéìòù@` via `mon key` se fattibile, shot con risultato — layout sbagliato qui = FAIL i18n |
| P6 | Avanti → Partizioni: selezionare **"Cancella disco"**; **cifratura OFF** (checkbox LUKS presente ma deselezionata — verificarne l'esistenza, §0.3.4) | 60–120 s dopo selezione | `14-calamares-partizioni` | Anteprima: ESP 512 MiB + root **btrfs** resto disco (/dev/vda 20 GiB), dropdown filesystem=btrfs, swap=**nessuno**. Default diversi = bug config: correggere dai dropdown e annotare FAIL |
| P7 | Avanti → Utenti | 30–60 s | `15-calamares-utenti-vuoto` | Campi vuoti, **autologin deselezionato** (B6: la checkbox deve esistere ed essere OFF) |
| P8 | Compilare con Tab: Nome `Utente Test` → username (cancella autosuggest `ctrl-a`, `type tester`) → hostname verificare `tushios-pc` → password `type <password-di-test>` → conferma identica. Non toccare autologin | 15–30 s/campo | `16-calamares-utenti` | Nessun indicatore rosso; autologin ancora OFF. Rosso su password: annotare messaggio esatto, correggere solo se errore di digitazione |
| P9 | Avanti → Riepilogo | 30–60 s | `17-calamares-riepilogo` | Coerente: disco intero, ESP+btrfs, tester, locale IT, no cifratura. **Ultimo punto di non ritorno**: ricontrollare disco/size |
| P10 | "Installa" + conferma dialogo | 60 s | `18-install-inizio` | Progress/slideshow partiti, % >0 o fase partition/mount; slideshow leggibile, testi non tagliati |
| P11 | Nessuna interazione; shot ogni ~5 min, annotare % e fase | vedi tempi sotto | `19-install-<min>m` | Fasi in ordine: partition/mount → **unpackfs (lunga)** → machineid/fstab/locale/keyboard/users/networkcfg → **postinstall/mkinitcpio (B1)** → grubcfg/bootloader (B2/B5) → packages → umount |
| P12 | Pagina finale: "riavvia ora" preselezionato, confermare | 60–180 s | `20-calamares-finished` | QEMU esce da solo (`-no-reboot`): verificare pid morto lato host. Se resta in live: shot, poi `mon quit` |

Caselle fase 3:

- [ ] **PASS / FAIL** — P3 requisiti verdi e P6 default btrfs/swap-none/LUKS-off.
- [ ] **PASS / FAIL** — P8 password accettata, autologin OFF visivo.
- [ ] **PASS / FAIL** — P10→P12 exec completa senza dialoghi errore né
      interventi correttivi fuori tabella.
- [ ] **PASS / FAIL / WARN** — Tempi reali registrati per fase (tabella sotto).

Tempi TCG attesi (INSTALL-TEST-PLAN §6; soglia intervento tra parentesi):
pagine P3–P9 10–20 min · partition+mount 1–3 min (>10) · **unpackfs
20–60 min** (% ferma >20 min **e** qcow2 non cresce **e** CPU QEMU bassa) ·
moduli config 2–5 min (>15) · **postinstall+mkinitcpio 5–15 min**
(⚠️ timeout stock **900 s**: superarlo in TCG = run non conclusiva, non bug
prodotto; annotare durata esatta) · bootloader 2–6 min (>15) · packages
2–8 min (>15) · **totale exec 35–90 min** (>2 h: abort con shot+log).
Durante unpackfs controllare lato host senza disturbare il guest:
`ls -lh out/qemu-runs/install-20/disk.qcow2` ogni 5 min, CPU pid QEMU.

**Se postinstall/exec fallisce** (dialogo errore Calamares):
1. 📸 `19-install-errore` **prima di cliccare qualsiasi cosa**; trascrivere
   messaggio e modulo/fase.
2. NON chiudere Calamares né riavviare: Konsole live (`ctrl-alt-t`) e
   raccogliere: `/root/.cache/calamares/session.log` (log principale),
   eventuali `/tmp/calamares*` e log postinstall nel guest,
   `journalctl -b --no-pager | tail -200`, `lsblk -f`,
   `findmnt` sul target se ancora montato, `df -h`.
   Copia fuori dal guest: HTTP inverso o lettura a schermo a pezzi;
   in alternativa montare il qcow2 lato host **dopo** spegnimento pulito
   (`qemu-nbd`/guestfish se disponibili) — mai a VM viva.
3. Salvare tutto in `docs/test-evidence/install-20-<n>/` + shot; run = FAIL
   (o non conclusiva se timeout 900 s solo-TCG). Riprovare solo dopo fix o
   con livello 2 (config ridotta, INSTALL-TEST-PLAN §2/§10) dichiarandolo:
   il livello 2 **non** sostituisce il PASS livello 1.

## 4. Boot da disco (senza ISO) + sistema installato

```sh
scripts/autotest/install/run-disk.sh \
    --disk out/qemu-runs/install-20/disk.qcow2 \
    --run-dir out/qemu-runs/install-20
```

Stessa run-dir = stessa `OVMF_VARS.fd` (boot entry "TushiOS"). **Nessuna ISO
attaccata**: se parte una live, errore di procedura. Tempi: GRUB entro ~30 s,
SDDM 4–9 min (>15 = problema), login→desktop 2–5 min (>10).

- [ ] **PASS / FAIL** — 📸 `21-grub-installato` Menu GRUB (shot ravvicinati,
      timeout 5 s; per fermarlo `mon key down` appena compare, poi `up`+`ret`):
      voci TushiOS linux-lts + opzioni avanzate, **niente voce live/ISO**,
      colori navy (non GRUB stock grigio), lingua voci annotata
      ("Advanced options…" in inglese = WARN i18n noto, I18N §4.1).
      Boot solo via menu OVMF manuale = FAIL (boot entry/fallback rotti).
- [ ] **PASS / FAIL** — 📸 `22-sddm` **SDDM reale, mai fotografato prima**
      (VISUAL-QA §4): wallpaper bloom, orologio+data italiani, card vetro
      con logo/"TushiOS", avatar, campi Utente/Password label muted, focus
      ciano, "Accedi" gradiente blu→viola, sessione + Sospendi/Riavvia/Spegni
      in italiano. **Richiesta password, niente autologin**, utente tester
      presente. FAIL: tema Breeze stock, inglese, card tagliata.
      Extra se fattibile: Bloc Maiusc → avviso ambra visibile.
- [ ] **PASS / FAIL** — Login: campo password, `mon type <password-di-test>`,
      `mon key ret` → 📸 `23-desktop-installato`: desktop Win11 con skel
      (pannello centrato, wallpaper, accento blu, niente showdesktop),
      **nessuna icona installer**, avatar Start = logo.
- [ ] **PASS / FAIL** — 📸 `24-welcome-installato` Welcome **una volta** al
      primo login (variante installato, niente badge live, niente card
      Installa; scheda Wi-Fi/Impostazioni presente). Chiuderla, fare
      logout/login: **non deve riapparire** (se riappare a ogni login = FAIL
      polish). Annotare comportamento "Non mostrare più" se presente.
- [ ] **PASS / FAIL** — `systemctl --failed` vuoto (sistema e utente);
      unità VM-only documentate = WARN motivato.
- [ ] **PASS / FAIL / WARN** — Autotest installed (Konsole, script via HTTP
      NAT come §2.4): `sudo bash tushios-autotest.sh --mode installed
      --wait 120 --serial /dev/ttyS0` — sudo **deve chiedere la password**
      di tester (se non la chiede: FAIL sicurezza). Exit 0, 0 FAIL,
      INST-01…17 tutti eseguiti (nessuno SKIP su Btrfs).
      Triage (INSTALL-TEST-PLAN §7.1):
      - **WARN atteso**: INST-12 `cups.service` enabled (atteso solo
        `cups.socket`); INST-04 prima di uno snapshot (diventa PASS dopo
        la voce sotto); Flathub assente per timeout rete postinstall
        (riprovare a mano, poi PASS/WARN documentato).
      - **FAIL da triagare, non automaticamente bug**: INST-13 hostname ≠
        `tushios-pc` o INST-14 TZ ≠ Europe/Rome **se cambiati consapevolmente**
        in Calamares (qui non devono esserlo: se FAIL, è bug); INST-08/09
        WARN su `/etc/default/grub`/livello compress = disallineamento da
        correggere prima del prossimo grub-mkconfig.
      - **FAIL veri**: INST-01/02/10 subvolumi (`@ @home @snapshots
        @var_log`), INST-07 kernel/initramfs (B1), INST-08 cmdline
        (B2/B5, niente residui live `archisobasedir/cowspace`), INST-11
        snapper, INST-15 updater ≠0.1.2, INST-16 mime default, INST-17
        binding Orca.
- [ ] **PASS / FAIL** — Residui live assenti (mirati, 📸 `25-verifiche` o
      output seriale): `pacman -Q calamares tushios-calamares-config`
      assenti; `ls /etc/sudoers.d/` niente `*live*`, sì regola wheel;
      `ls /etc/sddm.conf.d/` niente `10-tushios-live.conf`;
      `ls /etc/polkit-1/rules.d/` niente `49-tushios-live.rules`;
      `id tushios` assente; nessun utente con password vuota in shadow
      (SEC-06); `hostname`=`tushios-pc`; `localectl`/`timedatectl`
      it_IT/Europe/Rome; `zramctl` ~1,4 GiB zstd; `sudo ufw status`
      deny incoming; `flatpak remotes` flathub; `df -h /` spazio su 20 GB.
- [ ] **PASS / FAIL** — Partizionamento reale: `lsblk -f`,
      `btrfs subvolume list /`, `findmnt / /home /.snapshots /var/log
      /boot/efi` → GPT vda1 ESP 512 MiB vfat, vda2 btrfs; subvolumi montati
      con `compress=zstd:1,noatime`, ESP `umask=0077`.
- [ ] **PASS / FAIL** — Sicurezza installato (SECURITY-AUDIT punti 1–3,9):
      `ss -tulnp` come §2.3, `sudo ufw status verbose`, `sudo -l` chiede
      password, bluetooth `Discoverable: no` (o WARN no-controller).
- [ ] **PASS / FAIL** — Snapshot + GRUB: `sudo snapper -c root create -d
      "primo"`, `snapper -c root list`; riavvio guest (`sudo reboot`, QEMU
      resta vivo in run-disk) → 📸 `26-grub-snapshot` voce/sottomenu snapshot
      grub-btrfs presente; login di nuovo; autotest `--only INST`:
      INST-04 ora PASS.
- [ ] **PASS / FAIL** — **Secondo boot pulito** (quello sopra conta se
      completo): SDDM→login→desktop come prima, welcome assente,
      `systemctl --failed` vuoto.

Chiusura fase 4: **non spegnere definitivamente** se si prosegue in fase 5
(stessa VM/disco). Conservare qcow2 e run-dir finché report non chiuso.
Criteri PASS T-INS-01/04 completi: INSTALL-TEST-PLAN §9.

## 5. Update / rollback reale (updater 0.1.2)

Sul sistema installato fase 4, Btrfs, **niente rete richiesta** (repo dummy
locale offline). Dettaglio criteri UR: UPDATE-ROLLBACK "Piano di test in VM".
Script via HTTP NAT in guest; stato/log in `~/tushios-ur-test/` (@home,
sopravvive al rollback).

```sh
sudo bash update-rollback-test.sh run-all   # preflight+setup+update+rollback
sudo reboot                                  # 📸 GRUB durante il reboot
# login tester
sudo bash update-rollback-test.sh verify
sudo bash update-rollback-test.sh cleanup --yes
```

- [ ] **PASS / FAIL / WARN** — Preflight UR-01…11: root `subvol=@`,
      subvolumi, fstab/grub.cfg coerenti, config snapper+limiti, hook
      snap-pac con `AbortOnFail` (WARN se manca), `grub-btrfsd` attivo
      (FAIL se no: voci snapshot non apparirebbero), Btrfs Assistant
      presente, baseline `systemctl --failed`.
      📸 `30-ur-preflight` desktop + terminale `snapper -c root list`.
- [ ] **PASS / FAIL / WARN** — Update UR-30…34: `--check` da tester rc 5
      elenca dummy 1.1; `--apply --yes` crea coppia snapshot pre/post,
      dummy 1.0→1.1 (marker 1→2), voce snapshot pre in
      `/boot/grub/grub-btrfs.cfg` (attesa ≤180 s). Rc 1 con dummy aggiornato
      = WARN (Flatpak offline), non FAIL. `pacman.conf` originale ripristinato.
      📸 `31-ur-apply` terminale a fine apply + `snapper -c root list`.
      Extra manuale se tempo: menu "Aggiorna TushiOS" (dialogo polkit,
      finestra resta aperta `--pause` — §0.3.7), secondo apply immediato =
      "già aggiornato" senza snapshot nuovo.
- [ ] **PASS / FAIL** — Rollback UR-40/41: `--rollback <pre> --yes`
      sostituisce `@`, vecchio `@` conservato come `@.pre-rollback-<data>`,
      sistema in esecuzione ancora 1.1 fino al reboot (atteso).
- [ ] **PASS / FAIL** — 📸 `32-grub-rollback` al reboot: voce principale
      TushiOS + sottomenu snapshot con data/ora snapshot pre. Avviare la
      voce principale (non lo snapshot ro, salvo extra sotto).
- [ ] **PASS / FAIL / WARN** — Verify UR-51…57 dopo login: dummy tornato
      1.0/marker=1, boot da `subvol=@`, marcatore /home intatto, nessuna
      nuova unit failed vs baseline, `snapper list` coerente, `--check`
      ripropone dummy 1.1 rc 5 (rollback non blocca il futuro).
      📸 `33-ur-verify` desktop + `systemctl --failed` + `snapper list`.
- [ ] **PASS / FAIL** — Cleanup UR-60/61: dummy rimosso, `pacman.conf`
      ripristinato, `@.pre-rollback-*` cancellato dal top-level (spazio
      liberato); log/stato restano come evidenza in
      `docs/test-evidence/update-rollback/`.
- [ ] **PASS / FAIL / WARN** *(opzionale, solo su clone)* — Gate snapper:
      `cp` del qcow2 a VM spenta → clone usa-e-getta → dopo un update
      riuscito: `sudo bash update-rollback-test.sh gate-snapper
      --i-understand-clone`, reboot, `gate-verify`. Atteso UR-70 PASS:
      dummy **ancora 1.1** (`snapper rollback` cambia solo il default,
      GRUB/fstab rimontano `@`). **Mai sul disco principale.**
      Extra strada utente su clone: boot snapshot pre in sola lettura da
      GRUB (marker=1), Btrfs Assistant → ripristina → reboot.

**Stop fase 5**: preflight FAIL su snapper/grub-btrfsd (rollback non
provabile: riportare, non forzare update), verify dummy ≠1.0 (rollback
inefficace = FAIL critico updater).

## 6. LUKS (run separata, disco nuovo)

Seconda installazione completa UEFI su disco/run-dir propri (es.
`out/qemu-runs/luks-20/`, disco 20 GB vuoto, stessa ISO5 verificata §1).
Checklist sorgente: LUKS.md "Test VM obbligatorio" punti 1–9; qui quelli
eseguibili in questa run (7 dual-boot e 9 solo-/home: fuori, vedi §7/report).
Passphrase di test senza simboli ambigui per il percorso principale:
`<password-di-test>` (come password utente, digitabile con `mon type`);
simboli provati a parte al punto L3. Layout: GRUB prompt ≈ US, initramfs =
layout scelto (IT): passphrase con simboli layout-dipendenti possono
differire tra i due prompt — è esattamente ciò che L3 deve osservare.

- [ ] **PASS / FAIL** — L1 Installazione "cancella disco" + **cifratura ON**
      + Btrfs (resto come §3: tester, autologin OFF, swap nessuno):
      📸 `40-luks-partizioni` checkbox cifratura attiva, dialogo passphrase
      compilato; exec completa senza errori; 📸 `41-luks-finished`.
- [ ] **PASS / FAIL** — L1b Reboot da disco: **doppia passphrase** —
      📸 `42-luks-grub-prompt` prompt GRUB (sblocco per leggere
      kernel/initramfs in /boot cifrata), poi 📸 `43-luks-initramfs-prompt`
      prompt hook `encrypt`; stessa passphrase entrambe; login grafico
      raggiunto (SDDM→tester). Una sola richiesta o nessuna = annotare
      (keyfile non attivo: atteso due).
- [ ] **PASS / FAIL** — L2 Passphrase sbagliata a **entrambi** i prompt
      (reboot dedicato): rifiutata, riprova possibile, niente panic/hang;
      poi passphrase giusta → boot normale. 📸 `44-luks-errore`.
- [ ] **PASS / FAIL / WARN** — L3 Simboli layout IT: in sessione installata
      verificare digitazione simboli passphrase-candidata (es. `! @ # - _`)
      in Konsole 📸 `45-luks-simboli`; se si rifà un'installazione con
      passphrase contenente `!` (shift-1, stesso tasto US/IT) provare
      sblocco a entrambi i prompt. `@` è il caso critico (US shift-2 vs
      IT AltGr+ò): se non digitabile a un prompt, è finding UX da
      riportare con tasti esatti provati, non aggirare in silenzio.
      Nota: `mon type` rifiuta simboli → `mon key` scancode singoli.
- [ ] **PASS / FAIL** — L4 Sistema installato: `lsblk` root su mapper LUKS,
      `/etc/crypttab` presente, HOOKS con `encrypt` dopo `block` nel
      drop-in mkinitcpio, `cryptdevice=UUID=…` in `/proc/cmdline` e cmdline
      GRUB (B2: sintassi corretta, INST-08 lo verifica), `GRUB_ENABLE_CRYPTODISK=y`
      in `/etc/default/grub`, autotest `--mode installed` 0 FAIL.
      📸 `46-luks-verifiche` o output seriale.
- [ ] **PASS / FAIL** — L5 `sudo mkinitcpio -P` (o aggiornamento kernel se
      disponibile) + reboot: doppia passphrase ancora funzionante.
- [ ] **PASS / FAIL** — L6 Snapshot: `snapper -c root create`, reboot,
      boot dalla **voce snapshot** GRUB con LUKS (passphrase GRUB →
      snapshot ro → login o almeno SDDM). 📸 `47-luks-grub-snapshot`.
- [ ] **PASS / FAIL** — L8 Regressione senza cifratura: già coperta da
      fase 3–4 (HOOKS senza `encrypt`, nessun prompt): spuntare citando
      evidenza install-20, non reinstallare.
- [ ] **PASS / FAIL / WARN** — Esito registrato in LUKS.md + SEC-01
      SECURITY-AUDIT (aggiornare stato) e evidenze in
      `docs/test-evidence/luks-01/`. Finché L1–L6 non PASS, LUKS resta
      "sperimentale", non dichiararlo supportato.

**Stop fase 6**: root non sbloccabile con passphrase corretta a uno dei due
prompt (B2 regressione): raccogliere shot prompt + cmdline da GRUB edit
(`e` sulla voce, 📸) prima di qualsiasi reinstallazione.

## 7. Extra (solo se tempo e host scarico, in ordine di valore)

- [ ] **PASS / FAIL** — BIOS boot ISO5 (run-dir `out/qemu-runs/boot-bios-05/`,
      senza pflash, SeaBIOS): 📸 `50-bios-syslinux` splash bloom 640×480,
      selezione blu, voci italiane ASCII, countdown italiano (VISUAL-QA §2);
      boot fino a desktop+welcome. Pixelatura vesamenu non è FAIL.
- [ ] **PASS / FAIL / WARN** — Orca: `Meta+Alt+S` in live o installato →
      voce **italiana** comprensibile, legge welcome/desktop; chiusura pulita
      (ripetere shortcut o chiudere processo). Audio in QEMU: senza device
      audio guest potrebbe non sentirsi nulla lato host — verificare processo
      orca attivo + speech-dispatcher, e annotare limite; voce vera = hardware.
      📸 `51-orca` desktop con Orca attivo/indicatore. (I18N §4.3: anche
      Orca+Calamares fino a summary se tempo.)
- [ ] **PASS / FAIL / WARN** — Default-apps doppio click reale (file campione
      via HTTP NAT in ~/Documenti; DEFAULT-APPS checklist): .docx→Writer
      (salvataggio senza dialoghi formato), .xlsx→Calc, .pptx→Impress,
      .pdf→Okular, .jpg/**.heic**→Gwenview con anteprima Dolphin,
      .mp4/.mp3→**VLC** (`vlc.desktop`), .zip→Ark "Estrai qui",
      .txt/.md→Kate, .epub→Okular, .ttf→KFontView.
      📸 `52-default-apps` una per app aperta (o griglia finestre).
      In TCG ogni app 1–3 min: campione ridotto minimo docx/pdf/heic/mp4/zip.
- [ ] **PASS / FAIL** — `.exe`/`.msi`: doppio click → dialogo italiano
      `tushios-exe-info` che spiega e rimanda a Discover, nessun errore
      criptico. 📸 `53-exe-dialogo`. `mailto:` → annotare comportamento
      (buco noto, WARN atteso).
- [ ] **PASS / FAIL / WARN** — Scorciatoie: Meta (Start), Meta+E (Dolphin),
      Meta+L (blocca schermo → sblocco con password), Meta+Shift+S
      (Spectacle area), Meta+I (Impostazioni), Meta+D (mostra desktop),
      Meta+. (emoji), Alt+Tab. 📸 `54-scorciatoie` solo per quelle con UI
      (Start/Spectacle/emoji/lock). Meta+L in VM: assicurarsi di saper
      rientrare (password tester) prima di provarla.
- [ ] **PASS / FAIL / WARN** — Rete scoperta (NET-01/05): `getent hosts
      <hostname-altro>.local` (serve altro host LAN: in NAT QEMU atteso
      fallimento — WARN motivato, non FAIL), `cat /etc/resolv.conf`,
      `resolvectl status` (ISO6+: resolved mascherato/giù; ISO5 era
      enabled, scarto run05), `ip -6 addr` indirizzo temporaneo
      presente (NET-03). Avahi: nessun record `_workstation._tcp` proprio.
- [ ] **PASS / FAIL / WARN** — Guest **4 GB** (solo host scarico,
      MemAvailable ≥ ~4,7 GB, QEMU-HOST §3): boot live `--ram 4096`, desktop
      + welcome senza avviso RAM sotto-consigliata, autotest live 0 FAIL,
      tempi boot registrati. È il primo dato M1-like; 8 GB impossibile su
      questo host, non tentare.
- [ ] Fuori portata QEMU (hardware/KVM, annotare come non eseguiti):
      chiavette exFAT/NTFS, `smb://` LAN, stampante IPP + scanner Skanpage
      reali, cuffie Bluetooth LDAC/aptX, dual-boot "affianca"+LUKS (LUKS
      punto 7), solo-/home cifrata (punto 9), installazione 60 GB, ext4,
      Secure Boot.

## 8. Chiusura

- [ ] Spegnimento pulito guest (menu o `mon powerdown`), attesa uscita QEMU,
      nessun QEMU orfano (`pgrep -a qemu-system-x86_64` vuoto),
      `rm out/qemu-runs/install-20/guest-ram.bin` (e run-dir LUKS/BIOS).
- [ ] Evidenze copiate nei path §0.1; disco qcow2 installato conservato
      finché report chiuso (diagnosi), cancellazione = decisione esplicita.
- [ ] Report `docs/TEST-REPORT.md` aggiornato: ISO+SHA+commit, livello 1,
      tempi reali per fase, tabella esiti fasi 1–7, output parser autotest,
      UR/LUKS esiti, bug aperti con shot/log, conflitti §0.3 confermati o
      smentiti dall'osservazione.
- [ ] Aggiornare doc di stato toccati dagli esiti (STATUS, LUKS/SEC-01 se
      fase 6 eseguita, VISUAL-QA se superfici verificate) — o segnalare al
      coordinatore cosa aggiornare.
