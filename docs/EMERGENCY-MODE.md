# Modalità emergenza (I4) — sistema che non si avvia

Stato: **implementata in repo, gate VM/hardware NON ancora passato.**
Pacchetto `packages/tushios-emergency/` + voce GRUB recovery.
Prima di dichiararla funzionante serve il gate in fondo a questo
documento (boot rotto vero recuperato da live USB senza terminale).

## Le tre strade, in ordine

Quando TushiOS non parte, l'utente ha tre strade, dalla più leggera:

1. **Voce GRUB recovery** (menu di avvio → «Opzioni avanzate» →
   voce *recovery*): il kernel parte in modalità singola, senza
   splash, con i messaggi a schermo. Serve quando il desktop è
   rotto ma il sistema sotto è vivo. Configurata in
   `iso/airootfs/etc/default/grub` e nei defaults di
   `packages/tushios-calamares-config/.../grubcfg.conf`
   (`GRUB_DISABLE_RECOVERY=false`,
   `GRUB_CMDLINE_LINUX_RECOVERY="single plymouth.enable=0
   systemd.show_status=true"`; `single` va ripetuto perché la
   variabile sostituisce il default di `10_linux`). Accanto resta
   il sottomenu snapshot di grub-btrfs (avvio in sola lettura da
   una copia di sicurezza, vedi `docs/UPDATE-ROLLBACK.md`).
2. **«Ripristina TushiOS»** (`tushios-recovery`, S2) se il sistema
   si avvia ma un aggiornamento l'ha guastato.
3. **«TushiOS Emergenza» dalla live USB** (questo documento) se il
   sistema non si avvia proprio, GRUB è rotto, o il desktop KDE di
   un utente è da reimpostare senza riuscire a fare login.

## TushiOS Emergenza: cosa fa

GUI PyQt6 italiana + stessa interfaccia CLI, pensata per chi arriva
da Windows (equivalente di «Ripristino all'avvio» + «Ripristino
configurazione di sistema» di Windows, dalla chiavetta):

1. **Rilevamento**: `lsblk -J`, candidati con filesystem
   Btrfs/ext4 (xfs incluso: è selezionabile nel partizionamento
   manuale), montati in sola lettura uno alla volta
   (`ro,nosuid,nodev,noexec`, Btrfs `subvol=@` con ripiego al
   subvolume di default) e riconosciuti da `/etc/os-release`
   (`ID=tushios`). Il disco della live è escluso; Windows/altri
   Linux vengono ignorati, mai toccati. I volumi LUKS chiusi sono
   elencati a parte e sbloccabili con la passphrase (solo stdin
   verso `cryptsetup --key-file -`, mai argv); dopo lo sblocco si
   ripete la ricerca.
2. **Rollback snapshot** (solo Btrfs): elenco copie da
   `@snapshots/<n>/info.xml` (snapper), conferma chiara, poi mount
   in scrittura secondo fstab dell'installazione (`@`, `@home`,
   `@snapshots`, `@var_log`, ESP) e **delega in chroot al meccanismo
   esistente**: `arch-chroot <target> /usr/bin/tushios-update
   --rollback <n> --yes`. Snapshot di sicurezza, sostituzione di
   `@`, vecchio sistema in `@.pre-rollback-*`, `/home` intatta:
   nessuna logica duplicata. Se nell'installazione manca
   `tushios-update`, l'operazione si rifiuta invece di improvvisare
   un rollback diverso.
3. **Riparazione bootloader GRUB**: mount come sopra, poi in chroot
   `grub-install` (UEFI: `--target=x86_64-efi
   --efi-directory=/boot/efi --bootloader-id=TushiOS`; BIOS:
   `--target=i386-pc` sul disco che contiene la root, derivato da
   lsblk, mai scelto a mano) + `grub-mkconfig -o
   /boot/grub/grub.cfg`. Con os-prober attivo nel target, Windows
   in dual boot viene rilevato e rimesso nel menu. Se in UEFI non
   si trova la partizione ESP da fstab, si rifiuta: meglio niente
   che un GRUB installato nel posto sbagliato.
