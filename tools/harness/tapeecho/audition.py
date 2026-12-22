"""An original musical A/B for the fixed-setting bench, at matched gain."""

import json

import numpy as np

from dsp import here, simulate
from study import fs, run, stats, wav


def song(which, seconds):
    # Short stabs, sharply struck percussion and a sustained, pitch-sensitive pad.
    rng = np.random.default_rng(116 + which)
    out = np.zeros((fs * seconds, 2))
    t = np.arange(2 * fs) / fs

    def add(start, y, pan=0):
        i = round(start * fs)
        out[i : i + len(y)] += y[:, None] * np.sqrt([1 - pan, 1 + pan])

    def chord(at, notes, gain, decay):
        for j, key in enumerate(notes):
            f = 440 * 2 ** ((key - 69) / 12)
            v = 2 * np.pi * f * t
            att = 0.002 if which != 2 else 0.025
            env = (1 - np.exp(-t / att)) * np.exp(-t / decay)
            env[-2048:] *= np.linspace(1, 0, 2048)
            fm = (1.34 if which != 2 else 0.3) * np.exp(-t / 0.053) * np.sin(2.004 * v)
            s = (
                np.sin(v + fm)
                + 0.32 * np.sin(2 * v + fm)
                + 0.14 * np.sin(3 * v)
                + 0.08 * np.sin(5 * v)
            )
            s += 0.18 * np.sin(v * 1.003)
            add(at + 0.001 * j, gain * env * s / (1 + 0.08 * j), (-1) ** j * 0.32)

    def hit(at, p, vol):
        noise = rng.uniform(-1, 1, len(t))
        if p == "rim":
            y = 0.65 * np.sin(2 * np.pi * 466 * t) * np.exp(-45 * t) + 0.46 * np.sin(
                2 * np.pi * 1420 * t
            ) * np.exp(-99 * t)
            y += noise * np.exp(-290 * t)
        elif p == "hat":
            y = np.diff(noise, prepend=0) * np.exp(-39 * t)
        else:
            y = np.sin(2 * np.pi * (79 * t + 2.7 * (1 - np.exp(-205 * t)))) * np.exp(
                -18 * t
            )
        add(at, y * vol, 0 if p == "tom" else 0.24)

    if which == 0:
        chord(0.018, [50, 57, 60, 65, 76], 0.14, 0.12)
        chord(0.768, [55, 59, 64, 69], 0.14, 0.085)
        chord(1.518, [52, 59, 62, 67, 74], 0.13, 0.12)
        chord(2.268, [50, 57, 60, 65, 76], 0.14, 0.09)
        for t0 in [0.393, 1.393, 2.018, 2.893]:
            hit(t0, "rim", 0.38)
        for t0 in [0.268, 1.018, 1.768, 2.643]:
            hit(t0, "hat", 0.18)
    elif which == 1:
        hit(0.018, "tom", 0.61)
        chord(0.268, [57, 60, 64, 71], 0.19, 0.10)
        hit(0.518, "rim", 0.44)
        hit(0.643, "hat", 0.24)
        chord(1.143, [55, 59, 62, 69], 0.18, 0.13)
        hit(1.518, "tom", 0.61)
        hit(1.768, "hat", 0.29)
        chord(2.018, [53, 57, 60, 67, 76], 0.18, 0.07)
    else:
        chord(0.018, [50, 57, 60, 65, 76], 0.15, 0.42)
        chord(1.518, [53, 60, 64, 69, 79], 0.14, 0.48)
        chord(2.768, [45, 55, 59, 64, 72], 0.13, 0.35)
    return out * 0.74 / np.max(abs(out))


presets = [
    ("Free", 5, [64, 76, 44, 0, 64, 64, 2880, 0]),
    ("Dotted quarter", 7, [126, 76, 25, 1, 92, 64, 2880, 0]),
    ("Worn, wet only", 6, [127, 75, 92, 0, 127, 127, 2880, 0]),
]


def main():
    report = {}
    tracks = [[], [], []]
    pairs = []
    for i, (name, seconds, p) in enumerate(presets):
        raw = song(i, seconds)
        n = len(raw)
        x = np.pad(raw, [(0, (-n) % 16), (0, 0)])
        a = run(x, p, 0)
        b, m = simulate(p, x)
        delta = stats(a, b)
        # Match the raw C levels before applying the common listening gain.
        assert abs(delta["level_delta_dB"]) < 0.1 and delta["error_dB_relative"] < -40, delta
        assert np.max(abs(a)) < 0.99999 and np.max(abs(b)) < 0.99999
        # Both gain factors are identical, no per-render loudness match.
        gain = 0.85 / max(np.max(abs(a)), np.max(abs(b)))
        report[name] = dict(controls=p, seconds=seconds, common_gain=gain, **m, **delta)
        print(name, report[name], flush=True)
        for j, z in enumerate([a, b, x]):
            y = z[:n].copy()
            if j < 2:
                y *= gain
                y[-fs // 2 : -fs // 4] *= np.linspace(1, 0, fs // 2 - fs // 4)[:, None]
                y[-fs // 4 :] = 0
                pairs.append(y)
            tracks[j].append(y)
    for name, pieces in zip(
        ["A-original", "B-DSP", "Dry-input", "Tape-Echo-A-B"], [*tracks, pairs]
    ):
        wav(name, np.concatenate(pieces))
    (here / "audition.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
