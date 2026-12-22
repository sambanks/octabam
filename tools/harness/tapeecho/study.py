"""Candidate history comparison using only Tape Echo's unchanged host reference.
Compile probe.c and cpu.c together as a shared library. Python 3 and NumPy.
"""

import ctypes as C
import json
import os
import wave
from pathlib import Path

import numpy as np

here = Path(os.environ["TAPE_RESULTS"])
Q = 2**31
fs = 44100
proc = C.CDLL(str(here / "probe.so")).render
proc.restype = None
proc.argtypes = [C.c_void_p, C.c_void_p, C.c_int, C.c_int, C.c_void_p, C.c_void_p]


def run(signal, params, mode):
    assert signal.shape == (len(signal), 2) and len(signal) % 16 == 0
    assert mode in (0, 1, 2, 3) and np.isfinite(signal).all()
    a = np.rint(signal * (2**23)).clip(-(2**23), 2**23 - 1).astype(np.int32) * np.int32(
        256
    )
    a = np.ascontiguousarray(a)
    k = np.ascontiguousarray(
        np.broadcast_to(params, (len(signal) // 16, 8)), dtype=np.uint32
    )
    d = 2 if mode == 3 else 6
    m = np.arange(-32, 33)
    fir = np.sinc(m / d) * np.kaiser(65, 7)
    fir /= fir.sum()
    p = np.arange(-5, 7) - np.arange(d).reshape(-1, 1) / d
    filt = np.sinc(p) * np.i0(6 * np.sqrt(np.maximum(0, 1 - (p / 6) ** 2))) / np.i0(6)
    filt /= filt.sum(1, keepdims=True)
    proc(a.ctypes.data, k.ctypes.data, len(k), mode, fir.ctypes.data, filt.ctypes.data)
    return a.astype(np.float64) / Q


def music(duration):
    n = round(duration * fs / 16) * 16
    x = np.zeros((n, 2))
    t = np.arange(int(0.45 * fs)) / fs
    rng = np.random.default_rng(411)
    # A short original chord, a low tom, and bright hats with gaps for the tail.
    for j in (0, 3, 6, 8, 11, 14, 16, 19, 22, 24, 27, 30):
        i = round(j * fs / 8)
        if i + len(t) > n:
            break
        if j % 8 == 0:
            s = sum(
                (
                    np.sin(2 * np.pi * f * t)
                    + 0.18 * np.sin(2 * np.pi * f * 3 * t)
                    + 0.09 * np.sin(2 * np.pi * f * 5 * t)
                )
                for f in [220, 329.63, 523.25, 783.99]
            )
            s = 0.14 * s * np.exp(-11 * t) * (1 - np.exp(-3000 * t))
        elif j % 8 == 3:
            s = (
                0.56
                * np.sin(2 * np.pi * (122 * t + 3.1 * (1 - np.exp(-175 * t))))
                * np.exp(-22 * t)
            )
        else:
            s = 0.14 * np.diff(rng.uniform(-1, 1, len(t) + 1)) * np.exp(-43 * t)
        x[i : i + len(t)] += s[:, None] * np.array([1, 0.86] if j % 3 else [0.88, 1])
    return x


def wav(name, x):
    with wave.open(str(here / (name + ".wav")), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(fs)
        pcm = np.rint(x * (2**23)).clip(-(2**23), 2**23 - 1).astype("<i4")
        f.writeframes(pcm.view("u1").reshape(-1, 4)[:, :3].tobytes())


def rms(x):
    return float(np.mean(x * x) ** 0.5)


def db(v):
    return round(float(20 * np.log10(max(v, 1e-12))), 3)


def stats(a, b):
    return {
        "error_dB_relative": db(rms(b - a) / rms(a)),
        "level_delta_dB": db(rms(b) / rms(a)),
        "correlation": round(float(np.corrcoef(a[:, 0], b[:, 0])[0, 1]), 7),
        "error_dBFS": db(rms(b - a)),
        "peak_reference": db(abs(a).max()),
        "peak_candidate": db(abs(b).max()),
    }


def main():
    x = music(9)
    rows = np.tile([64, 68, 25, 0, 127, 64, 2880, 0], (len(x) // 16, 1))
    steps = np.arange(len(rows)) * 16 / fs
    rows[:, 0] = np.rint(63 + 60 * np.sin(steps * 4))
    rows[steps >= 1.5, 3] = 1
    rows[(steps >= 1.5) & (steps < 3), 0] = 122
    rows[steps >= 3, 0] = 74
    tests = {
        "free_short": [0, 64, 25, 0, 127, 0, 2880, 0],
        "free_mid": [64, 64, 25, 0, 127, 64, 2880, 0],
        "free_worn": [127, 80, 127, 0, 127, 127, 2880, 0],
        "beat_250": [75, 72, 25, 1, 127, 64, 2880, 0],
        "beat_500": [112, 72, 25, 1, 127, 64, 2880, 0],
        "beat_750": [122, 72, 25, 1, 127, 64, 2880, 0],
        "beat_3000": [122, 72, 25, 1, 127, 64, 720, 0],
        "moving": rows,
        "hot_feedback": [64, 112, 25, 0, 127, 64, 2880, 0],
    }
    report = {}
    for name, p in tests.items():
        a = run(x, p, 0)
        b = run(x, p, 2)
        result = stats(a, b)
        if name.startswith("free"):
            result["half_rate_storage_error_dB"] = stats(a, run(x, p, 3))[
                "error_dB_relative"
            ]
        print(name, result, flush=True)
        report[name] = result
    # Timestamp check on every division at both tempo extremes and 120.
    ticks = [3, 4, 6, 8, 12, 16, 18, 24, 32, 36, 48, 72]
    timings = []
    for tempo in [30, 120, 300]:
        for div, tick in enumerate(ticks):
            p = [(div * 128 + 11) // 12, 0, 0, 1, 127, 64, tempo * 24, 0]
            target = round(44100 * 60 * tick / 48 / tempo)
            impulse = np.zeros((((target + 320) // 16 + 1) * 16, 2))
            impulse[112] = 0.5
            ids = [int(np.argmax(abs(run(impulse, p, m)[:, 0]))) for m in [0, 2]]
            timings.append(
                {
                    "bpm": tempo,
                    "division": div,
                    "target": target,
                    "peaks": ids,
                    "delta": ids[1] - ids[0],
                }
            )
    print("peak sample offsets", sorted({t["delta"] for t in timings}))
    assert all(abs(t["delta"]) <= 2 for t in timings)
    report["timings"] = timings
    dry = run(x, [64, 64, 25, 0, 0, 64, 2880, 0], 2)
    assert np.array_equal(dry, np.rint(x * 2**23) / 2**23)
    report["dry_equal"] = True
    (here / "results.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
