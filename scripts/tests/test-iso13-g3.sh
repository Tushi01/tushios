#!/usr/bin/env bash
# Test ISO13 G3 (audit D1/A1/A3/A4/A5/M1/M2/M4): niente build ISO, niente VM.
# Copre check-pkglist (positivo/negativo), tushios-profile con ppd finto e
# HOME finta (set/restore reversibile), e le config statiche del workstream.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); echo "ok   $1"; }
bad() { FAIL=$((FAIL+1)); echo "FAIL $1"; }
check() { local d=$1; shift; if "$@" >/dev/null 2>&1; then ok "$d"; else bad "$d"; fi; }
has() { grep -qF -- "$2" "$1"; }
hasnt() { ! grep -qF -- "$2" "$1"; }

# --- check-pkglist -----------------------------------------------------------
check "check-pkglist: lista esplicita ok" bash "$REPO/scripts/check-pkglist.sh"
# pkglist buona sintetica: ICD 64+32, niente nvidia
for p in vulkan-intel vulkan-radeon vulkan-nouveau vulkan-swrast \
         lib32-vulkan-intel lib32-vulkan-radeon lib32-vulkan-nouveau \
         lib32-vulkan-swrast vulkan-tools power-profiles-daemon; do
  echo "$p 1.0-1"
done >"$TMP/pkglist-good.txt"
check "check-pkglist: pkglist buona" bash "$REPO/scripts/check-pkglist.sh" "$TMP/pkglist-good.txt"
# pkglist rebuild-11 reale: DEVE fallire (nvidia-utils implicito, no lib32 ICD)
if bash "$REPO/scripts/check-pkglist.sh" \
     "$REPO/docs/test-evidence/build/rebuild-11/pkglist.x86_64.txt" >"$TMP/bad.log" 2>&1; then
  bad "check-pkglist: rebuild-11 doveva fallire"
else
  ok "check-pkglist: rebuild-11 respinta (nvidia implicito)"
  check "check-pkglist: motivo nvidia-utils" has "$TMP/bad.log" "nvidia-utils presente"
  check "check-pkglist: motivo lib32 mancante" has "$TMP/bad.log" "manca lib32-vulkan-intel"
fi
# duplicati nella lista esplicita
cp "$REPO/iso/packages.x86_64" "$TMP/packages-dup"; echo "mesa" >>"$TMP/packages-dup"
if bash "$REPO/scripts/check-pkglist.sh" --packages "$TMP/packages-dup" >/dev/null 2>&1; then
  bad "check-pkglist: duplicato non rilevato"
else ok "check-pkglist: duplicato rilevato"; fi

# --- tushios-profile ---------------------------------------------------------
mkdir -p "$TMP/home/.config" "$TMP/bin"
cat >"$TMP/bin/powerprofilesctl" <<EOF
#!/bin/sh
case "\$1" in
  get) cat "$TMP/ppd-state" 2>/dev/null || echo balanced ;;
  set) echo "\$2" >"$TMP/ppd-state" ;;
esac
EOF
chmod +x "$TMP/bin/powerprofilesctl"; echo balanced >"$TMP/ppd-state"
# valori utente preesistenti da ripristinare: blur off, animazioni 1.0
printf '[Plugins]\nblurEnabled=false\n' >"$TMP/home/.config/kwinrc"
printf '[KDE]\nAnimationDurationFactor=1.0\n' >"$TMP/home/.config/kdeglobals"
run_profile() {
  env -i PATH="$TMP/bin:/usr/bin:/bin" HOME="$TMP/home" \
    XDG_CONFIG_HOME="$TMP/home/.config" \
    bash "$REPO/iso/airootfs/usr/local/bin/tushios-profile" "$@"
}
check "profile: bash -n" bash -n "$REPO/iso/airootfs/usr/local/bin/tushios-profile"
check "profile: set gaming" run_profile set gaming
check "profile: ppd=performance" has "$TMP/ppd-state" "performance"
check "profile: blur off gaming" has "$TMP/home/.config/kwinrc" "blurEnabled=false"
check "profile: anim 0.4 gaming" has "$TMP/home/.config/kdeglobals" "AnimationDurationFactor=0.4"
[ "$(run_profile get)" = gaming ] && ok "profile: get=gaming" || bad "profile: get=gaming"
check "profile: set battery" run_profile set battery
check "profile: ppd=power-saver" has "$TMP/ppd-state" "power-saver"
check "profile: restore" run_profile restore
check "profile: ppd ripristinato balanced" has "$TMP/ppd-state" "balanced"
check "profile: blur utente ripristinato" has "$TMP/home/.config/kwinrc" "blurEnabled=false"
check "profile: anim utente ripristinata" has "$TMP/home/.config/kdeglobals" "AnimationDurationFactor=1.0"
check "profile: stato/backup rimossi" bash -c \
  "[ ! -e '$TMP/home/.config/tushios/profile' ] && [ ! -e '$TMP/home/.config/tushios/profile-backup' ]"
