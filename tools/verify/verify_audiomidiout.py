#!/usr/bin/env python3
"""AUDIOMIDIOUT under the ColdFire port: PATTERN SETTINGS' MIDI OUT and MIDI DEST
rows, and an audio track's START as a note on the DIN MIDI OUT and USB MIDI.

    python3 tools/verify/verify_audiomidiout.py REMIX [--project DIR]

One boot of out/mainos_bus.bin under --interactive on the MKI panel, no card:

  rows      the eight audio tabs' row counts are 8 and their row tables are
            amo_rows, whose first six rows are stock's 0x400d12b8 byte for byte,
            then MIDI OUT (amo_edit, amo_disp) and MIDI DEST (amo_dedit, amo_ddisp)
  window    FUNC+BANK opens PATTERN SETTINGS; DOWN to T1, RIGHT into its rows,
            DOWN five times: the cursor is on row 6 (MIDI OUT), the list holds
            8 rows, shows 6 and has scrolled by one
  edit      the encoder steps OFF, 1..16 and holds at 16; a key press wraps
            16 to OFF; the encoder holds at OFF; the display text follows
            amo_tab; an edit sets amo_dirty and stock's bank-edited flag;
            MIDI DEST's bits are kept, and a channel past 16 edits as OFF
  dest      a sixth DOWN: the cursor on row 7 (MIDI DEST), the list scrolled by
            two; the encoder steps BOTH, DIN, USB and holds at USB, a key wraps
            USB to BOTH, the encoder holds at BOTH, the channel's bits are kept;
            the reserved value 3 reads and edits as BOTH; an edit sets amo_dirty
            and the bank-edited flag; NO closes the window, and FUNC+BANK again
            shows the MIDI OUT and MIDI DEST the edits left
  pitch     for PTCH raw 0..127, stock's PTCH formatter 0x4003b4b0 is called and
            what it prints ("%c%d.%d", e.g. "-3.4") read back: amo_note must be
            60 + the whole semitones printed (-12.0 -> 48, +0.0 -> 60, +12.0 -> 72),
            and raw 4..124 must show every semitone -12..+12
  din       T1's trig channel set to 13 and a chromatic note-on on it over DIN
            MIDI IN: one START of T1. For each MIDI OUT channel 1..16 a
            note-on 9(ch-1) 60 100 on UART0 and a note-off 8(ch-1) 60 0
            GATE_MS later (within GATE_TOL_MS), nothing on another channel;
            chromatic keys 72 and 96 (PTCH -12, +12) send notes 48 and 72
  closing   a START, then 12 ms into its gate the playing pattern
            (0x800065be) changes: the note-off comes at once, not a gate later
  overlap   two STARTs of T1 18 ms apart, in both pitch orders: the second closes
            the first at once and sounds a full gate; neither is dropped
  off       MIDI OUT = OFF: a START sends no note, and amo_render's fast exit
            (no note pending, nothing queued, the playing pattern's eight
            channels OFF) takes every second call: amo_dbg+0 does not move, also
            with MIDI DEST's bits set on all eight; with a channel set it does
  outputs   per MIDI DEST, with USB in the remix USB MIDI marked up and its
            encoder held busy, so each message waits in USB MIDI's queue, read
            as it arrives: BOTH (a byte from before MIDI DEST, bits 6-7 clear,
            and the reserved 3 alike) sends a START's note-on and note-off on DIN
            and USB MIDI, DIN on DIN only, USB on USB MIDI only (without USB in
            the remix, nothing: amo_dbg+44 counts them); USB MIDI down sends
            nothing for USB; in each mode a retrig (amo_retrig, called as the
            renderer calls it) closes the note and sends it again, a pattern
            change closes it at once, a muted track sends nothing and a mute in
            the gate still closes the note at its end, all on the same outputs;
            a MIDI DEST edit in the gate (BOTH to DIN, DIN to USB, USB to BOTH)
            closes the note where it opened, and the next START goes to the new
            outputs

With USB MIDI TRACKS in the remix (audiomidiout-usb):

  utm       per MIDI DEST, a START: USB MIDI TRACKS' own note (T1's trig
            channel, 13) reaches USB MIDI's queue in every mode; this module's
            (channel 7) is there for BOTH and USB and absent for DIN, so DIN
            leaves one note on USB MIDI, not two, and DIN gets only this module's
  chain     0x4000421e is amo_retrig; a retrig of T1 runs amo_retrig, then
            utm_retrig, then stock's start handler; the note-on is on DIN

With a project (--project, OT_PROJECT or ~/.octabam_project; CI's is made by
tools/hw/ot_fresh.py) a second boot on the MKII panel, the project staged with
an audiomidi.work that sets bank B pattern 6 track 3 to channel 9 (a byte as
written before MIDI DEST) and MIDI DEST on other banks, patterns and tracks
(B06 T4 DIN on 10, C01 T1 USB on 1, P16 T8 USB with MIDI OUT OFF, A16 T5 DIN
on 16):

  load      amo_tab is the file's table after the project load, byte for byte
  save      bank A pattern 2 track 8 set to 16 with MIDI DEST DIN (amo_tab and
            amo_dirty, as an edit leaves them), then SAVE PROJECT:
            audiomidi.work and audiomidi.strd on the card are 'AMOW', version 1,
            length 2048, the zlib CRC-32 of the payload, and the payload holds
            every setting

A third boot, the saved card on the MKI panel:

  close     PATTERN SETTINGS opened, T1's MIDI OUT turned +3 and its MIDI DEST
            +2 (USB), NO: with no SAVE, audiomidi.work on the card holds both
            edits, audiomidi.strd does not

Then a power cycle: that card and the CS1 read at the end of the third boot, the firmware's own power-up load (--boot-load --cs1-in):

  power     amo_tab holds the saved A02 T8 = DIN 16 and the unsaved T1 edit
            (USB 3), both in bank A, the current bank stock restores from CS1
            rather than from its file, and the other banks' settings

Without a project the second boot and the power cycle SKIP. SKIPs without the port or the module.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools" / "panel"))
from remix import registry  # noqa: E402
import midi_fixture  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
IMAGE = ROOT / "out/mainos_bus.bin"
ELF = ROOT / "out/platform/runtime/runtime.elf"
OUT = ROOT / "out/audiomidiout_verify"
PY = ROOT / ".venv/bin/python3"

TAB_RECORD, TAB_STRIDE = 0x400D0F44, 0x1C      # PATTERN SETTINGS' tab records: PAT, then T1..T8
STOCK_ROWS = 0x400D12B8
LIST_PTR = 0x400D0F24                           # the list the window's cursor is in
RETRIG_OPERAND = 0x4000421E                     # the renderer's `jsr START_HANDLER` operand on a retrig
START_HANDLER = 0x4000F450
NIBBLE = 0x46104D0C
PSET = 0x460FAB34                               # PATTERN SETTINGS' window (nonzero: open)
UI_BANK, UI_PTN = 0x100B14CE, 0x100B14D0        # the bank and pattern PATTERN SETTINGS shows
EDIT_FLAG = 0x100F8598                          # stock's "a bank was edited"
PLAY_BANK, PLAY_PTN = 0x800065BD, 0x800065BE
MIDI_TRIG_CH1 = 0x8000003F                      # audio track 1's MIDI trig channel (0..15)
TRIG_CH = 12                                    # channel 13 in: a chromatic note-on STARTs T1
LEVEL = 0x36                                    # the LEVEL encoder's panel row
PTCH_FMT = 0x4003B4B0                           # stock's PTCH formatter (buf, raw): "%c%d.%d"
NOTE_BASE = 60                                  # PTCH 0 -> C4
GATE_MS = 160 * 16 / 44.1                       # amo.s GATE_FRAMES: 58.0 ms
GATE_TOL_MS = 12                                # the 2 ms run step and the deferred kick
STEP_MS = 2
KEYS = {"no": (38, 2), "yes": (38, 1), "func": (37, 5), "bank": (37, 7), "down": (36, 0), "right": (36, 1),
        "up": (38, 3), "proj": (35, 4)}


MUTE_WORD = 0x80000008                      # bits 0-7 solo, 8-15 mute (stock; PATTERN MUTE republishes it)
BOTH, DIN, USB = 0, 1, 2                    # MIDI DEST: a table byte's top two bits (amo.s DEST_SHIFT)
DEST_NAME = {BOTH: "BOTH", DIN: "DIN", USB: "USB", 3: "3 (reserved)"}


def tb(ch, dest=BOTH):
    """amo_tab's byte for MIDI OUT `ch` (0 = OFF) and MIDI DEST `dest`."""
    return dest << 6 | ch


