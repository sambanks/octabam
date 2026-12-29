#!/usr/bin/env python3
"""AMP SETUP on an audio track and EDIT KIT's scale and chords (modules/machine-arp page.c, modules/chords) under the
port, driven by the panel's keys and knobs.

Track 1 is WAVE, track 2 OCTA-303 and track 3 CX OSC in every Part; track 4 is a FLEX track. FUNC + AMP: AMP, CHORD and
ARP on the three machines, AMP and SCALE on the FLEX track, each knob writing what it shows. A CHROMATIC key: one START
with the arp off; with it on, an arpeggio that ends with the key, or with LTCH plays on until the same key again. FUNC + PART:
A and B the Part's scale, whose notes the CHROMATIC lights show, RIGHT its sixteen chords and LEFT back; a second
opening is the list again, and every close leaves no layer. The CHORDS trig mode: a saved chord at once on WAVE, one
note after another on the other two. EDIT KIT's save and LOAD KIT carry the chords and the scale.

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
NIBBLE, TRIGMODE = 0x46104D0C, 0x460D16F0
M_WIN, M_AT, T_OBJ = 0x460e5e30, 0x460e5e40, 0x460e7612          # the stock list and its cursor; the name editor
UP, DORIAN = 1, 2
STAY, LATCH = 2, 4


def check(name, ok, detail=""):
    arp.check(name, ok, str(detail))


def stage(src):
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    project = prepare(src, OUT / "project")

    def mutate(data):
        for part in range(8):
            base = otp.PART_BASE + part * otp.PART_STRIDE + 9
            for t, (sig, play, setup) in enumerate((arp.WVT, arp.TB, arp.CX)):
                data[base + 0x22 + t] = 1
                data[base + 0x3C + 30 * t:base + 0x3F + 30 * t] = sig
                data[base + 0x30 + 30 * t:base + 0x36 + 30 * t] = bytes(play)
                if setup:
                    data[base + 0x1E0 + 30 * t:base + 0x1E6 + 30 * t] = bytes(setup)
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

        def state():
            """AMP SETUP's list, EDIT KIT's screen, its keys and the saved chords' editor: all 0 with everything closed."""
            return (*(mem(sym[n], 1)[0] for n in ("ar_pushed", "ch_km", "ch_km_pushed")), mem(sym["ch_ns_on"], 4)[3])

        def setting(t):
            return tuple(mem(sym["ar_set"] + 8 * t, 8))

        def poke(at, *values):
            for k, v in enumerate(values):
                p.proc.command(f"poke {at + k:#x} {v:02x}", "ok")

        def chords():
            """The Part's own saved chords: how many of the sixteen are set, the first one's notes."""
            b = bytes(mem(sym["ar_set"] + 96, 4 + 16 * 14))
            return (sum(b[4 + 14 * k] != 0 for k in range(16)) if b[0] else 0), list(b[5:5 + b[4]])

        def scale():
            return tuple(mem(sym["sc_alib"], 2))

        def key(name, down):
            return lambda: p.key(name, down)

        def track(t):
            press(f"t{t + 1}")
            p.run(300)

        def amp(t):
            track(t)
            p.chord("func", "pg_amp")
            p.run(200)
            press("up", 3)

        def kit(func=False):
            p.chord("func", "part") if func else press("part")
            p.run(400)

        def trig_mode(want):
            for _ in range(6):
                if mem(TRIGMODE, 4)[3] == want:
                    break
                p.key("func", True)
                p.run(60)
                press("down", 2)
                p.key("func", False)
                p.run(300)
            check(f"the trig mode is {want}", mem(TRIGMODE, 4)[3] == want)

        p.settle()
        names = ("WAVE", "OCTA-303", "CX OSC")
        for t, name in enumerate(names):
            amp(t)
            check(f"{name}: FUNC + AMP, the list", state() == (1, 0, 0, 0), state())
            shot(f"amp-{t}")
            press("down")
            check(f"{name}: CHORD's row has the knobs", (mem(sym["ar_row"], 1)[0], mem(sym["ch_ns_sc"], 1)[0] > 0) == (1, True))
            knob(0, 4)
            knob(1, 4)
            got = setting(t)
            check(f"{name}: SHPE one on, STYL one on", got[4] == 10 and got[5] == 1, got)      # no scale: MAJ, CNTR
            shot(f"chord-{t}")
            knob(1, -4)
            press("down", 2)
            check(f"{name}: ARP's row, and no row under it", mem(sym["ch_ns_sc"], 1)[0] == 0 and mem(sym["ar_row"], 1)[0] == 2)
            shot(f"arp-{t}")
            press("no")
            p.run(200)
            check(f"{name}: NO closes it", state() == (0, 0, 0, 0), state())
        amp(3)
        press("down", 3)
        knob(3, -4)
        check("FLEX: SCALE, FOLW off", setting(3)[6] & 1 == 1 and mem(sym["ar_row"], 1)[0] == 3, setting(3))
        shot("scale-flex")
        knob(3, 4)
        press("no")
        p.run(200)

        trig_mode(1)
        for t, name in enumerate(names):
            track(t)
            one = starts(t, key("trig5", True), 700)
            starts(t, key("trig5", False), 300)
            check(f"{name}: the arp off, a held key is one START", len(one) == 1, len(one))
            amp(t)
            press("down", 2)
            knob(2, 4)
            check(f"{name}: MODE UP, SPD 1/16, RNGE 1, NLEN 8", setting(t)[:4] == (UP, 2, 1, 8), setting(t))
            press("no")
            p.run(200)
            held = starts(t, key("trig5", True), 1000)
            gaps = [b - a for a, b in zip(held, held[1:])]
            check(f"{name}: a held key arpeggiates", len(held) >= 6 and all(100 < g < 150 for g in gaps), len(held))
            p.key("trig5", False)
            p.run(150)
            check(f"{name}: and ends with the key, HOLD at INF", not starts(t, lambda: None, 800))
            amp(t)
            press("down", 2)
            knob(1, 4)
            check(f"{name}: LTCH ON", setting(t)[6] & LATCH, setting(t))
            knob(0, -4)
            check(f"{name}: TRAN one down", setting(t)[7] == 0xff, setting(t))
            knob(0, 4)
            press("no")
            p.run(200)
            starts(t, key("trig5", True), 300)
            on = starts(t, key("trig5", False), 800)
            check(f"{name}: LTCH, let go, plays on", len(on) >= 5, len(on))
            starts(t, key("trig5", True), 100)
            p.key("trig5", False)
            p.run(150)
            check(f"{name}: the same key again ends it", not starts(t, lambda: None, 800))
            poke(sym["ar_set"] + 8 * t, 0)
            poke(sym["ar_set"] + 8 * t + 6, 0)

        before = scale()
        kit()
        check("PART: LOAD KIT, stock's list alone", state() == (0, 0, 0, 0) and mem(M_WIN, 4) != bytes(4), state())
        shot("load")
        press("no")
        p.run(300)
        kit(func=True)
        check("FUNC + PART: EDIT KIT, its keys", state()[:3] == (0, 1, 1), state())
        shot("kit")
        knob(1, 4)
        knob(1, 4)
        check("FUNC + PART: B two on, DORIAN on C", before == (0, 0) and scale() == (DORIAN, 0), scale())
        shot("kit-scale")
        press("right")
        check("RIGHT: the chords", state() == (0, 2, 1, 1), state())
        press("yes")
        n, first = chords()
        check("YES: all sixteen from the scale", n == 16 and [x % 12 for x in first] == [0, 3, 7], (n, first))
        shot("chords")
        dirty = mem(sym["KDIRTY"], 4)
        press("yes")
        check("YES again: nothing filled, saved or closed", chords() == (n, first) and mem(sym["KDIRTY"], 4) == dirty
              and state() == (0, 2, 1, 1) and mem(T_OBJ, 4) == bytes(4), state())
        press("left")
        check("LEFT: the list again", state() == (0, 1, 1, 0), state())
        press("down", 3)
        press("right")
        check("RIGHT with the cursor on another Kit: the chords", state() == (0, 2, 1, 1), state())
        press("left")
        check("LEFT: the cursor where it was", state() == (0, 1, 1, 0) and mem(M_AT, 4)[3] == 3, mem(M_AT, 4)[3])
        press("no")
        p.run(300)
        check("NO: closed, no layer left", state() == (0, 0, 0, 0), state())
        kit(func=True)
        check("FUNC + PART again: the list", state()[:3] == (0, 1, 1), state())
        press("no")
        p.run(300)

        track(1)
        lights = int.from_bytes(mem(sym["kl_shown"], 4), "big")
        dorian = sum(1 << k for k in (0, 2, 3, 5, 7, 9, 10))
        check("CHROMATIC: the lights are C Dorian", lights == dorian << 8, hex(lights))

        trig_mode(2)
        poke(sym["ar_set"] + 96, 1)
        poke(sym["ar_set"] + 100 + 14, 3, 50, 53, 57)       # a second saved chord, for two keys held
        for t, name in enumerate(names):
            track(t)
            poke(sym["ar_set"] + 8 * t, 0)
            held = starts(t, key("trig1", True), 1000)
            check(f"{name}: CHORDS, a held chord", len(held) == 1 if t == 0 else len(held) >= 6, len(held))
            p.key("trig1", False)
            p.run(150)
            check(f"{name}: and ends with the key", not starts(t, lambda: None, 800))
            amp(t)
            press("down", 2)
            knob(2, 4)
            check(f"{name}: MODE UP", setting(t)[0] == UP, setting(t))
            press("no")
            p.run(200)
            p.key("trig1", True)
            p.run(300)
            p.key("trig2", True)
            p.run(300)
            held = starts(t, key("trig1", False), 1000)
            check(f"{name}: arp on, the first of two keys let go: the second's chord plays on",
                  len(held) >= 6 and mem(sym["ch_wlive"] + t, 1) == bytes([2]), len(held))
            check(f"{name}: and ends with the second", not starts(t, key("trig2", False), 800)[1:])
            poke(sym["ar_set"] + 8 * t, 0)

        kit(func=True)
        shot("save")
        press("down", 2)
        press("yes")
        p.run(600)
        check("YES on a Kit: its name", mem(T_OBJ, 4) != bytes(4), mem(T_OBJ, 4).hex())
        shot("name")
        press("yes")
        p.run(1500)
        check("YES: saved, every layer gone", mem(T_OBJ, 4) == bytes(4) and state() == (0, 0, 0, 0), state())
        saved = chords(), scale()
        kit(func=True)
        press("right")
        knob(0, 4)
        press("left")
        knob(1, 4)
        press("no")
        p.run(300)
        check("changed since SAVE KIT", chords() != saved[0] and scale() != saved[1], (chords(), scale()))
        kit()
        press("up")
        press("down")
        press("yes")
        p.run(1200)
        check("LOAD KIT: the chords and the scale as saved", (chords(), scale()) == saved, (chords(), scale()))
        check("and closed", state() == (0, 0, 0, 0), state())
    print(f"{len(arp.failures)} failed")
    return 1 if arp.failures else 0


if __name__ == "__main__":
    sys.exit(main())
