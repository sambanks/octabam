#!/usr/bin/env python3
"""Compare the linked interpolation loop with stock on the ColdFire port."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    build = ROOT / "out/emu"
    if not (build / "CMakeCache.txt").exists():
        subprocess.run(["cmake", "-S", ROOT / "tools/emu/ot_emu", "-B", build], check=True)
    subprocess.run(["cmake", "--build", build, "--target", "ot_slide_rest_test", "-j6"], check=True)
    layout = json.loads((ROOT / "out/platform/layout.json").read_text())
    subprocess.run([build / "ot_slide_rest_test", ROOT / "out/raw/section_3_MAIN_OS.bin",
                    ROOT / "out/mainos_bus.bin", ROOT / "out/platform/runtime.raw",
                    f'{layout["base"]:x}'], check=True)


if __name__ == "__main__":
    main()
