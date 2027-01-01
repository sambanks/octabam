#!/usr/bin/env python3
"""HOOKS (modules/hooks): which bridges a selection gets, and what they run.

1. Selection: a bridge is on only with two or more of its participants; the
   registry appends HOOKS exactly then; the ledger refuses a bridged pair
   without it and accepts it with it; a malformed registration is refused.
2. Behaviour, under Unicorn: the participants' own sources (REC THRESHOLD,
   FREE LOOP, MORPH, and REC_TRIG_MUTE's submodule source unchanged) linked
   with bridge.s as the platform links them. hk_status_icon is run over
   every track state, arm, TRIG, blink phase and FREE LOOP state, and
   compared with the model of the two routines in HOOKS's order, and with
   the two routines called one after the other; the opposite order is shown
   to lose FREE LOOP's mark. The [TRACK]-layer table is decoded and compared
   with track_key_records, with REC_TRIG_MUTE standing in as a second
   track_key participant.
   The frame interrupt's entry and epilogue chains and the boot chain are
   run with LOAD METER, CF METER, BOOT TRACE and STORE built with
   HOOKS's flags: one prologue and one epilogue, every participant's work
   done, the registers and stack as the interrupt found them. The machine
   rows (OCTA303 with CX OSC and WAVE CF): each track's row type, the machine
   list's two drawer stubs over every top row and screen row, the name and
   commit chains from OCTA303's hooks into the others'.
3. Installed (stage image, when the built image is the remix's and carries
   HOOKS): stock's six [TRACK]-layer records at 0x400d1594 are the ones
   HOOKS copies; each bridged site holds HOOKS's write, and the
   participants' overridden writes are not there.
"""
import contextlib
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import toolpath  # noqa: E402,F401
from remix import ledger, registry, schema  # noqa: E402

DECL = runpy.run_path(str(ROOT / "modules/hooks/manifest.py"))
RTM = "REC_TRIG_MUTE"
THR = "REC THRESHOLD"
FL = "FREE LOOP"
RL = "RELOAD_FROM_PROJECT"
BASE_IMG = 0x40000400
fails = 0


def check(ok, what):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}")
    if not ok:
        fails += 1


def selection():
    known = registry.modules()
    m = lambda *ks: [known[k] for k in ks + ("MEMORY",)]   # noqa: E731
    bridged = DECL["bridged"]
    check(bridged({RTM}) == () and bridged({"MORPH"}) == () and bridged({THR}) == (),
          "one participant alone: no bridge")
    check(bridged({"STORE", "BOOT TRACE"}) == (), "STORE without a Part client: no boot bridge")
    for client in DECL["_STORE_PARTS"]["PART_CLIENTS"]:
        check(bridged({"STORE", "BOOT TRACE", client}) == ("boot",),
              f"STORE + BOOT TRACE + {client}: native Part boot bridge")
    check(ledger.check(m("STORE", "BOOT TRACE")) == [], "STORE without a Part client leaves BOOT TRACE's site alone")
    check(ledger.check(m("STORE", "BOOT TRACE", "LFO PHASE SMOOTH", "PAGES", "EVENTS", "HOOKS")) == [],
          "STORE native Part boot bridge: claims and requirements are clean")
    check(bridged({RTM, "MORPH"}) == (), "REC_TRIG_MUTE + MORPH: no bridge (REC_TRIG_MUTE leaves the [TRACK] layer alone)")
    check(bridged({RTM, THR}) == () and bridged({RTM, THR, "MORPH"}) == (),
          "REC_TRIG_MUTE + REC THRESHOLD (+ MORPH): no bridge (REC_TRIG_MUTE's mute dots are at the tab letter)")
    check(bridged({THR, FL}) == ("status_icon",), "REC THRESHOLD + FREE LOOP: status_icon only")
    check(bridged({RTM, FL}) == ("rec_gate",), "REC_TRIG_MUTE + FREE LOOP: rec_gate only (the icon drawer is FREE LOOP's)")
    check(bridged({RTM, THR, FL}) == ("status_icon", "rec_gate"), "all three: status_icon and rec_gate")
    check(bridged({RL, FL}) == ("ui_tick",), "RELOAD_FROM_PROJECT + FREE LOOP: ui_tick only")
    check(bridged({RL}) == () and bridged({RL, RTM, THR}) == (), "RELOAD_FROM_PROJECT without FREE LOOP: no bridge")
    check(bridged({"OCTA303", "WAVE CF"}) == ("chrom_pitch", "machine_rows", "paste_guard", "machine_ui", "setup_edit"),
          "OCTA303 + WAVE CF: chrom_pitch, machine_rows, paste_guard, machine_ui and setup_edit")
    check(bridged({"OCTA303"}) == ("paste_guard", "machine_ui", "setup_edit")
          and bridged({"WAVE CF"}) == ("paste_guard", "machine_ui", "setup_edit"),
          "OCTA303 or WAVE CF alone: paste_guard (no other guard keeps their limit on a paste), machine_ui and setup_edit")
    check(bridged({"CX OSC"}) == ("machine_ui", "setup_edit"),
          "CX OSC alone keeps its own paste guards; machine_ui (its tab letter, its double-tap) and setup_edit")
    check(DECL["admit_part"]({"CX OSC"}) and DECL["admit_part"]({"OCTA303"})
          and not DECL["admit_part"]({"ANALOG BD", "DRUMMER"}) and not DECL["admit_part"](set()),
          "mc_admit_part: exported with any machine that has an admit routine, CX OSC alone too; none without")
    check(bridged({"ANALOG BD", "DRUMMER"}) == (), "ANALOG BD + DRUMMER: no bridge (MACHINES holds their rows)")
    check(bridged({"MACHINES", "DRUMMER", "WAVE CF", "OCTA303", "SAWWW", "GRANULAR", "SCALE QUANTIZER",
                   "USB MIDI TRACKS"}) == ("chrom_pitch", "paste_guard", "machine_ui", "flex_render", "retrig"),
          "MACHINES + 4 clients + GRANULAR + SCALE QUANTIZER + USB MIDI TRACKS: chrom_pitch, paste_guard, "
          "machine_ui, flex_render and retrig (machine_rows and setup_edit off; GRANULAR alone at 0x40031ece)")
    check(bridged({"GRANULAR", "USB MIDI TRACKS"}) == ("flex_render",),
          "GRANULAR + USB MIDI TRACKS: codeless flex_render bridge")
    check(bridged({"OCTA303", "GRANULAR"}) == ("paste_guard", "machine_ui", "flex_render", "pb_page", "setup_edit"),
          "OCTA303 + GRANULAR (without MACHINES): paste_guard, machine_ui, flex_render, pb_page and setup_edit")
    check(bridged({"CX OSC", "USB MIDI TRACKS"}) == ("machine_ui", "flex_render", "setup_edit"),
          "CX OSC + USB MIDI TRACKS: machine_ui, flex_render (STATIC entry overridden too) and setup_edit")
    check(ledger.check(m("GRANULAR", "USB MIDI TRACKS", "USB", "HOOKS")) == [],
          "GRANULAR + USB MIDI TRACKS with HOOKS is clean")
    check(ledger.check(m("OCTA303", "GRANULAR", "HOOKS")) == [],
          "OCTA303 + GRANULAR with HOOKS is clean")
    check(ledger.check(m("CX OSC", "USB MIDI TRACKS", "USB", "HOOKS")) == [],
          "CX OSC + USB MIDI TRACKS with HOOKS is clean")
    check(ledger.check(m("MACHINES", "DRUMMER", "WAVE CF", "OCTA303", "SAWWW", "GRANULAR",
                         "SCALE QUANTIZER", "USB MIDI TRACKS", "USB", "STORE", "PAGES", "EVENTS", "HOOKS")) == [],
          "4 MACHINES clients + GRANULAR + SCALE QUANTIZER + USB MIDI TRACKS with HOOKS is clean")
    check(bridged({"ATOMIZER", "MODULATION"}) == ("stop_kill",), "ATOMIZER + MODULATION: stop_kill only")
    check(bridged({"ATOMIZER"}) == () and bridged({"MODULATION"}) == (),
          "ATOMIZER or MODULATION alone: no bridge (its own detour at the stop kill)")
    check(bridged({"SCOPE"}) == (), "SCOPE alone keeps its own site handlers")
    check(bridged({"SCOPE", "TUNER"}) == ("scope_tuner",), "SCOPE + TUNER share TEMPO, frame and UI through HOOKS")
    check(DECL["select"](set()) == {"linked": (), "detours": (), "symbol_refs": (), "overrides": (), "pokes": ()},
          "an empty selection: HOOKS has no unit, claim or override")
    check(not registry.hooks_needed(known, {THR}) and not registry.hooks_needed(known, {RTM, THR}) and
          registry.hooks_needed(known, {THR, FL}) and not registry.hooks_needed(known, {"SCOPE"}) and
          registry.hooks_needed(known, {"SCOPE", "TUNER"}), "registry.hooks_needed follows the bridges")
    for name, want in (("octabam", True), ("morph", False), ("rec-threshold", False), ("hooks", True)):
        try:
            has = "HOOKS" in registry.remix(name).modules
        except SystemExit:
            continue
        check(has == want, f"remix {name}: HOOKS {'appended' if want else 'not appended'}")
    for sel in ((THR, FL, "STORE", "RLEN PLEN"), (RTM, FL, "STORE", "RLEN PLEN"), (RL, FL, "STORE", "RLEN PLEN"),
                ("OCTA303", "WAVE CF"),   # FREE LOOP requires STORE and RLEN PLEN
                ("ATOMIZER", "MODULATION"),   # stop_kill
                ("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE", "MORPH")):   # track_key
        bad = ledger.check(m(*sel))
        check(any(p.startswith("hooks:") for p in bad), f"{' + '.join(sel)} without HOOKS is refused")
        check(ledger.check(m(*sel, "HOOKS")) == [], f"{' + '.join(sel)} with HOOKS is clean")
    import re
    called = {sym for b, parts in DECL["BRIDGES"].items() if b in DECL["FLAGS"] and b not in DECL["CODELESS"]
              for _key, sym in parts}
    rom = {sym for b, parts in DECL["BRIDGES"].items() if b in DECL["FLAGS"] and b not in DECL["CODELESS"]
           for key, sym in parts
           if any(re.search(rf"^{sym}:", (ROOT / u.source).read_text(), re.M) and not u.dram
                  for u in schema.apply_select(known[key], set(known)).linked)}
    del called
    check(rom == DECL["ROM_ROUTINES"], f"ROM_ROUTINES names the ROM-placed routines ({', '.join(sorted(rom))})")
    tk = DECL["TRACK_KEY"]
    for bad, why in (((("A", ((0x31, "a", None),), (), False), ("B", ((0x31, "b", None),), (), False)),
                      "two participants replacing one key"),
                     ((("A", (), ((0x27, "a", None),), False),), "an added key stock already has"),
                     ((("A", ((0x99, "a", None),), (), False),), "a replaced key stock does not have")):
        DECL["track_key_records"].__globals__["TRACK_KEY"] = bad
        try:
            DECL["track_key_records"]({"A", "B"})
            check(False, f"refused: {why}")
        except ValueError:
            check(True, f"refused: {why}")
    DECL["track_key_records"].__globals__["TRACK_KEY"] = tk
    stock_keys = {c: (p_, r_) for c, p_, r_ in DECL["STOCK_KEYS"]}
    recs = DECL["track_key_records"]({"CLYPS", "MORPH"})
    want = [(c, *stock_keys[c]) for c, _p, _r in DECL["STOCK_KEYS"]]
    want = [(c, "cl_tsy", "cl_tsy") if c == 0x31 else (c, "cl_tsn", "cl_tsn") if c == 0x32 else (c, p_, r_)
            for c, p_, r_ in want] + [(0x33, "morph_up", 0), (0x20, "morph_down", 0)]
    check(recs == want, "CLYPS + MORPH: stock's six records with YES / NO -> cl_tsy / cl_tsn, then MORPH's UP / DOWN")


@contextlib.contextmanager
def standin_track_key():
    """track_key's participants are MORPH and CLYPS; this link carries MORPH and not
    CLYPS (a DRAM unit of its own, with DIRECT_JUMP_KYOTI's symbols), so the table is
    built and linked with REC_TRIG_MUTE standing in for CLYPS: it replaces YES with
    rtm_dots and NO with rtm_trel, routines its source defines. The CLYPS table itself
    is checked in its installed image (hooks-clyps)."""
    g = DECL["track_key_records"].__globals__
    real = g["TRACK_KEY"]
    both = (("REC_TRIG_MUTE", ((0x31, "rtm_dots", "rtm_dots"), (0x32, "rtm_trel", "rtm_trel")), (), False),) + \
        tuple(r for r in real if r[0] != "CLYPS")
    g["TRACK_KEY"] = DECL["BRIDGES"]["track_key"] = both
    try:
        yield
    finally:
        g["TRACK_KEY"] = DECL["BRIDGES"]["track_key"] = real


