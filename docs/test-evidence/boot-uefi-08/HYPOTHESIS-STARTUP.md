# H-D: carico startup LIVE vs INSTALLATO (statico, 2026-12-20)

Niente QEMU/build. Fonti: `boot-uefi-08/` NOTES/diag-live/checks-live/
autotest-live.log/diag-var4, `install-hostside-07/` autotest + bisect-kwin,
airootfs (unit/preset/skel via docs), `packages/tushios-welcome`,
`iso/packages.x86_64`, `iso/profiledef.sh`, docs PERF-4GB/FIRSTBOOT-AUDIT.
A/B Vulkan/scanout/NOSSE già FAIL, LP=1 attivo: qui solo il delta
live-vs-installato. **Nessuna modifica ISO applicata**: nessun fix sotto
è "evidentemente sicuro" senza discriminante VM.

## Verdetto in una riga

Il delta live reale non è un singolo demone: è **cold-cache totale +
squashfs/overlay in RAM + autologin immediato + firstboot/reflector/
flathub a ogni boot**, tutto sulle stesse 2 vCPU TCG dove llvmpipe
single-thread compone. Plausibile come *amplificatore di timing* della
race llvmpipe (1/6 login ≥10 min, quello tardo/a cache calda), non
dimostrato come innesco: firstboot/flathub erano **già finiti** prima
del primo crash, e welcome girava anche nei login installati PASS.

## Timeline primo crash ISO8 (diag-live + autotest blame)

| Ora CET | Evento | Lettura |
|---|---|---|
| boot | userspace 2min20s (TCG); blame: dev-sr0 62s, dev-loop0 55s, tmpfiles-dev-early 46s, nsresourced 42s, **ldconfig 36s**, firstboot 19,9s, reflector-live 18,7s, flathub 10,8s, ufw 8,5s (durate sovrapposte, non sommare) | boot live = decompressione squashfs + overlay tmpfs a ogni primo accesso |
| 14:38:07 | `tushios-firstboot` exited SUCCESS (CPU 3,45s, peak 6,5M); stamp firstboot+flathub presenti (mtime 14:38) | firstboot/flathub **fuori** dalla finestra crash: finiti ~70s prima |
| 14:38:22-26 | autologin tushios, sessione Wayland VT1 | niente attesa umana: sessione parte appena SDDM è pronto, sistema ancora in assestamento (NM/DHCP, timesyncd, udev) |
| 14:38:33-34 | ksplash, kwin start (systemd user) | |
| 14:38:40-45 | kwin backend drm, probing Vulkan radv/vdrm 2× | |
| (n/d) | plasmashell, welcome (autostart after=panel), kded6, kactivitymanagerd, pipewire, portal, kdeconnect/kup se autostart | **orari assenti nelle evidenze** (journal filtrato kwin/session): da catturare, vedi S0 |
| 14:39:17 | **kwin SIGSEGV llvmpipe-0**: 43s dopo start unit, 37s dopo drm, 51s dopo sessione | finestra = caricamento client/shader/QML + welcome PyQt6 + cache font/icone/ksycoca a freddo |
| 14:39:21→ | restart kwin morti in ~9-10s a ciclo | client già in reconnect + cascata drkonqi/coredump: amplificatore noto |
| ~15:09 | login baseline sopravvissuto ≥10min (kwin 4966, plasmashell 5082, welcome raggiunta 15:22) | stesso boot, ~30min dopo: page cache squashfs calda, shader/font/icon cache in overlay già generate, stamp firstboot/flathub/reflector già fatti. Coerente con ipotesi cold-start, ma var1-3 intermedi erano FAIL: riscaldamento non monotono, non è prova |

Confronto installato bisezione (T6/T6b/T7 PASS 3/3): login **manuale**
dopo greeter (sistema assestato, attesa umana), disco Btrfs
compress=zstd:1, home preesistente con cache già generate dai login
T0-T5 sullo stesso overlay, stamp flathub preesistenti, reflector solo
timer settimanale. Cioè: i PASS LP=1 non hanno mai visto un primo
login a freddo su squashfs. Anche il primo login installato in assoluto
(T0, senza LP) crashò a 59s.

RAM non è il problema: live post-morte 591MiB usati/2302 disponibili,
swap zram 0; installato 959/1934. È contesa CPU/I/O, non OOM.

## Tabella live vs installato (startup)

