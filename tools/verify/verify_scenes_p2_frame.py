#!/usr/bin/env python3
"""Run SCENES P2's frame pass in the linked image and compare it with its formula.

2,048 frames on the ColdFire port: random Parts, scenes, crossfader positions
and scene mutes, every byte of the frame's memory compared.
"""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/build")]
import idspace                          # noqa: E402
from remix import registry              # noqa: E402


def main():
    out = ROOT / "out"
    image = out / "mainos_bus.bin"
    name, digest = (out / "mainos_bus.remix").read_text().split()
    if name != sys.argv[1] or hashlib.sha256(image.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"Expected the current image of {sys.argv[1]}, rebuild it with make bus")
    build = out / "emu"
    subprocess.run(["cmake", "-S", ROOT / "tools/emu/ot_emu", "-B", build], check=True)
    subprocess.run(["cmake", "--build", build, "--target", "ot_scenes_p2_test", "-j6"], check=True)
    layout = json.loads((out / "platform/layout.json").read_text())
    desc2 = idspace.fx2_ids(registry.remix(name))
    subprocess.run([build / "ot_scenes_p2_test", image, out / "platform/runtime.raw",
                    f'{layout["base"]:x}', f"{desc2:x}"], check=True)


if __name__ == "__main__":
    main()