def _link(work):
    """bridge.s, REC_TRIG_MUTE, REC THRESHOLD, FREE LOOP and MORPH linked as one
    runtime, as platform_build.link_runtime links DRAM units: each assembled for
    the chip (FREE LOOP as its select builds it beside REC_TRIG_MUTE), one ld.
    Returns (image bytes, base, symbols)."""
    from remix.schema import apply_select
    keys = {RTM, THR, FL, "MORPH"}
    (work / "remix.inc").write_text(DECL["hooks_inc"](keys))
    known = registry.modules()
    units = [(k, u) for k in (RTM, THR, FL, "MORPH") for u in apply_select(known[k], keys).linked] + \
        [("HOOKS", DECL["UNIT"])]
    objs = []
    for i, (_k, u) in enumerate(units):
        obj = work / f"{i}_{u.label}.o"
        defs = [a for n, v in u.defsyms for a in ("--defsym", f"{n}={v}")]
        subprocess.run(["m68k-elf-as", "-mcpu=54455", "-I", str(work), "-I", str(ROOT), *defs,
                        "-o", str(obj), str(ROOT / u.source)], check=True, capture_output=True)
        objs.append(str(obj))
    base = 0x41000000
    # MORPH and FREE LOOP call STORE's file routines, which nothing here runs:
    # only their hooks are run, so those references are left unresolved.
    subprocess.run(["m68k-elf-ld", f"-Ttext=0x{base:x}", "--unresolved-symbols=ignore-all",
                    "-o", str(work / "rt.elf"), *objs],
                   check=True, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(work / "rt.elf"), str(work / "rt.bin")],
                   check=True)
    nm = subprocess.check_output(["m68k-elf-nm", str(work / "rt.elf")], text=True)
    sym = {f[2]: int(f[0], 16) for line in nm.splitlines() if len(f := line.split()) == 3}
    return (work / "rt.bin").read_bytes(), base, sym


def behaviour():
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A0, UC_M68K_REG_A4,
                                    UC_M68K_REG_A7, UC_M68K_REG_D3, UC_M68K_REG_PC)
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-") as td:
        with standin_track_key():
            rt, base, sym = _link(Path(td))
    CACHE, PART_IDX, BANK_PTR, BANK = 0x400C0CB8, 0x100B14CF, 0x46C82456, 0x42000000
    STACK, DONE = 0x47008000, 0x4700FFF0
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    u.mem_map(0x10000000, 0x200000)
    u.mem_map(0x40000000, 0x08000000)
    u.mem_write(base, rt)
    u.mem_write(DONE, b"\x4e\x71")
    u.mem_write(BANK_PTR, BANK.to_bytes(4, "big"))
    u.mem_write(PART_IDX, b"\x00")
    armed, blink, fl_armed, fl_odub = sym["armed"], sym["blink"], sym["fl_armed"], sym["fl_odub"]

    def trig_addr(t):                                  # thresh.s rec_addr, Part 0, +3
        return BANK + 0x8F382 + 12 * t + 3

    def run(entry, t, a4):
        sp = STACK - 4
        u.mem_write(sp, DONE.to_bytes(4, "big"))
        u.reg_write(UC_M68K_REG_A7, sp)
        u.reg_write(UC_M68K_REG_D3, t)
        u.reg_write(UC_M68K_REG_A4, a4)
        u.emu_start(entry, DONE, count=2000)
        assert u.reg_read(UC_M68K_REG_PC) == DONE
        return (u.reg_read(UC_M68K_REG_A4), u.reg_read(UC_M68K_REG_A0),
                int.from_bytes(u.mem_read(armed + 4 * t, 4), "big"))

    def state(t, fl, arm, trig, off):
        u.mem_write(fl_armed, bytes([(1 << t) if fl == "armed" else 0]))
        u.mem_write(fl_odub, bytes([(1 << t) if fl == "odub" else 0]))
        u.mem_write(armed + 4 * t, (0x8010 if arm else 0).to_bytes(4, "big"))
        u.mem_write(trig_addr(t), bytes([trig]))
        u.mem_write(blink, ((1 << 10) if off else 0).to_bytes(4, "big"))

    def model(t, a4, fl, arm, trig, off, order=("thr", "fl")):
        armed_after = 0x8010 if arm else 0
        for step in order:
            if step == "thr" and arm:
                if trig != 3:
                    armed_after = 0
                elif off:
                    a4 |= 0x10
            if step == "fl":           # overdubbing: a dot; armed and not recording: a ring
                if fl == "odub":
                    a4 = (a4 & 1) | 12
                elif fl == "armed" and not a4 & 2:
                    a4 = (a4 & 1) | 10
        return a4, armed_after

    n = bad = bad_seq = 0
    lost = False
    for t in (0, 5):
        for a4 in range(4):
            for fl in (None, "armed", "odub"):
                for arm in (0, 1):
                    for trig in (3, 1):
                        for off in (0, 1):
                            state(t, fl, arm, trig, off)
                            got = run(sym["hk_status_icon"], t, a4)
                            want = model(t, a4, fl, arm, trig, off)
                            state(t, fl, arm, trig, off)
                            mid = run(sym["blink_gate"], t, a4)
                            seq = run(sym["fl_glyph"], t, mid[0])[:2] + mid[2:]
                            n += 1
                            bad += (got[0], got[2]) != want or got[1] != CACHE
                            bad_seq += got != seq
                            rev = model(t, a4, fl, arm, trig, off, ("fl", "thr"))
                            lost |= rev[0] != want[0] and not 10 <= rev[0] <= 13
    check(bad == 0, f"hk_status_icon matches the model in all {n} states (a0 = the cache on return)")
    check(bad_seq == 0, "hk_status_icon equals blink_gate then fl_glyph, called one after the other")
    check(lost, "the opposite order loses FREE LOOP's mark on a track REC THRESHOLD blinks (why HOOKS calls it last)")

    with standin_track_key():
        recs = DECL["track_key_records"]({RTM, THR, "MORPH"})
    at = sym["hk_track_keys"]
    table = bytes(u.mem_read(at, 0x1A * (len(recs) + 1)))
    resolve = lambda v: v if isinstance(v, int) else sym[v]   # noqa: E731
    decoded = [(table[i * 0x1A], int.from_bytes(table[i * 0x1A + 2:i * 0x1A + 6], "big"),
                int.from_bytes(table[i * 0x1A + 6:i * 0x1A + 10], "big")) for i in range(len(recs))]
    check(decoded == [(c, resolve(p), resolve(r)) for c, p, r in recs],
          f"the [TRACK]-layer table: {len(recs)} records, YES/NO -> rtm_dots/rtm_trel (REC_TRIG_MUTE standing in), UP/DOWN -> MORPH")
    check(all(not any(table[i * 0x1A + 10:i * 0x1A + 0x1A]) and table[i * 0x1A + 1] == 0
              for i in range(len(recs))) and table[len(recs) * 0x1A] == 0xFF,
          "each record's padding is zero and stock's terminator follows")


def _link_units(work, keys, units, defs=()):
    """Assemble (key, Linked) units with each one's remix.inc and link them as
    the build places them: ROM units floating together in a free cave
    (0x400d7000 here), each pinned ROM unit at its cave_addr, and the DRAM
    units as one runtime at 0x41000000, each part seeing the others' symbols.
    `defs` are extra (name, value) link-time symbols. Returns ([(address,
    bytes)], symbols)."""
    def ld(name, at, objs, just=()):
        elf = work / f"{name}.elf"
        subprocess.run(["m68k-elf-ld", f"-Ttext=0x{at:x}", "--unresolved-symbols=ignore-all",
                        *[f"--defsym={n}=0x{v:x}" for n, v in defs],
                        *[f"--just-symbols={j}" for j in just], "-o", str(elf), *objs],
                       check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(elf), str(work / f"{name}.bin")], check=True)
        return elf, (at, (work / f"{name}.bin").read_bytes())

    groups = {"rom": [], "dram": []}
    pinned = []
    for i, (_k, u) in enumerate(units):
        d = work / f"inc{i}"
        d.mkdir()
        (d / "remix.inc").write_text(u.include(keys, None) if u.include else "")
        obj = work / f"{i}_{u.label}.o"
        uds = [a for n, v in u.defsyms if n not in dict(defs) for a in ("--defsym", f"{n}={v}")]
        subprocess.run(["m68k-elf-as", "-mcpu=54455", "-I", str(d), "-I", str(ROOT), *uds,
                        "-o", str(obj), str(ROOT / u.source)], check=True, capture_output=True)
        if u.cave_addr is not None:
            pinned.append((u, str(obj)))
        else:
            groups["dram" if u.dram else "rom"].append(str(obj))
    segs, elfs = [], []
    if groups["rom"]:
        e, s = ld("rom", 0x400D7000, groups["rom"])
        elfs.append(e)
        segs.append(s)
    for u, obj in pinned:
        e, s = ld(f"pin_{u.label}", u.cave_addr, [obj], just=[str(x) for x in elfs])
        segs.append(s)
        elfs.append(e)
    if groups["dram"]:
        e, s = ld("rt", 0x41000000, groups["dram"], just=[str(x) for x in elfs])
        segs.append(s)
        elfs.append(e)
    sym = {}
    for e in elfs:
        nm = subprocess.check_output(["m68k-elf-nm", str(e)], text=True)
        for line in nm.splitlines():
            f = line.split()
            if len(f) == 3 and f[2] not in sym:
                sym[f[2]] = int(f[0], 16)
    # ROM units reach runtime symbols through their defsyms (`defs` here), as in the build
    return segs, sym


def _load(u, segs):
    for at, data in segs:
        u.mem_write(at, data)


