#!/usr/bin/env python3
"""Read FORM PROBE's report out of a capture of its track, and judge it.

    python3 modules/formprobe/decode.py CAPTURE.wav [--json OUT.json] [--channels L R] [--all]
    python3 modules/formprobe/decode.py CAPTURE.wav --record 60 [--json OUT.json]      # record it first, over USB

CAPTURE is any recording of the track the probe is on: the channel pair, the
start and the polarity are found. Any stretch of one pass or longer will do
(about 28 seconds a pass). A `.raw` is dsp_host's output.

Every register, the condition codes and the scratch memory of every test come
out of the audio; model.py says what the manual expects of the same inputs, and
the two are compared here. --json keeps the lot: the form, its assembled words,
the inputs, the expected and the actual state. --all prints passing rungs too.

Verdicts, a rung: PASS; FLAGS (only condition codes differ); FAIL; UNSTABLE (two
runs of one test differ); STOPPED (announced, and then nothing: the core
stopped on it); STOPPED? (the capture itself ends there: the USB stream stops
with the core, but so does a recording stopped at that moment); MISSING (the
capture holds no result). Exit 0 when every rung passed and the control with
the wrong answer was caught.
"""
import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_formprobe as gen  # noqa: E402
import model  # noqa: E402
from forms import MEMORY, PWORDS, REGS, RUNGS, SCRATCH, SENT, VECTORS  # noqa: E402

NAMES = list(REGS) + ["ccr"] + [f"r{i}" for i in range(7)] + [f"n{i}" for i in range(7)]
CCR = "SLEUNZVC"                    # bits 7..0
N_IN = (1, 2, 3, 1, 2, 3, 1)
M24 = 0xFFFFFF
PASS_SECONDS = 16 / 44100 * (gen.DONE + len(RUNGS) * (
    gen.ANNOUNCE + (len(VECTORS) - 1) * gen.BETWEEN + len(VECTORS) * (gen.RESULT + 1)))


def record(path, seconds, device):
    """Record every input channel of the unit's USB audio (needs sounddevice)."""
    import wave

    import sounddevice as sd
    found = [(i, d) for i, d in enumerate(sd.query_devices())
             if device.lower() in d["name"].lower() and d["max_input_channels"] >= 2]
    if not found:
        sys.exit(f"no audio input named like {device!r}: --device NAME, from: "
                 + ", ".join(d["name"] for d in sd.query_devices() if d["max_input_channels"]))
    i, d = found[0]
    n = d["max_input_channels"]
    print(f"recording {seconds:g} s of {n} channels from {d['name']} ...")
    x = sd.rec(int(seconds * 44100), samplerate=44100, channels=n, dtype="int32", device=i)
    sd.wait()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(n); w.setsampwidth(4); w.setframerate(44100)
        w.writeframes(x.astype("<i4").tobytes())


# ---- the audio --------------------------------------------------------------
def load(path):
    """-> array [frames, channels]"""
    p = pathlib.Path(path)
    if p.suffix == ".raw":
        return np.frombuffer(p.read_bytes(), "<i4").reshape(-1, 2)
    try:
        import soundfile
        return soundfile.read(str(p), always_2d=True)[0]
    except ImportError:
        import wave
        with wave.open(str(p)) as w:
            n, c = w.getsampwidth(), w.getnchannels()
            d = np.frombuffer(w.readframes(w.getnframes()), np.uint8).reshape(-1, c, n)
        return d[:, :, -1].astype(np.int8).astype(int) * 2 + 1      # the top byte has the sign


def words(L, R, phase, invert):
    """The 32-bit words at one sample phase."""
    n = (len(L) - phase) // 16
    cut = slice(phase, phase + 16 * n)
    bits = np.concatenate([(L[cut] > 0).reshape(n, 16), (R[cut] > 0).reshape(n, 16)], axis=1) != invert
    return (bits.astype(np.uint64) << np.arange(32, dtype=np.uint64)).sum(axis=1).astype(np.int64)


