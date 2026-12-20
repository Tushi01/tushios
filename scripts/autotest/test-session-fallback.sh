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
done
# La voce dettagliata non deve ereditare quiet/splash (sarebbe muta).
check "grub: voce dettagliata senza quiet/splash" \
  bash -c "! sed -n '/^menuentry \"Avvio dettagliato/,/^}/p' '$GRUB' | grep -qE 'quiet|splash'"
check "syslinux: voce dettagliata senza quiet/splash" \
  bash -c "! sed -n '/LABEL tushios-verbose/,/^$/p' '$SYS' | grep -qE 'quiet|splash'"
# Fallback in primo piano: 4 voci live prima del submenu.
check "grub: 4 voci live top-level prima di Opzioni avanzate" \
  bash -c "[ \$(grep -n 'submenu \"Opzioni avanzate\"' '$GRUB' | cut -d: -f1) -gt \$(grep -n 'Avvio dettagliato' '$GRUB' | head -1 | cut -d: -f1) ]"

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
  if timeout 60 bash "$WD" selftest >"$TMP/selftest.log" 2>&1; then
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
#   crash     kwin con pid nuovo a ogni poll, niente plasmashell
#   dead      nessun processo
# systemctl stub: logga i restart; dopo HEAL_AFTER restart lo stato
# diventa healthy (il livello applicato ha funzionato).
setup_case() { # $1=nome $2=layout gpu: optimus|amd
  CASE=$TMP/$1; mkdir -p "$CASE/drm" "$CASE/sddm" "$CASE/proc/111/fd" "$CASE/proc/222/fd"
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
    echo "\$n" >"$CASE/crashn"; echo "\$n" ;;
esac
EOF
  cat >"$CASE/systemctl" <<EOF
#!/bin/sh
echo "\$@" >>"$CASE/systemctl.log"
n=\$((\$(cat "$CASE/restarts") + 1)); echo "\$n" >"$CASE/restarts"
if [ -n "\${HEAL_AFTER:-}" ] && [ "\$n" -ge "\$HEAL_AFTER" ]; then
  printf 'healthy\n' >"$CASE/state"
fi
exit 0
EOF
  chmod +x "$CASE/pgrep" "$CASE/systemctl"
  HEAL_AFTER=""
}
wd() { # $1=modo; tempi compressi: poll 1s, fast-fail 2s, hard 4s
  env HEAL_AFTER="$HEAL_AFTER" \
    TUSHIOs_WD_CMDLINE="$CASE/cmdline" TUSHIOs_WD_SYSFS_DRM="$CASE/drm" \
    TUSHIOs_WD_PROC="$CASE/proc" TUSHIOs_WD_RUN_ENV="$CASE/run.env" \
    TUSHIOs_WD_VAR_ENV="$CASE/var.env" TUSHIOs_WD_SDDM_CONF_DIR="$CASE/sddm" \
    TUSHIOs_WD_SYSTEMCTL="$CASE/systemctl" TUSHIOs_WD_PGREP="$CASE/pgrep" \
    TUSHIOs_WD_POLL=1 TUSHIOs_WD_FAST_FAIL="${FAST_FAIL:-2}" \
    TUSHIOs_WD_HARD_DEADLINE="${HARD:-4}" TUSHIOs_WD_GREETER_WAIT=3 \
    TUSHIOs_WD_STABLE_POLLS=2 \
    timeout 40 bash "$WD" "$1" >"$CASE/out.log" 2>&1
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

# C3 mai partita: 1->2->3, greeter senza autologin, poi STOP.
setup_case c3 optimus; wd run
check "C3 sessione mai partita: esattamente 3 restart (tetto anti-loop)" \
  bash -c "[ $(restarts) = 3 ]"
check "C3 livello 3: greeter senza autologin + env software" \
  bash -c "grep -qx 'User=' '$CASE/sddm/99-tushios-session-fallback.conf' && grep -qx 'LIBGL_ALWAYS_SOFTWARE=1' '$CASE/run.env'"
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
setup_case c6 amd; HEAL_AFTER=1; wd run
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
setup_case c9 optimus; printf '[Autologin]\nUser=\n' >"$CASE/sddm/10-live.conf"; wd run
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

echo "test-session-fallback: $PASS PASS, $FAIL FAIL, $WARN WARN"
[ "$FAIL" -eq 0 ]
