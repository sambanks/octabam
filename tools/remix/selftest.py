#!/usr/bin/env python3
"""Prove the ledger catches what it claims to catch, and every shipped remix
is clean.

Each case builds two modules that collide in one specific way and asserts
the ledger names both; a clean pair must stay clean.

    python3 tools/remix/selftest.py
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
ROOT = pathlib.Path(__file__).resolve().parents[2]

from remix import ledger, registry, schema, state  # noqa: E402
from remix.schema import (BusRole, CavePatch, Claims, Detour, DramRegion, DspHook,  # noqa: E402
                          DspRange, DspSection, Formatter, Keep, Kind, Linked, MenuEntry,
                          Module, Override, Param, Poke, Evidence, Level, Remix, SymbolRef, TableGrow, YBase)


_PRIORITY = iter(range(100, 1000))      # distinct unless a case sets one


def _effect(name, fx2_id, priority=None, reserved=(), buffers=False,
            ybase=YBase.NEVER, ptable=(), asm="does/not/exist.asm"):
    return Module(
        name=name, key=name.upper(), kind=Kind.DSP_EFFECT,
        doc="fixture",
        menu=MenuEntry(fx2_id=fx2_id, donor_desc=0x400d58b8,
                       abbr=b"FIX", fullname=b"Fixture"),
        params=tuple([Param(b"A", 0, active=True)] + [Param()] * 11),
        # No asm path on disk, so the ledger's scan finds nothing and only
        # the reserved words below are claimed -- which is what lets these
        # fixtures test the claim path in isolation.
        dsp=DspSection(asm=asm,
                       priority=next(_PRIORITY) if priority is None else priority,
                       ybase=ybase,
                       ptable=ptable),
        claims=Claims(reserved_private_y=reserved,
                      owns_fx2_buffers=buffers),
    )


# A source that addresses the stock curve bank X:0x4840 by literal -- the
# one claim the ledger derives from the TEXT of a source, so it needs a file
# on disk (an absolute path: ledger joins it to ROOT, which pathlib leaves
# absolute).
import tempfile  # noqa: E402
_HARD_ASM = pathlib.Path(tempfile.mkdtemp(prefix="octabam_selftest_")) / "hard.asm"
_HARD_ASM.write_text("        move    x:>$4a40,x0             ; curve 4's base\n"
                     "        rts\n")


def _hooked(name, site=0x88, payloads=frozenset({"A"}), sram=(), priority=None):
    """A DSP section with no chooser row, reached by a jsr planted in stock
    P code (USB's audio-in RX inject)."""
    return Module(
        name=name, key=name.upper(), kind=Kind.HYBRID, doc="fixture",
        dsp=DspSection(asm="does/not/exist.asm",
                       priority=next(_PRIORITY) if priority is None else priority,
                       payloads=payloads,
                       hooks=(DspHook(site, (0x627000, 0x000204), "inject"),)),
        claims=Claims(sram=sram) if sram else None,
    )


def _stock(name, fx2_id, buffer):
    """A stock FX2 effect as the registry carries it (tools/remix/stock.py)."""
    return Module(
        name=name, key=name.upper(), kind=Kind.STOCK, doc="fixture",
        menu=MenuEntry(fx2_id=fx2_id, donor_desc=0x400d4772,
                       abbr=b"STK", fullname=b"Stock"),
        claims=Claims(stock_instance_buffer=buffer) if buffer else None,
    )


def _cave(name, cave_addr, length=16, hook_addr=None):
    return Module(
        name=name, key=name.upper(), kind=Kind.CF_PATCH, doc="fixture",
        cf_patches=(CavePatch(label=f"{name} cave", cave_addr=cave_addr,
                              pinned=b"\x4e\x71" * (length // 2),
                              hook_addr=hook_addr,
                              hook_stock=b"\x00" * 10 if hook_addr else b""),),
    )


def _region(name, symbol):
    return Module(
        name=name, key=name.upper(), kind=Kind.CF_PATCH, doc="fixture",
        linked=(Linked(name, "does/not/exist.s", dram=True),),
        dram_regions=(DramRegion(symbol, 0x1000),),
    )


def _detour(name, site):
    return Module(
        name=name, key=name.upper(), kind=Kind.CF_PATCH, doc="fixture",
        linked=(Linked(name, "does/not/exist.s", dram=True),),
        detours=(Detour(site, b"\x4e\x71" * 4, name, "entry"),),
    )


def _cf(name, **kw):
    """A ColdFire module declaring fixed-address writes and claims."""
    return Module(name=name, key=name.upper(), kind=Kind.CF_PATCH, doc="fixture", **kw)


def _poke(addr, n=2):
    return Poke(addr, b"\x00" * n, b"\x4e\x71"[:n] * (n // 2 or 1))


def _ranged(name, *ranges, payloads=frozenset({"A"}), role=BusRole.NONE, buffers=False):
    """A hooked DSP section declaring data ranges."""
    return Module(
        name=name, key=name.upper(), kind=Kind.HYBRID, doc="fixture",
        dsp=DspSection(asm="does/not/exist.asm", priority=20, payloads=payloads, bus_role=role,
                       hooks=(DspHook(0x88 + len(name), (0x627000, 0x000204), "inject"),)),
        claims=Claims(dsp_ranges=tuple(ranges), owns_fx2_buffers=buffers))


CASES = [
    ("two DSP sections on one priority and one payload",
     [_effect("alpha", 0x07, priority=15), _effect("beta", 0x1e, priority=15)],
     "DSP priority"),
    ("two modules claiming one FX2 id",
     [_effect("alpha", 0x07), _effect("beta", 0x07)], "fx2 id"),
    ("two caves overlapping in memory",
     [_cave("alpha", 0x400d7000, 64), _cave("beta", 0x400d7020, 64)],
     "ColdFire cave"),
    ("two modules hooking the same instruction",
     [_cave("alpha", 0x400d7000, hook_addr=0x40004d40),
      _cave("beta", 0x400d7100, hook_addr=0x40004d40)], "hook site"),
    ("two DSP sections hooking one stock P word on one payload",
     [_hooked("alpha"), _hooked("beta")], "DSP hook site"),
    ("two per-payload DSP hooks sharing one word on payload B",
     [_hooked("alpha", site={"A": 0x88, "B": 0x29c}, payloads=frozenset({"A", "B"})),
      _hooked("beta", site={"A": 0x4a7, "B": 0x29d}, payloads=frozenset({"A", "B"}))],
     "DSP hook site"),
    ("two modules claiming one on-chip SRAM window",
     [_hooked("alpha", sram=((0x80007c00, 1024, "dTDs"),)),
      _hooked("beta", site=0x90, sram=((0x80007e00, 512, "reply"),))], "on-chip SRAM"),
    ("two effects claiming one core-private Y word",
     [_effect("alpha", 0x07, reserved=(0x0905,)),
      _effect("beta", 0x1e, reserved=(0x0905,))], "core-private Y"),
    # The shape this one guards is a module that works perfectly in every
    # test done alone: BusVerb's tank is hardcoded into Y:0x4000-0xBFFF,
    # which is per CORE, and a second such module on the core overwrites it.
    ("two effects owning the FX2 instance buffer region",
     [_effect("alpha", 0x07, buffers=True),
      _effect("beta", 0x1e, buffers=True)], "FX2 instance buffers"),
    # A BUFFERED stock effect takes a per-track base from the host's
    # allocator, and those bases are the addresses the servers hardcode:
    # CHORUS on T6 beside BusVerb on T5 writes into the tank. Refused
    # beside a module that owns the region ...
    ("a buffered stock effect beside a module owning FX2 buffers",
     [_stock("chorus", 0x12, True), _effect("beta", 0x07, buffers=True)],
     "stock instance buffer"),
    # ... and beside one whose lines live in the shared window (BusDelay:
    # ybase ALWAYS), which is core 1's tracks 3-4 slots.
    ("a buffered stock effect beside a shared-window module",
     [_stock("comb", 0x13, True), _effect("beta", 0x07, ybase=YBase.ALWAYS)],
     "stock instance buffer"),
    # The build parks a module's P table in the stock curve bank X:0x4840
    #; a module that addresses that record itself would find
    # the table written under its reference.
    ("a table module beside a module addressing the stock curve bank",
     [_effect("alpha", 0x07, ptable=(1, 2, 3)),
      _effect("beta", 0x1e, asm=str(_HARD_ASM))], "X:0x4840 curve bank"),
    # ---- fixed-address spans, plain against plain ----------------------
    ("two plain pokes overlapping by one byte",
     [_cf("alpha", pokes=(_poke(0x4001f322, 4),)), _cf("beta", pokes=(_poke(0x4001f324, 2),))],
     "poke site"),
    ("a linked cave's reserve over another's cave",
     [_cf("alpha", cf_patches=(CavePatch("alpha cave", 0x400d7000, b"", reserve=96),)),
      _cave("beta", 0x400d7040, 64)], "ColdFire cave"),
    ("a plain poke inside a pinned cave",
     [_cave("alpha", 0x400d7000, 64), _cf("beta", pokes=(_poke(0x400d7010),))], "ColdFire cave"),
    ("a plain poke inside a cave hook's span",
     [_cave("alpha", 0x400d7000, hook_addr=0x40004d40), _cf("beta", pokes=(_poke(0x40004d46),))],
     "hook site"),
    ("two symbol refs on one pointer (synth and Analog BD's FLEX renderer)",
     [_cf("alpha", symbol_refs=(SymbolRef(0x400d6438, 0x40004008, "u", "a"),)),
      _cf("beta", symbol_refs=(SymbolRef(0x400d6438, 0x40004008, "u", "b"),))], "poke site"),
    ("a table ref on a plain poke",
     [_cf("alpha", tables=(TableGrow("t", 0x40100000, 4, (("u", "s"),), ((0x40065bd8, 0x40100000),)),)),
      _cf("beta", pokes=(_poke(0x40065bda),))], "poke site"),
    ("a detour's pad_to span over another's site",
     [_cf("alpha", detours=(Detour(0x40079816, b"\x00" * 8, "u", "a", pad_to=8),)),
      _cf("beta", detours=(Detour(0x4007981c, b"\x00" * 6, "u", "b"),))], "hook site"),
    ("an override naming a site the overridden module does not claim",
     [_cf("alpha", pokes=(_poke(0x40100000),)),
      _cf("beta", pokes=(_poke(0x40100010),), overrides=(Override(0x40100020, "ALPHA"),))],
     "override"),
    # ---- kept bytes ------------------------------------------------------
    ("a poke on bytes another module keeps",
     [_cf("alpha", keeps=(Keep(0x4001f322, bytes.fromhex("48780064"), "pea 0x64"),)),
      _cf("beta", pokes=(Poke(0x4001f322, bytes.fromhex("48780064"), bytes.fromhex("48780070")),))],
     "kept bytes"),
    ("a detour over kept bytes",
     [_cf("alpha", keeps=(Keep(0x4001f324, bytes.fromhex("0064"), "pea operand"),)),
      _cf("beta", detours=(Detour(0x4001f322, b"\x00" * 6, "u", "b"),))], "kept bytes"),
    ("two keepers expecting different stock",
     [_cf("alpha", keeps=(Keep(0x4001f322, bytes.fromhex("48780064")),)),
      _cf("beta", keeps=(Keep(0x4001f322, bytes.fromhex("48780070")),))], "kept bytes"),
    ("a cave over the stock DELAY's table read (issue #771)",
     [registry.by_key("DELAY"), _cave("alpha", 0x400d24d0)], "kept bytes"),
    ("a cave over entry 764 of the stock DELAY's table (issue #1007)",
     [registry.by_key("DELAY"), _cave("alpha", 0x400d28d0)], "kept bytes"),
    ("a cave over entry 1006 of the stock DELAY's table (issue #1007)",
     [registry.by_key("DELAY"), _cave("alpha", 0x400d2c98)], "kept bytes"),
    # ---- grown tables ----------------------------------------------------
    ("two modules growing one stock array",
     [_cf("alpha", tables=(TableGrow("t", 0x40100000, 4, (("u", "a"),), ((0x40065bd8, 0x40100000),)),)),
      _cf("beta", tables=(TableGrow("t", 0x40100008, 2, (("u", "b"),), ((0x40065d3e, 0x40100008),)),))],
     "grown table"),
    # ---- declared conflicts ----------------------------------------------
    ("two designs of one behaviour",
     [_cf("alpha", pokes=(_poke(0x40100000),), conflicts=(("BETA", "both retime a cued pattern"),)),
      _cf("beta", pokes=(_poke(0x40100010),))], "declared conflict"),
    # ---- DSP data ranges -------------------------------------------------
    ("two modules on one shared-window range from different payloads",
     [_ranged("alpha", DspRange("y", 0x3a000, 0x100, "buf")),
      _ranged("beta", DspRange("y", 0x3a080, 0x100, "buf"), payloads=frozenset({"B"}))], "DSP data"),
    ("two modules on one private X range on one payload",
     [_ranged("alpha", DspRange("x", 0x6000, 0x10, "table")),
      _ranged("beta", DspRange("x", 0x6008, 0x10, "table"))], "DSP data"),
    ("a declared range in another module's FX2 buffer region",
     [_ranged("alpha", DspRange("y", 0x8000, 0x10, "state")),
      _ranged("beta", buffers=True)], "DSP data"),
    ("a non-bus module's range in the bus scratch",
     [_ranged("alpha", DspRange("y", 0x36100, 0x10, "state")),
      _ranged("beta", role=BusRole.CLIENT)], "DSP data"),
    ("a range over stock's core 1 -> core 0 mailbox",
     [_ranged("alpha", DspRange("y", 0x7e00, 0x200, "line", half_relative=True))], "DSP data"),
    ("a range on another module's core-private Y word",
     [_ranged("alpha", DspRange("y", 0x0900, 0x10, "state")),
      _effect("beta", 0x1e, reserved=(0x0905,))], "DSP data"),
    ("two modules claiming one DRAM region symbol",
     [_region("alpha", "ring"), _region("beta", "ring")], "DRAM region"),
    # A hook site is a fixed address whether or not its cave floats. Every
    # hook-based cave upstream floats, and until the ledger registered
    # their sites, none of them was checked against anything.
    ("two floating caves hooking the same instruction",
     [_cave("alpha", None, hook_addr=0x40004d40),
      _cave("beta", None, hook_addr=0x40004d40)], "hook site"),
    ("a floating cave's hook and a detour at one site",
     [_cave("alpha", None, hook_addr=0x40004b12),
      _detour("beta", 0x40004b12)], "hook site"),
]

CLEAN = [_effect("alpha", 0x07, reserved=(0x0905,)),
         _effect("beta", 0x1e, reserved=(0x0906,), buffers=True),
         _cave("gamma", 0x400d7000, 64, hook_addr=0x40004d40),
         _cave("delta", 0x400d7040, 64, hook_addr=0x40004d50),
         # Stock effects with NO buffer sit beside anything, and two
         # buffered stock effects sit beside each other (the allocator
         # keeps them apart -- that is what it is for).
         _stock("filter", 0x04, False),
         _stock("compressor", 0x18, False)]
# One priority on disjoint payloads: the two are never sorted together.
CLEAN_PRIORITY_PAIR = [_hooked("alpha", payloads=frozenset({"A"}), priority=15),
                       _hooked("beta", payloads=frozenset({"B"}), priority=15)]
CLEAN_STOCK_PAIR = [_stock("chorus", 0x12, True), _stock("comb", 0x13, True),
                    _effect("alpha", 0x07)]
# One site, two payloads: no clash, each core has its own P.
CLEAN_HOOK_PAIR = [_hooked("alpha", payloads=frozenset({"A"})),
                   _hooked("beta", payloads=frozenset({"B"})),
                   # per-payload sites: one address, a different payload each
                   _hooked("gamma", site={"A": 0x4a7, "B": 0x29c}, payloads=frozenset({"A", "B"})),
                   _hooked("delta", site={"A": 0x29c, "B": 0x4a7}, payloads=frozenset({"A", "B"}))]
# Adjacent pokes, matching keepers, one half-relative range on each half, a
# private X range on two payloads, and a conflict naming a module that is absent.
CLEAN_CLAIMS = [_cf("alpha", pokes=(_poke(0x4001f322, 4),),
                    keeps=(Keep(0x40100000, bytes.fromhex("48780064")),),
                    conflicts=(("ABSENT", "fixture"),)),
                _cf("beta", pokes=(_poke(0x4001f326, 2),),
                    keeps=(Keep(0x40100002, bytes.fromhex("0064")),)),
                _ranged("gamma", DspRange("y", 0x0800, 0x100, "buf", half_relative=True),
                        DspRange("x", 0x6000, 0x10, "table")),
                _ranged("delta", DspRange("y", 0x0800, 0x100, "buf", half_relative=True),
                        DspRange("x", 0x6000, 0x10, "table"), payloads=frozenset({"B"}))]

# A bridge standing in for another module's symbol ref, poke and table ref
# (schema.Override): each pair below collides without the overrides.
CLEAN_OVERRIDES = [
    _cf("alpha", symbol_refs=(SymbolRef(0x400d6438, 0x40004008, "u", "a"),),
        pokes=(_poke(0x40100000, 4),),
        tables=(TableGrow("t", 0x40100100, 4, (("u", "s"),), ((0x40065bd8, 0x40100100),)),)),
    _cf("beta", symbol_refs=(SymbolRef(0x400d6438, 0x40004008, "u", "b"),),
        pokes=(_poke(0x40100000, 4),),
        tables=(TableGrow("t2", 0x40100100, 4, (("u", "s"),), ((0x40065bd8, 0x40100100),)),),
        overrides=(Override(0x400d6438, "ALPHA"), Override(0x40100000, "ALPHA"),
                   Override(0x40065bd8, "ALPHA")))]


def _submodule_preflight() -> int:
    """Refuse early, with the fix, if a module's upstream submodule is not checked out.

    `make check` runs EVERY remix, so a clone without submodules fails on
    somebody else's module even when the remix under test has nothing to do
    with it -- and it failed as a bare FileNotFoundError traceback (Octakit's
    firmware.json, until 6 Oct 2026) or as an assembler "can't open" from
    a module's sources. Measured on a fresh
    clone: `make bus REMIX=recfix` succeeds, `make check REMIX=recfix` dies.
    That is a wall in front of the first thing an outside contributor is
    asked to run, so it gets a message instead of a traceback.
    """
    missing = sorted(d.parent.name for d in ROOT.glob("modules/*/upstream")
                     if d.is_dir() and not any(d.iterdir()))
    if not missing:
        return 0
    print(f"  [FAIL] upstream submodule(s) not checked out: {', '.join(missing)}")
    print("         `make check` builds EVERY remix, so these are needed even "
          "when yours does not use them.")
    print("         Fix:  git submodule update --init --recursive")
    print("         (Building just your own remix does not need them: "
          "`make bus REMIX=<name>` works without.)")
    return 1


HARNESS = {
    "dsp_asm": ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_asm",
    "dsp_host": ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_host",
}


def _harness_preflight() -> int:
    """Refuse early, with the fix, if the DSP assembler or emulator is not built.

    `make setup` builds both, but its step 4 used to (a) swallow a failed
    cmake build behind an echo and (b) decide "already built" from the
    DISASSEMBLER alone, so a machine whose first setup got that far and no
    further passed every later `make setup` and then died in verify_two_core
    as a FileNotFoundError traceback on dsp_host -- the second wall Bryan T
    hit on a fresh clone. And a missing dsp_host is not only a
    crash later: the FLANGER passthrough probe below silently SKIPS without
    it, which is a gate reporting nothing rather than green.
    """
    missing = sorted(k for k, p in HARNESS.items() if not p.exists())
    if not missing:
        return 0
    print(f"  [FAIL] DSP harness not built: {', '.join(missing)} "
          f"(expected under vendor/dsp56300/build/source/dsp_host/)")
    print("         `make check` renders every effect under the emulator, so "
          "these are needed even when your remix touches no DSP code.")
    print("         Fix:  make setup      (needs cmake: brew install cmake)")
    print("         If it says 'already built', delete "
          "vendor/dsp56300/build and run it again.")
    return 1


def main():
    bad = _submodule_preflight() or _harness_preflight()
    if bad:
        return bad                      # nothing below can run without them
    for label, mods, expect in CASES:
        found = ledger.check(mods)
        hit = [p for p in found if p.startswith(expect)]
        names = hit and all(m.name in hit[0] for m in mods[:2])
        if hit and names:
            print(f"  [PASS] {label}")
            print(f"         -> {hit[0]}")
        else:
            bad += 1
            print(f"  [FAIL] {label}: expected a {expect!r} collision naming "
                  f"both modules, got {found}")
    for label, mods in (("modules that do not collide", CLEAN),
                        ("two buffered stock effects + a zero-buffer insert",
                         CLEAN_STOCK_PAIR),
                        ("two DSP sections on one priority on different payloads",
                         CLEAN_PRIORITY_PAIR),
                        ("two DSP sections hooking one site on different payloads",
                         CLEAN_HOOK_PAIR),
                        ("adjacent pokes, agreeing keepers, ranges on different payloads",
                         CLEAN_CLAIMS),
                        ("a bridge's symbol ref, poke and table ref overriding another's",
                         CLEAN_OVERRIDES)):
        found = ledger.check(mods)
        if found:
            bad += 1
            print(f"  [FAIL] {label} were reported: {found}")
        else:
            print(f"  [PASS] {label} are left alone")

    try:
        _effect("hijack", 0x0c)
        bad += 1
        print("  [FAIL] a module on a stock FX2 id (0x0c, EQUALIZER) was accepted")
    except ValueError:
        print("  [PASS] a module on a stock FX2 id is refused")

    # FX2 ids are settled per remix: modules preferring one id do not
    # refuse each other, one of them moves, and a full id space refuses.
    from remix.schema import FREE_FX2_IDS

    def _ids(*effects, space=32, fx1=()):
        mods = {m.key: m for m in effects}
        r = SimpleNamespace(name="fixture", modules=list(mods), id_space=space, fx1=fx1)
        out = registry.assign_ids(r, mods)
        return {k: m.menu.fx2_id for k, m in out.items()}

    got = _ids(_effect("beta", 0x07), _effect("alpha", 0x07))
    if got != {"ALPHA": 0x07, "BETA": FREE_FX2_IDS[0]}:
        bad += 1
        print(f"  [FAIL] two modules preferring 0x07 resolved to {got}")
    else:
        print("  [PASS] two modules preferring one FX2 id: the first by key keeps it, the other moves")
    got = _ids(_effect("alpha", 0x07), _effect("beta", 0x09))
    if got != {"ALPHA": 0x07, "BETA": 0x09}:
        bad += 1
        print(f"  [FAIL] modules preferring distinct ids resolved to {got}")
    else:
        print("  [PASS] modules preferring distinct FX2 ids keep them")
    got = _ids(*[_effect(f"m{i:02d}", 0x07) for i in range(len(FREE_FX2_IDS) + 1)], space=64)
    if len(set(got.values())) != len(got) or max(got.values()) < 0x20:
        bad += 1
        print(f"  [FAIL] a 64-id remix did not spread its modules past 0x1f: {got}")
    else:
        print("  [PASS] a 64-id remix gives modules ids above 0x1f")
    got = _ids(_effect("a", 0x07), _effect("b", 0x07), _effect("c", 0x07), space=64, fx1=("B", "C"))
    if got != {"A": 0x07, "B": 0x06, "C": 0x09}:
        bad += 1
        print(f"  [FAIL] fx1 modules in a 64-id remix resolved to {got}")
    else:
        print("  [PASS] fx1 modules in a 64-id remix keep ids below 0x20")
    for label, kw in (("a pin above 0x1f in a 32-id remix", dict(id_space=32, ids={"ALPHA": 0x25})),
                      ("a pin on a stock id", dict(id_space=64, ids={"ALPHA": 0x0c})),
                      ("a pin on a module outside the remix", dict(id_space=64, ids={"NOPE": 0x25})),
                      ("a pin above 0x1f for a module in fx1", dict(id_space=64, ids={"ALPHA": 0x25}, fx1=("ALPHA",))),
                      ("two modules pinned to one id", dict(id_space=64, ids={"ALPHA": 0x25, "BETA": 0x25}))):
        try:
            Remix(family="effects", evidence=(Evidence(Level.EMULATOR, note="fixture"),), name="pins", doc="fixture",
                  modules=("ALPHA", "BETA"), fallback="NONE", **kw)
            bad += 1
            print(f"  [FAIL] {label} was accepted")
        except ValueError:
            print(f"  [PASS] {label} is refused")
    pinned = SimpleNamespace(name="fixture", modules=["ALPHA", "BETA"], id_space=64, fx1=(), ids={"BETA": 0x25})
    got = registry.assign_ids(pinned, {m.key: m for m in (_effect("alpha", 0x07), _effect("beta", 0x07))})
    if (got["ALPHA"].menu.fx2_id, got["BETA"].menu.fx2_id) != (0x07, 0x25):
        bad += 1
        print("  [FAIL] a pinned id was not honoured")
    else:
        print("  [PASS] a pinned id is honoured and the other module keeps its preference")
    try:
        _ids(*[_effect(f"m{i:02d}", 0x07) for i in range(len(FREE_FX2_IDS) + 1)])
        bad += 1
        print("  [FAIL] more effects than free FX2 ids were accepted")
    except SystemExit:
        print("  [PASS] more effects than free FX2 ids is refused")

    for label, make in (
            ("a module keeping bytes it pokes",
             lambda: _cf("k", pokes=(_poke(0x40100000, 4),), keeps=(Keep(0x40100002, b"\x00\x00"),))),
            ("a key in both requires and conflicts",
             lambda: _cf("k", requires=("X",), conflicts=(("X", "fixture"),))),
            ("a conflict with itself", lambda: _cf("k", conflicts=(("K", "fixture"),))),
            ("TableGrow.insert_at past the stock count",
             lambda: TableGrow("t", 0x40100000, 4, (), (), insert_at=5)),
            ("a DspRange straddling the shared window", lambda: DspRange("y", 0x2ff00, 0x200, "x")),
            ("a half-relative DspRange past its half",
             lambda: DspRange("y", 0x7f00, 0x200, "x", half_relative=True)),
            ("a per-payload DspHook site naming a payload the section is not on",
             lambda: _hooked("h", site={"A": 0x4a7, "B": 0x29c})),
            ("MenuEntry.stock_dsp without replaces",
             lambda: MenuEntry(fx2_id=0x1f, donor_desc=0x400d58b8, abbr=b"F",
                               fullname=b"F", stock_dsp=True)),
            ("a stock_dsp module with no DspHook",
             lambda: Module(name="sd", key="SD", kind=Kind.DSP_EFFECT, doc="fixture",
                            menu=MenuEntry(fx2_id=0x18, donor_desc=0x400d5a4a,   # COMPRESSOR
                                           abbr=b"SD", fullname=b"SD",
                                           replaces="COMPRESSOR", stock_dsp=True),
                            params=tuple([Param(b"A", 0, active=True)] + [Param()] * 11),
                            dsp=schema.DspSection(asm="does/not/exist.asm", priority=0))),
            ("a Param with a formatter and raw descriptor words",
             lambda: Param(b"MON", 0, count=2, active=True, formatter=Formatter.STEPPED,
                           labels=("OFF", "ON"), widget_word=0x40046f10)),
            ("a raw descriptor word that is neither a u32 nor a (unit, symbol)",
             lambda: Param(b"KEY", 0, active=True, formatter_word=("unit",))),
            ("DspSection.subst on a payload the section is not placed on",
             lambda: schema.DspSection(asm="x.asm", priority=0, payloads=frozenset({"A"}),
                                subst={"A": {"@S@": "$1"}, "B": {"@S@": "$2"}})),
            ("DspSection.subst with different keys per payload",
             lambda: schema.DspSection(asm="x.asm", priority=0,
                                subst={"A": {"@S@": "$1"}, "B": {"@T@": "$2"}})),
            ("DspSection.subst key overlapping the build's $30000 rewrite",
             lambda: schema.DspSection(asm="x.asm", priority=0,
                                subst={"A": {"$3000": "$1"}, "B": {"$3000": "$2"}})),
            ("DspSection.subst value carrying a build marker",
             lambda: schema.DspSection(asm="x.asm", priority=0,
                                subst={"A": {"@S@": "; ROTLATCH"}, "B": {"@S@": "$2"}})),
            ("DspSection.subst on a source without the key",
             lambda: schema.DspSection(asm="x.asm", priority=0,
                                subst={"A": {"@S@": "$1"}, "B": {"@S@": "$2"}}
                                ).source_for("A", "        nop\n"))):
        try:
            make()
            bad += 1
            print(f"  [FAIL] {label} was accepted")
        except ValueError:
            print(f"  [PASS] {label} is refused")
    got = registry.validate_keys({"ALPHA": _cf("alpha", conflicts=(("NOPE", "fixture"),))})
    if got:
        print(f"  [PASS] an unknown conflicts key is refused -> {got[0]}")
    else:
        bad += 1
        print("  [FAIL] an unknown conflicts key was accepted")
    grown = TableGrow("t", 0, 3, (), (), insert_at=1).entries([1, 2, 3], [9, 8])
    if grown == [1, 9, 8, 2, 3] and TableGrow("t", 0, 3, (), ()).entries([1, 2, 3], [9]) == [1, 2, 3, 9]:
        print("  [PASS] TableGrow inserts a block at insert_at and appends by default")
    else:
        bad += 1
        print(f"  [FAIL] TableGrow.entries gave {grown}")
    # The real pair the plain-span pass newly refuses: both rewrite the FLEX
    # renderer pointer 0x400d6438, and synth's machine-window detour spans
    # Analog BD's at 0x4007981c.
    pair = ledger.check([registry.by_key("SYNTH MACHINE"), registry.by_key("ANALOG BD")])
    if any(p.startswith(("poke site", "hook site")) for p in pair):
        print(f"  [PASS] SYNTH MACHINE + ANALOG BD are refused -> {pair[0]}")
    else:
        bad += 1
        print(f"  [FAIL] SYNTH MACHINE + ANALOG BD: {pair}")
    # LOAD METER's declared range (X:0x37F10..0x37F2F) against the measured
    # extent of each buffered stock effect (stock.SLOT_EXTENT): none reaches it,
    # SEND (no declared range) still clashes with every one of them.
    _lm = registry.by_key("LOAD METER")
    from remix import stock as _stk_ext
    _buf = list(_stk_ext.SLOT_EXTENT)
    _lm_hits = [k for k in _buf if any("stock instance buffer" in x
                                       for x in ledger.check([_lm, registry.by_key(k)]))]
    _send_hits = [k for k in _buf if not any("stock instance buffer" in x
                                             for x in ledger.check([registry.by_key("SEND"), registry.by_key(k)]))]
    if not _lm_hits and not _send_hits:
        print("  [PASS] LOAD METER clashes with no buffered stock effect (measured extents); SEND still clashes with all seven")
    else:
        bad += 1
        print(f"  [FAIL] stock instance buffer: LOAD METER clashes with {_lm_hits}; SEND does not with {_send_hits}")

    # SIDECHAIN_COMPRESSOR's cross-core window (half-relative: the tail of T7's and
    # T3's FX2 slot, +$3DFE..) against each buffered effect's extent: refused exactly
    # where the extent reaches +$3DFE (stock.SLOT_EXTENT, else a module's
    # buffer_words). Every stock effect stops short (DARK REV at +$3DA2), and so does
    # every module that keeps the rule under SLOT_EXTENT.
    _sc = registry.by_key("SIDECHAIN_COMPRESSOR")
    _cands = _buf + sorted(k for k, m in registry.modules().items()
                           if k not in _buf and getattr(m, "claims", None) is not None
                           and m.claims.stock_instance_buffer and not m.claims.fx1_only)

    def _reaches(k):
        ext = _stk_ext.SLOT_EXTENT.get(k)
        if ext is None:
            ext = (registry.by_key(k).claims.buffer_words or 16384) - 1
        return ext >= 0x3DFE

    _sc_want = sorted(k for k in _cands if _reaches(k))
    _sc_hits = sorted(k for k in _cands
                      if any("stock instance buffer" in x
                             for x in ledger.check([_sc, registry.by_key(k)])))
    if _sc_hits == _sc_want and not set(_sc_hits) & set(_buf):
        print("  [PASS] SIDECHAIN_COMPRESSOR's window clashes with exactly the buffered effects that "
              f"reach +$3DFE ({', '.join(_sc_want) or 'none'}), with no stock effect")
    else:
        bad += 1
        print(f"  [FAIL] stock instance buffer: SIDECHAIN_COMPRESSOR's window clashes with {_sc_hits}, "
              f"expected {_sc_want}")

    try:
        Param(b"SIXSIX")
        bad += 1
        print("  [FAIL] a six-character parameter name was accepted without a terminator")
    except ValueError:
        print("  [PASS] a six-character parameter name is refused")

    # ---- DspHook.stock per payload: a loop or branch target inside the -----
    # displaced instruction differs per payload (a hook on the boot memory
    # clear, `do b,LA` at A P:0x46 / B P:0x47)
    _hk = DspHook({"A": 0x46, "B": 0x47},
                  {"A": (0x06cf00, 0x000049), "B": (0x06cf00, 0x00004a)}, "t")
    _one = DspHook(0x88, (0x627000, 0x000204), "t")
    try:
        DspHook(0x46, {"A": (0x06cf00, 0x000049), "B": (0x06cf00, 0x00004a)}, "t")
        _refused = False
    except ValueError:
        _refused = True
    _sub = DspHook({"A": 0x2EC}, (0x60f000, 0x000205), "t")
    if (_hk.stock_on("A") == (0x06cf00, 0x000049) and _hk.stock_on("B") == (0x06cf00, 0x00004a)
            and _one.stock_on("A") == _one.stock_on("B") == (0x627000, 0x000204) and _refused
            and _sub.on("A") and not _sub.on("B") and _one.on("A") and _one.on("B")):
        print("  [PASS] DspHook.stock per payload (and refused without a per-payload site); "
              "a site naming one payload hooks only that one")
    else:
        bad += 1
        print(f"  [FAIL] DspHook.stock per payload: {_hk.stock_on('A')}, {_hk.stock_on('B')}, "
              f"{_one.stock_on('A')}, refused {_refused}")

    # ---- Param.active = None: the donor's enable nibble ------------------
    # Only on a MenuEntry(stock_dsp=True) clone; elsewhere None is not drawn.
    _donor = (0x13311111, 0x00001111)      # slots 0-11 drawn, links on 4-6
    _sd_params = tuple([Param(b"A", 0, active=True), Param(active=False)]
                       + [Param()] * 10)
    _sd = Module(name="sd", key="SD", kind=Kind.DSP_EFFECT, doc="fixture",
                 menu=MenuEntry(fx2_id=0x18, donor_desc=0x400d5a4a,   # COMPRESSOR
                                abbr=b"SD", fullname=b"SD",
                                replaces="COMPRESSOR", stock_dsp=True),
                 params=_sd_params,
                 dsp=schema.DspSection(asm="does/not/exist.asm", priority=0,
                                hooks=(DspHook(0x88, (0x627000, 0x000204), "t"),)))
    _got = schema.enable_words(_sd.active_params, _sd.linked_params,
                               _sd.inherited_enable, _donor)
    if _sd.inherited_enable == tuple(range(2, 12)) and _got == (0x13311101, 0x00001111):
        print("  [PASS] a stock_dsp clone's Param() keeps the donor's enable nibble")
    else:
        bad += 1
        print(f"  [FAIL] stock_dsp Param(): inherited {_sd.inherited_enable}, "
              f"words {tuple(hex(w) for w in _got)}")
    _fx = Module(name="fx", key="FX", kind=Kind.DSP_EFFECT, doc="fixture",
                 menu=MenuEntry(fx2_id=0x1f, donor_desc=0x400d58b8,
                                abbr=b"FX", fullname=b"FX"),
                 params=_sd_params, dsp=schema.DspSection(asm="does/not/exist.asm", priority=0))
    _got = schema.enable_words(_fx.active_params, _fx.linked_params,
                               _fx.inherited_enable, _donor)
    if _fx.inherited_enable == () and _got == (0x00000001, 0):
        print("  [PASS] Param() on a clone without stock_dsp is not drawn")
    else:
        bad += 1
        print(f"  [FAIL] non-stock_dsp Param(): inherited {_fx.inherited_enable}, "
              f"words {tuple(hex(w) for w in _got)}")
    # ---- labels on a raw-word slot are display-only ----------------------
    _raw = Param(b"MON", 0, count=2, active=True, labels=("OFF", "ON"),
                 widget_word=0x40046f10)
    _plain = Param(b"MON", 0, count=2, active=True, labels=("OFF", "ON"),
                   formatter=Formatter.STEPPED)
    if not _raw.prints_labels and _plain.prints_labels:
        print("  [PASS] a raw-word slot with labels gets no label formatter")
    else:
        bad += 1
        print(f"  [FAIL] prints_labels: raw-word slot {_raw.prints_labels}, "
              f"plain select {_plain.prints_labels}")

    # ---- firmware-measured display-formatter stack-buffer bounds ---------
    import label_fmt as _lfmt
    for _lbl_case, _mk in (
        ("a 9-character Formatter.STEPPED label (9 B stack buf = 8 chars + NUL)",
         lambda: Param(b"MODE", 0, count=2, active=True, formatter=Formatter.STEPPED,
                       labels=("RING", "999999999"))),
        ("a 16-character Formatter.WIDE_STEPPED label (16 B stack buf = 15 chars + NUL)",
         lambda: Param(b"MODE", 0, count=6, active=True, formatter=Formatter.WIDE_STEPPED,
                       labels=("A", "B", "C", "D", "E", "0123456789ABCDEF"))),
        ("an 8-character label on a PLAYBACK select widget (8 B stack buf = 7 chars + NUL)",
         lambda: Param(b"TSTR", 0, count=2, active=True, widget_word=0x40046f10,
                       labels=("OFF", "12345678"))),
        ("a 16-character label in label_fmt.emit",
         lambda: _lfmt.emit(("OK", "0123456789ABCDEF"))),
    ):
        try:
            _mk()
            bad += 1
            print(f"  [FAIL] {_lbl_case} was accepted")
        except ValueError:
            print(f"  [PASS] {_lbl_case} is refused")
    _ok_step8 = Param(b"MODE", 0, count=2, active=True, formatter=Formatter.STEPPED,
                      labels=("RING", "SHIFT UP"))
    _ok_wide15 = Param(b"MODE", 0, count=6, active=True, formatter=Formatter.WIDE_STEPPED,
                       labels=("A", "B", "C", "D", "E", "0123456789ABCDE"))
    _ok_pb7 = Param(b"TSTR", 0, count=2, active=True, widget_word=0x40046f10,
                    labels=("OFF", "1234567"))
    if _ok_step8.prints_labels and _ok_wide15.prints_labels and not _ok_pb7.prints_labels:
        print("  [PASS] exact-limit labels (8-char STEPPED, 15-char WIDE_STEPPED, 7-char PLAYBACK select) are accepted")
    else:
        bad += 1
        print("  [FAIL] exact-limit label params had unexpected prints_labels state")

    # ---- the rig's derivations (tools/remix/rig.py) ---------------------
    # The track model is DERIVED, so hold the derivation to the measured
    # facts: payload A serves TRACKS 5-8, B serves 1-4, an
    # insert runs anywhere, SYSTEM modules never sit on a track.
    from remix import rig
    for mod in registry.modules().values():
        cat = rig.category(mod)
        tr = rig.track_range(mod)
        if cat == rig.SERVER:
            want = (rig.PAYLOAD_TRACKS["A"]
                    if mod.dsp.payloads == frozenset({"A"})
                    else rig.PAYLOAD_TRACKS["B"])
            ok = len(mod.dsp.payloads) == 1 and tr == want
        elif cat in (rig.INSERT, rig.STOCK):
            ok = tr == rig.TRACKS
        else:
            ok = len(tr) == 0
        if ok:
            print(f"  [PASS] {mod.name}: {cat}, tracks "
                  f"{f'{tr.start}-{tr.stop - 1}' if len(tr) else 'none'}")
        else:
            bad += 1
            print(f"  [FAIL] {mod.name}: category {cat} derived tracks {tr}")
    # ---- the module index's fields --------------------------------------
    # modules/README.md is rendered from these (make docs); a module without
    # them has no row. `evidence` is optional: only the form gates read it.
    for mod in registry.modules().values():
        if mod.is_stock:
            continue
        missing = [f for f in ("category", "author", "author_url")
                   if not getattr(mod, f)]
        if missing:
            bad += 1
            print(f"  [FAIL] {mod.name}: manifest declares no {', '.join(missing)}")
    print("  [PASS] every module declares category, author, author_url")
    # ---- every module has a remix ----------------------------------------
    # Every check starts from a remix (make check, make accept, the module
    # gates, make reach): a module no selection carries is never built or
    # checked. A module arrives with its remix (remixes/<name>/remix.py or
    # remixes/test/<name>/remix.py, README.md beside it), or in an existing one.
    # A contributor's remix under remixes/community/ does not count: make reach
    # leaves those out, so a module carried only there would go unchecked.
    carried = {k for n in registry.remix_names() if not registry.is_community(n)
               for k in registry.remix(n).modules}
    orphans = sorted(m.key for m in registry.modules().values()
                     if not m.is_stock and m.key not in carried)
    for key in orphans:
        bad += 1
        print(f"  [FAIL] {key}: no remix carries it -- add it to one, or add remixes/test/<name>/")
    if not orphans:
        print("  [PASS] every module is carried by at least one remix")

    # A server that never declared its payload must refuse, not guess: the
    # field's default is {"A","B"} and a guess would put the effect on all
    # eight tracks of the picker.
    from remix.schema import BusRole, DspSection, Harness
    vague = Module(
        name="vague", key="VAGUE", kind=Kind.DSP_EFFECT, doc="fixture",
        menu=MenuEntry(fx2_id=0x1f, donor_desc=0x400d58b8,
                       abbr=b"VAG", fullname=b"Vague"),
        dsp=DspSection(asm="does/not/exist.asm", priority=0,
                       bus_role=BusRole.SERVER),
        harness=Harness(layout_char=None, is_server=True))
    try:
        rig.track_range(vague)
        bad += 1
        print("  [FAIL] a server with undeclared payload was given tracks")
    except ValueError:
        print("  [PASS] a server with undeclared payload is refused")

    # ---- one knob-name universe -----------------------------------------
    # The audition path drives render_reverb: manifest slot -> PARAMS[slot]
    # -> `-p NAME=`. render_reverb builds PARAMS from the manifest; this
    # holds the name at every slot equal to the manifest's, so a hand-copied
    # table cannot return (harness-knob-drift rule).
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
    import render_reverb
    cv = registry.by_key("REVERB SERVER")
    for name, slot in sorted(cv.knob_map().items(), key=lambda kv: kv[1]):
        rr_name = render_reverb.PARAMS[slot][0]
        ok = rr_name == name and render_reverb.NAMES[name] == slot
        if not ok:
            bad += 1
            print(f"  [FAIL] busverb {name}@{slot} has no aligned "
                  f"render_reverb param")
    else:
        print("  [PASS] busverb's manifest slots align with render_reverb")

    # ---- every drawn knob answers "what is this?" -----------------------
    # The remixer shows Param.doc as the help line under the knob cursor,
    # and a select's labels beside its value. A knob with neither is a knob
    # the operator has to reverse-engineer by ear, so hold the line: every
    # named, drawn param of every menu-bearing module carries a doc.
    # (Length is capped so the help row stays one line; the schema already
    # pins labels to the declared count.)
    for mod in registry.modules().values():
        if mod.menu is None:
            continue
        undocumented = [p.name.decode() for p in mod.params
                        if p.name and p.active and not p.doc]
        toolong = [p.name.decode() for p in mod.params
                   if p.name and p.doc and len(p.doc) > 90]
        if undocumented or toolong:
            bad += 1
            print(f"  [FAIL] {mod.name}: undocumented knobs {undocumented}, "
                  f"over-long docs {toolong}")
        else:
            print(f"  [PASS] {mod.name}: every drawn knob has a doc")

    # ---- stock rows carry their descriptor's knobs -----------------------
    # Read from the pristine image, so the rig shows a stock effect's real
    # controls and send_probe can drive them by name. Only checkable when
    # the image is on disk (make setup); a fresh clone gets params=().
    from remix import stock
    if stock.STOCK_IMAGE.exists():
        for mod in stock.MODULES:
            names = sorted(mod.knob_map())
            if not names or len(mod.params) != 12:
                bad += 1
                print(f"  [FAIL] {mod.name}: no knobs read from its descriptor")
            elif len(set(names)) != len(names):
                bad += 1
                print(f"  [FAIL] {mod.name}: duplicate knob names {names}")
            else:
                print(f"  [PASS] {mod.name}: {len(names)} stock knobs read "
                      f"({' '.join(names)})")
    else:
        print("  [SKIP] stock knobs: out/raw/section_3_MAIN_OS.bin not on disk")
    # ---- stock selects carry the firmware's own labels ---------------------
    # tools/build/stock_labels.py asked each select's display formatter what it
    # prints; the JSON it wrote must cover every select at the right length,
    # and -- when the emulator is on hand -- still match the firmware.
    if stock.STOCK_IMAGE.exists():
        missing = [f"{m.key}.{p.name.decode()}" for m in stock.MODULES
                   for p in m.params
                   if p.name and p.active and p.count is not None and not p.labels]
        if missing:
            bad += 1
            print(f"  [FAIL] stock selects without firmware labels: {missing} "
                  f"-- run: make stock-labels")
        else:
            n = sum(1 for m in stock.MODULES for p in m.params if p.labels)
            print(f"  [PASS] all {n} stock selects carry the firmware's labels")
        _venv = ROOT / ".venv/bin/python3"
        if _venv.exists():
            r = subprocess.run([str(_venv), "tools/build/stock_labels.py", "--check"],
                               cwd=ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                print("  [PASS] stock_labels.json matches what the emulated "
                      "firmware prints")
            else:
                bad += 1
                print("  [FAIL] stock_labels.json is stale: "
                      + (r.stdout + r.stderr).strip().splitlines()[-1])
        else:
            print("  [SKIP] label check against the firmware: no .venv "
                  "(make emu-setup)")

    # Every module in the registry needs a distinct layout letter or the
    # send_probe alphabet silently drops one.
    chars = [m.harness.layout_char for m in registry.modules().values()
             if m.harness is not None and m.harness.layout_char]
    if len(set(chars)) != len(chars):
        bad += 1
        print(f"  [FAIL] duplicate layout letters: {sorted(chars)}")
    else:
        print(f"  [PASS] {len(chars)} distinct layout letters")

    # ---- the stock-render harness puts the audio block where hardware does --
    # The dispatcher's `move #$0,r0`: the audio block is at X:0 and stock
    # effects use the X right after it as scratch (the flanger writes
    # X:0x20-0xff every block). dsp_host's default of X:0x80 sat inside that
    # scratch and turned FLANGER into a Nyquist-rate alternation while EQ,
    # DJ EQ, PHASER, SPATIALIZER and COMB were quietly 5-17 dB dirtier than
    # they should be. Hold the line with the sharpest of them:
    # FLANGER at MIX=0 is a BIT-EXACT dry passthrough at the right address.
    _host = ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_host"
    _dump = ROOT / "out/dsp/_stock_A.mem"
    if _host.exists() and stock.STOCK_IMAGE.exists():
        if not _dump.exists():
            import dsp_modmap
            _dump.parent.mkdir(parents=True, exist_ok=True)
            dsp_modmap.dumpmem(stock.STOCK_IMAGE.read_bytes(), ["A", str(_dump)])
        r = subprocess.run([sys.executable, "tools/harness/send_probe.py", "--mem",
                            str(_dump), "--direct", "--pick", "flanger",
                            "--dur", "0.45", "--tail", "0.05", "--set=MIX=0"],
                           cwd=ROOT, capture_output=True, text=True)
        import re as _re
        m = _re.search(r"THD \(2f\.\.9f\) = *(-?[\d.]+) dB", r.stdout)
        pk = _re.search(r"peak +([\d.]+) FS", r.stdout)
        thd = float(m.group(1)) if m else None
        peak = float(pk.group(1)) if pk else None
        # The tone metric floors around -54 dB in send_probe's window (a
        # unity pass of the 0.5 FS tone reads -53.8); the broken state read
        # peak 1.000 / THD -2 dB. Either number alone discriminates.
        if (r.returncode == 0 and thd is not None and peak is not None
                and thd < -50 and abs(peak - 0.5) < 0.005):
            print(f"  [PASS] stock FLANGER at MIX=0 is a dry pass (peak "
                  f"{peak:.3f} FS, THD {thd:.0f} dB) -- the audio block is at X:0")
        else:
            bad += 1
            print(f"  [FAIL] stock FLANGER at MIX=0 is not dry (peak {peak}, "
                  f"THD {thd}) -- is dsp_host's audio block back inside "
                  f"stock scratch?")
    else:
        print("  [SKIP] stock render harness: dsp_host or the stock image is missing")

    # THE BUDGET'S TOTALS ARE NOT THE BUDGET'S TO DECIDE. The remixer
    # states "N free of TOTAL" for the ColdFire cave, and the build reports
    # only what is LEFT of it -- so the total is written down in state.py and
    # would go stale silently the day the cave's bounds move. Pin it to
    # build_bus's own constants by reading them out of the source: a total
    # that is quietly wrong is exactly the kind of confident stale number
    # this project keeps getting burned by.
    _bb = (ROOT / "tools/build/build_bus.py").read_text()
    _bounds = {}
    for _name in ("NEW_LIST", "ZERO_RUN_END"):
        _m = re.search(rf"^{_name} = (0x[0-9a-f]+)", _bb, re.M)
        if _m:
            _bounds[_name] = int(_m.group(1), 16)
    if len(_bounds) != 2:
        bad += 1
        print("  [FAIL] could not read NEW_LIST/ZERO_RUN_END out of "
              "build_bus.py -- the cave total cannot be pinned")
    elif _bounds["ZERO_RUN_END"] - _bounds["NEW_LIST"] == state.CAVE_BYTES:
        print(f"  [PASS] the cave total ({state.CAVE_BYTES:,} B) matches "
              f"build_bus's own bounds")
    else:
        bad += 1
        print(f"  [FAIL] state.CAVE_BYTES is {state.CAVE_BYTES:,} B but "
              f"build_bus's cave is "
              f"{_bounds['ZERO_RUN_END'] - _bounds['NEW_LIST']:,} B")

    # THE NONE FALLBACK IS ONLY SAFE WITHOUT A BUS, and that is a refusal,
    # not a convention -- an unassigned track then runs nothing at all, so
    # nobody flips the rotation or clears the accumulators. dsp_host is
    # single-core and can never reproduce the defect, so this check is the
    # only thing standing between the two. See schema.NO_FALLBACK.
    _probe = ROOT / "remixes/_selftest_nofb.py"
    try:
        _probe.write_text(
            "from remix.schema import Remix\n\n"
            "REMIX = Remix(name='_selftest_nofb', doc='scratch',\n"
            "              modules=('SPECTRUM', 'SEND'), fallback='NONE')\n")
        registry.remix("_selftest_nofb")
        bad += 1
        print("  [FAIL] fallback='NONE' was accepted beside SEND -- an "
              "unassigned track would leave the bus unhousekept")
    except SystemExit as e:
        if "no bus participant" in str(e):
            print("  [PASS] fallback='NONE' is refused beside a bus participant")
        else:
            bad += 1
            print(f"  [FAIL] fallback='NONE' beside SEND was refused for the "
                  f"wrong reason: {e}")
    finally:
        _probe.unlink(missing_ok=True)
        for junk in (ROOT / "remixes/__pycache__").glob("_selftest_nofb*"):
            junk.unlink(missing_ok=True)
    # A stock effect is refused as the fallback, bus or no bus.
    _probe = ROOT / "remixes/_selftest_stockfb.py"
    try:
        _probe.write_text(
            "from remix.schema import Remix\n\n"
            "REMIX = Remix(name='_selftest_stockfb', doc='scratch',\n"
            "              modules=('FILTER', 'SPECTRUM'), fallback='FILTER')\n")
        registry.remix("_selftest_stockfb")
        bad += 1
        print("  [FAIL] fallback='FILTER' (a stock effect) was accepted")
    except SystemExit as e:
        if "is a stock effect" in str(e):
            print("  [PASS] a stock effect is refused as the fallback")
        else:
            bad += 1
            print(f"  [FAIL] fallback='FILTER' was refused for the wrong reason: {e}")
    finally:
        _probe.unlink(missing_ok=True)
        for junk in (ROOT / "remixes/__pycache__").glob("_selftest_stockfb*"):
            junk.unlink(missing_ok=True)

    # And the same rule read off the SHIPPED remixes, which is where it would
    # actually go wrong: nothing may pair NO_FALLBACK with a bus module.
    for _n in registry.remix_names():
        _r = registry.remix(_n)
        _bus = [k for k in _r.modules
                if schema.on_the_bus(registry.modules()[k])]
        if _r.fallback == schema.NO_FALLBACK and _bus:
            bad += 1
            print(f"  [FAIL] remix {_n!r} falls back to NONE but carries "
                  f"{', '.join(_bus)}")
    print(f"  [PASS] every remix's fallback matches whether it has a bus")

    # ---- the name REMIX SWITCH shows is also the .RMX file's: one per remix
    # The 15-character cut loses the end of a long remix name, so remixes that
    # share their first 12 characters would overwrite each other's file on the
    # card (#888). Remix.image_name gives such a remix a short name of its own.
    from remix import brain as _brain
    for _build in ("79", "A0"):
        _by = {}
        for _n in registry.remix_names():
            _by.setdefault(_brain.image_name(_n, _build), []).append(_n)
        _dup = {k: v for k, v in _by.items() if len(v) > 1}
        for _k, _v in _dup.items():
            bad += 1
            print(f"  [FAIL] remixes {', '.join(_v)} are all named {_k!r} at BUILD {_build}: "
                  f"set image_name= on all but one (tools/remix/schema.py Remix)")
        if not _dup:
            print(f"  [PASS] every remix has its own REMIX SWITCH name at BUILD {_build} ({len(_by)})")

    # ---- dynamic donor regions (Remix.harvest) ---------------------------
    # The property the whole idea rests on: the thirteen DSP effects are
    # CONTIGUOUS in both payloads and their record sizes match what stock.py
    # says they cost. Derived from the module map every run, so a firmware
    # whose layout differs fails here rather than being written over.
    for _pay in ("A", "B"):
        try:
            _sp = stock.p_spans(_pay)
        except Exception as e:                       # noqa: BLE001
            bad += 1
            print(f"  [FAIL] payload {_pay}: no effect run found -- {e}")
            continue
        _run = sorted(_sp.values())
        _lo, _hi = _run[0][0], _run[-1][0] + _run[-1][1]
        _gap = [a for (a, n), (a2, _n) in zip(_run, _run[1:]) if a + n != a2]
        if _gap:
            bad += 1
            print(f"  [FAIL] payload {_pay}: effect code is not contiguous")
        _wrong = [k for k, (_a, n) in _sp.items()
                  if k in stock.WORDS and stock.WORDS[k] != n
                  and k != "PHASER"]
        if _wrong:
            bad += 1
            print(f"  [FAIL] payload {_pay}: {_wrong} disagree with "
                  f"stock.WORDS")
        # ⚠️ AND EVERY SPAN KEY MUST BE A REAL STOCK KEY. `COMB` against the
        # registry's `COMB FILTER` made `h` answer "it runs on the ColdFire"
        # for an effect with 277 words of DSP code -- a silent miss, because
        # a missing key looks exactly like an effect with no code.
        _reg = {m.key for m in stock.MODULES}
        _orphan = sorted(set(_sp) - _reg)
        if _orphan:
            bad += 1
            print(f"  [FAIL] payload {_pay}: span keys not in the registry: "
                  f"{_orphan}")
        elif not _wrong:
            print(f"  [PASS] payload {_pay}: {len(_sp)} effects contiguous, "
                  f"P:0x{_lo:05x}..0x{_hi:05x} = {_hi - _lo:,} words")
    # Routines a kept effect calls inside a harvested span (stock.pinned):
    # the scan must find the measured four on each payload, and nothing for
    # the default harvest. An empty scan (no disassembler, a decode change)
    # would otherwise read as "nothing to keep".
    _pin_want = {
        "A": {("SPRING REV",): ((0x1586, 35),), ("DARK REV",): ((0x1a47, 93),),
              ("FILTER",): ((0x09ad, 12), (0x09c6, 15)), stock.CONSUMED: ()},
        "B": {("SPRING REV",): ((0x1346, 35),), ("DARK REV",): ((0x1807, 93),),
              ("FILTER",): ((0x076d, 12), (0x0786, 15)), stock.CONSUMED: ()},
    }
    for _pay, _cases in _pin_want.items():
        for _h, _exp in _cases.items():
            _got = tuple((a, n) for a, n, _k, _c in stock.pinned(_pay, _h))
            if _got != _exp:
                bad += 1
                print(f"  [FAIL] payload {_pay}: pinned({_h}) = {_got}, "
                      f"expected {_exp}")
    print("  [PASS] the routines kept effects call inside a harvest are "
          "found on both payloads")
    # ⚠️ AND THE DERIVED HARVEST MUST REPRODUCE WHAT THE BUILD HAS ALWAYS
    # DONE. "On neither chooser" gives every shipped remix exactly the three
    # reverbs -- FX1 lists ten of the thirteen and the reverbs are FX2-only
    # -- which is the whole reason removing the explicit field was safe.
    # mods lists all fourteen and places nothing, so it gives up nothing.
    _sp = stock.p_spans("A")
    _fx1_all = {k for k in _sp
                if registry.modules()[k].menu.fx2_id in stock.fx1_ids()}
    # The three that differ, and why -- a remix reaching this list by
    # accident is the thing being guarded against.
    # Remixes that list all fourteen stock effects place no DSP words and
    # give up nothing; the rig replaces FILTER, LO-FI and CHORUS with the
    # stations and lists nothing else, so all thirteen go as one run.
    _rig = ("FILTER", "SPATIALIZER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS",
                 "PLATE REV", "SPRING REV", "DARK REV", "COMPRESSOR", "LO-FI",
                 "DJ EQ", "COMB FILTER")
    _want = {"chords": (), "chords-alone": (), "midi-follow": (), "midi-scales": (), "scales": (), "scales-quantizer": (), "mods": (), "ata-write-guard": (), "frame-guard": (), "remote": (), "usb-out-tracks-main-cue": ("PLATE REV",), "usb-out-tracks": (), "usb-out-master": (),
             "usb-out-tracks-post": (),
             "remix-switch": (), "remix-switch-trace": (),   # REMIX SWITCH's park in dead vectors, no region words
             "rs64": (),   # remix-switch with BBD placed in the shared window: no region words
             "apply-scene": (),   # APPLY SCENE on the 14 stock effects: ColdFire only, no DSP words
             "usb-io-stock14": (),   # USB's RX inject at payload A's tail (DspSection.tail), no region words
             "usb-out-main-cue": (), "usb-out-main": (), "usb-midi": (), "usb-midi-tracks": (), "stems": (),     # stock effects + ColdFire modules, no DSP words
             "stems-brain": (),   # STEM REC under PROJECT + BRAIN/REMIX SWITCH; no DSP words
             "octa303": (), "rec-threshold": (), "buffer-saver": (), "plocks-p2": (), "scenes-midisc": (), "kits": (),
             "persistent-buffers": (),   # STORE + PERSISTENT BUFFERS on the stock effects, no DSP words
             "morph": (),   # STORE + MORPH on the stock effects, no DSP words
             # HOOKS's fixtures (modules/hooks): ColdFire bridges, no DSP words of their own
             "hooks": (), "hooks-boot": (), "hooks-chrom-303": (),
             "hooks-chrom-bp": ("PLATE REV", "SPRING REV"),   # BLACKPYRAMIDS's voice in their words, as blackpyramids-303
             "hooks-core": ("PHASER", "DARK REV"),   # LOAD METER's DSP half in PHASER's (as stock-meter-a), CF METER's readout in DARK's (as cfmeter)
             "hooks-free-loop": (),   # FREE LOOP + REC_TRIG_MUTE + REC THRESHOLD: ColdFire, no DSP words
             "hooks-reload": (),   # FREE LOOP + RELOAD_FROM_PROJECT: ColdFire, no DSP words
             "hooks-clyps": (),   # CLYPS + MORPH (track_key): ColdFire, no DSP words
             "machines": ("SPRING REV",),   # DRUMMER + ANALOG BD on MACHINES: ANALOG BD's voices in SPRING's words
             "hooks-machines-all": (),   # OCTA303 + CX OSC + WAVE CF: ColdFire, no DSP words
             "hooks-machines-cx": (),   # OCTA303 + CX OSC: ColdFire, no DSP words
             "wavecf": (), "wavecf-octa303": (), "wavecf-machines": (),   # WAVE CF (+ OCTA303, or DRUMMER on MACHINES): ColdFire, no DSP words
             "analog-bassdrum": ("SPRING REV",),
              "blackpyramids-303": ("PLATE REV", "SPRING REV"),   # its DSP section in one run of their words (SPRING alone: 820 + 208)
             # bp-section-fx: BP beside MODULATION, DISTORX, DELAY and VERBERATION; FX1 lists FILTER, EQUALIZER,
             # MODULATION and DISTORX, so the others give up their words; the VERBs take the reverbs' ids
             "bp-section-fx": ("SPATIALIZER", "PHASER", "FLANGER", "CHORUS", "PLATE REV", "SPRING REV",
                               "DARK REV", "COMPRESSOR", "LO-FI", "DJ EQ", "COMB FILTER"),
             "bp-varispeed": ("PLATE REV", "SPRING REV"),   # blackpyramids-303 + VARISPEED (ColdFire only) + STORE
             "bp-machines": ("PLATE REV", "SPRING REV"),   # BLACKPYRAMIDS_303 beside OCTA303 and WAVE CF (ColdFire voices)
             "clyps-bp": ("PLATE REV", "SPRING REV"),   # CLYPS beside BLACKPYRAMIDS_303: the voice in their words
             "clyps-machines": (),   # CLYPS + OCTA303 + WAVE CF + CX OSC: ColdFire, no DSP words
             "clyps-sawww": ("LO-FI", "DJ EQ"),   # CLYPS + SAWWW: SAWWW's words in LO-FI's run, its tables in the curve bank
             "machines-coexistence": ("LO-FI", "DJ EQ"),   # four MACHINES clients (SAWWW in LO-FI / DJ EQ) + GRANULAR + USB MIDI TRACKS
             "sidechain-compressor": ("SPRING REV",), "kyoti-mute-sidechain": ("SPRING REV",),   # its DSP section in SPRING's words
             # Zac Kyoti's ColdFire modules on the stock effects, no DSP words
             **{_k: () for _k in ("direct-jump-kyoti", "batch-bugfixes", "reload-from-project", "clyps",
                                  "quantize-live-rec-toggle", "erase-empty-trigless-locks",
                                  "mute-modes", "kyoti-mute-jump", "kyoti-fixes", "rec-trig-mute",
                                  "seq", "varispeed", "copy-project",
                                  "pattern-mute-modes",  # PATTERN MUTE beside MUTE_MODES, stock effects
                                  "scope", "scope-alone",  # SCOPE and SCOPE without TUNER: ColdFire, no DSP words
                                  "cxosc", "cxosc-core",
                                  "screen", "screen-usb")},  # CX OSC (+ CORE handoff); ColdFire, no DSP words
             "v06-rig": ("PLATE REV",),   # the stock effects but PLATE REV
             "cfm-cal": ("PHASER",),   # CF CALIB beside LOAD METER: PHASER's words hold the meter
             "cfm-calf": ("PHASER",),   # the same with CF CALIB FLEX
             "cfm-swf": ("PHASER",),
             "trackpatterns": (),   # pgstath's ColdFire module on the stock effects, no DSP words
             "trackpatterns-core": (),   # TRACK PATTERNS on the core modules and the 14 stock effects, which gives up nothing
             "free-loop": (),   # FREE LOOP: ColdFire, no DSP words, on the 14 stock effects
             "drummer": (), "drummer-probe": (),   # DRUMMER (+ STORE) and its probe: ColdFire, no DSP words
             "lazy-chop": (),   # LAZY CHOP (+ BUFFER SAVER): ColdFire, no DSP words, on the 14 stock effects
             "chop-tempo": (),   # LAZY CHOP TEMPO (+ LAZY CHOP): ColdFire, no DSP words, on the 14 stock effects
             "lock-edit": (), "zoom-keep": (), "src3-key": (),   # LOCK EDIT, ZOOM KEEP, SRC3 KEY: ColdFire, no DSP words, on the 14 stock effects
             "track-trig-mode": (), "page-loop": (), "trig-mute": (),   # TRACK TRIG MODE, PAGE LOOP and TRIG MUTE (Hteah): ColdFire, no DSP words, on the 14 stock effects
             # octabam-lazy-chop: octabam-verbs + LAZY CHOP, so the three stock reverbs (CONSUMED), as octabam-verbs
             "rec-cs1-skip": (),   # REC CS1 SKIP: ColdFire, no DSP words, on the 14 stock effects
             "rec-crosstrack-fix": (),   # REC CROSS-TRACK FIX: ColdFire, one 6-byte poke, on the 14 stock effects
             "part-sram": (), "delay-rest": (), "pickup-xfade": (),   # PART SRAM, DELAY REST, PICKUP XFADE: ColdFire, no DSP words, on the 14 stock effects
             "arr-row-cap": (),   # ARR ROW CAP: ColdFire, no DSP words, on the 14 stock effects
             "browse-path-guard": (),   # BROWSE PATH GUARD: ColdFire, no DSP words, on the 14 stock effects
             "usb-reset-fix": (),   # USB RESET FIX: ColdFire, two pokes, on the 14 stock effects
             "slow-lfo": (),   # SLOW LFO: ColdFire, no DSP words, on the 14 stock effects
             "lfo-waves": (),   # LFO WAVES: ColdFire, no DSP words, on the 14 stock effects
             "lfo-phase-smooth": (),   # LFO PHASE SMOOTH: ColdFire, no DSP words, on the 14 stock effects
             "machine-arp": (),   # MACHINE ARP, CX OSC, OCTA303, WAVE CF: ColdFire, no DSP words, on the 14 stock effects
             "bar-led": (),   # BAR LED: ColdFire, no DSP words, on the 14 stock effects
             "xfcurve": (), "xfcurve-scurve": (),   # XF CURVE: ColdFire, no DSP words, on the 14 stock effects
             "microtuning": (),   # MICROTUNING: ColdFire, no DSP words, on the 14 stock effects
             "locks-neighbor-link": (),   # ColdFire only, with all stock effects
             "granular": (), "granular-octabam": (),   # GRANULAR keeps every stock effect; no region harvest
             # the twelve io remixes: the IN module's RX inject is placed in SPATIALIZER's words
             **{f"usb-io-{o}-{i}": ("SPATIALIZER",) for o in ("tracks", "tracks-main-cue", "main-cue", "main") for i in ("ab", "cd", "abcd")},
             "usb-midi-tracks-hw": ("SPATIALIZER",), "usb-midi-tracks-hw-off": ("SPATIALIZER",),   # unit-test images: SPATIALIZER's DSP words go to LOAD METER
             "octatrick": ("SPATIALIZER",),   # USB's ABCD input inject, as in the io remixes
             "pext-probe": ("EQUALIZER", "PLATE REV", "SPRING REV"),   # the probe takes EQUALIZER's id and the two reverbs' words
             "form-probe": ("EQUALIZER", "PLATE REV", "SPRING REV"),   # the same
             "window-mod": ("CHORUS", "PLATE REV", "SPRING REV", "DARK REV"), "window-ctl": ("CHORUS", "PLATE REV", "SPRING REV", "DARK REV"),   # MODULATION takes CHORUS's id; the reverbs' words hold LOAD METER and CORE
             "octabam": (),   # all 14 stock effects stay; ours, SC and LOAD METER run from the window
             "atomizer": ("PLATE REV", "SPRING REV", "DARK REV"),   # AtoMizer resident in the three reverbs' words
             "dlspike": (),   # all 14 stock effects stay; MODULATION is loaded on demand
             "dl-probe": ("EQUALIZER",), "dl-probe-any": ("EQUALIZER",),   # DLPROBE takes EQUALIZER's id
             "ext-probe": ("EQUALIZER",),   # EXTPROBE takes EQUALIZER's id
             "stock-meter-a": ("PHASER",), "stock-meter-b": ("SPATIALIZER",),   # LOAD METER's DSP half in the given-up effect's words
             "octa303-seam": ("PHASER", "COMPRESSOR", "LO-FI", "DJ EQ"),   # dEVILish takes PHASER's id; the seam's code in COMPRESSOR's and LO-FI's words, its tables in DJ EQ's curve bank
             "octa303-sawww": ("PHASER", "PLATE REV", "COMPRESSOR", "LO-FI", "DJ EQ"),   # OCTA303 SEAM + SAWWW chained at the source seam; PLATE REV gives up its words to SAWWW
             "sos-capture": ("SPATIALIZER",),   # usb-io-tracks-ab + the recorder fixes
             "cfmeter": ("DARK REV",), "cfmeter-port": ("DARK REV",), "cfmeter-post": ("DARK REV",), "cfmeter-tracks": ("DARK REV",),   # the readout insert's words
             "waveload": ("DARK REV",), "waveload-port": ("DARK REV",),   # CF METER's readout insert, as cfmeter
             "transient": ("PLATE REV",),   # TRANSIENT runs in its words; the other 13 stay
             "void": ("PLATE REV", "SPRING REV"),  # VOID table+code need both regions (594+1063 words)
             # void-reson: VOID's two reverbs plus the donor scatter RESONATOR needs (priority 17)
             "void-reson": ("SPATIALIZER", "PHASER", "FLANGER", "CHORUS",
                            "PLATE REV", "SPRING REV", "DJ EQ"),
             "lofi2": ("PLATE REV", "SPRING REV"),   # LOFI2's 1,372 words with its table; PLATE alone is 594
             "bbd": ("PLATE REV", "SPRING REV"),   # BBD's 1,112 words from PLATE's start, clear of the SPRING words DARK calls
             "distorx": ("SPATIALIZER", "CHORUS", "PLATE REV", "SPRING REV"),   # DISTORX on SPATIALIZER's id; its 1,586 words in one run; DARK REV stays
             "fet76": ("SPATIALIZER", "CHORUS", "PLATE REV", "SPRING REV"),   # FET76 on its own id; its code and table in one run of their words
             "shatter": ("PLATE REV",),   # SHATTER runs in its words; the other 13 stay
             "stuttr": ("PLATE REV",),   # STUTTR runs in its words; the other 13 stay
             "vca160": ("PLATE REV",),   # VCA160 on its own id runs in its words; the other 13 stay
             "vca160-meter": ("SPATIALIZER", "PLATE REV"),   # stock-meter-b + VCA160 in PLATE REV's words
             "mushrm": ("LO-FI", "DJ EQ"),   # MU-SHRM on its own id in their words, its table in DJ EQ's curve bank
             "devilish": ("PHASER",),   # dEVILish is on PHASER's id; its pass-through runs in PHASER's words
             "ids64": ("PLATE REV", "SPRING REV"),   # the bbd remix with id_space=64 and BBD pinned to 0x25
             "testgen": ("PLATE REV",),     # TESTGEN runs in its words; the other 13 stay
             "resonator": ("PLATE REV",),   # RESONATOR runs in its words; the other 13 stay
             "vibrato": ("PLATE REV",),
             "rolloff": ("PLATE REV",),   # ROLLOFF's 589 words run in PLATE REV's 594; its table in PLATE's X data
             "tremolo": ("PLATE REV",),   # TREMOLO's 531 words run in PLATE REV's 594; its table in the curve bank
             "vibrato-fx2": ("PLATE REV",),   # the same, with SLOTS = FX1+FX2   # VIBRATO's 593 words run in PLATE REV's 594; its table in PLATE's X data
             "tuned-comb": ("PLATE REV", "SPRING REV"),   # TUNED COMB's 1,166 words and its table in one run of their words; DARK REV stays
             "tuned-comb-fx2": ("PLATE REV", "SPRING REV"),   # the same, with SLOTS = FX1+FX2
             "vocoder": ("PLATE REV", "DJ EQ"),   # VOCODER runs in PLATE's words; DJ EQ out so the tables sit in X
             "vocoder-usb": ("PLATE REV", "DJ EQ"),   # the vocoder remix + USB MIDI and USB AUDIO (ColdFire, no DSP words)
             "events-empty": ("SPRING REV", "DARK REV"),
             "events-clients": ("SPATIALIZER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS",
                                "SPRING REV", "DARK REV", "LO-FI", "DJ EQ", "COMB FILTER"),
             "midi-follow-events": ("SPATIALIZER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS",
                                     "SPRING REV", "DARK REV", "LO-FI", "DJ EQ", "COMB FILTER"),
             "euclid": ("SPATIALIZER", "FLANGER", "CHORUS", "COMB FILTER"),
             # community acidtrack: DELAY stays, VERBERATION and its rows take the three reverbs; the other
             # give up their words to the seam, dEVILish, DISTORX, VCA160, FET76, MODULATION and KEYBUS
             "acidtrack": ("FILTER", "SPATIALIZER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS",
                           "PLATE REV", "SPRING REV", "DARK REV", "COMPRESSOR", "LO-FI", "DJ EQ", "COMB FILTER"),
             "sawww": ("LO-FI", "DJ EQ"),   # SAWWW's 336 words in LO-FI's run; its tables in the curve bank (DJ EQ out)
             "sawww-octa303": ("LO-FI", "DJ EQ"),   # the same, with OCTA303 on the ColdFire
             "rig": _rig,
             "character-txtr": _rig,   # octabam-bus with the TXTR station
             "octabam-bus": _rig,   # FX1 lists only the three stations: the 13 stock effects give up their DSP code (FX2 is locked, so no row for the reverbs)
             "granular-bus": _rig,   # octabam-bus plus GRANULAR (ColdFire, no DSP words): the same harvest as octabam-bus
             "delay-ring-reclaim": _rig,   # octabam-bus with DELAY RING RECLAIM replacing DELAY REST: same harvest
             "stations-fx2": _rig}
    for _n in registry.remix_names():
        _r = registry.remix(_n)
        _hv = stock.region_of(stock.harvested(
            set(_r.modules) | set(_r.fx1 or _fx1_all)))
        _exp = _want.get(_n, stock.CONSUMED)
        if tuple(_hv) != tuple(_exp):
            bad += 1
            print(f"  [FAIL] remix {_n!r} gives up {_hv}, expected {_exp}")
        # ⚠️ RUNS, NOT ONE RUN. Since a gap is two placeable
        # openings rather than a refusal, so what has to hold is that the
        # grouping is sound: every run internally contiguous, and the runs
        # together covering exactly the harvested set.
        _runs = stock.regions_of(_hv)
        for _g in _runs:
            _run = [_sp[k] for k in _g]
            if any(a + n != a2 for (a, n), (a2, _x) in zip(_run, _run[1:])):
                bad += 1
                print(f"  [FAIL] remix {_n!r}: run {_g} is not contiguous")
        if sorted(k for g in _runs for k in g) != sorted(_hv):
            bad += 1
            print(f"  [FAIL] remix {_n!r}: the runs do not cover {_hv}")
    print(f"  [PASS] every remix's given-up effects group into contiguous "
          f"runs, and the shipped ones give up exactly what they always did")

    # ---- MULTI-RUN PLACEMENT, actually built --------------------------
    # The grouping above is arithmetic; this builds a remix whose harvest is
    # two non-adjacent runs (FLANGER+CHORUS 618 w; SPRING REV+DARK REV
    # 2,130 w, PLATE REV kept on the chooser to split them) and requires
    # MINIVERB (457 w, placed first) in run 1 and EUCLID (362 w + 33 table)
    # in run 2. A placer that reverted to one bump cursor would leave the
    # small run empty and still build.
    _probe = ROOT / "remixes/_selftest_scattered.py"
    _probe.write_text(
        "from remix.schema import Remix\n\n"
        "REMIX = Remix(name='_selftest_scattered', doc='scratch',\n"
        "              modules=('EUCLID', 'EVENTS', 'MINIVERB', 'PLATE REV'),\n"
        "              fallback='NONE',\n"
        "              fx1=('FILTER', 'EQUALIZER', 'DJ EQ', 'PHASER',\n"
        "                   'SPATIALIZER', 'COMPRESSOR', 'LO-FI',\n"
        "                   'COMB FILTER'))\n")
    r = subprocess.run([sys.executable, "tools/build/build_bus.py"],
                       cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "REMIX": "_selftest_scattered",
                            "XBUS": "1", "SPEC": "1"})
    _probe.unlink(missing_ok=True)
    for junk in (ROOT / "remixes/__pycache__").glob("_selftest_scattered*"):
        junk.unlink(missing_ok=True)
    if r.returncode:
        bad += 1
        print(f"  [FAIL] remix 'placer probe' does not build:\n"
              f"{r.stdout[-600:]}{r.stderr[-400:]}")
    else:
        # ⚠️ PER PAYLOAD. The two payloads put the same effects at
        # DIFFERENT addresses, so merging their run lines checks neither --
        # and "one instance is one payload" is exactly how this codebase
        # has been bitten before (docs/firmware/DSP.md s11).
        _by_pay, _pay = {}, None
        for line in r.stdout.splitlines():
            m = re.match(r"-- payload (\w+) --", line.strip())
            if m:
                _pay = m.group(1)
                _by_pay[_pay] = {"runs": [], "at": {}}
            if _pay is None:
                continue
            m = re.match(r"\s+run \d+ P:0x([0-9a-f]+)\.\.0x([0-9a-f]+)", line)
            if m:
                _by_pay[_pay]["runs"].append((int(m.group(1), 16),
                                              int(m.group(2), 16)))
            m = re.match(r"\s{2}(EUCLID|MINIVERB)\s+P:0x([0-9a-f]+)", line)
            if m:
                _by_pay[_pay]["at"][m.group(1)] = int(m.group(2), 16)
        if sorted(_by_pay) != ["A", "B"]:
            bad += 1
            print(f"  [FAIL] 'placer probe': expected both payloads, saw "
                  f"{sorted(_by_pay)}")
        else:
            _ok = True
            for _p, _d in sorted(_by_pay.items()):
                _rs, _at = _d["runs"], _d["at"]
                _in = {k: next((i for i, (lo, hi) in enumerate(_rs)
                                if lo <= a < hi), None)
                       for k, a in _at.items()}
                # PLATE, kept, calls the last 93 words of DARK's span
                # (stock.pinned), so the SPRING+DARK run ends where they start.
                _pin = stock.pinned(_p, ("FLANGER", "CHORUS", "SPRING REV",
                                         "DARK REV"))
                if len(_rs) != 2:
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: {len(_rs)} "
                          f"runs, expected 2")
                elif len(_pin) != 1 or _rs[1][1] != _pin[0][0]:
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: run 2 ends "
                          f"at 0x{_rs[1][1]:05x}, the pinned routine is {_pin}")
                elif sorted(_at) != ["EUCLID", "MINIVERB"]:
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: placed "
                          f"{sorted(_at)}, expected both modules")
                elif None in _in.values():
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: a module "
                          f"landed outside every run -- {_at} vs {_rs}")
                elif len(set(_in.values())) < 2:
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: both modules "
                          f"landed in the SAME run ({_in}) -- the placer is "
                          f"not filling the smaller openings")
                elif _in["MINIVERB"] != 0:
                    # MINIVERB is 457 words and run 1 holds 618: first-fit
                    # MUST take it. Anywhere else means the small opening
                    # was skipped, which is the whole defect.
                    bad += 1; _ok = False
                    print(f"  [FAIL] 'placer probe' payload {_p}: MINIVERB went "
                          f"to run {_in['MINIVERB'] + 1}, not the 618-word "
                          f"opening it fits")
            # The pinned routine is still stock in the image.
            import dsp_modmap as _dm
            _out = (ROOT / "out/mainos_bus.bin").read_bytes()
            _stk = (ROOT / _dm.IMG).read_bytes()
            for _p, _va, _ln in _dm.PAYLOADS:
                _recs, _b = _dm.modules(_stk, _va, _ln)
                _hv = ("FLANGER", "CHORUS", "SPRING REV", "DARK REV")
                for _a, _n, _k, _c in stock.pinned(_p, _hv):
                    for _sp_, _ra, _rc, _ro in _recs:
                        if _sp_ == 0 and _ra <= _a and _a + _n <= _ra + _rc:
                            _o = _va - _dm.BASE + _ro + (_a - _ra) * 3
                            if _out[_o:_o + _n * 3] != _stk[_o:_o + _n * 3]:
                                bad += 1; _ok = False
                                print(f"  [FAIL] 'placer probe' payload {_p}: "
                                      f"P:0x{_a:05x}+{_n} ({_k}, called by "
                                      f"{_c}) is not stock in the image")
            if _ok:
                print(f"  [PASS] 'placer probe' fills its non-contiguous "
                      f"runs in BOTH payloads (MiniVerb into the 618-word "
                      f"opening, Euclid into the big run) and leaves PLATE's "
                      f"routine in DARK's span stock")

    # ---- XHARVEST: a table in a given-up effect's own X data ------------
    # DJ EQ kept (the curve bank is not free), SPRING REV given up, and a
    # fixture whose two table blocks (145 + 448 words) and 508 words of code
    # fit no P run together. Each block must land in SPRING's X data on
    # BOTH payloads (X:0x89a4 / X:0x8464, one 844-word run each), whole,
    # first-fit, and the image must carry its words there.
    _fx_dir = ROOT / "modules/xhfixture"
    _fx_probe = ROOT / "remixes/_selftest_xh.py"
    _t1 = tuple(0x100000 + i for i in range(145))
    _t2 = tuple(0x200000 + i for i in range(448))
    try:
        _fx_dir.mkdir(exist_ok=True)
        (_fx_dir / "fixture.asm").write_text(
            "init:\n        rts\nproc:\n"
            "        move    #>$fab1e0,r5\n        move    #>$fab2e0,r4\n"
            "        move    p:(r5),x0\n        move    p:(r4),x1\n"
            + "        nop\n" * 500 + "        rts\n")
        (_fx_dir / "manifest.py").write_text(
            "from remix.schema import DspSection, Kind, MenuEntry, Module, Param, YBase\n"
            "MODULE = Module(name='xhfixture', key='XHFIXTURE', kind=Kind.DSP_EFFECT,\n"
            "    doc='fixture', menu=MenuEntry(fx2_id=0x08, replaces='DELAY',\n"
            "    donor_desc=0x400d4a96,\n"
            "    abbr=b'XHF', fullname=b'XhFixture'),\n"
            "    params=tuple([Param(b'A', 0, active=True)] + [Param()] * 11),\n"
            "    dsp=DspSection(asm='modules/xhfixture/fixture.asm', priority=40,\n"
            "        ybase=YBase.NEVER,\n"
            f"        ptable={_t1!r},\n        ptable2={_t2!r}))\n")
        _fx_probe.write_text(
            "from remix.schema import Remix\n"
            "REMIX = Remix(name='_selftest_xh', doc='scratch', fallback='NONE',\n"
            "    modules=('XHFIXTURE', 'FILTER', 'SPATIALIZER', 'EQUALIZER', 'PHASER',\n"
            "             'FLANGER', 'CHORUS', 'PLATE REV', 'DARK REV', 'COMPRESSOR',\n"
            "             'LO-FI', 'DJ EQ', 'COMB FILTER'))\n")
        r = subprocess.run([sys.executable, "tools/build/build_bus.py"],
                           cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "REMIX": "_selftest_xh",
                                "XBUS": "1", "SPEC": "1"})
        _img = (ROOT / "out/mainos_bus.bin").read_bytes() if not r.returncode else b""
    finally:
        _fx_probe.unlink(missing_ok=True)
        shutil.rmtree(_fx_dir, ignore_errors=True)
        for junk in (ROOT / "remixes/__pycache__").glob("_selftest_xh*"):
            junk.unlink(missing_ok=True)
    if r.returncode:
        bad += 1
        print(f"  [FAIL] 'XHARVEST probe' does not build:\n"
              f"{r.stdout[-600:]}{r.stderr[-400:]}")
    else:
        _want = {"A": (0x89a4, 0x89a4 + 145), "B": (0x8464, 0x8464 + 145)}
        _seen, _pay, _ok = {}, None, True
        for line in r.stdout.splitlines():
            m = re.match(r"-- payload (\w+) --", line.strip())
            if m:
                _pay = m.group(1)
            m = re.match(r"\s+(PTABLE2?)\s+X:0x([0-9a-f]+)\.\..*SPRING REV's X data", line)
            if m and _pay:
                _seen[(_pay, m.group(1))] = int(m.group(2), 16)
        for _p, (_a1, _a2) in _want.items():
            if (_seen.get((_p, "PTABLE")), _seen.get((_p, "PTABLE2"))) != (_a1, _a2):
                bad += 1; _ok = False
                print(f"  [FAIL] 'XHARVEST probe' payload {_p}: blocks at "
                      f"{_seen.get((_p, 'PTABLE'))}/{_seen.get((_p, 'PTABLE2'))}, "
                      f"expected 0x{_a1:05x}/0x{_a2:05x}")
                continue
            import dsp_modmap as _dm
            _recs = stock.x_records(_img, _p)
            for _a, _t in ((_a1, _t1), (_a2, _t2)):
                for _k, _w in enumerate(_t):
                    _r = next(x for x in _recs if x[0] <= _a + _k < x[0] + x[1])
                    _o = _r[2] + (_a + _k - _r[0]) * 3
                    if _dm.w24(_img, _o) != _w:
                        bad += 1; _ok = False
                        print(f"  [FAIL] 'XHARVEST probe' payload {_p}: "
                              f"X:0x{_a + _k:05x} is not the table's word")
                        break
        if _ok:
            print("  [PASS] 'XHARVEST probe' puts both table blocks in SPRING "
                  "REV's X data on both payloads, first-fit, words in the image")
    # ---- ROOM: placing a payload again when it does not fit ------------
    # DARK REV kept, PLATE REV and SPRING REV given up: DARK's 35-word
    # routine inside SPRING's span cuts the run into 1,414 + 208 words.
    # ROOMFIXA (601 words, a 200-word table) is placed first; ROOMFIXB
    # then needs 750 words (ROOM 1: the table to PLATE's X data is enough),
    # 1,000 (ROOM 2: the routine moves to the top, one 1,622-word run) or
    # 1,100 (fits nowhere: today's refusal, word for word, no ROOM line).
    bad += _room_probe()
    # ---- a chooser module's declared payloads under SPEC ----------------
    # A module declaring payloads={"B"} and owns_fx2_buffers beside BusVerb
    # passes the ledger (disjoint payloads) and must be placed on B only.
    _pf_dir = ROOT / "modules/pbfixture"
    _pf_remix = ROOT / "remixes/_selftest_pb.py"
    try:
        _pf_dir.mkdir(exist_ok=True)
        (_pf_dir / "fixture.asm").write_text("init:\n        rts\nproc:\n        rts\n")
        (_pf_dir / "manifest.py").write_text(
            "from remix.schema import Claims, DspSection, Kind, MenuEntry, Module, Param, YBase\n"
            "MODULE = Module(name='pbfixture', key='PBFIXTURE', kind=Kind.DSP_EFFECT,\n"
            "    doc='fixture', menu=MenuEntry(fx2_id=0x08, replaces='DELAY',\n"
            "    donor_desc=0x400d4a96,\n"
            "    abbr=b'PBF', fullname=b'PbFixture'),\n"
            "    params=tuple([Param(b'A', 0, active=True)] + [Param()] * 11),\n"
            "    claims=Claims(owns_fx2_buffers=True),\n"
            "    dsp=DspSection(asm='modules/pbfixture/fixture.asm', priority=40,\n"
            "        payloads=frozenset({'B'}), ybase=YBase.NEVER))\n")
        _pf_remix.write_text(
            "from remix.schema import Remix\n"
            "REMIX = Remix(name='_selftest_pb', doc='scratch', fallback='SEND',\n"
            "    modules=('REVERB SERVER', 'SEND', 'PBFIXTURE'))\n")
        r = subprocess.run([sys.executable, "tools/build/build_bus.py"],
                           cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "REMIX": "_selftest_pb",
                                "XBUS": "1", "SPEC": "1"})
        _pn = subprocess.run([sys.executable, "tools/build/build_bus.py"],
                             cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "REMIX": "_selftest_pb",
                                  "XBUS": "1"})
    finally:
        _pf_remix.unlink(missing_ok=True)
        shutil.rmtree(_pf_dir, ignore_errors=True)
        for junk in (ROOT / "remixes/__pycache__").glob("_selftest_pb*"):
            junk.unlink(missing_ok=True)
    if _pn.returncode and "PBFIXTURE owns the FX2 instance buffers" in (_pn.stdout + _pn.stderr):
        print("  [PASS] 'payload probe': without SPEC the same remix is refused by name")
    else:
        bad += 1
        print(f"  [FAIL] 'payload probe': non-SPEC build rc={_pn.returncode}, not refused by name")
    if r.returncode:
        bad += 1
        print(f"  [FAIL] 'payload probe' does not build:\n"
              f"{r.stdout[-600:]}{r.stderr[-400:]}")
    else:
        _pl, _placed, _alias = None, {}, {}
        for line in r.stdout.splitlines():
            m = re.match(r"-- payload (\w+) --", line.strip())
            if m:
                _pl = m.group(1)
            if (_pl and "NOT PLACED" not in line
                    and re.match(r"\s+PBFIXTURE\s.*\bid 0x08\b", line)):
                _placed.setdefault(_pl, []).append(line)
            if _pl and re.match(r"\s+PBFIXTURE\s+NOT PLACED", line):
                _alias[_pl] = line
        if sorted(_placed) == ["B"] and sorted(_alias) == ["A"]:
            print("  [PASS] 'payload probe': a payloads={'B'} module with "
                  "owns_fx2_buffers is placed on B only under SPEC and its id "
                  "is aliased on A")
        else:
            bad += 1
            print(f"  [FAIL] 'payload probe': placed on {sorted(_placed)}, "
                  f"aliased on {sorted(_alias)}; expected B / A")
    try:
        DspSection(asm="x.asm", priority=0, ptable2=(1,))
        bad += 1
        print("  [FAIL] DspSection accepted ptable2 without ptable")
    except ValueError:
        print("  [PASS] DspSection refuses ptable2 without ptable")

    # ---- FX1 rows (Remix.fx1) -------------------------------------------
    # The schema half. The BUILD half -- the relocated list, FX1's own id and
    # cursor tables, and stock's eleven rows unchanged and still first -- is
    # tools/verify/verify_menu.py, which needs a built image and so runs there.
    try:
        schema.Remix(name="_x", doc="_", modules=("SPECTRUM",),
                     fallback=schema.NO_FALLBACK, fx1=("SPECTRUM", "SPECTRUM"))
        bad += 1
        print("  [FAIL] Remix(fx1=...) accepted a duplicate key")
    except ValueError:
        print("  [PASS] Remix(fx1=...) refuses a duplicate key")
    for _field in ("hidden", "locked"):
        try:
            schema.Remix(name="_x", doc="_", modules=("SPECTRUM",),
                         fallback=schema.NO_FALLBACK, **{_field: ("ABSENT",)})
            bad += 1
            print(f"  [FAIL] Remix({_field}=...) accepted a key outside modules")
        except ValueError:
            print(f"  [PASS] Remix({_field}=...) refuses a key outside modules")
    try:
        schema.Remix(name="_x", doc="_", modules=("SPECTRUM",),
                     fallback=schema.NO_FALLBACK, hidden=("SPECTRUM",))
        print("  [PASS] Remix(hidden=...) accepts a key in modules")
    except ValueError as e:
        bad += 1
        print(f"  [FAIL] Remix(hidden=...) refused a key in modules: {e}")

    # ---- FX2 rows (Remix.fx2) and the build number on names -------------
    # The schema refuses a duplicate, a key outside `modules` and a hidden
    # key; registry.fx2_order refuses a list that leaves out a row or names
    # a module with none. The build half -- the list, the cursor rows and
    # the exact names -- is tools/verify/verify_menu.py.
    for _why, _kw in (("a duplicate key", dict(fx2=("SPECTRUM", "SPECTRUM"))),
                      ("a key outside modules", dict(fx2=("ABSENT",))),
                      ("a hidden key", dict(hidden=("SPECTRUM",), fx2=("SPECTRUM",)))):
        try:
            schema.Remix(name="_x", doc="_", modules=("SPECTRUM",),
                         fallback=schema.NO_FALLBACK, **_kw)
            bad += 1
            print(f"  [FAIL] Remix(fx2=...) accepted {_why}")
        except ValueError:
            print(f"  [PASS] Remix(fx2=...) refuses {_why}")
        except Exception as e:
            bad += 1
            print(f"  [FAIL] Remix(fx2=...) with {_why}: {type(e).__name__}: {e}")
    _row, _none = SimpleNamespace(menu=True), SimpleNamespace(menu=None)
    _fx2_mods = {"A": _row, "CF": _none, "B": _row}

    def _fx2_remix(fx2, hidden=()):
        return SimpleNamespace(name="fixture", modules=["A", "CF", "B"], hidden=hidden, fx2=fx2)
    for _r, _want in ((_fx2_remix(()), ["A", "B"]),
                      (_fx2_remix((), hidden=("B",)), ["A"]),
                      (_fx2_remix(("B", "A")), ["B", "A"])):
        try:
            _got = registry.fx2_order(_r, _fx2_mods)
        except (Exception, SystemExit) as e:
            _got = f"{type(e).__name__}: {e}"
        if _got == _want:
            print(f"  [PASS] fx2_order(fx2={_r.fx2}, hidden={_r.hidden}) = {_want}")
        else:
            bad += 1
            print(f"  [FAIL] fx2_order(fx2={_r.fx2}, hidden={_r.hidden}) = {_got!r}, wanted {_want}")
    for _fx2, _named in ((("A",), "B"), (("A", "CF", "B"), "CF")):
        try:
            registry.fx2_order(_fx2_remix(_fx2), _fx2_mods)
            bad += 1
            print(f"  [FAIL] fx2_order accepted fx2={_fx2}")
        except SystemExit as e:
            if _named in str(e):
                print(f"  [PASS] fx2_order refuses fx2={_fx2}, naming {_named}")
            else:
                bad += 1
                print(f"  [FAIL] fx2_order refused fx2={_fx2} without naming {_named}: {e}")
        except Exception as e:
            bad += 1
            print(f"  [FAIL] fx2_order(fx2={_fx2}): {type(e).__name__}: {e}")
    _saved_nametag = os.environ.pop("NAMETAG", None)
    try:
        for _flag, _env, _want in ((True, None, True), (False, None, False), (False, "1", True)):
            os.environ.pop("NAMETAG", None)
            if _env is not None:
                os.environ["NAMETAG"] = _env
            try:
                _got = registry.name_tag(SimpleNamespace(name_tag=_flag))
            except Exception as e:
                _got = f"{type(e).__name__}: {e}"
            if _got is _want:
                print(f"  [PASS] name_tag(name_tag={_flag}, NAMETAG={_env}) is {_want}")
            else:
                bad += 1
                print(f"  [FAIL] name_tag(name_tag={_flag}, NAMETAG={_env}) = {_got!r}, wanted {_want}")
    finally:
        os.environ.pop("NAMETAG", None)
        if _saved_nametag is not None:
            os.environ["NAMETAG"] = _saved_nametag
    # The remixer keeps one order, so a loaded fx2 is folded into it: the
    # places that hold fx2's keys take them in fx2's sequence.
    for _order, _fx2, _want in ((["CF1", "A", "B", "CF2", "C"], ("C", "A", "B"),
                                 ["CF1", "C", "A", "CF2", "B"]),
                                (["CF1", "A"], (), ["CF1", "A"])):
        try:
            _got = state.fold_fx2(list(_order), _fx2)
        except Exception as e:
            _got = f"{type(e).__name__}: {e}"
        if _got == _want:
            print(f"  [PASS] fold_fx2({_order}, {_fx2}) = {_want}")
        else:
            bad += 1
            print(f"  [FAIL] fold_fx2({_order}, {_fx2}) = {_got!r}, wanted {_want}")
    # tools/hw/remix_variant.py: a module taken out of a remix leaves its fx2 too,
    # or the variant is refused ("fx2=[...] are not in the remix").
    import remix_variant
    _vbase = schema.Remix(name="vbase", doc="_", modules=("SPECTRUM", "CHARACTER"),
                          fallback=schema.NO_FALLBACK, fx2=("CHARACTER", "SPECTRUM"))
    _vns = {"registry": SimpleNamespace(remix=lambda n: _vbase)}
    try:
        exec(remix_variant.TEMPLATE.format(doc="_", base="vbase", out=("SPECTRUM",), name="_v")
             .replace("from remix import registry", ""), _vns)
        _got = _vns["REMIX"].fx2
    except Exception as e:
        _got = f"{type(e).__name__}: {e}"
    if _got == ("CHARACTER",):
        print("  [PASS] remix_variant takes a module out of fx2 too")
    else:
        bad += 1
        print(f"  [FAIL] remix_variant without SPECTRUM: fx2 = {_got!r}, wanted ('CHARACTER',)")
    # A PUBLISHED REMIX NAMES ITS EFFECTS IN CAPITALS, as stock names its own:
    # every module with a chooser row or a hidden id, since a hidden one can
    # still name a track's page.
    import runpy
    for _rn in runpy.run_path(str(ROOT / "tools/site/release.py"))["REMIXES"]:
        _rr = registry.remix(_rn)
        _rb = registry.bound(_rr)
        _low = [_rb[k].menu.fullname.decode("latin1") for k in _rr.modules
                if _rb[k].menu is not None
                and _rb[k].menu.fullname != _rb[k].menu.fullname.upper()]
        if _low:
            bad += 1
            print(f"  [FAIL] {_rn}: effect names not in capitals: {', '.join(_low)}")
        else:
            print(f"  [PASS] {_rn}: every effect name is in capitals")
    # A detour writes pad_to (or six) bytes; `expect` must cover them all.
    for _kw, _n in (({}, 4), ({"pad_to": 10}, 8)):
        try:
            Detour(0x40100000, b"\x00" * _n, "u", "s", **_kw)
            bad += 1
            print(f"  [FAIL] Detour({_kw}) accepted {_n} expected bytes")
        except ValueError:
            print(f"  [PASS] Detour({_kw}) refuses {_n} expected bytes")
    Detour(0x40100000, b"\x00" * 10, "u", "s", pad_to=8)
    print("  [PASS] Detour asserting more bytes than it writes is accepted")
    # A STOCK effect may be on the FX1 list without an FX2 row -- the two
    # lists are independent -- so the schema deliberately does NOT require
    # every fx1 key to be in `modules`. Pinned, because it was required for
    # one day and that would have made a curated FX1 chooser impossible.
    try:
        schema.Remix(name="_x", doc="_", modules=("SPECTRUM",),
                     fallback=schema.NO_FALLBACK, fx1=("FILTER", "SPECTRUM"))
        print("  [PASS] an fx1 row may be a stock effect with no FX2 row")
    except ValueError as e:
        bad += 1
        print(f"  [FAIL] Remix(fx1=...) refused a stock key: {e}")
    # A module of ours is FX2-only until a remix says otherwise, and then it
    # is on both -- this is the derivation the remixer's menus column and
    # every resource line read.
    # EUCLID replaces no stock effect, so it has no FX1 row of its own.
    _eu = registry.modules()["EUCLID"]
    if rig.menus(_eu) != (rig.FX2,):
        bad += 1
        print(f"  [FAIL] Euclid is {rig.menus(_eu)} with no fx1 row")
    elif rig.menus(_eu, {"EUCLID"}) != (rig.FX1, rig.FX2):
        bad += 1
        print(f"  [FAIL] Euclid is {rig.menus(_eu, {'EUCLID'})} with one")
    else:
        print("  [PASS] an fx1 row moves a module from FX2 to FX1+FX2")
    # ⚠️ ONLY A BUFFER-FREE INSERT MAY TAKE AN FX1 ROW. The measured reason
    # is docs/firmware/DSP.md's "wrong claim 1": a 16K layout at an FX1 base runs
    # through the other FX1 buffers and into FX2 slot 0. Pinned per module so
    # a manifest that starts reading the allocator cannot quietly become
    # eligible.
    _want = {"MINIVERB": "FX2 slot",
             "REVERB SERVER": "bus server", "DELAY SERVER": "bus server",
             "SPECTRUM": None, "CHARACTER": None, "EUCLID": None}
    for _k, _frag in _want.items():
        _why = state.fx1_hazard(registry.modules()[_k])
        if (_frag is None) != (_why is None) or (_frag and _frag not in _why):
            bad += 1
            print(f"  [FAIL] fx1_hazard({_k}) = {_why!r}, wanted "
                  f"{_frag!r}")
    print(f"  [PASS] {len(_want)} modules classified for an FX1 row "
          f"({sum(v is None for v in _want.values())} eligible)")

    # WHAT EVERY SHIPPED FX1 CHOOSER MAY HOLD. A stock effect must be one
    # FX1 already lists (DELAY and the reverbs are FX2-only because they do
    # not fit a 3,072-word FX1 allocation); a module of ours must have an FX2
    # row -- that is where its descriptor clone comes from -- must not be a
    # `replaces` (which already inherits an FX1 row) and must clear
    # fx1_hazard.
    from remix import stock as _stk
    for _n in registry.remix_names():
        _r = registry.remix(_n)
        for _k in _r.fx1:
            _m = registry.modules().get(_k)
            if _m is None or _m.menu is None:
                bad += 1
                print(f"  [FAIL] remix {_n!r}: fx1={_k!r} is not an effect")
                continue
            if _m.is_stock:
                if _m.menu.fx2_id not in _stk.fx1_ids():
                    bad += 1
                    print(f"  [FAIL] remix {_n!r}: stock {_k} is FX2-only")
                _rep = [x for x in _r.modules if registry.modules()[x].menu is not None
                        and registry.modules()[x].menu.replaces == _k]
                if _rep:
                    bad += 1
                    print(f"  [FAIL] remix {_n!r}: fx1 lists stock {_k}, "
                          f"which {_rep[0]} replaces -- list the "
                          f"replacement")
                continue
            if _k not in _r.modules:
                bad += 1
                print(f"  [FAIL] remix {_n!r}: {_k} has no FX2 row, so there "
                      f"is no descriptor clone for FX1 to point at")
            _why = state.fx1_hazard(_m)
            if _why:
                bad += 1
                print(f"  [FAIL] remix {_n!r}: {_k} on FX1 -- {_why}")
    print("  [PASS] every shipped FX1 chooser holds only what FX1 can host")

    # And the real thing: every shipped remix must be clean.
    for name in registry.remix_names():
        r = registry.remix(name)
        found = ledger.check(registry.selected(r))
        if found:
            bad += 1
            print(f"  [FAIL] remix {name!r} has collisions: {found}")
        else:
            print(f"  [PASS] remix {name!r} is clean")

    print("\nOK" if not bad else f"\n{bad} FAILED")
    return 1 if bad else 0



