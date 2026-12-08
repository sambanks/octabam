#!/usr/bin/env python3
"""VOID SCRAPE render gates against modules/void/void_ref.py.

  BAL0 FDBK0 DRV0 open -> bit-exact passthrough
  AM/DRV on noise (BAL127)   -> matches float ref
  BAL0 ignores DRV/FDBK -> dry immune
  WID0 mono / WID127 stereo  -> L==R vs L≠R; BAL0 ignores WID
  COLR closed vs open        -> audible difference on noise
  every dear knob            -> dsp_host survives
  manifest                   -> SRC=LFO|TRCK|AB|CD, EXT, no KEYBUS requirement
  SRC=TRCK                   -> this track opens the noise gate
  SRC=AB/CD                  -> physical input level opens the noise gate
  EXT                        -> blends selected input into BAL clean side
  two FX2 instances          -> both instances render

    python3 tools/verify/verify_void.py
"""
import importlib.util
import math
import os
import pathlib
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import toolpath  # noqa: E402,F401
import send_probe  # noqa: E402
from remix import registry  # noqa: E402
from remix.schema import Formatter  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
MOD = registry.by_name("void")
SEND = registry.by_name("send")
K = MOD.knob_map()
MEM = f"out/dsp/_audition_{MOD.name}_A.mem"
HOST = os.environ.get("DSP_HOST", "vendor/dsp56300/build/source/dsp_host/dsp_host")
FXID = MOD.menu.fx2_id
FRAMES = 15
TMP = pathlib.Path("out/_voidgate")
TMP.mkdir(parents=True, exist_ok=True)

_spec = importlib.util.spec_from_file_location(
    "void_ref", ROOT / "modules/void/void_ref.py")
REF = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(REF)
FS = int(REF.FS)

