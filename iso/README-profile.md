# TushiOS — profilo archiso core

Workstream 2/12 (profilo archiso core). Base: spec `docs/NOTION-SPEC.md`
(Arch + archiso, KDE Plasma stile Windows 11, Calamares, `linux-lts`,
Btrfs, zram, target anche 4 GB di RAM, niente asset Microsoft) e profilo
`releng` di archiso recente. Qui stanno solo profilo, repo di build e
bootloader: pacchetti (`packages.x86_64`), `airootfs/`, script e pacchetti
TushiOS sono di altri workstream.

## File

| File | Ruolo |
|---|---|
| `profiledef.sh` | `iso_name=tushios`, `iso_label=TUSHIOS_YYYY_MM`, publisher/application, `install_dir=arch`, `buildmodes=('iso')`, `bootmodes=('bios.syslinux' 'uefi.grub')`, squashfs zstd livello 15, `file_permissions` |
| `pacman.conf` | Repo di build: `core`, `extra`, `multilib` attivo, `[tushios]` locale |
| `bootstrap_packages.x86_64` | Solo per eventuale buildmode `bootstrap`; non usato dalla build ISO |
| `grub/grub.cfg` | Menu UEFI (GRUB): live, live `nomodeset`, Memtest86+ EFI, firmware setup, riavvio/spegnimento; timeout 5 s |
| `syslinux/syslinux.cfg` | Ingresso BIOS: include `archiso_sys.cfg` (niente PXE nella v1) |
| `syslinux/archiso_head.cfg` | Testata vesamenu, timeout 50 (5 s), colori |
| `syslinux/archiso_sys.cfg` | Voci live BIOS, stessi kernel/parametri di GRUB |
| `syslinux/archiso_tail.cfg` | Sistema esistente, Memtest86+ BIOS, riavvio, spegnimento |

## Scelte chiave

- **Bootmodes**: nomi correnti archiso `bios.syslinux` + `uefi.grub`
  (verificati su releng master e mkarchiso recente; i vecchi nomi
  granulari tipo `uefi-x64.grub.esp` / `bios.syslinux.mbr` sono superati).
- **Kernel live**: `linux-lts` ovunque
  (`/arch/boot/x86_64/vmlinuz-linux-lts` +
  `initramfs-linux-lts.img`), microcode `intel-ucode.img` +
  `amd-ucode.img` come initrd separati prima dell'initramfs.
- **Parametri live** (identici GRUB/Syslinux):
  `archisobasedir=arch archisolabel=%ARCHISO_LABEL% quiet loglevel=3 copytoram=no`
  (+ `nomodeset plymouth.enable=0` nella voce fallback, senza
  `splash`). `splash` attiva Plymouth tema tushios (P0-2).
  `copytoram=no` è essenziale sul target 4 GB di RAM.
- **Placeholder mkarchiso**: `%ARCHISO_LABEL%`, `%INSTALL_DIR%`, `%ARCH%`
  vengono sostituiti in build da `profiledef.sh`; non scrivere a mano
  label/percorsi nei `.cfg`, così restano coerenti per costruzione.
  Nota: releng recente usa anche `archisodevice=UUID=%ARCHISO_UUID%`;
  qui si usa `archisolabel` da spec (funziona anche se l'ISO è copiata
  su USB con la sua etichetta volume).
- **Compressione**: squashfs `zstd -Xcompression-level 15 -b 1M`
  (spec: ISO 2,5–3,5 GB senza rallentare boot/build; niente `-Xbcj`).
- **`multilib` attivo**: serve a Steam/Wine/lib32 per chi arriva da
  Windows; abilitare il repo non installa nulla, costo ISO nullo finché
  `packages.x86_64` non chiede pacchetti `lib32-*`.
- **Repo `[tushios]`**: build locale `Server=file:///repo` con
  `SigLevel=Optional TrustAll` (pacchetti non ancora firmati; `repo/`
  del progetto va montata/collegata su `/repo` sulla macchina di build).
  In produzione (spec): firmare i pacchetti con la chiave GPG TushiOS,
  passare a `SigLevel=Required`, importare la chiave pubblica nel
  keyring e puntare al repo HTTPS pubblico. Mai distribuire `TrustAll`
  nel sistema installato.
- **`file_permissions`**: `/etc/shadow` e `/etc/gshadow` `0:0:400`,
  `/etc/sudoers.d` e `/root` `0:0:750`,
  `/usr/local/bin/tushios-update` `0:0:755`. Ogni percorso deve esistere
  nell'airootfs finale, altrimenti mkarchiso fallisce.

## Perché niente `efiboot/`

`efiboot/loader/` è la configurazione di **systemd-boot**. La spec
sceglie GRUB per UEFI (`uefi.grub`), quindi `efiboot/` non serve e non
viene creato: crearlo vuoto o con voci systemd-boot sarebbe incoerente
(mkarchiso lo ignorerebbe o, peggio, confonderebbe la manutenzione).
Se in futuro si aggiungesse `uefi.systemd-boot` ai bootmodes, allora
andrebbero create `efiboot/loader/loader.conf` e le voci in
`efiboot/loader/entries/` con gli stessi kernel/parametri di `grub.cfg`.

## Dipendenze da altri workstream

`packages.x86_64` deve contenere almeno, per questo profilo:

- `linux-lts` (+ `linux-lts-headers` da spec), `linux-firmware`,
  `mkinitcpio`, `mkinitcpio-archiso` (hook archiso nell'initramfs),
  `base`;
- `intel-ucode`, `amd-ucode` (file `/boot/*-ucode.img` copiati da
  mkarchiso in `/arch/boot/`);
- `grub`, `efibootmgr` (bootmode `uefi.grub`), `syslinux`
  (bootmode `bios.syslinux`: fornisce vesamenu/chain/reboot/poweroff);
- `memtest86+` (voce RAM test BIOS) e `memtest86+-efi` (voce RAM test
  UEFI): senza, mkarchiso avvisa e le voci Memtest vanno rimosse;
- `sudo` (per `/etc/sudoers.d`) e i pacchetti base che forniscono
  `/etc/shadow`, `/etc/gshadow`, `/root`.

`airootfs/` deve fornire `/usr/local/bin/tushios-update` (permesso
forzato `755` da `file_permissions`) e la configurazione mkinitcpio con
hook `archiso` che generi `initramfs-linux-lts.img`.

`scripts/build.sh` deve: avere `archiso` installato (macchina Arch/VM),
rendere disponibile il repo locale su `/repo` (o riscrivere `Server` in
`pacman.conf`) prima di `mkarchiso -v -w workdir -o out/ iso/`.

## Verifiche fatte

- `bash -n profiledef.sh` (sintassi) e source del file con stampa di
  label/bootmodes/permessi.
- Coerenza label/kernel/parametri tra `grub/grub.cfg`,
  `syslinux/archiso_sys.cfg` e `profiledef.sh` via grep (stessi
  placeholder, stesso `vmlinuz-linux-lts`/`initramfs-linux-lts.img`,
  stessi parametri, timeout 5 s in entrambi).
- Nomi bootmode verificati contro archiso recente (releng master /
  output mkarchiso 2026): `bios.syslinux`, `uefi.grub`.
- Non verificabile qui: build reale `mkarchiso` e boot in QEMU (niente
  archiso su questa macchina, RAM scarsa, pacchetti/airootfs di altri
  workstream non ancora presenti).