def frames():
    """frame_tail, frame_entry and boot: the participants built with their
    flags (hooks_flags) and HOOKS's chains, run under Unicorn."""
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A7, UC_M68K_REG_PC,
                                    UC_M68K_REG_D0, UC_M68K_REG_A6)
    from unicorn import m68k_const as mc
    keys = {"LOAD METER", "CF METER", "BOOT TRACE", "STORE", "LFO PHASE SMOOTH", "HOOKS"}
    known = registry.modules()
    units = [(k, u) for k in ("LOAD METER", "CF METER", "BOOT TRACE") for u in known[k].linked]
    units += [("STORE", u) for u in schema.apply_select(known["STORE"], keys).linked if u.label == "storepartentry"]
    units += [("HOOKS", DECL["UNIT"])]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-frames-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + \
           [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    for a, n in ((0x10000000, 0x200000), (0x20000000, 0x10000), (0x40000000, 0x08000000),
                 (0x80000000, 0x100000), (0xFC000000, 0x100000)):
        u.mem_map(a, n)
    _load(u, segs)
    u.mem_write(0xFC060004, b"\x04")                     # UART0 USR (a byte): TXRDY, so a note never waits
    u.mem_write(0x4000F938, b"\x4e\x75")                 # the boot's callee: rts
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")   # noqa: E731
    STACK = 0x47008000

    # ---- frame_entry: prologue once, BOOT TRACE's note, LOAD METER's stamp
    u.mem_write(0x4000AAD8, b"\x4e\x71")
    vals = [0x1000 + i for i in range(15)]
    for r, v in zip(regs, vals):
        u.reg_write(r, v)
    u.reg_write(UC_M68K_REG_A7, STACK)
    u.mem_write(0xFC07C00C, (0x12345678).to_bytes(4, "big"))  # DTCN3
    u.emu_start(sym["hk_frame_entry"], 0x4000AAD8, count=20000)
    sp = u.reg_read(UC_M68K_REG_A7)
    saved = [rd(sp + 4 * i) for i in range(15)]
    check(u.reg_read(UC_M68K_REG_PC) == 0x4000AAD8 and sp == STACK - 252 and saved == vals,
          "frame_entry: reaches the body with the prologue's frame, once (sp - 252, d0-a6 saved)")
    check(u.mem_read(sym["seen7"], 1)[0] == 1 and rd(sym["lm_t0"]) == 0x12345678,
          "frame_entry: BOOT TRACE's note 7 sent, LOAD METER's entry stamp taken")

    # ---- frame_tail: each participant, then the epilogue once
    for r in regs:
        u.reg_write(r, 0xDEAD0000)
    u.mem_write(0xFC07C00C, (0x12345678 + 500).to_bytes(4, "big"))
    seq0 = rd(sym["lm_stats"])
    u.emu_start(sym["hk_frame_tail"], sym["hk_frame_tail_rte"], count=200000)
    check(u.reg_read(UC_M68K_REG_PC) == sym["hk_frame_tail_rte"] and u.reg_read(UC_M68K_REG_A7) == STACK
          and [u.reg_read(r) for r in regs] == vals,
          "frame_tail: reaches rte once, with sp and d0-a6 as the interrupt found them")
    # Both meters' windows are past due (their window starts at 0), so each
    # publishes this interrupt and starts a new window at `now`.
    now = 0x12345678 + 500
    check(rd(sym["lm_stats"]) == seq0 + 1 and rd(sym["lm_stats"] + 8) == 500
          and rd(sym["lm_stats"] + 12) == 1 and rd(sym["lm_w0"]) == now,
          "frame_tail: LOAD METER publishes this interrupt (one, 500 counts) and starts its window")
    check(rd(sym["m_seg0"]) == now and rd(sym["m_icnt"]) == 0 and u.mem_read(sym["seen8"], 1)[0] == 1,
          "frame_tail: CF METER closes its segment at the same instant; BOOT TRACE's note 8")

    # ---- boot: BOOT TRACE's note 3, then STORE into the stock call
    DONE = 0x4700FFF0
    u.mem_write(DONE, b"\x4e\x71")
    u.reg_write(UC_M68K_REG_A7, STACK - 4)
    u.mem_write(STACK - 4, DONE.to_bytes(4, "big"))
    trace = []
    from unicorn import UC_HOOK_CODE
    h = u.hook_add(UC_HOOK_CODE, lambda uc, pc, size, _d: trace.append(pc), begin=0x4000F938, end=0x4000F938)
    u.emu_start(sym["hk_boot"], DONE, count=200000)
    u.hook_del(h)
    check(u.reg_read(UC_M68K_REG_PC) == DONE and u.reg_read(UC_M68K_REG_A7) == STACK
          and trace == [0x4000F938],
          "boot: the stock call made once, and the boot resumes after it")
    check(rd(sym["store_part_copy_target"]) == sym["store_part_native_copy"]
          and rd(sym["store_part_init_target"]) == sym["store_part_native_init"],
          "boot: STORE's native Part copy and init targets set")
    del UC_M68K_REG_D0, UC_M68K_REG_A6


def _uc(segs):
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn import m68k_const as mc
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(mc.UC_CPU_M68K_CFV4E)
    for a, n in ((0x10000000, 0x200000), (0x40000000, 0x08000000)):
        u.mem_map(a, n)
    _load(u, segs)
    return u


def _o3_snap(raw, mask):
    """An OCTA-303 key's TUNE raw (64 = C3) on a scale's pitch-class mask: the nearest degree, ties
    downward, folded into C1..C5 (raw 40..88)."""
    st = raw - 64
    for d in range(12):
        if mask >> ((st - d) % 12) & 1:
            st -= d
            break
        if mask >> ((st + d) % 12) & 1:
            st += d
            break
    st = st + 12 if st < -24 else st - 12 if st > 24 else st
    return st + 64


def chromatic():
    """chrom_pitch and chromatic, under Unicorn: on a track a participant owns,
    the bridged path equals that participant alone; on any other track it
    equals SCALE QUANTIZER's handler (after BLACKPYRAMIDS's sanitize)."""
    from unicorn import m68k_const as mc
    known = registry.modules()
    BANK, PARTX = 0x42000000, 0x42000000 + 0x8ED80        # the bank blob; Part 0
    SETTINGS, OCT, UI_TRACK = 0x100B14F0, 0x460D16FC, 0x100B14CC
    STACK, DONE = 0x47008000, 0x4700FFF0
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]

    def link(keys, mods):
        units = [(k, u) for k in mods for u in known[k].linked]
        if "HOOKS" in keys:
            units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]   # none for a codeless bridge
        with tempfile.TemporaryDirectory(prefix="octabam-hooks-chrom-") as td:
            return _link_units(Path(td), keys, units)

    def track(u, t, kind):
        """kind: static, sample, synth (SYNTH.WAV), tb303 (TB303.WAV), sig-tb (OCTA303's), sig-ot (BLACKPYRAMIDS's)."""
        u.mem_write(BANK + 0x8ED80, bytes(0x18B2))
        u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
        u.mem_write(0x100B14CF, b"\x00")
        u.mem_write(PARTX + 0x22 + t, b"\x00" if kind == "static" else b"\x01")
        u.mem_write(PARTX + 0x2CB + t * 5, b"\x00")              # FLEX slot 0 (Part + 0x8f04b + 5t)
        name = {"synth": b"/AUDIO/SYNTH.WAV", "tb303": b"/AUDIO/TB303.WAV"}.get(kind, b"/AUDIO/KICK.WAV")
        u.mem_write(SETTINGS, name + bytes(32))
        sig = {"sig-tb": b"TB\x01", "sig-ot": b"OT\x01"}.get(kind, b"\x00\x00\x00")
        u.mem_write(PARTX + 0x3C + 30 * t, sig)

    def run(u, entry, stop, d2=0, a2=0, stack=()):
        for r in regs:
            u.reg_write(r, 0)
        u.reg_write(regs[2], d2)
        u.reg_write(regs[10], a2)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        sp = STACK - 4 * len(stack)
        u.mem_write(sp, b"".join(v.to_bytes(4, "big") for v in stack))
        u.reg_write(mc.UC_M68K_REG_A7, sp)
        u.emu_start(entry, stop, count=200000)
        return (u.reg_read(mc.UC_M68K_REG_PC), u.reg_read(regs[0]), u.reg_read(regs[1]), u.reg_read(regs[10]),
                u.reg_read(mc.UC_M68K_REG_A7) - sp, int.from_bytes(u.mem_read(OCT, 4), "big"))

    # ---- chrom_pitch: OCTA303 + SCALE QUANTIZER at 0x4004fc58 (jsr: return to DONE)
    both = {"OCTA303", "SCALE QUANTIZER", "HOOKS"}
    segs, sym = link(both, ("OCTA303", "SCALE QUANTIZER"))
    segs1, sym1 = link({"OCTA303"}, ("OCTA303",))
    ub, ua = _uc(segs), _uc(segs1)
    for u in (ub, ua):
        u.mem_write(DONE, b"\x4e\x71")
    n = bad = 0
    for kind in ("static", "sample", "synth", "tb303", "sig-tb"):
        for scale in (0, 1):
            for idx in (0, 7, 12, 24):
                for u in (ub, ua):
                    track(u, 2, kind)
                ub.mem_write(sym["qz_scale"], bytes([scale]))
                got = run(ub, sym["o3_chrom"], DONE, d2=2, a2=idx, stack=(DONE,))
                if kind in ("tb303", "sig-tb"):
                    want = run(ua, sym1["o3_chrom"], DONE, d2=2, a2=idx, stack=(DONE,))
                    if scale and kind == "sig-tb":   # the key snapped to MAJOR on ROOT C, ties downward
                        want = want[:3] + (_o3_snap(want[3], 0xab5),) + want[4:]
                else:
                    track(ub, 2, kind)
                    ub.mem_write(sym["qz_scale"], bytes([scale]))
                    want = run(ub, sym["qz_chrom"], DONE, d2=2, a2=idx, stack=(DONE,))
                n += 1
                if got[3] != want[3] or got[1] != want[1] or got[4] != want[4]:
                    bad += 1
                    if bad <= 3:
                        print(f"      {kind} scale {scale} index {idx}: a2 {got[3]} d0 {got[1]:#x} sp {got[4]}, "
                              f"want {want[3]} {want[1]:#x} {want[4]}")
    check(bad == 0, f"chrom_pitch: {n} cases -- a 303 track (its sample or its signature) as OCTA303 alone, "
                    f"its key snapped to the scale when one is on; every other track (static, sample, synth; "
                    f"scale off and on) as SCALE QUANTIZER's qz_chrom")
    track(ub, 2, "sample")
    ub.mem_write(sym["qz_scale"], b"\x00")
    check(run(ub, sym["o3_chrom"], DONE, d2=2, a2=7, stack=(DONE,))[3] == 5 * 7 + 4,
          "chrom_pitch: a sample track with no scale gets stock's 5 * index + 4")

    # ---- chromatic: BLACKPYRAMIDS_303 + SCALE QUANTIZER at the three sites
    both = {"BLACKPYRAMIDS_303", "SCALE QUANTIZER", "HOOKS"}
    segs, sym = link(both, ("BLACKPYRAMIDS_303", "SCALE QUANTIZER"))
    u = _uc(segs)
    for stop in (0x40045920, 0x4005025C, 0x40044970, 0x40044972, 0x40044988):
        u.mem_write(stop, b"\x4e\x71")
    n = bad = 0
    for kind in ("sig-ot", "sample", "static"):
        for octv in (0, 1, 2, 3):
            for key in (0x21, 0x34):
                # octave keys: the handler's frame, d2 pushed at its entry, the key at 8(sp)
                def octkey(entry):
                    track(u, 2, kind)
                    u.mem_write(UI_TRACK, b"\x02")
                    u.mem_write(OCT, octv.to_bytes(4, "big"))
                    return run(u, entry, 0x40045920, stack=(0, 0, key))
                got = octkey(sym["hk_octkey"])
                if kind == "sig-ot":
                    want = octkey(sym["ot_oct_hook"])
                else:
                    o = 0 if octv > 1 else octv              # ot_chrom_sanitize, then stock's toggle
                    want = got[:5] + (o ^ 1,)
                n += 1
                bad += got[0] != want[0] or got[4] != want[4] or got[5] != want[5]
            # key index: d0 = d1 = the word (sanitized on another track), on at 0x4005025c
            track(u, 2, kind)
            u.mem_write(UI_TRACK, b"\x02")
            u.mem_write(OCT, octv.to_bytes(4, "big"))
            got = run(u, sym["hk_keyidx"], 0x4005025C)
            w = octv if kind == "sig-ot" or octv <= 1 else 0
            n += 1
            bad += got[0] != 0x4005025C or got[1] != w or got[2] != w or got[5] != w
            # the picture: a BLACKPYRAMIDS track its full image (0x40044988, d1 = 1); another, stock's bne
            track(u, 2, kind)
            u.mem_write(UI_TRACK, b"\x02")
            u.mem_write(OCT, octv.to_bytes(4, "big"))
            got = run(u, sym["hk_octdraw"], 0x40044988 if kind == "sig-ot" else 0x40044970)
            n += 1
            bad += got[0] != (0x40044988 if kind == "sig-ot" else 0x40044970) or got[2] != 1 or got[5] != octv
    check(bad == 0, f"chromatic: {n} cases -- a BLACKPYRAMIDS track as its own handlers, every other track "
                    f"BLACKPYRAMIDS's sanitize then SCALE QUANTIZER's, stack and continuations as the sites expect")


SIGS = {"OCTA303": b"TB\x01", "CX OSC": b"CX\x01", "WAVE CF": b"WV\x01", "SAWWW": b"SW\x01"}
TITLES = {"OCTA303": "o3_title", "CX OSC": "fm_name", "WAVE CF": "wc_title", "SAWWW": "sw_title"}


def _machine_units(k):
    m = registry.modules()[k]
    if m.variant is not None and m.settings:        # CX OSC: PLACE=DRAM, its page unit linked
        return m.variant({s.name: s.default for s in m.settings}).get("linked", m.linked)
    return m.linked


