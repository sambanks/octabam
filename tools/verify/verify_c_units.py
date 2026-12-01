#!/usr/bin/env python3
"""Every C module's checked-in unit is its generator's output.

A ColdFire module written in C (CHORDS FACTORY, FREE LOOP, DRUMMER, PAGES,
MACHINES) links a GNU-as unit that its `generate.py` compiles from the C
with tools/build/c_unit.py. The build links the checked-in `.s`, not the C:
an edit to the C, to a generator or to c_unit.py that is not regenerated
would ship the old code. This gate runs each generator's `--check`, which
compiles the C again, repeats c_unit's refusals (a stray call, a library
call, `.bss`) and fails when the result differs from the checked-in unit.

The generators are found, not listed: every `modules/*/generate.py` that
calls `c_unit.main`. Each C module declares this gate; it runs once.

Needs m68k-elf-gcc. Reads no firmware.
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gatekit  # noqa: E402

GATE = gatekit.Gate()


def generators():
    return sorted(p for p in (ROOT / "modules").glob("*/generate.py") if "c_unit.main(" in p.read_text())


def main():
    found = generators()
    GATE.check("C modules found", found, f"{len(found)} generators")
    for gen in found:
        r = subprocess.run([sys.executable, str(gen), "--check"], cwd=gen.parent,
                           capture_output=True, text=True)
        said = (r.stdout + r.stderr).strip().splitlines()
        GATE.check(f"{gen.parent.name}: unit matches its C", r.returncode == 0, said[-1] if said else "")
    sys.exit(GATE.exit_code())


if __name__ == "__main__":
    main()
