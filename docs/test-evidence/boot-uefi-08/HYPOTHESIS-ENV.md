# H-A: LP_NUM_THREADS non arriva a kwin in live? — NO (prob. ~10%)

Analisi statica 2026-12-20 su evidenze boot-uefi-08 + bisezione
install-hostside-07/bisect-kwin (T6/T7) + config airootfs. Niente VM.

## Catena di propagazione (identica live autologin / login / installato)

1. `/etc/environment.d/*.conf` NON passa da PAM ne' da SDDM: lo legge
   `systemd-environment-d-generator` all'avvio del manager utente
   (`user@1000.service`, avviato da pam_systemd in ogni login,
   autologin incluso). La pulizia ambiente di sddm-helper/PAM
   (gia' nota per il greeter, sddm.conf.d/20) e' irrilevante.
2. Journal live: kwin e' avviato dal manager utente
   (`systemd[775]: Started KDE Wayland Compositor`, diag-live.txt)
   come `plasma-kwin_wayland.service`: eredita l'ambiente del
   manager. Nessun drop-in kwin in ISO8 poteva azzerarlo
   (`Environment=` aggiunge, non svuota l'ambiente manager).
3. Utente live `tushios` uid1000 in airootfs/etc/passwd, autologin
   sddm.conf.d/10 (rimosso da Calamares): nessuna differenza di
   meccanismo rispetto all'utente installato T7, dove environ kwin
   con LP fu verificata e PASS >=10 min x3.

## Prove in evidenza ISO8

- `systemctl --user show-environment` live contiene
  `LP_NUM_THREADS=1` (diag-live.txt riga 4, checks-live.txt riga 57).
  Caveat: rilevato da tty3 dopo la morte sessione, manager
  possibilmente riavviato (leader 1771 vs systemd[775] in sessione):
  prova il generatore+file in live, non l'environ kwin al crash.
  Sezione "kwin environ LP/QT" in checks-live vuota: kwin gia' morto.
- `shell LP=` vuoto atteso e non significativo: pam_env legge
  `/etc/environment`, non environment.d; la shell tty non e' figlia
  del manager utente.
- Thread crashante `llvmpipe-0` in 6/6 restart (diag-live.txt),
  contro `llvmpipe-1` (worker) nel baseline multithread T0/T2:
  coerente con raster single-thread attivo (corroborazione, non
  prova: il thread 0 esiste anche in multithread).

Conclusione: LP arriva a kwin anche in live con probabilita' ~90%.
Il crash ISO8 va cercato nei delta (vulkan-swrast/lavapipe, skel
kwin effetti/BlurStrength, mesa 26.3.2-2/kwin 6.8.4-3, JIT
llvmpipe anche serializzato), non nella propagazione env.

## Fix applicato comunque (basso rischio, incondizionato)

`iso/airootfs/etc/systemd/user/plasma-kwin_wayland.service.d/10-tushios-llvmpipe.conf`
con `Environment=LP_NUM_THREADS=1`: garantisce la variabile a kwin
indipendentemente da generatore/import-environment/sessione, copre
live+installato (airootfs), zero effetto su GPU hardware (LP_* letto
solo da llvmpipe). environment.d RESTA (copre plasmashell/app);
duplicazione stesso valore innocua. Greeter non coperto: software
QtQuick, niente GL, non serve.

Alternative scartate: /etc/profile.d e pam_env.conf//etc/environment
(shell/PAM, non raggiungono in modo affidabile le unita' utente;
pam_env inoltre toccherebbe ogni sessione), wrapper sessione SDDM
(fragile, solo live), `DefaultEnvironment` in systemd/user.conf
(equivalente ma piu' ampio del necessario).

## Verifica VM (agente VM, alla prima sessione viva)

    K=$(pgrep -x kwin_wayland | head -1); tr '\0' '\n' < /proc/$K/environ | grep LP_
    systemctl --user show plasma-kwin_wayland -p Environment
    ps -T -p $K -o comm | grep llvmpipe   # atteso solo llvmpipe-0

Atteso `LP_NUM_THREADS=1` gia' su ISO8 (senza drop-in): se assente,
H-A riaperta e il drop-in e' il fix; se presente, H-A chiusa e il
drop-in resta solo come garanzia.