def symbols():
    nm = shutil.which("m68k-elf-nm") or shutil.which("m68k-linux-gnu-nm")
    out = subprocess.run([nm, str(ELF)], capture_output=True, text=True).stdout
    return {f[2]: int(f[0], 16) for f in (l.split() for l in out.splitlines()) if len(f) == 3}


class Port:
    """One `ot_emu --interactive` child, one line out and one line back."""

    def __init__(self, argv, log):
        self.log = open(log, "w")
        self.p = subprocess.Popen([str(EMU), *map(str, argv)], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.held = {}
        self.ms = 0.0
        self.midi = []                          # (port ms, byte) of every MIDI OUT byte read so far
        self.reply("ready")

    def reply(self, head):
        """The reply that starts with `head` (or err); the port's own log lines are not replies."""
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the port exited")
            w = line.split()
            if w and w[0] in (head, "err"):
                if w[0] == "err":
                    raise RuntimeError(line.strip())
                for kv in w[1:]:
                    if kv.startswith("sample="):
                        self.ms = float(kv[7:]) / 44.1
                return line.strip()
            self.log.write(line)

    def cmd(self, c, head="ok"):
        self.p.stdin.write(c + "\n")
        self.p.stdin.flush()
        return self.reply(head)

    def run(self, ms):
        self.cmd(f"run {ms}")

    def peek(self, a, n):
        return bytes.fromhex(self.cmd(f"peek {a:#x} {n}", "peek").split()[1])

    def long(self, a):
        return struct.unpack(">I", self.peek(a, 4))[0]

    def poke(self, a, data):
        self.cmd(f"poke {a:#x} {bytes(data).hex()}")

    def call(self, a, *args):
        """A routine run as main: only from main's idle spin, so a run that stopped elsewhere runs on 1 ms."""
        line = "call " + " ".join(f"{x:#x}" for x in (a, *args))
        for _ in range(200):
            try:
                return int(self.cmd(line).split("d0=")[1], 16)
            except RuntimeError as e:
                if "not main's spin" not in str(e):
                    raise
                self.run(1)
        raise RuntimeError(f"{line}: main never idle")

    def cstr(self, a):
        return self.peek(a, 16).split(b"\0")[0].decode("latin1")

    def key(self, name, down):
        row, bit = KEYS[name]
        m = self.held.get(row, 0)
        self.held[row] = m | (1 << bit) if down else m & ~(1 << bit)
        self.cmd(f"key {row:#x} {self.held[row]:#x}")

    def press(self, name, settle=150):
        self.key(name, True); self.run(40); self.key(name, False); self.run(settle)

    def chord(self, hold, name):
        self.key(hold, True); self.run(60); self.press(name, 60); self.key(hold, False); self.run(300)

    def knob(self, delta):
        self.cmd(f"knob {LEVEL:#x} {delta}"); self.run(150)

    def drain(self):
        """MIDI OUT bytes since the last drain, stamped with the port time of this read."""
        b = bytes.fromhex(self.cmd("miditx", "miditx")[7:].strip())
        self.midi += [(self.ms, x) for x in b]
        return b

    def quit(self):
        try:
            self.cmd("quit")
        except Exception:
            self.p.kill()
        self.log.close()


def notes_timed(stamped):
    """midi_fixture.notes over stamped bytes: [(ms of the message's last byte, kind, channel, note, velocity)]."""
    out, n = [], 0
    for i in range(len(stamped)):
        got = midi_fixture.notes(bytes(b for _, b in stamped[:i + 1]))
        if len(got) > n:
            out.append((stamped[i][0], *got[-1]))
            n = len(got)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    a = ap.parse_args()
    if not a.remix:
        sys.exit("verify_audiomidiout: a REMIX")
    if "AUDIOMIDIOUT" not in registry.remix(a.remix).modules:
        print(f"  [ -- ] verify_audiomidiout: {a.remix} carries no AUDIOMIDIOUT")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_audiomidiout: no port binary (make emu-cf)")
        return 0
    if not IMAGE.is_file():
        print("  [FAIL] verify_audiomidiout: no out/mainos_bus.bin (make bus)")
        return 1
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    shutil.copy2(IMAGE, OUT / "image.bin")
    sym = symbols()
    TAB, DIRTY = sym["amo_tab"], sym["amo_dirty"]
    fails = []

    def check(what, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail else ''}")
        if not ok:
            fails.append(what)

    p = Port(["--image", OUT / "image.bin", "--interactive", "--frame", "--main-level", "off"], OUT / "port.txt")
    try:
        p.run(3000)
        p.press("no", 300)                      # the boot's SET DATE/TIME prompt

        # ---- rows ----------------------------------------------------------------------------------------
        counts = [p.long(TAB_RECORD + TAB_STRIDE * k) for k in range(1, 9)]
        ptrs = [p.long(TAB_RECORD + TAB_STRIDE * k + 0x18) for k in range(1, 9)]
        check(f"rows: T1..T8 counts {counts}, row tables {sorted(set(map(hex, ptrs)))}",
              counts == [8] * 8 and ptrs == [sym["amo_rows"]] * 8)
        check("rows: amo_rows' first six rows are stock's", p.peek(sym["amo_rows"], 144) == p.peek(STOCK_ROWS, 144))
        for i, (want, ed, dp) in enumerate((("MIDI OUT", "amo_edit", "amo_disp"),
                                            ("MIDI DEST", "amo_dedit", "amo_ddisp"))):
            row = p.peek(sym["amo_rows"] + 144 + 24 * i, 24)
            name = p.cstr(struct.unpack(">I", row[:4])[0])
            check(f"rows: row {7 + i} is {name!r}, edit {ed}, display {dp}",
                  name == want and struct.unpack(">6I", row) == (struct.unpack(">I", row[:4])[0], 0, sym[ed], sym[dp], 0, 0))

        # ---- window --------------------------------------------------------------------------------------
        p.chord("func", "bank")
        check(f"window: FUNC+BANK opens PATTERN SETTINGS ({p.long(PSET):#x})", p.long(PSET) != 0)
        p.press("down"); p.press("right")
        lst = p.long(LIST_PTR)
        tab = p.call(0x40081EF8)
        check(f"window: DOWN, RIGHT -> T1's rows (list {lst:#x}, tab {tab})", lst == TAB_RECORD + TAB_STRIDE and tab == 0)
        for _ in range(5):
            p.press("down")
        top, row, sel, vis, cnt = struct.unpack(">5I", p.peek(lst + 4, 20))   # the list's scroll state
        check(f"window: five DOWNs -> selected row {sel} on screen line {row}, the list scrolled to {top},"
              f" {vis} shown of {cnt}", sel == 6 and row == 5 and top == 1 and vis == 6 and cnt == 8)

        # ---- edit ----------------------------------------------------------------------------------------
        p.poke(TAB, [0]); p.poke(DIRTY, [0, 0, 0, 0]); p.poke(EDIT_FLAG, [0, 0, 0, 0])
        seen = [(p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_disp"])))]
        for _ in range(17):
            p.knob(1)
            seen.append((p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_disp"]))))
        want = [(0, "OFF")] + [(v, str(v)) for v in range(1, 17)] + [(16, "16")]
        check("edit: the encoder steps OFF, 1..16 and holds at 16; the text follows", seen == want,
              "" if seen == want else str(seen))
        check(f"edit: amo_dirty {p.long(DIRTY)}, bank-edited flag {p.long(EDIT_FLAG)}",
              p.long(DIRTY) == 1 and p.long(EDIT_FLAG) == 1)
        p.press("yes", 200)
        v1 = (p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_disp"])))
        p.press("yes", 200)
        v2 = p.peek(TAB, 1)[0]
        p.knob(-1)
        v3 = p.peek(TAB, 1)[0]
        check(f"edit: a key wraps 16 -> {v1}, the next key -> {v2}, the encoder down at OFF -> {v3}",
              v1 == (0, "OFF") and v2 == 1 and v3 == 0)
        others = p.peek(TAB + 1, 2047)
        check("edit: only T1 of bank A pattern 1 changed", not any(others))
        p.knob(5); p.knob(-3)
        check(f"edit: +5 then -3 -> {p.peek(TAB, 1)[0]}", p.peek(TAB, 1)[0] == 2)
        p.poke(TAB, [tb(3, USB)])
        p.knob(2)
        e1 = (p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_disp"])))
        p.knob(-20)
        e2 = (p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_disp"])))
        p.press("yes", 200)
        e3 = p.peek(TAB, 1)[0]
        check(f"edit: MIDI OUT keeps MIDI DEST's bits: USB on 3, +2 -> {e1[0]:#04x} {e1[1]}, -20 -> {e2[0]:#04x} "
              f"{e2[1]}, a key -> {e3:#04x}", e1 == (tb(5, USB), "5") and e2 == (tb(0, USB), "OFF") and e3 == tb(1, USB))
        p.poke(TAB, [37])                       # a channel past 16: shown OFF, edited from OFF
        e4 = p.cstr(p.call(sym["amo_disp"]))
        p.knob(1)
        check(f"edit: a channel past 16 shows {e4} and +1 -> {p.peek(TAB, 1)[0]}", e4 == "OFF" and p.peek(TAB, 1)[0] == 1)

        # ---- dest ----------------------------------------------------------------------------------------
        p.press("down")
        top, row, sel, vis, cnt = struct.unpack(">5I", p.peek(lst + 4, 20))
        check(f"dest: a sixth DOWN -> selected row {sel} (MIDI DEST) on screen line {row}, the list scrolled to "
              f"{top}, {vis} shown of {cnt}", sel == 7 and row == 5 and top == 2 and vis == 6 and cnt == 8)

        def dstate():
            return p.peek(TAB, 1)[0], p.cstr(p.call(sym["amo_ddisp"])), p.cstr(p.call(sym["amo_disp"]))
        p.poke(TAB, [5]); p.poke(DIRTY, [0, 0, 0, 0]); p.poke(EDIT_FLAG, [0, 0, 0, 0])
        seen = [dstate()]
        for _ in range(3):
            p.knob(1)
            seen.append(dstate())
        want = [(tb(5, BOTH), "BOTH", "5"), (tb(5, DIN), "DIN", "5"), (tb(5, USB), "USB", "5"), (tb(5, USB), "USB", "5")]
        check("dest: the encoder steps BOTH, DIN, USB and holds at USB; the text follows; MIDI OUT stays 5",
              seen == want, "" if seen == want else str(seen))
        check(f"dest: amo_dirty {p.long(DIRTY)}, bank-edited flag {p.long(EDIT_FLAG)}",
              p.long(DIRTY) == 1 and p.long(EDIT_FLAG) == 1)
        keys = []
        for _ in range(3):
            p.press("yes", 200)
            keys.append(dstate())
        p.knob(-5)
        keys.append(dstate())
        want = [(tb(5, BOTH), "BOTH", "5"), (tb(5, DIN), "DIN", "5"), (tb(5, USB), "USB", "5"), (tb(5, BOTH), "BOTH", "5")]
        check(f"dest: a key wraps USB -> BOTH, then DIN, USB; the encoder -5 holds at BOTH ({keys})", keys == want)
        p.poke(TAB, [tb(9, 3)])
        r0 = dstate()
        p.knob(1)
        r1 = dstate()
        check(f"dest: the reserved value 3 shows {r0[1]} and +1 -> {r1[0]:#04x} {r1[1]}",
              r0 == (tb(9, 3), "BOTH", "9") and r1 == (tb(9, DIN), "DIN", "9"))
        p.poke(TAB, [tb(0, USB)])
        check(f"dest: USB with MIDI OUT OFF shows {dstate()[1:]}", dstate() == (tb(0, USB), "USB", "OFF"))
        p.poke(TAB, [tb(4, BOTH)])
        p.knob(2)                               # USB on 4, as the reopened window must show it
        left = dstate()
        others = p.peek(TAB + 1, 2047)
        check("dest: only T1 of bank A pattern 1 changed", not any(others))
        p.press("no", 300)
        check(f"window: NO closes it ({p.long(PSET):#x})", p.long(PSET) == 0)
        p.chord("func", "bank")
        reopened = p.long(PSET)
        p.press("down"); p.press("right")
        for _ in range(6):
            p.press("down")
        top, row, sel, vis, cnt = struct.unpack(">5I", p.peek(p.long(LIST_PTR) + 4, 20))
        back = dstate()
        p.press("no", 300)
        check(f"dest: FUNC+BANK again ({reopened:#x}), T1's MIDI DEST (row {sel}) shows {back[1]} and MIDI OUT "
              f"{back[2]}, as left ({left[1]}, {left[2]}); NO closes it ({p.long(PSET):#x})",
              reopened != 0 and sel == 7 and back == left == (tb(4, USB), "USB", "4") and p.long(PSET) == 0)
        p.poke(TAB, [0])

        # ---- pitch ---------------------------------------------------------------------------------------
        # amo_note against what stock's PTCH formatter prints for the same raw value: 60 + its whole semitones
        stub = sym["amo_stage"]                 # move.l 4(%sp),%d1 ; jsr amo_note ; move.l %d1,%d0 ; rts
        text = stub + 64                        # the formatter's output buffer
        p.poke(stub, bytes.fromhex("222f0004" "4eb9") + struct.pack(">I", sym["amo_note"]) + bytes.fromhex("20014e75"))
        bad, shown = [], {}
        for raw in range(128):
            p.poke(text, bytes(16))
            p.call(PTCH_FMT, text, raw)
            shown[raw] = p.cstr(text)
            sign, whole = shown[raw][0], int(shown[raw][1:].split(".")[0])
            got, exp = p.call(stub, raw), NOTE_BASE + (whole if sign == "+" else -whole)
            if got != exp:
                bad.append((raw, shown[raw], got, exp))
        span = {shown[r]: p.call(stub, r) for r in (4, 47, 64, 81, 124)}
        p.poke(stub, bytes(80))
        steps = sorted({int(shown[r][1:].split(".")[0]) * (1 if shown[r][0] == "+" else -1)
                        for r in range(4, 125)})
        check(f"pitch: amo_note = 60 + the semitones stock's formatter prints, raw 0..127 ({len(bad)} wrong): {span}",
              not bad and span == {"-12.0": 48, "-3.4": 57, "+0.0": 60, "+3.4": 63, "+12.0": 72}, str(bad[:6]))
        check(f"pitch: raw 4..124 shows every semitone -12..+12, none skipped ({len(steps)} values)",
              steps == list(range(-12, 13)))

        # ---- din -----------------------------------------------------------------------------------------
        p.poke(MIDI_TRIG_CH1, [TRIG_CH])
        slot = TAB + (p.peek(PLAY_BANK, 1)[0] * 16 + p.peek(PLAY_PTN, 1)[0]) * 8
        p.drain()
        has_usb = "usbmidi_up" in sym
        if has_usb:
            UP, BUSY, ACC, ALEN, RHEAD, RTAIL, RING = (sym[k] for k in (
                "usbmidi_up", "usbmidi_tx_busy", "usbmidi_tx_acc", "usbmidi_tx_acc_len", "usbmidi_tx_rhead",
                "usbmidi_tx_rtail", "usbmidi_tx_ring"))
        usb_bytes = []                          # (port ms, byte) taken from USB MIDI's queue while it is held

        def usb_hold(up=True):
            """USB MIDI marked up (or down) with its encoder held busy: nothing is encoded, every queued
            message waits in usbmidi_tx_acc (and the ring past it); emptied here."""
            if has_usb:
                p.poke(ALEN, [0, 0]); p.poke(RHEAD, [0, 0]); p.poke(RTAIL, [0, 0])
                p.poke(BUSY, [1]); p.poke(UP, [1 if up else 0])
            usb_bytes.clear()

        def usb_release():
            if has_usb:
                p.poke(UP, [0]); p.poke(BUSY, [0]); p.poke(ALEN, [0, 0]); p.poke(RHEAD, [0, 0]); p.poke(RTAIL, [0, 0])

        def usb_take():
            """What USB MIDI's queue gained since the last take, stamped now, then emptied (a host reading it)."""
            if not has_usb or not p.peek(BUSY, 1)[0]:
                return b""
            n = struct.unpack(">H", p.peek(ALEN, 2))[0]
            got = p.peek(ACC, n) if n else b""
            h, t = struct.unpack(">HH", p.peek(RHEAD, 2) + p.peek(RTAIL, 2))
            while h != t:                       # [len][message] records, oldest first
                ln = p.peek(RING + h, 1)[0]
                got += bytes(p.peek(RING + ((h + 1 + i) & 4095), 1)[0] for i in range(ln))
                h = (h + 1 + ln) & 4095
            if got:
                p.poke(ALEN, [0, 0]); p.poke(RHEAD, [0, 0]); p.poke(RTAIL, [0, 0])
                usb_bytes.extend((p.ms, b) for b in got)
            return got

        heard = {}

        def start(key=84, listen=110, at=None):
            """One START of T1 (a chromatic note-on on its trig channel, the note-off after it); the notes
            heard on DIN over `listen` ms, stamped from the run that took the note-on. `at` = (ms, fn) runs fn
            that far in. heard["usb"]: the notes USB MIDI's queue took meanwhile (usb_hold), stamped alike."""
            p.midi = []
            usb_take(); usb_bytes.clear()
            p.cmd(f"midi {0x90 | TRIG_CH:02x} {key:02x} 64")
            p.run(STEP_MS)
            t0 = p.ms
            p.cmd(f"midi {0x80 | TRIG_CH:02x} {key:02x} 00")
            done = False
            while p.ms - t0 < listen:
                p.run(STEP_MS)
                p.drain()
                usb_take()
                if at and not done and p.ms - t0 >= at[0]:
                    at[1](); done = True
            heard["usb"] = [(round(ms - t0, 1), *n) for ms, *n in notes_timed(usb_bytes)]
            return [(round(ms - t0, 1), *n) for ms, *n in notes_timed(p.midi)]

        chans = []
        for ch in range(1, 17):
            p.poke(slot, [ch])
            got = start()
            on = [n for n in got if n[1] == "on"]
            off = [n for n in got if n[1] == "off"]
            ok = (len(on) == 1 and len(off) == 1 and on[0][2:] == (ch, 60, 100) and off[0][2:4] == (ch, 60)
                  and abs(off[0][0] - on[0][0] - GATE_MS) <= GATE_TOL_MS)
            chans.append(ch if ok else (ch, got))
        okc = [c for c in chans if isinstance(c, int)]
        check(f"din: note-on 60 vel 100 and its note-off {GATE_MS:.0f} ms later on channels {okc[:1]}..{okc[-1:]}"
              f" ({len(okc)} of 16)", len(okc) == 16, str([c for c in chans if not isinstance(c, int)][:3]))
        p.poke(slot, [5])
        dbg0 = p.long(sym["amo_dbg"])
        lo, hi = start(72), start(96)
        check(f"fast exit: with a channel set the second calls take the slow path (amo_dbg+0 {dbg0} -> "
              f"{p.long(sym['amo_dbg'])})", p.long(sym["amo_dbg"]) > dbg0)
        check(f"din: chromatic keys 72 and 96 (PTCH -12, +12) -> {lo[:1]} {hi[:1]}",
              lo[:1] and lo[0][1:4] == ("on", 5, 48) and hi[:1] and hi[0][1:4] == ("on", 5, 72))

        # ---- closing -------------------------------------------------------------------------------------
        ptn = p.peek(PLAY_PTN, 1)[0]
        got = start(at=(12, lambda: p.poke(PLAY_PTN, [(ptn + 1) & 15])))
        p.poke(PLAY_PTN, [ptn]); p.run(50); p.drain()
        on = [n for n in got if n[1] == "on"]
        off = [n for n in got if n[1] == "off"]
        check(f"closing: a pattern change 12 ms into the gate -> {got}",
              len(on) == 1 and len(off) == 1 and off[0][2:4] == on[0][2:4] and off[0][0] - on[0][0] < 12 + 8)

        # ---- overlap -------------------------------------------------------------------------------------
        # Two STARTs of T1 18 ms apart, as a sequencer trig and a key played by hand in CHROMATIC mode (one
        # funnel, so a MIDI IN note stands for either). The track is one voice: the second START closes the
        # first note at once and sounds its own for a whole gate. Neither is dropped, in either order.
        def two_starts(k1, k2):
            p.poke(slot, [5]); p.drain(); p.midi = []
            p.cmd(f"midi {0x90 | TRIG_CH:02x} {k1:02x} 64"); p.run(STEP_MS); t0 = p.ms
            while p.ms - t0 < 16:
                p.run(STEP_MS); p.drain()
            p.cmd(f"midi {0x90 | TRIG_CH:02x} {k2:02x} 64"); p.run(STEP_MS)
            while p.ms - t0 < 110:
                p.run(STEP_MS); p.drain()
            p.cmd(f"midi {0x80 | TRIG_CH:02x} {k1:02x} 00"); p.cmd(f"midi {0x80 | TRIG_CH:02x} {k2:02x} 00")
            p.run(100); p.drain()
            return [(round(ms - t0, 1), *n) for ms, *n in notes_timed(p.midi)]
        for k1, k2, n1, n2 in ((84, 86, 60, 62), (86, 84, 62, 60)):
            got = two_starts(k1, k2)
            kinds = [(g[1], g[3]) for g in got]
            ok = (kinds == [("on", n1), ("off", n1), ("on", n2), ("off", n2)]
                  and abs(got[1][0] - got[2][0]) <= 1 and 14 <= got[1][0] - got[0][0] <= 30
                  and abs(got[3][0] - got[2][0] - GATE_MS) <= GATE_TOL_MS)
            check(f"overlap: STARTs {n1} then {n2}, 18 ms apart -> the first closed at the second START, "
                  f"the second a full gate: {got}", ok)
        p.poke(slot, [0]); p.run(100); p.drain()

        # ---- mute ----------------------------------------------------------------------------------------
        # The silenced state is stock's mute/solo word (PATTERN MUTE republishes GLOBAL or PATTERN into it, MUTE
        # MODES reads it), so poking it stands for every way to mute: bit 8 + t muted, bit t soloed. A silenced
        # track sends no note-on; a note already sounding still closes at its gate; unmuted, it plays again.
        mw = p.long(MUTE_WORD)

        def put_mute(v):
            p.poke(MUTE_WORD, struct.pack(">I", v))

        def kinds(got):
            return [(g[1], g[3]) for g in got]
        p.poke(slot, [5]); p.drain()
        put_mute(mw | 1 << 8)
        got = start()
        check(f"mute: T1 muted -> no note-on, no note-off ({got})", got == [])
        put_mute(mw | 1 << 9)
        got = start()
        check(f"mute: only T2 muted -> T1 still plays ({kinds(got)})", kinds(got) == [("on", 60), ("off", 60)])
        put_mute(mw | 1 << 1)
        got = start()
        check(f"mute: T2 soloed -> T1 is soloed out, no note ({got})", got == [])
        put_mute(mw | 1 << 0)
        got = start()
        check(f"mute: T1 soloed -> it plays ({kinds(got)})", kinds(got) == [("on", 60), ("off", 60)])
        put_mute(mw)
        got = start(at=(12, lambda: put_mute(mw | 1 << 8)))
        on = [n for n in got if n[1] == "on"]
        off = [n for n in got if n[1] == "off"]
        check(f"mute: muted 12 ms into the gate -> the note-off still comes at the gate's end ({got})",
              len(on) == 1 and len(off) == 1 and abs(off[0][0] - on[0][0] - GATE_MS) <= GATE_TOL_MS)
        got = start()
        check(f"mute: still muted -> the next START sends nothing ({got})", got == [])
        put_mute(mw)
        got = start()
        check(f"mute: unmuted -> the next START plays again ({kinds(got)})", kinds(got) == [("on", 60), ("off", 60)])
        put_mute(mw); p.poke(slot, [0]); p.run(100); p.drain()

        # ---- off -----------------------------------------------------------------------------------------
        p.poke(slot, [0])
        p.run(100)                              # a pending note, if any, closes and drains
        dbg0 = p.long(sym["amo_dbg"])
        got = start()
        n_fast = p.long(sym["amo_dbg"]) - dbg0
        check(f"off: MIDI OUT = OFF sends no note ({got}), and the fast exit took every second call "
              f"(amo_dbg+0 moved by {n_fast})", got == [] and n_fast == 0)
        p.poke(slot, [tb(0, d) for d in (DIN, USB, 3, BOTH, DIN, USB, 3, DIN)])
        dbg0 = p.long(sym["amo_dbg"])
        got = start()
        n_fast = p.long(sym["amo_dbg"]) - dbg0
        p.poke(slot, bytes(8))
        check(f"off: MIDI OUT = OFF with MIDI DEST's bits set on all eight tracks sends no note ({got}), and the "
              f"fast exit still took every second call (amo_dbg+0 moved by {n_fast})", got == [] and n_fast == 0)
        dbg = [p.long(sym["amo_dbg"] + 4 * i) for i in range(9)]
        check(f"din: nothing dropped from the ring (amo_dbg {dbg})", dbg[6] == 0)

        # ---- outputs ------------------------------------------------------------------------------------
        # MIDI DEST per message: BOTH goes through stock's MIDI OUT entry 0x40010bc8, where USB's detour queues
        # it for USB MIDI while a host has the interface up (usbmidi_up) and lets it on to DIN; DIN enters past
        # that detour; USB queues for USB MIDI only. USB MIDI marked up and its encoder busy (no host takes a
        # transfer here), what it is given waits in its queue, read and emptied every step as a host would.
        CH = 7
        PAIR = [("on", CH, 60), ("off", CH, 60)]

        def amo(notes):
            """(kind, channel, note) of this module's notes (channel 7) among (ms, kind, ch, note, vel)."""
            return [tuple(n[1:4]) for n in notes if n[2] == CH]

        def outs(dest):
            """What a MIDI DEST should reach: (DIN, USB MIDI)."""
            d = BOTH if dest == 3 else dest
            return d in (BOTH, DIN), d in (BOTH, USB) and has_usb

        def expect(dest, seq):
            on_din, on_usb = outs(dest)
            return (seq if on_din else []), (seq if on_usb else [])

        mw = p.long(MUTE_WORD)
        for dest in (BOTH, DIN, USB, 3):
            name = DEST_NAME[dest] + (" (a byte from before MIDI DEST)" if dest == BOTH else "")
            p.poke(slot, [tb(CH, dest)]); usb_hold(); p.drain()
            dbg44 = p.long(sym["amo_dbg"] + 44)
            din = amo(start()); usb = amo(heard["usb"])
            lost = p.long(sym["amo_dbg"] + 44) - dbg44
            want_din, want_usb = expect(dest, PAIR)
            check(f"outputs: {name}: a START -> DIN {din}, USB MIDI {usb}"
                  + ("" if has_usb or dest != USB else f" (no USB in the remix: {lost} not sent, amo_dbg+44)"),
                  din == want_din and usb == want_usb and (has_usb or dest != USB or lost == 2))
            if dest == 3:
                continue
            # a retrig: amo_retrig as the renderer's jsr runs it (track 0), 12 ms into the gate
            def retrig():
                p.poke(NIBBLE, [0])
                p.call(sym["amo_retrig"], 0, 0, 0)
            din_t = start(at=(12, retrig)); usb_t = heard["usb"]
            want_din, want_usb = expect(dest, PAIR + PAIR)
            gates = [n[0] for n in (din_t if want_din else usb_t) if n[2] == CH]
            check(f"outputs: {name}: a retrig 12 ms into the gate closes the note and sends it again -> DIN "
                  f"{amo(din_t)}, USB MIDI {amo(usb_t)}",
                  amo(din_t) == want_din and amo(usb_t) == want_usb
                  and (not gates or (abs(gates[1] - gates[2]) <= 1 and abs(gates[3] - gates[2] - GATE_MS) <= GATE_TOL_MS)))
            # a pattern change 12 ms into the gate: the note-off at once, where the note-on went
            ptn = p.peek(PLAY_PTN, 1)[0]
            din_t = start(at=(12, lambda: p.poke(PLAY_PTN, [(ptn + 1) & 15]))); usb_t = heard["usb"]
            p.poke(PLAY_PTN, [ptn]); p.run(50); p.drain(); usb_take()
            want_din, want_usb = expect(dest, PAIR)
            gates = [n[0] for n in (din_t if want_din else usb_t) if n[2] == CH]
            check(f"outputs: {name}: a pattern change 12 ms into the gate -> DIN {amo(din_t)}, USB MIDI "
                  f"{amo(usb_t)}, the note-off {gates[1] - gates[0] if len(gates) > 1 else '-'} ms after the note-on",
                  amo(din_t) == want_din and amo(usb_t) == want_usb and (not gates or gates[1] - gates[0] < 12 + 8))
            # muted: nothing; muted in the gate: the note-off still at the gate's end, where the note-on went
            p.poke(MUTE_WORD, struct.pack(">I", mw | 1 << 8))
            din = amo(start()); usb = amo(heard["usb"])
            p.poke(MUTE_WORD, struct.pack(">I", mw))
            check(f"outputs: {name}: T1 muted -> DIN {din}, USB MIDI {usb}", din == [] and usb == [])
            din_t = start(at=(12, lambda: p.poke(MUTE_WORD, struct.pack(">I", mw | 1 << 8)))); usb_t = heard["usb"]
            p.poke(MUTE_WORD, struct.pack(">I", mw))
            gates = [n[0] for n in (din_t if outs(dest)[0] else usb_t) if n[2] == CH]
            check(f"outputs: {name}: muted 12 ms into the gate -> DIN {amo(din_t)}, USB MIDI {amo(usb_t)}, the "
                  f"note-off at the gate's end",
                  (amo(din_t), amo(usb_t)) == expect(dest, PAIR)
                  and (not gates or abs(gates[1] - gates[0] - GATE_MS) <= GATE_TOL_MS))
        if has_usb:
            usb_hold(up=False)
            p.poke(slot, [tb(CH, USB)])
            din = amo(start()); usb = amo(heard["usb"])
            check(f"outputs: USB with USB MIDI down (no host) -> DIN {din}, USB MIDI {usb}", din == [] and usb == [])
            usb_hold()

        # a MIDI DEST edit while the note sounds: the note-off goes where the note-on went, the next START to the new
        for d1, d2 in ((BOTH, DIN), (DIN, USB), (USB, BOTH), (DIN, BOTH)):
            p.poke(slot, [tb(CH, d1)]); usb_hold(); p.drain()
            din1 = amo(start(at=(12, lambda: p.poke(slot, [tb(CH, d2)])))); usb1 = amo(heard["usb"])
            din2 = amo(start()); usb2 = amo(heard["usb"])
            check(f"outputs: MIDI DEST {DEST_NAME[d1]} -> {DEST_NAME[d2]} 12 ms into the gate: the note closes on "
                  f"DIN {din1}, USB MIDI {usb1}; the next START -> DIN {din2}, USB MIDI {usb2}",
                  (din1, usb1) == expect(d1, PAIR) and (din2, usb2) == expect(d2, PAIR))
        p.poke(slot, [0]); p.run(100); p.drain(); usb_take(); usb_release()
        dbg = [p.long(sym["amo_dbg"] + 4 * i) for i in range(12)]
        check(f"outputs: nothing dropped from the ring; sent DIN only {dbg[9]}, queued USB only {dbg[10]}, USB "
              f"only and not sent {dbg[11]} (amo_dbg {dbg})", dbg[6] == 0 and dbg[9] > 0
              and (dbg[10] > 0) == has_usb)

        # ---- utm -----------------------------------------------------------------------------------------
        # USB MIDI TRACKS sends its own note on USB MIDI only, on the track's TRIG CHANNEL (13 for T1 here). With
        # MIDI DEST DIN this module's note stays off USB MIDI: one note there, not two.
        if "utm_retrig" in sym:
            for dest in (BOTH, DIN, USB):
                p.poke(slot, [tb(CH, dest)]); usb_hold(); p.drain()
                din_t = start(); usb_t = heard["usb"]
                utm = [tuple(n[1:4]) for n in usb_t if n[2] == TRIG_CH + 1 and n[1] == "on"]
                want_din, want_usb = expect(dest, PAIR)
                check(f"utm: {DEST_NAME[dest]}: USB MIDI gets USB MIDI TRACKS' note {utm[:1]} and this module's "
                      f"{amo(usb_t)}; DIN gets {[tuple(n[1:4]) for n in din_t]}",
                      len(utm) == 1 and amo(usb_t) == want_usb and [tuple(n[1:4]) for n in din_t] == want_din)
            p.poke(slot, [0]); p.run(100); p.drain(); usb_take(); usb_release()

        # ---- chain ---------------------------------------------------------------------------------------
        # With USB MIDI TRACKS in the remix the renderer's retrig call (0x4000421e) is ours, amo_retrig, and it
        # jumps on to utm_retrig, which jumps to stock's start handler: a retrig of T1 runs all three, and
        # the START frame's note still reaches DIN and USB MIDI's queue.
        if "utm_retrig" in sym:
            operand = p.long(RETRIG_OPERAND)
            check(f"chain: the retrig call operand is amo_retrig ({operand:#x})", operand == sym["amo_retrig"])
            p.poke(slot, [7])
            p.poke(sym["usbmidi_tx_acc_len"], [0, 0]); p.poke(sym["usbmidi_tx_busy"], [1]); p.poke(sym["usbmidi_up"], [1])
            p.poke(NIBBLE, [0]); p.drain()
            p.cmd(f"watch {sym['amo_retrig']:#x},{sym['utm_retrig']:#x},{START_HANDLER:#x}")
            p.cmd("hits", "hits")
            p.midi = []
            p.call(sym["amo_retrig"], 0, 0, 0)          # (track 0): what the renderer's jsr does on a retrig
            hit = p.cmd("hits", "hits").split()
            pcs = [int(h.split(":")[1], 16) for h in hit[2:]]
            pcs = [x for i, x in enumerate(pcs) if i == 0 or x != pcs[i - 1]]   # a call's entry is seen twice
            for _ in range(20):
                p.run(STEP_MS); p.drain()
            got = [n[1:4] for n in notes_timed(p.midi)]
            nacc = struct.unpack(">H", p.peek(sym["usbmidi_tx_acc_len"], 2))[0]
            p.cmd("watch off")
            p.poke(sym["usbmidi_up"], [0]); p.poke(sym["usbmidi_tx_busy"], [0])
            p.poke(sym["usbmidi_tx_acc_len"], [0, 0]); p.poke(slot, [0])
            check(f"chain: a retrig runs amo_retrig, utm_retrig, stock's handler in that order (hits "
                  f"{[hex(x) for x in pcs]}), DIN gets {got}, USB's queue {nacc} B",
                  pcs[:3] == [sym["amo_retrig"], sym["utm_retrig"], START_HANDLER]
                  and ("on", 7, 60) in got)
    finally:
        p.quit()

    project_part(a, sym, check)
    print(f"verify_audiomidiout: {len(fails)} failure(s)" + (": " + "; ".join(fails) if fails else ""))
    return 1 if fails else 0


def project_part(a, sym, check):
    if not a.project:
        pf = pathlib.Path.home() / ".octabam_project"
        a.project = pf.read_text().strip() if pf.is_file() else ""
    if not a.project:
        print("  [SKIP] verify_audiomidiout: load and save need a project (--project, OT_PROJECT or ~/.octabam_project)")
        return
    sys.path.insert(0, str(ROOT / "tools/emu"))
    import emu_card
    TAB = sym["amo_tab"]
    proj = OUT / "project"
    shutil.copytree(pathlib.Path(a.project).expanduser(), proj)
    for f in proj.iterdir():
        if f.name.lower().startswith("audiomidi."):
            f.unlink()
    table = bytearray(2048)
    table[(1 * 16 + 5) * 8 + 2] = 9             # bank B, pattern 6, T3: channel 9, as written before MIDI DEST
    table[(1 * 16 + 5) * 8 + 3] = tb(10, DIN)   # B06 T4: DIN on 10
    table[(2 * 16 + 0) * 8 + 0] = tb(1, USB)    # C01 T1: USB on 1
    table[(15 * 16 + 15) * 8 + 7] = tb(0, USB)  # P16 T8: USB, MIDI OUT OFF
    table[(0 * 16 + 15) * 8 + 4] = tb(16, DIN)  # A16 T5: DIN on 16, in the bank a power-up restores from CS1
    marks = "B06 T3 = 9, B06 T4 = DIN 10, C01 T1 = USB 1, P16 T8 = USB OFF, A16 T5 = DIN 16"
    (proj / "audiomidi.work").write_bytes(struct.pack(">4sIII", b"AMOW", 1, 2048, zlib.crc32(table)) + table)
    py = str(PY) if PY.is_file() else sys.executable
    r = subprocess.run([py, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(proj), "OCTABAM", "AMO",
                        "--tree", str(OUT / "tree"), "--out", str(OUT / "card.img")], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        check("load: the card staged", False, (r.stdout + r.stderr)[-400:])
        return
    p = Port(["--image", OUT / "image.bin", "--card", OUT / "card.img", "--mount", "--set", "OCTABAM", "--project", "AMO",
              "--internal-clock", "--load-ms", "20000", "--card-rw", "--interactive", "--mkii", "--main-level", "off"],
             OUT / "port_project.txt")
    try:
        p.run(1500)
        p.press("no", 300)
        got = p.peek(TAB, 2048)
        check(f"load: amo_tab after the load is audiomidi.work's byte for byte ({marks}; "
              f"{sum(a != b for a, b in zip(got, table))} bytes differ)", got == bytes(table))
        table[1 * 8 + 7] = tb(16, DIN)          # bank A, pattern 2, T8: DIN on 16
        p.poke(TAB + 1 * 8 + 7, [tb(16, DIN)])
        p.poke(sym["amo_dirty"], [0, 0, 0, 1])
        p.poke(EDIT_FLAG, [0, 0, 0, 1])
        # SAVE PROJECT on the MKII panel: PROJ, RIGHT, DOWN, YES, YES (verify_pattern_mute's keys)
        p.press("proj", 1000); p.press("right", 700); p.press("down", 500); p.press("yes", 1100); p.press("yes", 30000)
        p.cmd("card flush", "card")
        saved = bytes(table)
        files = {k.upper(): v for k, v in emu_card.extract_image((OUT / "card.img").read_bytes()).items()}
        hdr = struct.pack(">4sIII", b"AMOW", 1, 2048, zlib.crc32(table))
        for name in ("AUDIOMIDI.WORK", "AUDIOMIDI.STRD"):
            f = files.get(f"OCTABAM/AMO/{name}")
            check(f"save: {name} is 'AMOW' v1, 2048 B, its CRC, with {marks} and A02 T8 = DIN 16"
                  f" ({'missing' if f is None else f'{len(f)} B, header {f[:16].hex()}'})",
                  f is not None and f == hdr + bytes(table))
    finally:
        p.quit()

    # ---- close: the saved card on the MKI panel, an edit in the window, no SAVE ----------------------------
    p = Port(["--image", OUT / "image.bin", "--card", OUT / "card.img", "--mount", "--set", "OCTABAM", "--project", "AMO",
              "--internal-clock", "--load-ms", "20000", "--card-rw", "--interactive", "--main-level", "off"],
             OUT / "port_close.txt")
    try:
        p.run(1500)
        p.press("no", 300)
        p.chord("func", "bank")
        opened = p.long(PSET)
        p.press("down"); p.press("right")
        for _ in range(5):
            p.press("down")
        at = (p.peek(UI_BANK, 1)[0] * 16 + p.peek(UI_PTN, 1)[0]) * 8          # T1 of the shown pattern
        p.knob(3)                               # MIDI OUT: 3
        p.press("down")
        p.knob(2)                               # MIDI DEST: USB
        edited = p.peek(TAB + at, 1)[0]
        p.press("no", 500)
        closed = p.long(PSET)
        p.run(1000)
        p.cmd("card flush", "card")
        table[at] = edited
        files = {k.upper(): v for k, v in emu_card.extract_image((OUT / "card.img").read_bytes()).items()}
        f = files.get("OCTABAM/AMO/AUDIOMIDI.WORK")
        check(f"close: FUNC+BANK ({opened:#x}), MIDI OUT of T1 +3 and MIDI DEST +2 -> {edited:#04x}, NO ({closed:#x}):"
              f" audiomidi.work holds it with no SAVE, audiomidi.strd does not",
              opened != 0 and closed == 0 and edited == tb(3, USB) and at < 128 and f is not None
              and f[16:] == bytes(table) and files.get("OCTABAM/AMO/AUDIOMIDI.STRD", b"")[16:] == saved)
        (OUT / "cs1.bin").write_bytes(b"".join(p.peek(0x10000000 + i, 4096) for i in range(0, 0x100000, 4096)))
    finally:
        p.quit()

    # ---- power: that card, CS1 as that boot left it, the firmware's own power-up load ---------------------
    # Stock restores the current bank (A) from CS1 and reads only the others from their files.
    shutil.copy2(OUT / "card.img", OUT / "card_power.img")
    p = Port(["--image", OUT / "image.bin", "--card", OUT / "card_power.img", "--mount", "--set", "OCTABAM",
              "--project", "AMO", "--boot-load", "--cs1-in", OUT / "cs1.bin", "--internal-clock", "--load-ms", "20000",
              "--interactive", "--main-level", "off"], OUT / "port_power.txt")
    try:
        p.run(3000)
        got = p.peek(TAB, 2048)
    finally:
        p.quit()
    diff = [(i // 128, i // 8 % 16 + 1, i % 8 + 1, got[i], table[i]) for i in range(2048) if got[i] != table[i]]
    check(f"power: amo_tab after a power cycle holds the SAVEd A02 T8 = DIN 16, the unsaved A01 T1 = {table[at]:#04x} "
          f"(USB 3; the current bank, restored by stock from CS1) and {marks} (bank, pattern, track, got, want: "
          f"{diff[:4]})", not diff)


if __name__ == "__main__":
    sys.exit(main())
