# Calamares ISO8 — pagine GUI pendenti, config statica verificata

Run live: boot-bios-08 (BIOS, -vga std, 2048 MiB smp1, disco
qcow2 20 GiB). Desktop live **non raggiunto entro t+22 min**
(nero post-Plymouth, vedi `../boot-bios-08/notes.md`): pagine GUI
Calamares (welcome/locale/tastiera/partizioni/utenti/riepilogo,
screenshot) **pendenti**, bloccate dal desktop, non da Calamares.
Exec completa: non tentata, non fattibile in minuti sotto TCG
smp1 conteso (dichiarato).

## Default attesi in GUI — verificati staticamente in repo

Fonte: `packages/tushios-calamares-config/files/etc/calamares/`
(config pacchettizzata nell'ISO8; verifica GUI resta pendente).

- **Locale**: `modules/locale.conf` region Europe, zone Rome,
  geoip none → it_IT deterministico, niente rete.
- **Tastiera**: `modules/keyboard.conf` guessLayout da locale
  (it_IT → layout italiano), useLocale1 pinnato.
- **Disco**: `modules/partition.conf` defaultFileSystemType
  **btrfs** (subvolumi in mount.conf), GPT anche su BIOS,
  initialPartitioningChoice none, manuale consentito.
- **LUKS OFF di default**: enableLuksAutomatedPartitioning true =
  checkbox "Cifra il sistema" disponibile opt-in (LUKS1), non
  preselezionata da config.
- **Swap**: userSwapChoices + initialSwapChoice **none** (zram);
  chiavi legacy rimosse apposta per evitare in stderr
  "ERROR: Partition-module configuration mixes old- and new-style
  swap settings" (run05) — log GUI da riverificare a desktop vivo.
- **Autologin checkbox presente OFF**: `modules/users.conf`
  displayAutologin true, doAutologin **false**; password vera
  obbligatoria (allowWeakPasswords false), root senza password.
- **Avvio live senza password**: autologin SDDM live
  (`iso/airootfs/etc/sddm.conf.d/10-tushios-live.conf`, User=tushios,
  shadow vuota) — in questa run il greeter/desktop non è apparso,
  quindi non confermato a video su ISO8/std.

## Aggiornamento chiusura run boot-bios-08

Greeter raggiunto (italiano, IT, Europe/Rome a video), ma sessione
desktop crashata plasmashell/kded6 SIGABRT sia da autologin sia da
login manuale: **pagine GUI Calamares restano pendenti**, bloccate
dalla sessione live ISO8 anche su -vga std/BIOS. Da riverificare su
ISO9/session stabile: welcome, locale Europe/Rome, tastiera IT,
partizioni Btrfs + LUKS OFF + swap none senza ERROR in log, utenti
checkbox autologin presente OFF, riepilogo.
