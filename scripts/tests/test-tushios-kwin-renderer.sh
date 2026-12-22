#!/usr/bin/env bash
# Test unitari tushios-kwin-renderer con sysfs finto: nessuna VM,
# nessun GL. Uso: scripts/tests/test-tushios-kwin-renderer.sh
# Copre classificazione (virtio/virgl, bochs, vmwgfx, simpledrm,
# amdgpu, i915, nvidia, ibrido, sconosciuto, nessun DRM), gate
# lever=none, leve singole/combinate, pulizia su GPU vera,
# idempotenza, daemon-reload solo se richiesto, override utente.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
SCRIPT=$REPO/iso/airootfs/usr/local/bin/tushios-kwin-renderer
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0

ok()   { PASS=$((PASS+1)); printf 'ok   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf 'FAIL %s\n' "$1"; }
check() { # $1=descrizione $2..=comando
  local desc=$1; shift
  if "$@" >/dev/null 2>&1; then ok "$desc"; else bad "$desc"; fi
}

# Ambiente isolato per caso: sysfs, HOME, runtime, config, stub systemctl
setup_case() {
  CASE=$TMP/$1; mkdir -p "$CASE/drm" "$CASE/home" "$CASE/run"
  printf 'TUSHIOs_KWIN_LEVER=%s\nTUSHIOs_KWIN_DAEMON_RELOAD=%s\n' \
    "${2:-none}" "${3:-0}" >"$CASE/config"
  printf '#!/bin/sh\necho "$@" >>"%s/systemctl.log"\n' "$CASE" >"$CASE/systemctl"
  chmod +x "$CASE/systemctl"; : >"$CASE/systemctl.log"
  DROPIN=$CASE/home/.config/systemd/user/plasma-kwin_wayland.service.d/20-tushios-software-renderer.conf
  ENVFILE=$CASE/run/tushios/kwin-software-renderer.env
}
# scheda finta: $1=card $2=driver $3=vendor [$4=feature virtio hex]
add_card() {
  local dev=$CASE/drm/$1/device
  mkdir -p "$dev"
  [ -n "$2" ] && ln -s "../../bus/pci/drivers/$2" "$dev/driver"
  [ -n "$3" ] && printf '%s\n' "$3" >"$dev/vendor"
  if [ -n "${4:-}" ]; then
    mkdir -p "$dev/virtio0"; printf '%s\n' "$4" >"$dev/virtio0/features"
  fi
  mkdir -p "$CASE/drm/$1-DP-1" # connettore: va ignorato
}
# connettore finto: $1=cardN-XXX $2=status
add_conn() {
  mkdir -p "$CASE/drm/$1"; printf '%s\n' "$2" >"$CASE/drm/$1/status"
}
run_apply() {
  env -i PATH=/usr/bin:/bin HOME="$CASE/home" XDG_RUNTIME_DIR="$CASE/run" \
    TUSHIOs_KWIN_SYSFS_DRM="$CASE/drm" TUSHIOs_KWIN_CONFIG="$CASE/config" \
    TUSHIOs_KWIN_USER_CONFIG="$CASE/home/.config/tushios/kwin-software-renderer.conf" \
    TUSHIOs_KWIN_SYSTEMCTL="$CASE/systemctl" \
    TUSHIOs_KWIN_KWINRC="$CASE/home/.config/kwinrc" \
    TUSHIOs_KWIN_BLUR_MARKER="$CASE/home/.config/tushios/blur-disabled-by-renderer" \
    TUSHIOs_KWIN_FALLBACK_RUN="$CASE/no-fallback.env" \
    TUSHIOs_KWIN_FALLBACK_VAR="$CASE/no-fallback-var.env" \
    bash "$SCRIPT" apply >"$CASE/out.log" 2>&1
}
detect() {
  env -i PATH=/usr/bin:/bin TUSHIOs_KWIN_SYSFS_DRM="$CASE/drm" bash "$SCRIPT" detect
}
has()    { grep -qF -- "$2" "$1"; }
absent() { [ ! -e "$1" ]; }

bash -n "$SCRIPT" && ok "bash -n script" || bad "bash -n script"

# 1. virtio senza virgl + softpipe: leva in envfile e drop-in
setup_case virtio softpipe; add_card card0 virtio-pci 0x1af4 00000002
run_apply
check "virtio: exit/log software" has "$CASE/out.log" "renderer software"
check "virtio: envfile GALLIUM_DRIVER=softpipe" has "$ENVFILE" "GALLIUM_DRIVER=softpipe"
check "virtio: drop-in Environment softpipe" has "$DROPIN" "Environment=GALLIUM_DRIVER=softpipe"
check "virtio: niente daemon-reload di default" test ! -s "$CASE/systemctl.log"
# idempotenza: secondo run, file invariati, nessun reload
cp "$ENVFILE" "$CASE/env.1"; cp "$DROPIN" "$CASE/dropin.1"; run_apply
check "idempotente: envfile identico" cmp -s "$ENVFILE" "$CASE/env.1"
check "idempotente: drop-in identico" cmp -s "$DROPIN" "$CASE/dropin.1"
check "idempotente: ancora niente daemon-reload" test ! -s "$CASE/systemctl.log"

# 2. virtio CON virgl: hardware, nessuna leva, pulizia stale
setup_case virgl softpipe; add_card card0 virtio-pci 0x1af4 00000003
mkdir -p "$(dirname "$DROPIN")" "$(dirname "$ENVFILE")"
echo stale >"$DROPIN"; echo stale >"$ENVFILE"; run_apply
check "virgl: class hardware" bash -c "grep -q 'class=hardware' <(env -i PATH=/usr/bin:/bin TUSHIOs_KWIN_SYSFS_DRM='$CASE/drm' bash '$SCRIPT' detect)"
check "virgl: drop-in stale rimosso" absent "$DROPIN"
check "virgl: envfile stale rimosso" absent "$ENVFILE"
# formato bitmap con virgola: chunk basso ultimo
setup_case virgl2 softpipe; add_card card0 virtio-pci 0x1af4 "00000000,00000001"
check "virgl bitmap virgola: hardware" bash -c "grep -q 'class=hardware' <(env -i PATH=/usr/bin:/bin TUSHIOs_KWIN_SYSFS_DRM='$CASE/drm' bash '$SCRIPT' detect)"

# 3. bochs / vmwgfx / simpledrm / qxl: software
for drv in bochs-drm vmwgfx simpledrm qxl; do
  setup_case "sw-$drv" glfinish; add_card card0 "$drv" ""
  run_apply
  check "$drv: glfinish applicata" has "$ENVFILE" "KWIN_DRM_FORCE_GL_FINISH_PRESENT=1"
done

# 4. GPU vere: nessuna leva anche con lever configurata
for drv in amdgpu i915 xe nouveau nvidia nvidia-drm; do
  setup_case "hw-$drv" softpipe; add_card card0 "$drv" ""
  run_apply
  check "$drv: nessuna envfile" absent "$ENVFILE"
  check "$drv: nessun drop-in" absent "$DROPIN"
done

# 5. ibrido virtio + amdgpu: hardware vince
setup_case hybrid softpipe
add_card card0 virtio-pci 0x1af4 00000000; add_card card1 amdgpu 0x1002
run_apply
check "ibrido: nessuna leva" absent "$ENVFILE"

# 6. nessun DRM / driver sconosciuto / GPU senza driver: nessuna leva
setup_case nodrm softpipe; run_apply
check "nessun DRM: nessuna leva" absent "$ENVFILE"
check "nessun DRM: class none" bash -c "grep -q 'class=none' <(env -i PATH=/usr/bin:/bin TUSHIOs_KWIN_SYSFS_DRM='$CASE/drm' bash '$SCRIPT' detect)"
setup_case unknown softpipe; add_card card0 driver-mai-visto ""; run_apply
check "driver sconosciuto: nessuna leva" absent "$ENVFILE"
setup_case nodriver-gpu softpipe; add_card card0 "" 0x10de; run_apply
check "GPU vendor senza driver: nessuna leva" absent "$ENVFILE"
setup_case nodriver-bochs softpipe; add_card card0 "" 0x1234; run_apply
check "vendor bochs senza driver: leva" has "$ENVFILE" "GALLIUM_DRIVER=softpipe"

# 7. gate chiuso: software ma lever=none -> niente, stale pulito
setup_case gate none; add_card card0 virtio-pci 0x1af4 00000000
mkdir -p "$(dirname "$DROPIN")"; echo stale >"$DROPIN"; run_apply
check "gate none: nessun drop-in" absent "$DROPIN"
check "gate none: nessuna envfile" absent "$ENVFILE"
check "gate none: log dichiara leva none" has "$CASE/out.log" "leva configurata='none'"

# 8. leve combinate + sconosciuta ignorata
setup_case combo "glfinish,triple,banana"; add_card card0 bochs-drm 0x1234
run_apply
check "combo: glfinish" has "$ENVFILE" "KWIN_DRM_FORCE_GL_FINISH_PRESENT=1"
check "combo: triple" has "$ENVFILE" "KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1"
check "combo: leva sconosciuta loggata" has "$CASE/out.log" "leva sconosciuta ignorata: banana"
setup_case combo2 "softpipe,draw-no-llvm"; add_card card0 bochs-drm 0x1234
run_apply
check "combo2: softpipe+draw-no-llvm" has "$ENVFILE" "DRAW_USE_LLVM=0"

# 9. override utente none vince su sistema softpipe
setup_case useroff softpipe; add_card card0 virtio-pci 0x1af4 00000000
mkdir -p "$CASE/home/.config/tushios"
printf 'TUSHIOs_KWIN_LEVER=none\n' >"$CASE/home/.config/tushios/kwin-software-renderer.conf"
run_apply
check "override utente none: nessuna leva" absent "$ENVFILE"

# 10. daemon-reload solo se richiesto E cambiato
setup_case reload softpipe 1; add_card card0 virtio-pci 0x1af4 00000000
run_apply
check "reload=1 primo run: chiamato" has "$CASE/systemctl.log" "--user daemon-reload"
run_apply
check "reload=1 secondo run idempotente: una sola chiamata" \
  test "$(grep -c daemon-reload "$CASE/systemctl.log")" = 1

# 11. ordine ibrido sessione: non-NVIDIA prima, NVIDIA mai prima
# con Intel presente (regressione ASUS X541U 2026-12-21).
# a) nouveau connected, Intel eDP unknown (conn=0): Intel prima.
setup_case asus none
add_card card0 nouveau 0x10de; add_conn card0-DP-1 connected
add_card card1 i915 0x8086;    add_conn card1-eDP-1 unknown
run_apply
check "ASUS sessione: Intel prima di nouveau" \
  has "$ENVFILE" "KWIN_DRM_DEVICES=/dev/dri/card1:/dev/dri/card0"
# b) entrambe connesse: Intel prima comunque.
setup_case bothconn none
add_card card0 nouveau 0x10de; add_conn card0-HDMI-A-1 connected
add_card card1 i915 0x8086;    add_conn card1-eDP-1 connected
run_apply
check "entrambe connesse: Intel prima" \
  has "$ENVFILE" "KWIN_DRM_DEVICES=/dev/dri/card1:/dev/dri/card0"
# c) AMD + NVIDIA: AMD prima.
setup_case amdnv none
add_card card0 nouveau 0x10de; add_conn card0-DP-1 connected
add_card card1 amdgpu 0x1002;  add_conn card1-DP-2 connected
run_apply
check "amdgpu prima di nouveau" \
  has "$ENVFILE" "KWIN_DRM_DEVICES=/dev/dri/card1:/dev/dri/card0"
# d) solo NVIDIA (Acer-like): nessun vincolo, niente regressione.
setup_case solonv none
add_card card0 nouveau 0x10de; add_conn card0-eDP-1 connected
run_apply
check "solo nouveau: nessuna envfile" absent "$ENVFILE"

# 12. gate blur revamp: zero blur su software, ripristino su GPU vera,
# mai scavalcare un false gia' scelto dall'utente.
setup_case blursw none; add_card card0 bochs-drm 0x1234
mkdir -p "$CASE/home/.config"
printf '[Plugins]\nblurEnabled=true\nfadeEnabled=true\n' >"$CASE/home/.config/kwinrc"
run_apply
check "blur software: spento in kwinrc" has "$CASE/home/.config/kwinrc" "blurEnabled=false"
check "blur software: altre chiavi preservate" has "$CASE/home/.config/kwinrc" "fadeEnabled=true"
check "blur software: marker presente" test -e "$CASE/home/.config/tushios/blur-disabled-by-renderer"
# stesso HOME, ora GPU vera: ripristina true e rimuove marker
rm -rf "$CASE/drm"; mkdir -p "$CASE/drm"; add_card card0 amdgpu 0x1002
run_apply
check "blur GPU vera: ripristinato true" has "$CASE/home/.config/kwinrc" "blurEnabled=true"
check "blur GPU vera: marker rimosso" absent "$CASE/home/.config/tushios/blur-disabled-by-renderer"
# utente aveva gia' false: software non crea marker, GPU non riaccende
setup_case bluruser none; add_card card0 bochs-drm 0x1234
mkdir -p "$CASE/home/.config"
printf '[Plugins]\nblurEnabled=false\n' >"$CASE/home/.config/kwinrc"
run_apply
check "blur utente false: nessun marker" absent "$CASE/home/.config/tushios/blur-disabled-by-renderer"
rm -rf "$CASE/drm"; mkdir -p "$CASE/drm"; add_card card0 amdgpu 0x1002
run_apply
check "blur utente false: resta false su GPU" has "$CASE/home/.config/kwinrc" "blurEnabled=false"

printf '\n%d PASS, %d FAIL\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
