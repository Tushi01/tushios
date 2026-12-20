#!/bin/bash
# Test e2e app Windows (Wine) — da eseguire DENTRO la VM TushiOS
# installata, NON sull'host. Vedi docs/WINDOWS-APPS.md, sezione test,
# e checklist screenshot in docs/test-evidence/windows-apps/README.md.
#
# Implementazione canonica sotto test: pacchetto tushios-windows-apps
# (comando tushios-windows: install/launch/list/remove, ambienti in
# ~/.local/share/tushios-windows/prefixes/<slug>/, registro
# registry.json). Niente altre interfacce: se questo kit e il pacchetto
# divergono, il kit e' sbagliato.
#
# Scarica SOLO dagli repo ufficiali GitHub dei progetti (7-Zip: ip7z/7zip,
# Notepad++: notepad-plus-plus/notepad-plus-plus), registra URL, SHA256 e
# dimensione, installa con `tushios-windows install --yes` (stesso
# percorso del doppio click, senza finestra: la GUI si prova a mano con
# la checklist), verifica voce nel menu Start + azione Disinstalla +
# icona sul desktop, avvia, disinstalla, verifica rimozione completa.
# Misura anche tempi di installazione e disco per ambiente (numeri per
# docs/WINDOWS-APPS.md). Screenshot: se spectacle e' presente salva PNG
# in $OUT; altrimenti vanno fatti a mano dall'host QEMU.
#
# Uso:  bash vm-test-windows-apps.sh [cartella-output]
#       TEST_MSI=1 bash vm-test-windows-apps.sh   # anche giro .msi 7-Zip
set -u
OUT="${1:-$HOME/windows-apps-test}"
mkdir -p "$OUT"
LOG="$OUT/report.txt"
exec > >(tee -a "$LOG") 2>&1
pass=0; fail=0
ok()   { echo "PASS: $*"; pass=$((pass+1)); }
bad()  { echo "FAIL: $*"; fail=$((fail+1)); }
shot() { command -v spectacle >/dev/null && \
  spectacle -b -n -o "$OUT/$1.png" >/dev/null 2>&1 && echo "shot: $1.png"; }
BASE="$HOME/.local/share/tushios-windows"

echo "== TushiOS windows-apps e2e $(date -Is) =="
command -v wine >/dev/null && ok "wine presente: $(wine --version)" \
  || { bad "wine assente"; echo "risultato: $pass pass, $fail fail"; exit 1; }
command -v tushios-windows >/dev/null \
  && ok "tushios-windows presente: $(tushios-windows --version)" \
  || { bad "tushios-windows assente (pacchetto non integrato?)"
       echo "risultato: $pass pass, $fail fail"; exit 1; }
tushios-windows --check
# Handler MIME: il doppio click deve puntare al pacchetto, non a exe-info.
if command -v xdg-mime >/dev/null; then
  for mime in application/x-msdownload application/x-msi \
              application/vnd.microsoft.portable-executable \
              application/x-ms-dos-executable; do
    handler=$(xdg-mime query default "$mime" 2>/dev/null)
    [ "$handler" = "tushios-windows-handler.desktop" ] \
      && ok "MIME $mime -> $handler" \
      || bad "MIME $mime -> '${handler:-nessuno}' (atteso tushios-windows-handler.desktop)"
  done
fi

# Risolve l'asset dall'ultima release ufficiale GitHub.
resolve_asset() { # $1=repo $2=regex-nome-file
  curl -fsSL "https://api.github.com/repos/$1/releases/latest" \
    | python3 -c "
import json,re,sys
rel=json.load(sys.stdin)
for a in rel['assets']:
    if re.search(r'$2', a['name']):
        print(a['browser_download_url']); break
"
}

download() { # $1=repo $2=regex $3=nome-locale
  local url
  url=$(resolve_asset "$1" "$2")
  [ -n "$url" ] || { bad "URL non risolto per $1"; return 1; }
  echo "download: $url"
  nice -n 10 curl -fL --progress-bar -o "$OUT/$3" "$url" || return 1
  echo "file: $3  byte: $(stat -c%s "$OUT/$3")  sha256: $(sha256sum "$OUT/$3" | cut -d' ' -f1)"
}

# Slug installati, uno per riga, dal registro canonico.
slugs() {
  tushios-windows list --json 2>/dev/null | python3 -c "
import json,sys
for a in json.load(sys.stdin): print(a['slug'])
"
}
# Campo del registro per uno slug: entry_field <slug> <campo>
entry_field() {
  tushios-windows list --json 2>/dev/null | python3 -c "
import json,sys
slug, field = sys.argv[1], sys.argv[2]
for a in json.load(sys.stdin):
    if a['slug'] == slug: print(a.get(field, '')); break
" "$1" "$2"
}

