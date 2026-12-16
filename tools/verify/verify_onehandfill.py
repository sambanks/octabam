#!/usr/bin/env python3
"""ONEHANDFILL under the ColdFire port: PAGE alone holds FILL where stock's
PAGE alone does nothing, and every other PAGE gesture stays stock's.

    python3 tools/verify/verify_onehandfill.py REMIX

Two boots of out/mainos_bus.bin under --interactive, no card: the MKI panel,
then the MKII's (PAGE is key 0x1b in both, the same handler 0x4004ffc4).
After each gesture the gate reads the FILL word 0x46107958, the per-track
active and pending bytes (0x46107959, 0x46107969), the momentary flag
0x460d1a8c and ohf_own:

  alone       trig mode TRACKS, then QUICK MUTE: PAGE pressed -> FILL on and
              momentary, still on 300 ms later; released -> FILL off
  modes       CHROMATIC, SLOTS, SLICES, DELAY CONTROL: PAGE alone leaves FILL
              off and reaches the trig mode's PAGE (0x4004fd74: pages, slot
              pages, slice pages, DELAY CONTROL), press and release, as
              stock; in TRACKS and QUICK MUTE it does not reach it
  up          UP + PAGE: FILL while PAGE is held (stock's momentary)
  down        DOWN + PAGE (transport stopped): every track's FILL active now
  latch       UP + DOWN + PAGE: FILL stays on after every key is let go; PAGE
              alone then takes it off at its release
  order       PAGE alone, UP pressed, PAGE released: FILL off. UP + PAGE, UP
              released first, PAGE released: FILL off, ohf_own never set
  grid        GRID RECORDING on (REC): PAGE alone leaves FILL off
  func        FUNC + PAGE: 0x4004ffc4 is not reached, FILL stays off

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

EMU = ROOT / "out/emu/ot_emu"
IMAGE = ROOT / "out/mainos_bus.bin"
ELF = ROOT / "out/platform/runtime/runtime.elf"
OUT = ROOT / "out/onehandfill_verify"

FILL, ACTIVE, PENDING = 0x46107958, 0x46107959, 0x46107969
MOMENTARY = 0x460D1A8C                          # stock: FILL goes off at PAGE's release
GRID = 0x460D1736                               # GRID RECORDING
TMODE = 0x460D16F0                              # trig mode: 0 TRACKS 1 CHROMATIC 2 SLOTS 3 SLICES 4 QUICK MUTE 5 DELAY CONTROL
PAGE_HANDLER = 0x4004FFC4
MODE_PAGE = 0x4004FD74                          # the trig mode's PAGE (nothing in TRACKS and QUICK MUTE; the keyboard page in CHROMATIC, pages elsewhere)
KEYS = {"no": (38, 2), "func": (37, 5), "up": (38, 3), "down": (36, 0), "page": (35, 3), "rec": (37, 1)}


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
        """The reply that starts with `head` (or err); the port's own log lines are not replies."""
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

    def poke_long(self, a, v):
        self.cmd(f"poke {a:#x} {v:08x}")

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


def board(p, own):
    return dict(fill=p.peek(FILL, 1)[0], active=sum(p.peek(ACTIVE, 16)), pending=sum(p.peek(PENDING, 16)),
                mom=p.long(MOMENTARY), own=p.long(own))


def fill_off(p):
    """UP + PAGE pressed and let go: stock's way to end any FILL."""
    p.key("up", True); p.tap("page"); p.key("up", False)


