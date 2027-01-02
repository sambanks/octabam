"""Drive TEMPO, change Parts and reload the written card on both DSP cores."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

import verify_tempo_bus as tb
import emu_card
import ot_project
from remix import registry
from remix.midi_cc import BUS_CCS

ROOT = tb.ROOT
OUT = ROOT / "out/aux-control"


def fixture(project, work):
    src = work / "project"
    src.mkdir()
    for f in project.glob("*.work"):
        if f.name.lower() != "auxbus.work":
            shutil.copy2(f, src / f.name)

    settings = src / "project.work"
    raw = settings.read_bytes()
    for key, value in ((b"MIDI_AUTO_CHANNEL", 10), (b"MIDI_AUDIO_TRK_CC_IN", 1),
                       (b"MIDI_AUDIO_TRK_CC_OUT", 3), (b"MIDI_MODE", 0), (b"MIDI_TRIG_CH1", 0)):
        raw = re.sub(key + rb"=-?\d+", key + b"=" + str(value).encode(), raw)
    settings.write_bytes(raw)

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
                                        image_mb=48, spc=2)
    (work / "start.img").write_bytes(data)
    return name


# A SEND's own two knobs, in bank 1's Parts in RAM: where a SEND track's mixer sends live.
BLOB, PART_B, FX2_P1 = 0x400e21e0, 6322, 0x8ee9a + 18


def send_knobs(raw, part, track):
    off = part * PART_B + track * 24
    return tuple(raw[off:off+2])


def saved_files(card):
    files = {Path(k).name.lower(): v for k, v in emu_card.extract_image(card.read_bytes()).items()}
    project = files["project.work"]
    assert b"Project Settings" in project and b"[META]" in project and b"\xff" * 32 not in project
    aux = files["auxbus.work"]
    assert aux == files["auxbus.strd"]
    assert aux[:4] == b"AUXB" and len(aux) == 16 + int.from_bytes(aux[8:12], "big")
    assert zlib.crc32(aux[16:]) == int.from_bytes(aux[12:16], "big")
    return files


def bus_output(path, channel):
    """UART0 capture with running status and interleaved realtime bytes."""
    status, buf, result = None, [], {}
    for b in path.read_bytes():
        if b >= 0xf8:
            continue
        if b & 128:
            status, buf = b, []
        elif status == 0xb0 + channel:
            buf.append(b)
            if len(buf) == 2:
                cc, value = buf
                if cc in BUS_CCS:
                    result[cc] = value
                buf = []
    return result


def midi_controls(cmd, work, table, feedback):
    # Send modes first, since the delay mode loads its own knob defaults.
    values = [21, 22, 23, 24, 127, 26, 27, 127, 29, 30,
              31, 32, 127, 34, 127, 36, 37, 38, 39, 40]
    order = [4, 14] + [i for i in range(20) if i not in (4, 14)]
    messages = [f"midi bf {BUS_CCS[i]:02x} {values[i]:02x}" for i in order]
    sends = list(range(41, 57))
    messages += [f"midi bf {cc:02x} {value:02x}"
                 for cc, value in zip(BUS_CCS[20:], sends + [127], strict=True)]
    messages += ["midi be 53 01", "midi bf 45 01", "midi be 5a 01"]
    lines = [f"{1500 + i * 80} {msg}" for i, msg in enumerate(messages)]
    script = work / "midi.txt"
    script.write_text("\n".join(lines + ["5900 quit", ""]))
    capture = work / "feedback.bin"
    with (OUT / "midi.log").open("w") as log:
        subprocess.run(cmd + ["--card", work / "start.img", "--live-script", script,
                              "--midi-out", capture, "--mem-dump", f"{table:#x},2048={work}/midi-values;"
                              f"0x80001828,2={work}/midi-part;0x80005460,512={work}/midi-levels;"
                              f"{BLOB+FX2_P1:#x},{4*PART_B}={work}/midi-knobs"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    bank, part = (work / "midi-part").read_bytes()
    start = (4 * bank + part) * 32
    data = (work / "midi-values").read_bytes()
    levels = (work / "midi-levels").read_bytes()
    values[4], values[7], values[12], values[14] = 2, 3, 5, 2
    for box in range(2):
        offset = start + box * 12 + 2
        expected = bytes(values[box * 10:box * 10 + 10])
        assert data[offset:offset + 10] == expected, list(data[offset:offset + 10])
        pages = [levels[i + 118:i + 128] for i in range(0, 512, 128)
                 if levels[i + 116:i + 118] == bytes([0x5a, box])]
        assert pages == [expected], pages
    # T1 and T5 hold FILTER: their sends are on the mixer's page. The rest hold SEND: theirs are its
    # knobs, and nothing is left on the page to add to them. T8 has no SEND of its own (the master).
    assert bank == 0, bank
    knobs = (work / "midi-knobs").read_bytes()
    for t in (1, 2, 3, 5, 6):
        assert send_knobs(knobs, part, t) == (sends[t], sends[t+8]), (t, send_knobs(knobs, part, t))
    for half in range(2):
        expected = bytes(x for i in range(4*half, 4*half+4)
                         for x in ((sends[i], sends[i+8]) if i in (0, 4, 7) else (0, 0)))
        page, = [levels[i+118:i+128] for i in range(0, 512, 128)
                 if levels[i+116:i+118] == bytes([0x5a, 2+half])]
        assert page == expected + bytes([0, 4]), page
    print("All 37 controls reached the four DSP pages, including both taps PRE")
    if feedback:
        expected = dict(zip(BUS_CCS, values + sends + [3], strict=True))
        got = bus_output(capture, 15)
        assert got == expected, (got, expected)
        # The stock handler can forward the two unclaimed CH15 inputs.
        # No other mixer values may appear there.
        assert bus_output(capture, 14).items() <= {83: 1, 90: 1}.items()
        print("UART0 echoed all bus controls on channel 16")


def channel_menu(cmd, work, table, channel, feedback):
    # PROJECT > MIDI > CHANNELS. Walk past AUTO CH and the eight tracks.
    t = 1500
    lines = []
    for key in [0x32, 0x1c, 32, 32, 32, 33, 32, 32, 49] + [33] * 9:
        lines.extend([f"{t} key {key:#x} down", f"{t+35} key {key:#x} up"])
        t += 750 if key in (0x1c, 49) else 270
    # OFF blocks a WET write. AUTO admits T1 and AUTO CH, excluding 16.
    for event in ("enc 6 -16", "midi bf 49 01", "enc 6 17", "midi b0 46 25",
                  f"midi ba {BUS_CCS[13]:02x} 35", f"midi bf {BUS_CCS[13]:02x} 09", "quit"):
        lines.append(f"{t} {event}")
        t += 400
    script = work / "channels.txt"
    script.write_text("\n".join(lines) + "\n")
    capture = work / "channels.midi"
    with (OUT / "channels.log").open("w") as log:
        subprocess.run(cmd + ["--card", work / "start.img", "--live-script", script,
                              "--midi-out", capture, "--lcd", OUT / "channels.lcd", "--mem-dump",
                              f"{channel:#x},4={work}/channel;{table:#x},2048={work}/values;"
                              f"0x80001828,2={work}/context"], check=True, timeout=900,
                       stdout=log, stderr=subprocess.STDOUT)
    assert int.from_bytes((work / "channel").read_bytes(), "big") == 17
    bank, part = (work / "context").read_bytes()
    data = (work / "values").read_bytes()[(4 * bank + part) * 32:]
    assert (data[2], data[5], data[17]) == (37, 127, 53), list(data[:24])
    if feedback:
        auto = bus_output(capture, 0)
        assert auto.get(BUS_CCS[0]) == 37 and auto.get(BUS_CCS[13]) == 53, auto
        # The messages sent to CH16 with BUS off or AUTO can pass through.
        # The edits made on AUTO must only feed back to the audio channel.
        previous = bus_output(capture, 15)
        assert previous.get(BUS_CCS[0]) != 37 and previous.get(BUS_CCS[13]) != 53, previous
    print("CHANNELS panel selected OFF and AUTO, accepting track and auto channels")


def exercise(project, work):
    name = fixture(project, work)
    nm = subprocess.check_output(["m68k-elf-nm", ROOT / "out/platform/runtime/runtime.elf"], text=True)
    table = int(re.search(r"^([0-9a-f]+) D ax_tab$", nm, re.M)[1], 16)
    cmd = [tb.EMU, "--image", ROOT / "out/mainos_bus.bin", "--set", "STEMS",
           "--project", name, "--mkii", "--load-ms", "90000"]
    modules = registry.remix(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX", "aux-control")).modules
    if "CC MAP" in modules:
        midi_controls(cmd, work, table, "CC FEEDBACK" in modules)
        channel = int(re.search(r"^([0-9a-f]+) D ax_channel$", nm, re.M)[1], 16)
        channel_menu(cmd, work, table, channel, "CC FEEDBACK" in modules)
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
5200 key 0x18 down
5230 key 0x18 up
5300 enc 3 90
5400 enc 4 55
5500 enc 5 1
5540 key 0x34 down
5560 key 0x34 up
5580 key 0x21 down
5600 key 0x21 up
5620 key 0x21 down
5640 key 0x21 up
5660 key 0x21 down
5680 key 0x21 up
5700 key 0x21 down
5720 key 0x21 up
5760 enc 2 3
5800 enc 4 127
5880 enc 3 103
5900 key 0x21 down
5915 key 0x21 up
5925 enc 3 -127
5945 enc 3 60
5960 enc 4 30
6020 key 0x32 down
6050 key 0x32 up
6300 key 0x1c down
6330 key 0x1c up
7330 key 0x21 down
7360 key 0x21 up
8060 key 0x20 down
8090 key 0x20 up
8590 key 0x31 down
8620 key 0x31 up
9720 key 0x31 down
9750 key 0x31 up
39750 quit
""")
    with (OUT / "edit.log").open("w") as log:
        subprocess.run(cmd + ["--card", work / "start.img", "--live-script", script,
                              "--card-out", work / "saved.img", "--mem-dump",
                              f"{table:#x},2048={OUT}/edited;0x80001828,2={OUT}/context;"
                              f"0x80005460,512={OUT}/levels;0x80000ec4,16={OUT}/ids;"
                              f"{BLOB+FX2_P1:#x},{4*PART_B}={OUT}/knobs"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    files = saved_files(work / "saved.img")
    bank, part = (OUT / "context").read_bytes()
    assert part == 1 and bank < 16, (bank, part)
    assert (OUT / "ids").read_bytes()[8::4] == bytes([4, 4])
    edited = (OUT / "edited").read_bytes()
    assert files["auxbus.work"][16:2064] == edited
    p = edited[bank*128:bank*128+64]
    assert (p[5], p[6], p[11], p[17]) == (97, 1, 18, 73), list(p)
    assert (p[37], p[49]) == (127, 115), list(p)
    levels = (OUT / "levels").read_bytes()
    pages = {levels[i+117]: levels[i+118:i+128] for i in range(0, 512, 128)
             if levels[i+116] == 0x5a}
    assert (pages[0][3], pages[1][3]) == (127, 115)
    assert pages[2] == bytes([90, 55] + [0]*6 + [0, 6]), pages
    assert pages[3] == bytes([103, 127] + [0]*6 + [0, 6]), pages
    assert p[24:26] == bytes(2) and p[56:58] == bytes([1, 1])
    locks = 16 + 2048 + (bank*4 + part)*384
    for track, pair in ((0, (90, 55)), (4, (103, 127))):
        off = locks + track*24
        assert files["auxbus.work"][off:off+2] == bytes(255-v for v in pair)
    # LEFT held at T1, four RIGHTs reached T5 and the turn of C moved nothing.
    assert bank == 0, bank
    knobs = send_knobs((OUT / "knobs").read_bytes(), part, 5)
    assert knobs == (60, 30), ("T6's mixer sends are SEND's knobs", knobs)
    off = locks + 5*24
    assert files["auxbus.work"][off:off+2] == b"\xff\xff"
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
    assert part == 1, "expected to reload the edited Part"
    assert words[0x84:0x94] == [x << 16 for x in pages[2][:8]+pages[3][:8]]
    assert words[0x94] == 6, "delay PRE, reverb POST"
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
