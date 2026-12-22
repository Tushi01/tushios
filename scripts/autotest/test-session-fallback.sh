#!/usr/bin/env bash
# test-session-fallback.sh - specifica eseguibile del fallback
# anti-schermo-nero (bug ASUS X541U: Plymouth ok, poi nero, no TTY).
#
# Workstream F (audit docs/BOOT-CHAIN-AUDIT.md). Nessuna VM, nessun GL,
# nessuna modifica al repo: sysfs/proc/systemd sono mock in tmp.
# Tre sezioni:
#   A. Catena boot statica: voci bootloader GRUB/syslinux coerenti e
#      con i parametri di fallback attesi, SDDM autologin Plasma
#      Wayland, Plymouth con timeout, hook mkinitcpio in ordine,
#      firstboot non bloccante davanti a SDDM.
#   B. Wiring del watchdog (workstream B): script + unit + symlink
#      wants + permesso eseguibile in profiledef (o ExecStart via
#      /bin/bash) + env di fallback davvero consumata da
#      tushios-kwin-renderer. Se il watchdog non esiste ancora,
#      questa sezione e' la specifica che deve soddisfare e FALLISCE.
#   C. Simulazione sessione morta: mock di sysfs DRM (i915+nouveau
#      Optimus, AMD singolo), pgrep e systemctl con stato pilotato;
#      verifica escalation livello 1 (solo-Intel) -> 2 (renderer
#      software) -> 3 (greeter senza autologin), tetto anti-loop,
#      crash-loop kwin, greeter idle installato, tushios.nofallback,
#      fingerprint GPU del livello persistito.
#   ISO13 G1: voce Console di soccorso live (GRUB+syslinux, tema a
#   6 voci), voci fallback installato via 41_tushios_fallback
#   (simulazione con mock grub-mkconfig_lib, LUKS/Btrfs inclusi),
#   Plymouth DeviceTimeout installato, watchdog che distingue
#   greeter (uid sddm) da sessione, flip greeter Wayland<->X11 una
#   volta per boot, fallback TTY con stop sddm + chvt.
#
# Uso: scripts/autotest/test-session-fallback.sh
# Uscita: 0 = nessun FAIL (WARN ammessi), 1 = FAIL presenti.
# WARN noto: kwin+plasmashell vivi ma frame mai presentato (stall
# present/PSR) e' indistinguibile da "sano" per un watchdog a
# processi: il test lo documenta, non lo nasconde.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
WD=$REPO/iso/airootfs/usr/local/bin/tushios-session-watchdog
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0; WARN=0

