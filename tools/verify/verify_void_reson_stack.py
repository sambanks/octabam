#!/usr/bin/env python3
"""Dense VOID + RESONATOR stacks need RESONATOR at priority 17 (VOID at 18).

When both modules are in the carrying remix, refuse a RESONATOR placement
failure from the last bus build log. Runs on void-reson and any remix that
lists both (for example personal cx-vres builds).
"""

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from remix import registry  # noqa: E402

REMIX = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX") or ""
if not REMIX:
    print("  [SKIP] verify_void_reson_stack: no REMIX")
    sys.exit(0)

rem = registry.remix(REMIX)
mods = set(rem.modules)
if not {"VOID", "RESONATOR"}.issubset(mods):
    print("  [SKIP] verify_void_reson_stack: remix does not carry VOID + RESONATOR")
    sys.exit(0)

res = registry.by_name("resonator")
void = registry.by_name("void")
assert res.dsp.priority == 17, (
    f"RESONATOR priority is {res.dsp.priority}; 17 is required beside VOID (priority {void.dsp.priority})"
)
assert void.dsp.priority == 18, f"VOID priority is {void.dsp.priority}; expected 18 after RESONATOR"

if REMIX != "void-reson":
    print("  [SKIP] verify_void_reson_stack: priorities checked; build oracle is REMIX=void-reson")
    sys.exit(0)

proc = subprocess.run(
    [sys.executable, "tools/build/build_bus.py"],
    cwd=ROOT,
    env={**os.environ, "REMIX": "void-reson", "BUILD": os.environ.get("BUILD", "t")},
    capture_output=True,
    text=True,
)
out = proc.stdout + proc.stderr
if proc.returncode != 0:
    sys.exit(out)
if "RESONATOR does not fit" in out:
    sys.exit("RESONATOR did not place beside VOID; check harvest and priority 17")
if "  VOID          P:" not in out and " VOID          P:" not in out:
    sys.exit("VOID missing from void-reson DSP layout")
if "  RESONATOR     P:" not in out and " RESONATOR     P:" not in out:
    sys.exit("RESONATOR missing from void-reson DSP layout")

print("verify_void_reson_stack: PASS")