#!/usr/bin/env python3
"""The LFO WAVES usage diagram: one cycle of each of the twelve waveforms, drawn from the module's model.

    python3 tools/site/gen_lfo_waves_diagram.py [--check]

Writes docs/site/img/lfo-waves/waves.svg. `--check` writes nothing and exits 1 when the file is not what this
would write (verify_lfo_waves_unit asks the same through `stale()`): the picture is
modules/lfo-waves/lfo_waves_ref.py, the model the module's gates hold unit.s to, so it cannot drift from the
firmware. SRND, +RND and -RND are one LFO's generator over the same cycle, so the three can be compared.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules/lfo-waves"))
import lfo_waves_ref as ref  # noqa: E402

OUT = ROOT / "docs/site/img/lfo-waves/waves.svg"
COLS, CELL_W, CELL_H = 4, 262, 166
PAD, HEAD = 26, 84                      # the page's margin, the title block's height
GUTTER, PLOT_W, PLOT_H = 44, 204, 100   # a cell's label gutter, and its plot
W = 2 * PAD + COLS * CELL_W
H = HEAD + -(-len(ref.WAVES) // COLS) * CELL_H + PAD
SAMPLES = 2048
MONO = "ui-monospace, Menlo, Consolas, monospace"


def curves():
    """{waveform: [its value, -1..1, at SAMPLES places of one cycle]}."""
    phases = [round((k + 0.5) * ref.FULL / SAMPLES) for k in range(SAMPLES)]
    out = {name: [ref.shape(name, p) / ref.FULL for p in phases] for name in ref.WAVES if name not in ref.RANDOM}
    state, runs = ref.State(last=0x012d3d16, before=0x29a), {}     # LFO 1's seeds
    for _cycle in range(2):                                         # the first to warm up, the second drawn
        runs = {name: [] for name in ref.RANDOM}
        for k, p in enumerate(phases):
            state.phase = p
            state.draw(k == 0)
            for name in ref.RANDOM:
                runs[name].append(ref.owed(name, p, state.last, state.before) / ref.FULL)
    out.update(runs)
    return out


def simplify(points, tolerance=0.06):
    """Ramer-Douglas-Peucker: the corners of a polyline, to `tolerance` of a pixel."""
    keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x0, y0), (x1, y1) = points[a], points[b]
        span = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 or 1.0
        far, at = 0.0, None
        for i in range(a + 1, b):
            d = abs((x1 - x0) * (y0 - points[i][1]) - (x0 - points[i][0]) * (y1 - y0)) / span
            if d > far:
                far, at = d, i
        if at is not None and far > tolerance:
            keep.add(at)
            stack += [(a, at), (at, b)]
    return [points[i] for i in sorted(keep)]


def cell(name, wave, values, x, y):
    left, top = x + GUTTER, y + 34
    mid = top + PLOT_H / 2
    points = simplify([(left + PLOT_W * k / (SAMPLES - 1), mid - v * PLOT_H / 2) for k, v in enumerate(values)])
    line = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    return f"""  <g>
    <text class="name" x="{left}" y="{y + 20}">{name}</text>
    <text class="num" x="{left + PLOT_W}" y="{y + 20}" text-anchor="end">WAVE {wave}</text>
    <path class="edge" d="M{left} {top}h{PLOT_W}M{left} {top + PLOT_H}h{PLOT_W}"/>
    <path class="zero" d="M{left} {mid:g}h{PLOT_W}"/>
    <text class="axis" x="{left - 6}" y="{top + 4}" text-anchor="end">+DEP</text>
    <text class="axis" x="{left - 6}" y="{mid + 4:g}" text-anchor="end">knob</text>
    <text class="axis" x="{left - 6}" y="{top + PLOT_H + 4}" text-anchor="end">-DEP</text>
    <polygon class="wash" points="{left},{mid:g} {line} {left + PLOT_W},{mid:g}"/>
    <polyline class="wave" points="{line}"/>
  </g>
"""


def svg():
    data = curves()
    cells = "".join(cell(name, ref.FIRST + i, data[name], PAD + (i % COLS) * CELL_W, HEAD + (i // COLS) * CELL_H)
                    for i, name in enumerate(ref.WAVES))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">
  <title>The twelve LFO WAVES waveforms over one cycle</title>
  <rect width="{W}" height="{H}" fill="#fff"/>
  <style>
    .title {{ font: 700 22px {MONO}; fill: #111; }}
    .key {{ font: 13px {MONO}; fill: #333; }}
    .name {{ font: 700 17px {MONO}; fill: #111; }}
    .num {{ font: 12px {MONO}; fill: #555; }}
    .axis {{ font: 10px {MONO}; fill: #666; }}
    .edge {{ stroke: #c4c4c4; stroke-width: 1; fill: none; }}
    .zero {{ stroke: #777; stroke-width: 1; fill: none; }}
    .wash {{ fill: #111; fill-opacity: .09; stroke: none; }}
    .wave {{ stroke: #111; stroke-width: 2.2; fill: none; stroke-linejoin: round; stroke-linecap: round; }}
  </style>
  <text class="title" x="{PAD + GUTTER}" y="34">LFO WAVES: one cycle of each waveform</text>
  <text class="key" x="{PAD + GUTTER}" y="56">Middle line: the knob's value, where the parameter sits with no LFO. Top and bottom: as far as DEP pushes it.</text>
  <text class="key" x="{PAD + GUTTER}" y="74">SRND, +RND and -RND are drawn over the same sixteen random values.</text>
{cells}</svg>
"""


def stale():
    """Whether the checked-in diagram is not what the model draws now."""
    return not OUT.is_file() or OUT.read_text() != svg()


def main():
    if "--check" in sys.argv[1:]:
        if stale():
            print(f"{OUT.relative_to(ROOT)} is stale: python3 tools/site/gen_lfo_waves_diagram.py")
            return 1
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg())
    print(f"wrote {OUT.relative_to(ROOT)} ({len(svg())} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
