# NOTE installato host-side ISO9 (install-hostside-09, 2026-12-20)

ISO9 SHA256 `175a911bb61535531e5a1ad8c748ec56db97afe59932cf02a3661a9a04eabaf0`
riverificata. **NON Calamares end-to-end**: riuso dichiarato disco C1
installato host-side ISO8 (copia sparse in `out/qemu-runs/hostside09/`),
aggiornato al contenuto ISO9 iniettando pre-login via HTTP host→guest i
soli file delta ISO9 (pkglist identica ISO8, rebuild-9 57 PASS/0 FAIL):
gate `etc/tushios/kwin-software-renderer.conf` (glfinish,triple),
`/usr/local/bin/tushios-kwin-renderer` 755, unit utente + symlink
`plasma-workspace.target.wants/`, preset, drop-in kwin 10 (LP) e 15
(EnvironmentFile). Hash in `injected-files.sha256`, verificati nel guest.
Rimossi env combo A/B tester (`99-ab.conf`) e `welcome-done` per test
pulito: leva solo dal meccanismo di sistema ISO9.
QEMU UEFI TCG smp2 **2304 MiB** virtio (host avail ~0,9 GiB, QEMU live
altro agente in parallelo, contesa dichiarata), serial root harness.

## Boot1 login tester: PASS ≥6 min
Greeter IT `shot-greeter1c.png`. Journal: renderer software (virtio-pci
senza virgl) leva `glfinish,triple` applicata; environ kwin conferma
`KWIN_DRM_FORCE_GL_FINISH_PRESENT=1`, `KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1`,
`LP_NUM_THREADS=1`. Stesso pid: kwin 747 fino a **661 s**, plasmashell
843 fino a **593 s**, kded6 753 660 s; coredump SIGSEGV fermi a 4
(baseline pre-login), 0 failed units. Welcome IT visibile una volta
`shot-login1-8min.png` ("Sistema installato", RAM 2.2 GiB),
`welcome-done` ricreato. Desktop/pannello non catturato: present nero
intermittente TCG sotto contesa (processi vivi, welcome renderizzata).
RAM desktop: used 885 MiB/2205, available 1319 MiB; **zram presente
installato** `/dev/zram0` zstd 1,1G swap attiva (live assente Run08).
Autotest installed (`autotest-summary.txt`): **48 PASS / 1 FAIL /
6 WARN / 3 SKIP**; FAIL solo INST-17 Orca noto preesistente (49/1/5/3
run precedente), WARN include INST-04 snapshot assente pre-test.
Snapshot: `snapper create run09-test` #1 OK, grub-btrfsd active
(`snapshot-check.txt`); voce GRUB snapshot non riverificata a video.

## Boot2 (dopo reboot host, QEMU reinstallato da cache apt): PASS ≥3 min
Greeter IT `shot-boot2-greeter2.png`, leva riapplicata da journal,
welcome assente (processo 0: una volta OK). Stesso pid kwin 705
**353 s**, plasmashell 803 **273 s**, kded6 711 351 s, cores fermi 4,
0 failed, RAM used 872 MiB, zram attiva. Shot desktop nero (present
TCG), stabilità processi PASS.

Verdetto installato ISO9: **PASS** stabilità sessione 2/2 boot con leva
di sistema; desktop visibile dimostrato solo via welcome, pannello non
catturato in questa run contesa.
