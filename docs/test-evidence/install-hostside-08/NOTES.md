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

## C1 login1 freddo (2026-12-20 16:00 CET): FAIL
Boot 14:52:20 UTC in parallelo a QEMU live run3 altro agente
(contesa dichiarata, host load ~3-5, guest PSI cpu some avg10
39% al login). Greeter IT PASS shot-c1-03 (Plasma Wayland, IT).
S0 pre-login: blame ldconfig 35,7s installato (live 36,9s: NON
delta live), flathub 13,1s, timers flathub+6min/tmpfiles/snapper.
Login tester 16:00:23 CET (primo login, home/cache fredde):
kwin pid798 etimes41s vivo, morto entro 75s, coredump SIGSEGV
llvmpipe-0 9,2M 16:01 CET, restart pid920 anch'esso SIGSEGV
(c1-crash1.txt, c1login1-checks.txt). **Installato ISO8 freddo
crasha come live: discriminante NON live-only.** LP=1 non basta
al primo login freddo nemmeno su Btrfs; delta ISO8 (fade/
AllowTearing/bump pkgrel) o cold-cache generale restano candidati.
Prossimo: login2 caldo (stesso boot), poi A/B env su installato
(softpipe discriminante, glFinish prodotto) login freschi.

## A/B glFinish installato login1 (16:09 CET): FAIL ritardato
Env tester environment.d KWIN_DRM_FORCE_GL_FINISH_PRESENT=1,
verificato in environ kwin pid1328 (+LP=1). Sopravvissuto 194s
(baseline freddo morto ~47s), poi SIGSEGV cores 3->4, restart
pid1511 a 16:14:56, desktop/plasmashell mai raggiunti (ksplash
266s, kded timeout, schermo nero). Criterio rapido 3min: PASS
sopravvivenza, FAIL prodotto. glFinish da solo non chiude.
Prossimo: softpipe installato, poi triple/combo.

## A/B softpipe installato login1 (16:17 CET): sopravvivenza PASS
GALLIUM_DRIVER=softpipe env tester, verificato environ kwin
pid1720. kwin 263s + plasmashell pid1807 200s stesso pid, cores
fermi a 4, sotto guest load 9,5/PSI cpu some avg10 75% (2+ QEMU
host). Baseline freddo morto ~47s, glFinish 194s senza
plasmashell: softpipe chiaramente migliore, JIT llvmpipe
discriminante confermato. Schermo nero = "no outputs placeholder"
dopo cicli terminate/sddm-restart harness, desktop visibile NON
dimostrato (live softpipe nero 17min altro agente a94d000).
Leva repo applicata: TUSHIOs_KWIN_LEVER=softpipe condizionale
solo renderer software, per ISO9 rebuild+validazione desktop.
Se ISO9 live nero/lento inutilizzabile: revert o combo.

## Softpipe fresh boot login2 (16:28 CET): sopravvive, schermo nero
kwin pid671 168s + plasmashell 121s, cores fermi 4, ma schermo
nero e journal kwin: "Applying output configuration failed:
Preparing test buffer failed", client "no outputs placeholder".
Softpipe non alloca test buffer scanout virtio: **non usabile
come leva prodotto su virtio** nonostante sopravvivenza.
Leva repo softpipe a155ac7 da NON usare per ISO9 finche' combo
alternativa non testata: prossimo glfinish+triple fresh boot.

## A/B combo glfinish+triple fresh boot (16:37 CET): DESKTOP PASS
Env tester KWIN_DRM_FORCE_GL_FINISH_PRESENT=1 +
KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1 verificati environ kwin
pid662 (+LP=1, journal KWIN environment variables). kwin 318s +
plasmashell pid756 278s stesso pid, cores fermi 4, desktop
visibile con pannello/icone/orologio shot-ab-combo-6min 16:43.
Criterio plasmashell vivo incluso. Confronto: baseline freddo
47s crash, glFinish solo 194s no desktop, softpipe sopravvive
ma output buffer fail nero. **Leva vincente prodotto:
glfinish,triple condizionale renderer software.** Applicata repo
per ISO9. Caveat: 1 login, contesa host, validare live ISO9.

## Combo login2 fresh boot (16:48 CET): DESKTOP PASS riprodotto
kwin pid654 211s + plasmashell 183s + kded6 211s stesso pid,
cores fermi 4, 0 failed, desktop shot-ab-combo2-4min.
Combo glfinish+triple: 2/2 login fresh boot desktop visibile.