def machines(on=("OCTA303", "WAVE CF")):
    """machine_rows, under Unicorn: the machines `on` (row order) built with
    HK_MACHINE_ROWS and their place in the chain (flags_inc), and HOOKS's
    stubs, linked as the platform links them. Every entry is the head's."""
    from unicorn import UC_HOOK_CODE
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    head, n_rows = on[0], 5 + len(on)
    hd = DECL["MACHINES"][head]
    units = [(k, u) for k in on for u in _machine_units(k)]
    units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-mc-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    u = _uc(segs)
    # mc_all_count / mc_all_sigs: every machine's signature, the three bytes then 0, then a 0 long (VARISPEED)
    want = DECL["all_machine_sigs"](keys)
    n = int.from_bytes(u.mem_read(sym["mc_all_count"], 4), "big")
    got = [bytes(u.mem_read(sym["mc_all_sigs"] + 4 * i, 4)) for i in range(n + 1)]
    check(n == len(want) and got == [w + bytes(1) for w in want] + [bytes(4)],
          f"mc_all_sigs of {'+'.join(on)}: {n} = {[g[:2].decode() for g in got[:n]]}")
    u.mem_map(0x80000000, 0x100000)
    # CX OSC's machine change (ml_reset) reads stock's page descriptors: the user's image
    # under the linked code when it is here, else those commits are not run
    raw = ROOT / "out/raw/section_3_MAIN_OS.bin"
    if raw.exists():
        u.mem_write(BASE_IMG, raw.read_bytes())
        _load(u, segs)
    BANK, PARTX, LIST = 0x42000000, 0x42000000 + 0x8ED80, 0x460E7386
    STACK, DONE = 0x47008000, 0x4700FFF0
    FMT, DRAW = 0x4700F000, 0x4700F100
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    wr = lambda a, v: u.mem_write(a, v.to_bytes(4, "big"))                       # noqa: E731
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")                      # noqa: E731
    for stop in (DONE, 0x400786A2, 0x400786D4, 0x400786FC, 0x400334DE, 0x40079822, 0x4007989C):
        u.mem_write(stop, b"\x4e\x71")
    u.mem_write(FMT, bytes.fromhex("202f0004" "06800000" "1000" "4e75"))       # d0 = 4(sp) + 0x1000; rts
    u.mem_write(DRAW, b"\x4e\x75")
    drawn = []
    u.hook_add(UC_HOOK_CODE, lambda uc, pc, size, _d: drawn.append(
        [int.from_bytes(uc.mem_read(uc.reg_read(mc.UC_M68K_REG_A7) + 4 + 4 * i, 4), "big") for i in range(6)]),
        begin=DRAW, end=DRAW)
    sigs = {"static": bytes(3), "flex": bytes(3), **{k: SIGS[k] for k in on}}

    def track(t, kind):
        u.mem_write(PARTX, bytes(0x18B2))
        wr(0x46C82456, BANK)
        u.mem_write(0x100B14CF, b"\x00")
        u.mem_write(PARTX + 0x22 + t, b"\x00" if kind == "static" else b"\x01")
        u.mem_write(PARTX + 0x3C + 30 * t, sigs[kind])

    def run(entry, stop, r=None, stack=()):
        for x in regs:
            u.reg_write(x, 0)
        for i, v in (r or {}).items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        sp = STACK - 4 * len(stack)
        u.mem_write(sp, b"".join(v.to_bytes(4, "big") for v in stack))
        u.reg_write(mc.UC_M68K_REG_A7, sp)
        u.emu_start(entry, stop, count=400000)
        return u.reg_read(mc.UC_M68K_REG_PC), u.reg_read(regs[0]), u.reg_read(mc.UC_M68K_REG_A7) - sp

    name = " + ".join(on)
    kinds = {"static": 0, "flex": 1, **{k: 5 + i for i, k in enumerate(on)}}
    got = {}
    for kind in kinds:
        track(3, kind)
        got[kind] = run(sym[hd["TYPE"]], DONE, {0: 0 if kind == "static" else 1, 8: PARTX + 0x22 + 3},
                        stack=(DONE,))[1]
    check(got == kinds, f"[{name}] {hd['TYPE']}: static 0, FLEX 1, each machine its row ({got})")

    n = bad = 0
    for top in range(n_rows - 5):
        for d2 in range(6):
            wr(LIST, top)
            wr(LIST + 16, n_rows)
            drawn.clear()
            pc, _d0, dsp = run(sym["hk_mc_name"], 0x400786A2, {2: d2, 3: FMT, 4: 0x4444, 7: DRAW, 10: 0x30})
            row = top + d2
            want = [[0x400BA876, 0x4444, 5, 0x31, 0xFFFFFFFF, 0x1000 + row]] if row < n_rows else []
            n += 1
            bad += pc != 0x400786A2 or dsp != 0 or drawn != want
            for kind, typ in kinds.items():
                track(2, kind)
                pc = run(sym["hk_mc_box"], 0x400786D4 if typ == row else 0x400786FC,
                         {2: d2, 8: PARTX + 0x22 + 2})[0]
                n += 1
                bad += pc != (0x400786D4 if typ == row else 0x400786FC)
    check(bad == 0, f"[{name}] hk_mc_name / hk_mc_box: {n} cases -- row top + d2's name on screen row d2, "
                    f"none past row {n_rows - 1}; the box on the screen row of the track's machine")

    rows = (1,) + tuple(range(5, n_rows))
    out = {r: run(sym[hd["NAME"]], 0x400334DE if r < 5 else DONE, stack=(DONE, r))[:2] for r in rows}
    want = {5 + i: (DONE, sym[TITLES[k]]) for i, k in enumerate(on)}
    check(out[1][0] == 0x400334DE and all(out[r] == want[r] for r in want),
          f"[{name}] {hd['NAME']}: rows 5.. each machine's name through the chain, stock rows to stock")

    names = sym[{"OCTA303": "o3_src_names"}[head]]
    check([rd(names + 4 * r) for r in range(5, n_rows)] == [sym[TITLES[k]] for k in on],
          f"[{name}] the head's SRC SETUP name table: each machine's name on its row")

    res = {}
    if "CX OSC" in on and not raw.exists():
        print(f"  [SKIP] [{name}] {hd['MAIN_COMMIT']}: no out/raw/section_3_MAIN_OS.bin for CX OSC's machine change")
        return
    for row in rows:
        for start in kinds:
            if start == "static":
                continue
            track(4, start)
            pc = run(sym[hd["MAIN_COMMIT"]], 0x40079822, {0: 0, 1: 4, 4: row, 8: PARTX + 0x22 + 4,
                                                         9: BANK})[0]
            res[(row, start)] = (pc, u.mem_read(PARTX + 0x22 + 4, 1)[0], bytes(u.mem_read(PARTX + 0x3C + 120, 3)),
                                 bytes(u.mem_read(0x100A4ECE + 0x3C + 120, 3)))
    want = {1: (1, bytes(3)), **{5 + i: (1, SIGS[k]) for i, k in enumerate(on)}}
    bad = {k: v for k, v in res.items() if not (v[0] == 0x40079822 and (v[1], v[2]) == want[k[0]]
                                                 and v[3] == want[k[0]][1])}
    check(not bad, f"[{name}] {hd['MAIN_COMMIT']}: each machine's row signs its signature, FLEX none; the Part "
                   f"and its shadow, from every starting machine{f' ({bad})' if bad else ''}")


def machine_ui(on):
    """machine_ui, under Unicorn: the side column's tab letter and the [TRACK]
    double-tap's focus, for the machines `on` (row order), linked as the
    platform links them. A signed track pushes its machine's glyph and gives
    its row; STATIC, FLEX and a MASTER-less FLEX keep stock's."""
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    units = [(k, u) for k in on for u in _machine_units(k)]
    units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-mu-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    BANK, PARTX = 0x42000000, 0x42000000 + 0x8ED80
    STACK, FP, A2, D3 = 0x47008000, 0x47009000, 0x30, 0x4444
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")                      # noqa: E731
    stock = [0x50000000 + i for i in range(6)]                                  # the drawer's glyph table at fp-24
    u.mem_write(FP - 24, b"".join(v.to_bytes(4, "big") for v in stock))
    u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
    sigs = {"static": bytes(3), "flex": bytes(3), "other": b"ZZ\x01", **{k: SIGS[k] for k in SIGS}}

    def track(t, kind):
        u.mem_write(PARTX, bytes(0x18B2))
        u.mem_write(0x80000003, b"\x00")
        u.mem_write(0x100B14CF, b"\x00")
        u.mem_write(PARTX + 0x22 + t, b"\x00" if kind == "static" else b"\x01")
        u.mem_write(PARTX + 0x3C + 30 * t, sigs[kind])

    def run(entry, stop, r):
        for x in regs:
            u.reg_write(x, 0)
        for i, v in r.items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(mc.UC_M68K_REG_A6, FP)
        u.reg_write(mc.UC_M68K_REG_A7, STACK)
        u.emu_start(entry, stop, count=100000)
        return u.reg_read(mc.UC_M68K_REG_PC), u.reg_read(mc.UC_M68K_REG_A7)

    name = " + ".join(on)
    kinds = ("static", "flex", "other", *SIGS)
    bad = []
    for t in (0, 3, 7):
        for kind in kinds:
            track(t, kind)
            typ = 0 if kind == "static" else 1
            pc, sp = run(sym["hk_mu_glyph"], 0x4004013C, {3: D3, 4: t, 10: A2, 12: typ})
            args = [rd(sp + 4 * i) for i in range(4)]
            if kind in on:
                rec = args[0]
                ink = [rd(rd(rec + 12) + 4 * i) for i in range(3)]
                c = DECL["MACHINE_GLYPHS"][kind]
                ok = ([rd(rec + 4 * i) for i in (0, 1, 2, 4, 5)] == [3, 4, 1, 0x400C51AE, 3]
                      and ink == [x << 28 for x in c])
            else:
                ok = args[0] == stock[typ]
            if pc != 0x4004013C or sp != STACK - 16 or args[1:] != [0x400BF10A, D3, A2 + 1] or not ok:
                bad.append((t, kind, hex(pc), [hex(a) for a in args]))
    check(not bad, f"[{name}] hk_mu_glyph: each machine's track its own letter, every other track stock's, "
                   f"stock's three arguments below it{f' ({bad})' if bad else ''}")

    rows = {k: 5 + i for i, k in enumerate(on)}
    # stock's own test follows at 0x400788ca: a stand-in `blt.s` past `moveq #1,d3` (d3 = 0: the machine list)
    u.mem_write(0x400788CA, bytes.fromhex("6d02" "7601" "4e71"))
    bad = []
    for kind in kinds:
        track(2, kind)
        typ = 0 if kind == "static" else 1
        u.mem_write(PARTX + 0x22 + 2, bytes([typ]))
        pc, _sp = run(sym["hk_mu_level"], 0x400788CE, {8: PARTX + 0x22 + 2})
        d0, d2 = u.reg_read(regs[0]), u.reg_read(regs[2])
        want = rows.get(kind, typ)
        lt = u.reg_read(regs[3]) == 0
        if pc != 0x400788CE or d0 != want or d2 != 1 or lt != (want > 1):
            bad.append((kind, hex(pc), d0, d2, lt))
    check(not bad, f"[{name}] hk_mu_level: a machine's track its row (the machine list), STATIC and FLEX "
                   f"stock's{f' ({bad})' if bad else ''}")


def setup_edit(on):
    """setup_edit, under Unicorn: SRC SETUP's editor for the machines `on` (row order), linked as the
    platform links them. Every row on every kind of track: an added machine's row edits FLEX's bytes on
    that machine's track only, a machine's track takes no other row's edits, and a stock row on a stock
    machine's track goes to stock's editor as before. 0x4003a536 stores (d0 = 6 * the machine whose
    bytes are edited), 0x4003a624 leaves without a write."""
    from unicorn import UC_HOOK_CODE
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    units = [(k, u) for k in on for u in _machine_units(k)]
    units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-se-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    BANK, STACK, EDIT, OUT = 0x42000000, 0x47008000, 0x4003A536, 0x4003A624
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
    for at in (EDIT, OUT):
        u.mem_write(at, b"\x4e\x71")
        u.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=at, end=at)
    tracks = {"static": (0, bytes(3), 0), "flex": (1, bytes(3), 1), "neighbor": (3, bytes(3), 3),
              **{k: (1, SIGS[k], 5 + i) for i, k in enumerate(on)}}
    bad, n = [], 0
    for part in (0, 3):
        px = BANK + 0x8ED80 + 6322 * part
        for t in (0, 3, 7):
            for kind, (stored, sig, own) in tracks.items():
                u.mem_write(0x80000003, bytes([part]))
                u.mem_write(0x100B14CF, bytes([part]))
                u.mem_write(px, bytes(0x18B2))
                u.mem_write(px + 0x22 + t, bytes([stored]))
                u.mem_write(px + 0x3C + 30 * t, sig)
                for row in range(5 + len(on)):
                    r = {2: row, 3: 0x3333, 4: t, 5: part, 11: 2, 13: 0x47009000}
                    for i, x in enumerate(regs):
                        u.reg_write(x, r.get(i, 0))
                    u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
                    u.reg_write(mc.UC_M68K_REG_A7, STACK)
                    u.emu_start(sym["hk_setup_edit6"], 0, count=100000)
                    pc, d0 = u.reg_read(mc.UC_M68K_REG_PC), u.reg_read(regs[0])
                    kept = all(u.reg_read(regs[i]) == r[i] for i in (3, 4, 5, 11, 13))
                    edits = row == own or (row < 5 and own < 5)
                    ok = pc == (EDIT if edits else OUT) and (not edits or d0 == 6 * (row if row < 5 else 1))
                    n += 1
                    if not ok or not kept or u.reg_read(mc.UC_M68K_REG_A7) != STACK:
                        bad.append((part, t, kind, row, hex(pc), d0, kept))
    check(not bad, f"[{' + '.join(on)}] hk_setup_edit6: {n} cases -- a machine's row edits its own track only, a "
                   f"machine's track no other row, stock rows on stock tracks stock's{f' ({bad[:6]})' if bad else ''}")