def known(w):
    """Which words are this image's announcements or status frames. Each stands for
    many frames, so one with no twin beside it is chance (other audio, or this
    probe's data at the wrong sample phase)."""
    ann = (w >> 30 == 1) & (w & 0xFF == gen.IMAGE & 0xFF) & ((w >> 20 & 0x3FF) < len(RUNGS)) & ((w >> 16 & 15) < len(VECTORS))
    ok = ann | (w == 0x2A << 24 | gen.IMAGE) | (w == 0x15 << 24 | gen.IMAGE)
    same = np.concatenate([[False], w[1:] == w[:-1], [False]])
    return ok & (same[1:] | same[:-1])


def find(audio, channels=None):
    """-> (L, R, channel pair, inverted, known frames) of the pair that carries the probe."""
    c = audio.shape[1]
    pairs = [tuple(channels)] if channels else [(i, i + 1) for i in range(0, c - 1)]
    best = (0, None)
    for a, b in pairs:
        for inv in (False, True):
            hits = sum(int(known(words(audio[:, a], audio[:, b], ph, inv)).sum()) for ph in range(16))
            if hits > best[0]:
                best = (hits, (a, b, inv))
    if best[0] < 8:
        return None
    a, b, inv = best[1]
    return audio[:, a], audio[:, b], (a, b), inv, best[0]


def read(L, R, invert=False):
    """-> (results [(sample, rung, vector, pass, words)], marks [(sample, word)] of the known frames, in order).

    The bit clock is samples, so one phase holds until the capture drops or
    repeats some: every phase is read, and a result counts only whole, in
    order after its announcement, and with its sum right."""
    results, marks = [], []
    need = gen.RESULT + 1
    for ph in range(16):
        w = words(L, R, ph, invert)
        ok = known(w)
        marks += [(ph + 16 * int(i), int(w[i])) for i in np.flatnonzero(ok)]
        ann = np.flatnonzero(ok & (w >> 30 == 1))
        for i in ann:
            if i + need >= len(w) or w[i + 1] == w[i] or w[i + 1] >> 24 != 0x80:
                continue
            got = w[i + 1:i + 1 + need]
            if (got >> 24 != 0x80 + np.arange(need)).any():
                continue
            data = [int(x) & M24 for x in got]
            if sum(data[:-1]) & M24 != data[-1]:
                continue
            results.append((ph + 16 * int(i), int(w[i]) >> 20 & 0x3FF, int(w[i]) >> 16 & 15, int(w[i]) >> 8 & 0xFF,
                            data[:-1]))
    return sorted(results), sorted(marks)


# ---- the judgement ----------------------------------------------------------
def expected(k, v, r7, table, line):
    """The state the manual gives rung k with vector v -> {name: value}, memory list"""
    rung, regs = RUNGS[k], VECTORS[v][1]
    base = 0 if rung.zero else line if rung.y else (r7 + 0x40) & M24
    X = {(r7 + 0x40 + i) & M24: w for i, w in enumerate(MEMORY)}
    Y = {(line + i) & M24: w for i, w in enumerate(MEMORY)} if rung.y else {}
    P = {(table + gen.P_AT + i) & M24: w for i, w in enumerate(PWORDS)}
    r = [(base + rung.start + rung.step * i) & M24 for i in range(7)]
    if rung.p:
        r[4] = r[5] = (table + gen.P_START) & M24
    if rung.zero:                               # the system's words, which this cannot know
        X.update({i: 0 for i in range(0x80)})
    st = model.State(regs, X, Y, P, r, N_IN, [rung.mod or M24] * 7)
    if rung.pre:
        model.execute(st, rung.pre)
    model.execute(st, rung.asm)
    a, b = model.split(st.a), model.split(st.b)
    out = dict(zip(NAMES, (*a, *b, st.x0, st.x1, st.y0, st.y1,
                           sum(st.ccr[c] << 7 - i for i, c in enumerate(CCR)), *st.r, *st.n)))
    if rung.wrong:
        out["a1"] ^= 1
    mem, at = (st.Y, line) if rung.y else (st.X, r7 + 0x40)
    return out, [mem[(at + i) & M24] for i in range(SENT)]


def ccr_text(v):
    return "".join(c if v >> 7 - i & 1 else "-" for i, c in enumerate(CCR))


