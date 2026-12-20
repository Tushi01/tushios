# Bisezione regressione ISO6 — Fase A guest (2026-12-20)

Disco installato ISO6 host-side `out/qemu-runs/hostside06/disk.qcow2`
(overlay qcow2 in `out/qemu-runs/bisect06/disk.qcow2`, originale
intatto; OVMF_VARS copiata). QEMU UEFI TCG smp2, 3072 MiB
file-backed, vga virtio, niente ISO (command.txt). Stato disco:
firstboot/flathub già completati (stamp 10:23), Xsetup già
disabilitato dal triage precedente. Un solo QEMU, restart sddm
per test, una variabile alla volta.

## T0 baseline (nessuna modifica)

- Boot 09:39:29 UTC; sddm Connect 10:41:15 CET
  (shot-t0-boot150s: greeter IT, indicatore US).
- Greeter **vivo a Connect+5min** (10:46:17, elapsed 5:05),
  CPU **169%**, 8:37 CPU-time: rendering QML satura ~1,7 vCPU
  TCG in continuo. Nessun nuovo coredump (solo i 2 vecchi
  10:23:55/10:28:48). **PASS** (crash non deterministico).
- blame: nessun firstboot/reflector/flathub (top: dev-vda2
  21,4s, ufw 10,4s, NM 4,6s). Unit rete firstboot tutte
  *skipped, unmet condition* (stamp presenti / cmdline non
  live): sul disco installato a regime **non girano**.
- Login tester: sessione Plasma Wayland viva a 5min
  (kwin 40% CPU, plasmashell 47%), welcome installato +
  desktop + pannello PASS (shot-t0-session-190s/5min),
  journal -p err vuoto, nessun coredump. **PASS**.

## T0b restart sddm senza modifiche (mask fallita: unit in /etc)

`systemctl mask` rifiutata (file unit già in /etc/systemd/system);
dispatcher già rimosso, unit rete presenti ma skipped da stamp.
Connect 10:52:45, greeter vivo a +5min (elapsed 5:18), CPU
174%, nessun coredump. **PASS** (shot-t0b-restart-5min).

## T1 rete firstboot rimossa (mask equivalente)

Unit tushios-flathub.service/.timer + tushios-reflector-live
spostate in /root/bisect-disabled/, dispatcher NM rimosso,
daemon-reload, restart sddm. Connect 10:58:29, greeter vivo a
+5min (elapsed 5:22), CPU **183%**, nessun coredump
(shot-t1-nonet-5min). **PASS ma non discriminante**: identico
a T0/T0b, e a regime le unit erano già skipped da condizione
(stamp/cmdline): sul disco installato la contesa CPU da
firstboot/reflector/flathub **non è presente né necessaria**
per spiegare i crash precedenti (10:23/10:28, firstboot già
finito/stamp). Resta possibile solo in live/primo boot, dove
le unit girano davvero in parallelo alla sessione.

## T2 backend software greeter

- Drop-in systemd `Environment=QT_QUICK_BACKEND=software` su
  sddm.service: **non propagato** al greeter (environ greeter
  senza QT_QUICK_BACKEND, CPU 156%): sddm-helper/PAM ripulisce
  l'ambiente. Tentativo invalido, scartato.
- `/etc/sddm.conf.d/10-bisect-software.conf`:
  `[General] GreeterEnvironment=QT_QUICK_BACKEND=software`
  (unit rete ripristinate prima: unica variabile vs T0).
  Environ greeter verificata. Connect 11:05:01, vivo a +5min
  (elapsed 5:23), CPU **1,5%** (vs 169–183% GL), RSS **146 MiB**
  (vs ~340), nessun coredump, screenshot visivamente identico
  (shot-t2-software-1min/5min). **PASS**, e rimuove il percorso
  QRhi/gallium/llvmpipe dal greeter (stack dei crash) oltre a
  liberare ~1,8 vCPU TCG.

## T3 carico CPU guest + greeter GL (riproduzione contesa)

Software rimosso, restart sddm (Connect 11:10:55), 2x `yes`
(timeout 300s) su 2 vCPU. Greeter GL vivo a +4min sotto carico
(load 3,66, greeter 97% CPU, shot-t3-gl-load), nessun coredump.
**Crash non riprodotto**: la contesa CPU guest da sola non basta;
il crash resta intermittente (probabile interazione con carico
host/timing TCG, non deterministico: 4/4 fail nella finestra
precedente, 0/4 greeter GL in questa, stesso disco/config).

## T4 fix combinato in guest (greeter+ksplash software)

GreeterEnvironment software + drop-in user
plasma-ksplash.service.d Environment=QT_QUICK_BACKEND=software.
Login tester: ksplashqml environ verificata, CPU 6,6%, RSS
64 MiB; sessione Plasma desktop raggiunto (shot-t4-session-3min,
plasmashell vivo), nessun nuovo coredump. Host reboot 10:22 UTC
ha ucciso QEMU prima del check sessione+5min: **PASS parziale**
(desktop si', osservazione 5min interrotta dall'host).

## Conclusione bisezione

| Test | Variabile | Esito |
|---|---|---|
| T0 baseline installato | nessuna | PASS greeter+sessione 5min, CPU greeter 169% |
| T0b restart sddm | nessuna | PASS 5min, CPU 174% |
| T1 rete firstboot rimossa | flathub/reflector/dispatcher off | PASS 5min, CPU 183% (non discriminante: unit gia' skipped da stamp) |
| T2 greeter software | QT_QUICK_BACKEND=software via GreeterEnvironment | PASS 5min, CPU 1,5%, RSS 146 vs 340 MiB |
| T3 GL + carico 2x yes | contesa CPU guest | PASS (crash non riprodotto) |
| T4 greeter+ksplash software | fix combinato, login | PASS parziale (desktop, host reboot a ~3min) |

Causa: crash intermittente del percorso QtQuick/QRhi/OpenGL su
Mesa gallium/llvmpipe (virtio-vga TCG, niente vsync: render loop
statico a ~1,7 vCPU continui), non un delta ISO6 specifico e non
la contesa firstboot su installato (unit skipped da stamp; in
live restano un aggravante plausibile perche' girano davvero in
parallelo, ma non necessario: greeter installato crashava a
firstboot finito). ISO5 n=1 PASS e ISO6 baseline PASS oggi
indicano probabilita' dipendente da carico/timing, non
regressione deterministica del delta.

Fix applicato in sorgente (da riverificare in ISO rebuild):
GreeterEnvironment=QT_QUICK_BACKEND=software in
20-tushios-theme.conf + drop-in ksplash software. Incondizionato,
niente detection VM: scena greeter/splash statica, su hardware
reale il costo e' trascurabile e si evita il percorso GL/driver
al login; sessione Plasma invariata (GL). Niente ritardo
firstboot: evidenza contesa insufficiente, non toccare rete.
Resta: rebuild ISO + live autologin (ksplash/session) e greeter
installato da riverificare; resolved/kup/skel non testati (T2 positivo li
rende non prioritari: greeter pre-login non li esegue).

## Controllo ISO5 n=2 (dopo host reboot, QEMU ripristinato da dpkg cache)

ISO5 c97b456a (.bak), stessa config UEFI TCG smp2 3072 MiB
(command-iso5.txt): desktop+welcome live a ~8min
(shot-iso5-ctrl2-8min), ancora vivo a 10min
(shot-iso5-ctrl2-10min). **PASS** — ma anche ISO6 baseline ha
PASSato in questa finestra: il controllo conferma solo che
l'ambiente non e' rotto, non discrimina piu' ISO5 vs ISO6.