pathlib.Path(MEM).unlink(missing_ok=True)
dry = pathlib.Path("out/dry/drums_110.wav")
if not dry.exists():
    # overlap/shard trees may lack the curated dry set; a short silent wav
    # is enough for audition to dump the DSP payload.
    dry.parent.mkdir(parents=True, exist_ok=True)
    import wave
    with wave.open(str(dry), "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 2)
subprocess.run(
    [sys.executable, "tools/remix/audition.py", MOD.name, str(dry)],
    capture_output=True)
if not pathlib.Path(MEM).exists():
    sys.exit(f"no {MEM} -- audition failed for {MOD.name}")
init, proc = send_probe.entry_points(MEM, FXID)
if (init, proc) == send_probe.entry_points(MEM, SEND.menu.fx2_id):
    sys.exit(f"fx id 0x{FXID:02x} resolves to SEND -- {MOD.name} missing from dump")
print(f"entries: init=P:0x{init:04x} proc=P:0x{proc:04x}")

_probe = subprocess.run(
    [HOST, "-mem", MEM, "-init", f"{init:x}", "-proc", f"{proc:x}",
     "-inst", "1", "-frames", str(FRAMES), "-blocks", "1", "-xword", "37f70=0"],
    capture_output=True, text=True)
USE_XWORD = not (_probe.returncode == 2 and "unknown option" in (_probe.stderr or ""))

DEFAULTS = [(p.default or 0) for p in MOD.params]


def params(**kw):
    v = list(DEFAULTS)
    _alias = {"RATE": "REL"}  # slot 1 label is RATE in LFO, REL in TRCK
    for name, val in kw.items():
        v[K[_alias.get(name, name)]] = val
    return v


def q23(xs):
    return [max(-(1 << 23), min((1 << 23) - 1, int(round(s * (1 << 23)))))
            for s in xs]


def render(samples, **kw):
    """Mono Q23 ints fed to both channels (transient/lofi2 shape)."""
    n = len(samples) - len(samples) % FRAMES
    src, out = TMP / "in.raw", TMP / "out.raw"
    src.write_bytes(b"".join(struct.pack("<i", m) for m in samples[:n]))
    cmd = [HOST, "-mem", MEM, "-init", f"{init:x}", "-proc", f"{proc:x}",
           "-inst", "1", "-r7", "1", "-alloc", "0", "-inmask", "1",
           "-audio", "0", "-frames", str(FRAMES), "-blocks", str(n // FRAMES),
           "-in", str(src), "-out", str(out),
           "-params", ",".join(str(x) for x in params(**kw))]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"dsp_host failed for {kw}:\n{r.stdout}\n{r.stderr}")
    w = struct.unpack(f"<{len(out.read_bytes()) // 4}i", out.read_bytes())
    return list(w[0::2])[:n], list(w[1::2])[:n]


FAILS = []


def check(label, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def _param(name: bytes):
    for p in MOD.params:
        if p.name == name:
            return p
    return None


_src = _param(b"SRC")
_ext = _param(b"EXT")
check("no KEYBUS requirement", "KEYBUS" not in (MOD.requires or ()))
check("SRC LFO TRCK AB CD", _src is not None and _src.count == 4
      and tuple(_src.labels) == ("LFO", "TRCK", "AB", "CD"))
check("EXT 0..127", _ext is not None and _ext.count == 128
      and (_ext.default or 0) == 0)
_nnamed = sum(1 for p in MOD.params if p.name)
check("eleven named params", _nnamed == 11, f"n={_nnamed}")
check("defaults SRC LFO EXT zero",
      DEFAULTS[K["SRC"]] == 0 and DEFAULTS[K["EXT"]] == 0)

n = FRAMES * 40
ramp = q23([(-0.9 + 1.8 * i / (n - 1)) for i in range(n)])
noise = q23([0.2 * math.sin(i * 12.9898) * math.cos(i * 78.233) for i in range(n)])
silence = [0] * n

L, R = render(ramp, BAL=0, DRV=0, FDBK=0, HPF=0, COLR=127, RATE=40)
d0 = max(abs(a - b) for a, b in zip(L, ramp))
check("BAL0 open passthrough", d0 <= 1, f"max|d|={d0}")

L, R = render(noise, BAL=0, DRV=0, FDBK=0, HPF=0, COLR=127, RATE=40)
d1 = max(abs(a - b) for a, b in zip(L, noise))
check("BAL0 noise passthrough", d1 <= 1, f"max|d|={d1}")

# AM/DRV live on the noise leg — use BAL=127 so they are audible.
sine = [0.5 * math.sin(2 * math.pi * 220 * i / FS) for i in range(n)]
kw = dict(BAL=127, RATE=90, MODE=0, DRV=0, FDBK=0, COLR=127, HPF=0, WID=0)
L, R = render(q23(sine), **kw)
ref_l, _ = REF.process_block(sine, sine, bal=127, rate=90, shape=0, depth=127,
                             drive=0, fdbk=0, color=127, hpf=0, wid=0)
err = max(abs(a - b) for a, b in zip(L, q23(ref_l)))
check("AM noise vs ref", err <= 64, f"max|LSB|={err}")

kw_drv = dict(BAL=127, RATE=60, MODE=0, DRV=40, FDBK=0, COLR=127, HPF=0, WID=0)
L, R = render(q23(sine), **kw_drv)
ref_l, _ = REF.process_block(sine, sine, bal=127, rate=60, shape=0, depth=80,
                             drive=40, fdbk=0, color=127, hpf=0, wid=0)
# feedback loops diverge sample-to-sample; DRV-only stays near the float law
err = max(abs(a - b) for a, b in zip(L, q23(ref_l)))
check("DRV on noise vs ref", err <= (1 << 19), f"max|LSB|={err}")
L_fb, _ = render(q23(sine), BAL=127, RATE=60, MODE=0, DRV=40, FDBK=64,
                 COLR=127, HPF=0, WID=0)
check("FDBK changes noise path",
      max(abs(a - b) for a, b in zip(L, L_fb)) > (1 << 12),
      f"maxd={max(abs(a-b) for a,b in zip(L, L_fb))}")

# BAL=0: dry immune to DRV/FDBK
L_d, _ = render(q23(sine), BAL=0, DRV=127, FDBK=127, COLR=0, HPF=127, RATE=90)
check("BAL0 ignores DRV/FDBK",
      max(abs(a - b) for a, b in zip(L_d, q23(sine))) <= 4,
      f"maxd={max(abs(a-b) for a,b in zip(L_d, q23(sine)))}")

# WID: mono copy vs stereo grit on noise; 0→1 continuous on L
Lw0, Rw0 = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=127, HPF=0, WID=0)
d_mono = max(abs(a - b) for a, b in zip(Lw0, Rw0))
check("WID0 L==R", d_mono == 0, f"maxd={d_mono}")
Lw1, Rw1 = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=127, HPF=0, WID=127)
d_st = max(abs(a - b) for a, b in zip(Lw1, Rw1))
check("WID127 L≠R", d_st > 1000, f"maxd={d_st}")
# WID0 vs WID1: both channels leave mid by ~w·side (balanced, tiny)
Lw_a, Rw_a = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=127, HPF=0, WID=0)
Lw_b, Rw_b = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=127, HPF=0, WID=1)
d_l01 = max(abs(a - b) for a, b in zip(Lw_a, Lw_b))
d_r01 = max(abs(a - b) for a, b in zip(Rw_a, Rw_b))
check("WID 0→1 L tiny open", d_l01 < (1 << 20), f"maxdL={d_l01}")
check("WID 0→1 R tiny open", d_r01 < (1 << 20), f"maxdR={d_r01}")
# mono fold must keep mid energy (old ±w·side nulling killed LFO in mono)
mono0 = [a + b for a, b in zip(Lw0, Rw0)]
mono1 = [a + b for a, b in zip(Lw1, Rw1)]
e0 = sum(abs(x) for x in mono0) + 1
e1 = sum(abs(x) for x in mono1)
check("WID127 mono keeps mid", e1 * 2 > e0, f"e0={e0} e1={e1}")
L_ign, R_ign = render(q23(sine), BAL=0, DRV=0, FDBK=0, COLR=127, HPF=0, WID=127)
check("BAL0 ignores WID",
      max(abs(a - b) for a, b in zip(L_ign, R_ign)) == 0
      and max(abs(a - b) for a, b in zip(L_ign, q23(sine))) <= 4,
      f"LRd={max(abs(a-b) for a,b in zip(L_ign, R_ign))}")

