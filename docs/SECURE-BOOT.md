# TushiOS e Secure Boot

Guida onesta per chi arriva da Windows: cosa funziona oggi, cosa no, e
come riattivare Secure Boot dopo l'installazione se lo desideri.
**Nessuna promessa**: questa procedura è quella standard di Arch Linux
con `sbctl`, ma **non è ancora stata testata su hardware fisico con
TushiOS v0.1-alpha**. Se qualcosa non torna, la via d'uscita è sempre la
stessa: disattivare Secure Boot dalle impostazioni UEFI e il PC riparte
come prima (vedi [Recovery](#se-qualcosa-va-storto-recovery)).

## Lo stato attuale, senza giri di parole

- **TushiOS v0.1-alpha non è firmata per Secure Boot.** Né la ISO live, né il
  GRUB installato sul disco, né il kernel portano una firma riconosciuta
  dal firmware dei PC in commercio.
- Non includiamo `shim` (il piccolo bootloader firmato Microsoft che
  usano Ubuntu/Fedora per partire con Secure Boot attivo) e non
  includiamo `sbctl` di serie.
- Conseguenza pratica: **per installare TushiOS devi disattivare Secure
  Boot** nelle impostazioni UEFI del PC, almeno temporaneamente. Su
  molti PC Windows 11 è attivo di fabbrica, quindi è probabile che la
  chiavetta live non parta finché non lo disattivi.
- Dopo l'installazione hai due strade, entrambe legittime:
  1. **Lasciarlo disattivato.** È la scelta semplice e supportata.
     TushiOS funziona identica; perdi solo la verifica crittografica
     della catena di avvio (vedi sotto cosa protegge davvero).
  2. **Riattivarlo con le tue chiavi** tramite `sbctl`, seguendo questa
     guida. È una procedura da utente avanzato: richiede il terminale,
     tocca le chiavi del firmware e, se sbagliata, può impedire l'avvio
     finché non la sistemi. Leggi prima i rischi.

## Cosa protegge Secure Boot (e cosa no)

Secure Boot fa sì che il firmware UEFI esegua solo bootloader e kernel
firmati con chiavi fidate. Serve contro malware che si installa *prima*
del sistema operativo (bootkit) e contro modifiche non autorizzate
all'avvio. Non è un antivirus, non protegge dai phishing, non cifra il
disco (quello è BitLocker su Windows / LUKS su Linux). Per un PC
domestico il rischio reale di un bootkit è basso; il motivo più comune
per riattivarlo è il dual boot con Windows: alcuni giochi con
anti-cheat (es. Vanguard) e alcune policy aziendali richiedono Secure
Boot attivo **su Windows**, e disattivarlo può bloccarli.

## Passo 1 — Disattiva Secure Boot per installare

1. Se Windows usa **BitLocker**, prima sospendilo
   (*Impostazioni → Privacy e sicurezza → Crittografia dispositivo*,
   oppure cerca "Gestisci BitLocker" → *Sospendi protezione*) e
   **salva la chiave di ripristino** (48 cifre) fuori dal PC: su carta,
   sul telefono, nell'account Microsoft. Cambiare lo stato di Secure
   Boot è esattamente il tipo di modifica che fa chiedere a BitLocker
   la chiave di ripristino al riavvio. Senza chiave e senza account,
   i dati cifrati sono persi: non c'è un modo per aggirarlo.
2. Riavvia nelle impostazioni UEFI: da Windows, *Impostazioni →
   Sistema → Ripristino → Avvio avanzato → Riavvia ora*, poi
   *Risoluzione dei problemi → Opzioni avanzate → Impostazioni firmware
   UEFI*. In alternativa, il tasto all'accensione (di solito `F2`,
   `Canc`, `F10` o `Esc`, dipende dal produttore).
3. Cerca **Secure Boot** (spesso sotto *Security* o *Boot*) e mettilo
   su **Disabled**. Se è bloccato, a volte serve prima impostare una
   password amministratore del firmware o passare la modalità da
   *Standard* a *Custom*: varia per produttore, il manuale del tuo PC
   è la fonte giusta.
4. Salva, avvia dalla chiavetta live e installa TushiOS normalmente.
   Verifica che TushiOS (e Windows, se in dual boot) si avviino bene
   **prima** di pensare a riattivare Secure Boot.

Se ti fermi qui, hai finito: è la configurazione supportata dalla v0.1-alpha.

## Passo 2 — Prima di riattivarlo: prerequisiti e rischi

Riattivare Secure Boot con `sbctl` significa **sostituire le chiavi del
produttore con chiavi tue** (più quelle Microsoft, vedi sotto) e
firmare tu GRUB e kernel. Da sapere prima di iniziare:

- **Rischio brick, piccolo ma reale.** Alcuni PC hanno firmware di
  periferiche (scheda video, controller) firmato e verificato all'avvio:
  se le chiavi Microsoft non sono presenti, quel firmware non viene
  caricato e in casi rari la macchina può non partire o perdere
  l'accesso alle impostazioni UEFI. Per questo in questa guida si usa
  sempre `enroll-keys --microsoft`, che mantiene le chiavi Microsoft
  accanto alle tue: **non omettere quel flag**, soprattutto in dual boot
  (senza, Windows non si avvia più con Secure Boot attivo).
- **BitLocker chiederà la chiave di ripristino** al primo avvio di
  Windows dopo il cambio di chiavi, quasi certamente. Chiave a portata
  di mano e BitLocker sospeso prima di iniziare, come al Passo 1.
- **Aggiornamenti del firmware** (BIOS/UEFI) a volte ripristinano le
  chiavi di fabbrica: TushiOS smette di partire finché non ripeti
  l'iscrizione delle chiavi o non disattivi Secure Boot. Non si perde
  nulla, ma è un intoppo da conoscere.
- **Moduli kernel non firmati non si caricano.** Con Secure Boot attivo
  il kernel rifiuta moduli senza firma valida: driver DKMS compilati in
  locale e, potenzialmente, il driver NVIDIA installato da pacchetto
  (firmato con la chiave di Arch, non con la tua) possono smettere di
  funzionare. Se giochi con NVIDIA, valuta se il gioco vale la candela.
- **La catena non è completa.** TushiOS non usa le *unified kernel
  image*: l'initramfs non è firmato e GRUB lo carica comunque. Firmare
  GRUB e kernel alza l'asticella, ma non è la protezione totale che
  otterresti con una configurazione pensata per Secure Boot fin
  dall'inizio. Meglio saperlo.
- **Memtest86+** dal menu GRUB non è firmato: con Secure Boot attivo
  non partirà. Normale.
- Le tue chiavi private `sbctl` stanno sul disco
  (`/var/lib/sbctl/keys`), non cifrate da una password: chi ha accesso
  root al tuo sistema può firmare ciò che vuole. È il modello di
  `sbctl`, uguale su Arch: accettalo consapevolmente o lascia perdere.

Prerequisiti pratici: TushiOS installata e avviabile in modalità UEFI
(non legacy/BIOS: lì Secure Boot non esiste), backup dei dati
importanti, chiave di ripristino BitLocker se applicabile, PC collegato
alla corrente, e la chiavetta live di TushiOS a portata di mano.

## Passo 3 — Metti il firmware in Setup Mode

Per iscrivere chiavi tue, il firmware deve essere in **Setup Mode**,
cioè senza Platform Key. Si ottiene dalle impostazioni UEFI, nella
sezione Secure Boot, con voci tipo *Clear Secure Boot Keys*,
*Delete all Secure Boot variables* o *Reset to Setup Mode* (il nome
varia per produttore). Su alcuni firmware serve prima passare a
modalità *Custom*.

Attenzione: cancellare le chiavi è il passaggio delicato. Fallo solo se
hai letto i rischi sopra e hai la chiave BitLocker. Non toccare altre
voci (in particolare non cancellare le chiavi TPM e non disattivare il
TPM: BitLocker ne ha bisogno).

Poi avvia TushiOS normalmente (con Secure Boot ancora disattivato o in
Setup Mode, GRUB non firmato parte lo stesso).

## Passo 4 — Crea e iscrivi le chiavi con sbctl

In Konsole:

```bash
sudo pacman -S sbctl
sudo sbctl status
```

`status` deve mostrare **Setup Mode: Enabled** e **Secure Boot:
Disabled**. Se Setup Mode non è attivo, torna al Passo 3: senza,
`enroll-keys` fallisce.

```bash
sudo sbctl create-keys
sudo sbctl enroll-keys --microsoft
```

`create-keys` genera le tue chiavi (PK, KEK, db). `enroll-keys
--microsoft` le scrive nel firmware **insieme** alle chiavi Microsoft:
è il flag che mantiene avviabili Windows e il firmware delle
periferiche. Se `sbctl` si lamenta di file immutabili in `efivarfs`,
il messaggio stesso indica il comando `chattr -i` da eseguire; se
fallisce per altri motivi, fermati e cerca l'errore nell'
[Arch Wiki](https://wiki.archlinux.org/title/Unified_Extensible_Firmware_Interface/Secure_Boot)
prima di forzare alcunché. **Non** usare mai il flag
`--yes-this-might-brick-my-machine` su un PC vero: esiste per le
macchine virtuali.

Da questo momento il firmware ha le tue chiavi: **non riavviare finché
non hai firmato GRUB e kernel** (Passo 5), o TushiOS non partirà con
Secure Boot attivo.

## Passo 5 — Firma GRUB e kernel

TushiOS installa GRUB nella partizione EFI montata su `/boot/efi`,
con identificativo `TushiOS`, e il kernel è `linux-lts`. I file da
firmare sono:

```bash
sudo sbctl sign --save /boot/efi/EFI/TushiOS/grubx64.efi
sudo sbctl sign --save /boot/efi/EFI/BOOT/BOOTX64.EFI
sudo sbctl sign --save /boot/vmlinuz-linux-lts
sudo sbctl verify
```

- `--save` registra i file nel database di `sbctl`: a ogni
  aggiornamento di kernel o GRUB, l'hook di pacman incluso in `sbctl`
  li rifirma automaticamente. Senza `--save`, il primo aggiornamento
  del kernel ti lascerebbe con un kernel non firmato e un sistema che
  non parte.
- `verify` elenca i file EFI trovati e se sono firmati: tutto ciò che
  serve all'avvio deve risultare firmato. Se segnala altri file (es.
  `memtest86+`), è atteso che restino non firmati e non avviabili con
  Secure Boot attivo.
- **E shim?** TushiOS non lo include, e comunque shim **non si firma
  con sbctl**: è già firmato Microsoft ed è lui a verificare le firme
  successive tramite chiavi MOK. Firmarlo con la tua chiave lo
  renderebbe inutile. Se in futuro TushiOS adottasse shim, questa
  guida cambierà; oggi la strada è chiavi proprie + GRUB firmato.

## Passo 6 — Riattiva Secure Boot e verifica

1. Riavvia nelle impostazioni UEFI e metti **Secure Boot: Enabled**
   (la modalità deve restare quella con le tue chiavi: se il firmware
   offre *Restore factory keys* / *Install default keys*, **non**
   usarla, cancellerebbe le tue).
2. Avvia TushiOS: deve partire dal menu GRUB come sempre.
3. In Konsole, `sudo sbctl status` deve mostrare **Secure Boot:
   Enabled** e **Setup Mode: Disabled**.
4. Se sei in dual boot, avvia anche Windows: preparati a inserire la
   chiave di ripristino BitLocker la prima volta, poi riattiva la
   protezione BitLocker da Windows (*Riprendi protezione*).
5. Dopo il primo aggiornamento di sistema che tocca kernel o GRUB,
   ricontrolla con `sudo sbctl verify` che le firme siano state
   rinnovate dall'hook. Se un aggiornamento reinstalla GRUB
   (`grub-install` manuale), rifirma a mano con `sudo sbctl sign-all`.

## Se qualcosa va storto (recovery)

- **TushiOS non parte, errore "Security Violation" / "Invalid
  signature":** quasi sempre un file non firmato (kernel aggiornato
  senza rifirma, GRUB reinstallato). Entra nelle impostazioni UEFI,
  **disattiva Secure Boot**, avvia TushiOS, poi
  `sudo sbctl sign-all && sudo sbctl verify` e riattiva Secure Boot.
