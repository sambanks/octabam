#!/usr/bin/env python3
"""CF STOPWATCH's five frame-interrupt calls on the unit, read over USB (modules/cf-stopwatch).

    python3 tools/hw/cf_stopwatch.py                 # a line a second, until ctrl-C
    python3 tools/hw/cf_stopwatch.py --for 20 --log run.jsonl

Per second: LOAD METER's CFIRE and the frame interrupt's mean, then each slot's time a frame (µs) and its
longest call since power-up. Slots: FLEX = the FLEX renderer (all its calls in a frame summed), c9b0, 08d4, 4db8,
4bd4 = the frame interrupt's jsr to those stock routines. What the slots leave out of the frame interrupt's
mean is shown as REST. Needs pyusb and a libusb (tools/hw/load_meter.py's note).
Written by Claude (Anthropic).
"""
import argparse
import json
import pathlib
import struct
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
CF_HZ, FRAME_US = 132e6, 1e6 * 16 / 44100
NAMES = ("FLEX", "c9b0", "08d4", "4db8", "4bd4")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--for", dest="secs", type=float, default=0)
    ap.add_argument("--every", type=float, default=1.0)
    ap.add_argument("--log", default="")
    a = ap.parse_args()
    import load_meter as lm
    dev = lm.libusb_device()

    def ctrl(w, off, n):
        return bytes(dev.ctrl_transfer(0xc0, 0x57, w, off, n, timeout=1000))

    def reading():
        sw = struct.unpack(">16I", lm.read_block(ctrl, 3, 64))
        base = lm.decode(lm.read_block(ctrl, 0, lm.STATS_BYTES), lm.read_block(ctrl, 1, lm.DSP_BYTES),
                         bytes(lm.OT_BYTES))
        return time.time(), base, sw

    log = open(a.log, "a") if a.log else None
    prev = reading()
    t0 = prev[0]
    print("cf_stopwatch: a line a second; ctrl-C to stop")
    try:
        while True:
            time.sleep(a.every)
            cur = reading()
            dt = cur[0] - prev[0]
            frames = dt * 1e6 / FRAME_US
            cf = cur[1]["cf"]
            share = cf["share"] or 0
            parts = [f"CFIRE {100 * share:5.1f}% ({share * FRAME_US:5.1f}us)"]
            rec = {"t": round(cur[0] - t0, 2), "cfire": share, "slots": {}}
            used = 0.0
            for s, name in enumerate(NAMES):
                c = [(cur[2][3 * s + i] - prev[2][3 * s + i]) & 0xFFFFFFFF for i in range(2)]
                us = c[1] / CF_HZ * 1e6 / frames
                mx = cur[2][3 * s + 2] / CF_HZ * 1e6
                used += us
                parts.append(f"{name} {us:5.1f}us/{c[0] / frames:3.1f}x max {mx:5.1f}")
                rec["slots"][name] = {"us_frame": us, "calls_frame": c[0] / frames, "max_us": mx}
            parts.append(f"REST {share * FRAME_US - used:5.1f}us")
            print(" | ".join(parts), flush=True)
            if log:
                log.write(json.dumps(rec) + "\n")
                log.flush()
            prev = cur
            if a.secs and cur[0] - t0 >= a.secs:
                break
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
