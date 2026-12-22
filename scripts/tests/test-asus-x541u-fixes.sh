#!/usr/bin/env bash
# Regressione diagnostica ASUS X541U 2026-12-21 (ISO13 live via SSH):
# 1) pacman-init.service presente+abilitato (keyring live assente),
# 2) reflector/flathub fuori critical chain (After graphical),
# 3) pci=noaer voci principali live+installato, assente in
#    dettagliato/soccorso (diagnosi AER deve restare possibile).
set -u
cd "$(dirname "$0")/../.." || exit 2
pass=0; fail=0
ok() { if eval "$2"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $1"; fi; }
U=iso/airootfs/etc/systemd/system
ok "pacman-init unit"        "[ -f $U/pacman-init.service ]"
ok "pacman-init abilitata"   "[ -L $U/multi-user.target.wants/pacman-init.service ]"
ok "pacman-key --init"       "grep -q 'pacman-key --init' $U/pacman-init.service"
ok "populate archlinux"      "grep -q 'pacman-key --populate archlinux' $U/pacman-init.service"
ok "condizione pubring"      "grep -q 'ConditionPathExists=!/etc/pacman.d/gnupg/pubring.gpg' $U/pacman-init.service"
ok "pacman-init non blocca"  "grep -q '^After=.*graphical.target' $U/pacman-init.service"
ok "reflector dopo desktop"  "grep -q '^After=.*graphical.target' $U/tushios-reflector-live.service"
ok "flathub dopo desktop"    "grep -q '^After=.*graphical.target' $U/tushios-flathub.service"
ok "noaer grub x3"           "[ \$(grep -c 'pci=noaer' iso/grub/grub.cfg) -ge 3 ]"
ok "noaer syslinux x3"       "[ \$(grep -c 'pci=noaer' iso/syslinux/archiso_sys.cfg) -eq 3 ]"
ok "noaer installato"        "grep -q 'GRUB_CMDLINE_LINUX_DEFAULT=.*pci=noaer' iso/airootfs/etc/default/grub"
ok "soccorso senza noaer"    "! grep 'systemd.unit=multi-user' iso/grub/grub.cfg | grep -q pci=noaer"
ok "dettagliato senza noaer" "! grep 'loglevel=7' iso/grub/grub.cfg | grep -q pci=noaer"
echo "test-asus-x541u-fixes: $pass PASS, $fail FAIL"
[ "$fail" -eq 0 ]