| Componente | Live (ogni boot) | Installato | Delta carico finestra kwin |
|---|---|---|---|
| Rootfs | squashfs zstd-15 blocco 1M su loop/sr0, `copytoram=no`, overlay tmpfs `cow_spacesize=2G`: ogni prima lettura binario/lib/icona/font/wallpaper = decompressione CPU + scritture cache in RAM | Btrfs su qcow2/disco, cache persistenti tra boot | **Alto**: è il delta strutturale principale |
| Autologin | SDDM autologin immediato a fine firstboot | login manuale, greeter idle prima | Medio: niente settle, tutto insieme |
| tushios-firstboot | gira sempre (marker effimero), Before=sddm, blame 19,9s ma CPU 3,45s | saltato (marker su disco) | Basso nella finestra crash (finito prima); scalda/ruba cache prima del login |
| tushios-flathub | remote-add rete a ogni boot (appstream escluso in live di proposito), blame 10,8s | stamp presente → saltato; primo boot: remote+appstream 120s | Basso in ISO8 (finito 14:38); in generale parallelo al login |
| tushios-reflector-live | solo live (`archisolabel`), attesa rotta + rate-test ~20 mirror, blame 18,7s, timeout 150s | reflector.timer settimanale | **Ignoto in ISO8**: nessun timestamp fine nelle evidenze; se attivo 14:38:26-14:39:17 è CPU+rete in finestra. Da verificare S0 |
| Welcome | autostart **sempre**, PyQt6, finestra 900×690, after=panel | una volta (primo login: presente anche nei PASS) | Medio-basso: import PyQt+render finestra a freddo da squashfs; ma non è live-only al primo login |
| Calamares | presente, launcher desktop, **non autostart** (solo da welcome/icona) | rimosso | Nullo finché non aperto; "Installazione già aperta" nella sessione sopravvissuta = apertura successiva, non startup |
| Discover notifier | mascherato skel `Hidden=true` (già fatto, PERF-4GB §5) | idem | Nullo se maschera rispettata: verificare ps runtime |
| Baloo | `Indexing-Enabled=false` skel (già fatto) | idem | Nullo atteso; verificare `balooctl status` |
| Akonadi / PackageKit | **assenti** da packages.x86_64 | assenti | Nullo, già corretto |
| kactivitymanagerd, kded6, powerdevil, kscreen, kwallet, polkit-agent, xdg-portal-kde, pipewire/wireplumber | sessione Plasma standard | identici | Uguali, ma a freddo da squashfs in live |
| KDE Connect / kup | pacchetti presenti; autostart/kded-module da verificare runtime (kup-daemon presente da welcome --check) | identici | Basso; verificare se partono senza configurazione |
| Orca | presente, **non autostart** (Meta+Alt+S) | idem | Nullo |
| NetworkManager + wait | NM attivo, **niente wait-online** (networkd mascherato, preset): login non aspetta rete; DHCP/timesyncd in parallelo | idem, ma login manuale dopo settle | Basso-medio in live per timing |
| snapper timeline/cleanup, grub-btrfsd | condizionati a config root/`/.snapshots`: **non girano in live** | giornalieri randomizzati, Nice=10/IO idle (già fatto) | Installato ha *più* carico potenziale, non in finestra login |
| fstrim.timer | settimanale Persistent: in sessione live lunga può scattare | idem | Trascurabile, non allo startup |
| fwupd / udisks2 / ModemManager / flatpak-helper / cups | D-Bus/socket-activated, non abilitati a boot (cups.socket) | idem | Basso; fwupd-refresh.timer da confermare con list-timers |
| ldconfig.service | blame **36,9s live** vs 21,4s installato | presente | Medio: perché gira a ogni boot live? cache in squashfs non valida/trigger? Da indagare statico+VM |
| Cache utente (fontconfig, icone Papirus, ksycoca, shader Mesa) | generate da zero a ogni boot, in overlay RAM | persistono in home | **Alto**: coincide con la finestra 0-60s di kwin/plasmashell |
| drkonqi/coredump | cap già applicata (MaxUse 512M); cascata a ogni restart | idem | Amplificatore restart, non primo crash |
| Lock screen | autolock off live | default Plasma | Live *meno* carico |

Già esistenti (non riproporre): baloo off, discover-notifier mascherato,
niente akonadi/packagekit/snapd, niente network wait-online, flathub
senza appstream in live, reflector solo-live con stamp/retry dispatcher,
snapper nice/idle+giornaliero, greeter/ksplash software, coredump cap,
LP=1 environment.d (+drop-in kwin H-A).

## A/B esatti per agente VM (ordinati, una variabile)

Criterio comune: kwin stesso pid ≥10min, plasmashell vivo, 0 coredump
nuovi, screenshot desktop/welcome. Registrare sempre ora login, n° login
nel boot (freddo/caldo è una variabile!), environ LP.

