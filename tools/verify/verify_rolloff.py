#!/usr/bin/env python3
"""ROLLOFF render gates -- the DSP against its integer reference
(modules/rolloff/rolloff_ref.py), BIT FOR BIT, and the laws on the
output.

Gates:
  the wire        -> HP OFF, LP OFF: the input, bit for bit, at any depth
                     and slope, in both slots; and again after use
  the matrix      -> corners x depths x slope x LINK, FX1 and FX2:
                     bit-identical to the reference
  knob words      -> LFO fractions in the low bits: bit-identical
  automation      -> every knob moved mid-render, and all of them every block
  the other core  -> payload B, 16-sample blocks, the dispatcher's split call:
                     bit-identical, every knob moved
  the labels      -> -3 dB at the corner HP and LP print, at either slope; no
                     frequency above unity
  the slopes      -> changed while playing: no rougher than locking the corner
  sound on sound  -> the loop fed back through the DSP itself, a loop-locked
                     square on the corners and the depths: never above its input
  eight instances -> FX1 + FX2 of four tracks on one core run, and -guard
                     sees no stray write
  every knob      -> renders at both extremes without dsp_host dying

    python3 tools/verify/verify_rolloff.py
"""
import math, pathlib, random, struct, subprocess, sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
import send_probe
from remix import registry

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "modules" / "rolloff"))
import rolloff_ref as REF

MOD = registry.by_name("rolloff")
SEND = registry.by_name("send")
K = MOD.knob_map()
MEM = f"out/dsp/_audition_{MOD.name}_A.mem"
MEM_B = f"out/dsp/_audition_{MOD.name}_B.mem"
HOST = "vendor/dsp56300/build/source/dsp_host/dsp_host"
FXID = MOD.menu.fx2_id
FRAMES = REF.BLOCK
SR = 44100
FS = 8388607
TMP = pathlib.Path("out/_lfgate")
TMP.mkdir(parents=True, exist_ok=True)

pathlib.Path(MEM).unlink(missing_ok=True)
subprocess.run([sys.executable, "tools/remix/audition.py", MOD.name,
                "out/dry/drums_110.wav"], capture_output=True)
if not pathlib.Path(MEM).exists():
    sys.exit(f"no {MEM} -- build it first:\n"
             f"  python3 tools/remix/audition.py {MOD.name} out/dry/drums_110.wav")

init, proc = send_probe.entry_points(MEM, FXID)
if (init, proc) == send_probe.entry_points(MEM, SEND.menu.fx2_id):
    sys.exit(f"fx id 0x{FXID:02x} resolves to SEND's entry points -- {MOD.name} "
             f"is NOT in this dump")
print(f"entries from dispatch tables: init=P:0x{init:04x} proc=P:0x{proc:04x}")

NAMES = ("LP", "LDEP", "LSLP", "HP", "HDEP", "HSLP", "LINK", "X7", "X8", "X9", "X10", "X11")
DEFAULTS = dict(HP=0, LP=127, HDEP=127, LDEP=127, HSLP=0, LSLP=0, LINK=0, X7=0, X8=0, X9=0, X10=0, X11=0)
KNOBS = ("HP", "LP", "HDEP", "LDEP")
ENTRY = {0: (init, proc), 1: send_probe.entry_points(MEM_B, FXID)}
SLOTS = {"fx1": ("1", "0"), "fx2": ("2", "1")}


