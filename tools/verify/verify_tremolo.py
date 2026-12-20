#!/usr/bin/env python3
"""TREMOLO render gates -- the DSP against its integer reference
(modules/tremolo/tremolo_ref.py), BIT FOR BIT, and the laws on the output.

Gates:
  DEP 0           -> the dry, bit for bit, in every shape and sync mode
  the matrix      -> every shape x WID x SKEW x DEP x SLEW, FX1 and FX2
                     instances, a stereo signal: bit-identical to the reference
  knob words      -> LFO fractions in the low bits (dirty words): bit-identical
  automation      -> DEP, SHP, WID, SKEW and SYNC moved mid-render: bit-
                     identical, and no output step above the signal's own
                     (the 2 ms edge)
  SPH             -> every shape at three offsets, FX1 and FX2, a dirty
                     word, and moved mid-render: bit-identical
  TRIG, CTRG      -> the voice word's trig bit (r6+$18 on FX1, r6+$12 on
                     FX2) held set: bit-identical, the phase held at the
                     peak; the bit at the other slot's offset ignored;
                     CTRG at the tempo's division, ignoring the position;
                     SPH 64 held at a trig is the trough (silence); RND
                     draws a fresh level on every trig
  CLK             -> every division at its first SPD, sorted by period;
                     the published position moved: bit-identical; the tempo
                     read from r6+$19 on FX1 and r6+$13 on FX2
  auto-pan        -> WID 127, DEP 127: L^2 + R^2 within 0.15 dB of the input
                     on SINE, TRI, SQR and RND
  the rate        -> SPD's law measured on a square's edges
  eight instances -> FX1 + FX2 of four tracks on one core run, and -guard
                     sees no stray write
  every knob      -> renders at both extremes without dsp_host dying

    python3 tools/verify/verify_tremolo.py
"""
import math, pathlib, re, struct, subprocess, sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
import send_probe
from remix import registry

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "modules" / "tremolo"))
import tremolo_ref as REF

MOD = registry.by_name("tremolo")
SEND = registry.by_name("send")
K = MOD.knob_map()
MEM = f"out/dsp/_audition_{MOD.name}_A.mem"
HOST = "vendor/dsp56300/build/source/dsp_host/dsp_host"
FXID = MOD.menu.fx2_id
FRAMES = REF.BLOCK
SR = 44100
FS = 8388607
TMP = pathlib.Path("out/_tmgate")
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

NAMES = ("SPD", "DEP", "SLEW", "WID", "SKEW", "SPH", "SHP", "POSA", "SYNC", "POSB", "X10", "POSC")
DEFAULTS = dict(SPD=80, DEP=96, SLEW=0, WID=0, SKEW=64, SPH=0, SHP=0, POSA=0, SYNC=0,
                POSB=0, X10=0, POSC=0)
KNOBS = ("SPD", "DEP", "SLEW", "WID", "SKEW", "SPH")


def posof(c):
    """the position the three page-2 bytes carry: bits 22-16, 15-9, 8-2"""
    return ((c["POSA"] & 0x7F) << 16) | ((c["POSB"] & 0x7F) << 9) | ((c["POSC"] & 0x7F) << 2)
SLOTS = {"fx1": ("1", "0", 0x6100, 0x19, 0x18), "fx2": ("2", "1", 0x6200, 0x13, 0x12)}
TRIGBIT = 0x008000


def pvec(kv):
    return [kv[n] for n in NAMES]