test_app() { # $1=file-installer $2=etichetta
  local file="$1" label="$2"
  echo "-- installo $file ($label)"
  local before after slug
  before=$(slugs | sort)
  echo "nota: se compare l'installer Windows vero, completalo come su"
  echo "      Windows (Avanti/Installa/Fine); il kit aspetta (max 900s)."
  local t0 t1
  t0=$(date +%s)
  timeout 900 tushios-windows install "$file" --yes
  local rc=$?
  t1=$(date +%s)
  echo "tempo installazione $label: $((t1-t0))s (rc=$rc)"
  [ $rc -eq 0 ] && ok "installazione $label" || bad "installazione $label"
  after=$(slugs | sort)
  slug=$(comm -13 <(echo "$before") <(echo "$after") | head -1)
  if [ -z "$slug" ]; then
    bad "nessuna nuova app in list --json dopo installazione $label"
    tushios-windows list
    return 1
  fi
  ok "app registrata: slug=$slug nome=$(entry_field "$slug" name)"
  local prefix menu desktop icon
  prefix=$(entry_field "$slug" prefix)
  menu=$(entry_field "$slug" menu_file)
  desktop=$(entry_field "$slug" desktop_file)
  icon=$(entry_field "$slug" icon)
  [ "$prefix" = "$BASE/prefixes/$slug" ] \
    && ok "ambiente in prefixes/$slug" \
    || bad "ambiente inatteso: $prefix"
  echo "disco ambiente $slug: $(du -sh "$prefix" 2>/dev/null | cut -f1)"
  [ -f "$menu" ] && ok "voce menu Start: $menu" \
    || bad "voce menu Start mancante: $menu"
  grep -q "Exec=tushios-windows launch $slug" "$menu" 2>/dev/null \
    && ok "voce menu avvia via launch $slug" || bad "Exec menu inatteso"
  grep -q "Name=Disinstalla" "$menu" 2>/dev/null \
    && ok "azione Disinstalla nel menu" || bad "azione Disinstalla assente"
  [ -f "$desktop" ] && ok "icona sul desktop: $desktop" \
    || bad "icona sul desktop mancante: $desktop"
  case "$icon" in
    /*) [ -f "$icon" ] && ok "icona vera estratta: $icon" \
          || bad "icona registrata ma assente: $icon" ;;
    *)  echo "nota: icona generica di tema ($icon), icoutils assente?" ;;
  esac
  # Wine non deve aver creato voci di menu sue (winemenubuilder off).
  if [ -d "$HOME/.local/share/applications/wine" ] && \
     [ -n "$(find "$HOME/.local/share/applications/wine" -name '*.desktop' -print -quit 2>/dev/null)" ]; then
    bad "voci menu create da Wine in applications/wine (doppioni)"
  else
    ok "nessuna voce menu creata da Wine"
  fi
  shot "installato-$slug"
  echo "-- avvio $slug (15s, poi chiudo)"
  timeout 20 tushios-windows launch "$slug" &
  local launch_pid=$!
  sleep 12; shot "avviato-$slug"
  WINEPREFIX="$prefix" wineserver -k 2>/dev/null
  wait $launch_pid 2>/dev/null
  echo "-- disinstallo $slug"
  tushios-windows remove "$slug" --yes \
    && ok "disinstallazione $slug" || bad "disinstallazione $slug"
  [ ! -e "$prefix" ] && ok "ambiente rimosso" || bad "ambiente rimasto"
  [ ! -e "$menu" ] && ok "voce menu rimossa" || bad "voce menu rimasta"
  [ ! -e "$desktop" ] && ok "icona desktop rimossa" \
    || bad "icona desktop rimasta"
  slugs | grep -qx "$slug" \
    && bad "registro contiene ancora $slug" || ok "registro pulito"
  shot "rimosso-$slug"
}

download "ip7z/7zip" '^7z[0-9]+-x64\.exe$' "7-zip-x64.exe" \
  && test_app "$OUT/7-zip-x64.exe" "7-Zip" || bad "download 7-Zip"

download "notepad-plus-plus/notepad-plus-plus" \
  '^npp\..*\.Installer\.x64\.exe$' "notepadpp-x64.exe" \
  && test_app "$OUT/notepadpp-x64.exe" "Notepad++" || bad "download Notepad++"

if [ "${TEST_MSI:-0}" = "1" ]; then
  download "ip7z/7zip" '^7z[0-9]+-x64\.msi$' "7-zip-x64.msi" \
    && test_app "$OUT/7-zip-x64.msi" "7-Zip MSI" || bad "download 7-Zip MSI"
fi

echo "== risultato: $pass pass, $fail fail =="
[ "$fail" -eq 0 ]
