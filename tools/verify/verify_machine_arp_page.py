#!/usr/bin/env python3
"""NOTE SETUP on a machine track (modules/machine-arp page.c) under the port, driven by the panel's keys and knobs.

Track 1 is WAVE and track 2 OCTA-303 in every Part. SRC again opens the screen on both and on no other track; each
row's knobs write what they show (CHAN, the track's scale and arp in arp.work's table, the bank's chord slot); a slot
sounds while its trig key is held, one note after another on OCTA-303 and as a chord on WAVE, and ends with it; an arp
a CHROMATIC key started ends with the key; the CHROMATIC lights show the track's own scale.

    OT_PROJECT=<a project fixture> python3 tools/verify/verify_machine_arp_page.py machine-arp

Skips without OT_PROJECT, the port (make emu-cf) or the image (make bus). MA_SHOTS=<dir> keeps a PNG of each screen."""
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / d) for d in ("verify", "hw", "harness", "panel")] + [str(ROOT / "tools")]
import toolpath  # noqa: E402,F401
import verify_machine_arp as arp  # noqa: E402
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402

OUT = ROOT / "out/machine-arp/page-gate"
SHOTS = os.environ.get("MA_SHOTS")
CHAN, CHAN_CS1, NIBBLE, BANK = 0x8000003F, 0x100B149F, 0x46104D0C, 0x400E21E0
UP, OWN, DORIAN = 1, 3, 2


def check(name, ok, detail=""):
    arp.check(name, ok, str(detail))



def stage(src):
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    project = prepare(src, OUT / "project")

    def mutate(data):
        for part in range(8):
            base = otp.PART_BASE + part * otp.PART_STRIDE + 9
            for t, (sig, play, _setup) in enumerate((arp.WV, arp.TB)):
                data[base + 0x22 + t] = 1
                data[base + 0x3C + 30 * t:base + 0x3F + 30 * t] = sig
                data[base + 0x30 + 30 * t:base + 0x36 + 30 * t] = bytes(play)
                data[base + 0x120 + 24 * t:base + 0x123 + 24 * t] = bytes((0, 127, 24))     # AMP HOLD at INF

    for bank in project.glob("bank*.work"):
        otp._bank_write(project, int(bank.stem[4:]), mutate, guard=False)
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "RIG",
                    "--tree", str(OUT / "tree"), "--out", str(OUT / "card.img")], check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL)
    shutil.copy2(arp.IMAGE, OUT / "image.bin")


def main():
    src = os.environ.get("OT_PROJECT")
    if not src or not arp.EMU.exists() or not arp.IMAGE.exists():
        print("[SKIP] needs OT_PROJECT, the port and an image")
        return 0
    sym = arp.symbols()
    if "ar_set" not in sym:
        print("[SKIP] no MACHINE ARP in the image")
        return 0
    from stems_panel import MenuPort
    stage(pathlib.Path(src))
    with MenuPort(OUT / "image.bin", OUT / "card.img", "OCTABAM", "RIG", True) as p:
        mem = p.rt.uc.mem_read
        watched = set()

        def press(name, n=1):
            for _ in range(n):
                p.press(name, settle=80)

        def knob(n, delta):
            p.proc.command(f"knob {0x30 + n:#x} {delta}", "ok")
            p.run(60)

        def shot(name):
            if SHOTS:
                pathlib.Path(SHOTS).mkdir(parents=True, exist_ok=True)
                (pathlib.Path(SHOTS) / f"{name}.png").write_bytes(p.link.render_png(scale=4, dark=0, light=255))

        def starts(t, act, ms):
            """The track's STARTs, in ms, while act() and then ms run."""
            if t not in watched:
                watched.add(t)
                p.proc.command(f"watchmem {NIBBLE + t:#x} 1", "ok")
            p.proc.command("writes", "writes")
            act()
            p.run(ms)
            rows = [w.split(":") for w in p.proc.command("writes", "writes").split()[2:]]
            return [float(r[0]) / 44.1 for r in rows if int(r[2], 16) == NIBBLE + t and int(r[3], 16) & 0x10]

        def is_open():
            return int.from_bytes(mem(sym["ar_win"], 4), "big") != 0

        def setting(t):
            return tuple(mem(sym["ar_set"] + 8 * t, 7))

        def key(name, down):
            return lambda: p.key(name, down)

        p.settle()
        press("t4")
        p.run(600)
        press("pg_playback")
        check("a FLEX track: no screen", not is_open())
        press("t2")
        p.run(600)
        press("pg_playback")
        check("OCTA-303: SRC again opens it", is_open())

        before = mem(CHAN + 1, 1)[0]
        knob(0, 4)
        check("TRACK: CHAN, one channel up, and its battery copy", mem(CHAN + 1, 1)[0] == before + 1 == mem(CHAN_CS1 + 1, 1)[0])
        shot("track")
        press("down")
        check("SCALE: nothing set yet", not any(setting(1)))
        knob(0, 4)
        knob(1, 4)
        check("SCALE: KEY C, SCAL DOR", setting(1)[5:] == (OWN, DORIAN), setting(1))
        shot("scale")
        press("down")
        knob(1, 4)
        knob(0, 2)
        slot = bytes(mem(sym["ch_bank"], 5))
        check("CHORD 01: a D minor seventh", slot[0] == 4 and slot[1] % 12 == 2 and [n - slot[1] for n in slot[1:]] == [0, 3, 7, 10],
              slot.hex(" "))
        shot("chord")
        p.run(1500)
        held = starts(1, key("trig1", True), 1000)
        gaps = [b - a for a, b in zip(held, held[1:])]
        check("OCTA-303: a held slot plays its notes in turn", len(held) >= 6 and all(100 < g < 150 for g in gaps), len(held))
        p.key("trig1", False)
        p.run(100)
        check("OCTA-303: and ends with the key", not starts(1, lambda: None, 800))
        press("down")
        shot("voices")
        press("down")
        knob(2, 4)
        check("ARP: MODE UP, SPD 1/16, RNGE 1, NLEN 8", setting(1)[:5] == (UP, 2, 1, 8, 0), setting(1))
        shot("arp")

        press("t1")
        p.run(200)
        knob(0, 4)
        check("WAVE: ARP's CHRD is its SRC page's", is_open() and not any(setting(0)), setting(0))
        shot("arp-wave")
        press("up", 2)
        check("WAVE: a held slot is one chord", len(starts(0, key("trig1", True), 1000)) == 1)
        p.key("trig1", False)
        p.run(200)
        press("no")
        check("NO closes it", not is_open())

        press("t2")
        p.key("func", True)
        p.run(60)
        press("down", 2)
        p.key("func", False)
        p.run(300)
        lights = int.from_bytes(mem(sym["kl_shown"], 4), "big")
        dorian = sum(1 << n for n in (0, 2, 3, 5, 7, 9, 10))
        check("CHROMATIC: the lights are C Dorian", lights == dorian << 8, hex(lights))
        held = starts(1, key("trig5", True), 1000)
        check("CHROMATIC: a held key arpeggiates", len(held) >= 6, len(held))
        p.key("trig5", False)
        p.run(150)
        check("CHROMATIC: and ends with the key, HOLD at INF", not starts(1, lambda: None, 800))
    print(f"{len(arp.failures)} failed")
    return 1 if arp.failures else 0


if __name__ == "__main__":
    sys.exit(main())