def clyps_after(on):
    """The machines' limits with loads waiting in CLYPS, under Unicorn: each machine's admit routine
    (the count its list pick and HOOKS' paste guard use) against a stand-in cl_mc_after that answers
    from a table, for the Part' it is asked about and -1 for any other. A pick is refused when the
    Part now or the Part once the loads land goes past the limit; a load waiting for the picked
    track replaces the pick, so the Part now alone decides."""
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    BANK, PARTX, STUB, TABLE, KEY = 0x42000000, 0x42000000 + 0x8ED80, 0x4700E000, 0x4700E100, 0x4700E0F0
    units = [(k, u) for k in on for u in _machine_units(k)]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-cla-") as td:
        segs, sym = _link_units(Path(td), keys, units, defs=(("cl_mc_after", STUB),))
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    # cmpa.l (KEY).l,a0; bne.s other; move.l a1,-(sp); lea TABLE,a1; move.l (a1,d0.l*4),d0;
    # movea.l (sp)+,a1; rts; other: moveq #-1,d0; rts  (KEY: the Part' the loads land in)
    u.mem_write(STUB, bytes.fromhex("b1f9" + f"{KEY:08x}" + "6610" "2f09" "43f9" + f"{TABLE:08x}"
                                    + "2031" "0c00" "225f" "4e75" "70ff" "4e75"))
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    STACK, DONE, SIGP = 0x47008000, 0x4700FFF0, 0x4700F800
    u.mem_write(DONE, b"\x4e\x71")
    admit = {"OCTA303": "o3_admit", "WAVE CF": "wc_admit", "CX OSC": "fm_admit", "SAWWW": "sw_admit"}
    limit = 6 if on == ("CX OSC",) else 2
    kinds = (on if limit == 2 else ("CX OSC",))

    def ask(now, wait, track, sig, key=PARTX):
        u.mem_write(KEY, key.to_bytes(4, "big"))
        u.mem_write(PARTX, bytes(0x18B2))
        u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
        for t, k in now.items():
            u.mem_write(PARTX + 0x22 + t, b"\x01")
            u.mem_write(PARTX + 0x3C + 30 * t, SIGS[k])
        u.mem_write(TABLE, b"".join(
            (0 if wait.get(t) == "FLEX" else int.from_bytes(SIGS[wait[t]] + bytes(1), "big") if t in wait
             else 0xFFFFFFFF).to_bytes(4, "big") for t in range(8)))
        u.mem_write(SIGP, SIGS[sig])
        for x in regs:
            u.reg_write(x, 0)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(regs[0], track)
        u.reg_write(regs[8], PARTX)
        u.reg_write(regs[9], SIGP)
        u.reg_write(mc.UC_M68K_REG_A7, STACK - 4)
        u.mem_write(STACK - 4, DONE.to_bytes(4, "big"))
        u.emu_start(sym[admit[sig]], DONE, count=200000)
        return u.reg_read(regs[0]) != 0

    a, b = kinds[0], kinds[-1]           # the pick is a's; b waits beside it (another kind with all three)
    full = {t: a for t in range(limit - 1)}             # one short of the limit now
    w1, w2 = limit - 1, limit                       # two tracks past the Part now; the pick is T8
    cases = [
        ("the Part now at the limit, a FULL load of FLEX waiting on one of them", {**full, w1: b},
         {w1: "FLEX"}, 7, a, True),
        ("one short now, two machines waiting on other tracks", full, {w1: a, w2: b}, 7, a, True),
        ("the same, the pick on a track a machine load waits for", full, {w1: a, w2: b}, w1, a, False),
        ("one short now, a FULL load of FLEX waiting on another track", full, {w1: "FLEX"}, 7, a, False),
        ("one short now, no load waiting", full, {}, 7, a, False),
    ]
    bad = [(what, refused) for what, now, wait, t, sig, want in cases
           if (refused := ask(now, wait, t, sig)) != want]
    other = ask(full, {w1: a, w2: b}, 7, a, key=PARTX + 6322)
    if other:
        bad.append(("loads waiting for another Part' do not count", other))
    check(not bad, f"[{'+'.join(on)}] admit with CLYPS loads waiting: the Part now and once they land, "
                   f"limit {limit}{f' ({bad})' if bad else ''}")


def admit_part(on):
    """mc_admit_part, under Unicorn: HOOKS' whole-Part admit check exported for a module that
    builds a Part' of its own (CLYPS: a scratch copy with its waiting loads applied). Asked of a
    Part' outside the bank, it answers as the machines' admit routines do for each signed FLEX
    track beside the other seven: 0 at the limit, the refusing message past it, and every other
    register kept. On with any machine that has an admit routine, CX OSC alone included."""
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    check(DECL["admit_part"](keys), f"[{'+'.join(on)}] hk_admit_part on")
    BANK, SCRATCH, STUB = 0x42000000, 0x45000000, 0x4700E000
    units = [(k, u) for k in on for u in _machine_units(k)]
    units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-map-") as td:
        segs, sym = _link_units(Path(td), keys, units, defs=(("cl_mc_after", STUB),))
    if "mc_admit_part" not in sym:
        check(False, f"[{'+'.join(on)}] mc_admit_part exported")
        return
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    u.mem_write(STUB, bytes.fromhex("70ff" "4e75"))      # cl_mc_after: no load waits for this Part'
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    STACK, DONE = 0x47008000, 0x4700FFF0
    u.mem_write(DONE, b"\x4e\x71")
    seeds = [0x11110000 + i for i in range(15)]

    def ask(tracks):
        """tracks: {track: machine key, "FLEX" or "static"} -> (d0, every other register kept)."""
        u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
        u.mem_write(SCRATCH, bytes(0x18B2))
        for t, k in tracks.items():
            u.mem_write(SCRATCH + 0x22 + t, b"\x00" if k == "static" else b"\x01")
            u.mem_write(SCRATCH + 0x3C + 30 * t, SIGS.get(k, bytes(3)))
        for x, v in zip(regs, seeds):
            u.reg_write(x, v)
        u.reg_write(regs[8], SCRATCH)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(mc.UC_M68K_REG_A7, STACK - 4)
        u.mem_write(STACK - 4, DONE.to_bytes(4, "big"))
        u.emu_start(sym["mc_admit_part"], DONE, count=400000)
        kept = all(u.reg_read(x) == (SCRATCH if i == 8 else v)
                   for i, (x, v) in enumerate(zip(regs, seeds)) if i)
        return u.reg_read(regs[0]), kept and u.reg_read(mc.UC_M68K_REG_A7) == STACK

    if on == ("CX OSC",):
        a = b = "CX OSC"
        limit = 6
    else:
        a, b = on[0], on[1] if len(on) > 1 and on[1] != "CX OSC" else on[0]
        limit = 2
    at = {t: (a if t % 2 == 0 else b) for t in range(limit)}
    cases = [
        ("an empty Part", {}, False),
        ("FLEX and static tracks only", {0: "FLEX", 1: "static", 2: "FLEX"}, False),
        (f"{limit} machines (the limit)", at, False),
        (f"{limit} machines, FLEX and static beside", {**at, 6: "FLEX", 7: "static"}, False),
        (f"{limit + 1} machines (past the limit)", {**at, 7: a}, True),
        (f"{limit + 1} machines, the last on T1", {**{t + 1: k for t, k in at.items()}, 0: b}, True),
    ]
    bad = []
    for what, tracks, want in cases:
        d0, kept = ask(tracks)
        if (d0 != 0) != want or not kept:
            bad.append((what, hex(d0), "registers kept" if kept else "REGISTERS CHANGED"))
    check(not bad, f"[{'+'.join(on)}] mc_admit_part on a scratch Part': 0 at the limit, the message past it, "
                   f"every other register kept{f' ({bad})' if bad else ''}")

    def ask_track(tracks, t):
        """mc_admit_track: tracks as ask(), track t asked with its own signature's place -> (d0, registers kept)."""
        ask({})
        for k, v in tracks.items():
            u.mem_write(SCRATCH + 0x22 + k, b"\x00" if v == "static" else b"\x01")
            u.mem_write(SCRATCH + 0x3C + 30 * k, SIGS.get(v, bytes(3)))
        sigp = SCRATCH + 0x3C + 30 * t
        for x, v in zip(regs, seeds):
            u.reg_write(x, v)
        u.reg_write(regs[0], t)
        u.reg_write(regs[8], SCRATCH)
        u.reg_write(regs[9], sigp)
        u.reg_write(mc.UC_M68K_REG_A7, STACK - 4)
        u.mem_write(STACK - 4, DONE.to_bytes(4, "big"))
        u.emu_start(sym["mc_admit_track"], DONE, count=400000)
        kept = all(u.reg_read(x) == {8: SCRATCH, 9: sigp}.get(i, v)
                   for i, (x, v) in enumerate(zip(regs, seeds)) if i)
        return u.reg_read(regs[0]), kept and u.reg_read(mc.UC_M68K_REG_A7) == STACK

    tcases = [(f"the track at the limit", at, limit - 1, False),
              (f"a track past the limit", {**at, 7: a}, 7, True),
              ("a FLEX track beside a full Part", {**at, 7: "FLEX"}, 7, False)]
    if "CX OSC" in on and on != ("CX OSC",):
        o = [k for k in on if k != "CX OSC"]
        full = {0: o[0], 1: o[-1]}
        tcases.append(("CX OSC beside two other machines: CX OSC's own question (as its list pick)",
                       {**full, 2: "CX OSC"}, 2, False))
        d0, _k = ask({**full, 2: "CX OSC"})
        check(d0 != 0, f"[{'+'.join(on)}] mc_admit_part on that Part: refused (stricter than the lists)")
    tbad = []
    for what, tracks, t, want in tcases:
        d0, kept = ask_track(tracks, t)
        if (d0 != 0) != want or not kept:
            tbad.append((what, hex(d0), "registers kept" if kept else "REGISTERS CHANGED"))
    check(not tbad, f"[{'+'.join(on)}] mc_admit_track: the track beside the other seven, as a list pick or a "
                    f"track paste asks; every other register kept{f' ({tbad})' if tbad else ''}")


