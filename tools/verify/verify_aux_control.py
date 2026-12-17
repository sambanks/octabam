"""Drive TEMPO, change Parts and reload the written card on both DSP cores."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import verify_tempo_bus as tb
import emu_card
import ot_project

ROOT = tb.ROOT
OUT = ROOT / "out/aux-control"


def fixture(project, work):
    src = work / "project"
    src.mkdir()
    for f in project.glob("*.work"):
        if f.name.lower() != "auxbus.work":
            shutil.copy2(f, src / f.name)

    def parts(data):
        # Pattern 2 uses Part 2. All other patterns start on Part 1.
        for pattern in range(16):
            data[0x16 + pattern * 0x8eec + 0x8ee7] = int(pattern == 1)

    for f in src.glob("bank*.work"):
        ot_project._bank_write(src, int(f.name[4:6]), parts, guard=False)
    for t in range(1, 9):
        ot_project.set_fx(src, "fx1", t, 0, guard=False)
        ot_project.set_fx(src, "fx2", t, "FILTER" if t in (1, 5) else "SEND", guard=False)
    data, name = emu_card.stage_project(src, "STEMS", "ULTFX", tree=str(work / "tree"),
                                        image_mb=16, spc=1)
    (work / "start.img").write_bytes(data)
    return name


def exercise(project, work):
    name = fixture(project, work)
    nm = subprocess.check_output(["m68k-elf-nm", ROOT / "out/platform/runtime/runtime.elf"], text=True)
    table = int(re.search(r"^([0-9a-f]+) D ax_tab$", nm, re.M)[1], 16)
    cmd = [tb.EMU, "--image", ROOT / "out/mainos_bus.bin", "--set", "STEMS",
           "--project", name, "--load-ms", "90000"]
    script = work / "keys.txt"
    script.write_text("""1500 key 0x32 down
1520 key 0x32 up
1770 key 0x18 down
1790 key 0x18 up
1980 enc 0 1
2140 key 0x20 down
2160 key 0x20 up
2310 key 0x20 down
2330 key 0x20 up
2480 enc 0 -30
2640 key 0x21 down
2660 key 0x21 up
2810 key 0x20 down
2830 key 0x20 up
2980 key 0x20 down
3000 key 0x20 up
3150 enc 0 -54
3400 key 0x32 down
3420 key 0x32 up
3950 key 0x2e down
4050 key 0x01 down
4090 key 0x01 up
4190 key 0x2e up
4750 key 0x18 down
4780 key 0x18 up
5100 enc 0 -12
5330 key 0x32 down
5360 key 0x32 up
6300 quit
""")
    with (OUT / "edit.log").open("w") as log:
        subprocess.run(cmd + ["--card", work / "start.img", "--live-script", script,
                              "--card-out", work / "saved.img", "--mem-dump",
                              f"{table:#x},2048={OUT}/edited;0x80001828,2={OUT}/context;"
                              f"0x80005460,512={OUT}/levels;0x80000ec4,16={OUT}/ids"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    bank, part = (OUT / "context").read_bytes()
    assert part == 1 and bank < 16, (bank, part)
    assert (OUT / "ids").read_bytes()[8::4] == bytes([4, 4])
    edited = (OUT / "edited").read_bytes()
    p = edited[bank*128:bank*128+64]
    assert (p[5], p[6], p[11], p[17]) == (97, 1, 18, 73), list(p)
    assert (p[37], p[49]) == (127, 115), list(p)
    levels = (OUT / "levels").read_bytes()
    assert [levels[i+121] for i in range(0, 512, 128)] == [127, 115, 127, 115]
    print("TEMPO edited two independent Parts with FILTER on T1 and T5")
    with (OUT / "reload.log").open("w") as log:
        subprocess.run(cmd + ["--card", work / "saved.img", "--sequencer", "--internal-clock",
                              "--frames", "900", "--dsp", "--dsp-peek", "0:X:0x36500,512",
                              "--mem-dump", f"{table:#x},2048={OUT}/loaded;0x80001828,2={OUT}/playing"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    loaded = (OUT / "loaded").read_bytes()
    assert loaded == edited, "auxbus.work did not restore both boxes"
    bank, part = (OUT / "playing").read_bytes()
    start = (4*bank + part)*32
    log = (OUT / "reload.log").read_text()
    assert "900 since transport start (target 900), run ended REACHED" in log
    words = [int(x, 16) for x in log.split("0 X:0x36500:")[1].splitlines()[0].split()]
    for box, base in enumerate((0x1a0, 0xa0)):
        values = loaded[start+12*box:start+12*box+12]
        assert words[base+2:base+6] == [x << 16 for x in values[2:6]]
        assert words[base+12:base+15] == [int.from_bytes(values[i:i+2], "big") << 8 for i in (6, 8, 10)]
    print(f"Card reload restored both DSP records for bank {bank+1}, Part {part+1}")


def main():
    project = os.environ.get("OT_PROJECT")
    if not project or not tb.EMU.exists():
        print("[SKIP] aux controls need OT_PROJECT and make emu-cf")
        return 0
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        exercise(Path(project), Path(tmp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
