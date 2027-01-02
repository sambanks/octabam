"""Exercise the linked AUX CONTROL mixer tap against synthetic joined frames in dsp_host, the gains it leaves
for the SEND effect, and SEND following them."""
from pathlib import Path
import tempfile
import struct

import verify_aux_returns as returns
from verify_aux_returns import bus


def levels(i, active):
    if i not in active:
        return 0, 0
    if len(active) == 3:
        return (37+i if i != 4 else 0, 96-i if i != 1 else 0)
    return 37+i, 96-i


def fixture(master, post, active):
    lines = ["rts", "move r0,x:>$9800"]
    for i in range(8):
        lines += [f"move #>${0x9400+32*i:x},r0", f"move #>${74+i:x},r1",
                  "move #20,n1", f"move #>${((-1)**i*(i+1)*0x10000) & 0xffffff:x},a",
                  "move #>$10000,x0",
                  f"move #>${i*0x10000:x},b",
                  f"do #16,>slot{i}", "move a,x:(r0)+", "move x0,x:(r0)+",
                  "move b,y:(r1)+n1", "add x0,b", f"slot{i}:"]
    lines += ["move #>$9400,r0", "move r0,x:>$204",
              "move #>$9600,r0", "move r0,x:>$205",
              "move #>$9700,r0", "move r0,x:>$207",
              f"move #>${0x400 if master else 0:x},a", "move a,x:>$977e",
              "move #>$30,a", "move a,y:>$36000",
              "move #>$36031,r2", "move #>$36188,r4", "move #>$1,a",
              "move a,y:>$360ca", "move a,y:>$36086", "move #>$123,a", "do #16,>clearbus",
              "move a,y:(r2)+", "move a,y:(r4)+", "clearbus:"]
    for half in range(2):
        words = [0x5a02 + half]
        for i in range(4*half, 4*half+4):
            delay, verb = levels(i, active)
            words.append(delay * 256 + verb)
        words.append(half * 4 + post[0] + 2 * post[1])
        for j, value in enumerate(words):
            lines += [f"move #>${0xab0000 + value:x},a", f"move a,x:>${0x963a+j:x}"]
        lines += ["move #>$HOOK,r4", "nop", "jsr (r4)"]
    # Seed both counts and accumulators as if an existing SEND already
    # contributed. Fold the counts into each sample to expose silent clients.
    lines += ["move y:>$360ca,x1", "move y:>$36086,y1", "move x:>$9800,r0", "move #>$36031,r2", "move #>$36188,r4",
              "do #16,>capture", "move y:(r2)+,a", "add x1,a", "move a,x:(r0)+",
              "move y:(r4)+,a", "add y1,a", "move a,x:(r0)+", "capture:", "rts"]
    return "\n".join(s if s.endswith(":") else "        "+s for s in lines)+"\n"


CELLS = 0x36092          # Y: 3 words a track, what TAP takes off SEND's DEL and REV (1/4 less the gain)
ACCS = (0x36001, 0x36158)  # Y: the delay's and the reverb's accumulators, eight buffers of 16


def dump(mems, insts, lo, n, extra):
    path = bus.SCRATCH / "y.bin"
    bus.run(mems, insts, extra=[*extra, "-dumpy", f"{lo:x},{lo+n:x},{path}"])
    raw = path.read_bytes()
    size = len(raw) // n
    assert size in (3, 4), len(raw)
    return [int.from_bytes(raw[i:i+size], "little") & 0xffffff for i in range(0, len(raw), size)]


def send_follows(mems):
    """SEND's level into both accumulators at unity, half and zero MAIN gain, in every slot that sends."""
    for core, positions in ((0, range(3)), (1, range(4))):
        for pos in positions:
            track = 3 * (4 * (1 - core) + pos)
            insts = [bus.Inst("SEND", core, pos, fed=True, DEL=100, REV=50)]
            if core:      # core A's position 0 turns the buffers over
                insts.append(bus.Inst("SEND", 0, 0))
            peaks = []
            for off in (0, 0x100000, 0x200000):
                poke = f"{CELLS+track:x}={off:x},{CELLS+track+1:x}={0x200000-off:x}"
                row = []
                for base in ACCS:
                    words = dump(mems, insts, base, 128, ["-pokey", poke])
                    row.append(max(min(w, 0x1000000 - w) for w in words))
                peaks.append(row)
            (d0, r0), (d1, r1), (d2, r2) = peaks
            assert d0 > 1000 and abs(d1 - d0 / 2) <= 2 and d2 == 0, (core, pos, peaks)
            assert r2 > 500 and abs(r1 - r2 / 2) <= 2 and r0 == 0, (core, pos, peaks)
    print("SEND follows the tap gains in all seven slots")


def probe():
    bus.BLOCKS = bus.PAD // 16 + 2
    bus.tone_file(bus.SCRATCH / "tone.raw", bus.BLOCKS)
    mems = {i: bus.send_probe.dump_mem(bus.IMAGE, bus.SCRATCH / f"{c}.mem", c)
            for i, c in enumerate("AB")}
    original = mems[0].read_bytes()
    pos = 0
    hook = None
    while pos + 9 <= len(original):
        space, base, count = struct.unpack_from("<BII", original, pos)
        pos += 9
        if not hook and space == 0 and base <= 0x2d5 and base+count > 0x2d6:
            jsr, hook = struct.unpack_from("<II", original, pos + 4*(0x2d5-base))
            assert jsr == 0x0bf080
        pos += 4*count
    assert hook, "missing AUX CONTROL hook"
    for master in (False, True):
        for post in ((False, False), (False, True), (True, False), (True, True)):
            for active in (set(), {7}, {1, 4, 6}, set(range(8))):
                adapter = returns.assemble_adapter(fixture(master, post, active).replace("HOOK", f"{hook:x}"))
                mems[0].write_bytes(adapter + original)
                if active == {7}:
                    cells = dump(mems, [bus.Inst("SEND", 0, 0)], CELLS, 24, ["-init", "7000", "-proc", "7001"])
                    want = [v for i in range(8) for v in
                            (*((0x200000 - ((i+15) << 16)) & 0xffffff if p else 0 for p in post), 0)]
                    assert cells == want, (master, post, cells, want)
                streams, = bus.run(mems, [bus.Inst("SEND", 0, 0)],
                                   extra=["-init", "7000", "-proc", "7001"])
                for side, samples in enumerate(streams):
                    assert len(samples) == 32
                    for j, actual in enumerate(samples):
                        expected = 0x123
                        count = 1
                        for i in active:
                            if master and i == 7:
                                continue
                            mono = (1 + (-1)**i * (i+1)) << 15
                            gain = (i+j%16) << 16 if post[side] else 1 << 21
                            level = levels(i, active)[side] << 16
                            count += int(level != 0)
                            expected += (((mono * gain) >> 23) * level) >> 24
                        expected += min(8, count)
                        assert actual == expected, (master, post, active, side, j, actual, expected)
            print("master", master, "post", post, "exact")
    mems[0].write_bytes(original)
    send_follows(mems)


if __name__ == "__main__":
    bus.FRAMES = 16
    bus.PAD = bus.send_probe.WARMUP_BLOCKS * bus.FRAMES
    with tempfile.TemporaryDirectory(dir=bus.OUT) as tmp:
        bus.SCRATCH = Path(tmp)
        probe()
