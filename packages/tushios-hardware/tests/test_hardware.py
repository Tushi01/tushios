#!/usr/bin/env python3
"""Test tushios_hardware: parsing e giudizio Vulkan da device.

    python3 -m unittest discover -s packages/tushios-hardware/tests -v
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "tushios_hardware", ROOT / "tushios_hardware.py")
hw = importlib.util.module_from_spec(spec)
sys.modules["tushios_hardware"] = hw
spec.loader.exec_module(hw)


def proc(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


# ASUS X541U: Intel HD 520 + GeForce 920MX (Maxwell GM108M).
LSPCI_920MX = """00:02.0 VGA compatible controller [0300]: Intel Corporation Skylake GT2 [HD Graphics 520] [8086:1916] (rev 07)
\tKernel driver in use: i915
01:00.0 3D controller [0302]: NVIDIA Corporation GM108M [GeForce 920MX] [10de:134d] (rev a2)
\tKernel driver in use: nouveau
"""

VK_INTEL_ONLY = """==========
VULKANINFO
==========

Devices:
========
GPU0:
\tapiVersion         = 1.4.0
\tdeviceID           = 0x1916
\tdeviceType         = PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU
\tdeviceName         = Intel(R) HD Graphics 520 (SKL GT2)
GPU1:
\tdeviceType         = PHYSICAL_DEVICE_TYPE_CPU
\tdeviceName         = llvmpipe (LLVM 20.1.0, 256 bits)
"""

VK_NONE = "Devices:\n========\n"


def fake_run(lspci=LSPCI_920MX, vulkaninfo=VK_INTEL_ONLY):
    def run(argv, timeout=30):
        tool = Path(argv[0]).name
        if tool == "lspci":
            return proc(0, lspci)
        if tool == "vulkaninfo":
            return proc(0, vulkaninfo)
        return proc(1)
    return run


WHICH = lambda n: f"/usr/bin/{n}" if n in ("lspci", "vulkaninfo") else None


class Generation(unittest.TestCase):
    def test_920mx_maxwell(self):
        self.assertEqual(
            hw.nvidia_generation("NVIDIA Corporation GM108M [GeForce 920MX]"),
            "maxwell-pascal-volta")
        self.assertEqual(hw.nvidia_generation("NVIDIA GeForce 920MX"),
                         "maxwell-pascal-volta")

    def test_turing_e_altre(self):
        self.assertEqual(hw.nvidia_generation("GA106 [GeForce RTX 3060]"),
                         "turing+")
        self.assertEqual(hw.nvidia_generation("NVIDIA GeForce GTX 1060"),
                         "maxwell-pascal-volta")
        self.assertEqual(hw.nvidia_generation("NVIDIA Quadro K620"),
                         "sconosciuta")


class VulkanFromDevices(unittest.TestCase):
    def test_icd_presente_ma_nessun_device_non_e_pronto(self):
        # Regressione audit D §1.3: ICD NVIDIA installato senza modulo
        # kernel enumerava zero device ma risultava «hardware».
        with tempfile.TemporaryDirectory() as td:
            icd = Path(td)
            (icd / "nvidia_icd.json").write_text(json.dumps(
                {"ICD": {"library_path": "libGLX_nvidia.so.0"}}))
            st = hw.vulkan_status(icd, run=fake_run(vulkaninfo=VK_NONE),
                                  which=WHICH)
        self.assertEqual(st["level"], "assente")
        self.assertEqual(st["source"], "device")
        self.assertIn("nessun device rilevato", st["text"])

    def test_solo_cpu_software(self):
        vk = ("GPU0:\n\tdeviceType = PHYSICAL_DEVICE_TYPE_CPU\n"
              "\tdeviceName = llvmpipe (LLVM 20.1.0, 256 bits)\n")
        st = hw.vulkan_status(Path("/inesistente"),
                              run=fake_run(vulkaninfo=vk), which=WHICH)
        self.assertEqual(st["level"], "software")

    def test_senza_vulkaninfo_non_verificato(self):
        with tempfile.TemporaryDirectory() as td:
            icd = Path(td)
            (icd / "intel_icd.x86_64.json").write_text(json.dumps(
                {"ICD": {"library_path": "/usr/lib/libvulkan_intel.so"}}))
            st = hw.vulkan_status(icd, which=lambda n: None)
        self.assertEqual(st["level"], "non-verificato")
        self.assertIn("non riesco a verificare", st["text"])

    def test_parse_summary(self):
        devices = hw.parse_vulkaninfo_summary(VK_INTEL_ONLY)
        self.assertEqual([d["name"] for d in devices],
                         ["Intel(R) HD Graphics 520 (SKL GT2)",
                          "llvmpipe (LLVM 20.1.0, 256 bits)"])


class GpuReport(unittest.TestCase):
    def test_920mx_mai_driver_opzionale(self):
        # Ibrido: iGPU Intel con Vulkan hardware, 920MX senza device.
        # Il messaggio deve essere quello nouveau/NVK, mai «installa
        # il driver NVIDIA opzionale» (su Maxwell non esiste).
        report = hw.gpu_report(run=fake_run(), which=WHICH,
                               icd_dir=Path("/inesistente"))
        self.assertEqual(report["vulkan"]["level"], "hardware")
        self.assertEqual(report["gpus"][0]["vulkan_device"],
                         "Intel(R) HD Graphics 520 (SKL GT2)")
        self.assertIsNone(report["gpus"][1]["vulkan_device"])
        self.assertEqual(report["gpus"][1]["generazione"],
                         "maxwell-pascal-volta")
        joined = " ".join(report["notes"])
        self.assertIn("non la supporta", joined)
        self.assertIn("nouveau", joined)
        self.assertNotIn("serve il driver NVIDIA opzionale", joined)

    def test_turing_senza_device_avvisa_anche_con_igpu_ok(self):
        lspci = LSPCI_920MX.replace(
            "GM108M [GeForce 920MX] [10de:134d]",
            "GA106M [GeForce RTX 3060 Mobile] [10de:2560]")
        report = hw.gpu_report(run=fake_run(lspci=lspci), which=WHICH,
                               icd_dir=Path("/inesistente"))
        self.assertEqual(report["vulkan"]["level"], "hardware")
        self.assertTrue(any("serve il driver NVIDIA opzionale" in n
                            for n in report["notes"]))

    def test_sys_drm_nvidia_generazione_sconosciuta(self):
        with tempfile.TemporaryDirectory() as td:
            dev = Path(td) / "card1" / "device"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text("0x10de\n")
            (dev / "device").write_text("0x134d\n")
            gpus = hw.parse_sys_drm(Path(td))
        self.assertEqual(gpus[0]["generazione"], "sconosciuta")


if __name__ == "__main__":
    unittest.main()
