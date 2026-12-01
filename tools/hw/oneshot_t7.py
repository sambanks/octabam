#!/usr/bin/env python3
"""A one-shot recorder trig on a FLEX track that plays its own recorder buffer: does the track
play again after the take? Stock 1.40C against an octabam image, on a unit and under the port.

The report (Discord "Trig issue", on v0.6): T7 FLEX on R7, RECORDING SETUP 1 TRIG ONE, SRC3 MAIN,
LOOP OFF. In RECORDING SETUP 1, T7 + YES shows ARM REC TRK, the tape reel stops turning, and once
the "+" goes off (the take is done) T7 stays stopped instead of playing the take.

    oneshot_t7.py fixture SRC OUT [--track 7] [--rlen 16] [--bpm 120]
        a copy of the project SRC (a project directory from the card) with bank 1, pattern A01,
        Part 1 set up as below, written to OUT. Copy OUT back to the card's set and load it.
    oneshot_t7.py port IMAGE [IMAGE ...] [--track 7] [--rlen 16]
        the same project, made by the firmware under the port (tools/hw/ot_fresh.py), on each IMAGE
        (out/raw/section_3_MAIN_OS.bin is stock 1.40C): PLAY, RECORDING SETUP 1, TRACK + YES at 6 s,
        then the track's voice is read 500 ms apart once the second take is over. Prints, per image,
        the fired one-shot mask's writes, the track's status icon and whether its voice moves.

THE PROJECT (fixture, or by hand from an empty project)
  T7 (--track): FLEX, sample slot R7 (its own recorder buffer). Pattern A01, LEN 16, SCALE 1X:
  sample trigs on steps 1, 5, 9, 13; a recorder trig on step 1 (REC1, INAB) that is a one-shot.
  RECORDING SETUP 1: TRIG ONE, LOOP OFF, RLEN 16. Tempo 120.
  By hand: set TRIG ONE first, then place the recorder trig in GRID RECORDING (hold REC AB, press
  TRIG 1), so it is placed as a one-shot. The one-shot is its own bit in the pattern (TRAC mask
  0x38 beside REC1/REC2/REC3 at 0x20/0x28/0x30): the step handler (0x4009d9ee) gives the trig event
  0x120 with it and 0x20 without, and only a 0x100 event sets the track's bit in the fired mask
  0x8000184e (bit 8 + track, at 0x4000c970). Without it the recorder records every bar.

ON THE UNIT (the same steps on each image)
  Images: the v0.6 OCTABAM image, and stock (`make rmx-stock` -> out/STOCK 1.40C.RMX, booted through
  REMIX SWITCH; nothing is flashed). Feed something into inputs A/B so the take is audible.
  1. Load the project. PLAY. T7 records bar 1 (its one-shot fires at PLAY).
  2. Note: after that first take, does T7 play its sample trigs (steps 1, 5, 9, 13)?
  3. FUNC + REC AB (RECORDING SETUP 1). Does the tape reel turn?
  4. Hold T7, press YES (ARM REC TRK; the "+" appears). Does the reel keep turning?
  5. The next bar records ("+" goes off). Does T7 play the new take on the bars after it?
  6. Close the window (NO). Is T7's play icon at the screen edge playing or stopped?
  Write down 2, 3, 4, 5 and 6 for each image. A difference between the images is octabam's;
  the same answer on both is stock's behaviour.

UNDER THE PORT (measured with `port`, stock 1.40C and v0.6 OCTABAM): the two images write the same
values at the same stock PCs throughout. The first take fires at PLAY; when it ends T7's status
icon goes to 1 and its later sample trigs do not restart it; TRACK + YES clears its bit in
0x8000184e (0x4000ac56); the next bar records; after that take T7's voice holds R7 and does not
move. Without the one-shot bit the recorder records every bar and T7 plays on both.

Never flashes or talks to hardware. The fixture and port projects are derived from the user's own
OS and project files: they stay under out/ (or wherever OUT is) and are never committed.
"""
import argparse
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import toolpath  # noqa: E402,F401
import ot_project as op  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
STAGE = ROOT / "tools/emu/ot_emu/stage_card.py"
VOICES, VOICE_LEN = 0x800049D8, 0xA8          # per-track voice records; +1 recorder running, +8 slot record
SLOTS, SLOT_LEN = 0x100B14F0, 0x448           # the 136 slot records; R1..R8 are ids 128..135
ICONS = 0x400C0CB8                            # the status icons' drawn states, [track * 4]
FIRED = 0x8000184E                            # one-shots fired: bit t samples, bit 8 + t recorders
ARM, ARM_KEY = 0x46C803D4, 0x46C7FF64         # TRACK + YES's arm mask, and its key word
PLAY, YES, NO, FUNC, REC_AB = 0x28, 0x31, 0x32, 0x2D, 0x2B
ARM_MS = 6000


