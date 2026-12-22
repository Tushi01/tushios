#!/usr/bin/env bash
# Regressione install-14-03: fstab senza subvolumi + grub-btrfs
# "No snapshots found" -> grub-mkconfig exit 1, disco non avviabile.
# Fixture: findmnt/blkid stub via PATH, fstab e grub.d temporanei.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SCRIPT="$ROOT/iso/airootfs/usr/local/bin/tushios-fix-btrfs-boot"
PASS=0 FAIL=0
ok()   { PASS=$((PASS+1)); echo "ok - $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL - $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/bin" "$TMP/grub.d"

# Stub findmnt: mount reali come in installazione Calamares run03.
cat > "$TMP/bin/findmnt" <<'EOF'
#!/bin/sh
# args: -no SOURCE|FSTYPE|OPTIONS <mountpoint>
col=$2 mp=$3
case "$mp" in
  /|/home|/.snapshots|/var/log) ;;
  *) exit 1 ;;
esac
case "$col" in
  SOURCE) echo "/dev/vda2" ;;
  FSTYPE) echo "btrfs" ;;
  OPTIONS)
    case "$mp" in
      /) echo "rw,noatime,compress=zstd:1,subvol=/@" ;;
      /home) echo "rw,noatime,compress=zstd:1,subvol=/@home" ;;
      /.snapshots) echo "rw,noatime,compress=zstd:1,subvol=/@snapshots" ;;
      /var/log) echo "rw,noatime,compress=zstd:1,subvol=/@var_log" ;;
    esac ;;
esac
EOF
cat > "$TMP/bin/blkid" <<'EOF'
#!/bin/sh
echo "11111111-2222-3333-4444-555555555555"
EOF
chmod +x "$TMP/bin/findmnt" "$TMP/bin/blkid"
export PATH="$TMP/bin:$PATH"
UUID="UUID=11111111-2222-3333-4444-555555555555"

run_fix() {
  TUSHIOS_FSTAB="$TMP/fstab" TUSHIOS_GRUB_D="$TMP/grub.d" \
    bash "$SCRIPT" "$@" >/dev/null
}

# --- Caso run03: fstab ESP+root senza subvol, niente altre righe ---
cat > "$TMP/fstab" <<EOF
# /etc/fstab
UUID=ABCD-1234 /boot/efi vfat defaults,umask=0077 0 2
$UUID / btrfs defaults,compress=zstd:1,noatime 0 0
EOF
# 41_snapshots-btrfs upstream senza snapshot: exit 1.
cat > "$TMP/grub.d/41_snapshots-btrfs" <<'EOF'
#!/bin/sh
echo "Detecting snapshots ..." >&2
echo "No snapshots found." >&2
exit 1
EOF
chmod +x "$TMP/grub.d/41_snapshots-btrfs"

run_fix
check "fstab root subvol=/@" \
  "grep -qE '^$UUID / btrfs subvol=/@,defaults' '$TMP/fstab'"
check "fstab riga @home" \
  "grep -qE '^$UUID /home btrfs subvol=/@home,' '$TMP/fstab'"
check "fstab riga @snapshots" \
  "grep -qE '^$UUID /.snapshots btrfs subvol=/@snapshots,' '$TMP/fstab'"
check "fstab riga @var_log" \
  "grep -qE '^$UUID /var/log btrfs subvol=/@var_log,' '$TMP/fstab'"
check "fstab ESP intatta" \
  "grep -q '^UUID=ABCD-1234 /boot/efi vfat' '$TMP/fstab'"
check "wrapper installato eseguibile" \
  "[ -x '$TMP/grub.d/41_snapshots-btrfs' ] && grep -q tushios-grub-btrfs-wrapper '$TMP/grub.d/41_snapshots-btrfs'"
check "originale spostato non eseguibile" \
  "[ -e '$TMP/grub.d/41_snapshots-btrfs.tushios-real' ] && [ ! -x '$TMP/grub.d/41_snapshots-btrfs.tushios-real' ]"
check "wrapper no-snapshots exit 0, niente stdout" \
  "out=\$('$TMP/grub.d/41_snapshots-btrfs' 2>/dev/null); [ \$? -eq 0 ] && [ -z \"\$out\" ]"

# Idempotenza: seconda esecuzione non duplica ne' ri-wrappa.
cp "$TMP/fstab" "$TMP/fstab.before"
run_fix
check "idempotente fstab" "cmp -s '$TMP/fstab' '$TMP/fstab.before'"
check "idempotente wrapper" \
  "'$TMP/grub.d/41_snapshots-btrfs' >/dev/null 2>&1"

# --- Snapshot presente: stdout inoltrato, exit 0 ---
cat > "$TMP/grub.d/41_snapshots-btrfs.tushios-real" <<'EOF'
#!/bin/sh
echo "menuentry 'Snapshot 1' {}"
exit 0
EOF
check "wrapper con snapshot inoltra voci" \
  "'$TMP/grub.d/41_snapshots-btrfs' 2>/dev/null | grep -q Snapshot"

# --- Errore vero: propagato, non mascherato ---
cat > "$TMP/grub.d/41_snapshots-btrfs.tushios-real" <<'EOF'
#!/bin/sh
echo "grub-btrfs: errore fatale xyz" >&2
exit 3
EOF
"$TMP/grub.d/41_snapshots-btrfs" >/dev/null 2>&1; rc=$?
check "wrapper propaga errori veri (rc=3)" "[ $rc -eq 3 ]"

# --- /home su partizione dedicata: riga non toccata ---
cat > "$TMP/fstab" <<EOF
$UUID / btrfs subvol=/@,defaults,noatime 0 0
UUID=99999999-8888-7777-6666-555555555555 /home ext4 defaults,noatime 0 2
EOF
run_fix --wrap-only
check "--wrap-only non tocca fstab" \
  "! grep -q '@home' '$TMP/fstab'"
run_fix
check "home dedicata intatta" \
  "grep -q '^UUID=99999999.* /home ext4' '$TMP/fstab'"
check "root gia' corretta intatta" \
  "grep -qE '^$UUID / btrfs subvol=/@,defaults,noatime 0 0\$' '$TMP/fstab'"

echo "test-fix-btrfs-boot: $PASS PASS, $FAIL FAIL"
[ "$FAIL" -eq 0 ]