def page_paste(on):
    """The SRC page's copy and paste (paste_guard), under Unicorn, with the machines `on` and HOOKS linked
    as the build links them (MACHINES and its real clients when MACHINES is in `on`). The copy keeps a FLEX
    track's signature in bytes 12..14 (zeros for another machine). The paste carries the page's machine: a
    FLEX page of OCTA303, WAVE CF or SAWWW (a MACHINES client beside MACHINES) makes the track that machine
    and another page unmakes it, in the Part and its battery copy, before the store; one past the limit is
    refused (the refusing machine's message, stock's "nothing stored" exit, both copies unchanged); CX OSC's page carries no
    machine. Every register the store reads is kept."""
    from unicorn import UC_HOOK_CODE
    from unicorn import m68k_const as mc
    keys = set(on) | {"HOOKS"}
    if not DECL["bridged"](keys).count("paste_guard"):
        check(False, f"[{'+'.join(on)}] paste_guard on")
        return
    BANK, STUB, CLIP, MSG = 0x42000000, 0x4700E000, 0x4700C000, 0x4700E800
    PARTX, SRAM = BANK + 0x8ED80, 0x100A4ECE
    COPIED, STORED, NONE, NOTIFY = 0x400263D4, 0x40027EA2, 0x40028F2E, 0x4005A2B8
    UNDO = 0x460BF218
    KEY_ON = {"hk_pg_undo_clear": 0x4005CC0E, "hk_pg_undo_paste": 0x4005DF6E}      # the key goes on: stock's beq there
    # ... to the undone toast (d0 != 0) or on to clear / paste (d0 = 0)
    KEY_GO = {"hk_pg_undo_clear": (0x4005CC10, 0x4005CC1E), "hk_pg_undo_paste": (0x4005DF70, 0x4005DF7C)}
    KEY_END = {"hk_pg_undo_clear": 0x4005DF2A, "hk_pg_undo_paste": 0x4005DFE8}     # the key's end, no toast after
    FLEX_DEFS = bytes(range(0x60, 0x6C))
    units = [(k, x) for k in on if k != "MACHINES" for x in _machine_units(k)]
    if "MACHINES" in on:
        units += [("MACHINES", x) for x in _machine_units("MACHINES")]
    units += [("HOOKS", hu) for hu in DECL["select"](keys)["linked"]]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-pg-") as td:
        segs, sym = _link_units(Path(td), keys, units, defs=(("cl_mc_after", STUB),))
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    u.mem_write(STUB, bytes.fromhex("70ff" "4e75"))                  # cl_mc_after: no load waits
    # NOTIFY(message, time): the message kept at MSG
    u.mem_write(NOTIFY, bytes.fromhex("202f0004" "23c0" + f"{MSG:08x}" + "4e75"))
    for a in (0x4005213C, 0x4007E940):
        u.mem_write(a, b"\x4e\x75")
    hits = []

    def stop(uc, addr, _size, _data):
        hits.append(addr)
        uc.emu_stop()
    for a in (COPIED, STORED, NONE, *KEY_END.values(), *(x for v in KEY_GO.values() for x in v)):
        u.mem_write(a, b"\x4e\x71")
        u.hook_add(UC_HOOK_CODE, stop, begin=a, end=a)
    u.mem_write(KEY_ON["hk_pg_undo_clear"], bytes.fromhex("670e"))              # stock's beq.s 0x4005cc1e
    u.mem_write(KEY_ON["hk_pg_undo_paste"], bytes.fromhex("670c"))              # stock's beq.s 0x4005df7c
    u.mem_write(0x400D320C, FLEX_DEFS)
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    STACK = 0x47008000
    rb = lambda a, n=1: bytes(u.mem_read(a, n))                       # noqa: E731
    msg = lambda: bytes(u.mem_read(int.from_bytes(u.mem_read(MSG, 4), "big"), 16)).split(b"\0")[0] \
        if int.from_bytes(u.mem_read(MSG, 4), "big") else None       # noqa: E731
    mc_sigs = {}
    if "MACHINES" in on:
        mc_sigs = {c[0]: c[2] for c in runpy.run_path(str(ROOT / "modules/machines/manifest.py"))["present"](keys)}
    sigs = {**SIGS, **mc_sigs}

    def part(tracks):
        for a in (PARTX, SRAM):
            u.mem_write(a, bytes(0x18B2))
        u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
        u.mem_write(0x100B14CF, b"\x00")
        u.mem_write(MSG, bytes(4))
        for t, k in tracks.items():
            for a in (PARTX, SRAM):
                u.mem_write(a + 0x22 + t, b"\x00" if k == "static" else b"\x01")
                u.mem_write(a + 0x3C + 30 * t, sigs.get(k, bytes(3)))

    def go(entry, r):
        hits.clear()
        seeds = {i: 0x01010101 * (i + 1) for i in range(15)}
        seeds.update(r)
        for i, v in seeds.items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(mc.UC_M68K_REG_A7, STACK)
        u.emu_start(entry, 0, count=2000000)
        x = [u.reg_read(q) for q in regs]
        return (hits[0] if hits else None), x, seeds, u.reg_read(mc.UC_M68K_REG_A7) == STACK

    # the copy: d4 = the Part * 6322, d3 = the track, a2 = the buffer
    bad = []
    for what, tracks, t, want in (("a WAVE CF track", {3: "WAVE CF"}, 3, sigs["WAVE CF"]),
                                  ("a FLEX track", {3: "FLEX"}, 3, bytes(3)),
                                  ("a STATIC track with bytes there", {3: "static"}, 3, bytes(3))):
        part(tracks)
        if tracks[t] == "static":
            u.mem_write(PARTX + 0x3C + 90, b"WV\x01")
        u.mem_write(CLIP, bytes(range(12)) + b"\xaa\xbb\xcc" + bytes(3) + b"\x07" + (b"\x00" if tracks[t] == "static" else b"\x01"))
        pc, x, seeds, sp = go(sym["hk_pg_copy"], {3: t, 4: 0, 10: CLIP})
        kept = all(x[i] == seeds[i] for i in range(2, 15) if i not in (8, 9))
        if (pc, rb(CLIP + 12, 3), x[0], x[1], kept, sp, rb(CLIP, 12)) != (COPIED, want, 36568, 26, True, True, bytes(range(12))):
            bad.append((what, pc and hex(pc), rb(CLIP + 12, 3), kept))
    check(not bad, f"[{'+'.join(on)}] hk_pg_copy: a FLEX track's signature kept in the page's bytes 12..14, zeros for "
                   f"another machine; the twelve values untouched, the buffer's kind loaded, every other register "
                   f"kept{f' ({bad})' if bad else ''}")

    # the paste: d4 = the Part, d5 = the track, a2 = the clipboard (or the undo buffer)
    carried = [k for k in on if k in ("OCTA303", "WAVE CF", "SAWWW")]
    a, b = carried[0], carried[-1]
    full = {0: a, 1: b}

    # the machine list's change, the oracle for a page that changes the machine: beside MACHINES mc_commit
    # (part, track, row), else the leaving machine's sigwrite (d1 = 0) then the entering one's (d1 = 1)
    DONE = 0x4700F000
    u.mem_write(DONE, b"\x4e\x71")
    u.hook_add(UC_HOOK_CODE, stop, begin=DONE, end=DONE)
    carriers = list(mc_sigs) if mc_sigs else carried
    rows = {k: 5 + i for i, k in enumerate(mc_sigs)}
    sigwrites = dict(DECL["PG_SWITCH"])
    POISON_AMP, POISON_LFO = bytes(range(0x11, 0x1D)), bytes(range(0x21, 0x3F))

    def prep(tracks, t):
        part(tracks)
        u.mem_write(sym["hk_pg_refused"], b"\x00")
        for a in (PARTX, SRAM):                                       # AMP and LFO, and FLEX's own bytes
            u.mem_write(a + 0x11A + 24 * t, POISON_AMP)
            u.mem_write(a + 0x2F2 + 30 * t, POISON_LFO)
            u.mem_write(a + 0x30 + 30 * t, bytes(range(0x70, 0x76)))
            u.mem_write(a + 0x1E0 + 30 * t, bytes(range(0x76, 0x7C)))

    def the_list(was, now, t, machine):
        if mc_sigs:
            row = rows[now] if now else machine           # a stock machine's row is its byte
            u.mem_write(STACK, b"".join(v.to_bytes(4, "big") for v in (DONE, PARTX, t, row)))
            return go(sym["mc_commit"], {})[0] == DONE
        for k, d1 in ((was, 0), (now, 1)):
            if k:
                u.mem_write(STACK, DONE.to_bytes(4, "big"))
                if go(sym[sigwrites[k]], {8: PARTX, 0: t, 1: d1})[0] != DONE:
                    return False
        return True

    def paste(tracks, t, machine, page_sig, values=bytes(range(50, 62)), buf=CLIP):
        prep(tracks, t)
        u.mem_write(buf, values + page_sig + bytes(3) + b"\x05" + bytes([machine]))
        before = rb(PARTX, 0x18B2), rb(SRAM, 0x18B2)
        pc, x, seeds, sp = go(sym["hk_pg_page"], {4: 0, 5: t, 10: buf})
        kept = all(x[i] == seeds[i] for i in range(15) if i not in (3, 6, 7)) and \
            (x[3] & 0xFF, x[6], x[7] & 0xFF) == (machine, machine, 5) if pc == STORED else True
        after = rb(PARTX + 0x3C + 30 * t, 3), rb(SRAM + 0x3C + 30 * t, 3)
        same = (rb(PARTX, 0x18B2), rb(SRAM, 0x18B2)) == before
        flex = [rb(a + 0x30 + 30 * t, 6) + rb(a + 0x1E0 + 30 * t, 6) for a in (PARTX, SRAM)]
        refused = rb(sym["hk_pg_refused"])[0]
        amp_lfo = [(rb(a + 0x11A + 24 * t, 12), rb(a + 0x2F2 + 30 * t, 30)) for a in (PARTX, SRAM)]
        was = tracks.get(t) if tracks.get(t) in carriers else None
        now = next((k for k in carriers if sigs[k] == page_sig), None) if machine == 1 else None
        if pc != STORED:
            listed = True
        elif was == now:                                              # no machine change: AMP and LFO kept
            listed = all(v == (POISON_AMP, POISON_LFO) for v in amp_lfo)
        else:                                                         # a change: exactly the list's
            got = rb(PARTX, 0x18B2), rb(SRAM, 0x18B2)
            prep(tracks, t)
            listed = the_list(was, now, t, machine) and (rb(PARTX, 0x18B2), rb(SRAM, 0x18B2)) == got \
                and all(v != (POISON_AMP, POISON_LFO) for v in amp_lfo)
        return pc, after, same, kept and sp and listed, msg(), flex, refused

    cases = [
        (f"{b}'s page onto a FLEX track beside {a} and {b} (a third)", (full | {4: "FLEX"}, 4, 1, sigs[b]),
         lambda r: r[0] == NONE and r[2] and r[4] is not None),
        (f"{b}'s page onto a FLEX track beside {a}", ({0: a, 4: "FLEX"}, 4, 1, sigs[b]),
         lambda r: r[0] == STORED and r[1] == (sigs[b], sigs[b]) and r[3] and r[4] is None),
        (f"{a}'s page onto {b}'s track, the Part full", (full, 1, 1, sigs[a]),
         lambda r: r[0] == STORED and r[1] == (sigs[a], sigs[a]) and r[3]),
        (f"FLEX's page onto {b}'s track", (full, 1, 1, bytes(3)),
         lambda r: r[0] == STORED and sigs[b] not in r[1] and r[3]),
        (f"STATIC's page onto {b}'s track: FLEX's bytes back (its defaults, or its own values beside MACHINES)",
         (full, 1, 0, bytes(3)),
         lambda r: r[0] == STORED and sigs[b] not in r[1] and r[3]
         and (bool(mc_sigs) or r[5] == [FLEX_DEFS, FLEX_DEFS])),
        (f"{b}'s page as an undo past the limit: refused, the key's guard marked",
         (full | {4: "FLEX"}, 4, 1, sigs[b], bytes(range(50, 62)), UNDO),
         lambda r: r[0] == NONE and r[2] and r[4] is not None and r[6] == 1),
        (f"{b}'s page past the limit from the clipboard: refused, no mark (the key clears the undo)",
         (full | {4: "FLEX"}, 4, 1, sigs[b]),
         lambda r: r[0] == NONE and r[2] and r[6] == 0),
        (f"{b}'s page onto {b}'s track, the Part full", (full, 1, 1, sigs[b]),
         lambda r: r[0] == STORED and r[1] == (sigs[b], sigs[b]) and r[2] and r[3]),
        ("FLEX's page onto a FLEX track", (full | {4: "FLEX"}, 4, 1, bytes(3)),
         lambda r: r[0] == STORED and r[2] and r[3]),
        (f"{b}'s page as STATIC's (another machine's page keeps no signature) onto a STATIC track",
         (full | {4: "static"}, 4, 0, sigs[b]), lambda r: r[0] == STORED and r[2] and r[3]),
    ]
    if "CX OSC" in on:
        cases.append(("CX OSC's page onto a FLEX track: no machine carried", ({0: a, 4: "FLEX"}, 4, 1, SIGS["CX OSC"]),
                      lambda r: r[0] == STORED and r[2] and r[3]))
    bad = []
    for what, args, ok in cases:
        r = paste(*args)
        if not ok(r):
            bad.append((what, r[0] and hex(r[0]), r[1], r[2], r[3], r[4]))
    # the keys' guards: after an undo the store refused, CLEAR / PASTE PAGE end without clearing or pasting
    kbad = []
    for key in ("hk_pg_undo_clear", "hk_pg_undo_paste"):
        for refused, d0 in ((1, 0), (0, 0), (0, 1)):
            u.mem_write(sym["hk_pg_refused"], bytes([refused]))
            pc, x, _seeds, _sp = go(sym[key], {0: d0})
            sp = u.reg_read(mc.UC_M68K_REG_A7) - STACK
            want = (KEY_END[key], 20 - 8 * (key == "hk_pg_undo_clear")) if refused else (KEY_GO[key][d0 == 0], 20)
            if (pc, sp) != want or rb(sym["hk_pg_refused"])[0]:
                kbad.append((key, refused, d0, pc and hex(pc), sp))
    check(not kbad, f"[{'+'.join(on)}] hk_pg_undo_clear / hk_pg_undo_paste: a refused undo ends the key where its "
                    f"own toast would (no clear, no paste instead, the mark cleared); else the key goes on with the "
                    f"undo's answer tested{f' ({kbad})' if kbad else ''}")
    check(not bad, f"[{'+'.join(on)}] hk_pg_page: {len(cases)} cases -- a page carries its machine into both copies, "
                   f"past the limit it is refused with the machines' message and nothing changes, another page unsigns the "
                   f"track, the same machine changes nothing; a change leaves both copies exactly as the machine "
                   f"list's change does (AMP and LFO reset), no change keeps AMP and LFO; every register the store "
                   f"reads is kept"
                   f"{f' ({bad})' if bad else ''}")


def free_loop():
    """rec_gate (codeless), under Unicorn: FREE LOOP built with HK_REC_GATE
    (its select) and REC_TRIG_MUTE, linked as the platform links them. The
    recorder-trig test is an AND of the two. The icon drawer is FREE LOOP's
    alone: its states 10..13, stock's 3, nothing else."""
    from unicorn import m68k_const as mc
    from remix.schema import apply_select
    known = registry.modules()
    keys = {"FREE LOOP", "REC_TRIG_MUTE", "STORE", "HOOKS"}
    units = [(k, u) for k in ("FREE LOOP", "REC_TRIG_MUTE") for u in apply_select(known[k], keys).linked]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-fl-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    STACK, NO_TRIG, TRIG = 0x47008000, 0x4009DA16, 0x4009D9AE
    GO, BLIT, SKIP = 0x4004C012, 0x4004C024, 0x4004C02A
    for stop in (NO_TRIG, TRIG, GO, BLIT, SKIP):
        u.mem_write(stop, b"\x4e\x71")
    mask = sym.get("RTM_MASK", 0x400D7C3A)
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]

    def run(entry, stops, r):
        for x in regs:
            u.reg_write(x, 0)
        for i, v in r.items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(mc.UC_M68K_REG_A7, STACK)
        pc = None
        for stop in stops:          # unicorn stops at one address: try each until one is reached
            try:
                u.emu_start(entry, stop, count=200000)
            except Exception:
                return None, None
            pc = u.reg_read(mc.UC_M68K_REG_PC)
            if pc == stop:
                break
        return pc, u.reg_read(regs[3])

    bad = n = 0
    for role in (0, 1):                     # OFF; GRID, not armed: FREE LOOP holds its trig back
        for muted in (0, 1):
            for d3 in (0, 0x5000):
                u.mem_write(sym["fl_cfg"], bytes(1098))
                u.mem_write(sym["fl_st"], bytes(176))
                u.mem_write(sym["fl_cfg"] + 2, bytes([role]))                # track 2's ROLE
                u.mem_write(mask, bytes([0x04 if muted else 0]))             # track 2 muted
                want = TRIG if d3 and not role and not muted else NO_TRIG
                pc, _ = run(sym["fl_gate_stub"], (want, NO_TRIG if want == TRIG else TRIG), {3: d3, 7: 2})
                n += 1
                bad += pc != want or u.reg_read(regs[2]) != 0x91A
    check(bad == 0, f"rec_gate: {n} cases -- a recorder trig fires only when FREE LOOP's role lets it and "
                    f"REC_TRIG_MUTE has not muted the track; d2 = 0x91a on both exits")
    bad = n = 0
    descs = {10: sym["fl_ring_stop"], 11: sym["fl_ring_play"], 12: sym["fl_dot_stop"], 13: sym["fl_dot_play"]}
    for state in (0, 1, 3, 8, 9, 10, 11, 12, 13, 14):
        want = GO if state == 3 else BLIT if state in descs else SKIP
        pc, _ = run(sym["fl_draw"], (want,) + tuple(x for x in (GO, BLIT, SKIP) if x != want), {12: state})
        drawn = int.from_bytes(u.mem_read(u.reg_read(mc.UC_M68K_REG_A7), 4), "big") if pc == BLIT else None
        n += 1
        bad += pc != want or (pc == BLIT and descs[state] is not None and drawn != descs[state])
    check(bad == 0, f"fl_draw: {n} states -- 3 stock's, 10..13 FREE LOOP's marks, any other (8 / 9 included: "
                    f"REC_TRIG_MUTE's dots are at the tab letter now) nothing drawn")