def fixture(project, track, rlen, bpm):
    """Bank 1, pattern A01, Part 1 (and its saved copy): `track` (1-based) FLEX on its own recorder buffer."""
    t = track - 1

    def flex_own_buffer(data):
        for p in (0, op.NPARTS):
            data[op.PART_BASE + p * op.PART_STRIDE + op.SLOT_OFF + t * 5 + op.SLOT_KIND["flex"]] = 128 + t

    op._bank_write(project, 1, flex_own_buffer, guard=False)
    op.set_machine_type(project, 1, 1, track, 1, guard=False)
    for step in (1, 5, 9, 13):
        op.set_pattern_trig(project, 1, 0, t, step, 0x00, guard=False)      # sample trigs
    op.set_pattern_trig(project, 1, 0, t, 1, 0x20, guard=False)              # REC1 (INAB)
    op.set_pattern_trig(project, 1, 0, t, 1, 0x38, guard=False)              # ... as a one-shot
    op.set_recorder_setup(project, 1, 1, t, "RLEN", rlen - 1, guard=False)
    op.set_recorder_setup(project, 1, 1, t, "LOOP", 0, guard=False)
    op.set_recorder_setup(project, 1, 1, t, "TRIG", 0, guard=False)        # ONE
    op.set_pattern_scale(project, 1, 0, 16, "1X", guard=False)
    op.set_tempo(project, bpm)


def cmd_fixture(a):
    src, out = pathlib.Path(a.src), pathlib.Path(a.out)
    if out.exists():
        sys.exit(f"{out} exists")
    shutil.copytree(src, out, ignore=shutil.ignore_patterns("._*"))
    fixture(out, a.track, a.rlen, a.bpm)
    print(f"{out}: T{a.track} FLEX on R{a.track}, sample trigs 1/5/9/13, a one-shot REC1 trig on step 1, "
          f"TRIG ONE, LOOP OFF, RLEN {a.rlen}, {a.bpm} BPM (bank 1, A01, Part 1)")


def script(track, quit_ms):
    tk = 0x10 + track - 1
    lines = [f"500 key {NO:#x} down", f"560 key {NO:#x} up",
             f"1500 key {PLAY:#x} down", f"1560 key {PLAY:#x} up",
             f"{ARM_MS - 1000} key {FUNC:#x} down", f"{ARM_MS - 940} key {REC_AB:#x} down",
             f"{ARM_MS - 880} key {REC_AB:#x} up", f"{ARM_MS - 820} key {FUNC:#x} up",
             f"{ARM_MS} key {tk:#x} down", f"{ARM_MS + 60} key {YES:#x} down",
             f"{ARM_MS + 120} key {YES:#x} up", f"{ARM_MS + 180} key {tk:#x} up",
             f"{quit_ms} quit"]
    return "\n".join(sorted(lines, key=lambda ln: float(ln.split()[0]))) + "\n"


def boot(image, card, work, tag, track, quit_ms):
    sp = work / f"{tag}.script"
    sp.write_text(script(track, quit_ms))
    dump = work / f"{tag}.voice"
    t = track - 1
    args = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "ONESHOT",
            "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock", "--audio-in", "tones",
            "--watch-mem", f"{ICONS + 4 * t:#x},4;{VOICES + VOICE_LEN * t + 1:#x},1;{FIRED:#x},2;{ARM:#x},2",
            "--mem-dump", f"{VOICES + VOICE_LEN * t:#x},{VOICE_LEN}={dump}",
            "--live-script", str(sp)]
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=7200)
    log = r.stdout + r.stderr
    (work / f"{tag}.log").write_text(log)
    if r.returncode or "ended on quit" not in log or not dump.is_file():
        sys.exit(f"oneshot_t7: {tag}: the port run failed (exit {r.returncode}); {work / (tag + '.log')}")
    return dump.read_bytes(), log


