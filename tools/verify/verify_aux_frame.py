"""Run both linked frame hooks: with and without T1/T5 in the call list, and from every start-up offset
between core B's block label and core A's rotation."""
import re
import struct

import verify_aux_returns as returns
from verify_aux_returns import bus

# Core A mixes MAIN between the frame head and its first track, so core B's label hook always reads the
# rotation before core A flips it. The pad keeps that order under every skew below.
SKEWS = (0, -250, 333)
PAD = 0x7100


def hooks(log):
    """The linked entries: aux_frame on core A and B, and core B's aux_label."""
    frames = re.findall(r"HOOK .* AUX FRAME aux_frame P:0x([0-9a-f]+)", log)
    label = re.findall(r"HOOK .* AUX FRAME aux_label P:0x([0-9a-f]+)", log)
    assert len(frames) == 2 and len(label) == 1, (frames, label)
    return frames, label[0]


def add_pad(mem):
    mem.write_bytes(returns.assemble_adapter("        nop\n" * 400 + "        rts\n", PAD) + mem.read_bytes())


def probe():
    mems = returns.build("aux-frame")
    frames, label = hooks((bus.SCRATCH / "aux-frame.log").read_text())
    mems = returns.adapter(mems, "main", "aux-frame")
    add_pad(mems[0])
    # Supply a no-op harness init on B too. The frame hooks own engine init.
    linked = returns.assemble_adapter("        rts\n") + mems[1].read_bytes()

    def start(offset):
        """Core B's label as a boot leaves it, against a rotation of 0."""
        mems[1].write_bytes(struct.pack("<BIII", 1, 0x36620, 1, offset) + linked)

    start(0)
    send = []
    for core, key in enumerate(("REVERB SERVER", "DELAY SERVER")):
        def entry(name):
            return bus.send_probe.entry_points(mems[core], bus.registry.by_key(name).menu.fx2_id)
        send.append(entry("SEND"))
        # A Part from before the frame engines can hold their ids: such a track is dry. Id 1 is no effect's.
        null = bus.send_probe.entry_points(mems[core], 1)
        assert null != send[-1] and entry(key) == null, "legacy id does not enter the null stub"
    bus.tone_file(bus.SCRATCH / "tone.raw", bus.BLOCKS, amp=0.1)

    def render(delivery, hosts, skew, cores=None):
        """`cores`: which core's track at position 1 sends (default: the engine's own core)."""
        cores = cores if cores is not None else ((1,) if delivery == "delay" else (0,))
        tracks = [bus.Inst("SEND", core, pos, fed=True,
                           DEL=100 if delivery == "delay" and pos == 1 and core in cores else 0,
                           REV=100 if delivery == "verb" and pos == 1 and core in cores else 0)
                  for core in (0, 1) for pos in range(0 if hosts else 1, 4)]
        entries = [send[t.core] for t in tracks]
        init, proc = [",".join(f"{addr:x}" for addr in col) for col in zip(*entries)]
        calls = [bus.Inst("SEND", c, 0) for c in (0, 1)] + tracks + [bus.Inst("SEND", c, 0) for c in (0, 1, 0)]
        extra = ["-init", "7000,7000," + init + ",7000,7000,7000",
                 "-proc", ",".join([f"{PAD:x}", label, proc, *frames, "7001"])]
        out = bus.run(mems, calls, extra=extra, skew=skew)
        assert all(pair == out[2] for pair in out[2:2 + len(tracks)])
        return out[-1]

    assert not any(bus.peak(x) for x in render("off", True, 0))
    for which in ("delay", "verb"):
        for skew in SKEWS:
            reference = render(which, True, skew)
            assert all(bus.peak(x) for x in reference), (which, skew, "silent")
            assert render(which, False, skew) == reference, (which, skew, "host dependence")
            print(which, skew, "identical with T1 and T5 absent")

    # A track on either core reaches an engine in the same block, whatever label core B powers up with.
    for which in ("delay", "verb"):
        for skew in SKEWS:
            for offset in (0x00, 0x10, 0x20, 0x70):
                start(offset)
                a, b = (render(which, True, skew, (core,)) for core in (0, 1))
                assert a == b, (which, skew, hex(offset), "a send's arrival depends on its core")
            print(which, skew, "T2 and T6 arrive together from every start-up label")


if __name__ == "__main__":
    returns.run_probe(probe)
