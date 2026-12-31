#!/usr/bin/env python3
"""ROLLOFF: the Faust model (modules/rolloff/rolloff.dsp) against
the DSP code under dsp_host, sample by sample. Needs faust and g++ on PATH, so
it is not a gate (verify_rolloff.py is, against the integer reference).

    python3 tools/verify/rolloff_faust.py

The model is floating point and the DSP 24-bit, so they agree to the DSP's
rounding, not bit for bit. Each line gives the largest and the RMS difference,
dBFS, over a stereo noise-and-tones signal, 16-sample blocks.
"""
import ctypes
import math
import pathlib
import random
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARCH = r'''
#include <algorithm>
#include <cmath>
#include <map>
#include <string>
#define FAUSTFLOAT double
struct Meta { void declare(const char*, const char*) {} };
struct UI { std::map<std::string, double*> z;
  void openVerticalBox(const char*) {} void openHorizontalBox(const char*) {} void closeBox() {}
  void declare(double*, const char*, const char*) {}
  void addHorizontalSlider(const char* l, double* p, double, double, double, double) { z[l] = p; }
  void addNumEntry(const char* l, double* p, double, double, double, double) { z[l] = p; } };
struct dsp { virtual ~dsp() {} };
<<includeIntrinsic>>
<<includeclass>>
static const char* N[7] = {"LP", "LDEP", "LSLP", "HP", "HDEP", "HSLP", "LINK"};
extern "C" void run(double* l, double* r, double* ol, double* orr, int nb, double* par) {
  mydsp* d = new mydsp; d->init(44100); UI u; d->buildUserInterface(&u);
  for (int b = 0; b < nb; b++) {
    for (int i = 0; i < 7; i++) *u.z.at(N[i]) = par[b * 7 + i];
    double *in[2] = {l + b * 16, r + b * 16}, *o[2] = {ol + b * 16, orr + b * 16};
    d->compute(16, in, o); }
  delete d; }
'''
ORDER = ("LP", "LDEP", "LSLP", "HP", "HDEP", "HSLP", "LINK")

# dsp_host's runner is the gate's own: its source up to the first test
src = (ROOT / "tools/verify/verify_rolloff.py").read_text()
G = {"__name__": "gate", "__file__": str(ROOT / "tools/verify/verify_rolloff.py")}
exec(compile(src[:src.index('print("\\n== the wire ==")')], "verify_rolloff.py", "exec"), G)
FS = G["FS"]

tmp = pathlib.Path(tempfile.mkdtemp(prefix="lffaust."))
(tmp / "arch.cpp").write_text(ARCH)
subprocess.run(["faust", "-double", "-a", str(tmp / "arch.cpp"), str(ROOT / "modules/rolloff/rolloff.dsp"),
                "-o", str(tmp / "lf.cpp")], check=True)
subprocess.run(["g++", "-O2", "-shared", "-fPIC", str(tmp / "lf.cpp"), "-o", str(tmp / "lf.so")], check=True)
LIB = ctypes.CDLL(str(tmp / "lf.so"))


def faust(L, R, events=None, **kw):
    n, nb = len(L), len(L) // 16
    cur = {**G["DEFAULTS"], **kw}
    par = []
    for b in range(nb):
        cur.update((events or {}).get(b * 16, {}))
        par += [float(cur[k]) for k in ORDER]
    D = ctypes.c_double
    a = [(D * n)(*(v / 8388608 for v in ch)) for ch in (L, R)] + [(D * n)(), (D * n)(), (D * len(par))(*par)]
    LIB.run(a[0], a[1], a[2], a[3], nb, a[4])
    return [max(-1.0, min(FS / 8388608, v)) for v in a[2]], [max(-1.0, min(FS / 8388608, v)) for v in a[3]]


