#!/usr/bin/env python3
"""Run FRAME LOOPS in the linked image and compare its exits with stock."""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    out = ROOT / "out"
    image = out / "mainos_bus.bin"
    name, digest = (out / "mainos_bus.remix").read_text().split()
    if name != sys.argv[1] or hashlib.sha256(image.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"Expected the current image of {sys.argv[1]}, rebuild it with make bus")
    build = out / "emu"
    subprocess.run(["cmake", "-S", ROOT / "tools/emu/ot_emu", "-B", build], check=True)
    subprocess.run(["cmake", "--build", build, "--target", "ot_frame_loops_test", "-j6"], check=True)
    layout = json.loads((out / "platform/layout.json").read_text())
    subprocess.run([build / "ot_frame_loops_test", out / "raw/section_3_MAIN_OS.bin",
                    image, out / "platform/runtime.raw", f'{layout["base"]:x}'], check=True)


if __name__ == "__main__":
    main()
