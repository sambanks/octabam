#!/usr/bin/env python3
"""MIDI HARMONY: a MIDI track's NOTE as a degree of its scale.

    python3 tools/verify/verify_midi_harmony.py <remix>

Skips a remix without MIDI HARMONY. Two parts:

- unit: the built image's routines under Unicorn against the model below.
  The trig's detour and the descriptor's pokes are in place; hm_degree and
  hm_pitch on every SCALES scale, every tonic class and every degree that
  stays in MIDI; hm_chord under NOTE and CHORD on lanes that reach both
  ends of the range; the HARM, NOTE and NOT2-4 formatters.
- port: a project whose MIDI tracks 1-4 play C4, F4 and G4 on steps 3, 5
  and 9, each on its own channel, played under the port with the sequencer
  running. The setup record's byte +5 (HARM) and KEY are in the project's
  Parts, so the run also loads them from the card:
    1: HARM OFF, KEY D minor       60 65 67 (stock)
    2: HARM NOTE, KEY D minor      62 67 69 (degrees 1, 4 and 5 of D minor)
    3: HARM CHORD, KEY D minor,    D F A, G Bb D, A C E
       NOT2 +2, NOT3 +4
    4: HARM CHORD, KEY OFF,        C E G B, F A C E, G B D F (C major's sevenths)
       NOT2 +2, NOT3 +4, NOT4 +6
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/verify"))
sys.path.insert(0, str(ROOT / "tools/emu"))
sys.path.insert(0, str(ROOT / "tools/panel"))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

NOTE_PAGE = 0x400D3E06
WHITE = (0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6)
MAJOR = 0xAB5
BANK0 = 0x400E21E0
PAGE1, SETUP, PART = 0x8F162, 0x8F262, 6322
STEPS = {2: 60, 4: 65, 8: 67}                  # C4, F4, G4 on steps 3, 5 and 9
D_MINOR, KEY_OFF = 6, 0                         # stock KEY: 1 + 2 * tonic + minor
TRACKS = (                                      # (HARM, KEY, NOT2, NOT3, NOT4) of tracks 1-4
    (0, D_MINOR, 64, 64, 64),
    (1, D_MINOR, 64, 64, 64),
    (2, D_MINOR, 66, 68, 64),
    (2, KEY_OFF, 66, 68, 70),
)
WANT = {
    1: [[60], [65], [67]],
    2: [[62], [67], [69]],
    3: [[62, 65, 69], [67, 70, 74], [69, 72, 76]],
    4: [[60, 64, 67, 71], [65, 69, 72, 76], [67, 71, 74, 77]],
}


def degree(note):
    return 7 * (note // 12) + WHITE[note % 12]


def pitch(d, mask=MAJOR, tonic=0):
    """Degree index d on a scale (bit k: k semitones above the tonic); None outside MIDI."""
    if d < 0:
        return None
    notes = [k for k in range(12) if mask >> k & 1]
    q, r = divmod(d, 7)
    o, i = divmod(r, len(notes))
    p = 12 * (q + o) + tonic + notes[i]
    return p if p <= 127 else None


def chord(lane, harm, mask=MAJOR, tonic=0):
    d = degree(lane[0] & 127)
    root = pitch(d, mask, tonic)
    out = [root]
    for v in lane[3:6]:
        off = v - 64
        if root is None:
            out.append(None)
        elif harm == 1:
            out.append(root + off if 0 <= root + off <= 127 else None)
        else:
            out.append(pitch(d + off, mask, tonic) if off else None)
    return [0xFF if n is None else n for n in out]


def unit(remix):
    import random
    from midi_scales_machine import Machine
    from verify_scales import CATALOGUE, mask as scale_mask

    def symbols():
        raw = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
        return {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [A-Za-z] ((?:hm|sc|store)_\w+)$", raw, re.M)}

    m = Machine(symbol_loader=symbols, instruction_budget=200_000)
    u = m.uc
    bad = []

    def u32(a):
        return int.from_bytes(u.mem_read(a, 4), "big")

    if bytes(u.mem_read(0x4009FA2A, 6)) != b"\x4e\xf9" + m.sym["hm_seq"].to_bytes(4, "big"):
        bad.append("0x4009fa2a is not jmp hm_seq")
    for addr, want in ((NOTE_PAGE + 0x102 + 44, m.sym["hm_harm_fmt"]), (NOTE_PAGE + 0x102, m.sym["hm_note_fmt"]),
                       *((NOTE_PAGE + 0x102 + 4 * s, m.sym["hm_not_fmt"]) for s in (3, 4, 5)),
                       (NOTE_PAGE + 0xD2 + 44, 3), (NOTE_PAGE + 0x132 + 44, 0x40047424)):
        if u32(addr) != want:
            bad.append(f"{addr:#x} holds {u32(addr):#x}, want {want:#x}")
    if bytes(u.mem_read(NOTE_PAGE + 0x4E + 66, 6)) != b"HARM\0\0" or u.mem_read(NOTE_PAGE + 0x1C4, 1)[0] != 0x11:
        bad.append("NOTE SETUP F is not named HARM and enabled")

    def c(name, *args):
        """A C routine: arguments on the stack after the return address."""
        sp = m.stack - 4 * len(args)
        for i, v in enumerate(args):
            u.mem_write(sp + 4 + 4 * i, (v & 0xFFFFFFFF).to_bytes(4, "big"))
        u.mem_write(sp, m.done.to_bytes(4, "big"))
        from unicorn.m68k_const import UC_M68K_REG_A7, UC_M68K_REG_SR, UC_M68K_REG_D0
        u.reg_write(UC_M68K_REG_SR, m.initial_sr)
        u.reg_write(UC_M68K_REG_A7, sp)
        m.stops = {m.done}
        m.arrival = None
        u.emu_start(m.sym[name], 0, count=m.instruction_budget)
        assert m.arrival == m.done, f"{name} did not return"
        return u.reg_read(UC_M68K_REG_D0)

    n = len(bad)
    for note in range(128):
        if c("hm_degree", note) != degree(note):
            bad.append(f"hm_degree({note}) = {c('hm_degree', note)}, want {degree(note)}")
    checked = 0
    for ident, row in CATALOGUE.items():
        mk = scale_mask(row[4])
        for tonic in (0, 2, 7, 11):
            for d in range(0, 80):
                want = pitch(d, mk, tonic)
                got = c("hm_pitch", d, mk << 4 | tonic)
                checked += 1
                if got != (0xFFFFFFFF if want is None else want):
                    bad.append(f"hm_pitch({d}, ID {ident} tonic {tonic}) = {got:#x}, want {want}")
    for d in (0, 30, 74, 75, -1):
        want = pitch(d)
        if c("hm_pitch", d, 0xFFFFFFFF) != (0xFFFFFFFF if want is None else want):
            bad.append(f"hm_pitch({d}, KEY OFF) is not C major's")
    print(f"  [{'FAIL' if len(bad) > n else 'ok'}] hm_degree on 128 notes, hm_pitch on {checked} "
          f"(scale, tonic, degree) cases and KEY OFF")

    n = len(bad)
    rnd = random.Random(1019)
    lane_at, out_at = m.scratch, m.scratch + 0x40
    scales = [(MAJOR, 0), (scale_mask(CATALOGUE[6][4]), 2), (scale_mask(CATALOGUE[19][4]), 9)]
    cases = 0
    for _ in range(400):
        lane = bytes([rnd.choice((0, 1, 59, 60, 61, 120, 127, rnd.randrange(128))), 100, 6,
                      *(rnd.choice((64, 64, 66, 68, 70, 0, 127, rnd.randrange(128))) for _ in range(3))])
        for harm in (1, 2):
            for mk, tonic in scales:
                u.mem_write(lane_at, lane)
                u.mem_write(out_at, b"\xaa" * 4)
                c("hm_chord", lane_at, harm, mk << 4 | tonic, out_at)
                got = list(u.mem_read(out_at, 4))
                cases += 1
                if got != chord(lane, harm, mk, tonic):
                    bad.append(f"hm_chord({lane.hex()}, HARM {harm}, {mk:#x}/{tonic}) = {got}, "
                               f"want {chord(lane, harm, mk, tonic)}")
    print(f"  [{'FAIL' if len(bad) > n else 'ok'}] hm_chord: {cases} lanes under NOTE and CHORD on three scales")

    n = len(bad)
    buf = m.scratch + 0x100

    def text(a, k=5):
        return bytes(u.mem_read(a, k)).split(b"\0")[0].decode()

    u.mem_write(0x46C82456, BANK0.to_bytes(4, "big"))
    u.mem_write(0x80000000, b"\x02")                     # the pages' track: MIDI track 3
    u.mem_write(0x80000003, b"\x01")                     # Part 2
    harm_at = BANK0 + SETUP + PART + 2 * 36 + 5
    note_at = BANK0 + PAGE1 + PART + 2 * 32
    for v, want in ((0, "OFF"), (1, "NOTE"), (2, "CHORD")):
        u.mem_write(buf, b"\xaa" * 8)
        c("hm_harm_fmt", buf, v)
        if text(buf) != want:
            bad.append(f"HARM {v} shows {text(buf)!r}, want {want!r}")
    u.mem_write(harm_at, b"\x00")
    stock = {}
    for v in (48, 60, 61):
        u.mem_write(buf, b"\xaa" * 8)
        c("hm_note_fmt", buf, v)
        stock[v] = text(buf)
    if stock[60] != "C 4":
        bad.append(f"HARM OFF: NOTE 60 shows {stock[60]!r}, not stock's 'C 4'")
    u.mem_write(harm_at, b"\x01")
    for v, want in ((48, "1:3"), (60, "1:4"), (61, "1:4"), (65, "4:4"), (71, "7:4"), (0, "1:-1")):
        u.mem_write(buf, b"\xaa" * 8)
        c("hm_note_fmt", buf, v)
        if text(buf) != want:
            bad.append(f"HARM NOTE: NOTE {v} shows {text(buf)!r}, want {want!r}")
    # NOT2-4 under CHORD on KEY OFF (C major): NOTE C4, +2 is E 4, -1 is B 3
    u.mem_write(harm_at, b"\x02")
    u.mem_write(note_at, b"\x3c")
    m.set_key(2, 0)
    for v, top, bottom in ((66, "E 4", "+2"), (63, "B 3", "-1")):
        u.mem_write(buf, b"\xaa" * 12)
        try:
            c("hm_not_fmt", buf, v)
        except AssertionError as e:
            bad.append(f"hm_not_fmt: {e}")
            break
        if (text(buf), text(buf + 5)) != (top, bottom):
            bad.append(f"HARM CHORD: NOT2 {v} shows {text(buf)!r} / {text(buf + 5)!r}, want {top!r} / {bottom!r}")
    print(f"  [{'FAIL' if len(bad) > n else 'ok'}] formatters: HARM's names; NOTE as stock under OFF, the "
          f"degree under HARM; NOT2-4 under CHORD as the note the scale step plays")
    for line in bad[:12]:
        print(f"      {line}")
    return bool(bad)


def fixture(source, dest):
    import midi_fixture
    from hw import ot_project as otp
    midi_fixture.fixture(source, dest)
    for path in dest.glob("bank*.work"):
        def mutate(data):
            for part in range(otp.NPARTS_ALL):
                base = otp.PART_BASE + part * otp.PART_STRIDE + 9
                for t, (harm, key, n2, n3, n4) in enumerate(TRACKS):
                    page1 = base + 0x3E2 + 32 * t
                    data[page1:page1 + 6] = bytes((60, 100, 6, n2, n3, n4))
                    setup = base + 0x4E2 + 36 * t
                    data[setup] = t + 1                 # CHAN: channel t + 1
                    data[setup + 5] = harm
                    data[setup + 0x11] = key
                for t in range(len(TRACKS), 8):
                    data[base + 0x4E2 + 36 * t] = 0
            for t in range(8):
                at = 0x492E + t * 0x8B9                 # pattern 1's MIDI track t
                assert data[at:at + 4] == b"MTRA"
                data[at + 9:at + 33] = bytes(24)
                data[at + 0x39:at + 0x839] = b"\xff" * 2048
                data[at + 0x31:at + 0x33] = bytes((16, 2))
                if t < len(TRACKS):
                    data[at + 9:at + 17] = sum(1 << s for s in STEPS).to_bytes(8, "big")
                    for s, note in STEPS.items():
                        lock = at + 0x39 + s * 32
                        data[lock:lock + 2] = bytes((note, 100))
        otp._bank_write(dest, int(path.stem[4:]), mutate, guard=False)


def port(remix):
    import emu_card
    import page_port as vt
    out = ROOT / "out/midi-harmony"
    image = out / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    fixture(vt.fresh(out, image), out / "project")
    card, _ = emu_card.stage_project(out / "project", "OCTABAM", "HARMONY", tree=out / "tree")
    (out / "card.img").write_bytes(card)
    events = vt.play(out, image, "play", "", "HARMONY")
    bad = []
    for ch, want in WANT.items():
        ons = [n for kind, c, n, _v in events if kind == "on" and c == ch]
        trigs, k = [], 0
        while k < len(ons) and len(trigs) < 3:     # a trig's notes in the order stock sends them
            size = len(want[len(trigs)])
            trigs.append(sorted(set(ons[k:k + size])))
            k += size
        if trigs != want:
            bad.append(f"channel {ch}: first trigs {trigs}, want {want} (note-ons {ons[:16]})")
    print(f"  [{'FAIL' if bad else 'PASS'}] port: tracks 1-4 play HARM OFF, NOTE and CHORD on D minor and "
          f"KEY OFF, loaded from the project")
    for line in bad:
        print(f"      {line}")
    return bool(bad)


def main():
    remix = sys.argv[1]
    if "MIDI HARMONY" not in registry.remix(remix).modules:
        return 0
    out = ROOT / "out/midi-harmony"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env,
                   stdout=subprocess.DEVNULL, check=True)
    fails = unit(remix)
    fails += port(remix)
    print(f"verify_midi_harmony: {fails} failed part(s)")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
