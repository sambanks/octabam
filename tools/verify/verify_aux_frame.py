"""Run both linked frame hooks with and without T1/T5 in the call list."""
import re

import verify_aux_returns as returns
from verify_aux_returns import bus


def probe():
    mems = returns.build("aux-frame")
    log = (bus.SCRATCH / "aux-frame.log").read_text()
    frames = re.findall(r"HOOK .* AUX FRAME aux_frame P:0x([0-9a-f]+)", log)
    assert len(frames) == 2
    mems = returns.adapter(mems, "main", "aux-frame")
    # Supply a no-op harness init on B too. The frame hooks own engine init.
    path = mems[1]
    path.write_bytes(returns.assemble_adapter("        rts\n") + path.read_bytes())
    send = []
    for core, key in enumerate(("REVERB SERVER", "DELAY SERVER")):
        def entry(name):
            return bus.send_probe.entry_points(mems[core], bus.registry.by_key(name).menu.fx2_id)
        send.append(entry("SEND"))
        # A Part from before the frame engines can hold their ids: such a track is dry. Id 1 is no effect's.
        null = bus.send_probe.entry_points(mems[core], 1)
        assert null != send[-1] and entry(key) == null, "legacy id does not enter the null stub"
    bus.tone_file(bus.SCRATCH / "tone.raw", bus.BLOCKS, amp=0.1)

    def render(delivery, hosts, skew):
        tracks = [bus.Inst("SEND", core, pos, fed=True,
                           DEL=100 if delivery == "delay" and pos == 1 and core == 1 else 0,
                           REV=100 if delivery == "verb" and pos == 1 and core == 0 else 0)
                  for core in (0, 1) for pos in range(0 if hosts else 1, 4)]
        entries = [send[t.core] for t in tracks]
        init, proc = [",".join(f"{addr:x}" for addr in col) for col in zip(*entries)]
        calls = tracks + [bus.Inst("SEND", c, 0) for c in (0, 1, 0)]
        extra = ["-init", init + ",7000,7000,7000",
                 "-proc", ",".join([proc, *frames, "7001"])]
        out = bus.run(mems, calls, extra=extra, skew=skew)
        assert all(pair == out[0] for pair in out[:len(tracks)])
        return out[-1]

    assert not any(bus.peak(x) for x in render("off", True, 0))
    for which in ("delay", "verb"):
        for skew in (0, -250, 333):
            reference = render(which, True, skew)
            assert all(bus.peak(x) for x in reference), (which, skew, "silent")
            assert render(which, False, skew) == reference, (which, skew, "host dependence")
            print(which, skew, "identical with T1 and T5 absent")


if __name__ == "__main__":
    returns.run_probe(probe)
