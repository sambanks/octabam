#!/usr/bin/env python3
"""PART SRAM: the per-track recorder call may read the current Part from SRAM because stock keeps the two
copies equal.

0x400068e4 (16 calls a frame from the frame interrupt) loads the current Part from CS1 0x100b14cf; PART SRAM
makes that load read SRAM 0x80000003. That is the same value only if every stock writer of one copy also
writes the other. This gate reads the stock image (out/raw/section_3_MAIN_OS.bin) and finds every absolute
byte store (`move.b Dn,abs.l`, `clr.b abs.l`) to either address and every block copy of the CS1 globals
(0x100b14cc..0x100b14e1) to SRAM 0x80000000, then checks them against the writers the module's argument names:

- three pairs that store one register to SRAM and, in the next instruction, to CS1;
- the reset (0x40025770's caller chain: 0x40025aaa clears CS1, then 0x40025ada copies the block to SRAM);
- boot (0x4001fb3c copies the block to SRAM);
- the power-up validator 0x4000fda8, which clamps a CS1 Part past 3 to 3 and leaves SRAM: the one case
  where the copies differ (a corrupt battery block; stock's own SRAM readers then see the same value).

A writer this list does not name fails the gate: the argument would no longer hold. A store through an
address register is not seen here; the port's boot of the remix is the check on those. With out/mainos_bus.bin
built for a remix that carries PART SRAM, it also checks the poke is in the image and the rest of the routine
is stock.
"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
IMAGE = ROOT / "out/mainos_bus.bin"
BASE = 0x40000400
CS1, SRAM = 0x100B14CF, 0x80000003
BLOCK_CS1, BLOCK_SRAM, BLOCK_LEN = 0x100B14CC, 0x80000000, 0x16
SITE, OLD, NEW = 0x400068F0, bytes.fromhex("71b9100b14cf"), bytes.fromhex("71b980000003")
ROUTINE = (0x400068E4, 0x40006912)          # the call's entry to the first instruction after its Part arithmetic

PAIRS = (0x40062142, 0x400621E2, 0x40087EA6)    # move.b dN,SRAM ; move.b dN,CS1
CS1_ONLY = {0x4000FDFE: "the power-up validator's clamp (0x4000fda8)",
            0x40025AAA: "the reset, before its block copy"}
COPIES = (0x4001FB3C, 0x40025ADA)              # pea 0x16 ; pea 0x100b14cc ; pea 0x80000000 ; jsr (a2)

FAILS = []


def check(what, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}{'  ' + detail if detail else ''}")
    if not ok:
        FAILS.append(what)


def stores(img, addr):
    """Every `move.b Dn,addr.l` (0x13c0 | n) and `clr.b addr.l` (0x4239) -> {site: register or None}."""
    pat, found, i = addr.to_bytes(4, "big"), {}, 0
    while (i := img.find(pat, i)) >= 0:
        if i >= 2 and i % 2 == 0:
            op = int.from_bytes(img[i - 2:i], "big")
            if op & 0xFFF8 == 0x13C0:
                found[BASE + i - 2] = op & 7
            elif op == 0x4239:
                found[BASE + i - 2] = None
        i += 1
    return found


def copies(img):
    """Every `pea BLOCK_LEN.w ; pea BLOCK_CS1.l ; pea BLOCK_SRAM.l`, the memcpy argument list of the two copies."""
    pat = (bytes.fromhex("4878") + BLOCK_LEN.to_bytes(2, "big") + bytes.fromhex("4879") + BLOCK_CS1.to_bytes(4, "big")
           + bytes.fromhex("4879") + BLOCK_SRAM.to_bytes(4, "big"))
    out, i = [], 0
    while (i := img.find(pat, i)) >= 0:
        out.append(BASE + i)
        i += 1
    return out


def main():
    if not STOCK.is_file():
        print("  [FAIL] verify_part_sram: no out/raw/section_3_MAIN_OS.bin (make os && make recon)")
        return 1
    img = STOCK.read_bytes()
    at = lambda a, n: img[a - BASE:a - BASE + n]  # noqa: E731
    check("stock 0x400068f0 is mvz.b 0x100b14cf,%d0", at(SITE, 6) == OLD, at(SITE, 6).hex())

    cs1, sram = stores(img, CS1), stores(img, SRAM)
    for p in PAIRS:
        reg = sram.get(p)
        check(f"{p:#x}: move.b d{reg},SRAM then move.b d{reg},CS1 in the next instruction",
              reg is not None and cs1.get(p + 6) == reg, f"SRAM {sram.get(p)}, CS1 {cs1.get(p + 6)}")
    named = {p + 6 for p in PAIRS} | set(CS1_ONLY)
    check("no other stock store to CS1 0x100b14cf", set(cs1) == named,
          " ".join(f"{a:#x}" for a in sorted(set(cs1) ^ named)))
    check("no other stock store to SRAM 0x80000003", set(sram) == set(PAIRS),
          " ".join(f"{a:#x}" for a in sorted(set(sram) ^ set(PAIRS))))
    for a, why in CS1_ONLY.items():
        check(f"{a:#x} is a CS1-only store: {why}", a in cs1)
    found = copies(img)
    check("the CS1 globals are copied to SRAM at boot and at the reset, nowhere else", found == list(COPIES),
          " ".join(f"{a:#x}" for a in found))
    reset_copy = COPIES[1]
    check("the reset's block copy follows its CS1 clear", 0x40025AAA < reset_copy < 0x40025AAA + 0x40)

    remix = os.environ.get("REMIX") or (sys.argv[1] if len(sys.argv) > 1 else None)
    if remix and "PART SRAM" in registry.remix(remix).modules and IMAGE.is_file():
        built = IMAGE.read_bytes()
        b = lambda a, n: built[a - BASE:a - BASE + n]  # noqa: E731
        check("the image reads the Part from SRAM at 0x400068f0", b(SITE, 6) == NEW, b(SITE, 6).hex())
        lo, hi = ROUTINE
        rest = [(lo, SITE), (SITE + 6, hi)]
        check("the rest of 0x400068e4's entry is stock", all(b(x, y - x) == at(x, y - x) for x, y in rest))
    print(f"verify_part_sram: {'OK' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
