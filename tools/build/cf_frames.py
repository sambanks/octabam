#!/usr/bin/env python3
"""Which frames went long, from the port's per-frame ColdFire counts (`ot_emu --frame-profile FILE`).

    python3 tools/build/cf_frames.py FILE [--top N] [--over PCT] [--from MS] [--to MS] [--plot OUT.txt] [--json OUT]
    python3 tools/build/cf_frames.py --selftest

The port writes one row per frame interrupt taken: the frame count, the emulated ms at its start and the
instructions the ColdFire ran under each SR interrupt mask (0..7) until the next frame interrupt. At the port's
`--ips` (instructions a sample, 3990 by default) a frame is ips x 16 instructions, so:

  isr%    = instructions at mask 5 and 6 / a frame's budget: the frame interrupt (mask 5, what LOAD METER's CFIRE
            bar times on the unit) and the interrupts above it that preempt it (mask 6: USB, the card)
  mask7%  = instructions at mask 7: interrupts held off, mostly short critical sections in task code
            (`move #0x2700,%sr` ... `move %d0,%sr`). Counted apart from isr%: a frame full of short ones is
            not one long one, and only a long one delays the next frame interrupt (total% says when it did)
  total%  = every instruction in the row / the budget. A row is the time from one frame interrupt to the next, so
            total% above 100 means the next frame interrupt was taken late: the frame interrupt itself ran past
            its period, or something held the mask up

The report: the run's mean and worst isr%, the worst frames with their ms, and the WINDOWS -- runs of frames whose
isr% is at or above --over (default: twice the run's median, at least 50%), each with the `--coverage-window` that
captures it. Run the port again with that window and `--coverage` (and OT_PROFILE_LEVELS) to see the code that ran
in those frames, then `cf_scan.py profile` to name the modules (docs/contributing/CF_SCAN.md).

The counts are instructions, not cycles: a frame of heavy EMAC work costs more cycles than a frame of moves.
`cf_scan.py price` prices one routine's instructions in cycles.
"""
import argparse
import json
import pathlib
import re
import statistics
import sys

FRAME_SAMPLES = 16
HEADER_IPS = re.compile(r"ips\s+([0-9.]+)")


def load(path):
    """(ips, rows): rows are dicts {frame, ms, mask: [8 counts], isr, total}."""
    ips = 3990.0
    rows = []
    for line in pathlib.Path(path).read_text().splitlines():
        if line.startswith("#"):
            m = HEADER_IPS.search(line)
            if m:
                ips = float(m.group(1))
            continue
        f = line.split()
        if len(f) != 10:
            continue
        mask = [int(x) for x in f[2:]]
        rows.append({"frame": int(f[0]), "ms": float(f[1]), "mask": mask,
                     "isr": mask[5] + mask[6], "total": sum(mask)})
    return ips, rows


def windows(rows, over, budget, gap=2):
    """Runs of rows with isr >= over% of budget; rows within `gap` frames of each other join one window."""
    hot = [i for i, r in enumerate(rows) if r["isr"] * 100.0 / budget >= over]
    out = []
    for i in hot:
        if out and i - out[-1][1] <= gap + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    res = []
    for a, b in out:
        seg = rows[a:b + 1]
        res.append({"from_ms": seg[0]["ms"], "to_ms": rows[b + 1]["ms"] if b + 1 < len(rows) else seg[-1]["ms"] + 0.363,
                    "frames": len(seg), "first_frame": seg[0]["frame"],
                    "peak_isr_pct": max(r["isr"] for r in seg) * 100.0 / budget,
                    "peak_total_pct": max(r["total"] for r in seg) * 100.0 / budget,
                    "isr_instructions": sum(r["isr"] for r in seg)})
    return res


