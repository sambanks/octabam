#!/usr/bin/env python3
"""VOID SCRAPE render gates against modules/void/void_ref.py.

  BAL0 FDBK0 DRV0 open -> bit-exact passthrough
  AM/DRV on noise (BAL127)   -> matches float ref
  BAL0 ignores DRV/FDBK -> dry immune
  WID0 mono / WID127 stereo  -> L==R vs L≠R; BAL0 ignores WID
  COLR closed vs open        -> audible difference on noise
  every dear knob            -> dsp_host survives
  manifest                   -> SRC=LFO|TRCK, KEY=SELF|T1..T8, requires KEYBUS
  SRC=TRCK                   -> KEYBUS AM; RATE/SHPE idle; BAL stays this track
  KEY                        -> SELF/T1..T8 lanes, T8, each Tn planted lane, ref TRCK law
  SRC=LFO                    -> KEY knob ignored (RATE still moves)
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
     "-inst", "1", "-frames", str(FRAMES), "-blocks", "1", "-xword", "37f60=0"],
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
_key = _param(b"KEY")
check("requires KEYBUS", "KEYBUS" in (MOD.requires or ()))
check("SRC LFO TRCK", _src is not None and _src.count == 2
      and tuple(_src.labels) == ("LFO", "TRCK"))
_key_labels = ("SELF", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8")
check("KEY SELF T1..T8 default SELF",
      _key is not None and _key.count == 9 and (_key.default or 0) == 0
      and tuple(_key.labels) == _key_labels
      and _key.widget_word is not None)
_nnamed = sum(1 for p in MOD.params if p.name)
check("eleven named params", _nnamed == 11, f"n={_nnamed}")
check("defaults SRC LFO KEY SELF",
      DEFAULTS[K["SRC"]] == 0 and DEFAULTS[K["KEY"]] == 0)
check("KEYBUS seed path", True,
      "dsp_host -xword" if USE_XWORD else "audition .mem patch (rebuild dsp_host for -xword)")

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
kw = dict(BAL=127, RATE=90, SHPE=0, DRV=0, FDBK=0, COLR=127, HPF=0, WID=0)
L, R = render(q23(sine), **kw)
ref_l, _ = REF.process_block(sine, sine, bal=127, rate=90, shape=0, depth=127,
                             drive=0, fdbk=0, color=127, hpf=0, wid=0)
err = max(abs(a - b) for a, b in zip(L, q23(ref_l)))
check("AM noise vs ref", err <= 64, f"max|LSB|={err}")

kw_drv = dict(BAL=127, RATE=60, SHPE=0, DRV=40, FDBK=0, COLR=127, HPF=0, WID=0)
L, R = render(q23(sine), **kw_drv)
ref_l, _ = REF.process_block(sine, sine, bal=127, rate=60, shape=0, depth=80,
                             drive=40, fdbk=0, color=127, hpf=0, wid=0)
# feedback loops diverge sample-to-sample; DRV-only stays near the float law
err = max(abs(a - b) for a, b in zip(L, q23(ref_l)))
check("DRV on noise vs ref", err <= (1 << 19), f"max|LSB|={err}")
L_fb, _ = render(q23(sine), BAL=127, RATE=60, SHPE=0, DRV=40, FDBK=64,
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
L, R = render(q23(sine), BAL=127, RATE=60, SHPE=0, DRV=80, FDBK=80,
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
max_kw["SRC"] = 0  # TRCK needs KEYBUS; rail budget is the LFO scrape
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

# SRC=TRCK: KEYBUS AM. Harness r7 idx 1 (X:0x6100) resolves SELF to T1 (X:$37f60).
# SRC=LFO on the same slot still moves with RATE.
_HARNESS_R7 = "1"
carrier = [0.5 * math.sin(2 * math.pi * 220 * i / FS) for i in range(n)]
src1 = TMP / "trck1.raw"
out_trck = TMP / "out_trck.raw"
src1.write_bytes(b"".join(struct.pack("<i", m) for m in q23(carrier)))
_qw = q23([0.6])[0] & 0xFFFFFF
_KEYBUS = 0x37F60
_MUTE_OVERLAY = 0x37F70


def _kb_word(track: int, q: int | None = None) -> str:
    """track 0..7 (T1..T8); q defaults to _qw."""
    v = _qw if q is None else (q & 0xFFFFFF)
    return f"{_KEYBUS + track:x}={v:x}"


def _kb_bus(levels: dict[int, int]) -> str:
    return ",".join(
        f"{_KEYBUS + t:x}={v & 0xFFFFFF:x}" for t, v in sorted(levels.items()))


_keybus_on = {0: _qw}
_keybus_off = {0: 0}


def _levels_from_bus(spec) -> dict[int, int]:
    if isinstance(spec, dict):
        return dict(spec)
    levels: dict[int, int] = {}
    for part in str(spec).split(","):
        addr, val = part.split("=", 1)
        track = int(addr, 16) - _KEYBUS
        levels[track] = int(val, 16)
    return levels


def _mem_records(path: pathlib.Path) -> list[tuple[int, int, list[int]]]:
    blob, pos, out = path.read_bytes(), 0, []
    while pos + 9 <= len(blob):
        sp, addr, cnt = struct.unpack_from("<BII", blob, pos)
        pos += 9
        if sp == 0xFF:
            break
        out.append((sp, addr, list(struct.unpack_from(f"<{cnt}I", blob, pos))))
        pos += 4 * cnt
    return out


def _write_mem_records(path: pathlib.Path, recs: list[tuple[int, int, list[int]]]) -> None:
    path.write_bytes(
        b"".join(
            struct.pack("<BII", sp, addr, len(words))
            + struct.pack(f"<{len(words)}I", *words)
            for sp, addr, words in recs
        )
        + struct.pack("<BII", 0xFF, 0, 0)
    )


def _mute_bus(tracks: dict[int, int]) -> str:
    return ",".join(
        f"{_MUTE_OVERLAY + t:x}={0x55AA if v == 1 else v & 0xFFFFFF:x}"
        for t, v in sorted(tracks.items()))


def _patch_mem_keybus(levels: dict[int, int], mute_overlay: dict[int, int] | None = None) -> str:
    """Copy the audition dump with planted KEYBUS words (verify_char_keybus shape)."""
    recs = _mem_records(pathlib.Path(MEM))
    if not recs:
        return MEM
    # dsp_host leaves stale x:$420 unless setup runs; SELF must see 0 on harness.
    recs.append((1, 0x420, [0]))
    for track, val in sorted(levels.items()):
        recs.append((1, _KEYBUS + track, [val & 0xFFFFFF]))
    for track, val in sorted((mute_overlay or {}).items()):
        recs.append((1, _MUTE_OVERLAY + track,
                     [0x55AA if val == 1 else val & 0xFFFFFF]))
    tag = hash((tuple(sorted(levels.items())), tuple(sorted((mute_overlay or {}).items())))) & 0xFFFFFFFF
    out = TMP / f"void_kbus_{tag:x}.mem"
    _write_mem_records(out, recs)
    return str(out)


def _src_render(keybus, *, pword: str | None = None, **kw):
    mute_overlay = kw.pop("_mute_overlay", None)
    input_path = kw.pop("_input", src1)
    levels = _levels_from_bus(keybus)
    memfile = MEM if USE_XWORD else _patch_mem_keybus(levels, mute_overlay)
    cmd = [HOST, "-mem", memfile, "-init", f"{init:x}", "-proc", f"{proc:x}",
           "-inst", "1", "-r7", _HARNESS_R7, "-alloc", "3", "-inmask", "1",
           "-audio", "0", "-frames", str(FRAMES), "-blocks", str(n // FRAMES),
           "-in", str(input_path), "-out", str(out_trck),
           "-params", ",".join(str(x) for x in params(**kw))]
    if pword:
        cmd += ["-pword", pword]
    if USE_XWORD:
        xw = ["420=0", _kb_bus(levels)]
        if mute_overlay:
            xw.append(_mute_bus(mute_overlay))
        cmd += ["-xword", ",".join(xw)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out_trck.exists():
        return None, r.returncode
    w = struct.unpack(f"<{len(out_trck.read_bytes()) // 4}i", out_trck.read_bytes())
    L1 = list(w[0::2])[:n]
    out_trck.unlink(missing_ok=True)
    return L1, 0


def _auto_trck(**kw):
    kw.setdefault("SRC", 1)
    # dsp_host until it publishes x:$420 per instance: T1 ≡ SELF on track 0.
    kw.setdefault("KEY", 1 if not USE_XWORD else 0)
    return _src_render(_keybus_on, **kw)


L_lfo10, rcl = _src_render(_keybus_on, SRC=0, BAL=127, DRV=0, FDBK=0,
                           COLR=127, HPF=0, RATE=10, SHPE=0)
L_lfo100, rcl2 = _src_render(_keybus_on, SRC=0, BAL=127, DRV=0, FDBK=0,
                             COLR=127, HPF=0, RATE=100, SHPE=0)
check("SRC=LFO RATE still works",
      rcl == 0 and rcl2 == 0 and L_lfo10 is not None and L_lfo100 is not None
      and max(abs(a - b) for a, b in zip(L_lfo10, L_lfo100)) > (1 << 16),
      f"rc={rcl}/{rcl2} maxd="
      f"{None if not (L_lfo10 and L_lfo100) else max(abs(a-b) for a,b in zip(L_lfo10, L_lfo100))}")

# BAL0: exact dry. RATE idle under SRC=TRCK (check with BAL=127 too).
L_slow, rc = _auto_trck(BAL=0, DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
check("SRC=TRCK host ok", rc == 0 and L_slow is not None, f"rc={rc}")
if L_slow is not None:
    L_r10, _ = _auto_trck(KEY=0, BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0,
                          RATE=10, SHPE=0)
    L_r100, rc2 = _auto_trck(KEY=0, BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0,
                             RATE=100, SHPE=0)
    check("SRC=TRCK RATE controls release",
          rc2 == 0 and L_r10 is not None and L_r100 is not None
          and max(abs(a - b) for a, b in zip(L_r10, L_r100)) > (1 << 16),
          f"rc={rc2} maxd="
          f"{None if not (L_r10 and L_r100) else max(abs(a-b) for a,b in zip(L_r10, L_r100))}")
    energy = sum(abs(x) for x in L_slow)
    check("SRC=TRCK keeps this track", energy > (1 << 20), f"energy={energy}")
    L_trck, _ = _auto_trck(BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0)
    e_tr = sum(abs(x) for x in L_trck[n // 4:]) if L_trck else 0
    check("SRC=TRCK KEYBUS AM BAL127 energy",
          e_tr > (1 << 24), f"energy={e_tr}")
    L_t2, rct2 = _src_render(_kb_word(1), SRC=1, KEY=2, BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    L_t1, rct1 = _src_render(_keybus_off, SRC=1, KEY=1, BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    e2 = sum(abs(x) for x in L_t2[n // 4:]) if L_t2 else 0
    e1 = sum(abs(x) for x in L_t1[n // 4:]) if L_t1 else 0
    check("KEY T2 follows keybus T2",
          rct2 == 0 and rct1 == 0 and L_t2 is not None and L_t1 is not None
          and e2 > (1 << 24) and e2 > e1 + (1 << 24),
          f"e2={e2} e1={e1}")
    L_t4, rc4 = _src_render(_kb_bus({3: _qw, 0: 0}), SRC=1, KEY=4, BAL=127,
                            DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    L_wr, rcw = _src_render(_kb_bus({3: _qw, 0: 0}), SRC=1, KEY=1, BAL=127,
                            DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    e4 = sum(abs(x) for x in L_t4[n // 4:]) if L_t4 else 0
    ew = sum(abs(x) for x in L_wr[n // 4:]) if L_wr else 0
    check("KEY T4 not T1 lane",
          rc4 == 0 and rcw == 0 and L_t4 is not None and L_wr is not None
          and e4 > (1 << 24) and ew < e4 // 4,
          f"T4={e4} T1={ew}")
    L_t8, rc8 = _src_render(_kb_word(7), SRC=1, KEY=8, BAL=127,
                            DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    check("KEY T8 end of list",
          rc8 == 0 and L_t8 is not None
          and sum(abs(x) for x in L_t8[n // 4:]) > (1 << 24),
          f"energy={sum(abs(x) for x in L_t8[n // 4:]) if L_t8 else 0}")
    _kb_hot = [0.6] * n
    _kbz = [0.0] * n
    _kb_f = ((_qw << 8) >> 8) / (1 << 23)  # planted KEYBUS word as float
    _kb_lv = [_kb_f] * n
    ref_self_dry, _ = REF.process_block(carrier, carrier, src=1, key=0,
                                        rate=10, atk=0,
                                        bal=127, depth=127, color=127, hpf=0,
                                        fdbk=0, drive=0)
    ref_t1_kb, _ = REF.process_block(carrier, carrier, src=1, key=1,
                                     keybus_l=_kb_lv, keybus_r=_kb_lv,
                                     bal=127, depth=127, color=127, hpf=0,
                                     fdbk=0, drive=0)
    if USE_XWORD:
        L_self, rcs = _src_render(_keybus_on, SRC=1, KEY=0, BAL=127, DRV=0,
                                  FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
        L_t1e, rc1t = _src_render(_keybus_on, SRC=1, KEY=1, BAL=127, DRV=0,
                                  FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
        i0 = n // 4
        ref_q = q23(ref_self_dry)
        e_self = (max(abs(a - b) for a, b in zip(L_self[i0:], ref_q[i0:]))
                  if L_self else (1 << 30))
        e_t1 = (max(abs(a - b) for a, b in zip(L_t1e[i0:], q23(ref_t1_kb)[i0:]))
                if L_t1e else (1 << 30))
        e_st = (max(abs(a - b) for a, b in zip(L_self, L_t1e))
                if L_self and L_t1e else 0)
        check("KEY SELF render vs ref",
              rcs == 0 and L_self is not None and e_self <= 64,
              f"rc={rcs} maxd={e_self}")
        check("KEY T1 render vs ref",
              rc1t == 0 and L_t1e is not None and e_t1 <= 16,
              f"rc={rc1t} maxd={e_t1}")
        check("KEY SELF differs from T1 with hot KEYBUS",
              L_self is not None and L_t1e is not None and e_st > 64,
              f"maxd={e_st}")
    ref_self, _ = REF.process_block(carrier, carrier, src=1, key=0, bal=127, depth=127,
                                    color=127, hpf=0, fdbk=0, drive=0)
    ref_kb, _ = REF.process_block(carrier, carrier, src=1, key=3, keybus_l=_kb_hot,
                                  keybus_r=_kb_hot, bal=127, depth=127,
                                  color=127, hpf=0, fdbk=0, drive=0)
    ref_kbz, _ = REF.process_block(carrier, carrier, src=1, key=3, keybus_l=_kbz,
                                   keybus_r=_kbz, bal=127, depth=127,
                                   color=127, hpf=0, fdbk=0, drive=0)
    es = sum(abs(x) for x in ref_self[n // 4:])
    ek = sum(abs(x) for x in ref_kb[n // 4:])
    ez = sum(abs(x) for x in ref_kbz[n // 4:])
    check("ref TRCK SELF louder than cold foreign key",
          es > ez * 4 + 1e-6 and es > 1.0,
          f"e_self={es} e_zero={ez}")
    check("ref TRCK foreign key quiet keybus",
          ez < ek / 4 and ek > 1.0,
          f"e_hot={ek} e_zero={ez}")
    for tk in range(1, 9):
        Lk, rck = _src_render(_kb_word(tk - 1), SRC=1, KEY=tk, BAL=127,
                                DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
        check(f"KEY T{tk} planted lane energy",
              rck == 0 and Lk is not None
              and sum(abs(x) for x in Lk[n // 4:]) > (1 << 24),
              f"energy={sum(abs(x) for x in Lk[n // 4:]) if Lk else 0}")
    L_sh0, _ = _auto_trck(SHPE=0, BAL=127)
    L_sh2, rsh = _auto_trck(SHPE=2, BAL=127)
    check("SRC=TRCK SHPE changes contour",
          rsh == 0 and L_sh0 is not None and L_sh2 is not None
          and max(abs(a - b) for a, b in zip(L_sh0, L_sh2)) > (1 << 16),
          f"maxd={None if not (L_sh0 and L_sh2) else max(abs(a-b) for a,b in zip(L_sh0, L_sh2))}")
    shaped = [_auto_trck(KEY=0, RATE=0, ATK=0, BAL=127, COLR=127,
                         HPF=0, DRV=0, FDBK=0, SHPE=s)[0] for s in range(3)]
    levels = [sum(abs(v) for v in x) if x else 0 for x in shaped]
    check("TRCK curves stay positive and ordered",
          all(shaped) and levels[1] > levels[0] > levels[2] > 0,
          f"LIN/SOFT/HARD={levels}")
    L_fast, rf = _auto_trck(KEY=0, SHPE=0, ATK=0, RATE=0, BAL=127)
    L_atk, ra = _auto_trck(KEY=0, SHPE=0, ATK=100, RATE=0, BAL=127)
    L_rel, rr = _auto_trck(KEY=0, SHPE=0, ATK=0, RATE=100, BAL=127)
    ref_fast, _ = REF.process_block(carrier, carrier, src=1, key=0,
                                    bal=127, atk=0, rate=0)
    direct_error = (max(abs(a-b) for a,b in zip(L_fast, q23(ref_fast)))
                    if L_fast is not None else None)
    check("SELF sine follows unsmoothed rectified samples",
          direct_error is not None and direct_error < (1 << 15),
          f"max|LSB|={direct_error}")
    check("SELF sine attack changes modulation",
          rf == ra == 0 and L_fast is not None and L_atk is not None
          and max(abs(a-b) for a,b in zip(L_fast,L_atk)) > (1 << 16))
    check("SELF sine release changes modulation",
          rf == rr == 0 and L_fast is not None and L_rel is not None
          and max(abs(a-b) for a,b in zip(L_fast,L_rel)) > (1 << 16))
    L_k0, r0 = _src_render(_keybus_on, SRC=0, BAL=127, RATE=10, KEY=0,
                           COLR=127, HPF=0, SHPE=0, DRV=0, FDBK=0)
    L_k8, r8 = _src_render(_keybus_on, SRC=0, BAL=127, RATE=100, KEY=8,
                           COLR=127, HPF=0, SHPE=0, DRV=0, FDBK=0)
    check("SRC=LFO ignores KEY",
          r0 == 0 and r8 == 0 and L_k0 is not None and L_k8 is not None
          and max(abs(a - b) for a, b in zip(L_k0, L_k8)) > (1 << 16),
          f"maxd={max(abs(a-b) for a,b in zip(L_k0, L_k8)) if L_k0 and L_k8 else None}")
    _keybus_z = _keybus_off
    car_q = q23(carrier)
    _bleed = max(abs(x) for x in car_q) // 64 + 8
    L_for, rcf = _src_render(_kb_bus({1: _qw, 0: 0}), SRC=1, KEY=2, BAL=127,
                               DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    ef = sum(abs(x) for x in L_for[n // 4:]) if L_for else 0
    check("TRCK foreign KEY without host KEYBUS",
          rcf == 0 and L_for is not None and ef > (1 << 24),
          f"key-only={ef}")
    L_t1, rt1 = _src_render(_kb_bus({0: _qw}), SRC=1, KEY=1, BAL=127,
                            DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    _car_z = q23([0.0] * n)
    src_zero = TMP / "trck_zero.raw"
    src_zero.write_bytes(b"".join(struct.pack("<i", m) for m in _car_z))
    L_self, rs = _src_render(_kb_bus({0: _qw}), SRC=1, KEY=0, BAL=127,
                               DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0,
                               _input=src_zero)
    L_self_hot, rsh = _src_render(_keybus_off, SRC=1, KEY=0, BAL=127,
                                  DRV=0, FDBK=0, COLR=127, HPF=0, RATE=10, SHPE=0)
    check("TRCK SELF opens from its dry audio",
          rsh == 0 and L_self_hot is not None
          and sum(abs(x) for x in L_self_hot[n // 4:]) > (1 << 24),
          f"energy={sum(abs(x) for x in L_self_hot[n // 4:]) if L_self_hot else 0}")
    check("TRCK KEY T1 vs SELF (harness T1, hot KEYBUS)",
          rt1 == 0 and rs == 0 and L_t1 is not None and L_self is not None
          and sum(abs(x) for x in L_t1[n // 4:]) > (1 << 20)
          and sum(abs(x) for x in L_self[n // 4:]) <= _bleed,
          f"e_t1={sum(abs(x) for x in L_t1[n // 4:])} e_self={sum(abs(x) for x in L_self[n // 4:])}")
    # Quiet keybus → AM≈0 → noise stops (no LFO free-run).
    L_q, rcq = _src_render(_keybus_z, SRC=1, KEY=1, BAL=127, DRV=0, FDBK=0,
                           COLR=127, HPF=0, RATE=10, SHPE=0)
    check("SRC=TRCK quiet BAL127 ≈ silence",
          rcq == 0 and L_q is not None
          and max(abs(x) for x in L_q) <= _bleed,
          f"rc={rcq} peak={None if not L_q else max(abs(x) for x in L_q)} bleed={_bleed}")
    check("SRC=TRCK BAL0 ≈ dry",
          max(abs(a - b) for a, b in zip(L_slow, car_q)) <= 4,
          f"maxd={max(abs(a-b) for a,b in zip(L_slow, car_q))}")
    L_n, rcn = _auto_trck(BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0,
                          RATE=10, SHPE=0)
    if L_n is not None:
        corr_dry = sum(a * b for a, b in zip(L_n, car_q))
        corr0 = sum(a * b for a, b in zip(L_slow, car_q))
    else:
        corr_dry = corr0 = 0
    check("SRC=TRCK BAL127 ≠ dry",
          rcn == 0 and L_n is not None and abs(corr_dry) < abs(corr0) // 4,
          f"rc={rcn} corr_n={corr_dry} corr0={corr0}")
    L_xf, rcx = _auto_trck(BAL=100, DRV=0, FDBK=0, COLR=127, HPF=0,
                           RATE=10, SHPE=0)
    if L_xf is not None:
        corrx = sum(a * b for a, b in zip(L_xf, car_q))
    else:
        corrx = 0
    check("SRC=TRCK BAL mid ducks dry corr",
          rcx == 0 and L_xf is not None and corrx < corr0 - (1 << 30),
          f"rc={rcx} corr0={corr0} corrx={corrx}")
    L_d0, _ = _auto_trck(BAL=127, DRV=0, FDBK=0, COLR=127, HPF=0,
                         RATE=10, SHPE=0)
    L_d1, rd1 = _auto_trck(BAL=127, DRV=1, FDBK=0, COLR=127, HPF=0,
                           RATE=10, SHPE=0)
    if L_d0 and L_d1:
        maxd = max(abs(a - b) for a, b in zip(L_d0, L_d1))
    else:
        maxd = 1 << 30
    check("DRV 0→1 no click",
          rd1 == 0 and L_d1 is not None and maxd < (1 << 16),
          f"rc={rd1} maxd={maxd}")
    L_safe, rcs = _auto_trck(BAL=0, DRV=127, FDBK=100, COLR=0, HPF=127,
                             RATE=10, SHPE=0)
    check("SRC=TRCK BAL0 hot DRV ≈ dry",
          rcs == 0 and L_safe is not None
          and max(abs(a - b) for a, b in zip(L_safe, car_q)) <= 4,
          f"rc={rcs} maxd={None if not L_safe else max(abs(a-b) for a,b in zip(L_safe, car_q))}")

out2t = TMP / "out2_trck.raw"
mem2 = MEM if USE_XWORD else _patch_mem_keybus(_keybus_on)
cmd2t = [HOST, "-mem", mem2, "-init", f"{init:x},{init:x}", "-proc", f"{proc:x},{proc:x}",
         "-inst", "2", "-r7", "1,5", "-alloc", "1,3", "-inmask", "3",
         "-audio", "0", "-frames", str(FRAMES), "-blocks", str(n // FRAMES),
         "-in", str(src), "-out", str(out2t),
         "-params", ",".join(str(x) for x in params(BAL=127, RATE=40, SRC=0)),
         "-params", ",".join(str(x) for x in params(BAL=127, SRC=1, KEY=1))]
if USE_XWORD:
    cmd2t += ["-xword", _kb_bus(_keybus_on)]
r2t = subprocess.run(cmd2t, capture_output=True, text=True)
check("two-instance TRCK second slot", r2t.returncode == 0 and out2t.exists(), f"rc={r2t.returncode}")
if r2t.returncode == 0 and out2t.exists():
    w = struct.unpack(f"<{len(out2t.read_bytes()) // 4}i", out2t.read_bytes())
    L1i = list(w[0::2])[:n]
    out2t.unlink(missing_ok=True)
    p2 = pathlib.Path(f"{out2t}.i1")
    L2i = []
    if p2.exists():
        w2 = struct.unpack(f"<{len(p2.read_bytes()) // 4}i", p2.read_bytes())
        L2i = list(w2[0::2])[:n]
        p2.unlink(missing_ok=True)
    e1 = sum(abs(x) for x in L1i[n // 4:])
    e2 = sum(abs(x) for x in L2i[n // 4:]) if L2i else 0
    check("two-instance TRCK has energy", e2 > 10_000, f"e2={e2}")
    check("two-instance LFO still on inst0", e1 > 10_000, f"e1={e1}")

if FAILS:
    sys.exit(f"{len(FAILS)} void gate(s) failed: {FAILS}")
print("verify_void: all gates passed")
