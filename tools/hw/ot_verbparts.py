#!/usr/bin/env python3
"""VERB PARTS and STOCK VERB PARTS on a unit: the card project `verify_verb_parts` builds under the port.

    .venv/bin/python3 tools/hw/ot_verbparts.py FRESH DEST [--back]

FRESH is a fresh project (`ot_matrix.py audit` finds nothing); DEST is written beside it and must not exist. Every Part
of every bank gets, on the FX2 of a few tracks, the other remix's reverbs (`verify_verb_parts.make_cases`, so the port
and the unit see one fixture): the stock ones for `octabam-verbs`, VERBERATION in each mode for `octabam` (`--back`).

On the unit: load DEST, open those tracks' FX2 pages and read the knobs against `--expect`; then, playing, cue B01
(bank B's Part 1, applied at the pattern change) and read them again.

    .venv/bin/python3 tools/hw/ot_verbparts.py --expect [--back]      # the knob values each track should show
"""
import argparse, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/hw"), str(ROOT / "tools/verify")]
import verify_verb_parts as V  # noqa: E402


def expect(cases):
    print("FX2 page 1 (6 knobs) / page 2 (6 knobs) after the load, every Part:")
    for t, (what, _, _, _, knobs) in sorted(cases.items()):
        print(f"  T{t}  {knobs[:6]} / {knobs[6:]}   {what}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fresh", nargs="?"); ap.add_argument("dest", nargs="?")
    ap.add_argument("--expect", action="store_true", help="print what each track should show, and stop")
    ap.add_argument("--back", action="store_true", help="for octabam: VERBERATION's Parts, not the stock reverbs'")
    a = ap.parse_args()
    cases = V.make_cases(a.back)
    if a.expect:
        return expect(cases)
    if not (a.fresh and a.dest):
        ap.error("FRESH and DEST, or --expect")
    src, dest = pathlib.Path(a.fresh).expanduser(), pathlib.Path(a.dest).expanduser()
    if dest.exists():
        sys.exit(f"{dest} exists; pick a new DEST")
    shutil.copytree(src, dest)
    import ot_project as otp
    for t, (_, fx, knobs, _, _) in cases.items():
        otp.set_fx(dest, "fx2", t, fx, page=knobs[:6], page2=knobs[6:], guard=False)
    print(f"wrote {dest}; on the unit compare with --expect")
    expect(cases)


if __name__ == "__main__":
    sys.exit(main() or 0)
