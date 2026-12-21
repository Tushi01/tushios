# tushios-hardware — rilevamento GPU/Vulkan condiviso

Modulo Python unico (`tushios_hardware.py`, installato in
`/usr/lib/tushios-hardware/`) usato da **Benvenuto**
(`tushios-welcome`) e **Gaming** (`tushios-gaming`), così le due
finestre non possono più dare messaggi contraddittori sulla stessa
scheda grafica (audit ISO13 area D §1.4).

Cosa fa, solo in lettura e senza shell:

- schede grafiche da `lspci -nnk` (vendor da ID PCI, modello, driver
  in uso), fallback `/sys/class/drm` senza pciutils;
- generazione NVIDIA dal codename chip/modello (`turing+`,
  `maxwell-pascal-volta`, `kepler-o-prima`, `sconosciuta`): su
  pre-Turing come la GeForce 920MX il driver `nvidia-open` non va
  mai proposto, resta nouveau/NVK incluso;
- stato Vulkan **dai device enumerati** da `vulkaninfo --summary`
  (`vulkan-tools` in ISO), non dai file ICD: un ICD installato senza
  device non è «Vulkan pronto». Senza `vulkaninfo` il livello è
  `non-verificato` e il testo lo dichiara;
- abbinamento per-scheda del device Vulkan: su un ibrido Intel+NVIDIA
  l'avviso sulla dGPU senza Vulkan scatta anche se l'iGPU è a posto.

Test: `python3 -m unittest discover -s packages/tushios-hardware/tests -v`
(mock, niente hardware vero: il gate su GPU reale resta in
`docs/GAMING.md`).
