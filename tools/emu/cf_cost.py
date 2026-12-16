#!/usr/bin/env python3
"""Print a CF COST report (ot_emu --cf-cost FILE) as a table: per interrupt mask, the unit time it estimates.

    ./out/emu/ot_emu ... --sequencer --frames 2000 --cf-cost out/cost.json
    python3 tools/emu/cf_cost.py out/cost.json [--frames 2000]

Mask 5 is the frame interrupt and everything it calls; its per-pass figure is what LOAD METER's CFIRE reads
on a unit. `port` is the instructions at one cycle each (264 MHz); `est` adds what the instructions' memory
classes cost on a unit (tools/emu/ot_emu/cfcost.h has the prices and where each comes from). Per frame
counts follow. Every mask is divided by mask 5's passes (the frames), or by `--frames`.
Written by Claude (Anthropic).
"""
import argparse
import json

FRAME_NS = 1e9 * 16 / 44100
CLASSES = ("dmiss_ld", "dmiss_st", "dirty_evict", "unc_ld", "unc_st", "sram", "periph", "flexbus", "imiss",
           "fwd_taken", "dma_m2m", "dma_bytes")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("report")
    ap.add_argument("--frames", type=float, default=0)
    a = ap.parse_args()
    d = json.load(open(a.report))
    frames = a.frames or d["masks"].get("5", {}).get("passes") or 1
    for m, v in d["masks"].items():
        n = frames
        print(f"mask {m}: {v['insns'] / n:8.0f} insns  port {v['port_ns'] / n / 1e3:6.1f} us  "
              f"est {v['est_ns'] / n / 1e3:6.1f} us ({100 * v['est_ns'] / n / FRAME_NS:5.1f}% of a frame)  "
              f"a frame, over {n:.0f}")
        print("        " + "  ".join(f"{k} {v.get(k, 0) / n:.1f}" for k in CLASSES if v.get(k, 0)))


if __name__ == "__main__":
    main()
