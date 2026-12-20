# LUKS — cifratura disco (SEC-01, workstream J5)

Stato: implementato in configurazione il 2026-12-19, **non ancora
testato in VM**. Finché il test VM in fondo a questo documento non è
stato eseguito e registrato, LUKS va considerato sperimentale e non
va dichiarato supportato in FAQ/release notes. Chiude il finding
SEC-01 di `docs/SECURITY-AUDIT.md` (e mitiga SEC-16: con root cifrata
l'edit della cmdline GRUB richiede prima la passphrase).

## Cosa offre l'installer

- Partizionamento automatico ("cancella disco", "affianca"): checkbox
  di cifratura del sistema (`enableLuksAutomatedPartitioning: true` in
  `partition.conf`). Viene cifrata la partizione root; ESP
  (`/boot/efi`) resta in chiaro, `/boot` sta dentro la root cifrata
  (niente `/boot` separata, come nel layout non cifrato).
- Partizionamento manuale: cifratura per singola partizione (root
  e/o altre), come già permetteva Calamares.
- Swap: default nessuna partizione swap (zram). Se l'utente sceglie
  swap piccola/suspend nel partizionamento automatico con cifratura,
  Calamares cifra anche la swap; l'ibernazione però **non è
  supportata** in v0.1-alpha (nessun hook `resume` nell'initramfs, già così
  senza LUKS): non prometterla.
- Passphrase dimenticata = dati persi. Nessuna recovery key stile
  BitLocker, nessun escrow. Va detto all'utente in welcome/quickstart
  (fuori scope J5, da fare prima di dichiarare LUKS supportato).
  Consigliabile anche suggerire il backup dell'header LUKS
  (`cryptsetup luksHeaderBackup`) agli utenti avanzati.

## Scelte tecniche

### Generazione LUKS1 (pinnata)

`luksGeneration: luks1` in `partition.conf`. Motivo: `/boot` è dentro
la root cifrata, quindi GRUB deve sbloccare il container per leggere
kernel e initramfs. GRUB sblocca LUKS1 (PBKDF2) in modo affidabile;
LUKS2 con Argon2id (il default di `cryptsetup luksFormat`) non è
sbloccabile dal GRUB dei repo Arch, e Calamares non permette di
chiedere LUKS2+PBKDF2. È anche il default upstream di Calamares,
qui reso esplicito per non dipendere da cambi futuri di default.

Compromesso consapevole: LUKS1 ha KDF più debole (PBKDF2, niente
Argon2id) e niente protezione di integrità dei metadati. La
cifratura dei dati (AES-XTS) è la stessa. Alternative future, da
valutare con test dedicati: `/boot` separata non cifrata + LUKS2
(kernel/initramfs in chiaro, superficie di manomissione nota),
oppure systemd-boot/UKI su ESP + LUKS2 (perde il boot da snapshot
grub-btrfs, motivo per cui restiamo su GRUB).

### Sblocco al boot: hook `encrypt`, condizionale

Gli HOOKS dell'installato sono udev-based
(`base udev microcode modconf kms keyboard keymap consolefont
block filesystems fsck`), quindi l'hook giusto è
`encrypt`, **non** `sd-encrypt` (che richiede l'hook `systemd`).

`postinstall.sh` passo 1c rileva la root cifrata nel chroot (root su
`/dev/mapper/*` oppure entry attive in `/etc/crypttab`, scritto dal
modulo fstab che gira prima) e solo in quel caso inserisce `encrypt`
dopo `block` (e dopo `keyboard`/`keymap`, così la passphrase si
digita col layout scelto) e prima di `filesystems`. Su root in
chiaro l'initramfs resta identico a prima: niente cryptsetup e
librerie in più, nessuna richiesta di passphrase a vuoto. Il drop-in
`/etc/mkinitcpio.conf.d/tushios.conf` resta sul sistema installato,
quindi gli aggiornamenti kernel rigenerano l'initramfs con `encrypt`
anche in futuro. Chi cifra a mano dopo l'installazione deve
aggiungere `encrypt` agli HOOKS e rigenerare (`mkinitcpio -P`).

### Cmdline e GRUB: li scrive grubcfg

Nessun `cryptdevice=` hardcoded in `grubcfg.conf` (l'UUID esiste solo
a installazione fatta). Il modulo grubcfg di Calamares, se la root è
cifrata, appende a `/etc/default/grub`:

- una seconda riga `GRUB_CMDLINE_LINUX_DEFAULT="quiet
  cryptdevice=UUID=<uuid container>:<mapper> root=/dev/mapper/<mapper>
  [splash]"` — è l'ultima assegnazione, quindi quella effettiva; i
  parametri nei `defaults:` di `grubcfg.conf` non vengono fusi in
  questa riga (comportamento preesistente, vale anche senza LUKS);
- `GRUB_ENABLE_CRYPTODISK=y`, perché non c'è una `/boot` separata non
  cifrata. `grub-install` incorpora i moduli `cryptodisk`/`luks` di
  conseguenza: niente da aggiungere a `GRUB_PRELOAD_MODULES`.

`/etc/crypttab` lo scrive il modulo fstab (`crypttabOptions: luks`
già presente in `fstab.conf`). `cryptsetup` è già in
`iso/packages.x86_64`, quindi presente in live e installato.

### Doppia richiesta di passphrase (nota UX)

Con `/boot` cifrata la passphrase viene chiesta due volte con lo
stesso segreto: prima da GRUB (per leggere kernel/initramfs), poi
dall'hook `encrypt` nell'initramfs (per montare la root). È il
comportamento standard di questo layout senza keyfile. Calamares ha
il modulo `luksbootkeyfile` (keyfile nell'initramfs, che sta dentro
il container cifrato, quindi protetto) per la richiesta singola:
non attivato in J5 perché richiede cambi a `settings.conf` e un test
VM dedicato; da valutare dopo il primo test LUKS riuscito. Attenzione
layout tastiera: GRUB usa il layout di default della console
(essenzialmente US) finché non si configura diversamente — passphrase
con caratteri speciali dipendenti dal layout italiano possono
risultare diverse tra prompt GRUB e prompt initramfs. Da verificare
in VM con passphrase con simboli e layout IT; nel dubbio consigliare
passphrase con caratteri non ambigui.

### Snapshot Btrfs

Nessun conflitto atteso: snapper/grub-btrfs lavorano sul filesystem
dentro il container; le voci snapshot del menu GRUB leggono kernel e
initramfs dal subvolume snapshot dopo lo sblocco GRUB, e
`cryptdevice=` è identico. Da verificare in VM (boot da snapshot con
LUKS attivo) perché è il percorso che conta in caso di aggiornamento
rotto.

## Test VM obbligatorio (prima di dichiarare LUKS supportato)

Installazione completa da ISO in QEMU (UEFI; ripetere BIOS legacy se
si vuole dichiarare anche quello), almeno:

1. Automatico "cancella disco" + cifratura + Btrfs: installazione
   completa senza errori; al reboot prompt passphrase GRUB, prompt
   initramfs, login grafico raggiunto.
2. Passphrase sbagliata a entrambi i prompt: rifiutata, riprova
   possibile, niente panic/hang.
3. Layout tastiera IT con passphrase contenente simboli: digitabile
   a entrambi i prompt (vedi nota sopra).
4. Sistema installato: `lsblk` mostra root su mapper LUKS,
   `/etc/crypttab` presente, HOOKS con `encrypt` nel drop-in
   mkinitcpio, `cryptdevice=` nella cmdline (`/proc/cmdline`),
   `GRUB_ENABLE_CRYPTODISK=y` in `/etc/default/grub`.
5. Aggiornamento kernel (o `mkinitcpio -P` manuale) + reboot: sblocco
   ancora funzionante.
6. Snapshot: creare snapshot snapper, reboot, boot dalla voce
   snapshot in GRUB con LUKS.
7. Dual-boot simulato (disco con Windows o seconda partizione):
   "affianca" + cifratura, voce Windows ancora presente e avviabile.
8. Installazione senza cifratura (regressione): HOOKS senza
   `encrypt`, nessun prompt passphrase, boot normale.
9. Manuale con sola `/home` cifrata (root in chiaro): boot senza
   blocco, sblocco home funzionante o comportamento documentato.

Registrare evidenza (log/screenshot) come per gli altri test di
installazione e aggiornare questo file e SEC-01 in
`docs/SECURITY-AUDIT.md` con l'esito.
