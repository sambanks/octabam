"""Compare the linked return hooks with the original wet streams in dsp_host."""
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import verify_one_bus as bus


def build(name):
    log = bus.SCRATCH / f"{name}.log"
    try:
        bus.build({"REMIX": name, "XBUS": "1", "SPEC": "1"}, log)
    except SystemExit:
        print(log.read_text()[-2000:])
        raise
    return {i: bus.send_probe.dump_mem(bus.IMAGE, bus.SCRATCH / f"{name}{c}.mem", c)
            for i, c in enumerate("AB")}


def adapter(mems, mode, name="aux-returns"):
    log = (bus.SCRATCH / f"{name}.log").read_text()
    addr = re.search(rf"HOOK .* AUX RETURNS aux_{mode} P:0x([0-9a-f]+)", log)[1]
    src = (bus.ROOT / "tools/harness/aux_returns.asm").read_text()
    start, stride = ("9902", "7") if mode == "main" else ("9900", "1")
    record = assemble_adapter(src.replace("HOOK", addr).replace("START", start).replace("STRIDE", stride))
    path = bus.SCRATCH / f"{mode}.mem"
    path.write_bytes(record + mems[0].read_bytes())
    return {0: path, 1: mems[1]}


def assemble_adapter(text, org=0x7000):
    source, binary = bus.SCRATCH / "adapter.asm", bus.SCRATCH / "adapter.bin"
    source.write_text(text)
    subprocess.run([bus.send_probe.HOST.with_name("dsp_asm"), "-in", source, "-org",
                    f"{org:x}", "-out", binary], check=True)
    raw = binary.read_bytes()
    words = [int.from_bytes(raw[i:i+3], "little") for i in range(0, len(raw), 3)]
    return struct.pack(f"<BII{len(words)}I", 0, org, len(words), *words)


def probe():
    ref = build(bus.REMIX)
    linked = build("aux-returns")
    bus.tone_file(bus.SCRATCH / "tone.raw", bus.BLOCKS, amp=0.15)
    stop = bus.BLOCKS * bus.FRAMES // 2
    with (bus.SCRATCH / "tone.raw").open("r+b") as tone:
        tone.seek(stop * 4)
        tone.write(bytes(4 * (bus.BLOCKS * bus.FRAMES - stop)))
    engines = [bus.Inst("REVERB SERVER", 0, 0, WET=127, DLY=0, DEL=0, REV=0),
               bus.Inst("DELAY SERVER", 1, 0, WET=127, TIME=6, DEL=0, REV=0)]
    tracks = engines + [bus.Inst("SEND", c, 1, fed=True, DEL=100*c, REV=100*(1-c))
                        for c in (0, 1)]
    entries = [bus.send_probe.entry_points(linked[i.core], bus.registry.by_key(i.key).menu.fx2_id)
               for i in tracks]
    init, proc = [",".join(f"{addr:x}" for addr in col) for col in zip(*entries)]
    extra = ["-init", init + ",7000", "-proc", proc + ",7001"]
    modes = {mode: adapter(linked, mode) for mode in ("main", "master")}
    # Drive both host inputs, including a trig splitting each block. A
    # return must never leak into either track even when both send.
    for split in (0, 7):
        active = [bus.Inst("REVERB SERVER", 0, 0, fed=True, WET=127, REV=100, DEL=0, DLY=0),
                  bus.Inst("DELAY SERVER", 1, 0, fed=True, WET=127, TIME=6, DEL=100, REV=0)]
        silent_sends = [bus.Inst("SEND", c, 1, fed=True, DEL=0, REV=0) for c in (0, 1)]
        calls = active + silent_sends + [bus.Inst("SEND", 0, 2)]
        for feeds in ((True, False), (False, True), (True, True)):
            active[0].fed, active[1].fed = feeds
            streams = bus.run(modes["main"], calls,
                              extra=extra + ["-split", f"{split},{split},0,0,0"])
            for host, fed in enumerate(feeds):
                if fed:
                    assert streams[host] == streams[2]
                else:
                    assert not any(bus.peak(ch) for ch in streams[host])
            assert all(bus.peak(ch) for ch in streams[-1])
        print(f"split {split}: dry host tracks intact")
    for skew in (0, *bus.SKEWS):
        wet = bus.run(ref, tracks, skew=skew)
        for mode, mems in modes.items():
            got = bus.run(mems, tracks + [bus.Inst("SEND", 0, 2)], skew=skew, extra=extra)
            assert got[2:4] == wet[2:4]
            assert not any(bus.peak(ch) for pair in got[:2] for ch in pair)
            for rev, delay, mixed in zip(*wet[:2], got[-1]):
                assert bus.peak(rev[stop-bus.PAD:]) and bus.peak(delay[stop-bus.PAD:])
                expected = [max(-8388608, min(8388607, (r+d) >> (2 if mode == "master" else 0)))
                            for r, d in zip(rev, delay)]
                actual = mixed[bus.FRAMES:]
                assert actual == expected[:-bus.FRAMES], next((mode, skew, i, a, b)
                    for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
            print(f"{mode} skew {skew}: exact stereo sum")


def run_probe(test):
    bus.FRAMES = 16
    bus.PAD = bus.send_probe.WARMUP_BLOCKS * bus.FRAMES
    bus.OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=bus.OUT) as tmp:
        bus.SCRATCH = Path(tmp)
        paths = (bus.IMAGE, bus.IMAGE.with_suffix(".remix"))
        for path in paths:
            if path.exists():
                shutil.copy2(path, bus.SCRATCH / path.name)
        try:
            test()
        finally:
            for path in paths:
                saved = bus.SCRATCH / path.name
                if saved.exists():
                    shutil.copy2(saved, path)
                else:
                    path.unlink(missing_ok=True)


if __name__ == "__main__":
    run_probe(probe)