4. **Reset config KDE** dell'utente installato scelto: elenco
   chiuso di file (`kdeglobals`, `kwinrc`, layout Plasma, ecc.)
   **spostati** in `~/.config/tushios-emergency-backup-<data>/`
   (mai cancellati, symlink mai seguiti), poi ricopiati da
   `/etc/skel/.config` dell'installazione dove presenti, proprietà
   restituita all'utente. Documenti e config non-KDE intatti.

## Sicurezza e privilegi

- GUI sempre utente normale (da root si rifiuta, rc 6); unico pezzo
  root è l'helper `/usr/lib/tushios-emergency/tushios-emergency-helper`,
  solo via `pkexec`, policy `org.tushios.emergency`
  (`auth_admin_keep`, mai `yes`, niente `allow_gui`): una password
  per ricerca + riparazione.
- Niente shell, mai: comandi solo argv costruiti da
  `emergency_core.py` (logica pura testata). Il device deve avere
  forma pulita **e** comparire in `lsblk` come candidato root (o
  volume LUKS per lo sblocco): device inventati o con metacaratteri
  sono rifiutati prima di qualunque mount.
- Conferma esplicita obbligatoria **anche nell'helper** (token
  `RIPRISTINA`/`RIPARA`/`REIMPOSTA`): la GUI chiede con pulsante
  predefinito «Annulla», la CLI fa digitare la parola. `--dry-run`
  stampa il piano JSON (mount + comandi) senza scrivere nulla;
  il rilevamento preliminare monta solo in lettura.
- Disco già montato altrove (installer aperto, mount manuale):
  le operazioni che scrivono si rifiutano. Mount temporanei sotto
  `/run/tushios-emergency/target-<pid>`, smontati in ordine inverso
  in ogni caso; se uno smontaggio fallisce viene detto chiaramente
  di riavviare invece di scollegare il disco.
- Override di test (`TUSHIOS_EMERGENCY_TEST=1` + binari mock)
  ignorati con `PKEXEC_UID` presente, come in `tushios-recovery`.
- Errori in italiano umano (password annullata, disco cifrato,
  niente copie, ESP mancante…), dettaglio tecnico separato.

