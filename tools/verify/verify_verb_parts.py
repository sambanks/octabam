#!/usr/bin/env python3
"""VERB PARTS and STOCK VERB PARTS under the ColdFire port: a project saved with the other remix's reverbs opens on
this one's, in every bank, and nothing else in its Parts moves.

    OT_PROJECT=<dir> .venv/bin/python3 tools/verify/verify_verb_parts.py [REMIX]      (default octabam-verbs)

Every Part of every bank of a copy of the project gets, on FX2, a page of the other side's:
  VERB PARTS         T2 DARK REV, T4 SPRING REV, T3 PLATE REV; T5 VERBERATION's own page, untouched
  STOCK VERB PARTS   T2 HALL, T4 ROOM, T3 PLATE, T6 80S; T5 SPRING REV's own page, untouched
The port boots the image and loads the project. Each bank's working and saved Part 1 are dumped: every one must hold
what modules/verb-parts/convert.py says. `verify_part_moves` checks the conversion itself, on random pages.
What it cannot see: how near the two reverbs sound; the unit's own load timing.
"""
import argparse, os, pathlib, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = pathlib.Path(os.environ.get("VERB_PARTS_OUT", ROOT / "out/verb_parts"))
BANK0, BANK_STRIDE, PART_STRIDE = 0x40170F60, 0x9B340, 0x18B2     # bank 1's working Part 1 (0x400e21e0 + 0x8ed80)
SAVED = 0x9504A - 0x8ED80                                          # its saved Part 1, from the working one
P1, P2 = 0x12C, 0x304                                              # FX2 page 1 + t*24, page 2 + t*30 (PARAM_PAGES 5a)
FX2_ID = 0x08                                                      # + t: a track's FX2 id (PARTS.md 1)
FAILS = []

def check(what, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(what)


def fx2(blob, t):
    return list(blob[P1 + 24 * t:P1 + 24 * t + 6]), list(blob[P2 + 30 * t:P2 + 30 * t + 6])


def fx2id(blob, t):
    return blob[FX2_ID + t]


def make_cases(back):
    """{track (1-based): (what, id, twelve bytes, the id and bytes it must open with)}; `back`: STOCK VERB PARTS."""
    from remix import registry
    mods = registry.modules()
    man = registry._exec(ROOT / "modules/verb-parts-back/manifest.py", "verb_parts_back_gate")
    conv, modes = man.convert, man.modes()
    stock = [[p.default or 0 for p in mods[k].params][:12] for k in man.STOCK]
    vb = mods["VERBERATION"].menu.fx2_id
    cases = {}
    if back:
        for t, m, name, time in ((2, 2, "HALL", 90), (4, 0, "ROOM", 80), (3, 1, "PLATE", 60), (6, 3, "80S", 118)):
            knobs = list(modes[m]); knobs[0], knobs[5] = time, 50
            k, out = conv.back(knobs, modes, stock)
            cases[t] = (f"VERBERATION in {name} opens as {conv.KINDS[k]} REV", vb, knobs, 0x14 + k, out)
        cases[5] = ("SPRING REV's own page is untouched", 0x15, stock[1], 0x15, stock[1])
    else:
        for t, k, time in ((2, 2, 90), (4, 1, 40), (3, 0, 80)):
            knobs = list(stock[k]); knobs[0], knobs[5] = time, 50
            cases[t] = (f"{conv.KINDS[k]} REV opens as VERBERATION", 0x14 + k, knobs, vb,
                        conv.forward(k, knobs, [modes[m] for m in conv.MODE_OF]))
        own = list(modes[1]); own[0], own[9], own[10] = 7, 0, 0
        cases[5] = ("VERBERATION's own page is untouched", vb, own, vb, own)
    return cases


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default="octabam-verbs")
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--ms", type=int, default=4000)
    a = ap.parse_args()
    project = a.project or (pathlib.Path("~/.octabam_project").expanduser().read_text().strip()
                            if pathlib.Path("~/.octabam_project").expanduser().is_file() else "")
    if not project:
        print("  [SKIP] verify_verb_parts: no project (OT_PROJECT=<dir>, --project or ~/.octabam_project)"); return 0
    if not EMU.is_file():
        print("  [SKIP] verify_verb_parts: no port binary (make emu-cf)"); return 0
    from remix import registry
    sys.path.insert(0, str(ROOT / "tools/hw")); import ot_project as otp
    here = registry.remix(a.remix).modules
    if "VERB PARTS" not in here and "STOCK VERB PARTS" not in here:
        print(f"  [ -- ] verify_verb_parts: {a.remix} converts no reverb"); return 0
    back = "STOCK VERB PARTS" in here
    cases = make_cases(back)
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1", BUILD=os.environ.get("BUILD", "0"))
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_verb_parts: building {a.remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    copy = OUT / "project"
    shutil.rmtree(copy, ignore_errors=True)
    copy.mkdir(parents=True)
    for f in pathlib.Path(project).expanduser().iterdir():
        if f.is_file() and f.suffix.lower() in (".work", ".strd"):
            shutil.copy2(f, copy / f.name)
    for t, (_, fx, knobs, _, _) in cases.items():
        otp.set_fx(copy, "fx2", t, fx, page=knobs[:6], page2=knobs[6:], guard=False)
    card = OUT / "card.img"
    r = subprocess.run([str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(copy), "BRAINSET", "BRAINPRJ",
                        "--tree", str(OUT / "tree"), "--out", str(card)], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"verify_verb_parts: stage_card failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    (OUT / "run.script").write_text(f"{a.ms} quit\n")
    dumps = [(BANK0 + b * BANK_STRIDE + at, OUT / f"bank{b + 1:02d}{n}.bin") for b in range(16)
             for at, n in ((0, "w"), (SAVED, "s"))]
    cmd = [EMU, "--image", image, "--card", card, "--set", "BRAINSET", "--project", "BRAINPRJ", "--load-ms", "90000",
           "--mkii", "--live-script", OUT / "run.script",
           "--mem-dump", ";".join(f"{ad:#x},{PART_STRIDE}={f}" for ad, f in dumps)]
    with open(OUT / "run.txt", "w") as fh:
        rc = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode
    text = (OUT / "run.txt").read_text(errors="replace")
    if rc or "ended on quit" not in text:
        sys.exit(f"verify_verb_parts: the port run did not finish -- {OUT / 'run.txt'}")
    for t, (what, _, _, fx, knobs) in cases.items():
        bad = []
        for _, f in dumps:
            blob = f.read_bytes()
            got = fx2id(blob, t - 1), sum(fx2(blob, t - 1), [])
            if got != (fx, knobs):
                bad.append((f.stem, got))
        check(f"T{t}: {what}, in all 16 banks, working and saved ({knobs})", not bad, str(bad[:2]) if bad else "")
    print("PASS" if not FAILS else "FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