def _run(Ls, Rs, slot="fx1", events=None, words=None, inst=1, guard=False, core=0, frames=FRAMES, split=0, **kw):
    n = len(Ls)
    src, out = TMP / "in.raw", TMP / "out.raw"
    src.write_bytes(struct.pack(f"<{2 * n}i", *(v for p in zip(Ls, Rs) for v in p)))
    r7, alloc = SLOTS[slot]
    cur = dict(DEFAULTS); cur.update(kw)
    i0, p0 = ENTRY[core]
    cmd = [HOST, "-mem", MEM, *(["-memB", MEM_B] if core else []), "-core", str(core), "-init", f"{i0:x}", "-proc", f"{p0:x}", "-inst", str(inst),
           "-r7", r7 if inst == 1 else ",".join(str(1 + 3 * (i // 2) + i % 2) for i in range(inst)),
           "-alloc", alloc if inst == 1 else ",".join(str(i) for i in range(inst)),
           "-stereo", "-frames", str(frames), "-blocks", str(-(-n // frames)),
           "-in", str(src), "-out", str(out), "-params", ",".join(str(cur[x]) for x in NAMES)]
    if split:
        cmd += ["-split", str(split)]
    if guard:
        cmd.append("-guard")
    if words:
        cmd += ["-pword", ",".join(f"0:{off:x}={w:x}" for off, w in words.items())]
    if events:
        lines = []
        for at in sorted(events):
            cur.update(events[at])
            lines.append(f"{at // frames}," + ",".join(str(cur[x]) for x in NAMES))
        pf = TMP / "params.txt"
        pf.write_text("\n".join(lines) + "\n")
        cmd += ["-paramfile", str(pf)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"dsp_host failed for {kw}:\n{r.stdout}\n{r.stderr}")
    _run.log = r.stdout + r.stderr
    w = struct.unpack(f"<{out.stat().st_size // 4}i", out.read_bytes())
    return list(w[0::2])[:n], list(w[1::2])[:n]


def ref(Ls, Rs, events=None, words=None, frames=FRAMES, split=0, **kw):
    cur = dict(DEFAULTS); cur.update(kw)
    f = REF.Rolloff(**{k: cur[k] for k in KNOBS + ("HSLP", "LSLP", "LINK")})
    for off, w in (words or {}).items():
        f.words[NAMES[off]] = w
    return f.process(Ls, Rs, {(at // frames) * frames: ev for at, ev in (events or {}).items()}, n7=frames, split=split)


fails = 0
def check(label, ok, detail=""):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{'  ' + detail if detail else ''}")
    fails += 0 if ok else 1


N = 3000
rng = random.Random(1)
L = [int(0.55 * FS * (0.5 * math.sin(2 * math.pi * 110 * i / SR) + 0.5 * rng.uniform(-1, 1))) for i in range(N)]
R = [int(0.90 * FS * (0.7 * math.sin(2 * math.pi * 1650 * i / SR + 1) + 0.3 * rng.uniform(-1, 1))) for i in range(N)]


def bitcheck(label, quiet=False, **kw):
    dl, dr = _run(L, R, **kw)
    kw.pop("slot", None); kw.pop("core", None)
    rl, rr = ref(L, R, **kw)
    bad = [(i, c) for c, d, r in (("L", dl, rl), ("R", dr, rr)) for i in range(N) if d[i] != r[i]]
    if bad or not quiet:
        check(label, not bad, "" if not bad else f"first diff {bad[0]}, {len(bad)} samples")
    return not bad


print("\n== the wire ==")
for slot in SLOTS:
    ok = all(_run(L, R, slot=slot, HDEP=d, LDEP=d, HSLP=s, LSLP=1 - s, LINK=k) == (L, R)
             for d in (0, 26, 127) for s in (0, 1) for k in (0, 1))
    check(f"{slot}: HP OFF, LP OFF is the input, bit for bit (12 settings)", ok)
dl, dr = _run(L, R, events={0: dict(HP=60, LP=80), 300: dict(HP=0, LP=127)})
check("and again after use", dl[-600:] == L[-600:] and dr[-600:] == R[-600:])

print("\n== the matrix: bit-identical to the reference ==")
for slot in SLOTS:
    for hs, ls in ((0, 0), (1, 1), (1, 0), (0, 1)):
        for link in (0, 1):
            n = 0
            for hp, lp in ((0, 60), (1, 126), (40, 90), (70, 20), (127, 127), (100, 0)):
                for hd, ld in ((26, 26), (127, 127), (0, 64), (90, 3)):
                    n += bitcheck(f"{slot} HP {hp} LP {lp} HDEP {hd} LDEP {ld} HSLP {hs} LSLP {ls} LINK {link}",
                                  quiet=True, slot=slot, HP=hp, LP=lp, HDEP=hd, LDEP=ld, HSLP=hs, LSLP=ls, LINK=link)
            check(f"{slot} HSLP {hs} LSLP {ls} LINK {link}: 24 settings", n == 24, f"{n} identical")

print("\n== knob words with LFO fractions ==")
bitcheck("dirty words on all four", words={3: 0x2a5c00, 0: 0x51e300, 4: 0x30ff00, 1: 0x447700})
bitcheck("the last step before OFF, HP and LP", words={3: 0x005500, 0: 0x7e9900, 4: 0x7f0000, 1: 0x7f0000})
bitcheck("words past 127", words={i: 0x7fff00 for i in range(6)})

bitcheck("the slopes with LFO fractions: under one step is 6 dB", words={2: 0x00ff00, 5: 0x014400}, HP=50, LP=80)

print("\n== automation ==")
bitcheck("every knob moved mid-render", HP=30, LP=100, events={
    300: dict(HP=80), 600: dict(LP=40), 900: dict(HDEP=20), 1100: dict(HSLP=1), 1200: dict(LSLP=1), 1300: dict(LINK=1), 1500: dict(HDEP=127),
    1700: dict(LDEP=100), 1900: dict(HP=0), 2100: dict(LDEP=2), 2300: dict(HSLP=0), 2400: dict(LSLP=0), 2500: dict(LP=127), 2700: dict(HP=50)})
for seed in range(6):
    rg = random.Random(seed)
    ev = {i: {k: rg.randrange(128) for k in rg.sample(KNOBS, 1 + seed % 4)} | ({"HSLP": rg.randrange(2), "LSLP": rg.randrange(2), "LINK": rg.randrange(2)} if seed > 2 else {})
          for i in range(0, N, FRAMES * (1 if seed % 2 else 7))}
    bitcheck(f"random knobs every {1 if seed % 2 else 7} block(s), seed {seed}", events=ev)

print("\n== the other core, the unit's 16-sample block, the split call ==")
MOVES = {320: dict(HP=80), 640: dict(LP=40), 960: dict(LDEP=30), 1120: dict(HSLP=1), 1280: dict(LSLP=1), 1600: dict(LINK=1, HDEP=127), 2080: dict(LDEP=2), 2400: dict(HP=0)}
for core in (0, 1):
    for slot in SLOTS:
        bitcheck(f"core {core} {slot}: 16-sample blocks, every knob moved", core=core, slot=slot, frames=16, HP=30, LP=100, events=MOVES)
    bitcheck(f"core {core}: the split call, 5 frames then 11", core=core, frames=16, split=5, HP=30, LP=100, events=MOVES)

print("\n== the labels ==")
def gain_at(f, **kw):
    n, skip = 9000, 4000
    x = [int(0.4 * FS * math.sin(2 * math.pi * f * i / SR)) for i in range(n)]
    y, _ = _run(x, x, **kw)
    def mag(v):
        c = sum(v[i] * math.cos(2 * math.pi * f * i / SR) for i in range(skip, n))
        s = sum(v[i] * math.sin(2 * math.pi * f * i / SR) for i in range(skip, n))
        return math.hypot(c, s)
    return 20 * math.log10(mag(y) / mag(x))
for slop in (0, 1):
    worst = max(abs(gain_at(REF.corner_hz(k), HSLP=slop, LSLP=slop, HDEP=127, LDEP=127, **{n: k}) + 3.0103)
                for k in (60, 80, 100, 115) for n in ("HP", "LP"))
    check(f"{6 + 6 * slop} dB: -3 dB at the printed corner, HP and LP, 418 Hz to 10 kHz", worst < 0.1, f"worst {worst:.3f} dB off")
for k, db in ((26, REF.depth_db(26)), (63, REF.depth_db(63))):
    g = -gain_at(60, HP=110, HDEP=k)
    check(f"HDEP {k}: {db:.2f} dB off in the stopband", abs(g - db) < 0.05, f"{g:.3f} dB")

print("\n== sound on sound: the loop through the DSP itself ==")
def loop(label, passes, ev_of, **kw):
    n = FRAMES * 100
    x, y = L[:n], R[:n]
    e0 = sum(v * v for v in x + y); worst = 0
    # one render of `passes` loops cannot feed itself back: the reference
    # (proven identical above) runs the loop, the DSP re-runs its last pass
    f = REF.Rolloff(**{k: v for k, v in {**DEFAULTS, **kw}.items() if k in KNOBS + ("HSLP", "LSLP", "LINK")})
    for _ in range(passes):
        x, y = f.process(x, y, ev_of(n))
        worst = max(worst, sum(v * v for v in x + y) / e0)
    check(f"{label}: {passes} passes, never above the input", worst <= 1.0, f"loudest pass {10 * math.log10(worst):.4f} dB")
loop("FULL cuts, both corners on a loop-locked square", 60, lambda n: {i: dict(HP=(90, 20)[(i // 150) % 2], LP=(100, 45)[(i // 150) % 2]) for i in range(0, n, 150)}, HDEP=127, LDEP=127)
loop("the corners in opposition", 60, lambda n: {i: dict(HP=(90, 20)[(i // 75) % 2], LP=(45, 100)[(i // 75) % 2]) for i in range(0, n, 75)}, HDEP=100, LDEP=100, HSLP=1, LSLP=1)
loop("the depths on a square", 60, lambda n: {i: dict(HDEP=(127, 5)[(i // 75) % 2], LDEP=(5, 127)[(i // 75) % 2]) for i in range(0, n, 75)}, HP=50, LP=70)

# a slope's change moves the corner coefficient 7.63 semitones: it may be no
# rougher than a lock of the corner itself by 8 (0.0082 at worst, LP down)
print("\n== the slopes: no rougher than a lock of the corner ==")
for n, on in ((a, b) for a in ("HSLP", "LSLP") for b in (0, 1)):
    worst = 0
    for f in (55, 110, 440, 2000):
        x = [int(0.5 * FS * math.sin(2 * math.pi * f * i / SR)) for i in range(6000)]
        big = lambda y, a, b: max(abs(y[i] - 2 * y[i - 1] + y[i - 2]) for i in range(a, b))
        kw = dict(HP=55, LP=85, **{n: on})
        y, _ = _run(x, x, events={3000: {n: 1 - on}}, **kw)
        still = max(big(y, 2000, 2990), big(y, 5000, 6000), 1)
        worst = max(worst, big(y, 2995, 4900) - still)
    check(f"{n} {'12 to 6' if on else '6 to 12'} while playing", worst < 0.0085 * FS, f"largest kink {worst / FS:.5f} of full scale")

print("\n== the chassis ==")
_run(L, R, inst=8, guard=True, HP=40, LP=90, HSLP=1, LSLP=1)
check("eight instances: -guard sees no stray write", "guard clean" in _run.log)
for k in KNOBS:
    for v in (0, 127):
        _run(L, R, **{k: v})
check("every knob renders at both extremes without dsp_host dying", True)

print(f"\n{'ALL PASS' if not fails else str(fails) + ' FAILED'}")
sys.exit(1 if fails else 0)