CLI equivalente (per supporto/assistenza, non richiesta all'utente):

```bash
tushios-emergency scan
tushios-emergency unlock /dev/sdc1
tushios-emergency snapshots /dev/sda2
tushios-emergency rollback /dev/sda2 42 --dry-run
tushios-emergency rollback /dev/sda2 42
tushios-emergency grub-repair /dev/sda2
tushios-emergency kde-reset /dev/sda2 tushi
```

## Integrazione ISO — FATTA in ISO11 (1457d7c, contenuto verificato; gate VM/hardware aperto)

Il pacchetto esiste e `scripts/repo.sh` builda `packages/*`, ma
**non è ancora nella ISO**. Per metterlo sulla live servono, in un
commit di integrazione separato:

1. `tushios-emergency` in `iso/packages.x86_64` (accanto a
   `tushios-recovery`, con commento I4);
2. `"org.tushios.emergency"` nell'allowlist di
   `iso/airootfs/etc/polkit-1/rules.d/49-tushios-live.rules`
   (`allowedIds`): senza, in live `pkexec` chiede la password di
   amministratore che non esiste (utente live con password vuota)
   e lo strumento è irraggiungibile da GUI — stesso motivo per cui
   Calamares/Gufw/updater sono in allowlist. La regola viene rimossa
   dal sistema installato da postinstall, quindi sull'installato
   resta `auth_admin_keep` vero;
3. opzionalmente icona desktop live / scheda welcome «Il computer
   non si avvia?» che lancia `tushios-emergency` (pacchetti
   welcome/skel, lavori paralleli).

Finché 1+2 non sono fatti e verificati in una ISO, la modalità
emergenza **non va annunciata** come presente sulla chiavetta.

## Test su host (fatti)

```bash
python3 -m unittest discover -s packages/tushios-emergency/tests -v
```

22 test: 21 passati, 1 saltato (host root: il test «override mock
ignorati sotto pkexec» richiederebbe uno scan vero). Copertura:

- logica pura: parsing os-release/lsblk/fstab/passwd/info.xml,
  candidati (live e Windows esclusi), piano mount Btrfs/ext4,
  costruzione comandi GRUB UEFI/BIOS, rollback, unlock;
- injection safety: device/numero snapshot/utente/mountpoint con
  metacaratteri, `..`, shell — tutti rifiutati;
- helper end-to-end con mock (lsblk/mount/umount/arch-chroot/
  cryptsetup finti, fixture su disco temporaneo): scan trova solo
  TushiOS + LUKS da sbloccare, elenco snapshot, rollback senza
  conferma rifiutato e con conferma delegato con argv esatti,
  `--dry-run` senza scritture, GRUB UEFI e BIOS, reset KDE con
  backup + ripristino da skel + symlink saltato + documenti
  intatti, passphrase LUKS solo su stdin.

Non verificato su host: GUI PyQt6 (assente sull'host di build:
solo `py_compile`; `--demo` da provare in VM), comportamento di
`tushios-update --rollback` **dentro un chroot** (findmnt/snapper
sul target montato dalla live), `grub-install` vero.

## Gate hardware/VM (NON passato — onesto)

Da eseguire e registrare prima di dichiarare I4 fatta, su VM KVM
e poi hardware vero:

- [ ] ISO con integrazione 1+2 sopra: «TushiOS Emergenza» si apre
      dalla live senza password impossibile, trova l'installazione.
- [ ] Boot rotto vero #1: voce GRUB/ESP rimossa o `grub.cfg`
      cancellato → riparazione GRUB da live → riavvio nel menu
      TushiOS (UEFI; ripetere BIOS legacy).
- [ ] Boot rotto vero #2: aggiornamento guasto simulato → rollback
      snapshot da live → sistema ripristinato, `/home` intatta,
      vecchio `@` conservato.
- [ ] Desktop KDE rotto (layout/config corrotti) → reset da live →
      login con layout Windows 11, backup presente in home.
- [ ] LUKS: installazione cifrata sbloccata da live e riparata
      (almeno GRUB; rollback se Btrfs su LUKS).
- [ ] Dual-boot Windows: dopo riparazione GRUB, Windows ancora nel
      menu e avviabile; partizione Windows intatta.
- [ ] Voce recovery GRUB presente e funzionante sull'installato
      (sottomenu avanzate, niente splash, messaggi visibili) e
      `GRUB_CMDLINE_LINUX_RECOVERY` davvero scritto da grubcfg
      Calamares in `/etc/default/grub` dell'installato.
- [ ] ext4 (niente snapshot): GRUB e reset KDE funzionano, rollback
      rifiutato con messaggio umano.
- [ ] PC 4 GB RAM: strumento usabile in live senza swap su disco.

## Limiti noti

- **Secure Boot**: non gestito (fuori scope v1, come da
  `docs/SECURE-BOOT.md`); `grub-install` non firma nulla.
- **LVM/RAID**: nessun attivazione volumi; un'installazione su LVM
  non viene rilevata finché il volume non è attivo.
- **Filesystem danneggiato**: niente fsck/riparazione Btrfs/ext4;
  se il mount in lettura fallisce, lo strumento lo dice e si ferma.
- **Reset password utente**: deliberatamente assente.
- ESP su disco diverso dalla root: gestita se dichiarata in fstab;
  ESP non in fstab → rifiuto in UEFI.
- Il rollback in chroot presuppone che `tushios-update` si comporti
  sul target montato come sul sistema avviato: da provare al gate
  (è il rischio tecnico principale di I4).
