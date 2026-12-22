#!/usr/bin/env bash
# Test fixture tushios-greeter-compositor: selezione GPU greeter da
# sysfs finto (driver via device/driver + status connettori).
# Regressione ASUS X541U 2026-12-21: nouveau "connected" entrava e
# l'Intel eDP "unknown" restava fuori. Uso:
#   scripts/tests/test-greeter-compositor.sh
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
WRAP=$REPO/iso/airootfs/etc/sddm/tushios-greeter-compositor
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf 'ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf 'FAIL %s\n' "$1"; }

# add_card CASE cardN driver ; add_conn CASE cardN-XXX status
add_card() {
  mkdir -p "$TMP/$1/drm/$2/device"
  [ -n "$3" ] && ln -s "../../bus/pci/drivers/$3" "$TMP/$1/drm/$2/device/driver"
}
add_conn() {
  mkdir -p "$TMP/$1/drm/$2"
  printf '%s\n' "$3" >"$TMP/$1/drm/$2/status"
}
# dry-run: stampa KWIN_DRM_DEVICES scelto (vuoto = nessun vincolo)
devices_of() {
  env -i PATH=/usr/bin:/bin \
    TUSHIOs_GREETER_SYSFS_DRM="$TMP/$1/drm" \
    TUSHIOs_GREETER_FALLBACK_ENV="$TMP/$1/no-env" \
    TUSHIOs_GREETER_DRYRUN=1 sh "$WRAP" |
    sed -n 's/.*KWIN_DRM_DEVICES=\([^ ]*\).*/\1/p'
}
expect() { # $1=caso $2=atteso $3=descrizione
  local got; got=$(devices_of "$1")
  if [ "$got" = "$2" ]; then ok "$3 ($got)"; else bad "$3: atteso '$2' ottenuto '$got'"; fi
}

sh -n "$WRAP" && ok "sh -n wrapper" || bad "sh -n wrapper"

# ASUS X541U: nouveau card0 con connettore connected, Intel card1
# eDP unknown -> greeter SOLO Intel.
add_card asus card0 nouveau; add_conn asus card0-DP-1 connected
add_card asus card1 i915;    add_conn asus card1-eDP-1 unknown
expect asus /dev/dri/card1 "ASUS: Intel eDP unknown vince su nouveau connected"

# Optimus classico: Intel eDP connected, nouveau senza uscite.
add_card optimus card0 i915;    add_conn optimus card0-eDP-1 connected
add_card optimus card1 nouveau; add_conn optimus card1-DP-1 disconnected
expect optimus /dev/dri/card0 "Optimus: solo Intel"

# Entrambe connesse, NVIDIA per prima in enumerazione: Intel prima
# e comunque solo lei (pannello interno).
add_card both card0 nouveau; add_conn both card0-HDMI-A-1 connected
add_card both card1 xe;      add_conn both card1-LVDS-1 connected
expect both /dev/dri/card1 "xe LVDS + nouveau HDMI: solo Intel"

# Solo NVIDIA connessa (Acer-like, niente regressione): resta lei.
add_card acer card0 nouveau; add_conn acer card0-eDP-1 connected
expect acer /dev/dri/card0 "solo nouveau connessa: mantenuta"

# AMD + NVIDIA connesse (niente Intel): non-NVIDIA prima.
add_card amd card0 nouveau; add_conn amd card0-DP-1 connected
add_card amd card1 amdgpu;  add_conn amd card1-DP-2 connected
expect amd /dev/dri/card1:/dev/dri/card0 "amdgpu prima di nouveau"

# Nessun connettore connesso ma i915 presente: solo Intel.
add_card noconn card0 nouveau; add_conn noconn card0-DP-1 disconnected
add_card noconn card1 i915;    add_conn noconn card1-HDMI-A-1 disconnected
expect noconn /dev/dri/card1 "nessuna connessa + i915: solo Intel"

# Nessuna connessa, niente Intel: nessun vincolo (kwin default).
add_card headless card0 amdgpu; add_conn headless card0-DP-1 disconnected
expect headless "" "headless senza Intel: nessun vincolo"

# Driver sconosciuto connesso + nouveau connessa: sconosciuta prima.
add_card unk card0 nouveau; add_conn unk card0-DP-1 connected
add_card unk card1 "";      add_conn unk card1-DP-2 connected
expect unk /dev/dri/card1:/dev/dri/card0 "driver ignoto connesso prima di nouveau"

printf '\n%d PASS, %d FAIL\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
