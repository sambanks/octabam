"""Exercise DSP timing, resident state and splits. No device or firmware."""

import json

import numpy as np

from dsp import here, simulate
from study import run

data = []
for tempo, time in [
    (t, (i * 128 + 11) // 12) for t in (300, 120, 30) for i in range(12)
]:
    p = [time, 64, 0, 1, 127, 64, tempo * 24, 0]
    ticks = [3, 4, 6, 8, 12, 16, 18, 24, 32, 36, 48, 72][time * 12 // 128]
    delay = round(44100 * 60 * ticks / (48 * tempo))
    x = np.zeros(((delay // 16 + 64) * 16, 2))
    x[400] = 0.5
    a = run(x, p, 0)
    b, meta = simulate(p, x, split=7)
    ia, ib = [int(np.argmax(np.abs(y[:, 0]))) for y in (a, b)]
    print(tempo, time, meta, ia, ib, flush=True)
    assert max(abs(ia - ib), abs(ib - 400 - delay)) < 10
    assert np.max(np.abs(b[: delay - 100])) < 2e-5
    data.append(
        {
            "bpm": tempo,
            "time": time,
            "nominal": delay,
            "reference_peak": ia,
            "dsp_peak": ib,
            **meta,
        }
    )
(here / "timing.json").write_text(json.dumps(data, indent=2))
r = np.random.default_rng(42)
x = r.integers(-(2**23), 2**23, size=(16384, 2)) / 2**23
p = [64, 77, 44, 0, 0, 64, 2880, 0]
b, m = simulate(p, x, split=1, dual=True)
assert np.array_equal(b, x)
print("Both cores dry at MIX zero, exact", flush=True)
for p, n in [
    ([64, 72, 44, 0, 127, 64, 2880, 0], 25600),
    ([126, 72, 44, 1, 127, 64, 2880, 0], 55296),
]:
    x = r.integers(-(2**23), 2**23, size=(n, 2)) / 2**23
    a, m = simulate(p, x, dirty=0x5A)
    b, m2 = simulate(p, x, split=1, dirty=0xA5)
    assert np.array_equal(a, b) and abs(b).max() > 0.01
    print("Split 1 + dirty + ring wrap match", p, m, m2, flush=True)