def panel(tag, mkii, sym, check):
    own = sym["ohf_own"]
    p = Port(["--image", OUT / "image.bin", "--interactive", "--frame", "--main-level", "off",
              *(["--mkii"] if mkii else [])], OUT / f"port_{tag}.txt")
    try:
        p.run(3000)
        p.tap("no", 300)                        # the boot's SET DATE/TIME prompt
        p.cmd(f"watch {MODE_PAGE:#x}")
        for mode, name in ((0, "TRACKS"), (4, "QUICK MUTE")):
            p.poke_long(TMODE, mode)
            p.hits()
            p.key("page", True)
            held = board(p, own)
            p.run(300)
            later = board(p, own)
            p.key("page", False)
            after = board(p, own)
            n = p.hits()
            check(f"{tag} alone: {name}, PAGE held -> {held}, 300 ms on -> fill {later['fill']}; released -> {after}; "
                  f"the mode's PAGE reached {n} time(s)",
                  held["fill"] == 1 and held["mom"] == 1 and held["own"] == 1 and later["fill"] == 1
                  and after["fill"] == 0 and after["mom"] == 0 and after["own"] == 0 and n == 0)
        for mode, name in ((1, "CHROMATIC"), (2, "SLOTS"), (3, "SLICES"), (5, "DELAY CONTROL")):
            p.poke_long(TMODE, mode)
            p.hits()
            p.key("page", True)
            held = board(p, own)
            p.key("page", False)
            n = p.hits()
            check(f"{tag} modes: {name}, PAGE alone -> fill {held['fill']}, own {held['own']}; "
                  f"the mode's PAGE reached {n} time(s) (press and release)",
                  held["fill"] == 0 and held["own"] == 0 and board(p, own)["fill"] == 0 and n == 2)
        p.cmd("watch off")
        p.poke_long(TMODE, 0)

        p.key("up", True); p.key("page", True)
        held = board(p, own)
        p.key("page", False)
        after = board(p, own)
        p.key("up", False)
        check(f"{tag} up: UP + PAGE held -> fill {held['fill']} (own {held['own']}); PAGE released -> fill {after['fill']}",
              held["fill"] == 1 and held["mom"] == 1 and held["own"] == 0 and after["fill"] == 0)

        p.key("down", True); p.tap("page"); p.key("down", False)
        b = board(p, own)
        check(f"{tag} down: DOWN + PAGE, stopped -> active {b['active']}/16, fill {b['fill']}, own {b['own']}",
              b["active"] == 16 and b["fill"] == 0 and b["own"] == 0)
        fill_off(p)

        p.key("up", True); p.key("down", True); p.tap("page"); p.key("up", False); p.key("down", False)
        latched = board(p, own)
        p.run(300)
        still = board(p, own)["fill"]
        p.key("page", True)
        on = board(p, own)["fill"]
        p.key("page", False)
        off = board(p, own)
        check(f"{tag} latch: UP + DOWN + PAGE -> fill {latched['fill']} (momentary {latched['mom']}), "
              f"300 ms later {still}; PAGE alone {on}, released -> {off['fill']}",
              latched["fill"] == 1 and latched["mom"] == 0 and still == 1 and on == 1 and off["fill"] == 0)

        p.key("page", True); p.key("up", True); p.key("page", False)
        a = board(p, own)
        p.key("up", False)
        p.key("up", True); p.key("page", True); p.key("up", False)
        mid = board(p, own)
        p.key("page", False)
        b = board(p, own)
        check(f"{tag} order: PAGE, UP, PAGE up -> fill {a['fill']}, own {a['own']}; UP + PAGE, UP up -> fill "
              f"{mid['fill']}, own {mid['own']}; PAGE up -> fill {b['fill']}",
              a["fill"] == 0 and a["own"] == 0 and mid["fill"] == 1 and mid["own"] == 0 and b["fill"] == 0)

        p.tap("rec", 400)
        grid = p.long(GRID)
        p.key("page", True)
        g = board(p, own)
        p.key("page", False)
        p.tap("rec", 400)
        check(f"{tag} grid: REC -> GRID RECORDING {grid:#x}; PAGE alone -> fill {g['fill']}, own {g['own']}; "
              f"REC again -> {p.long(GRID):#x}", grid != 0 and g["fill"] == 0 and g["own"] == 0 and p.long(GRID) == 0)

        p.cmd(f"watch {PAGE_HANDLER:#x}")
        p.hits()
        p.key("func", True); p.key("page", True)
        f = board(p, own)
        p.key("page", False); p.key("func", False, 300)
        n = p.hits()
        p.cmd("watch off")
        p.tap("no", 300)
        check(f"{tag} func: FUNC + PAGE -> the PAGE handler reached {n} time(s), fill {f['fill']}, own {f['own']}",
              n == 0 and f["fill"] == 0 and f["own"] == 0)
    finally:
        p.quit()


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX")
    if not remix:
        sys.exit("verify_onehandfill: a REMIX")
    if "ONEHANDFILL" not in registry.remix(remix).modules:
        print(f"  [ -- ] verify_onehandfill: {remix} carries no ONEHANDFILL")
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_onehandfill: no port binary (make emu-cf)")
        return 0
    if not IMAGE.is_file():
        print("  [FAIL] verify_onehandfill: no out/mainos_bus.bin (make bus)")
        return 1
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    shutil.copy2(IMAGE, OUT / "image.bin")
    sym = symbols()
    fails = []

    def check(what, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail else ''}")
        if not ok:
            fails.append(what)

    panel("MKI", False, sym, check)
    panel("MKII", True, sym, check)
    print(f"verify_onehandfill: {len(fails)} failure(s)" + (": " + "; ".join(fails) if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