def writes(log, addr):
    return [(float(t), int(v, 0), pc) for t, v, pc in re.findall(
        rf"\[\s*([\d.]+)\] \[{addr:#x}\] <- (\S+) \(\d\) at pc (0x[0-9a-f]+)", log)]


def changes(ws):
    out, last = [], None
    for t, v, pc in ws:
        if v != last:
            out.append((round(t), hex(v), pc))
            last = v
    return out


def one_image(image, track, rlen, root):
    image = pathlib.Path(image).resolve()
    work = root / image.stem
    work.mkdir(parents=True, exist_ok=True)
    made = subprocess.run([sys.executable, str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image),
                           "--out", str(work / "fresh")], cwd=ROOT, capture_output=True, text=True)
    found = sorted((work / "fresh").glob("*/NOPROJ"))
    if made.returncode or not found:
        sys.exit(f"oneshot_t7: no fresh project for {image}\n{made.stdout[-2000:]}{made.stderr[-2000:]}")
    proj = work / "ONESHOT"
    shutil.rmtree(proj, ignore_errors=True)
    shutil.copytree(found[0], proj)
    fixture(proj, track, rlen, 120)
    card = work / "card.img"
    st = subprocess.run([sys.executable, str(STAGE), str(proj), "OCTABAM", "ONESHOT", "--tree", str(work / "tree"),
                         "--out", str(card)], cwd=ROOT, capture_output=True, text=True)
    if st.returncode:
        sys.exit(f"oneshot_t7: stage_card failed\n{st.stdout[-1000:]}{st.stderr[-1000:]}")
    # PLAY at 1.5 s, the arm at 6 s; at 120 BPM the second take is bars 4..5 (to ~11.5 s); read at 14 and 14.5 s
    with ThreadPoolExecutor(2) as pool:
        (va, log), (vb, _) = pool.map(lambda q: boot(image, card, work, f"q{q}", track, q), (14000, 14500))
    u = lambda d, o: struct.unpack_from(">I", d, o)[0]
    slot = (u(vb, 8) - SLOTS) // SLOT_LEN if u(vb, 8) else None
    moved = {o: u(vb, o) - u(va, o) for o in (0x58, 0x5C, 0x60, 0x64) if u(va, o) != u(vb, o)}
    t = track - 1
    return {"image": str(image), "fired": changes(writes(log, FIRED)), "arm": changes(writes(log, ARM)),
            "icon": changes(writes(log, ICONS + 4 * t)), "slot": slot, "recording": vb[1], "moved": moved}


def cmd_port(a):
    if not EMU.is_file():
        sys.exit("oneshot_t7: the port is not built (make emu-cf)")
    root = pathlib.Path(a.out) if a.out else pathlib.Path(tempfile.mkdtemp(prefix="oneshot_t7_", dir=ROOT / "out"))
    results = [one_image(i, a.track, a.rlen, root) for i in a.images]
    for r in results:
        print(f"{r['image']}")
        print(f"  fired mask 0x8000184e: {r['fired']}")
        print(f"  arm mask 0x46c803d4:   {r['arm']}")
        print(f"  T{a.track} status icon:      {r['icon']}")
        playing = bool(r["moved"])
        print(f"  after the second take: voice on slot {r['slot']} (R{a.track} = {127 + a.track}), recorder byte "
              f"{r['recording']}, position longs moved in 500 ms: {r['moved'] or 'none'} -> "
              f"{'PLAYING' if playing else 'STOPPED'}")
    if len(results) > 1:
        same = len({bool(r["moved"]) for r in results}) == 1
        print("same result on every image" if same else "THE IMAGES DIFFER")
    print(f"logs: {root}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fixture")
    f.add_argument("src")
    f.add_argument("out")
    f.add_argument("--track", type=int, default=7, choices=range(1, 9))
    f.add_argument("--rlen", type=int, default=16)
    f.add_argument("--bpm", type=float, default=120)
    p = sub.add_parser("port")
    p.add_argument("images", nargs="+")
    p.add_argument("--track", type=int, default=7, choices=range(1, 9))
    p.add_argument("--rlen", type=int, default=16)
    p.add_argument("--out", default=None, help="keep the runs here (default: a new directory under out/)")
    a = ap.parse_args()
    (cmd_fixture if a.cmd == "fixture" else cmd_port)(a)


if __name__ == "__main__":
    main()