- **Windows chiede la chiave BitLocker a ogni avvio:** inseriscila,
  poi da Windows sospendi e riprendi la protezione BitLocker per
  aggiornare le misure di avvio. Se la chiede ancora, verifica che le
  chiavi Microsoft siano iscritte (`sudo sbctl status` elenca le
  *Vendor Keys*).
- **Vuoi tornare indietro del tutto:** disattiva Secure Boot nelle
  impostazioni UEFI e, se vuoi, usa *Restore factory keys* per
  ripristinare le chiavi del produttore. Da TushiOS puoi anche
  rimuovere le tue chiavi dal firmware con `sudo sbctl reset` (rimette
  il firmware in Setup Mode). Il sistema continua a funzionare: le
  firme sui file restano, ma nessuno le verifica più.
- **Non riesci più a entrare nelle impostazioni UEFI:** è lo scenario
  brick, raro ma documentato su alcuni modelli quando mancano le
  chiavi Microsoft. Prova il tasto di recovery del produttore e la
  procedura di reset CMOS del manuale; se non basta, è assistenza del
  produttore. È il motivo per cui `--microsoft` non è opzionale in
  questa guida.
- **Chiavetta live che non parte:** la live non è firmata, quindi con
  Secure Boot attivo non partirà mai, nemmeno dopo questa procedura.
  Per usarla (reinstallazione, recupero password) disattiva Secure
  Boot temporaneamente.

