# ISO13 VM smoke (2026-12-20 sera)
QEMU 8.2.2 TCG (niente /dev/kvm), UEFI OVMF, q35, 2 vCPU, 3072 MiB,
virtio-vga, ISO tushios-2026.12.20-230205-0679632-x86_64.iso.
- ~45 s: Plymouth TushiOS a schermo (plymouth-45s.png) PASS.
- Dopo Plymouth: schermo nero persistente (black-after-plymouth.png),
  CPU guest attiva ~6 min CPU: stesso limite noto llvmpipe/TCG di
  ISO9/10/11. Greeter/desktop NON dichiarati in VM TCG.
- Regressione ASUS X541U: greeter Wayland presente statico PASS
  (validate-iso13.txt); hardware vero NOT TESTED.