def _run(Ls, Rs, slot="fx1", events=None, tempo=None, words=None, inst=1, guard=False, **kw):
    """events: {sample: {name: value}} applied from the block containing it;
    words: {offset: raw word} (e.g. dirty knob words), static."""
    n = len(Ls)
    src = TMP / "tm_in.raw"
    inter = []
    for i in range(n):
        inter.append(Ls[i]); inter.append(Rs[i])
    src.write_bytes(b"".join(struct.pack("<i", m) for m in inter))
    out = TMP / "tm_out.raw"
    r7, alloc, _, toff, _ = SLOTS[slot]
    cur = dict(DEFAULTS); cur.update(kw)
    cmd = [HOST, "-mem", MEM, "-init", f"{init:x}", "-proc", f"{proc:x}",
           "-inst", str(inst), "-r7", r7 if inst == 1 else ",".join(str(1 + 3 * (i // 2) + i % 2) for i in range(inst)),
           "-alloc", alloc if inst == 1 else ",".join(str(i) for i in range(inst)),
           "-stereo", "-frames", str(FRAMES), "-blocks", str(-(-n // FRAMES)),
           "-in", str(src), "-out", str(out),
           "-params", ",".join(str(x) for x in pvec(cur))]
    if guard:
        cmd.append("-guard")
    pw = []
    if tempo:
        pw.append((toff, ((tempo * 24) & 0xFFFF) << 8))
    for off, w in (words or {}).items():
        pw.append((off, w))
    if pw:
        cmd += ["-pword", ",".join(f"{i}:{off:x}={w:x}" for i in range(inst) for off, w in pw)]
    if events:
        lines = []
        for at in sorted(events):
            cur.update(events[at])
            lines.append(f"{at // FRAMES}," + ",".join(str(x) for x in pvec(cur)))
        pf = TMP / "tm_params.txt"
        pf.write_text("\n".join(lines) + "\n")
        cmd += ["-paramfile", str(pf)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"dsp_host failed for {kw}:\n{r.stdout}\n{r.stderr}")
    _run.log = r.stdout + r.stderr
    d = out.read_bytes()
    w = struct.unpack(f"<{len(d)//4}i", d)
    return list(w[0::2])[:n], list(w[1::2])[:n]


def ref(Ls, Rs, slot="fx1", events=None, tempo=None, words=None, trig=False, **kw):
    cur = dict(DEFAULTS); cur.update(kw)
    t = REF.Tremolo(SPD=cur["SPD"], DEP=cur["DEP"], SLEW=cur["SLEW"], WID=cur["WID"],
                    SKEW=cur["SKEW"], SPH=cur["SPH"], SHP=cur["SHP"], SYNC=cur["SYNC"],
                    seed=REF.lfsr_seed(SLOTS[slot][2]))
    t.tempo24 = (tempo * 24) if tempo else 0
    for off, w in (words or {}).items():
        if off < 6:
            t.words[KNOBS[off]] = w
    t.trig = trig

    def publish(c):
        t.pos = posof(c)

    publish(cur)
    changes = {}
    for at in sorted(events or {}):
        cur.update(events[at])
        ch = {k: v for k, v in events[at].items() if k in KNOBS + ("SHP", "SYNC")}
        ch["pos"] = posof(cur)
        changes[(at // FRAMES) * FRAMES] = ch
    return t.process(Ls, Rs, changes)


fails = 0
def check(label, ok, detail=""):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{'  ' + detail if detail else ''}")
    fails += 0 if ok else 1


def same(a, b):
    """(identical, first differing index or None, max abs difference)"""
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    return (not diff, diff[0] if diff else None, max((abs(a[i] - b[i]) for i in diff), default=0))


def signal(n):
    """a stereo signal with different L and R: a chord-ish sum, R a fifth up"""
    L = [int(0.45 * FS * (0.6 * math.sin(2 * math.pi * 220 * i / SR) + 0.4 * math.sin(2 * math.pi * 331 * i / SR))) for i in range(n)]
    R = [int(0.45 * FS * (0.6 * math.sin(2 * math.pi * 330 * i / SR + 1) - 0.4 * math.sin(2 * math.pi * 497 * i / SR))) for i in range(n)]
    return L, R


N = 6000
L, R = signal(N)


def bitcheck(label, events=None, slot="fx1", tempo=None, words=None, **kw):
    dl, dr = _run(L, R, slot=slot, events=events, tempo=tempo, words=words, **kw)
    rl, rr = ref(L, R, slot=slot, events=events, tempo=tempo, words=words, **kw)
    okl, il, ml = same(dl, rl)
    okr, ir, mr = same(dr, rr)
    check(label, okl and okr,
          "" if okl and okr else f"first diff L@{il} R@{ir}, max {max(ml, mr)} LSB")
    return dl, dr


print("\n== DEP 0: the dry ==")
for shp in range(4):
    for sync in range(4):
        dl, dr = _run(L, R, DEP=0, SHP=shp, SYNC=sync, WID=127, SKEW=10, SPH=40, tempo=120)
        check(f"DEP 0, SHP {shp}, SYNC {sync}: bit-identical to the input", dl == L and dr == R)

print("\n== the matrix: bit-identical to the reference ==")
for slot in ("fx1", "fx2"):
    for shp in range(4):
        for wid in (0, 64, 127):
            for skew in (8, 64, 120):
                for dep, slew, spd in ((127, 0, 110), (64, 64, 70)):
                    bitcheck(f"{slot} SHP {shp} WID {wid} SKEW {skew} DEP {dep} SLEW {slew} SPD {spd}",
                             slot=slot, SHP=shp, WID=wid, SKEW=skew, DEP=dep, SLEW=slew, SPD=spd)

print("\n== knob words with LFO fractions ==")
bitcheck("dirty SPD/DEP/WID/SKEW words (SINE)",
         words={0: 0x5a3c00, 1: 0x6e8f00, 3: 0x2b7700, 4: 0x31c500}, SHP=0)
bitcheck("dirty SPD/DEP/WID/SKEW words (TRI)",
         words={0: 0x6f1200, 1: 0x7fff00, 3: 0x7fff00, 4: 0x7fff00}, SHP=1)
bitcheck("dirty SKEW at the bottom (TRI)", words={4: 0x00ff00}, SHP=1, DEP=127)

print("\n== automation ==")
ev = {600: {"DEP": 0}, 1500: {"DEP": 127}, 2000: {"SPH": 64}, 2400: {"SHP": 2}, 2800: {"SPH": 5},
      3300: {"WID": 127}, 3900: {"SKEW": 10}, 4500: {"SHP": 3}, 4800: {"SPH": 100}, 5100: {"SYNC": 2},
      5600: {"SYNC": 3}}
dl, dr = bitcheck("DEP, SPH, SHP, WID, SKEW and SYNC moved mid-render", events=ev, tempo=133, SPD=100)
one = [FS // 2] * N
dl, dr = _run(one, one, events=ev, tempo=133, SPD=100)
step = max(abs(dl[i] - dl[i - 1]) for i in range(1, N))
# the steepest a 2 ms edge can be: the law's slope (pi/2) over a full swing
# of u in 88.2 samples, walked a 16th of the way a sample over 15-sample blocks
bound = (FS // 2) * (math.pi / 2) / 88.2 * 16 / 15 * 1.05
check("a constant input: no output step over a 2 ms edge's (no click)", step <= bound,
      f"largest step {step / FS:.5f} of full scale")

print("\n== SPH ==")
for slot in ("fx1", "fx2"):
    for shp in range(4):
        for sph in (32, 64, 100):
            bitcheck(f"{slot} SHP {shp} SPH {sph} (WID 64, SKEW 40): bit-identical", slot=slot,
                     SHP=shp, SPH=sph, WID=64, SKEW=40, DEP=127, SPD=105)
bitcheck("a dirty SPH word (SINE)", words={5: 0x47a300}, SHP=0, DEP=127, SPD=100)

print("\n== TRIG ==")
for slot in ("fx1", "fx2"):
    toff, other = SLOTS[slot][4], SLOTS["fx2" if slot == "fx1" else "fx1"][4]
    dl, dr = _run(L, R, slot=slot, SYNC=1, SPD=60, DEP=127, words={toff: TRIGBIT})
    rl, rr = ref(L, R, slot=slot, SYNC=1, SPD=60, DEP=127, trig=True)
    check(f"{slot}: the trig bit held at r6+${toff:x}: bit-identical to the reference", dl == rl and dr == rr)
    dl1, _ = _run(one, one, slot=slot, SYNC=1, SPD=60, DEP=127, words={toff: TRIGBIT})
    check(f"{slot}: a trig every block holds the level at the peak", min(dl1[3 * FRAMES:]) > 0.999 * (FS // 2),
          f"lowest {min(dl1[3 * FRAMES:]) / (FS // 2):.4f}")
    dl2, _ = _run(one, one, slot=slot, SYNC=1, SPD=60, DEP=127, words={other: TRIGBIT})
    rl2, _ = ref(one, one, slot=slot, SYNC=1, SPD=60, DEP=127)
    check(f"{slot}: the bit at the other slot's offset (r6+${other:x}) is ignored", dl2 == rl2)
    dl4, _ = _run(one, one, slot=slot, SYNC=1, SPD=60, DEP=127, SPH=64, words={toff: TRIGBIT})
    rl4, _ = ref(one, one, slot=slot, SYNC=1, SPD=60, DEP=127, SPH=64, trig=True)
    check(f"{slot}: SPH 64 and a trig every block: bit-identical, held at the trough (silence)",
          dl4 == rl4 and max(abs(v) for v in dl4[6 * FRAMES:]) < 0.002 * (FS // 2),
          f"loudest {max(abs(v) for v in dl4[6 * FRAMES:]) / (FS // 2):.4f}")
    for sync in (1, 3):
        dl5, dr5 = _run(one, one, slot=slot, SYNC=sync, SHP=3, SPD=20, DEP=127, WID=64,
                        tempo=120, words={toff: TRIGBIT})
        rl5, rr5 = ref(one, one, slot=slot, SYNC=sync, SHP=3, SPD=20, DEP=127, WID=64,
                       tempo=120, trig=True)
        lv = {dl5[b * FRAMES - 1] for b in range(8, N // FRAMES)}
        check(f"{slot}: RND, SYNC {sync}, a trig every block: bit-identical, a fresh level each trig",
              dl5 == rl5 and dr5 == rr5 and len(lv) > 100, f"{len(lv)} distinct block levels")
    dl3, _ = _run(one, one, slot=slot, SYNC=0, SPD=60, DEP=127, words={toff: TRIGBIT})
    rl3, _ = ref(one, one, slot=slot, SYNC=0, SPD=60, DEP=127)
    check(f"{slot}: SYNC FREE ignores the bit", dl3 == rl3)

for slot in ("fx1", "fx2"):
    toff = SLOTS[slot][4]
    for spd in (50, 104):
        dl, dr = _run(L, R, slot=slot, SYNC=3, SPD=spd, DEP=127, tempo=133, words={toff: TRIGBIT})
        rl, rr = ref(L, R, slot=slot, SYNC=3, SPD=spd, DEP=127, tempo=133, trig=True)
        check(f"{slot}: CTRG SPD {spd}, the trig bit held: bit-identical", dl == rl and dr == rr)
        dl, dr = _run(L, R, slot=slot, SYNC=3, SPD=spd, DEP=127, tempo=133)
        rl, rr = ref(L, R, slot=slot, SYNC=3, SPD=spd, DEP=127, tempo=133)
        check(f"{slot}: CTRG SPD {spd}, no trig: the tempo's division, bit-identical", dl == rl and dr == rr)
    dl, dr = _run(L, R, slot=slot, SYNC=3, SPD=74, SPH=96, SHP=1, DEP=127, tempo=133, words={toff: TRIGBIT})
    rl, rr = ref(L, R, slot=slot, SYNC=3, SPD=74, SPH=96, SHP=1, DEP=127, tempo=133, trig=True)
    check(f"{slot}: CTRG with SPH 96, the trig bit held: bit-identical", dl == rl and dr == rr)
ev = {i: {"POSA": (i // 1500) & 0x7F, "POSB": (i // 15) & 0x7F, "POSC": (7 * i) & 0x7F} for i in range(0, N, 15)}
dl, dr = _run(L, R, events=ev, SYNC=3, SPD=76, DEP=127, tempo=120)
rl, rr = ref(L, R, SYNC=3, SPD=76, DEP=127, tempo=120)
check("CTRG ignores the published position (the same as with none)", dl == rl and dr == rr)

print("\n== CLK ==")
ev = {i: {"POSA": (i // 1500) & 0x7F, "POSB": (i // 15) & 0x7F, "POSC": (7 * i) & 0x7F} for i in range(0, N, 15)}
for slot in ("fx1", "fx2"):
    for spd in (0, 50, 76, 104, 127):
        bitcheck(f"{slot} CLK SPD {spd}, the position published every block", slot=slot,
                 events=ev, SYNC=2, SPD=spd, DEP=127, tempo=120)
    bitcheck(f"{slot} CLK with no publisher: tempo-rate free run", slot=slot, SYNC=2, SPD=76,
             DEP=127, tempo=97)
    for sph in (64, 120):
        bitcheck(f"{slot} CLK SPH {sph}, the position published every block", slot=slot,
                 events=ev, SYNC=2, SPD=76, SPH=sph, SHP=3 if sph == 120 else 0, WID=64, DEP=127, tempo=120)
# every division, at the first SPD that selects it: the rate rises with SPD
firsts = [next(k for k in range(128) if REF.div_index(k << 16) == j) for j in range(REF.NDIV)]
check("the divisions are sorted by period: M and the tempo increment rise with SPD",
      all(a < b for a, b in zip(REF.DIV_M, REF.DIV_M[1:]))
      and all(a < b for a, b in zip(REF.DIVK16, REF.DIVK16[1:])))
for j, k in enumerate(firsts):
    bitcheck(f"CLK {REF.DIV_NAMES[j]} (SPD {k}), the position published every block",
             events=ev, SYNC=2, SPD=k, DEP=127, tempo=120)
# the tempo word: FX1 at r6+$19, FX2 at r6+$13 -- a run that put the tempo
# only at the OTHER offset must differ (the read follows the slot)
a, _ = _run(one, one, slot="fx1", SYNC=2, SPD=76, DEP=127, words={0x13: (120 * 24) << 8})
b, _ = _run(one, one, slot="fx1", SYNC=2, SPD=76, DEP=127, tempo=120)
check("FX1 reads the tempo at r6+$19, not r6+$13", a != b)

print("\n== auto-pan: equal power ==")
for shp in range(4):
    dl, dr = _run(one, one, SHP=shp, WID=127, DEP=127, SPD=90)
    h = FS // 2
    p = [((dl[i] / h) ** 2 + (dr[i] / h) ** 2) for i in range(600, N)]
    worst = max(abs(10 * math.log10(max(x, 1e-9))) for x in p)
    check(f"SHP {shp}, WID 127, DEP 127: L^2 + R^2 within 0.15 dB of the input", worst < 0.15,
          f"worst {worst:.3f} dB")

print("\n== the rate ==")
for spd in (40, 80, 110):
    n = 3 * SR
    x = [FS // 2] * n
    dl, _ = _run(x, x, SHP=2, DEP=127, SPD=spd)
    edges = [i for i in range(1, n) if dl[i - 1] > FS // 4 >= dl[i]]
    hz = SR / ((edges[-1] - edges[0]) / (len(edges) - 1))
    check(f"SPD {spd}: {REF.spd_hz(spd):.3f} Hz by the law", abs(hz / REF.spd_hz(spd) - 1) < 0.005,
          f"measured {hz:.3f} Hz")

print("\n== eight instances on one core ==")
dl, dr = _run(L, R, inst=8, guard=True, SHP=3, WID=64, DEP=127, SPD=110)
check("eight instances run; -guard sees no stray write", "guard clean" in _run.log,
      _run.log.strip().splitlines()[-1][:90] if _run.log.strip() else "")

print("\n== every knob at both extremes ==")
for name in KNOBS:
    for v in (0, 127):
        _run(L[:900], R[:900], **{name: v}, SHP=1)
check("every knob renders at both extremes without dsp_host dying", True)

print("\nALL PASS" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
