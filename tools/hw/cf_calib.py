#!/usr/bin/env python3
"""CF CALIB's ten kernels on the unit, read over USB (modules/cf-calib).

    python3 tools/hw/cf_calib.py --for 20 --log run.jsonl       # a table every 5 s, then a summary
    python3 tools/hw/cf_calib.py --decode HEX                   # decode 64 bytes of DL_DIAG (a port peek)

Each kernel is 32 operations of one class, timed on DMA timer 3 (132 MHz, 7.58 ns a tick) with interrupts
masked. The table gives each kernel's mean and minimum ticks less EMPTY's (the two timer reads), that as ns
and core cycles (264 MHz) per operation, and the unit's time over the port's. The port runs 0.75 ticks an
instruction (its model clock), so every kernel there reads 24 ticks, 5.7 ns an operation, whatever its
class: `x port` is the factor the port is off by for that class.
Needs pyusb and a libusb (tools/hw/load_meter.py's note).
Written by Claude (Anthropic).
"""
import argparse
import json
import pathlib
import struct
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
TICK_NS = 1e9 / 132e6
OPS = 32
PORT_TICKS_PER_OP = 0.75   # the port's reading of every kernel, 24 ticks for 32 operations
NAMES = ("EMPTY", "ALU", "BRANCH", "HIT", "MISS", "MSEQ", "MST", "UNC", "UNCST", "SRAM")
WHAT = ("two timer reads", "register add", "taken forward branch", "load, cache hit",
        "load, line miss (copyback DDR)", "load every 4 bytes over missed lines", "store to a missed line",
        "load through the uncached alias", "store through the uncached alias", "load from on-chip SRAM")


def decode(raw):
    """DL_DIAG's 16 longs -> (sums[10], mins[10], rounds)."""
    w = struct.unpack(">16I", raw[:64])
    mins = []
    for j in range(5):
        mins += [w[10 + j] >> 16, w[10 + j] & 0xFFFF]
    return list(w[:10]), mins, w[15]


def table(sums, mins, rounds, prev=None):
    """Lines of the table; with `prev` (an earlier decode) the means are over the interval between them."""
    if prev:
        n = (rounds - prev[2]) & 0xFFFFFFFF
        d = [(s - p) & 0xFFFFFFFF for s, p in zip(sums, prev[0])]
    else:
        n, d = rounds, sums
    if not n:
        return ["no rounds yet"], {}
    mean = [x / n for x in d]
    out = [f"{n} rounds; ticks of 7.58 ns, EMPTY ({mean[0]:.1f} mean, {mins[0]} min) taken off the rest",
           f"{'kernel':7} {'mean':>7} {'min':>6} {'ns/op':>7} {'cyc/op':>7} {'x port':>7}  what"]
    rec = {"rounds": n, "kernels": {}}
    for k, name in enumerate(NAMES):
        m = mean[k] - (mean[0] if k else 0)
        mn = mins[k] - (mins[0] if k else 0)
        ns = m * TICK_NS / OPS if k else mean[0] * TICK_NS
        fac = m / (OPS * PORT_TICKS_PER_OP) if k else float("nan")
        out.append(f"{name:7} {m:7.1f} {mn:6d} {ns:7.1f} {ns * 0.264:7.1f} {fac:7.2f}  {WHAT[k]}")
        rec["kernels"][name] = {"mean_ticks": m, "min_ticks": mn, "ns_per_op": ns, "cycles_per_op": ns * 0.264,
                                "x_port": fac}
    return out, rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--for", dest="secs", type=float, default=20)
    ap.add_argument("--every", type=float, default=5.0)
    ap.add_argument("--log", default="")
    ap.add_argument("--decode", default="", help="64 bytes of DL_DIAG as hex: decode and exit")
    a = ap.parse_args()
    if a.decode:
        print("\n".join(table(*decode(bytes.fromhex(a.decode.replace(" ", ""))))[0]))
        return
    import load_meter as lm
    dev = lm.libusb_device()

    def read():
        def ctrl(w, off, n):
            return bytes(dev.ctrl_transfer(0xc0, 0x57, w, off, n, timeout=1000))
        return decode(lm.read_block(ctrl, 3, 64))

    log = open(a.log, "a") if a.log else None
    first = read()
    t0 = time.time()
    print(f"cf_calib: {a.secs:.0f} s, a table every {a.every:.0f} s")
    prev = first
    try:
        while time.time() - t0 < a.secs:
            time.sleep(a.every)
            cur = read()
            lines, rec = table(*cur, prev=prev)
            print("\n".join(lines) + "\n", flush=True)
            if log and rec:
                rec["t"] = round(time.time() - t0, 1)
                log.write(json.dumps(rec) + "\n")
                log.flush()
            prev = cur
    except KeyboardInterrupt:
        pass
    cur = read()
    lines, rec = table(*cur, prev=first)
    print("== the whole run ==\n" + "\n".join(lines))
    if log and rec:
        rec["summary"] = True
        log.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
