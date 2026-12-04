#!/usr/bin/env python3
"""USB RESET FIX: a bus reset clears every mass-storage Bulk-IN slot (#1307), under the ColdFire port.

Stock's bus reset (0x4001d6b8) and SET_CONFIGURATION (0x4001d936) clear the
ring's dTD tokens for slots 4..14 only. A status reply the host had not read
when it reset the unit keeps slot 15 ACTIVE, and the twelfth send after the
reset spins on it in the USB interrupt for good. The module's two pokes
clear slot 15 too.

Boots out/mainos_bus.bin with the port's USB host and, on one boot:

- for each slot 4..15: sends TEST UNIT READYs until one lands in that slot,
  leaves its status reply (CSW) unread, resets and enumerates again, checks
  that no slot is still ACTIVE, then sends 24 TEST UNIT READYs, each
  answered with its own tag;
- 40 rounds of a seeded random mix: TEST UNIT READY, INQUIRY and REQUEST
  SENSE, the last command's IN phases (its data, its CSW or both) left
  unread, a reset and enumeration, then a lap of 12 commands checked tag by
  tag.

On stock 1.40C the first case that leaves slot 15 ACTIVE hangs: the lap's
twelfth send never gets a CSW, and EP0 stops answering. A hang is a FAIL
here (each transfer runs under the bench's deadline). SKIPs when the port is
not built (`make emu-cf`) or the remix does not carry the module.
"""
import os
import pathlib
import random
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
import usb_host  # noqa: E402  (tools/harness)

from remix import registry  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
IMAGE = ROOT / "out/mainos_bus.bin"
DTD = 0x4EC95000                # slot i's dTD: DTD + 32 * i; its token is the second word (TOKEN)
TOKEN = 4                       # the senders read 0x4ec95000 + 4 * (8 * i + 1) (0x4001ced4..0x4001ceec)
SLOTS = range(4, 16)
ACTIVE = 0x80                   # the token's ACTIVE bit, tested by the senders (tstb / blts)
TUR = bytes([0x00, 0, 0, 0, 0, 0])
INQUIRY = bytes([0x12, 0, 0, 0, 36, 0])
SENSE = bytes([0x03, 0, 0, 0, 18, 0])
COMMANDS = {"TUR": (TUR, 0), "INQUIRY": (INQUIRY, 36), "SENSE": (SENSE, 18)}
ROUNDS = 40
SEED = 1307


class Host:
    def __init__(self, b):
        self.b = b
        self.tag = 0x1000

    def active(self):
        """The slots whose dTD token is ACTIVE."""
        raw = self.b.peek(DTD, 32 * 16)
        return [i for i in SLOTS if raw[32 * i + TOKEN + 3] & ACTIVE]

    def send(self, name):
        cb, n = COMMANDS[name]
        self.tag += 1
        cbw = usb_host.msc_cbw(self.tag, n, n > 0, cb)
        if self.b.ep_out(1, cbw) != 31:
            raise RuntimeError(f"{name}: the CBW was not taken whole")
        return self.tag, n

    def csw(self, tag):
        got = self.b.ep_in(1, 13)
        if got[:4] != b"USBS" or int.from_bytes(got[4:8], "little") != tag:
            raise RuntimeError(f"tag {tag:#x}: CSW {got.hex()}")

    def full(self, name):
        tag, n = self.send(name)
        if n:
            self.b.ep_in(1, n)
        self.csw(tag)

    def settle_active(self, before, timeout=30.0):
        """The slot a just-sent transfer is waiting in (the one ACTIVE that was not)."""
        end = time.time() + timeout
        while time.time() < end:
            new = [i for i in self.active() if i not in before]
            if new:
                return new
            time.sleep(0.02)
        return []

    def reset(self):
        usb_host.enumerate_device(self.b, hs=True)


def main():
    if not EMU.is_file():
        print("  [SKIP] verify_usb_reset: the port is not built (make emu-cf)")
        return 0
    if not IMAGE.is_file():
        print("  [FAIL] verify_usb_reset: no out/mainos_bus.bin (make bus)")
        return 1
    remix = os.environ.get("REMIX") or (sys.argv[1] if len(sys.argv) > 1 else None)
    if remix and "USB RESET FIX" not in registry.remix(remix).modules:
        print("  [SKIP] verify_usb_reset: the remix has no USB RESET FIX")
        return 0
    sock = f"/tmp/ot-usbreset-{os.getpid()}.sock"     # sun_path is 104 bytes on macOS
    log = ROOT / "out/verify_usb_reset.log"
    with open(log, "w") as lf:
        emu = subprocess.Popen([str(EMU), "--image", str(IMAGE), "--usb-host", sock, "--usb-hold-ms", "900000"],
                               cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT)
    fails = []

    def check(what, ok, detail=""):
        print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail else ''}")
        if not ok:
            fails.append(what)

    b = None
    try:
        b = usb_host.Bench(sock, timeout=60.0)
        h = Host(b)
        h.reset()
        h.full("INQUIRY")
        check("after enumeration no Bulk-IN slot is ACTIVE", not h.active(), f"ACTIVE {h.active()}")

        tag, _ = h.send("TUR")
        new = h.settle_active([])
        check(f"an unread CSW leaves exactly one slot ACTIVE at {DTD + TOKEN:#x} + 32 * i", len(new) == 1, f"ACTIVE {new}")
        if len(new) != 1:
            raise RuntimeError("the slot tokens are not where the gate reads them")
        h.csw(tag)

        for slot in SLOTS:
            for _ in range(len(SLOTS) + 1):
                tag, _ = h.send("TUR")
                at = h.settle_active([])
                if at == [slot]:
                    break
                h.csw(tag)
            else:
                raise RuntimeError(f"no TEST UNIT READY landed in slot {slot}")
            h.reset()
            left = h.active()
            answered = 0
            try:
                for _ in range(24):
                    h.full("TUR")
                    answered += 1
            except (TimeoutError, RuntimeError, usb_host.Stall) as e:
                check(f"slot {slot}: 24 TEST UNIT READYs after the reset", False, f"{answered} answered ({e})")
                raise
            check(f"slot {slot}: the reset clears it (ACTIVE after: {left or 'none'}), then 24 of 24 answered",
                  not left and answered == 24)

        rng = random.Random(SEED)
        names = list(COMMANDS)
        laps = 0
        for r in range(ROUNDS):
            for _ in range(rng.randrange(12)):
                h.full(rng.choice(names))
            name = rng.choice(names)
            tag, n = h.send(name)
            if n and rng.random() < 0.5:
                b.ep_in(1, n)                   # the data read, the CSW left
            h.settle_active([])
            h.reset()
            left = h.active()
            if left:
                check(f"random round {r}: the reset clears every slot", False, f"ACTIVE {left}")
                break
            try:
                for _ in range(12):
                    h.full(rng.choice(names))
            except (TimeoutError, RuntimeError, usb_host.Stall) as e:
                check(f"random round {r}: a lap of 12 commands after the reset", False, str(e))
                break
            laps += 1
        check(f"random mix (seed {SEED}): {laps} of {ROUNDS} rounds cleared and answered tag by tag", laps == ROUNDS)
    except Exception as e:  # noqa: BLE001 -- a hang or a stall is the finding
        check(f"the probe completed ({type(e).__name__}: {e})", False)
    finally:
        if b is not None:
            b.sock.close()
        try:
            emu.wait(timeout=30)
        except subprocess.TimeoutExpired:
            emu.kill()
    print(f"verify_usb_reset: {'OK' if not fails else str(len(fails)) + ' FAILED'}  (port log: {log.relative_to(ROOT)})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