## In sintesi

| | Secure Boot disattivato | Con sbctl (questa guida) |
|---|---|---|
| Installazione TushiOS | ✅ | ❌ (prima disattiva) |
| Avvio TushiOS | ✅ | ✅ se GRUB/kernel firmati |
| Avvio Windows dual boot | ✅ (BitLocker può chiedere la chiave) | ✅ con `--microsoft` |
| Anti-cheat che lo richiedono su Windows | ❌ | ✅ |
| Driver NVIDIA / moduli DKMS | ✅ | ⚠️ possono non caricarsi |
| Manutenzione | nessuna | verificare le firme agli aggiornamenti |
| Supporto TushiOS v0.1-alpha | ✅ configurazione supportata | ⚠️ procedura Arch standard, non testata su hardware fisico con TushiOS |

Se non hai un motivo concreto (dual boot con giochi che lo richiedono,
policy aziendale, curiosità consapevole), **lasciarlo disattivato è la
scelta giusta per la v0.1-alpha**. Quando e se TushiOS firmerà ISO e
bootloader di serie, questa pagina verrà riscritta: finché leggi
questo, non è successo.

Riferimenti: [Arch Wiki — Secure Boot](https://wiki.archlinux.org/title/Unified_Extensible_Firmware_Interface/Secure_Boot),
[manuale sbctl](https://man.archlinux.org/man/sbctl.8).