N = 16 * 1500
rg = random.Random(7)
L = [int(FS * (0.25 * math.sin(2 * math.pi * 82.4 * i / 44100) + 0.15 * math.sin(2 * math.pi * 1318.5 * i / 44100) + 0.2 * rg.uniform(-1, 1))) for i in range(N)]
R = [int(FS * (0.25 * math.sin(2 * math.pi * 196 * i / 44100) + 0.10 * math.sin(2 * math.pi * 5274 * i / 44100) + 0.2 * rg.uniform(-1, 1))) for i in range(N)]
db = lambda v: 20 * math.log10(max(v, 1e-12))
worst = -999.0


def compare(label, events=None, **kw):
    global worst
    d = G["_run"](L, R, frames=16, events=events, **kw)
    f = faust(L, R, events, **kw)
    e = [d[c][i] / 8388608 - f[c][i] for c in (0, 1) for i in range(N)]
    pk, rms = db(max(map(abs, e))), db(math.sqrt(sum(v * v for v in e) / len(e)))
    worst = max(worst, pk)
    print(f"  {label:58s} largest {pk:7.1f}   rms {rms:7.1f} dBFS")


print("\n== still ==")
compare("both OFF")
compare("LP 1.05 kHz, 6 dB", LP=76)
compare("HP 312 Hz, 12 dB", HP=55, HSLP=1)
compare("LP 2.36 kHz and HP 131 Hz, 1 dB depths", LP=90, HP=40, LDEP=26, HDEP=26)
compare("both at 12 dB, FULL", LP=85, HP=55, LSLP=1, HSLP=1)
compare("LINK, 3 octaves wide", LP=36, HP=60, LINK=1, LSLP=1, HSLP=1)
compare("HP 13.8 Hz alone", HP=1)
compare("HP 10 kHz, LP 20 Hz", HP=115, LP=7)
print("== moving ==")
sine = lambda lo, hi, per: {16 * b: round(lo + (hi - lo) * (0.5 + 0.5 * math.sin(2 * math.pi * b / per))) for b in range(N // 16)}
compare("LINK, an LFO on HP (5 Hz, 4 octaves)", {i: {"HP": v} for i, v in sine(36, 84, 551).items()}, LP=36, LINK=1)
compare("the same at 12 dB, 1 dB depths", {i: {"HP": v} for i, v in sine(36, 84, 551).items()}, LP=36, LINK=1, LSLP=1, HSLP=1, LDEP=26, HDEP=26)
compare("an LFO on LDEP", {i: {"LDEP": v} for i, v in sine(0, 126, 200).items()}, LP=80)
compare("the slopes switched every 1600 samples", {i: {"LSLP": (i // 1600) % 2, "HSLP": (i // 3200) % 2} for i in range(0, N, 1600)}, LP=85, HP=55)
compare("random locks on everything, every 800 samples", {i: {**{k: rg.randrange(128) for k in ("LP", "HP", "LDEP", "HDEP")}, "LSLP": rg.randrange(2), "HSLP": rg.randrange(2), "LINK": rg.randrange(2)} for i in range(0, N, 800)})
print("== round a loop, each fed its own output ==")
for label, kw in (("LP 2.36 kHz, 1 dB a pass", dict(LP=90, LDEP=26)),
                  ("HP 131 Hz and LP 2.36 kHz, 12 dB, 1 dB a pass", dict(HP=40, LP=90, HSLP=1, LSLP=1, HDEP=26, LDEP=26))):
    d, f = (L, R), (L, R)
    for n in range(1, 51):
        d = G["_run"](*d, frames=16, **kw)[:2]
        f = [[v * 8388608 for v in c] for c in faust(*f, **kw)]
        if n in (1, 10, 50):
            e = [(d[c][i] - f[c][i]) / 8388608 for c in (0, 1) for i in range(N)]
            lev = db(math.sqrt(sum((v / 8388608) ** 2 for c in f for v in c) / (2 * N)))
            print(f"  {label:48s} pass {n:2d}  largest {db(max(map(abs, e))):7.1f}   rms {db(math.sqrt(sum(v * v for v in e) / len(e))):7.1f}   (signal rms {lev:.1f}) dBFS")
print(f"worst of the single passes {worst:.1f} dBFS")