def judge(k, v, data):
    """-> dict(differs [names], flags bool, expected, actual)"""
    actual = dict(zip(NAMES, data[:len(NAMES)]))
    r7, table, line = data[len(NAMES):gen.CAPTURE]
    memory = data[gen.CAPTURE:]
    want, wmem = expected(k, v, r7, table, line)
    diff = [n for n in NAMES if actual[n] != want[n] and n not in RUNGS[k].unknown] + [f"mem+{i}" for i in range(SENT) if memory[i] != wmem[i]]
    return dict(vector=VECTORS[v][0], differs=diff, r7=r7, table=table, line=line,
                expected=dict(want, memory=wmem), actual=dict(actual, memory=memory))


def judged(k, data):
    """A result without the registers rung k cannot know: a live system word may differ between passes."""
    return [w for i, w in enumerate(data) if i >= len(NAMES) or NAMES[i] not in RUNGS[k].unknown]


def report(results, marks, length):
    """-> (rows, notes). A row: dict(rung, asm, group, verdict, tests [...], detail)"""
    seen = {}
    for _at, k, v, _p, data in results:
        seen.setdefault((k, v), []).append(data)
    last = marks[-1] if marks else None
    stop = None
    if last and last[1] >> 30 == 1:
        k, v = last[1] >> 20 & 0x3FF, last[1] >> 16 & 15
        run = 0                                 # how long the same announcement has stood
        for _at, w in reversed(marks):
            if w != last[1]:
                break
            run += 1
        hold = gen.BETWEEN if v else gen.ANNOUNCE
        if not any(at >= last[0] - 16 for at, *_ in results):
            silent = length - last[0]
            if run > hold + 16 or silent > 44100 // 4:
                stop = (k, v, True)
            elif silent < 64 and run < hold + 2 and (k, v) not in seen:      # a later pass, cut short, says nothing
                stop = (k, v, False)
    rows = []
    for k, rung in enumerate(RUNGS):
        tests, verdict, detail = [], "PASS", []
        for v in range(len(VECTORS)):
            runs = seen.get((k, v), [])
            if not runs:
                if not verdict.startswith("STOPPED"):
                    here = stop is not None and stop[:2] == (k, v)
                    verdict = ("STOPPED" if stop[2] else "STOPPED?") if here else "MISSING"
                    detail.append(f"{VECTORS[v][0]}: no result")
                continue
            t = judge(k, v, runs[0])
            t["runs"] = len(runs)
            tests.append(t)
            other = [r for r in runs if judged(k, r) != judged(k, runs[0])]
            if other:
                t["unstable"] = other
                verdict = "UNSTABLE" if verdict in ("PASS", "FLAGS", "FAIL") else verdict
                detail.append(f"{t['vector']}: {len(runs)} runs, not all the same")
            if t["differs"]:
                only = t["differs"] == ["ccr"]
                if verdict in ("PASS", "FLAGS"):
                    verdict = "FLAGS" if only and verdict != "FAIL" else "FAIL"
                show = [f"ccr {ccr_text(t['actual']['ccr'])} want {ccr_text(t['expected']['ccr'])}" if n == "ccr"
                        else f"{n} {t['actual'][n]:06x} want {t['expected'][n]:06x}" if n in t["actual"]
                        else f"{n} {t['actual']['memory'][int(n[4:])]:06x} want {t['expected']['memory'][int(n[4:])]:06x}"
                        for n in t["differs"]]
                detail.append(f"{t['vector']}: " + ", ".join(show[:4]) + (" ..." if len(show) > 4 else ""))
        if rung.wrong:
            caught = verdict == "FAIL" and len(tests) == len(VECTORS) and all(t["differs"] == ["a1"] for t in tests)
            verdict = "CAUGHT" if caught else ("CONTROL FAILED" if tests else verdict)
        rows.append(dict(rung=k, asm=rung.asm, group=rung.group, note=rung.note, verdict=verdict, tests=tests, detail=detail))
    return rows, stop


