"""Run from the study folder after building the host oracle. No unit required."""

import json

from dsp import here, simulate
from study import fs, music, run, stats


def case(name, p, seconds=3.0):
    x = music(seconds)
    x[fs * 2 :] = 0
    a = run(x, p, 0)
    b, meta = simulate(p, x)
    result = {"controls": p, **meta, **stats(a, b)}
    print(name, result, flush=True)
    return result


cases = {
    "short": ([0, 72, 0, 0, 127, 0, 2880, 0], 2.7),
    "free": ([64, 64, 25, 0, 127, 64, 2880, 0], 3.7),
    "worn": ([127, 76, 80, 0, 127, 127, 2880, 0], 3.5),
    "beat500": ([112, 71, 25, 1, 127, 64, 2880, 0], 4),
    "beat750": ([126, 74, 25, 1, 127, 64, 2880, 0], 5.5),
    "beat3000": ([126, 74, 25, 1, 127, 64, 720, 0], 8.5),
    "hot": ([64, 112, 25, 0, 127, 64, 2880, 0], 3.5),
}
if __name__ == "__main__":
    report = {}
    for name, (p, sec) in cases.items():
        result = case(name, p, sec)
        assert abs(result["level_delta_dB"]) < 0.5
        assert result["error_dB_relative"] < -22
        report[name] = result
    (here / "measured.json").write_text(json.dumps(report, indent=2))