ok()   { PASS=$((PASS+1)); printf 'ok   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf 'FAIL %s\n' "$1"; }
warn() { WARN=$((WARN+1)); printf 'WARN %s\n' "$1"; }
check() { # $1=descrizione $2..=comando
  local desc=$1; shift
  if "$@" >/dev/null 2>&1; then ok "$desc"; else bad "$desc"; fi
}
has()  { grep -q -- "$2" "$1"; }          # file pattern
hasx() { grep -qx -- "$2" "$1"; }         # file riga intera

# =====================================================================
echo "== A. catena boot statica =="
GRUB=$REPO/iso/grub/grub.cfg
SYS=$REPO/iso/syslinux/archiso_sys.cfg

for f in "$GRUB" "$SYS"; do
  n=$(basename "$f")
  check "$n: voce principale quiet splash" \
    grep -q 'quiet splash' "$f"
  check "$n: Senza NVIDIA blacklist nouveau completa" \
    grep -q 'nouveau.modeset=0 modprobe.blacklist=nouveau rd.driver.blacklist=nouveau' "$f"
  check "$n: Grafica sicura nomodeset + plymouth.enable=0" \
    grep -q 'nomodeset plymouth.enable=0' "$f"
  check "$n: Avvio dettagliato loglevel=7 show_status plymouth off" \
    grep -q 'loglevel=7 systemd.show_status=true.*plymouth.enable=0' "$f"
  check "$n: Console di soccorso multi-user senza Plymouth/grafica" \
    grep -q 'plymouth.enable=0 systemd.unit=multi-user.target' "$f"
done
check "grub: console senza quiet/splash/nomodeset (KMS per restart sddm)" \
  bash -c "! sed -n '/^menuentry \"Console di soccorso/,/^}/p' '$GRUB' | grep -qE 'quiet|splash|nomodeset'"
check "syslinux: console senza quiet/splash/nomodeset" \
  bash -c "! sed -n '/LABEL tushios-console/,/^$/p' '$SYS' | grep -qE 'quiet|splash|nomodeset'"
# La voce dettagliata non deve ereditare quiet/splash (sarebbe muta).
check "grub: voce dettagliata senza quiet/splash" \
  bash -c "! sed -n '/^menuentry \"Avvio dettagliato/,/^}/p' '$GRUB' | grep -qE 'quiet|splash'"
check "syslinux: voce dettagliata senza quiet/splash" \
  bash -c "! sed -n '/LABEL tushios-verbose/,/^$/p' '$SYS' | grep -qE 'quiet|splash'"
# Fallback in primo piano: 5 voci live prima del submenu, console
# inclusa; tema alto abbastanza da mostrarle tutte (6 con submenu).
check "grub: 5 voci live top-level prima di Opzioni avanzate" \
  bash -c "[ \$(grep -n 'submenu \"Opzioni avanzate\"' '$GRUB' | cut -d: -f1) -gt \$(grep -n 'Console di soccorso' '$GRUB' | head -1 | cut -d: -f1) ]"
check "tema GRUB: box a misura di 6 voci (height=308, scrollbar off)" \
  bash -c "grep -qx '    height = 308' '$REPO/iso/grub/themes/tushios/theme.txt' && grep -qx '    scrollbar = false' '$REPO/iso/grub/themes/tushios/theme.txt'"

SDDM_LIVE=$REPO/iso/airootfs/etc/sddm.conf.d/10-tushios-live.conf
check "sddm live: autologin tushios"  has "$SDDM_LIVE" '^User=tushios$'
check "sddm live: sessione plasma (Wayland)" has "$SDDM_LIVE" '^Session=plasma$'
check "sddm live: Relogin=false (niente loop autologin)" has "$SDDM_LIVE" '^Relogin=false$'
check "greeter: rendering software QtQuick" \
  grep -rq 'GreeterEnvironment=QT_QUICK_BACKEND=software' "$REPO/iso/airootfs/etc/sddm.conf.d/"

PLY=$REPO/iso/airootfs/etc/plymouth/plymouthd.conf
check "plymouth: tema tushios"      has "$PLY" '^Theme=tushios$'
check "plymouth: ShowDelay=0"       has "$PLY" '^ShowDelay=0$'
check "plymouth: DeviceTimeout presente (niente attesa infinita GPU)" \
  grep -qE '^DeviceTimeout=[0-9]+' "$PLY"
# plymouth-quit senza timeout puo' tenere SDDM fermo sul nero:
# finche' manca il drop-in e' un WARN tracciato, non un PASS.
if ls "$REPO"/iso/airootfs/etc/systemd/system/plymouth-quit*.service.d/*.conf >/dev/null 2>&1; then
  ok "plymouth-quit: drop-in TimeoutStartSec presente"
else
  warn "plymouth-quit{,-wait}: nessun TimeoutStartSec (SDDM After=plymouth-quit puo' aspettare sul nero)"
fi

MK=$REPO/iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf
check "mkinitcpio live: hook plymouth dopo udev, prima di kms" \
  grep -qE '^HOOKS=\(base udev plymouth microcode modconf kms ' "$MK"

FB=$REPO/iso/airootfs/etc/systemd/system/tushios-firstboot.service
check "firstboot: Before sddm ma con cap TimeoutStartSec<=45" \
  bash -c "grep -q '^Before=.*sddm' '$FB' && [ \$(sed -n 's/^TimeoutStartSec=//p' '$FB') -le 45 ]"

# TTY di soccorso sempre presente (non solo autovt di logind): se la
# sessione grafica muore, Ctrl+Alt+F3 deve dare un login testuale.
check "getty tty3 abilitata (TTY soccorso)" \
  test -L "$REPO/iso/airootfs/etc/systemd/system/multi-user.target.wants/getty@tty3.service"

check "welcome: autostart ritardato dopo il pannello" \
  grep -q 'X-KDE-autostart-after=panel' \
    "$REPO/iso/airootfs/etc/skel/.config/autostart/tushios-welcome.desktop"

# Installato (ISO13 G1): voci fallback via grub.d, Plymouth con
# timeout anche da installato, recovery allineata (loglevel=7).
FALLBACK41=$REPO/iso/airootfs/etc/grub.d/41_tushios_fallback
check "installato: 41_tushios_fallback presente in airootfs" test -f "$FALLBACK41"
check "installato: 41_tushios_fallback eseguibile in ISO (profiledef 755)" \
  grep -q '41_tushios_fallback.*755' "$REPO/iso/profiledef.sh"
POSTINSTALL=$REPO/packages/tushios-calamares-config/files/etc/calamares/scripts/postinstall.sh
check "postinstall: plymouthd.conf installato con ShowDelay=0+DeviceTimeout=8" \
  grep -qF 'Theme=tushios\nShowDelay=0\nDeviceTimeout=8' "$POSTINSTALL"
check "postinstall: chmod 0755 su 41_tushios_fallback prima di grubcfg" \
  grep -q 'chmod 0755 /etc/grub.d/41_tushios_fallback' "$POSTINSTALL"
check "grubcfg: recovery con loglevel=7 (drift chiuso)" \
  grep -qF 'GRUB_CMDLINE_LINUX_RECOVERY: "single plymouth.enable=0 systemd.show_status=true loglevel=7"' \
    "$REPO/packages/tushios-calamares-config/files/etc/calamares/modules/grubcfg.conf"
check "default/grub: recovery con loglevel=7" \
  grep -qxF 'GRUB_CMDLINE_LINUX_RECOVERY="single plymouth.enable=0 systemd.show_status=true loglevel=7"' \
    "$REPO/iso/airootfs/etc/default/grub"
# Simulazione 41_tushios_fallback: mock grub-mkconfig_lib + /boot,
# cmdline LUKS in GRUB_CMDLINE_LINUX_DEFAULT, root Btrfs subvol @.
G41=$TMP/g41; mkdir -p "$G41/boot"
touch "$G41/boot/vmlinuz-linux-lts" "$G41/boot/initramfs-linux-lts.img"
cat >"$G41/lib" <<'EOF'
# Come la lib vera: legge $grub_probe senza default (con set -u nel
# chiamante il source uccide la shell: regressione install-15-03).
test "x$grub_probe" = x && grub_probe=/usr/bin/grub-probe
prepare_grub_to_access_device() { printf 'insmod part_gpt\nsearch --no-floppy --fs-uuid --set=root AAAA\n'; }
grub_add_tab() { sed 's/^/\t/'; }
make_system_path_relative_to_its_root() { if [ "$1" = / ]; then echo /@; else echo /boot; fi; }
grub_quote() { cat; }
grub_get_device_id() { echo testid; }
EOF
env TUSHIOS_GRUB_LIB="$G41/lib" TUSHIOS_BOOT_DIR="$G41/boot" \
  GRUB_DEVICE=/dev/mapper/luks GRUB_DEVICE_BOOT=/dev/mapper/luks \
  GRUB_DEVICE_UUID=1111-2222 GRUB_FS=btrfs GRUB_GFXPAYLOAD_LINUX=keep \
  GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 cryptdevice=UUID=cccc:luks root=/dev/mapper/luks resume=UUID=dddd" \
  sh "$FALLBACK41" >"$G41/out.cfg" 2>"$G41/err.log"
check "41 fallback: submenu soccorso con 4 voci" \
  bash -c "grep -q \"submenu 'TushiOS: avvio di soccorso'\" '$G41/out.cfg' && [ \$(grep -c '^menuentry' '$G41/out.cfg') = 4 ]"
check "41 fallback: Senza NVIDIA blacklist+splash, cryptdevice preservata" \
  bash -c "grep -A4 'Senza NVIDIA' '$G41/out.cfg' | grep -q 'cryptdevice=UUID=cccc:luks.*splash nouveau.modeset=0 modprobe.blacklist=nouveau rd.driver.blacklist=nouveau'"
check "41 fallback: Grafica sicura nomodeset+greeter x11 senza splash" \
  bash -c "grep -A4 'Grafica sicura' '$G41/out.cfg' | grep linux | grep -q 'nomodeset plymouth.enable=0 tushios.greeter=x11' && ! grep -A4 'Grafica sicura' '$G41/out.cfg' | grep linux | grep -qw splash"
check "41 fallback: Dettagliato loglevel=7 senza quiet" \
  bash -c "grep -A4 'Avvio dettagliato' '$G41/out.cfg' | grep linux | grep -q 'loglevel=7 systemd.show_status=true plymouth.enable=0' && ! grep -A4 'Avvio dettagliato' '$G41/out.cfg' | grep linux | grep -qw quiet"
check "41 fallback: Console multi-user, root UUID+subvol Btrfs" \
  bash -c "grep -A4 'Console di soccorso' '$G41/out.cfg' | grep linux | grep -q 'root=UUID=1111-2222 rw .*rootflags=subvol=@ .*systemd.unit=multi-user.target'"
check "41 fallback: kernel/initrd linux-lts in /boot" \
  bash -c "grep -qP '^\\tlinux\\t/boot/vmlinuz-linux-lts' '$G41/out.cfg' && grep -qP '^\\tinitrd\\t/boot/initramfs-linux-lts.img' '$G41/out.cfg'"
mkdir -p "$G41/empty"
check "41 fallback: senza kernel exit 0 e nessuna voce (mkconfig non si rompe)" \
  bash -c "TUSHIOS_GRUB_LIB='$G41/lib' TUSHIOS_BOOT_DIR='$G41/empty' sh '$FALLBACK41' >'$G41/empty.cfg' 2>/dev/null && [ ! -s '$G41/empty.cfg' ]"
# Wrapper greeter: env fallback watchdog consumata con allowlist.
GREETER_WRAP=$REPO/iso/airootfs/etc/sddm/tushios-greeter-compositor
mkdir -p "$TMP/gwrap/drm/card0" "$TMP/gwrap/drm/card0-eDP-1"
printf 'connected\n' >"$TMP/gwrap/drm/card0-eDP-1/status"
printf 'KWIN_DRM_DEVICES=/dev/dri/by-path/pci-0000:00:02.0-card\nLIBGL_ALWAYS_SOFTWARE=1\nGALLIUM_DRIVER=llvmpipe\n' >"$TMP/gwrap/env"
check "greeter wrapper: env fallback L1/L2 applicata al kwin greeter" \
  bash -c "TUSHIOs_GREETER_SYSFS_DRM='$TMP/gwrap/drm' TUSHIOs_GREETER_FALLBACK_ENV='$TMP/gwrap/env' TUSHIOs_GREETER_DRYRUN=1 sh '$GREETER_WRAP' | grep -q 'KWIN_DRM_DEVICES=/dev/dri/by-path/pci-0000:00:02.0-card LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe'"

# =====================================================================
echo "== B. wiring watchdog sessione (workstream B) =="
UNIT=$REPO/iso/airootfs/etc/systemd/system/tushios-session-watchdog.service
WANTS=$REPO/iso/airootfs/etc/systemd/system/graphical.target.wants/tushios-session-watchdog.service
if [ ! -f "$WD" ]; then
  bad "watchdog assente: specifica in docs/BOOT-CHAIN-AUDIT.md (livelli 1-3, tetto anti-loop, tushios.nofallback)"
else
  ok "watchdog presente: iso/airootfs/usr/local/bin/tushios-session-watchdog"
  check "unit systemd presente" test -f "$UNIT"
  # Il preset da solo NON crea symlink in build ISO (pattern gia'
  # documentato nel repo): serve il wants esplicito.
  check "symlink graphical.target.wants (abilitazione reale in ISO)" test -L "$WANTS"
  check "unit: reset prima di SDDM (stato per-boot pulito)" \
    bash -c "grep -q '^Before=sddm' '$UNIT' && grep -q 'ExecStartPre=.*watchdog reset' '$UNIT'"
  # mkarchiso copia airootfs a 644: senza riga file_permissions in
  # profiledef un ExecStart diretto fallisce Permission denied in ISO
  # (bootlog aggira con /bin/bash, firstboot/kwin-renderer hanno 755).
  if grep -q 'tushios-session-watchdog' "$REPO/iso/profiledef.sh" \
     || grep -qE '^ExecStart=/bin/bash .*watchdog' "$UNIT"; then
    ok "watchdog eseguibile in ISO (profiledef 755 o ExecStart via bash)"
  else
    bad "watchdog NON eseguibile in ISO: manca file_permissions 755 in iso/profiledef.sh e ExecStart e' diretto"
  fi
  # L'env scritta dal watchdog deve avere un consumatore prima di kwin.
  if grep -q 'session-fallback' "$REPO/iso/airootfs/usr/local/bin/tushios-kwin-renderer" \
     || grep -rq 'session-fallback' "$REPO/iso/airootfs/etc/systemd/user/" 2>/dev/null; then
    ok "env session-fallback consumata (kwin-renderer o drop-in utente)"
  else
    bad "env session-fallback scritta ma mai letta: livelli 1-2 senza effetto su kwin"
  fi
  if timeout 150 bash "$WD" selftest >"$TMP/selftest.log" 2>&1; then
    ok "watchdog selftest interno: $(tail -1 "$TMP/selftest.log")"
  else
    bad "watchdog selftest interno FALLITO (vedi output)"; sed 's/^/     /' "$TMP/selftest.log"
  fi
fi

# =====================================================================
echo "== C. simulazione sessione morta =="
if [ ! -f "$WD" ]; then
  bad "simulazione impossibile: watchdog assente (sezione B)"
echo "test-session-fallback: $PASS PASS, $FAIL FAIL, $WARN WARN"
  [ "$FAIL" -eq 0 ]; exit
fi

# Mock condivisi. Stato sessione in $CASE/state:
#   healthy   kwin(pid 111, fd su card0 connessa)+plasmashell
#   nouveau   kwin(pid 222, fd solo card1 senza display)+plasmashell
#   kwin-only kwin vivo, plasmashell mai (stall shell)
#   crash     kwin sessione con pid nuovo a ogni poll, niente shell
#   greeter-only kwin del greeter (uid sddm), nessuna sessione
#   greeter-crash kwin greeter con pid nuovo a ogni poll
#   dead      nessun processo (greeter mai visto)
# systemctl stub: logga i restart; dopo HEAL_AFTER restart lo stato
# diventa healthy (il livello applicato ha funzionato).
setup_case() { # $1=nome $2=layout gpu: optimus|amd
  CASE=$TMP/$1; mkdir -p "$CASE/drm" "$CASE/sddm" "$CASE/proc/111/fd" \
    "$CASE/proc/222/fd" "$CASE/proc/333" "$CASE/proc/444/fd" "$CASE/proc/555"
  if [ "$2" = amd ]; then
    mkdir -p "$CASE/drm/card0/device" "$CASE/drm/card0-eDP-1"
    ln -s ../../bus/pci/drivers/amdgpu "$CASE/drm/card0/device/driver"
    printf '0x1002\n' >"$CASE/drm/card0/device/vendor"
    printf 'connected\n' >"$CASE/drm/card0-eDP-1/status"
  else # optimus: card0 i915+eDP, card1 nouveau senza uscite (X541U)
    mkdir -p "$CASE/drm/card0/device" "$CASE/drm/card1/device" \
             "$CASE/drm/card0-eDP-1" "$CASE/drm/card1-DP-1"
    ln -s ../../bus/pci/drivers/i915    "$CASE/drm/card0/device/driver"
    ln -s ../../bus/pci/drivers/nouveau "$CASE/drm/card1/device/driver"
    printf '0x8086\n' >"$CASE/drm/card0/device/vendor"
    printf '0x10de\n' >"$CASE/drm/card1/device/vendor"
    printf 'connected\n'    >"$CASE/drm/card0-eDP-1/status"
    printf 'disconnected\n' >"$CASE/drm/card1-DP-1/status"
  fi
  ln -s /dev/dri/card0 "$CASE/proc/111/fd/5"
  ln -s /dev/dri/card1 "$CASE/proc/222/fd/5"
  ln -s /dev/dri/card0 "$CASE/proc/444/fd/5"
  # uid: sessione 1000, greeter 999 (TUSHIOs_WD_GREETER_UID in wd)
  for pid in 111 222 333; do printf 'Uid:\t1000\t1000\t1000\t1000\n' >"$CASE/proc/$pid/status"; done
  for pid in 444 555; do printf 'Uid:\t999\t999\t999\t999\n' >"$CASE/proc/$pid/status"; done
  : >"$CASE/tty2"; : >"$CASE/tty3"
  printf '[Autologin]\nUser=tushios\nSession=plasma\n' >"$CASE/sddm/10-live.conf"
  printf 'quiet splash\n' >"$CASE/cmdline"
  printf 'dead\n' >"$CASE/state"; printf '0\n' >"$CASE/restarts"
  : >"$CASE/systemctl.log"
  cat >"$CASE/pgrep" <<EOF
#!/bin/sh
s=\$(cat "$CASE/state"); name=\${2:-\$1}
case "\$name:\$s" in
  kwin_wayland:healthy|kwin_wayland:kwin-only) echo 111 ;;
  plasmashell:healthy) echo 333 ;;
  kwin_wayland:nouveau) echo 222 ;;
  plasmashell:nouveau) echo 333 ;;
  kwin_wayland:crash)
    n=\$(cat "$CASE/crashn" 2>/dev/null || echo 100); n=\$((n+1))
    echo "\$n" >"$CASE/crashn"; mkdir -p "$CASE/proc/\$n"
    printf 'Uid:\t1000\t1000\t1000\t1000\n' >"$CASE/proc/\$n/status"; echo "\$n" ;;
  kwin_wayland:greeter-only) echo 444 ;;
  kwin_wayland:greeter-crash)
    n=\$(cat "$CASE/gcrashn" 2>/dev/null || echo 600); n=\$((n+1))
    echo "\$n" >"$CASE/gcrashn"; mkdir -p "$CASE/proc/\$n"
    printf 'Uid:\t999\t999\t999\t999\n' >"$CASE/proc/\$n/status"; echo "\$n" ;;
  Xorg:x-greeter) echo 555 ;;
esac
EOF
  cat >"$CASE/systemctl" <<EOF
#!/bin/sh
echo "\$@" >>"$CASE/systemctl.log"
# Solo i restart contano per HEAL_AFTER/restarts(): stop sddm e
# start getty del fallback TTY non sono escalation.
case "\$*" in
  'restart sddm.service')
    n=\$((\$(cat "$CASE/restarts") + 1)); echo "\$n" >"$CASE/restarts"
    if [ -n "\${HEAL_AFTER:-}" ] && [ "\$n" -ge "\$HEAL_AFTER" ]; then
      printf '%s\n' "\${HEAL_STATE:-healthy}" >"$CASE/state"
    fi ;;
esac
exit 0
EOF
  cat >"$CASE/chvt" <<EOF
#!/bin/sh
echo "chvt \$@" >>"$CASE/systemctl.log"
exit 0
EOF
  chmod +x "$CASE/pgrep" "$CASE/systemctl" "$CASE/chvt"
  HEAL_AFTER=""; HEAL_STATE=healthy
}
wd() { # $1=modo; tempi compressi: poll 1s, fast-fail 2s, hard 4s
  env HEAL_AFTER="$HEAL_AFTER" HEAL_STATE="${HEAL_STATE:-healthy}" \
    TUSHIOs_WD_CMDLINE="$CASE/cmdline" TUSHIOs_WD_SYSFS_DRM="$CASE/drm" \
    TUSHIOs_WD_PROC="$CASE/proc" TUSHIOs_WD_RUN_ENV="$CASE/run.env" \
    TUSHIOs_WD_VAR_ENV="$CASE/var.env" TUSHIOs_WD_SDDM_CONF_DIR="$CASE/sddm" \
    TUSHIOs_WD_SYSTEMCTL="$CASE/systemctl" TUSHIOs_WD_PGREP="$CASE/pgrep" \
    TUSHIOs_WD_CHVT="$CASE/chvt" TUSHIOs_WD_GREETER_UID=999 \
    TUSHIOs_WD_TTY_DEVS="$CASE/tty2 $CASE/tty3" \
    TUSHIOs_WD_TTY_MARKER="$CASE/tty-shown" \
    TUSHIOs_WD_GREETER_FLIP_MARKER="$CASE/flip-done" \
    TUSHIOs_WD_POLL=1 TUSHIOs_WD_FAST_FAIL="${FAST_FAIL:-2}" \
    TUSHIOs_WD_HARD_DEADLINE="${HARD:-4}" TUSHIOs_WD_GREETER_WAIT=3 TUSHIOs_WD_L3_WAIT=2 \
    TUSHIOs_WD_STABLE_POLLS=2 TUSHIOs_WD_GREETER_DEAD_AFTER=2 \
    timeout 90 bash "$WD" "$1" >"$CASE/out.log" 2>&1
}
restarts() { cat "$CASE/restarts"; }

# C1 sana subito: nessun intervento, nessun livello persistito.
setup_case c1 optimus; printf 'healthy\n' >"$CASE/state"; wd run
check "C1 sessione sana: 0 restart, nessun env persistito" \
  bash -c "[ $(restarts) = 0 ] && [ ! -e '$CASE/var.env' ]"

# C2 kwin sulla GPU senza display (nero Optimus): livello 1 solo-Intel.
setup_case c2 optimus; printf 'nouveau\n' >"$CASE/state"; HEAL_AFTER=1; wd run
check "C2 kwin su nouveau: 1 restart, KWIN_DRM_DEVICES solo Intel" \
  bash -c "[ $(restarts) = 1 ] && grep -qx 'KWIN_DRM_DEVICES=/dev/dri/card0' '$CASE/run.env'"
check "C2 livello 1 persistito per il boot successivo" \
  hasx "$CASE/var.env" 'TUSHIOs_FALLBACK_LEVEL=1'

# C3 greeter vivo, sessione mai partita: FAST_FAIL vero (HARD=60:
# se il kwin del greeter contasse come sessione, ogni livello
# aspetterebbe l'hard deadline e il timeout 40 ucciderebbe il test).
# 1->2->3, niente flip, poi stop sddm + chvt 3 + messaggio, STOP.
setup_case c3 optimus; printf 'greeter-only\n' >"$CASE/state"; HARD=60 wd run
check "C3 greeter vivo/sessione morta: esattamente 3 restart (tetto anti-loop)" \
  bash -c "[ $(restarts) = 3 ]"
check "C3 livello 3: greeter senza autologin + env software, niente flip" \
  bash -c "grep -qx 'User=' '$CASE/sddm/99-tushios-session-fallback.conf' && grep -qx 'LIBGL_ALWAYS_SOFTWARE=1' '$CASE/run.env' && [ ! -e '$CASE/sddm/95-tushios-greeter-fallback.conf' ]"
check "C3 fallback TTY: stop sddm prima di chvt 3, messaggio su tty3" \
  bash -c "[ \$(grep -n 'stop sddm' '$CASE/systemctl.log' | cut -d: -f1) -lt \$(grep -n 'chvt 3' '$CASE/systemctl.log' | cut -d: -f1) ] && grep -q 'Console di soccorso' '$CASE/tty3'"
wd reset
check "C3 reset boot successivo rimuove conf livello 3 ed env" \
  bash -c "[ ! -e '$CASE/sddm/99-tushios-session-fallback.conf' ] && [ ! -e '$CASE/run.env' ]"

# C4 crash-loop kwin: escalation rapida, senza aspettare hard deadline.
setup_case c4 optimus; printf 'crash\n' >"$CASE/state"; printf '100\n' >"$CASE/crashn"
HEAL_AFTER=1; FAST_FAIL=60 HARD=60 wd run
check "C4 crash-loop kwin (pid distinti): escalation a livello 1" \
  bash -c "[ $(restarts) = 1 ] && grep -qx 'TUSHIOs_FALLBACK_LEVEL=1' '$CASE/run.env'"

# C5 kwin vivo ma plasmashell mai: hard deadline, poi livello 1.
setup_case c5 optimus; printf 'kwin-only\n' >"$CASE/state"; HEAL_AFTER=1; wd run
check "C5 kwin senza shell: escalation dopo hard deadline" \
  bash -c "[ $(restarts) = 1 ]"

# C6 AMD singolo, niente Intel: livello 1 saltato, dritto al software.
setup_case c6 amd; printf 'greeter-only\n' >"$CASE/state"; HEAL_AFTER=1; wd run
check "C6 AMD senza Intel: livello 2 software al primo restart" \
  bash -c "[ $(restarts) = 1 ] && grep -qx 'TUSHIOs_FALLBACK_LEVEL=2' '$CASE/run.env' && grep -qx 'LIBGL_ALWAYS_SOFTWARE=1' '$CASE/run.env'"

# C7 livello persistito con fingerprint GPU diversa: ignorato.
setup_case c7 optimus; printf 'healthy\n' >"$CASE/state"
printf 'TUSHIOs_FALLBACK_LEVEL=3\nTUSHIOs_GPU_FINGERPRINT=amdgpu,0x1002,\n' >"$CASE/var.env"
wd run
check "C7 fingerprint diversa: livello persistito ignorato e rimosso" \
  bash -c "[ $(restarts) = 0 ] && [ ! -e '$CASE/var.env' ]"

# C8 tushios.nofallback: anche a sessione morta, mani ferme.
setup_case c8 optimus; printf 'quiet tushios.nofallback\n' >"$CASE/cmdline"; wd run
check "C8 tushios.nofallback: 0 restart a sessione morta" \
  bash -c "[ $(restarts) = 0 ]"

# C9 installato, greeter idle senza autologin: non riavviare SDDM
# sotto l'utente che sta ancora scrivendo la password.
setup_case c9 optimus; printf '[Autologin]\nUser=\n' >"$CASE/sddm/10-live.conf"
printf 'greeter-only\n' >"$CASE/state"; wd run
check "C9 greeter idle (installato): 0 restart" \
  bash -c "[ $(restarts) = 0 ]"

# C10 limite noto: processi vivi sulla scheda connessa ma nessun frame
# (present stall, PSR, backlight): il watchdog dichiara sano. Se un
# giorno rilevera' anche questo, il WARN diventa ok da aggiornare.
setup_case c10 optimus; printf 'healthy\n' >"$CASE/state"; wd run
if [ "$(restarts)" = 0 ]; then
  warn "C10 kwin+shell vivi ma schermo nero (present/PSR): non rilevabile da watchdog a processi, serve evidenza utente/bootlog"
else
  ok "C10 anche il nero a processi vivi viene rilevato"
fi

# C11 greeter mai visto (display server morto in autologin): flip
# Wayland->X11 una volta, sana dopo il flip, nessun livello consumato.
setup_case c11 optimus; HEAL_AFTER=1; wd run
check "C11 greeter morto: flip a X11, 1 restart, niente livello persistito" \
  bash -c "[ $(restarts) = 1 ] && grep -qx 'DisplayServer=x11-server' '$CASE/sddm/95-tushios-greeter-fallback.conf' && [ ! -e '$CASE/var.env' ]"

# C12 greeter in crash-loop: flip senza aspettare FAST_FAIL.
setup_case c12 optimus; printf 'greeter-crash\n' >"$CASE/state"; printf '600\n' >"$CASE/gcrashn"
HEAL_AFTER=1; FAST_FAIL=60 HARD=60 wd run
check "C12 greeter crash-loop: flip a X11" \
  bash -c "[ $(restarts) = 1 ] && grep -qx 'DisplayServer=x11-server' '$CASE/sddm/95-tushios-greeter-fallback.conf'"

# C13 installato senza autologin, greeter morto: non e' idle, flip;
# dopo il flip greeter vivo idle -> esce, nessun altro restart/TTY.
setup_case c13 optimus; printf '[Autologin]\nUser=\n' >"$CASE/sddm/10-live.conf"
HEAL_AFTER=1; HEAL_STATE=greeter-only; wd run
check "C13 installato greeter morto: flip poi idle, niente TTY" \
  bash -c "[ $(restarts) = 1 ] && [ ! -e '$CASE/tty-shown' ]"

# C14 tutto morto per sempre: flip (1) + livelli 1-3 (3) = 4 restart
# tetto, poi console di soccorso commutata. Mai loop infinito.
setup_case c14 optimus; wd run
check "C14 tutto morto: flip+L1-3 = 4 restart, poi stop sddm+chvt 3" \
  bash -c "[ $(restarts) = 4 ] && grep -q 'stop sddm' '$CASE/systemctl.log' && grep -q 'chvt 3' '$CASE/systemctl.log' && grep -q 'la sessione grafica non' '$CASE/tty2'"

echo "test-session-fallback: $PASS PASS, $FAIL FAIL, $WARN WARN"
[ "$FAIL" -eq 0 ]