def ui_tick():
    """ui_tick (codeless), under Unicorn: FREE LOOP built with HK_UI_TICK (its
    select) and RELOAD_FROM_PROJECT, linked as the platform links them. Entered
    as at 0x40056c28: a tick FREE LOOP lets through reaches rl_uitick, which
    reads the toast countdown into d0 and goes on at 0x40056c2e (stock's beq);
    a tick on which FREE LOOP shows a toast returns, as alone. fl_ui_tick is
    stubbed (move.l SHOWN,%d0 ; rts; written once: Unicorn keeps translated
    code, so the case is the data word): the hand-off is what is tested."""
    from unicorn import m68k_const as mc
    from remix.schema import apply_select
    known = registry.modules()
    keys = {FL, RL, "STORE", "HOOKS"}
    units = [(k, u) for k in (FL, RL) for u in apply_select(known[k], keys).linked]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-ui-") as td:
        segs, sym = _link_units(Path(td), keys, units)
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    STACK, RET, ON, TOAST_CD, SHOWN = 0x47008000, 0x47001000, 0x40056C2E, 0x460D1E6C, 0x47002000
    for stop in (RET, ON):
        u.mem_write(stop, b"\x4e\x71")
    u.mem_write(sym["fl_ui_tick"], b"\x20\x39" + SHOWN.to_bytes(4, "big") + b"\x4e\x75")   # move.l SHOWN,%d0 ; rts
    for flag in ("rl_arm", "rl_spn", "rl_post", "rl_lnk"):   # nothing pending: rl_uitick's own path is the read
        u.mem_write(sym[flag], b"\x00")
    bad = n = 0
    for shown in (0, 1):
        for cd in (0, 7):
            u.mem_write(SHOWN, shown.to_bytes(4, "big"))
            u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
            u.mem_write(TOAST_CD, cd.to_bytes(4, "big"))
            u.reg_write(mc.UC_M68K_REG_A7, STACK - 4)
            u.mem_write(STACK - 4, RET.to_bytes(4, "big"))                         # the task loop's return
            u.reg_write(mc.UC_M68K_REG_D0, 0x5A5A5A5A)
            want = RET if shown else ON
            pc = None
            for stop in (want, ON if want == RET else RET):
                try:
                    u.emu_start(sym["fl_ui_stub"], stop, count=20000)
                except Exception:
                    break
                if u.reg_read(mc.UC_M68K_REG_PC) == stop:
                    pc = stop
                    break
            n += 1
            bad += pc != want or (pc == ON and u.reg_read(mc.UC_M68K_REG_D0) != cd)
    rt = b"".join(d for _a, d in segs if _a == 0x41000000)
    jmp = b"\x4e\xf9" + sym["rl_uitick"].to_bytes(4, "big")
    check(jmp in rt[sym["fl_ui_stub"] - 0x41000000:sym["fl_ui_stub"] - 0x41000000 + 0x40],
          "fl_ui_stub (HK_UI_TICK) jumps to rl_uitick at its linked address")
    check(bad == 0, f"ui_tick: {n} cases -- a tick FREE LOOP lets through reaches rl_uitick, d0 = the toast "
                    f"countdown at 0x40056c2e; a tick that showed FREE LOOP's toast returns to the task loop")


def stop_kill():
    """stop_kill (codeless), under Unicorn: ATOMIZER built with HK_STOP_KILL (its
    id_inc) and MODULATION, linked as the platform links them, entered as at
    0x40004d04 for every case of the kill mask, the transport and the track's two
    ids. AtoMizer's FREZ and MIX and MODULATION's MODE marks are each as alone,
    and the exit is the stock test's: 0x40004d0c in the mask, 0x40004d2e out."""
    from unicorn import m68k_const as mc
    from remix.schema import apply_select
    known = registry.modules()
    keys = {"ATOMIZER", "MODULATION", "HOOKS"}
    mods = {k: known[k] for k in keys}
    atm, mod = known["ATOMIZER"].menu.fx2_id, known["MODULATION"].menu.fx2_id
    check(atm != mod, f"stop_kill: distinct ids for the test (ATOMIZER {atm:#x}, MODULATION {mod:#x})")
    units = [(k, u) for k in ("ATOMIZER", "MODULATION") for u in apply_select(known[k], keys).linked]
    with tempfile.TemporaryDirectory(prefix="octabam-hooks-sk-") as td:
        segs, sym = _link_units(Path(td), mods, units)
    at = next(d for a, d in segs if a == 0x400D7000)
    off = sym["atm_stop"] - 0x400D7000
    check(at[off:off + 0x80].count(b"\x4e\xf9" + sym["mo_kill"].to_bytes(4, "big")) == 2,
          "atm_stop (HK_STOP_KILL): both exits jump to mo_kill")
    u = _uc(segs)
    u.mem_map(0x80000000, 0x100000)
    STACK, REC, TRANSPORT, IN, OUT = 0x47008000, 0x80000190, 0x800065B8, 0x40004D0C, 0x40004D2E
    for stop in (IN, OUT):
        u.mem_write(stop, b"\x4e\x71")
    bad = n = 0
    for track in (0, 5):
        for in_mask in (0, 1):
            for transport in (0, 1, 2):
                for fx1 in (mod, 3):
                    for fx2 in (atm, mod, 4):
                        rec = bytearray(b"\x55" * 64)
                        rec[54:56] = fx1.to_bytes(2, "big")
                        rec[56:58] = fx2.to_bytes(2, "big")
                        u.mem_write(REC, bytes(rec))
                        u.mem_write(TRANSPORT, transport.to_bytes(4, "big"))
                        u.mem_write(STACK + 50, ((1 << track) if in_mask else 0).to_bytes(4, "big"))
                        for i in range(8):
                            u.reg_write(getattr(mc, f"UC_M68K_REG_D{i}"), 0)
                        u.reg_write(mc.UC_M68K_REG_D4, track)
                        u.reg_write(mc.UC_M68K_REG_A2, REC)
                        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)       # supervisor first: it swaps a7
                        u.reg_write(mc.UC_M68K_REG_A7, STACK)
                        want = IN if in_mask else OUT
                        pc = None
                        for stop in (want, OUT if want == IN else IN):
                            try:
                                u.emu_start(sym["atm_stop"], stop, count=2000)
                            except Exception:
                                break
                            if u.reg_read(mc.UC_M68K_REG_PC) == stop:
                                pc = stop
                                break
                        exp = bytearray(rec)
                        if fx2 == atm and (transport != 1 or in_mask):
                            exp[32:34] = b"\0\0"                    # FREZ 0
                        if fx2 == atm and in_mask:
                            exp[34:36] = b"\0\0"                    # MIX 0
                        if in_mask and fx1 == mod:
                            exp[36] = 0x7F                           # FX1 MODE 127
                        if in_mask and fx2 == mod:
                            exp[48] = 0x7F                           # FX2 MODE 127
                        n += 1
                        bad += pc != want or bytes(u.mem_read(REC, 64)) != bytes(exp)
    check(bad == 0, f"stop_kill: {n} cases -- AtoMizer's FREZ and MIX, MODULATION's MODE marks on FX1 and FX2, "
                    f"and the stock test's exit, each as the module alone")


def machine_ui_client(key, rt, base, sym):
    """machine_ui beside MACHINES, in the built runtime under Unicorn: a MACHINES client that keeps its own tab-letter
    and double-tap detours unless machine_ui is on (BLACKPYRAMIDS_303) gets its letter from HOOKS' table and its row
    from its own type routine (MU_CLIENT_TYPES), as MACHINES gives it; a FLEX and a STATIC track keep stock's."""
    from unicorn import m68k_const as mc
    u = _uc([(base, rt)])
    u.mem_map(0x80000000, 0x100000)
    BANK, PARTX = 0x42000000, 0x42000000 + 0x8ED80
    STACK, FP, A2, D3 = 0x47008000, 0x47009000, 0x30, 0x4444
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")                      # noqa: E731
    stock = [0x50000000 + i for i in range(6)]
    u.mem_write(FP - 24, b"".join(v.to_bytes(4, "big") for v in stock))
    u.mem_write(0x46C82456, BANK.to_bytes(4, "big"))
    u.mem_write(0x400788CA, bytes.fromhex("6d02" "7601" "4e71"))   # stock's test after the site: blt.s past moveq #1,d3
    sig = DECL["ALL_GLYPH_SIGS"][key]

    def run(entry, stop, r):
        for x in regs:
            u.reg_write(x, 0)
        for i, v in r.items():
            u.reg_write(regs[i], v)
        u.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        u.reg_write(mc.UC_M68K_REG_A6, FP)
        u.reg_write(mc.UC_M68K_REG_A7, STACK)
        u.emu_start(entry, stop, count=200000)
        return u.reg_read(mc.UC_M68K_REG_PC), u.reg_read(mc.UC_M68K_REG_A7)

    prefix = {c[0]: c[1] for c in runpy.run_path(str(ROOT / "modules/machines/manifest.py"))["CLIENTS"]}[key]
    row = rd(sym[f"{prefix}_mc_row"])
    bad = []
    for t in (0, 3, 6):
        for kind in ("static", "flex", key):
            u.mem_write(PARTX, bytes(0x18B2))
            u.mem_write(0x80000003, b"\x00")
            u.mem_write(0x100B14CF, b"\x00")
            typ = 0 if kind == "static" else 1
            u.mem_write(PARTX + 0x22 + t, bytes([typ]))
            u.mem_write(PARTX + 0x3C + 30 * t, sig if kind == key else bytes(3))
            pc, sp = run(sym["hk_mu_glyph"], 0x4004013C, {3: D3, 4: t, 10: A2, 12: typ})
            rec = rd(sp)
            if kind == key:
                ink = [rd(rd(rec + 12) + 4 * i) for i in range(3)]
                ok = ink == [x << 28 for x in DECL["MACHINE_GLYPHS"][key]]
            else:
                ok = rec == stock[typ]
            pc2, _sp = run(sym["hk_mu_level"], 0x400788CE, {8: PARTX + 0x22 + t})
            d0 = u.reg_read(regs[0])
            want = row if kind == key else typ
            if pc != 0x4004013C or not ok or pc2 != 0x400788CE or d0 != want:
                bad.append((t, kind, hex(pc), hex(rec), hex(pc2), d0, want))
    check(not bad, f"[{key}] machine_ui in this image: its track its own letter and its row {row} (its type routine "
                   f"{DECL['MU_CLIENT_TYPES'][key]}), STATIC and FLEX tracks stock's{f' ({bad})' if bad else ''}")


