#!/usr/bin/env python3
"""FORM PROBE under dsp_host: the instrument, its decoder, and the manual's model against the emulator.

dsp_host is an emulator, so a pass here says nothing about the chip. It proves
that every rung runs and reports on both payloads, at any split of the block and from
dirty memory, that the control with the wrong answer is caught, that nothing
outside the probe's own memory is written, and that the model (written from the
manual) and the emulator agree on every register, pointer and memory word.

They disagree on two condition codes, listed here so that a third shows:
  S   the emulator does not set it when a whole accumulator is moved
      (DSP56300FM 13, MOVE: S by the standard definition)
  V   nor V, and so L, when a MAC or RND passes 56 bits (13: V by the standard
      definition)
A capture, a stopped core and a wrong image are tools/verify/tests/test_formprobe.py's.
"""
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules/formprobe"))
import dsp_forms  # noqa: E402
import decode  # noqa: E402
import gen_formprobe as gen  # noqa: E402
import send_probe  # noqa: E402
from forms import RUNGS, VECTORS  # noqa: E402
from remix import registry  # noqa: E402

MOD = registry.by_name("formprobe")
MEM = {p: f"out/dsp/_audition_formprobe_{p}.mem" for p in "AB"}
HOST = "vendor/dsp56300/build/source/dsp_host/dsp_host"
PASS_FRAMES = len(RUNGS) * (gen.ANNOUNCE + (len(VECTORS) - 1) * gen.BETWEEN + len(VECTORS) * (gen.RESULT + 1)) + gen.DONE
TMP = ROOT / "out/_formprobe"
TMP.mkdir(parents=True, exist_ok=True)
fails = 0


def check(label, ok, detail=""):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{'  ' + detail if detail else ''}")
    fails += 0 if ok else 1


check("formprobe.asm is what gen_formprobe.py writes", (ROOT / "modules/formprobe/formprobe.asm").read_text() == gen.source())
wrong = []
for r in RUNGS:
    w, err = dsp_forms.assemble_text("        " + r.asm + "\n")
    got = [f.rsplit("  [", 1)[0] for f in dsp_forms.disassemble(w, "800")] if w else [str(err)]
    want = dsp_forms.form(r.asm, 1).rsplit("  [", 1)[0]
    if got != [want]:
        wrong.append(f"{r.asm} -> {got}")
check("every form disassembles to itself (trap-asm)", not wrong, "; ".join(wrong))

for m in MEM.values():
    pathlib.Path(m).unlink(missing_ok=True)
subprocess.run([sys.executable, "tools/remix/audition.py", "formprobe", "out/dry/drums_110.wav"], capture_output=True)
if not all(pathlib.Path(m).exists() for m in MEM.values()):
    sys.exit("no dump: python3 tools/remix/audition.py formprobe out/dry/drums_110.wav")
(TMP / "in.raw").write_bytes(b"\0" * (4 * 2 * 16 * 16))


def run(go=1, pay="A", blocks=PASS_FRAMES + 200, r7="1", alloc="0", split=0, dirty=0):
    init, proc = send_probe.entry_points(MEM[pay], MOD.menu.fx2_id)
    cmd = [HOST, "-mem", MEM["A"], *(["-memB", MEM["B"], "-core", "1"] if pay == "B" else []),
           "-init", f"{init:x}", "-proc", f"{proc:x}", "-inst", "1", "-r7", r7, "-alloc", alloc, "-inmask", "1",
           "-frames", "16", "-blocks", str(blocks), "-in", str(TMP / "in.raw"), "-out", str(TMP / "out.raw"),
           "-params", f"{go}," + ",".join(["0"] * 11), *(["-split", str(split)] if split else []),
           *(["-dirty", str(dirty)] if dirty else []), "-guard"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"dsp_host failed:\n{r.stdout}\n{r.stderr}")
    return decode.load(TMP / "out.raw"), r.stdout


audio, _ = run(go=0, blocks=300)
L, R = audio[:, 0], audio[:, 1]
check("GO off: the idle word, from the first sample", (decode.words(L, R, 0, False) == (0x2A << 24 | gen.IMAGE)).all())
audio, _ = run(alloc="1", r7="2", blocks=300)
check("on an FX2 slot it passes the track and writes nothing", not audio.any())

for label, kw in (("payload A", {}), ("payload B", dict(pay="B")), ("a block split at 5, dirty memory", dict(split=5, dirty=7)),
                  ("another track", dict(r7="4", alloc="2"))):
    audio, text = run(**kw)
    L, R, pair, inv, _ = decode.find(audio)
    results, marks = decode.read(L, R, inv)
    rows, stop = decode.report(results, marks, len(L))
    have = {(k, v) for _a, k, v, _p, _d in results}
    check(f"{label}: all {len(RUNGS)} rungs with all {len(VECTORS)} vectors report", len(have) == len(RUNGS) * len(VECTORS) and stop is None,
          f"{len(have)} results")
    check(f"{label}: the wrong answer is caught", [r["verdict"] for r in rows if RUNGS[r["rung"]].wrong] == ["CAUGHT"])
    bad, known = [], {"S": 0, "V": 0}
    for r in rows:
        if RUNGS[r["rung"]].wrong:
            continue
        if r["verdict"] not in ("PASS", "FLAGS"):
            bad.append(f"{r['asm']}: {r['verdict']} {r['detail'][:1]}")
        for t in r["tests"]:
            miss = t["expected"]["ccr"] & ~t["actual"]["ccr"]
            extra = t["actual"]["ccr"] & ~t["expected"]["ccr"]
            allow = 0x80 | (0x42 if r["asm"].startswith(("mac", "rnd")) else 0)
            if extra or miss & ~allow:
                bad.append(f"{r['asm']} {t['vector']}: ccr {decode.ccr_text(t['actual']['ccr'])} want {decode.ccr_text(t['expected']['ccr'])}")
            known["S"] += bool(miss & 0x80)
            known["V"] += bool(miss & 0x02)
    check(f"{label}: the emulator gives the manual's answer but for S and a MAC's V", not bad, "; ".join(bad[:3]))
    check(f"{label}: ... and those two do still differ (else drop them here)", all(known.values()), str(known))
    check(f"{label}: -guard clean", "guard clean" in text)

print("PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
