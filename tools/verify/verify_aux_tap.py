"""Exercise the linked AUX CONTROL mixer tap against synthetic joined frames in dsp_host."""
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


if __name__ == "__main__":
    bus.FRAMES = 16
    bus.PAD = bus.send_probe.WARMUP_BLOCKS * bus.FRAMES
    with tempfile.TemporaryDirectory(dir=bus.OUT) as tmp:
        bus.SCRATCH = Path(tmp)
        probe()
