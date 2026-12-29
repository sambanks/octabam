#!/usr/bin/env python3
"""MIDI ROUTING's CHAN T1..T8: a MIDI track plays one audio track directly, with nothing else involved.

A MIDI track's CHAN runs OFF, 1..16, then T1..T8. T1..T8 is stored as CHAN OFF plus the audio track in the Part's
MIDI SETUP flags byte (bits 4..7), so stock firmware loads the track as OFF. The track's notes go inside only,
marked for their audio track; the audio track plays them with its own MIDI channel OFF and AUDIO NOTE IN OFF.

Linked checks (Unicorn, the installed runtime): the stored form, NOTE SETUP's commit and open, the formatter, the
stand-in channel and route, notes marked and folded, controls and unowned releases kept in.

Port checks (OT_PROJECT=<a fresh project>), two runs on a fresh project with no audio trigs:
  M1 -> T3 (plain FLEX) plays 62, 79 and 100; M2 -> T1 (CX OSC, when the remix has it) plays 48. The MIDI tracks' notes carry no chord.
  quiet: every audio channel OFF, AUDIO NOTE IN OFF, AUDIO CC IN OFF, auto channel OFF.
  traps: AUDIO NOTE IN on, T5 listening on channel 1 (M1's stand-in), auto channel 2 (M2's stand-in), the
         active track T8; UART plays note 84 on channel 1, then on channel 2.
Panel (OT_PROJECT too): NOTE SETUP CHAN turned from 1 to T3 and applied, by pressing A as on stock and by YES,
stores CHAN OFF + T3 and shows T3; the project saved through the native SAVE keeps that form in its bank file.
Each run must give T3 the locks of 74, 79 and 88 (notes outside the chromatic keys 72..96 folded by octaves, so no
stock sample trig or mute fires) and T1 CX OSC's 48 unfolded; the traps run must give T5 and T8 only the UART notes;
M1's CC1 (CC 16, base 90, a step-9 lock of 30) must move only T3's playback A, and its CC2 (CC 48, the crossfader)
nothing; M1's PB (a step-9 lock of 127) must raise only T3's PTCH word by +1.97 semitones at five units a semitone
and M2's (a step-5 lock of 0) lower T1's by 2 semitones at one unit a semitone; no other track may move, every note
must be released, and the MIDI output must match a run with no targets.
Machines (when the remix has them): T1 as WAVE and as OCTA-303, with and without M2's bend: the PTCH word one unit a
semitone lower; WAVE's voice bent in its engine with its note started unbent; OCTA-303's pitch target 2 semitones lower.

    OT_PROJECT=<a fresh project> python3 tools/verify/verify_midi_routing_tracks.py
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/hw"), str(ROOT / "tools/harness"), str(ROOT / "tools/verify")]
import toolpath  # noqa: E402,F401
from unicorn.m68k_const import UC_M68K_REG_D0, UC_M68K_REG_D1  # noqa: E402
import verify_midi_routing as lb  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/emu"))
import lcd_view  # noqa: E402

B, BS, PS = 0x400e21e0, 0x9b340, 0x18b2
STAGE, UI_TRACK, LIVE = 0x460d5cb4, 0x100b14cc, 0x46c76de0
OUT = ROOT / "out/midi-routing-tracks"
LOCKS, HELD = 0x80001558, 0x400d64c2
REC = 0x80000510                           # the frame's page record, + ping * 0x180 + 48 * track: word 0 is PTCH
SLOT0 = 0x100a4ece + 0x30                  # the Part's playback slot A (PTCH), track 0; 30 bytes a track
# MIDI track: (audio track, [(step, note)])
MIDI = {0: (2, [(0, 62), (8, 79), (12, 100)]), 1: (0, [(4, 48)])}
# a MIDI track's note page: NOTE 84, VEL 100, LEN, NOT2..NOT4 0 (no chord), as a fresh project's otherwise
NOTE_PAGE = bytes.fromhex("54 64 7f 40 40 40 20 20 20 00 00 00 40 00 00 05 00 06 40 00 46 00 00 40 00 00 00 00 00 00 04 00")


def setup(track, field=0):
    return B + 0x8ed80 + 0x4e2 + track * 36 + field


def linked():
    m = lb.Machine()
    raw = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    m.sym.update({n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [TtBb] (\w+)$", raw, re.M)})
    m.put(0x46c82456, B)
    m.put(0x100b14cf, 0, 1)

    def call(name, track, value=0):
        return m.call(name, regs={UC_M68K_REG_D0: track, UC_M68K_REG_D1: value})

    def flags(track, value=None):
        if value is not None:
            m.put(setup(track, 12), value, 1)
            m.put(0x100a4ece + 0x4e2 + track * 36 + 12, value, 1)
        return m.get(setup(track, 12), 1)

    # The stored form: CHAN OFF + bits 4..7; a CHAN or an out-of-range value names no target.
    for value, chan, want in ((0x30, 0, 3), (0x81, 0, 8), (0x34, 5, 0), (0x90, 0, 0), (0x0c, 0, 0)):
        flags(0, value)
        m.put(setup(0), chan, 1)
        got = call("lb_target_get", 0)
        assert got == want, (hex(value), chan, got)
    print("[ok] stored form: CHAN OFF + flags bits 4..7; a set CHAN or a value past T8 names no target")

    # NOTE SETUP: the commit stages CHAN OFF and writes the target; a channel or OFF clears it.
    m.put(UI_TRACK, 0, 1)
    flags(0, 0x01)
    m.put(STAGE, 21)
    assert m.call("lb_note_confirm") == 21 and m.get(STAGE) == 0 and flags(0) == 0x51, hex(flags(0))
    for value in (7, 0):
        m.put(STAGE, value)
        assert m.call("lb_note_confirm") == 0 and m.get(STAGE) == value and flags(0) == 0x01, (value, hex(flags(0)))
    flags(0, 0x51)
    m.put(STAGE, 0)
    m.call("lb_stage_open", stop=0x40059922)
    assert m.get(STAGE) == 21, "NOTE SETUP opened without showing T5"
    for value, text in ((0, b"OFF"), (16, b"16"), (17, b"T1"), (21, b"T5"), (24, b"T8")):
        m.u.mem_write(lb.MSG, b"?" * 16)
        m.call("lb_channel_format", (lb.MSG, value))
        assert bytes(m.u.mem_read(lb.MSG, len(text) + 2)) == text + b"\0?", (value, text)
    print("[ok] NOTE SETUP: T5 commits as CHAN OFF + target, 7 and OFF clear it, open shows T5, CHAN reads T1..T8")

    # "--" for what cannot reach a target: AT, a CC stock applies to every track (48) or CC MAP takes (14),
    # BANK/SBNK/PROG; PB and a per-track CC (16) show as stock, and so does everything on a track with no target.
    def text(name, value):
        m.u.mem_write(lb.MSG, b"?" * 16)
        m.call(name, (lb.MSG, value))
        return bytes(m.u.mem_read(lb.MSG, 16)).split(b"\0")[0]
    for target in (0x51, 0x01):
        flags(0, target)
        dash = target == 0x51
        assert (text("lb_ctrl_at", 5) == b"--") == dash, "AT"
        assert (text("lb_setup_format", 5) == b"--") == dash, "PROG"
        for cc, blocked in ((16, False), (48, True), (14, True), (7, False)):
            m.put(setup(0, 20), cc, 1)
            m.put(setup(0, 29), cc, 1)
            for name in ("lb_ctrl_cc1", "lb_ctrl_cc10"):
                assert (text(name, 5) == b"--") == (dash and blocked), (name, cc, target)
    m.put(setup(0, 20), 7, 1)
    m.put(setup(0, 29), 76, 1)
    print("[ok] CTRL and NOTE SETUP: AT, global and CC MAP CCs, BANK/SBNK/PROG show -- on a T track; PB-side "
          "per-track CCs and a track with no target show as stock")

    # The applied cache: target, internal route and the stand-in channel (the track's own number).
    flags(0, 0x30)
    m.put(LIVE, 0, 1)
    m.call("lb_part_sync")
    assert m.get("lb_targets", 1) == 3 and m.get("lb_routes", 1) == 1 and m.get(LIVE, 1) == 1
    head = m.get("lb_head")
    assert m.capture((0xb0, 1, 2), 0x4009fef2) == 0 and m.get("lb_head") == head, "a target track's CC left"
    assert m.capture((0x80, 61, 0), 0x4009f8c2) == 0 and m.get("lb_head") == head, "an unowned release left"
    for note, played in ((62, 74), (79, 79), (100, 88)):
        assert m.capture((0x90, note, 100)) == 0
        assert m.next() == bytes((0x90, played, 100)) and m.get("lb_rx_target", 1) == 0x82, note
        assert m.capture((0x80, note, 0), 0x4009f8c2) == 0
        assert m.next() == bytes((0x80, played, 0)) and m.get("lb_rx_target", 1) == 0x82, note
    assert m.get("lb_internal_held") == 0
    # CCs: per-track ones go in, marked, with AUDIO CC IN on for their handler only; global ones stay out.
    head = m.get("lb_head")
    for cc in (0, 14, 48, 54, 55, 56, 61, 102, 112, 119, 127):
        assert m.capture((0xb0, cc, 5), 0x4009fef2) == 0 and m.get("lb_head") == head, f"CC {cc} reached the target"
    m.put(0x80000049, 0, 1)
    for cc in (7, 8, 16, 45, 46, 47, 49, 53, 57, 60):
        assert m.capture((0xb0, cc, 5), 0x4009fef2) == 0
        assert m.next() == bytes((0xb0, cc, 5)) and m.get("lb_rx_target", 1) == 0x82, cc
        assert m.get(0x80000049, 1) == 1, "AUDIO CC IN not on for a target's CC"
        assert m.capture((0x90, 74, 100)) == 0 and m.next() == bytes((0x90, 74, 100))
        assert m.get(0x80000049, 1) == 0, "AUDIO CC IN not restored"
        m.capture((0x80, 74, 0), 0x4009f8c2)
        m.next()
    flags(0, 0x00)
    m.call("lb_part_sync")
    assert m.get("lb_targets", 1) == 0 and m.get("lb_routes", 1) == 0 and m.get(LIVE, 1) == 0
    print("[ok] T3: stand-in channel 1, inside only; CC and unowned releases kept in; 62/79/100 play 74/79/88 "
          "marked for T3; per-track CCs in with AUDIO CC IN on for their handler only, global CCs out; "
          "clearing the target takes the stand-in away")


def fixture(src, dest, trap, targets=True, sig=b"CX\x01", bend=True):
    import ot_project as otp
    from ab_fixture import prepare
    import emu_card
    proj = prepare(src, dest / "project")
    for bank in proj.glob("bank*.work"):
        def mutate(data):
            for part in range(8):
                base = otp.PART_BASE + part * otp.PART_STRIDE + 9
                data[base + 0x22] = 1                                   # T1 FLEX signed CX OSC
                data[base + 0x3c:base + 0x3f] = sig
                for t in range(8):
                    at = base + 0x3e2 + 32 * t
                    data[at:at + 32] = NOTE_PAGE
                    at = base + 0x4e2 + 36 * t
                    data[at] = 0                                        # CHAN OFF
                    data[at + 2] = 128                                  # no program change
                    data[at + 12] = (MIDI[t][0] + 1) << 4 if targets and t in MIDI else 0
                data[base + 0x4e2 + 20] = 16                            # M1 CC1 sends CC 16 (playback A)
                data[base + 0x4e2 + 21] = 48                            # M1 CC2: the crossfader, kept out
                data[base + 0x3e2 + 20:base + 0x3e2 + 22] = bytes((90, 100))
                data[base + 0x3e2 + 30] = 0x0d                          # M1 sends PB, CC1, CC2 (the CTRL enables)
                data[base + 0x3e2 + 32 + 30] = 0x05                     # M2 sends PB, CC1
            for p in range(16):
                end = 0x16 + (p + 1) * 0x8eec
                data[end - 11:end - 6] = bytes((16, 2, 64, 2, 0))
                for t in range(8):
                    at = 0x492e + p * 0x8eec + t * 0x8b9
                    assert data[at:at + 4] == b"MTRA"
                    data[at + 9:at + 33] = bytes(24)
                    data[at + 0x39:at + 0x839] = b"\xff" * 2048
                    data[at + 0x31:at + 0x33] = bytes((16, 2))
                    if p == 0 and t in MIDI:
                        data[at + 9:at + 17] = sum(1 << s for s, _ in MIDI[t][1]).to_bytes(8, "big")
                        for s, n in MIDI[t][1]:
                            data[at + 0x39 + s * 32:at + 0x39 + s * 32 + 3] = bytes((n, 100, 6))
                        if t == 0:                                      # step 9 locks CC1 30, CC2 10, PB 127
                            data[at + 0x39 + 8 * 32 + 20:at + 0x39 + 8 * 32 + 22] = bytes((30, 10))
                            data[at + 0x39 + 8 * 32 + 18] = 127
                        if t == 1 and bend:                             # step 5 locks PB 0
                            data[at + 0x39 + 4 * 32 + 18] = 0
                    a = otp.trac_off(p, t)
                    data[a:a + 8] = bytes(8)                            # no audio trigs
        otp._bank_write(proj, int(bank.stem[4:]), mutate, guard=False)
    values = dict(TRACK=7, MIDI_MODE=0, MIDI_AUTO_CHANNEL=1 if trap else -1, MIDI_AUDIO_TRK_CC_IN=1 if trap else 0,
                  MIDI_AUDIO_TRK_NOTE_IN=1 if trap else 0, MIDI_AUDIO_TRK_CC_OUT=0, MIDI_AUDIO_TRK_NOTE_OUT=0,
                  MIDI_CLOCK_RECEIVE=0, MIDI_TRANSPORT_RECEIVE=0, MIDI_CLOCK_SEND=0, MIDI_TRANSPORT_SEND=0,
                  MIDI_PROGRAM_CHANGE_SEND=0, PATTERN_TEMPO_ENABLED=0, TEMPOx24=2880)
    values.update({f"MIDI_TRIG_CH{i + 1}": -1 for i in range(8)})
    if trap:
        values["MIDI_TRIG_CH5"] = 0
    for path in proj.glob("project.*"):
        raw = re.sub(rb"\[SAMPLE\].*?\[/SAMPLE\]\r?\n", b"", path.read_bytes(), flags=re.S)
        for key, value in values.items():
            raw, n = re.subn(rb"(?m)^" + key.encode() + rb"=[^\r\n]*", key.encode() + b"=" + str(value).encode(), raw)
            assert n == 1, key
        path.write_bytes(raw)
    card, _ = emu_card.stage_project(proj, "OCTABAM", "TGT", tree=dest / "tree")
    (dest / "card.img").write_bytes(card)


def port_run(src, name, trap, targets=True, sig=b"CX\x01", bend=True, dump=()):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    fixture(src, d, trap, targets, sig, bend)
    (d / "in.midi").write_text("2000 90 54 64\n2100 80 54 00\n3300 91 54 64\n3400 81 54 00\n" if trap else "")
    cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(ROOT / "out/mainos_bus.bin"), "--card", str(d / "card.img"),
           "--set", "OCTABAM", "--project", "TGT", "--sequencer", "--internal-clock", "--frames", "4800",
           "--load-ms", "90000", "--midi", str(d / "in.midi"), "--midi-out", str(d / "out.midi"),
           "--watch-mem", ";".join([f"{LOCKS + 32 * t:#x},1" for t in range(8)] +
                                   [f"{SLOT0 + 30 * t:#x},1" for t in range(8)] +
                                   [f"{REC + ping * 0x180 + 48 * t:#x},2" for t in range(8) for ping in (0, 1)]),
           "--mem-dump", ";".join([f"{HELD:#x},8={d / 'held.bin'}"] +
                                  [f"{at:#x},{n}={d / f'dump{i}.bin'}" for i, (at, n) in enumerate(dump)])]
    with (d / "port.log").open("w") as log:
        r = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=1500)
    text = (d / "port.log").read_text()
    assert r.returncode == 0 and "ILLEGAL" not in text, f"the port run failed ({d / 'port.log'})"
    locks = {t: [int(v, 16) >> 24 for v in re.findall(rf"\[{LOCKS + 32 * t:#x}\] <- 0x([0-9a-f]+) \(4\)", text)]
             for t in range(8)}
    # the received-parameter setter runs in the sys task; the engine's load copies are not CCs
    slots = {t: [int(v, 16) for v in re.findall(rf"\[{SLOT0 + 30 * t:#x}\] <- 0x([0-9a-f]+) \(1\) at pc \S+ in sys",
                                                 text)] for t in range(8)}
    # the PTCH words lb_bend_frame wrote (its pc range), per track
    lo, hi = bend_frame_span()
    bends = {t: [] for t in range(8)}
    for addr, val, pc in re.findall(r"\[(0x[0-9a-f]+)\] <- 0x([0-9a-f]+) \(2\) at pc (0x[0-9a-f]+)", text):
        a, pc = int(addr, 16), int(pc, 16)
        if lo <= pc < hi and REC <= a < REC + 0x300:
            t = (a - REC) % 0x180 // 48
            if not bends[t] or bends[t][-1] != int(val, 16):
                bends[t].append(int(val, 16))
    out = (d / "out.midi").read_bytes() if (d / "out.midi").exists() else b""
    dumps = [(d / f"dump{i}.bin").read_bytes() for i in range(len(dump))]
    return locks, slots, (d / "held.bin").read_bytes(), out, bends, *dumps


def bend_frame_span():
    raw = subprocess.check_output(["m68k-elf-nm", "-n", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    syms = [(int(a, 16), n) for a, n in re.findall(r"^([0-9a-f]+) [Tt] (\w+)$", raw, re.M)]
    for i, (a, n) in enumerate(syms):
        if n == "lb_bend_frame":
            return a, syms[i + 1][0]
    raise SystemExit("lb_bend_frame is not in the runtime")


def remix_modules():
    from remix import registry
    side = ROOT / "out/mainos_bus.remix"
    name = os.environ.get("REMIX") or (side.read_text().split()[0] if side.exists() else "")
    return {m.key for m in registry.selected(registry.remix(name))} if name else set()


def port(src):
    def lock(note):
        return 64 + 5 * (note - 84)
    want_t3 = [lock(74), lock(79), lock(88)]
    # CX OSC's own law, the whole range; without CX OSC, T1 is a plain FLEX track: 48 folds to 72
    modules = remix_modules()
    cx = "CX OSC" in modules
    want_t1 = [48 - 20] if cx else [lock(72)]
    # PB: M1's step-9 lock of 127 (+504 Q8, +1.97 semitones) on T3's 79 (word 0x2700), five word units a
    # semitone on a sample track; M2's step-5 lock of 0 (-512, -2 semitones) on T1's 48, one unit a semitone
    # on CX OSC (word 0x1c00), held at 0 on a plain FLEX track
    want_bends = {t: [] for t in range(8)}
    want_bends[2] = [(lock(79) << 8) + 504 * 5]
    want_bends[0] = [(want_t1[0] << 8) - 512] if cx else [max(0, (lock(72) << 8) - 512 * 5)]
    _, none_slots, _, baseline, none_bends = port_run(src, "none", trap=False, targets=False)
    fails = 0
    ok = not any(none_slots.values()) and not any(none_bends.values())
    fails += not ok
    print(("PASS " if ok else "FAIL ") + f"none: no target, no CC or bend reaches an audio track {none_slots}")
    for name, trap in (("quiet", False), ("traps", True)):
        locks, slots, held, out, bends = port_run(src, name, trap)
        ok = bends == want_bends
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"{name}: PB bends only the targets' PTCH words "
              f"{ {t: [hex(w) for w in v] for t, v in bends.items() if v} } "
              f"(want { {t: [hex(w) for w in v] for t, v in want_bends.items() if v} })")
        want = {t: [] for t in range(8)}
        want[2], want[0] = want_t3, want_t1
        if trap:
            want[4], want[7] = [lock(84)], [lock(84)]     # the UART notes only: channel 1, the auto channel
        for t in range(8):
            ok = locks[t] == want[t]
            fails += not ok
            if not ok or want[t]:
                print(("PASS " if ok else "FAIL ") + f"{name}: T{t + 1} locks {locks[t]} (want {want[t]})")
        want_slots = {t: [90, 30, 90] if t == 2 else [] for t in range(8)}
        ok = slots == want_slots
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"{name}: CC 16 (base 90, step-9 lock 30) moves only T3's playback A "
              f"{ {t: v for t, v in slots.items() if v} } (want {{2: [90, 30, 90]}})")
        ok = all(b == 0xFF for b in held)
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"{name}: every note released (held {held.hex()})")
        ok = out == baseline
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"{name}: MIDI output the same as with no targets ({len(out)} bytes)")
    return fails + machines(src, modules)


def machines(src, modules):
    """T1 as WAVE and as OCTA-303, each with and without M2's bend: the PTCH word goes one unit a semitone
    lower; WAVE's sounding voice bends by 2^(-2/12) in its engine while its note starts unbent; OCTA-303's pitch
    target goes 2 semitones (512 Q8) lower."""
    raw = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [TtDdBb] (\w+)$", raw, re.M)}

    def long(b, o):
        return int.from_bytes(b[o:o + 4], "big", signed=True)
    fails = 0
    for key, sig, state in (("WAVE CF", b"WV\x01", "wc_state"), ("OCTA303", b"TB\x01", "o3_state")):
        if key not in modules:
            continue
        name = key.split()[0].lower()
        runs = {bend: port_run(src, f"{name}-{'bend' if bend else 'flat'}", False, sig=sig, bend=bend,
                               dump=((sym[state], 512),)) for bend in (True, False)}
        flat = runs[False][4][0]
        base = flat[0] if flat else None
        bent = runs[True][4][0]
        ok = base is None and len(bent) == 1 and bent[0] == (runs[True][0][0][0] << 8) - 512
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"{key}: PB 0 puts T1's PTCH word one unit a semitone lower "
              f"{[hex(w) for w in bent]} (lock {runs[True][0][0]})")
        b, f = runs[True][5], runs[False][5]
        if key == "WAVE CF":                # S_ENG 48: voice 0's inc +4, inc_tgt +8, incm +12; the bend +244
            ratio = (long(b, 60) / long(b, 52)) / (long(f, 60) / long(f, 52))
            ok = long(b, 56) == long(f, 56) and abs(ratio / 2 ** (-2 / 12) - 1) < 0.002 and long(b, 500) == -512
            fails += not ok
            print(("PASS " if ok else "FAIL ") + f"WAVE CF: the note starts unbent (inc_tgt {long(b, 56):#x}, "
                  f"flat {long(f, 56):#x}); the voice plays {ratio:.4f} x (want {2 ** (-2 / 12):.4f})")
        else:                               # S_PTGT 112, Q8 semitones
            ok = long(f, 112) - long(b, 112) == 512
            fails += not ok
            print(("PASS " if ok else "FAIL ") + f"OCTA303: the pitch target {long(b, 112)} (flat {long(f, 112)}, "
                  "want 512 lower)")
    return fails


def panel(src):
    import midi_routing_port as p

    def key(at, code):
        return f"{at} key {code:#x} down\n{at + 80} key {code:#x} up\n"
    p.OUT = OUT / "panel"
    p.freeze_candidate(p.OUT)
    w = p.fixture(src, "panel", {})
    # M1 NOTE SETUP, as the LOOPBACK panel gate opens it; the fixture's M1 is on channel 1
    script = key(100, 0x31) + key(600, 0x35) + key(1100, 0x10)
    script += "1600 key 0x2d down\n1700 key 0x22 down\n1850 key 0x22 up\n1950 key 0x2d up\n"
    script += "".join(f"{2300 + 200 * i} enc 0 4\n" for i in range(18))      # 1 -> 19 = T3
    apply_yes = script + key(6000, 0x31)                                        # YES
    script += key(6000, 0x38)                                                   # knob A's push
    save = script + key(7400, 0x32)
    for at, k in zip(range(8000, 12200, 700), [0x1c, 0x21, 0x20, 0x31, 0x31]):
        save += key(at, k)
    fails = 0
    for name, text, end in (("press", script, 7000), ("yes", apply_yes, 7000), ("save", save, 42000)):
        path = w / f"{name}.txt"
        path.write_text(text + f"{end} quit\n")
        p.run(w, name, ["--rtc", "1800000000", "--live-script", path, "--lcd", w / f"{name}.lcd",
                        "--mem-dump", f"0x100a4ece,25288={w}/{name}-parts.bin;{STAGE:#x},4={w}/{name}-stage.bin"],
              physical_panel=True)
        part = (w / f"{name}-parts.bin").read_bytes()
        shown = int.from_bytes((w / f"{name}-stage.bin").read_bytes(), "big")
        # stock boxes CHAN's label (row 10 inked across it) while the turned value is not yet applied
        rows = lcd_view.screen((w / f"{name}.lcd").read_bytes())
        boxed = all(rows[10][x] for x in range(62, 77))
        ok = (part[0x4e2] == 0 and part[0x4e2 + 12] == 0x30
              and (name == "save" or (shown == 19 and not boxed)))
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"panel {name}: M1 CHAN {part[0x4e2]}, flags {part[0x4e2 + 12]:#04x}, "
              f"CHAN shown {shown}, label boxed {boxed} (want CHAN OFF, T3 in bits 4..7, T3 = 19 shown, "
              f"not boxed: applied)")
    # T3 plays what M1's sequence sends once A or YES has applied T3; leaving NOTE SETUP with NO keeps channel 1
    # (stock), so T3's PTCH lock is never written. Close NOTE SETUP with NO, then PLAY.
    play = key(6600, 0x32) + key(7000, 0x28)
    for name, text, want in (("press-play", script, True), ("yes-play", apply_yes, True),
                             ("turned-play", script.replace(key(6000, 0x38), ""), False)):
        path = w / f"{name}.txt"
        path.write_text(text + play + "13000 quit\n")
        p.run(w, name, ["--rtc", "1800000000", "--live-script", path, "--watch-mem", f"{LOCKS + 64:#x},1"],
              physical_panel=True)
        log = (w / f"{name}.log").read_text()
        played = len(re.findall(rf"\[{LOCKS + 64:#x}\] <- ", log))
        ok = bool(played) == want
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"panel {name}: T3's PTCH lock written {played} times "
              f"(want {'some' if want else 'none'}: M1's sequence plays T3 only once CHAN T3 is applied)")
    import ot_project as otp
    data = p.emu_card.extract_image((w / "save-card.img").read_bytes())["OCTABAM/BASS/bank01.work"]
    at = otp.PART_BASE + 9 + 0x4e2
    ok = data[at] == 0 and data[at + 12] == 0x30
    fails += not ok
    print(("PASS " if ok else "FAIL ") + f"panel save: bank01.work M1 CHAN {data[at]}, flags {data[at + 12]:#04x}")
    for name in ("press", "yes"):
        subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "tools/emu/lcd_view.py"), str(w / f"{name}.lcd"),
                        "--png", str(w / f"{name}.png")], check=True, stdout=subprocess.DEVNULL)
    return fails


def main():
    linked()
    src = os.environ.get("OT_PROJECT")
    if not src:
        print("[SKIP] port checks: set OT_PROJECT to a fresh project")
        return 0
    if not (ROOT / "out/emu/ot_emu").exists():
        print("[SKIP] port checks: no port (make emu-cf)")
        return 0
    src = pathlib.Path(src)
    return 1 if panel(src) + port(src) else 0


if __name__ == "__main__":
    sys.exit(main())