- **S0 cattura (prerequisito, prossimo boot freddo)**: journal completo
  non filtrato primi 3min + `systemd-analyze blame/critical-chain` +
  `systemctl list-timers --all` + snapshot `ps -eo pid,etimes,%cpu,rss,comm
  --sort=-%cpu | head -25` a kwin+10/30/60s + fine reflector/flathub
  (`systemctl show -p ExecMainExitTimestamp tushios-reflector-live
  tushios-flathub`) + verifica assenza DiscoverNotifier/baloo/kdeconnect/
  kup-daemon. Chiude i "n/d" sopra.
- **S1 welcome off (ABAB stesso boot)**: rinomina
  `~/.config/autostart/tushios-welcome.desktop`, relogin; poi ripristina,
  relogin. Alternare compensa il riscaldamento cache. PASS solo senza
  welcome ×2 → welcome è contributore.
- **S2 niente rete al boot freddo**: QEMU `-nic none` (o NAT scollegata),
  boot live nuovo: reflector/flathub/timesync/DHCP fuori gioco.
  PASS a freddo → carico rete/firstboot parallelo implicato; FAIL →
  esclude quel blocco in un colpo.
- **S3 freddo vs caldo dichiarato**: boot nuovo, primo autologin =
  campione freddo; se FAIL, relogin immediato ×2 senza modifiche =
  campioni caldi. Riportare esiti per numero di login, non aggregati
  (l'1/6 attuale mescola freddi e caldi).
- **S4 inverso su installato**: `sync; echo 3 > /proc/sys/vm/drop_caches`
  da tty prima del login (LP=1), login immediato. Crash che ritorna su
  installato a cache fredda = cold-I/O confermato come fattore.
- **S5 carico CPU sintetico installato**: 1× `yes` (o stress-ng 1 core)
  avviato prima del login LP=1. FAIL → basta contesa CPU a riaprire la
  race; PASS → il delta live è I/O/decompressione, non CPU generica.
  (Precedente: T3 ISO6 2×yes non riprodusse crash greeter: esito PASS
  è plausibile e informativo.)
- **S6 sessione alleggerita**: Hidden=true temporaneo per autostart
  kdeconnect/kup (se presenti in S0) + mask user kactivitymanagerd,
  relogin ABAB come S1. Solo se S0 li mostra attivi in finestra.

## Mitigazioni prodotto candidate (basso rischio, in ordine)

Nessuna applicata ora; ognuna da agganciare all'A/B che la indica.

1. **Ritardare welcome in live di ~20-30s** (wrapper che dorme prima
   dell'import PyQt, o QTimer prima di show; solo `--autostart` live).
   UX: desktop/pannello prima, welcome dopo = percepito *meglio*, non
   peggio; installer resta su icona desktop. Hardware reale: ritardo
   quasi invisibile. Indicata se S1 positivo; difendibile anche a
   prescindere come polish, ma è cambio prodotto: non "evidentemente
   sicuro" senza ok/discriminante.
2. **Reflector/flathub fuori dalla finestra login**: timer
   `OnBootSec=2min` (reflector-live) / `90s` (flathub) invece di
   multi-user immediato, + `Nice=10`, `IOSchedulingClass=idle` sulle
   unit. UX: mirrorlist/Flathub pronti ~1-2min dopo; Calamares non
   dipende dal mirrorlist, Discover si aggiorna all'apertura.
   Indicata se S0/S2 li mostrano attivi in finestra.
3. **ldconfig a ogni boot live**: capire perché (cache assente/stale in
   squashfs?) e pre-generarla in build se è quello. Zero UX, puro
   risparmio boot. Indagine statica possibile subito.
4. **Pre-generare cache in immagine** (fontconfig sistema, icon cache
   Papirus; ksycoca utente è più fragile): meno CPU primo login live e
   installato. Costo: peso ISO/build, da misurare.
5. **Squashfs più leggero da decomprimere**: zstd-15/blocco 1M →
   livello/blocco minori = ISO più grande, cold-read più cheap su CPU
   deboli (target 4GB/PC lenti: coerente con spec). Da misurare
   dimensione vs tempo primo login; non toccare senza numeri.
6. **Nice ai background di sessione** (kdeconnect, kup, kactivitymanagerd
   drop-in user `Nice=5`): invisibile su hardware, aiuta solo sotto
   contesa. Solo se S0/S6 li implicano.
7. **drkonqi in live**: valutare mask launcher in live (niente GUI crash
   su sistema effimero, meno cascata nei restart). Contro: si perde il
   segnale utente "è crashata un'app". Decisione prodotto, ultima.

Non fare: disabilitare welcome/installer in live (è il prodotto),
spegnere effetti/blur globali (già FAIL A/B), ritardare firstboot
(serve prima di SDDM), network wait-online (peggiora).
