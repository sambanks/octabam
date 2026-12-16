#!/usr/bin/env python3
"""FILLER under the ColdFire port: which tracks play FILL, chosen per pattern.

    python3 tools/verify/verify_filler.py REMIX

One boot of out/mainos_bus.bin under --interactive, no card (filler.work is
STORE's file calls, AUDIOMIDIOUT's code; its save and reload need a project
and are left to the hardware report). The gate:

  condition   stock's trig condition test 0x400a5164(track, 0, condition, 0)
              called in the image, for FILL (1) and NOT FILL (2), the 16
              tracks, FILL off / the global byte / the track's own byte, the
              playing pattern's mask 0, the track left out, every other track
              left out: skip = !on for FILL, on for NOT FILL, on = not left
              out and (global or own); mask 0 is stock's answer
  pattern     the mask is the playing pattern's: another pattern's leaves
              the answer stock's
  short       GRID RECORDING, PAGE tapped: the page changes (0x40048844
              reached once), no window, the timer gone
  long        PAGE held 3 s: the window opens, NO_FLIP is set; released:
              the page does not change, the window stays
  track       TRACK 1 / 5 / 1 toggle the shown pattern's bits; stock's bank
              edited flag set; the screen shot in out/filler_verify
  close       YES: the window, its layer and the timer gone; a TRACK key
              then changes no mask; a short PAGE pages again
  combo       PAGE + trig 1 held 3 s: no window (stock's NO_FLIP)
  ohf         GRID RECORDING off, PAGE alone (ONEHANDFILL): the global FILL
              byte on, and the condition test leaves the masked tracks out
  midi        MIDI mode: TRACK 1 toggles the MIDI byte

SKIPs without the port or the module.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/emu"))
import lcd_view  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
IMAGE = ROOT / "out/mainos_bus.bin"
ELF = ROOT / "out/platform/runtime/runtime.elf"
OUT = ROOT / "out/filler_verify"

EVAL = 0x400A5164                               # (track, step, condition, first) -> 1 = skip
GLOBAL, ACTIVE = 0x46107958, 0x46107959
PLAY_BANK, PLAY_PTN = 0x800065BD, 0x800065BE
UI_BANK, UI_PTN = 0x100B14CE, 0x100B14D0
GRID = 0x460D1736
NO_FLIP = 0x460D1754
MIDIMODE = 0x80000012
EDIT_FLAG = 0x100F8598
PAGE_FLIP = 0x40048844
HOLD = 3000                                     # the port's soft timer runs ~2x slow: ~1 s on the MKI (MORPH's LONG)                          # GRID RECORDING's page change (at PAGE's release)
KEYS = {"no": (38, 2), "yes": (38, 1), "up": (38, 3), "page": (35, 3), "rec": (37, 1), "trig1": (32, 0),
        **{f"t{k + 1}": (34, k) for k in range(8)}}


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
        self.reply("ready")

    def reply(self, head):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the port exited")
            w = line.split()
            if w and w[0] in (head, "err"):
                if w[0] == "err":
                    raise RuntimeError(line.strip())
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

    def slong(self, a):
        return struct.unpack(">i", self.peek(a, 4))[0]

    def poke(self, a, data):
        self.cmd(f"poke {a:#x} {bytes(data).hex()}")

    def call(self, a, *args):
        line = "call " + " ".join(f"{x:#x}" for x in (a, *args))
        for _ in range(200):
            try:
                return int(self.cmd(line).split("d0=")[1], 16)
            except RuntimeError as e:
                if "not main's spin" not in str(e):
                    raise
                self.run(1)
        raise RuntimeError(f"{line}: main never idle")

    def key(self, name, down, settle=120):
        row, bit = KEYS[name]
        m = self.held.get(row, 0)
        self.held[row] = m | (1 << bit) if down else m & ~(1 << bit)
        self.cmd(f"key {row:#x} {self.held[row]:#x}")
        self.run(settle)

    def tap(self, name, settle=200):
        self.key(name, True, 40)
        self.key(name, False, settle)

    def hits(self):
        return int(self.cmd("hits", "hits").split()[1][2:])

    def quit(self):
        try:
            self.cmd("quit")
        except Exception:
            self.p.kill()
        self.log.close()


def shot(name):
    lcd = OUT / "screen.lcd"
    if lcd.is_file():
        rows = lcd_view.screen(lcd.read_bytes())
        lcd_view.png(rows, OUT / f"{name}.png")
        (OUT / f"{name}.txt").write_text(lcd_view.term(rows) + "\n")


def condition(p, sym, check):
    tab = sym["flr_tab"]
    bank, ptn = 2, 5                            # the playing pattern C06
    slot = tab + (bank * 16 + ptn) * 2
    p.poke(PLAY_BANK, [bank])
    p.poke(PLAY_PTN, [ptn])
    bad = []
    n = 0
    for t in range(16):
        bit = t ^ 8                             # the word: audio << 8 | MIDI
        for mask, out in ((0, False), (1 << bit, True), (0xFFFF & ~(1 << bit), False)):
            p.poke(slot, struct.pack(">H", mask))
            for glob, own in ((0, 0), (1, 0), (0, 1)):
                p.poke(GLOBAL, [glob])
                act = bytearray(16)
                act[t] = own
                p.poke(ACTIVE, act)
                on = bool(glob or own) and not out
                for cond, want in ((1, int(not on)), (2, int(on))):
                    got = p.call(EVAL, t, 0, cond, 0) & 0xFF
                    n += 1
                    if got != want:
                        bad.append((t, f"{mask:04x}", glob, own, cond, got, want))
    check(f"condition: {n} calls of 0x400a5164 (16 tracks x masks 0 / out / others out x FILL off / global / own "
          f"x FILL, NOT FILL) as the rule says", not bad, f"first differences: {bad[:4]}")
    p.poke(slot, struct.pack(">H", 0x00FF))     # C06: every audio track left out
    p.poke(PLAY_PTN, [ptn + 1])                 # but C07 plays
    p.poke(GLOBAL, [1])
    p.poke(ACTIVE, bytes(16))
    got = [p.call(EVAL, t, 0, 1, 0) & 0xFF for t in range(8)]
    check(f"pattern: C06 masked, C07 playing, FILL on -> FILL trigs skip {got} (stock: all 0)", got == [0] * 8)
    p.poke(slot, b"\0\0")
    p.poke(PLAY_BANK, [0])
    p.poke(PLAY_PTN, [0])
    p.poke(GLOBAL, [0])


def board(p, sym):
    return dict(state=p.long(sym["flr_state"]), win=p.long(sym["flw_win"]), timer=p.slong(sym["flr_timer"]),
                noflip=p.long(NO_FLIP))


def gestures(p, sym, check):
    tab = sym["flr_tab"]
    p.tap("rec", 400)
    check(f"grid: REC -> GRID RECORDING {p.long(GRID):#x}", p.long(GRID) != 0)
    ui = (p.peek(UI_BANK, 1)[0] & 15) * 16 + (p.peek(UI_PTN, 1)[0] & 15)
    slot = tab + ui * 2

    p.cmd(f"watch {PAGE_FLIP:#x}")
    p.hits()
    p.key("page", True, 300)
    mid = board(p, sym)
    p.key("page", False, 300)
    b = board(p, sym)
    n = p.hits()
    check(f"short: PAGE 300 ms -> {mid}; released -> {b}; the page changed {n} time(s)",
          mid["state"] == 1 and mid["timer"] >= 0 and b["state"] == 0 and b["win"] == 0 and b["timer"] == -1
          and n == 1)

    p.key("page", True, HOLD)
    held = board(p, sym)
    shot("01_window_open")
    p.key("page", False, 300)
    rel = board(p, sym)
    n = p.hits()
    check(f"long: PAGE 3 s -> {held}; released -> {rel}; the page changed {n} time(s)",
          held["state"] == 2 and held["win"] != 0 and held["noflip"] == 1 and rel["state"] == 2
          and rel["win"] != 0 and n == 0)

    p.poke(EDIT_FLAG, b"\0\0\0\0")
    seen = []
    for k in ("t1", "t5", "t1"):
        p.tap(k, 200)
        seen.append(p.peek(slot, 2).hex())
    check(f"track: TRACK 1, 5, 1 -> the shown pattern's bytes {seen}; bank edited {p.long(EDIT_FLAG)}, "
          f"flr_edited {p.long(sym['flr_edited'])}",
          seen == ["0100", "1100", "1000"] and p.long(EDIT_FLAG) == 1 and p.long(sym["flr_edited"]) == 1)
    for k in ("t2", "t3", "t4", "t5", "t6", "t7", "t8"):   # T5 back in, the others out: T1 and T5 play FILL
        p.tap(k, 120)
    want = bytes([0b11101110, 0])
    shot("02_T1_T5")
    check(f"track: T1 and T5 in -> {p.peek(slot, 2).hex()} (want {want.hex()})", p.peek(slot, 2) == want)

    p.tap("yes", 300)
    b = board(p, sym)
    shot("03_closed")
    check(f"close: YES -> {b}, layer pushed {p.long(sym['flw_pushed'])}",
          b["state"] == 0 and b["win"] == 0 and b["timer"] == -1 and p.long(sym["flw_pushed"]) == 0)
    p.tap("t2", 200)
    check(f"close: TRACK 2 after the close -> {p.peek(slot, 2).hex()} (unchanged)", p.peek(slot, 2) == want)
    p.hits()
    p.key("page", True, 200)
    p.key("page", False, 300)
    n = p.hits()
    check(f"close: a short PAGE after the window pages ({n} time(s))", n == 1)

    p.key("page", True, 100)
    p.tap("trig1", 100)
    p.run(HOLD)
    c = board(p, sym)
    p.key("page", False, 300)
    after = board(p, sym)
    check(f"combo: PAGE + trig 1 held 3 s -> {c}; released -> {after}",
          c["win"] == 0 and c["state"] == 0 and after["state"] == 0 and after["timer"] == -1)
    p.key("up", True, 100)
    p.key("page", True, HOLD)
    u = board(p, sym)
    p.key("page", False, 200)
    p.key("up", False, 300)
    check(f"up: GRID RECORDING, UP + PAGE held 3 s (stock's FILL) -> {u}", u["state"] == 0 and u["win"] == 0)
    p.cmd("watch off")

    p.poke(MIDIMODE, [1])                       # still in GRID RECORDING
    p.run(200)
    p.key("page", True, HOLD)
    p.key("page", False, 200)
    shot("04_midi")
    p.tap("t3", 200)
    mb = p.peek(slot, 2)
    p.tap("yes", 300)
    p.poke(MIDIMODE, [0])
    check(f"midi: MIDI mode, TRACK 3 -> {mb.hex()} (the MIDI byte, bit 2)", mb == bytes([0b11101110, 0b100]))

    # last: the port reads no key after a call
    p.tap("rec", 400)                        # GRID RECORDING off
    p.poke(PLAY_BANK, p.peek(UI_BANK, 1))
    p.poke(PLAY_PTN, p.peek(UI_PTN, 1))
    p.key("page", True, 300)
    g = p.peek(GLOBAL, 1)[0]
    held = board(p, sym)
    skip = [p.call(EVAL, t, 0, 1, 0) & 0xFF for t in range(8)]
    nskip = [p.call(EVAL, t, 0, 2, 0) & 0xFF for t in range(8)]
    p.run(HOLD)
    late = board(p, sym)
    check(f"ohf: GRID {p.long(GRID):#x}, PAGE alone -> global FILL {g}, {held}; FILL trigs skip {skip}, "
          f"NOT FILL skip {nskip}; 3.3 s on -> {late}",
          p.long(GRID) == 0 and g == 1 and skip == [0, 1, 1, 1, 0, 1, 1, 1] and nskip == [1, 0, 0, 0, 1, 0, 0, 0]
          and held["state"] == 0 and late["win"] == 0)

def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX")
    if not remix:
        sys.exit("verify_filler: a REMIX")
    if "FILLER" not in registry.remix(remix).modules:
        print(f"  [ -- ] verify_filler: {remix} carries no FILLER")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_filler: no port binary (make emu-cf)")
        return 0
    if not IMAGE.is_file():
        print("  [FAIL] verify_filler: no out/mainos_bus.bin (make bus)")
        return 1
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    shutil.copy2(IMAGE, OUT / "image.bin")
    sym = symbols()
    fails = []

    def check(what, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail and not ok else ''}")
        if not ok:
            fails.append(what.split(":")[0])

    p = Port(["--image", OUT / "image.bin", "--interactive", "--frame", "--main-level", "off",
              "--lcd", OUT / "screen.lcd"], OUT / "port.txt")
    try:
        p.run(3000)
        p.tap("no", 300)                        # the boot's SET DATE/TIME prompt
        gestures(p, sym, check)
    finally:
        p.quit()
    p = Port(["--image", OUT / "image.bin", "--interactive", "--frame", "--main-level", "off"], OUT / "port2.txt")
    try:
        p.run(3000)
        p.tap("no", 300)
        condition(p, sym, check)
    finally:
        p.quit()
    print(f"verify_filler: {len(fails)} failure(s)" + (": " + "; ".join(fails) if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
