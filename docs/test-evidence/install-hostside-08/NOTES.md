# NOTE installato host-side ISO8 (install-hostside-08, 2026-12-20) — C1 in corso

ISO8 `tushios-2026.12.20-x86_64.iso` SHA256
`4802c7da7c775889512ebe241bf6c23cb729f376af0b66ec5592ded8b0d09922`
riverificata. **NON Calamares end-to-end**: disco host-side replicando
hostside07 (extract squashfs 371388 file in archroot, overlay+ownership
bind 51 path/38 bind, chroot inner-config identica, postinstall reale
rc=0 shim findmnt, mkfs.btrfs --rootdir @/@home/@snapshots/@var_log,
ESP 512MiB mtools, GPT Python, disco raw sparse 24G + pristine).
Skel intatto: LP_NUM_THREADS=1 environment.d, fadeEnabled=true,
AllowTearing=false verificati nel rootfs estratto. Utente tester,
niente autologin, serial-getty root harness (come ISO7).
Deviazioni: dbus-helper mode 4510 (come ISO7); disco raw invece di
qcow2 (quota workspace su qemu-img convert); rootfs-lower/airootfs.sfs
scratch rimossi post-build per quota.
Host: reboot 14:39 UTC ha ucciso primo build (mkfs) e rimosso QEMU
da /usr (reinstallato dai .deb in apt cache, qemu 8.2.2+ovmf).
Altro QEMU live run3 (altro agente swarm, softpipe/glFinish) attivo
dalle 14:46 UTC: C1 attende slot singolo QEMU per non contaminare
timing, oppure dichiara contesa se lanciato in parallelo.

## C1 esito
Da registrare: login freddo >=10min stesso pid, ripetuto 2x.