def installed(name):
    img_path = ROOT / "out/mainos_bus.bin"
    raw = ROOT / "out/raw/section_3_MAIN_OS.bin"
    if not raw.exists():
        print("  [SKIP] installed: no out/raw/section_3_MAIN_OS.bin")
        return
    stock = raw.read_bytes()
    rd = lambda b, a: int.from_bytes(b[a - BASE_IMG:a - BASE_IMG + 4], "big")   # noqa: E731
    keys = DECL["KEYS_STOCK"]
    got = [(stock[keys + i * 0x1A - BASE_IMG], rd(stock, keys + i * 0x1A + 2), rd(stock, keys + i * 0x1A + 6))
           for i in range(len(DECL["STOCK_KEYS"]))]
    check(got == list(DECL["STOCK_KEYS"]) and stock[keys + 6 * 0x1A - BASE_IMG] == 0xFF,
          "stock's six [TRACK]-layer records are the ones HOOKS copies")
    check(rd(stock, DECL["KEYS_FIELD"]) == keys, "stock's keys field points at them")
    sel = {m.key: m for m in registry.selected(registry.remix(name))}
    if "HOOKS" not in sel or not img_path.exists():
        print(f"  [SKIP] installed: remix {name} carries no HOOKS or is not built")
        return
    img = img_path.read_bytes()
    # The image on disk is whatever built last (TRAPS.md, "The boot verifier
    # booted the wrong image"): build_bus's sidecar names the remix and hash.
    side = img_path.with_suffix(".remix")
    parts = side.read_text().split() if side.exists() else []
    if parts != [name, hashlib.sha256(img).hexdigest()]:
        print(f"  [SKIP] installed: out/mainos_bus.bin is not remix {name}'s build "
              f"({parts[0] if parts else 'no sidecar'}); make bus REMIX={name} first")
        return
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {f[2]: int(f[0], 16) for line in nm.splitlines() if len(f := line.split()) == 3}
    h = sel["HOOKS"]
    for d in h.detours:
        op = {"jmp": b"\x4e\xf9", "jsr": b"\x4e\xb9"}[d.kind]
        check(img[d.site - BASE_IMG:d.site - BASE_IMG + 6] == op + sym[d.symbol].to_bytes(4, "big"),
              f"0x{d.site:08x}: {d.kind} {d.symbol} (no participant's detour)")
    for r in h.symbol_refs:
        check(rd(img, r.addr) == sym[r.symbol], f"0x{r.addr:08x}: -> {r.symbol} (not MORPH's copy)")
    for p in h.pokes:
        check(img[p.addr - BASE_IMG:p.addr - BASE_IMG + len(p.write)] == p.write, f"0x{p.addr:08x}: {p.write.hex()} ({p.note})")
    # Each chain's calls, decoded from the linked runtime: every participant
    # in order, at its real address (a ROM-placed one from its unit's ELF),
    # none at 0 (an unresolved defsym).
    elf = ROOT / "out/platform/runtime/runtime.elf"
    hdr = subprocess.check_output(["m68k-elf-objdump", "-h", str(elf)], text=True)
    base = min(int(f[3], 16) for line in hdr.splitlines() if len(f := line.split()) > 6
               and f[1] == ".text")
    rt = (ROOT / "out/platform/runtime/runtime.bin").read_bytes()
    rom = {}
    for key in ("BOOT TRACE", "STORE"):
        if key in sel:
            for u in sel[key].linked:
                ue = ROOT / "out/linked" / sel[key].name / u.label / "u.elf"
                if not u.dram and ue.exists():
                    out = subprocess.check_output(["m68k-elf-nm", str(ue)], text=True)
                    rom.update({f[2]: int(f[0], 16) for line in out.splitlines() if len(f := line.split()) == 3})
    if "chrom_pitch" in DECL["bridged"](set(sel)):
        # codeless: the first participant's own jsr at the site, each one's every-other-track path built to
        # jmp the next participant's routine (the last, SCALE QUANTIZER's, has the stock lea in it); the
        # later participants' detours are overridden
        site = DECL["PITCH_SITE"]
        chain = [(k, s_) for k, s_ in DECL["CHROM_PITCH"] if k in sel]
        check(img[site - BASE_IMG:site - BASE_IMG + 6] == b"\x4e\xb9" + sym[chain[0][1]].to_bytes(4, "big"),
              f"0x4004fc58: jsr {chain[0][1]}")
        for (ka, sa), (kb, sb) in zip(chain, chain[1:]):
            at = sym[sa] - base
            check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt[at:at + 0x100],
                  f"{sa} hands every other track to {sb}")
    if "ui_tick" in DECL["bridged"](set(sel)):
        # codeless: FREE LOOP's own jmp at the site, its flagged tick path a jmp to rl_uitick;
        # RELOAD_FROM_PROJECT's detour there is overridden
        site = DECL["UI_TICK_SITE"]
        check(img[site - BASE_IMG:site - BASE_IMG + 6] == b"\x4e\xf9" + sym["fl_ui_stub"].to_bytes(4, "big"),
              "0x40056c28: jmp fl_ui_stub (not RELOAD_FROM_PROJECT's rl_uitick)")
        at = sym["fl_ui_stub"] - base
        check(b"\x4e\xf9" + sym["rl_uitick"].to_bytes(4, "big") in rt[at:at + 0x40],
              "fl_ui_stub hands the tick to rl_uitick")
    if "flex_render" in DECL["bridged"](set(sel)):
        chain = [(k, s_) for k, s_ in DECL["FLEX_RENDER"] if k in sel]
        check(rd(img, DECL["MC_KIND_FLEX"]) == sym[chain[0][1]],
              f"0x400d6438: -> {chain[0][1]} ({chain[0][0]} heads flex_render)")
        for (_ka, sa), (_kb, sb) in zip(chain, chain[1:]):
            ops = [op + sym[sb].to_bytes(4, "big") for op in (b"\x4e\xf9", b"\x4e\xb9")]
            check(any(o in rt for o in ops), f"flex_render: {sa} hands on to {sb}")
    if "machine_ui" in DECL["bridged"](set(sel)):
        for key in (k for k in DECL["MU_CLIENT_TYPES"] if k in sel):
            machine_ui_client(key, rt, base, sym)
    if "retrig" in DECL["bridged"](set(sel)):
        chain = [(k, s_) for k, s_ in DECL["RETRIG_CHAIN"] if k in sel]
        check(img[DECL["MC_RETRIG_SITE"] - BASE_IMG:DECL["MC_RETRIG_SITE"] - BASE_IMG + 6]
              == b"\x4e\xf9" + sym[chain[0][1]].to_bytes(4, "big"),
              f"0x4000c634: jmp {chain[0][1]}")
        for (_ka, sa), (_kb, sb) in zip(chain, chain[1:]):
            check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt, f"retrig: {sa} hands on to {sb}")
    if "pb_page" in DECL["bridged"](set(sel)):
        chain = [(k, s_) for k, s_ in DECL["_pb_page_present"](set(sel))]
        check(img[DECL["MC_PAGE_SITE"] - BASE_IMG:DECL["MC_PAGE_SITE"] - BASE_IMG + 6]
              == b"\x4e\xf9" + sym[chain[0][1]].to_bytes(4, "big"),
              f"0x40031ece: jmp {chain[0][1]}")
        for (_ka, sa), (_kb, sb) in zip(chain, chain[1:]):
            check(b"\x4e\xf9" + sym[sb].to_bytes(4, "big") in rt, f"pb_page: {sa} hands on to {sb}")
    if "setup_edit" in DECL["bridged"](set(sel)):
        at = DECL["SE_SITE"][0]
        check(img[at - BASE_IMG:at - BASE_IMG + 2] == b"\x4e\xf9" and rd(img, at + 2) == sym["hk_setup_edit6"],
              "0x4003a52e: SRC SETUP's editor is hk_setup_edit6")
    if "machine_rows" in DECL["bridged"](set(sel)):
        # the head's hooks at every shared site it claims; each machine's flagged not-ours
        # paths reach the next one's routine; the FLEX kind entry is the render chain's head;
        # the head's tick publishes the others' records
        on = DECL["machines"](set(sel))
        head = on[0]
        own = {d.site: d.symbol for d in sel[head].detours}
        heads = [a for a, ks in DECL["MC_HEAD_SITES"].items() if head in ks]
        check(all(img[a - BASE_IMG:a - BASE_IMG + 2] in (b"\x4e\xf9", b"\x4e\xb9", b"\x41\xf9", b"\x4b\xf9")
                  and rd(img, a + 2) == sym[own[a]] for a in heads),
              f"the machine list's {len(heads)} shared sites hold {head}'s hooks")
        render = DECL["_chain"]("RENDER", set(sel))
        check(rd(img, DECL["MC_KIND_FLEX"]) == sym[DECL["MACHINES"][render[0]]["RENDER"]],
              f"0x400d6438: {render[0]}'s renderer, the render chain's head")
        text = rt
        for hook in DECL["MC_CHAINED"]:
            chain = DECL["_chain"](hook, set(sel))
            for nxt in chain[1:]:
                dst = DECL["MACHINES"][nxt][hook]
                ops = [op + sym[dst].to_bytes(4, "big") for op in (b"\x4e\xf9", b"\x4e\xb9")]
                check(any(o in text for o in ops), f"{hook}: the chain reaches {nxt}'s {dst}")
        for k in on[1:]:
            pub = DECL["MACHINES"][k]["publish"]
            check(b"\x4e\xb9" + sym[pub].to_bytes(4, "big") in text, f"{head}'s tick publishes {k}'s record ({pub})")
    if "track_key" in DECL["bridged"](set(sel)):
        # the table the keys field points at, decoded from the linked runtime: each record's code,
        # press and release at their real addresses, zero padding, stock's terminator
        recs = DECL["track_key_records"](set(sel))
        at = sym["hk_track_keys"] - base
        res = lambda v: v if isinstance(v, int) else sym[v]   # noqa: E731
        dec = [(rt[at + i * 0x1A], int.from_bytes(rt[at + i * 0x1A + 2:at + i * 0x1A + 6], "big"),
                int.from_bytes(rt[at + i * 0x1A + 6:at + i * 0x1A + 10], "big")) for i in range(len(recs))]
        check(dec == [(c, res(p_), res(r_)) for c, p_, r_ in recs] and rt[at + len(recs) * 0x1A] == 0xFF,
              f"hk_track_keys: {len(recs)} records as track_key_records, stock's terminator after them")
    stubs = {"status_icon": ("hk_status_icon", 0), "frame_tail": ("hk_frame_tail", 0),
             "frame_entry": ("hk_frame_entry", 8), "boot": ("hk_boot", 0)}
    on = DECL["bridged"](set(sel))
    for b, (stub, skip) in stubs.items():
        if b not in on:
            continue
        at = sym[stub] - base + skip
        calls = []
        ops = (b"\x4e\xb9", b"\x4e\xf9") if b == "boot" else (b"\x4e\xb9",)   # boot's last is a jmp
        while rt[at:at + 2] in ops:
            calls.append(int.from_bytes(rt[at + 2:at + 6], "big"))
            at += 6
        want = [sym.get(s, rom.get(s)) for k, s in DECL["BRIDGES"][b] if k in sel]
        check(calls == want and all(want),
              f"{stub}: calls {', '.join(s for k, s in DECL['BRIDGES'][b] if k in sel)} at their addresses")


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "hooks"
    print("verify_hooks: selection")
    selection()
    print("verify_hooks: behaviour under Unicorn")
    behaviour()
    print("verify_hooks: frame interrupt and boot chains under Unicorn")
    frames()
    print("verify_hooks: CHROMATIC bridges under Unicorn")
    chromatic()
    print("verify_hooks: machine rows under Unicorn")
    # ANALOG BD and DRUMMER are MACHINES clients (modules/machines/verify.py)
    for on in (("OCTA303", "CX OSC"), ("OCTA303", "WAVE CF"), ("OCTA303", "WAVE CF", "CX OSC")):
        machines(on)
    print("verify_hooks: machine tab letters and double-tap under Unicorn")
    for on in (("OCTA303",), ("WAVE CF",), ("CX OSC",), ("OCTA303", "WAVE CF", "CX OSC")):
        machine_ui(on)
    print("verify_hooks: SRC SETUP's editor under Unicorn")
    for on in (("OCTA303",), ("WAVE CF",), ("SAWWW",), ("CX OSC",), ("OCTA303", "WAVE CF", "CX OSC")):
        setup_edit(on)
    print("verify_hooks: machine limits with CLYPS loads waiting, under Unicorn")
    for on in (("OCTA303",), ("WAVE CF",), ("CX OSC",), ("OCTA303", "WAVE CF", "CX OSC")):
        clyps_after(on)
    print("verify_hooks: mc_admit_part and mc_admit_track on a scratch Part' under Unicorn")
    for on in (("OCTA303",), ("WAVE CF",), ("SAWWW",), ("CX OSC",), ("OCTA303", "WAVE CF", "SAWWW"),
               ("OCTA303", "WAVE CF", "CX OSC")):
        admit_part(on)
    print("verify_hooks: the SRC page's copy and paste under Unicorn")
    for on in (("OCTA303", "WAVE CF"), ("OCTA303", "WAVE CF", "CX OSC"), ("WAVE CF", "SAWWW"),
               ("MACHINES", "OCTA303", "WAVE CF")):
        page_paste(on)
    print("verify_hooks: FREE LOOP beside REC_TRIG_MUTE under Unicorn")
    free_loop()
    print("verify_hooks: FREE LOOP beside RELOAD_FROM_PROJECT under Unicorn")
    ui_tick()
    print("verify_hooks: ATOMIZER beside MODULATION at the stop kill under Unicorn")
    stop_kill()
    print(f"verify_hooks: installed ({name})")
    installed(name)
    print(f"verify_hooks: {'all passed' if not fails else f'{fails} failed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