def report(ips, rows, top=10, over=None, out=sys.stdout):
    budget = ips * FRAME_SAMPLES
    if not rows:
        print("cf_frames: no rows", file=out)
        return {}
    isr = [r["isr"] * 100.0 / budget for r in rows]
    tot = [r["total"] * 100.0 / budget for r in rows]
    med = statistics.median(isr)
    if over is None:
        over = max(50.0, 2.0 * med)
    s = {"frames": len(rows), "from_ms": rows[0]["ms"], "to_ms": rows[-1]["ms"], "budget": budget,
         "isr_mean_pct": statistics.fmean(isr), "isr_median_pct": med, "isr_max_pct": max(isr),
         "late_frames": sum(1 for t in tot if t > 100.5), "over_pct": over}
    print(f"frames {s['frames']}  ms {s['from_ms']:.1f}..{s['to_ms']:.1f}  budget {budget:.0f} instructions a frame "
          f"(ips {ips:g})", file=out)
    m7 = [r["mask"][7] * 100.0 / budget for r in rows]
    s["mask7_mean_pct"], s["mask7_max_pct"] = statistics.fmean(m7), max(m7)
    print(f"frame interrupt (mask 5-6): mean {s['isr_mean_pct']:.1f}%  median {med:.1f}%  worst {s['isr_max_pct']:.1f}%",
          file=out)
    print(f"interrupts masked (mask 7): mean {s['mask7_mean_pct']:.1f}%  worst {s['mask7_max_pct']:.1f}%", file=out)
    print(f"rows longer than a frame (the next frame interrupt late): {s['late_frames']}", file=out)
    print(f"\nworst {top} frames by the frame interrupt's share:", file=out)
    print("   frame         ms    isr%  mask7%  total%   mask0   mask5   mask6   mask7", file=out)
    for r in sorted(rows, key=lambda r: -r["isr"])[:top]:
        m = r["mask"]
        print(f"{r['frame']:8d} {r['ms']:10.2f} {r['isr'] * 100.0 / budget:7.1f} {m[7] * 100.0 / budget:7.1f} "
              f"{r['total'] * 100.0 / budget:7.1f} "
              f"{m[0]:7d} {m[5]:7d} {m[6]:7d} {m[7]:7d}", file=out)
    w = windows(rows, over, budget)
    s["windows"] = w
    print(f"\nwindows at isr% >= {over:.0f} ({len(w)}):", file=out)
    for x in w[:top * 2]:
        print(f"  {x['from_ms']:10.2f}..{x['to_ms']:<10.2f} {x['frames']:4d} frames  peak isr {x['peak_isr_pct']:.0f}%  "
              f"peak total {x['peak_total_pct']:.0f}%   --coverage-window {x['from_ms']:.1f}:{x['to_ms']:.1f}", file=out)
    if len(w) > top * 2:
        print(f"  ... {len(w) - top * 2} more (--json has all)", file=out)
    return s


def plot(ips, rows, path, width=100):
    """A text timeline: one line per bucket of frames, the bucket's worst isr% as a bar."""
    budget = ips * FRAME_SAMPLES
    n = max(1, len(rows) // 400)
    lines = []
    for i in range(0, len(rows), n):
        seg = rows[i:i + n]
        pk = max(r["isr"] for r in seg) * 100.0 / budget
        lines.append(f"{seg[0]['ms']:10.1f} {pk:6.1f}% " + "#" * min(width, int(pk * width / 100.0)))
    pathlib.Path(path).write_text("\n".join(lines) + "\n")


def selftest():
    import io
    import tempfile
    ips = 100.0       # 1600 instructions a frame
    lines = ["# ot_emu --frame-profile; ips 100 (1600 instructions a frame)", "# frame ms m0 m1 m2 m3 m4 m5 m6 m7"]
    for f in range(100):
        isr = 1200 if f in (40, 41, 43) else 400
        lines.append(f"{f} {f * 0.3628:.3f} {1600 - isr} 0 0 0 0 {isr} 0 0")
    lines.append("100 36.28 2000 0 0 0 0 1400 0 0")   # a late row: total 3400 > 1600
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "fp.txt"
        p.write_text("\n".join(lines) + "\n")
        ips2, rows = load(p)
        assert ips2 == ips and len(rows) == 101, (ips2, len(rows))
        s = report(ips2, rows, out=io.StringIO())
        assert abs(s["isr_median_pct"] - 25.0) < 1e-9, s
        assert s["late_frames"] == 1, s
        w = s["windows"]
        assert len(w) == 2 and w[0]["first_frame"] == 40 and w[0]["frames"] == 4 and w[1]["first_frame"] == 100, w
        plot(ips2, rows, pathlib.Path(d) / "plot.txt")
    print("cf_frames selftest: ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--over", type=float, help="window threshold, isr%% (default: 2x the median, at least 50)")
    ap.add_argument("--from", dest="lo", type=float, help="only rows at or after this ms")
    ap.add_argument("--to", dest="hi", type=float, help="only rows before this ms")
    ap.add_argument("--plot", help="write a text timeline here")
    ap.add_argument("--json", help="write the summary and every window here")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.file:
        ap.error("FILE is required")
    ips, rows = load(a.file)
    rows = [r for r in rows if (a.lo is None or r["ms"] >= a.lo) and (a.hi is None or r["ms"] < a.hi)]
    s = report(ips, rows, a.top, a.over)
    if a.plot:
        plot(ips, rows, a.plot)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(s, indent=1) + "\n")


if __name__ == "__main__":
    main()