if run_profile set turbo >/dev/null 2>&1; then bad "profile: profilo invalido accettato"
else ok "profile: profilo invalido respinto"; fi
# chiavi assenti prima -> restore le rimuove (niente residui)
rm -f "$TMP/home/.config/kwinrc" "$TMP/home/.config/kdeglobals"
run_profile set performance >/dev/null
run_profile restore >/dev/null
check "profile: restore rimuove chiavi create" bash -c \
  "! grep -qs blurEnabled '$TMP/home/.config/kwinrc' && ! grep -qs AnimationDurationFactor '$TMP/home/.config/kdeglobals'"

# --- config statiche ---------------------------------------------------------
A="$REPO/iso/airootfs"
check "ppd: symlink graphical.target.wants" bash -c \
  "[ \"\$(readlink '$A/etc/systemd/system/graphical.target.wants/power-profiles-daemon.service')\" = /usr/lib/systemd/system/power-profiles-daemon.service ]"
check "ppd: preset enable" has "$A/etc/systemd/system-preset/10-tushios.preset" "enable power-profiles-daemon.service"
check "ppd: services-systemd installato" has \
  "$REPO/packages/tushios-calamares-config/files/etc/calamares/modules/services-systemd.conf" \
  "name: power-profiles-daemon"
check "bootlog: solo live (cmdline)" has "$A/etc/systemd/system/tushios-bootlog.timer" \
  "ConditionKernelCommandLine=archisolabel"
check "kdeconnect: autostart mascherato opt-in" has \
  "$A/etc/skel/.config/autostart/org.kde.kdeconnect.daemon.desktop" "Hidden=true"
check "tema: automatico chiaro/scuro" has "$A/etc/skel/.config/kdeglobals" "AutomaticLookAndFeel=true"
check "tema: dark TushiOS (revamp)" has "$A/etc/skel/.config/kdeglobals" \
  "DefaultDarkLookAndFeel=org.tushios.dark.desktop"
check "notifiche: plasmanotifyrc dichiarato" has "$A/etc/skel/.config/plasmanotifyrc" "PopupTimeout=8000"
check "TRIM unico: niente ssdOptions discard" hasnt \
  "$REPO/packages/tushios-calamares-config/files/etc/calamares/modules/mount.conf" "ssdOptions"
check "TRIM unico: fstrim.timer resta" bash -c \
  "[ -L '$A/etc/systemd/system/timers.target.wants/fstrim.timer' ]"
check "postinstall: taratura PowerDevil installata" has \
  "$REPO/packages/tushios-calamares-config/files/etc/calamares/scripts/postinstall.sh" \
  "DimDisplayIdleTimeoutSec=180"
check "postinstall: bash -n" bash -n \
  "$REPO/packages/tushios-calamares-config/files/etc/calamares/scripts/postinstall.sh"
check "profile desktop: 4 azioni + restore" bash -c \
  "grep -c 'Exec=tushios-profile' '$A/usr/share/applications/tushios-profile.desktop' | grep -qx 6"
check "profiledef: perm 755 tushios-profile" has "$REPO/iso/profiledef.sh" \
  '["/usr/local/bin/tushios-profile"]="0:0:755"'

echo "ISO13 G3: $PASS PASS, $FAIL FAIL"
[ "$FAIL" = 0 ]