def form_words():
    """rung -> the assembled words of its form, from this tree's dsp_asm, or {} without it."""
    try:
        import subprocess
        import tempfile
        asm = HERE.parents[1] / "vendor/dsp56300/build/source/dsp_host/dsp_asm"
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "s").write_text("\n".join("        " + r.asm for r in RUNGS) + "\n")
            t = subprocess.run([str(asm), "-in", d + "/s", "-org", "0", "-list"], capture_output=True, text=True).stdout
        lines = [x.split(";")[1].split() for x in t.splitlines() if ";" in x]
        return dict(enumerate(lines)) if len(lines) == len(RUNGS) else {}
    except OSError:
        return {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("capture")
    ap.add_argument("--channels", nargs=2, type=int, help="the pair that carries the track, from 0 (default: found)")
    ap.add_argument("--json", help="write every input, expected and actual state here")
    ap.add_argument("--all", action="store_true", help="print the rungs that passed too")
    ap.add_argument("--record", type=float, metavar="SECONDS", help="record CAPTURE from the unit's USB audio first")
    ap.add_argument("--device", default="Octatrack", help="the input's name, or part of it (default Octatrack)")
    a = ap.parse_args(argv)
    if a.record:
        record(a.capture, a.record, a.device)
    audio = load(a.capture)
    f = find(audio, a.channels)
    if f is None:
        print("no FORM PROBE of this image on any channel pair: is the effect on the track, is the capture of that track "
              "(not through another effect), and was this file built with the image?")
        return 2
    L, R, pair, inv, hits = f
    results, marks = read(L, R, inv)
    print(f"channels {pair[0]} and {pair[1]}{', inverted' if inv else ''}: {hits} frames known, {len(results)} results, image {gen.IMAGE:06x}")
    if not any(w >> 30 == 1 for _, w in marks):
        print("GO is OFF in the whole capture: turn it to RUN and record again")
        return 2
    rows, stop = report(results, marks, len(L))
    for r in rows:
        if r["verdict"] != "MISSING" and (a.all or r["verdict"] not in ("PASS", "CAUGHT")):
            print(f"  [{r['verdict']}] {r['rung']:3d}  {r['asm']}  ({r['group']})")
            for d in r["detail"][:3] if r["verdict"] != "CAUGHT" else []:
                print(f"            {d}")
    missing = [r["rung"] for r in rows if r["verdict"] == "MISSING"]
    if missing:
        print(f"  [MISSING] rungs {', '.join(map(str, missing))}"
              + ("" if stop else f": record a whole pass, {PASS_SECONDS:.0f} s or longer"))
    if stop:
        name = f"rung {stop[0]}, `{RUNGS[stop[0]].asm}`, vector {VECTORS[stop[1]][0]}"
        print(f"THE CORE STOPPED on {name}: later rungs did not run" if stop[2] else
              f"THE CAPTURE ENDS as {name} was about to run. If the recording was not stopped by hand just then, the core "
              "stopped on it and took the USB stream with it: expect the unit to need a power cycle. Record again to be sure")
    n = {}
    for r in rows:
        n[r["verdict"]] = n.get(r["verdict"], 0) + 1
    print(", ".join(f"{c} {v}" for v, c in sorted(n.items())))
    if a.json:
        hexed = lambda s: {q: ([f"{x:06x}" for x in w] if q == "memory" else f"{w:06x}") for q, w in s.items()}  # noqa: E731
        fw = form_words()
        doc = dict(image=f"{gen.IMAGE:06x}", capture=str(a.capture), channels=list(pair), stopped=stop,
                   vectors={v: dict(zip(REGS, (f"{x:06x}" for x in w))) for v, w in VECTORS},
                   scratch=[f"{x:06x}" for x in MEMORY[:SCRATCH]], n=list(N_IN), rungs=[
                       dict(r, words=fw.get(r["rung"]), start=RUNGS[r["rung"]].start, step=RUNGS[r["rung"]].step,
                            m=RUNGS[r["rung"]].mod or M24, tests=[
                           dict(t, r7=f"{t['r7']:06x}", table=f"{t['table']:06x}", line=f"{t['line']:06x}",
                                expected=hexed(t["expected"]), actual=hexed(t["actual"]),
                                **({"unstable": len(t["unstable"])} if "unstable" in t else {})) for t in r["tests"]]) for r in rows])
        pathlib.Path(a.json).write_text(json.dumps(doc, indent=1) + "\n")
        print(f"wrote {a.json}")
    return 0 if set(n) <= {"PASS", "CAUGHT"} and "CAUGHT" in n else 1


if __name__ == "__main__":
    sys.exit(main())