def _room_probe() -> int:
    """The three ROOM cases (build_bus._place_payload_room). -> failures."""
    import hashlib
    sys.path.insert(0, str(ROOT / "tools/build"))
    import ab_image
    import dsp_modmap as _dm
    bad = 0
    dirs = [ROOT / "modules/roomfixa", ROOT / "modules/roomfixb"]
    probe = ROOT / "remixes/_selftest_room.py"
    table = tuple(0x300000 + i for i in range(200))

    def build(b_words):
        (dirs[1] / "fixture.asm").write_text(
            "init:\n        rts\nproc:\n" + "        nop\n" * (b_words - 2) + "        rts\n")
        return subprocess.run([sys.executable, "tools/build/build_bus.py"],
                              cwd=ROOT, capture_output=True, text=True,
                              env={**os.environ, "REMIX": "_selftest_room",
                                   "XBUS": "1", "SPEC": "1"})

    def last_blocks(out):
        """{payload: its lines}, the last placement of each."""
        blocks, cur = {}, None
        for line in out.splitlines():
            m = re.match(r"-- payload (\w+) --", line.strip())
            if m:
                cur = blocks[m.group(1)] = []
            elif cur is not None:
                cur.append(line)
        return blocks

    try:
        for d, key, fid, pri, extra in ((dirs[0], "ROOMFIXA", 0x06, 40, f"        ptable={table!r},\n"),
                                        (dirs[1], "ROOMFIXB", 0x07, 41, "")):
            d.mkdir(exist_ok=True)
            (d / "manifest.py").write_text(
                "from remix.schema import DspSection, Kind, MenuEntry, Module, Param, YBase\n"
                f"MODULE = Module(name='{d.name}', key='{key}', kind=Kind.DSP_EFFECT,\n"
                f"    doc='fixture', menu=MenuEntry(fx2_id=0x{fid:02x}, donor_desc=0x400d4a96,\n"
                f"    abbr=b'R{key[-1]}F', fullname=b'Roomfix{key[-1]}'),\n"
                "    params=tuple([Param(b'A', 0, active=True)] + [Param()] * 11),\n"
                f"    dsp=DspSection(asm='modules/{d.name}/fixture.asm', priority={pri},\n"
                "        ybase=YBase.NEVER,\n" + extra + "))\n")
        (dirs[0] / "fixture.asm").write_text(
            "init:\n        rts\nproc:\n        move    #>$fab1e0,r5\n        move    p:(r5),x0\n"
            + "        nop\n" * 596 + "        rts\n")
        probe.write_text(
            "from remix.schema import Remix\n"
            "REMIX = Remix(name='_selftest_room', doc='scratch', fallback='NONE',\n"
            "    modules=('ROOMFIXA', 'ROOMFIXB', 'FILTER', 'SPATIALIZER', 'EQUALIZER', 'PHASER',\n"
            "             'FLANGER', 'CHORUS', 'DELAY', 'DARK REV', 'COMPRESSOR',\n"
            "             'LO-FI', 'DJ EQ', 'COMB FILTER'))\n")
        r1, r2 = build(750), build(1000)
        img2 = (ROOT / "out/mainos_bus.bin").read_bytes() if not r2.returncode else b""
        r3 = build(1100)
    finally:
        probe.unlink(missing_ok=True)
        for d in dirs:
            shutil.rmtree(d, ignore_errors=True)
        for junk in (ROOT / "remixes/__pycache__").glob("_selftest_room*"):
            junk.unlink(missing_ok=True)
    for name, r, step in (("ROOM 1", r1, 1), ("ROOM 2", r2, 2)):
        if r.returncode:
            bad += 1
            print(f"  [FAIL] '{name} probe' does not build:\n{r.stdout[-600:]}{r.stderr[-400:]}")
            continue
        ok = True
        steps = sorted(set(re.findall(r"^  ROOM (\d): payload (\w) placed again", r.stdout, re.M)))
        if steps != [(str(step), "A"), (str(step), "B")]:
            bad += 1; ok = False
            print(f"  [FAIL] '{name} probe': placed again as {steps}, expected ROOM {step} on A and B")
        for p, lines in sorted(last_blocks(r.stdout).items()):
            text = "\n".join(lines)
            moved = re.search(r"P:0x([0-9a-f]+)\+35 moved to P:0x([0-9a-f]+)", text)
            if not re.search(r"PTABLE\s+X:0x[0-9a-f]+.*ROOMFIXA's table  in PLATE REV's X data", text) \
                    or not re.search(r"^  ROOMFIXB\s+P:", text, re.M) or bool(moved) != (step == 2):
                bad += 1; ok = False
                print(f"  [FAIL] '{name} probe' payload {p}: table in X, ROOMFIXB placed and "
                      f"{'the routine moved' if step == 2 else 'the routine kept'} expected")
                continue
            if step == 2:
                old, new = int(moved.group(1), 16), int(moved.group(2), 16)
                va, ln = [(v, l) for t, v, l in _dm.PAYLOADS if t == p][0]
                recs, b = _dm.modules(img2, va, ln)

                def pw(a):
                    rec = next(x for x in recs if x[0] == 0 and x[1] <= a < x[1] + x[2])
                    return _dm.w24(b, rec[3] + (a - rec[1]) * 3)
                words = [pw(new + i) for i in range(35)]
                words[6] -= new
                digest = hashlib.sha256(b"".join(w.to_bytes(3, "big") for w in words)).hexdigest()
                calls = [c for c in ab_image.SHARED_CALLS[p] if pw(c) == 0x0bf080 and pw(c + 1) == new]
                if (old, new) != ({"A": 0x1586, "B": 0x1346}[p], {"A": 0x1656, "B": 0x1416}[p]) \
                        or digest != ab_image.SHARED_SHA256 or len(calls) != 3:
                    bad += 1; ok = False
                    print(f"  [FAIL] 'ROOM 2 probe' payload {p}: P:0x{old:05x} -> P:0x{new:05x}, "
                          f"copy {'is' if digest == ab_image.SHARED_SHA256 else 'is NOT'} the stock "
                          f"routine, {len(calls)} of DARK REV's 3 calls retargeted")
        if ok:
            print(f"  [PASS] '{name} probe' places ROOMFIXB on both payloads"
                  + (": table in PLATE REV's X data" if step == 1 else
                     ": DARK REV's routine moved to SPRING's top, a stock copy, its 3 calls "
                     "retargeted in the image"))
    if not r3.returncode or re.search(r"^  ROOM \d", r3.stdout, re.M) \
            or "ROOMFIXB does not fit any harvested run" not in r3.stderr:
        bad += 1
        print(f"  [FAIL] 'ROOM refusal probe': rc={r3.returncode}, expected today's refusal "
              f"and no ROOM line:\n{r3.stderr[-400:]}")
    else:
        print("  [PASS] 'ROOM refusal probe': a module no step places is refused as before, no ROOM line")
    return bad


if __name__ == "__main__":
    sys.exit(main())