Lo, _ = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=127, HPF=0, WID=0)
Lc, _ = render(silence, BAL=127, RATE=40, DRV=0, FDBK=0, COLR=0, HPF=0, WID=0)
dc = max(abs(a - b) for a, b in zip(Lo, Lc))
check("COLR closed ≠ open", dc > 1000, f"max|d|={dc}")

sine = [0.3 * math.sin(2 * math.pi * 220 * i / FS) for i in range(n)]
L, R = render(q23(sine), BAL=127, RATE=60, MODE=0, DRV=80, FDBK=80,
              COLR=127, HPF=0, WID=0)
tail = L[n // 2:]
mean = sum(tail) / len(tail)
peak = max(abs(x) for x in tail)
check("FDBK+DRV not DC-silent", abs(mean) < peak * 0.35 and peak > (1 << 20),
      f"mean={mean:.0f} peak={peak}")

dear = {k: MOD.dear[k] for k in MOD.dear}
L, R = render(noise, **dear)
check("dear render", len(L) == n and max(abs(x) for x in L + R) < (1 << 23),
      f"peak={max(abs(x) for x in L + R)}")

RAIL = 1 << 23  # ± full-scale; positive peak saturates at RAIL-1


def rail_hits(samples):
    """Count samples at either rail (pos = RAIL-1, neg = -RAIL)."""
    return sum(1 for x in samples if x <= -RAIL or x >= RAIL - 1)


# max knobs, true 3 s: under 1% of samples at either rail (no runaway)
n_long = int(3.0 * FS)
n_long -= n_long % FRAMES
long_in = q23([0.2 * math.sin(2 * math.pi * 110 * i / FS) for i in range(n_long)])
max_kw = {}
for p in MOD.params:
    if not p.name:
        continue
    max_kw[p.name.decode("latin1")] = (p.count - 1) if p.count else 0
max_kw["SRC"] = 0  # Rail budget is the LFO scrape
L, R = render(long_in, **max_kw)
hits = rail_hits(L + R)
n_samp = len(L) + len(R)
check("max-knob rail hits <1% ~3s",
      hits * 100 < n_samp,
      f"hits={hits}/{n_samp} peak={max(abs(x) for x in L + R)}")

# two FX2 instances: each out file has energy and stays off the rail
src, out = TMP / "in2.raw", TMP / "out2.raw"
tone2 = q23([0.25 * math.sin(2 * math.pi * 220 * i / FS) for i in range(n)])
src.write_bytes(b"".join(struct.pack("<i", m) for m in tone2))
cmd = [HOST, "-mem", MEM, "-init", f"{init:x},{init:x}", "-proc", f"{proc:x},{proc:x}",
       "-inst", "2", "-r7", "1,5", "-alloc", "1,3", "-inmask", "3",
       "-audio", "0", "-frames", str(FRAMES), "-blocks", str(n // FRAMES),
       "-in", str(src), "-out", str(out),
       "-params", ",".join(str(x) for x in params(BAL=64, DRV=40, FDBK=40)),
       "-params", ",".join(str(x) for x in params(BAL=127, WID=64, DRV=20))]
r = subprocess.run(cmd, capture_output=True, text=True)
check("two FX2 instances host ok", r.returncode == 0 and out.exists(),
      f"rc={r.returncode}")
if r.returncode == 0 and out.exists():
    for i in range(2):
        p = out if i == 0 else pathlib.Path(f"{out}.i{i}")
        if not p.exists():
            check(f"two-instance[{i}] out file", False, f"missing {p.name}")
            continue
        w = struct.unpack(f"<{len(p.read_bytes()) // 4}i", p.read_bytes())
        Li, Ri = list(w[0::2])[:n], list(w[1::2])[:n]
        if i:
            p.unlink(missing_ok=True)
        pk = max(abs(x) for x in Li + Ri)
        energy = sum(abs(x) for x in Li[n // 4:])
        check(f"two-instance[{i}] has energy", energy > 10_000, f"e={energy}")
        check(f"two-instance[{i}] peak under rail",
              pk < RAIL and rail_hits(Li + Ri) == 0,
              f"peak={pk} rail_hits={rail_hits(Li + Ri)}")

# Plant one block of physical CDAB input samples in the host dump. The DSP hook
# fills this area on the unit; here the host runs only VOID's init/proc.
def _mem_records(path):
    blob, pos, out = path.read_bytes(), 0, []
    while pos + 9 <= len(blob):
        sp, addr, cnt = struct.unpack_from("<BII", blob, pos)
        pos += 9
        if sp == 0xFF:
            break
        out.append((sp, addr, list(struct.unpack_from(f"<{cnt}I", blob, pos))))
        pos += 4 * cnt
    return out


def _seed_mem(cd_peak, ab_peak, ab_level=0.5, bank=0):
    recs = _mem_records(pathlib.Path(MEM))
    cd = q23([0.25])[0] & 0xFFFFFF
    ab = q23([ab_level])[0] & 0xFFFFFF
    recs.extend(((1, 0x37e80 + 64 * bank, [v for _ in range(16) for v in (cd, cd, ab, ab)]),
                 (1, 0x37f70, [cd_peak & 0xFFFFFF, ab_peak & 0xFFFFFF, bank])))
    path = TMP / f"input_{cd_peak:x}_{ab_peak:x}_{ab_level}_{bank}.mem"
    path.write_bytes(b"".join(struct.pack("<BII", sp, addr, len(words))
                              + struct.pack(f"<{len(words)}I", *words)
                              for sp, addr, words in recs)
                     + struct.pack("<BII", 0xFF, 0, 0))
    return path


def input_render(mem, samples, **kw):
    data = TMP / "input.raw"
    out = TMP / "input_out.raw"
    data.write_bytes(b"".join(struct.pack("<i", v) for v in samples))
    cmd = [HOST, "-mem", str(mem), "-init", f"{init:x}", "-proc", f"{proc:x}",
           "-inst", "1", "-r7", "1", "-alloc", "0", "-inmask", "1",
           "-audio", "0", "-frames", str(FRAMES), "-blocks", str(len(samples)//FRAMES),
           "-in", str(data), "-out", str(out),
           "-params", ",".join(str(x) for x in params(**kw))]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode or not out.exists():
        return None, result.stderr
    words = struct.unpack(f"<{len(out.read_bytes())//4}i", out.read_bytes())
    return list(words[0::2])[:len(samples)], ""

hot = _seed_mem(q23([0.25])[0], q23([0.5])[0])
cold = _seed_mem(0, 0)
carrier = q23([0.2 * math.sin(2 * math.pi * 220 * i / FS) for i in range(n)])
for src_no, label, expected in ((2, "AB", 0.5), (3, "CD", 0.25)):
    dry0, err = input_render(hot, carrier, SRC=src_no, EXT=0, BAL=0)
    dry127, err2 = input_render(hot, carrier, SRC=src_no, EXT=127, BAL=0)
    check(f"{label} EXT0 keeps track", dry0 is not None and
          max(abs(a-b) for a,b in zip(dry0, carrier)) <= 4, err)
    check(f"{label} EXT127 passes pair", dry127 is not None and
          max(abs(v - q23([expected])[0]) for v in dry127[FRAMES:]) < (1<<15), err2)
    wet_hot, err3 = input_render(hot, [0]*n, SRC=src_no, EXT=0, BAL=127,
                                 COLR=127, HPF=0, ATK=0, REL=0)
    wet_cold, err4 = input_render(cold, [0]*n, SRC=src_no, EXT=0, BAL=127,
                                  COLR=127, HPF=0, ATK=0, REL=0)
    energy_hot = sum(abs(v) for v in wet_hot) if wet_hot else 0
    energy_cold = sum(abs(v) for v in wet_cold) if wet_cold else 0
    check(f"{label} level opens noise", wet_hot is not None and wet_cold is not None
          and energy_hot > energy_cold + (1<<20), f"hot={energy_hot} cold={energy_cold} {err3} {err4}")

second = _seed_mem(q23([0.25])[0], q23([0.5])[0], ab_level=0.5, bank=1)
banked, err = input_render(second, [0]*n, SRC=2, EXT=127, BAL=0)
check("AB reads published second bank", banked is not None and
      max(abs(v - q23([0.5])[0]) for v in banked[FRAMES:]) < (1<<15), err)

track, err = input_render(cold, carrier, SRC=1, BAL=127, COLR=127, HPF=0,
                          ATK=0, REL=0)
check("TRCK follows own audio", track is not None and
      sum(abs(v) for v in track) > (1<<20), err)

# A loud EXT source and opposite-polarity noise can differ by more than Q23.
# BAL must scale each leg before adding; clipping their difference distorts BAL 1.
loud = _seed_mem(q23([0.25])[0], q23([0.95])[0], ab_level=-0.95)
mix_kw = dict(SRC=2, EXT=127, COLR=127, HPF=0, DRV=0, FDBK=0,
              WID=0, ATK=0, REL=0)
dry_l, _ = input_render(loud, [0]*n, BAL=0, **mix_kw)
pure_l, _ = input_render(loud, [0]*n, BAL=127,
                         **{**mix_kw, "EXT": 0})
for bal in (1, 43, 127):
    actual, _ = input_render(loud, [0]*n, BAL=bal, **mix_kw)
    weight = 0x7fffff if bal == 127 else bal << 16
    expected = [d + round((w-d)*weight/(1<<23)) for d, w in zip(dry_l, pure_l)]
    error = max(abs(a-e) for a, e in zip(actual, expected))
    check(f"AB EXT127 BAL{bal} wide crossfade", error < 16,
          f"max|LSB|={error}")

# EXT has the same wide-difference hazard, audible even when BAL is zero.
opposite = q23([0.95] * n)
pair = q23([-0.95])[0]
for ext in (1, 43, 127):
    actual, _ = input_render(loud, opposite, BAL=0,
                             **{**mix_kw, "EXT": ext})
    weight = 0x7fffff if ext == 127 else ext << 16
    expected = opposite[0] + round((pair - opposite[0]) * weight / (1<<23))
    error = max(abs(a - expected) for a in actual)
    check(f"AB BAL0 EXT{ext} wide crossfade", error < 16,
          f"max|LSB|={error}")
for bal in (1, 43, 127):
    actual, _ = input_render(loud, opposite, BAL=bal, **mix_kw)
    weight = 0x7fffff if bal == 127 else bal << 16
    expected = [pair + round((w-pair)*weight/(1<<23)) for w in pure_l]
    error = max(abs(a-e) for a, e in zip(actual, expected))
    check(f"AB EXT127 BAL{bal} combined crossfade", error < 16,
          f"max|LSB|={error}")

if FAILS:
    sys.exit(f"{len(FAILS)} void gate(s) failed: {FAILS}")
print("verify_void: all gates passed")
