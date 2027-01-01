#!/usr/bin/env python3
"""MACHINES's gate (docs/specs/MACHINES.md).

1. Under Unicorn, MACHINES's unit linked with up to four test clients (TA
   plays its base's slot, with a tick and a keep hook, and counts toward no
   limit; TB has a sign hook and a limit of one; TC has an admit and a change
   hook and a limit of two; TD, a fourth, moves mc_pb_table
   into DRAM), for none to four clients: each track's row, the names, the list's drawer and box over every
   top row, the commits from every starting machine (the Part and its battery
   copy, the defaults on a first signing only, the change hook in place of
   the defaults and the init), SRC SETUP's pick of the base's slot list,
   SETUP's editor and drawer, the page resolver, LFO SETUP's names, the UI
   tick, the Part validator, a client's limit, the Part's limit over every
   counted client (the commits, the validator and mc_part_admit in HOOKS'
   admit ABI), the admit hook's question and refusal, and HOOKS' admit table.
2. With the real clients (DRUMMER): every hook MACHINES's tables name
   links.
3. Installed (when out/mainos_bus.bin is a remix carrying MACHINES, given as
   the argument): each site holds MACHINES's write.
"""
import dataclasses
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/verify"))
import toolpath  # noqa: E402,F401
from remix import registry, schema  # noqa: E402
import verify_hooks as vh  # noqa: E402

DECL = runpy.run_path(str(ROOT / "modules/machines/manifest.py"))
MC = registry.modules()["MACHINES"]
UNIT = MC.linked[0]
BASE_IMG = 0x40000400
FLEX = 1

TEST_CLIENTS = (
    ("TA", "ta", b"TA\x01", "TESTA", FLEX, True, ("page", "tick", "keep"), 0),
    ("TB", "tb", b"TB\x02", "TESTB", FLEX, False, ("page", "sign"), 1),
    ("TC", "tc", b"TC\x03", "TESTC", FLEX, False, ("page", "admit", "change"), 2),
    ("TD", "td", b"TD\x04", "TESTD", FLEX, False, ("page",), 0),
)
# TA keeps bytes of its own in NEIGHBOR's (as DRUMMER): MACHINES keeps no knobs for it. TB's hidden knob 8
# parks in three bits.
TEST_NOKEEP = {"TA": "test"}
TEST_PARK_BITS = {"TB": {8: 3}}
PAGES = {"TA": 0x41A00000, "TB": 0x41B00000, "TC": 0x41B80000, "TD": 0x41BC0000}
DEFAULTS = {"TA": bytes(range(1, 13)), "TB": bytes(range(21, 33)), "TC": bytes(range(41, 53)),
            "TD": bytes(range(61, 73))}
TICKS, KEEPS, SEEN, SIGNS, SIGNED_AT, TOASTS = 0x41C00000, 0x41C00004, 0x41C00008, 0x41C0000C, 0x41C00010, 0x41C00020
TOAST_MSG, ADMITS, ADMIT_ANSWER, ADMIT_AT = 0x41C00024, 0x41C00028, 0x41C0002C, 0x41C00030   # ADMIT_AT: a0, d0, (a1)
CHANGES, CHANGED_AT = 0x41C00040, 0x41C00044         # CHANGED_AT: 20 bytes a call, two at most
REFUSE = b"TC REFUSED"
NOTIFY = 0x4005A2B8
TEST_UNIT = f"""
        .text
        .global ta_mc_page, ta_mc_tick, ta_mc_keep, ta_mc_defaults, tb_mc_page, tb_mc_defaults, tb_mc_sign
        .global tc_mc_page, tc_mc_defaults, tc_mc_admit, tc_mc_change, tc_refuse
        .global td_mc_page, td_mc_defaults
ta_mc_page:
        move.l  #0x{PAGES['TA']:08x},%d0
        rts
tb_mc_page:
        move.l  #0x{PAGES['TB']:08x},%d0
        rts
tc_mc_page:
        move.l  #0x{PAGES['TC']:08x},%d0
        rts
td_mc_page:
        move.l  #0x{PAGES['TD']:08x},%d0
        rts
ta_mc_tick:
        addq.l  #1,(0x{TICKS:08x}).l
        rts
ta_mc_keep:
        addq.l  #1,(0x{KEEPS:08x}).l
        rts
tb_mc_sign:                             | records each call's Part and track, in call order (two at most)
        move.l  (0x{SIGNS:08x}).l,%d0
        lsl.l   #3,%d0
        movea.l %d0,%a0
        adda.l  #0x{SIGNED_AT:08x},%a0
        move.l  4(%sp),(%a0)+
        move.l  8(%sp),(%a0)
        addq.l  #1,(0x{SIGNS:08x}).l
        rts
ta_mc_defaults:
        .byte   1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
tb_mc_defaults:
        .byte   21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32
tc_mc_admit:                            | HOOKS' admit ABI: records a0, d0, a1's three bytes; answers ADMIT_ANSWER
        move.l  %a0,(0x{ADMIT_AT:08x}).l
        move.l  %d0,(0x{ADMIT_AT + 4:08x}).l
        move.l  (%a1),%d0
        andi.l  #0xffffff00,%d0
        move.l  %d0,(0x{ADMIT_AT + 8:08x}).l
        addq.l  #1,(0x{ADMITS:08x}).l
        move.l  (0x{ADMIT_ANSWER:08x}).l,%d0
        rts
tc_mc_change:                           | records (Part, copy, track, entering, the Part's signature of the track)
        move.l  (0x{CHANGES:08x}).l,%d0
        mulu.w  #20,%d0
        movea.l %d0,%a0
        adda.l  #0x{CHANGED_AT:08x},%a0
        move.l  4(%sp),(%a0)+
        move.l  8(%sp),(%a0)+
        move.l  12(%sp),(%a0)+
        move.l  16(%sp),(%a0)+
        move.l  12(%sp),%d0
        mulu.w  #30,%d0
        movea.l 4(%sp),%a1
        adda.l  %d0,%a1
        move.l  0x3c(%a1),%d0
        andi.l  #0xffffff00,%d0
        move.l  %d0,(%a0)
        addq.l  #1,(0x{CHANGES:08x}).l
        rts
tc_mc_defaults:
        .byte   41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52
tc_refuse:
        .asciz  "{REFUSE.decode()}"
        .balign 2
td_mc_defaults:
        .byte   61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72
"""
# The stock validator's body (0x40002320, after the prologue mc_stock_validate replays):
# record track 2's first knob byte as stock saw it, clamp it, return as stock returns.
VALIDATOR = f"""
        movea.l 100(%sp),%a0
        move.b  0x30+60(%a0),%d0
        move.b  %d0,(0x{SEEN:08x}).l
        move.b  #0x7f,0x30+60(%a0)
        movem.l (%sp),%d2-%d7/%a2-%fp
        lea     96(%sp),%sp
        moveq   #1,%d0
        rts
"""
BANK, PARTX, SRAM = 0x42000000, 0x42000000 + 0x8ED80, 0x100A4ECE
STACK, DONE = 0x47008000, 0x4700FFF0
PB_TABLE, FLEX_DEFAULTS = 0x400D5F38, 0x400D320C
SRC_CURSOR, SRC_FOCUS, LIST, CUR_TRACK = 0x460D5C30, 0x460D1A48, 0x460E7386, 0x100B14CC
SRC_WIN, SRC_WIN_OPEN = 0x460D175C, 0x46C7D34C       # SRC SETUP's window, as measured under the port
STOPS = (0x400334DE, 0x4003D722, 0x4004C374, 0x4003C986, 0x400786A2, 0x400786D4, 0x400786FC, 0x400585E6,
         0x40078890, 0x4003A536, 0x4003A624, 0x4003CDA0, 0x40079822, 0x4005A61C, 0x4005A856, 0x40031ED6,
         0x40031ECE, 0x4003C058, 0x4003C054, 0x4003D1CC, 0x40052228, DONE)

fails = 0


def check(ok, what):
    global fails
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}")
    fails += not ok


def asm(work, name, text):
    src, obj, out = work / f"{name}.s", work / f"{name}.o", work / f"{name}.bin"
    src.write_text(text)
    subprocess.run(["m68k-elf-as", "-mcpu=54455", "-o", str(obj), str(src)], check=True, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", "-j", ".text", str(obj), str(out)], check=True)
    return out.read_bytes()


def unicorn(clients):
    from unicorn import UC_HOOK_CODE
    from unicorn import m68k_const as mc
    keys = {c[0] for c in clients}
    # MACHINES's tables for these clients: its own machines_inc with CLIENTS replaced
    inc = DECL["machines_inc"]
    saved = {k: inc.__globals__[k] for k in ("CLIENTS", "NOKEEP", "PARK_BITS")}
    inc.__globals__.update(CLIENTS=clients, NOKEEP=TEST_NOKEEP, PARK_BITS=TEST_PARK_BITS)
    try:
        with tempfile.TemporaryDirectory(prefix="octabam-machines-") as td:
            work = Path(td)
            (work / "client.s").write_text(TEST_UNIT)
            client = schema.Linked("testclient", str(work / "client.s"), dram=True)
            unit = dataclasses.replace(UNIT, include=inc)        # this manifest's tables, not the registry's
            segs, sym = vh._link_units(work, keys, [("MACHINES", unit), ("TEST", client)])
            validator = asm(work, "validator", VALIDATOR)
            notify = asm(work, "notify", f"addq.l #1,(0x{TOASTS:08x}).l\nmove.l 4(%sp),%d0\nmove.l %d0,(0x{TOAST_MSG:08x}).l\n"
                                         f"rts\n")
    finally:
        inc.__globals__.update(saved)
    u = vh._uc(segs)
    regs = [getattr(mc, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(mc, f"UC_M68K_REG_A{i}") for i in range(7)]
    wr = lambda a, v: u.mem_write(a, v.to_bytes(4, "big"))                       # noqa: E731
    rd = lambda a: int.from_bytes(u.mem_read(a, 4), "big")                      # noqa: E731
    rb = lambda a, n=1: bytes(u.mem_read(a, n))                                 # noqa: E731
    for stop in STOPS:
        u.mem_write(stop, b"\x4e\x71")
    for stub in (0x4005213C, 0x4007E940):                                       # the tick's two stock calls
        u.mem_write(stub, b"\x4e\x75")
    u.mem_write(0x40002320, validator)
    u.mem_write(NOTIFY, notify)
    u.mem_write(FLEX_DEFAULTS, bytes(range(0x40, 0x4C)))
    u.mem_map(0x80000000, 0x2000)                                                # the live lane, its words and slews
    LFO_D, AMP_D = bytes(range(0x60, 0x6C)), bytes(range(0x70, 0x7C))
    u.mem_write(0x400D37F6 + 0x5E, LFO_D)                                       # the LFO and AMP descriptors' defaults
    u.mem_write(0x400D3988 + 0x5E, AMP_D)
    INIT_P1 = LFO_D[:6] + AMP_D[:6]
    INIT_P2 = bytes(LFO_D[6 + (k & 1)] for k in range(6)) + AMP_D[6:12] + bytes(12) + \
        bytes(LFO_D[8 + (k & 1)] for k in range(6))
    stock_pages = [0x400D301C, 0x400D31AE, 0x400D3340, 0x400D34D2, 0x400D3664, 0x400D34D2, 0x400D34D2, 0]
    n = len(clients)
    name = " + ".join(c[0] for c in clients)
    rows = {c[0]: 5 + i for i, c in enumerate(clients)}
    pb_table = sym["mc_pb_table"]
    if n <= DECL["STOCK_PB_MAX"]:
        check(pb_table == PB_TABLE and DECL["pb_refs"](n) == (),
              f"[{name or 'no client'}] mc_pb_table stays at stock 0x400d5f38 with zero SymbolRefs")
    else:
        refs = DECL["pb_refs"](n)
        check(pb_table != PB_TABLE and [rd(pb_table + 4 * i) for i in range(5)] == list(DECL["STOCK_PAGES"])
              and tuple(r.addr for r in refs) == DECL["PB_SITES"]
              and all(r.symbol == "mc_pb_table" for r in refs),
              f"[{name}] mc_pb_table grown in DRAM (0x{pb_table:08x}), pre-populated with stock's five pages + "
              f"4 SymbolRefs")

    def reset():
        u.mem_write(PARTX, bytes(0x18B2))
        u.mem_write(SRAM, bytes(0x18B2))
        wr(0x46C82456, BANK)
        u.mem_write(0x100B14CF, b"\x00")
        u.mem_write(CUR_TRACK, b"\x02")
        for i, p in enumerate(stock_pages):
            wr(PB_TABLE + 4 * i, p)
        if pb_table != PB_TABLE:
            for i, p in enumerate(DECL["STOCK_PAGES"]):
                wr(pb_table + 4 * i, p)
            for i in range(n):
                wr(pb_table + 4 * (5 + i), 0)
        for a in (TICKS, KEEPS, SEEN, SIGNS, TOASTS, TOAST_MSG, ADMITS, ADMIT_ANSWER, CHANGES,
                  SRC_CURSOR, SRC_FOCUS, SRC_WIN):
            wr(a, 0)
        u.mem_write(sym["mc_pick"], b"\x00")
        u.mem_write(sym["mc_pb_held"], b"\x00")

    def track(t, kind, part=PARTX):
        u.mem_write(part + 0x22 + t, b"\x00" if kind == "static" else b"\x01")
        sig = {"static": bytes(3), "flex": bytes(3), "stray": b"TA\x01"}.get(kind) or \
            next(c[2] for c in clients if c[0] == kind)
        u.mem_write(part + 0x3C + 30 * t, sig)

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
        return (u.reg_read(mc.UC_M68K_REG_PC), [u.reg_read(x) for x in regs],
                u.reg_read(mc.UC_M68K_REG_A7) - sp)

    kinds = {"static": 0, "flex": 1, **rows}
    if n == 0:
        # MACHINES alone: stock's five rows stand, nothing reads past the name table
        reset()
        track(3, "stray")                                    # a stray signature on a FLEX track
        typ = run(sym["mc_row_type"], DONE, {0: 1, 8: PARTX + 0x22 + 3}, (DONE,))[1][0]
        pc = run(sym["mc_machine_name"], 0x400334DE, stack=(DONE, 5))[0]
        pc1, x, _ = run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: 1, 8: PARTX + 0x22 + 4, 9: BANK})
        run(sym["mc_tick"], 0x40052228)
        check(typ == 1 and pc == 0x400334DE and pc1 == 0x40079822 and rb(PARTX + 0x22 + 4)[0] == 1
              and rd(PB_TABLE + 20) == stock_pages[5] and DECL["pokes"](0) == (),
              "[no client] no pokes; a signed FLEX track is FLEX, row 5 is stock's, the tick leaves PB_TABLE alone")
        return
    # 1. the row of a track's machine
    reset()
    got = {}
    for kind in kinds:
        track(3, kind)
        got[kind] = run(sym["mc_row_type"], DONE, {0: kinds[kind] and 1, 8: PARTX + 0x22 + 3}, (DONE,))[1][0]
    reset()
    track(3, "stray")
    u.mem_write(PARTX + 0x22 + 3, b"\x00")                  # a client's signature on a STATIC track
    stray = run(sym["mc_row_type"], DONE, {0: 0, 8: PARTX + 0x22 + 3}, (DONE,))[1][0]
    check(got == kinds and stray == 0, f"[{name}] mc_row_type: STATIC 0, FLEX 1, each client its row; a "
                                       f"signature on a STATIC track is STATIC ({got}, {stray})")

    # 2. the names
    names = {}
    for r in (1,) + tuple(range(5, 5 + n)):
        pc, x, _ = run(sym["mc_machine_name"], 0x400334DE if r < 5 else DONE, stack=(DONE, r))
        names[r] = (pc, bytes(u.mem_read(x[0], 10)).split(b"\0")[0] if r >= 5 else None)
    check(names[1][0] == 0x400334DE and all(names[5 + i] == (DONE, c[3].encode()) for i, c in enumerate(clients)),
          f"[{name}] mc_machine_name: stock rows to stock's formatter, each client's row its name")
    table = [rd(sym["mc_src_names"] + 4 * r) for r in range(5 + n)]
    check(table[:5] == list(DECL["STOCK_NAMES"])
          and [bytes(u.mem_read(a, 10)).split(b"\0")[0] for a in table[5:]] == [c[3].encode() for c in clients],
          f"[{name}] SRC SETUP's name table: stock's five, then each client's name")
    reset()
    track(2, clients[-1][0])
    pc, x, _ = run(sym["mc_name_a"], 0x4003D722, {0: 1, 8: PARTX + 0x22 + 2})
    check(pc == 0x4003D722 and x[1] == table[4 + n], f"[{name}] mc_name_a: a signed track's name")

    # 3. the list's drawer and box, every top row and screen row
    FMT, DRAW = 0x4700F000, 0x4700F100
    u.mem_write(FMT, bytes.fromhex("202f0004" "06800000" "1000" "4e75"))       # d0 = 4(sp) + 0x1000
    u.mem_write(DRAW, b"\x4e\x75")
    drawn = []
    hook = u.hook_add(UC_HOOK_CODE, lambda uc, pc, size, _d: drawn.append(
        [int.from_bytes(uc.mem_read(uc.reg_read(mc.UC_M68K_REG_A7) + 4 + 4 * i, 4), "big") for i in range(6)]),
        begin=DRAW, end=DRAW)
    n_rows, cases, bad = 5 + n, 0, 0
    for top in range(n_rows - 5 + 1):
        for d2 in range(6):
            wr(LIST, top)
            wr(LIST + 16, n_rows)
            drawn.clear()
            pc, _x, dsp = run(sym["mc_chooser_name"], 0x400786A2, {2: d2, 3: FMT, 4: 0x4444, 7: DRAW, 10: 0x30})
            row = top + d2
            want = [[0x400BA876, 0x4444, 5, 0x31, 0xFFFFFFFF, 0x1000 + row]] if row < n_rows else []
            cases += 1
            bad += pc != 0x400786A2 or dsp != 0 or drawn != want
            for kind, typ in kinds.items():
                reset()
                wr(LIST, top)
                wr(LIST + 16, n_rows)
                track(2, kind)
                stop = 0x400786D4 if typ == row and row < n_rows else 0x400786FC
                cases += 1
                bad += run(sym["mc_chooser_box"], stop, {2: d2, 8: PARTX + 0x22 + 2})[0] != stop
    u.hook_del(hook)
    check(bad == 0, f"[{name}] the list's drawer and box: {cases} cases -- row top + d2 on screen row d2, none "
                    f"past row {n_rows - 1}; the box on the track's row")

    # 4. the list's commit, from every starting machine to every row
    res, bad = 0, []
    for row in (1, 2) + tuple(range(5, 5 + n)):
        for start in ("flex",) + tuple(rows):
            reset()
            track(4, start)
            track(4, start, SRAM)
            u.mem_write(PARTX + 0x30 + 120, b"\x55")              # a knob already set
            pc, x, _ = run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: row, 8: PARTX + 0x22 + 4,
                                                               9: BANK})
            client = clients[row - 5] if row >= 5 else None
            was = next((c for c in clients if c[0] == start), None)
            sig = client[2] if client else bytes(3)
            parked = client is None and was is not None and was[0] not in TEST_NOKEEP and "change" not in was[6]
            first = client is not None and start != client[0]
            left = was is not None and client is not was                   # a client's track to another machine
            enter = first and "change" in client[6]                       # the change hook does its own
            leave = left and "change" in was[6]
            knobs = rb(PARTX + 0x30 + 120, 6) + rb(PARTX + 0x1E0 + 120, 6)
            flexed = left and not leave and (client is None or enter)      # FLEX's defaults
            want_knobs = (DEFAULTS[client[0]] if first and not enter else bytes(range(0x40, 0x4C)) if flexed
                          else b"\x55" + bytes(11))
            init = (first and not enter) or (client is None and left and not leave)   # the machine change's init
            want_changes = ([(PARTX, SRAM, 4, 0, was[2] + bytes(1))] if leave else []) + \
                ([(PARTX, SRAM, 4, 1, client[2] + bytes(1))] if enter else [])
            changes = [tuple(rd(CHANGED_AT + 20 * k + 4 * f) for f in range(4)) + (rb(CHANGED_AT + 20 * k + 16, 4),)
                       for k in range(rd(CHANGES))]
            want_admits = int(first and "admit" in client[6])
            pages = [rb(a + 0x11A + 96, 24) + rb(a + 0x2F2 + 120, 30) for a in (PARTX, SRAM)]
            want_pages = INIT_P1 + bytes(12) + INIT_P2 if init else bytes(54)
            lane = rb(0x80000810 + 72 * 4 + 6, 12)
            want_signs = 2 if first and "sign" in client[6] else 0
            signs = [(rd(SIGNED_AT + 8 * k), rd(SIGNED_AT + 8 * k + 4)) for k in range(rd(SIGNS))]
            ok = (pc == 0x40079822 and signs == [(PARTX, 4), (SRAM, 4)][:want_signs] and rb(PARTX + 0x22 + 4)[0] == (FLEX if client else row)
                  and all(rb(a + 0x3C + 120, 3) == sig if not parked else
                          rb(a + 0x3C + 121)[0] == 1 + DECL["park_id"](was[2]) and rb(a + 0x3C + 120)[0] <= 0x3F
                          for a in (PARTX, SRAM))
                  and knobs == want_knobs and pages[0] == want_pages and pages[1] == want_pages
                  and (not init or lane == INIT_P1) and changes == want_changes and rd(ADMITS) == want_admits
                  and rd(TOASTS) == 0)
            res += 1
            if not ok:
                bad.append((row, start, rb(PARTX + 0x22 + 4)[0], rb(PARTX + 0x3C + 120, 3), knobs.hex(),
                            pages[0].hex(), lane.hex(), changes, rd(ADMITS)))
            u.mem_write(0x80000810, bytes(0x800))
    tc_note = ("; TC (a change hook) gets neither defaults nor init: its hook runs on leaving while the track is "
               "still TC, on entering once it is, FLEX defaults first when it comes from a client without the hook; "
               "its admit hook is asked once on each entry")
    check(not bad, f"[{name}] mc_main_commit: {res} cases -- a client's row stores FLEX and signs the Part and its "
                   f"battery copy, its defaults on a first signing only; any other row clears it, FLEX's defaults "
                   f"when it leaves a client; a change to or from a client gives the stock new-track AMP, AMP "
                   f"SETUP, LFO and LFO SETUP in both copies and the live lane, FX kept; a first signing calls "
                   f"the client's sign hook on the Part, then its copy{tc_note if n > 2 else ''}"
                   f"{f' {bad}' if bad else ''}")

    # 5. SRC SETUP: the commit, and RIGHT on TA's row picking FLEX's slot list
    reset()
    track(2, "flex")
    wr(SRC_CURSOR, 5)
    pc, x, _ = run(sym["mc_src_commit"], 0x4005A61C, {0: 0, 2: 2, 9: BANK})
    check(pc == 0x4005A61C and x[1] == FLEX and rb(PARTX + 0x3C + 60, 3) == clients[0][2],
          f"[{name}] mc_src_commit: the cursor on a client's row signs it and stores FLEX")
    reset()
    wr(SRC_CURSOR, 5)
    run(sym["mc_setup_key"], 0x4003D1CC, stack=(DONE, 0x21))                   # RIGHT on TA's row
    picked = (rd(SRC_CURSOR), rb(sym["mc_pick"])[0], rd(pb_table + 4))
    wr(SRC_FOCUS, 1)
    track(2, "flex")
    pc, x, _ = run(sym["mc_src_commit2"], 0x4005A856, {0: 0, 2: 2, 9: BANK})  # the slot list commits
    signed = rb(PARTX + 0x3C + 60, 3)
    run(sym["mc_setup_key"], 0x4003D1CC, stack=(DONE, 0x34))                   # LEFT back to the row
    back = (rd(SRC_CURSOR), rb(sym["mc_pick"])[0])
    run(sym["mc_tick"], 0x40052228)
    check(picked == (FLEX, 5, PAGES["TA"]) and x[1] == FLEX and signed == clients[0][2] and back == (5, 0)
          and rd(pb_table + 4) == stock_pages[1],
          f"[{name}] RIGHT on TA's row opens FLEX's slot list with TA's page, the commit signs TA, LEFT returns "
          f"to its row and FLEX's page comes back ({picked}, {signed}, {back})")
    # a pick ends when SRC SETUP closes from the slot list (NO, FUNC + SRC: no LEFT is seen)
    reset()
    wr(SRC_WIN, SRC_WIN_OPEN)
    wr(SRC_CURSOR, 5)
    run(sym["mc_setup_key"], 0x4003D1CC, stack=(DONE, 0x21))
    wr(SRC_FOCUS, 1)
    run(sym["mc_tick"], 0x40052228)
    held = (rb(sym["mc_pick"])[0], rd(pb_table + 4))
    wr(SRC_WIN, 0)
    run(sym["mc_tick"], 0x40052228)
    check(held == (5, PAGES["TA"]) and rb(sym["mc_pick"])[0] == 0 and rd(pb_table + 4) == stock_pages[1],
          f"[{name}] a pick holds while SRC SETUP's window is open and ends when it closes, FLEX's page back")
    if n > 1:
        reset()
        wr(SRC_CURSOR, 6)
        run(sym["mc_setup_key"], 0x4003D1CC, stack=(DONE, 0x21))
        check((rd(SRC_CURSOR), rb(sym["mc_pick"])[0]) == (6, 0),
              f"[{name}] RIGHT on TB's row (no slot) is stock's")

    # 6. SETUP's editor and drawer. TB (no slot) as published in mc_pb_table: its page's first SETUP knob hidden
    # (0 values, as ANALOG BD's), its second 128 values (the counts at page + 0xb2, a long a SETUP knob)
    out = {}
    if n > 1:
        wr(pb_table + 4 * 6, PAGES["TB"])
        wr(PAGES["TB"] + 0xB2, 0)
        wr(PAGES["TB"] + 0xB2 + 4, 128)
    for d2, a3 in ((1, 0), (3, 0), (5, 0)) + (((6, 0), (6, 1)) if n > 1 else ()):
        stop = 0x4003A624 if d2 == 6 and not a3 else 0x4003A536
        track(4, clients[d2 - 5][0] if d2 >= 5 else "flex")             # the row of the track's own machine
        pc, x, _ = run(sym["mc_setup_edit6"], stop, {2: d2, 4: 4, 11: a3})
        out[(d2, a3)] = (pc, x[0] if pc == 0x4003A536 else None)
    want = {(1, 0): (0x4003A536, 6), (3, 0): (0x4003A536, 18), (5, 0): (0x4003A536, 6),
            (6, 0): (0x4003A624, None), (6, 1): (0x4003A536, 6)}
    check(all(out[k] == want[k] for k in out), f"[{name}] mc_setup_edit6: a client's row edits FLEX's bytes; "
                                               f"a client without the slot leaves a knob its page hides unedited "
                                               f"and edits the others ({out})")
    # a client's row edits only that client's track, and a client's track takes no other row's edits; during a
    # pick (the base's cursor, the client's page) the row is the client's
    out = []
    for kind, own in (("static", 0), ("flex", 1)) + tuple(rows.items()):
        track(4, kind)
        for d2, pick in [(r, 0) for r in range(5 + n)] + [(FLEX, r) for r in rows.values()]:
            u.mem_write(sym["mc_pick"], bytes([pick]))
            row = pick or d2
            edits = row == own or (row < 5 and own < 5)
            if edits and d2 == rows.get("TB"):
                continue                                                # its page's knobs: the check above
            for other in rows.values():
                wr(pb_table + 4 * other, PAGES[clients[other - 5][0]])
                wr(PAGES[clients[other - 5][0]] + 0xB2 + 8, 128)
            pc, _x, _ = run(sym["mc_setup_edit6"], 0x4003A536 if edits else 0x4003A624, {2: d2, 4: 4, 11: 2})
            if pc != (0x4003A536 if edits else 0x4003A624):
                out.append((kind, d2, pick, hex(pc)))
    u.mem_write(sym["mc_pick"], b"\x00")
    check(not out, f"[{name}] mc_setup_edit6: a client's row edits its own track only, a client's track no other "
                   f"row, a pick counts as its client's row{f' ({out})' if out else ''}")
    pc, x, _ = run(sym["mc_setup_draw6"], 0x4003CDA0, {6: 4 + n})
    pc1, x1, _ = run(sym["mc_setup_draw6"], 0x4003CDA0, {6: 3})
    check((pc, x[7], pc1, x1[7]) == (0x4003CDA0, 6, 0x4003CDA0, 18),
          f"[{name}] mc_setup_draw6: a client's row draws FLEX's bytes, a stock row its own")

    # 7. the page resolver and LFO SETUP's names
    reset()
    track(2, clients[-1][0])
    track(3, "flex")
    pc, x, _ = run(sym["mc_resolve_pb"], 0x40031ED6, {5: 1, 8: PARTX + 0x22 + 2})
    pc1, x1, _ = run(sym["mc_resolve_pb"], 0x40031ECE, {5: 1, 8: PARTX + 0x22 + 3})
    check((pc, x[0], pc1, x1[8]) == (0x40031ED6, PAGES[clients[-1][0]], 0x40031ECE, pb_table),
          f"[{name}] mc_resolve_pb: a client's track its client's page, a FLEX track mc_pb_table")
    pc, x, _ = run(sym["mc_lfo_pb"], 0x4003C058, {1: 0x1234, 8: PARTX + 0x22 + 2})
    pc1, x1, _ = run(sym["mc_lfo_pb"], 0x4003C054, {8: PARTX + 0x22 + 3})
    check((pc, x[1], x[10], pc1, x1[8]) == (0x4003C058, 0x1234, PAGES[clients[-1][0]], 0x4003C054, pb_table),
          f"[{name}] mc_lfo_pb: a client's track names its client's knobs (d1 kept), a FLEX track mc_pb_table")

    # 8. the UI tick
    reset()
    run(sym["mc_tick"], 0x40052228)
    check([rd(pb_table + 4 * r) for r in range(5, 5 + n)] == [PAGES[c[0]] for c in clients]
          and rd(TICKS) == 1 and rd(pb_table + 4) == stock_pages[1]
          and (pb_table == PB_TABLE or rd(PB_TABLE + 20) == stock_pages[5]),
          f"[{name}] mc_tick: each client's page as its row's, TA's tick once, FLEX's page untouched")

    # 9. the Part validator
    reset()
    track(2, "TA")
    u.mem_write(PARTX + 0x30 + 60, b"\x33")
    track(3, "flex")
    u.mem_write(PARTX + 0x30 + 90, b"\x44")
    wr(STACK - 0x400, PARTX)
    pc, x, _ = run(sym["mc_validate_entry"], DONE, stack=(DONE, PARTX))
    check(pc == DONE and x[0] == 1 and rb(SEEN)[0] == 0x40 and rb(PARTX + 0x30 + 60)[0] == 0x33
          and rd(KEEPS) == 2,
          f"[{name}] mc_validate: stock sees FLEX's defaults on a client's knobs, they are put back after, the "
          f"client's keep hook runs before and after, stock's result returned")
    if n < 2:
        return

    # 10. TB's limit of one: a second TB track is refused, from the list and from SRC SETUP
    reset()
    track(1, "TB")
    track(1, "TB", SRAM)
    track(4, "flex")
    pc, x, _ = run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: rows["TB"], 8: PARTX + 0x22 + 4, 9: BANK})
    refused = (rb(PARTX + 0x22 + 4)[0], rb(PARTX + 0x3C + 120, 3), rb(SRAM + 0x3C + 120, 3), rd(TOASTS), rd(SIGNS))
    reset()
    track(1, "TB")
    track(4, "flex")
    wr(SRC_CURSOR, rows["TB"])
    pc1, x1, _ = run(sym["mc_src_commit"], 0x4005A61C, {0: 0, 2: 4, 9: BANK})
    refused_src = (x1[1], rb(PARTX + 0x3C + 120, 3), rd(TOASTS))
    check(refused == (FLEX, bytes(3), bytes(3), 1, 0) and refused_src == (FLEX, bytes(3), 1),
          f"[{name}] TB's limit of one: a second TB track from the list or SRC SETUP shows MACHINE LIMIT and "
          f"stores FLEX unsigned in both copies, no sign hook ({refused}, {refused_src})")
    reset()
    track(1, "TB")
    track(1, "TB", SRAM)
    u.mem_write(PARTX + 0x30 + 30, b"\x66")
    run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 1, 4: rows["TB"], 8: PARTX + 0x22 + 1, 9: BANK})
    again = (rb(PARTX + 0x3C + 30, 3), rb(PARTX + 0x30 + 30)[0], rd(TOASTS))
    reset()
    track(1, "TA")
    track(2, "TA")
    track(4, "flex")
    run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: rows["TA"], 8: PARTX + 0x22 + 4, 9: BANK})
    ta3 = (rb(PARTX + 0x3C + 120, 3), rd(TOASTS))
    check(again == (b"TB\x02", 0x66, 0) and ta3 == (b"TA\x01", 0),
          f"[{name}] TB again on its own track keeps it, and TA (no limit) takes a third track ({again}, {ta3})")
    # a loaded Part with two TB tracks keeps the first; TA keeps all three
    reset()
    for t, k in ((0, "TA"), (2, "TB"), (3, "TA"), (5, "TB"), (6, "TA")):
        track(t, k)
    u.mem_write(PARTX + 0x30 + 150, b"\x77")
    pc, x, _ = run(sym["mc_validate_entry"], DONE, stack=(DONE, PARTX))
    kept = [rb(PARTX + 0x3C + 30 * t, 3) for t in range(8)]
    check(pc == DONE and kept[:5] + kept[6:] == [b"TA\x01", bytes(3), b"TB\x02", b"TA\x01", bytes(3), b"TA\x01",
                                                  bytes(3)]
          and kept[5][1] == 1 + DECL["park_id"](b"TB\x02") and kept[5][0] <= 0x3F
          and rb(PARTX + 0x30 + 150, 6) + rb(PARTX + 0x1E0 + 150, 6) == bytes(range(0x40, 0x4C)),
          f"[{name}] mc_validate: a Part with two TB tracks keeps the first, the second unsigned with FLEX's "
          f"defaults (it held no stash) and TB's knobs parked; TA keeps three ({kept})")
    if n < 3:
        return

    # 11. TC's admit hook: asked in HOOKS' admit ABI, and a refusal changes nothing
    reset()
    track(4, "flex")
    run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: rows["TC"], 8: PARTX + 0x22 + 4, 9: BANK})
    asked = (rd(ADMITS), rd(ADMIT_AT), rd(ADMIT_AT + 4), rb(ADMIT_AT + 8, 4), rb(PARTX + 0x3C + 120, 3))
    check(asked == (1, PARTX, 4, b"TC\x03\x00", b"TC\x03"),
          f"[{name}] TC's admit hook is asked with a0 = the Part', d0 = the track, a1 = TC's signature, and its "
          f"0 admits the track ({asked})")
    refused = {}
    for start in ("static", "TA"):
        for via in ("list", "src"):
            reset()
            wr(ADMIT_ANSWER, sym["tc_refuse"])
            track(4, start)
            track(4, start, SRAM)
            u.mem_write(PARTX + 0x30 + 120, b"\x55")
            u.mem_write(PARTX + 0x11A + 96, b"\x66")                  # an LFO byte the init would reset
            before = (rb(PARTX, 0x18B2), rb(SRAM, 0x18B2))
            if via == "list":
                pc, x, _ = run(sym["mc_main_commit"], 0x40079822,
                               {0: 0, 1: 4, 4: rows["TC"], 8: PARTX + 0x22 + 4, 9: BANK})
                stored = rb(PARTX + 0x22 + 4)[0]
            else:
                wr(SRC_CURSOR, rows["TC"])
                pc, x, _ = run(sym["mc_src_commit"], 0x4005A61C, {0: 0, 2: 4, 9: BANK})
                stored = x[1]
            same = (rb(PARTX, 0x18B2), rb(SRAM, 0x18B2)) == before
            refused[(start, via)] = (stored, same, rd(TOASTS), rd(TOAST_MSG) == sym["tc_refuse"], rd(CHANGES))
    want = {k: (kinds[k[0]] and FLEX, True, 1, True, 0) for k in refused}
    check(refused == want,
          f"[{name}] TC's admit hook refusing: from the list and SRC SETUP, on a STATIC and a TA track, its message "
          f"is shown, the track's machine is stored again, the Part and its copy are unchanged, no change hook "
          f"({refused})")
    # TC again on its own track is not asked; TB's limit is asked before TC's admit would be (TB has none)
    reset()
    wr(ADMIT_ANSWER, sym["tc_refuse"])
    track(4, "TC")
    track(4, "TC", SRAM)
    run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: 4, 4: rows["TC"], 8: PARTX + 0x22 + 4, 9: BANK})
    check((rd(ADMITS), rd(TOASTS), rd(CHANGES), rb(PARTX + 0x3C + 120, 3)) == (0, 0, 0, b"TC\x03"),
          f"[{name}] TC again on its own track: not asked, kept, no change hook")

    # 12. the Part's limit: TB (limit one) and TC (limit two) count together, at most PART_LIMIT a Part; TA
    # (no limit) is not counted
    lim = DECL["PART_LIMIT"]

    def commit(t, row, via="list"):
        if via == "list":
            run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: t, 4: row, 8: PARTX + 0x22 + t, 9: BANK})
        else:
            wr(SRC_CURSOR, row)
            run(sym["mc_src_commit"], 0x4005A61C, {0: 0, 2: t, 9: BANK})

    def part_of(*tracks):
        reset()
        for t, k in tracks:
            track(t, k)
            track(t, k, SRAM)

    out = {}
    for via in ("list", "src"):
        part_of((1, "TB"), (2, "TC"))
        track(4, "flex")
        commit(4, rows["TC"], via)
        out[via] = (rb(PARTX + 0x22 + 4)[0], rb(PARTX + 0x3C + 120, 3), rb(SRAM + 0x3C + 120, 3), rd(TOASTS),
                    rd(ADMITS), rd(CHANGES))
    check(lim == 2 and all(v == (FLEX, bytes(3), bytes(3), 1, 0, 0) for v in out.values()),
          f"[{name}] the Part's limit: with TB and TC on two tracks, TC (its own limit two) on a third, from the "
          f"list and SRC SETUP, shows MACHINE LIMIT and stores FLEX unsigned in both copies, before its admit "
          f"hook and with no change hook ({out})")
    part_of((1, "TB"), (2, "TC"))
    track(4, "flex")
    commit(4, rows["TA"])
    ta = (rb(PARTX + 0x3C + 120, 3), rd(TOASTS))
    part_of((1, "TB"), (2, "TC"))
    commit(1, rows["TC"])
    moved = (rb(PARTX + 0x3C + 30, 3), rb(SRAM + 0x3C + 30, 3), rd(TOASTS))
    part_of((1, "TB"), (2, "TC"))
    u.mem_write(PARTX + 0x30 + 60, b"\x66")
    commit(2, rows["TC"])
    again = (rb(PARTX + 0x3C + 60, 3), rb(PARTX + 0x30 + 60)[0], rd(TOASTS))
    check(ta == (b"TA\x01", 0) and moved == (b"TC\x03", b"TC\x03", 0) and again == (b"TC\x03", 0x66, 0),
          f"[{name}] the Part's limit: TA (not counted) takes a third track; TB's track becoming TC is not a "
          f"third; TC again on its own track keeps it ({ta}, {moved}, {again})")
    # a loaded Part keeps the first PART_LIMIT counted tracks in track order, and every TA track
    reset()
    for t, k in ((0, "TB"), (1, "TA"), (2, "TC"), (3, "TC"), (4, "TA"), (6, "TC")):
        track(t, k)
    u.mem_write(PARTX + 0x30 + 90, b"\x77")
    pc, x, _ = run(sym["mc_validate_entry"], DONE, stack=(DONE, PARTX))
    kept = [rb(PARTX + 0x3C + 30 * t, 3) for t in range(8)]
    check(pc == DONE and kept == [b"TB\x02", b"TA\x01", b"TC\x03", bytes(3), b"TA\x01", bytes(3), bytes(3),
                                  bytes(3)]
          and rb(PARTX + 0x30 + 90, 6) + rb(PARTX + 0x1E0 + 90, 6) == bytes(range(0x40, 0x4C)),
          f"[{name}] mc_validate: a Part with TB and three TC tracks keeps TB and the first TC, the rest unsigned "
          f"with FLEX's defaults; TA keeps both ({kept})")
    # mc_part_admit, in HOOKS' admit ABI: a0 = the Part', d0 = the track, a1 = the signature's place
    SIGAT = 0x4700E000
    keep = {1: 0x11111111, 2: 0x22222222, 3: 0x33333333, 4: 0x44444444, 5: 0x55555555, 6: 0x66666666,
            7: 0x77777777, 10: 0x4700E100, 11: 0x4700E200, 12: 0x4700E300, 13: 0x4700E400, 14: 0x4700E500}
    asked = {}
    for what, tracks, t, sig in (("third TC", ((1, "TB"), (2, "TC")), 4, b"TC\x03"),
                                 ("third TB", ((1, "TC"), (2, "TC")), 4, b"TB\x02"),
                                 ("second TB", ((1, "TB"),), 4, b"TB\x02"),
                                 ("second TC", ((1, "TB"),), 4, b"TC\x03"),
                                 ("TC over TC", ((1, "TB"), (2, "TC")), 2, b"TC\x03"),
                                 ("TA", ((1, "TB"), (2, "TC")), 4, b"TA\x01"),
                                 ("no signature", ((1, "TB"), (2, "TC")), 4, bytes(3))):
        part_of(*tracks)
        u.mem_write(SIGAT, sig + b"\x00")
        pc, x, dsp = run(sym["mc_part_admit"], DONE, {0: t, 8: PARTX, 9: SIGAT, **keep}, (DONE,))
        msg = bytes(u.mem_read(x[0], 16)).split(b"\0")[0] if x[0] else None
        regs_kept = all(x[i] == v for i, v in keep.items()) and x[8] == PARTX and x[9] == SIGAT
        asked[what] = (msg, pc == DONE and dsp == 4 and regs_kept)
    want = {"third TC": (b"MACHINE LIMIT", True), "third TB": (b"MACHINE LIMIT", True),
            "second TB": (b"MACHINE LIMIT", True), "second TC": (None, True), "TC over TC": (None, True),
            "TA": (None, True), "no signature": (None, True)}
    check(asked == want,
          f"[{name}] mc_part_admit (HOOKS' admit ABI): MACHINE LIMIT for a counted client's track past the Part's "
          f"limit or its own, 0 for one within both, for a client without a limit and for no signature; every "
          f"register but d0 kept ({asked})")

    # 13. HOOKS' admit table: MACHINES' mc_part_admit when a counted client is present, then each client's
    # admit hook; either turns its paste guard on
    hk = runpy.run_path(str(ROOT / "modules/hooks/manifest.py"))
    pres = lambda mods: tuple(c for c in clients if c[0] in mods)            # noqa: E731
    keys = {"MACHINES"} | set(rows)
    adm = hk["machine_admits"](keys, pres)
    alone = hk["machine_admits"](set(rows), pres)
    light = hk["machine_admits"]({"MACHINES", "TA", "TD"}, pres)
    check(adm == (("MACHINES", "mc_part_admit"), ("TC", "tc_mc_admit")) and alone == () and light == ()
          and hk["admits"](keys | {"WAVE CF"}, pres)[-1] == ("TC", "tc_mc_admit")
          and "paste_guard" in hk["bridged"]({"MACHINES", "GRANULAR"})
          and "paste_guard" not in hk["bridged"]({"MACHINES", "DRUMMER"})
          and hk["MC_LIMIT"] == lim,
          f"[{name}] HOOKS' admit table: MACHINES' mc_part_admit with a counted client present, then TC's admit "
          f"hook, after HOOKS' own machines' routines; none without MACHINES or with only clients without a "
          f"limit (TA, TD); HOOKS' paste guard on with GRANULAR (a limit), off with DRUMMER alone (none); "
          f"HOOKS' MC_LIMIT is PART_LIMIT ({adm})")

    # 14. each machine keeps its own knobs (machines.c knobs_change): FLEX's values stashed in NEIGHBOR's spare
    # bytes while a client holds the track, the client's parked there once it leaves
    own_knobs(u, sym, run, reset, track, rb, wr, rows, clients, name)

    # 15. HOOKS' SRC page paste (modules/hooks hk_pg_page): mc_page_change(Part', track, machine, signature)
    # makes the change the page carries as the list does, before stock's store writes the page's values
    page_paste(u, sym, run, reset, track, rb, rows, clients, name)


def page_paste(u, sym, run, reset, track, rb, rows, clients, name):
    K1, K2, N1 = 0x30, 0x1E0, 0x3C
    SIGAT = 0x4700E000
    X = bytes([4, 127, 0, 99, 1, 64, 3, 1, 1, 0, 4, 127])
    sig = {c[0]: c[2] for c in clients}

    def change(t, m, s):
        u.mem_write(SIGAT, s + b"\x00")
        pc, _x, _d = run(sym["mc_page_change"], DONE, stack=(DONE, PARTX, t, m, SIGAT))
        return pc == DONE

    def both(t, want):
        return all(rb(a + K1 + 30 * t, 6) + rb(a + K2 + 30 * t, 6) == want for a in (PARTX, SRAM))

    def sigs(t):
        return rb(PARTX + N1 + 30 * t, 3), rb(SRAM + N1 + 30 * t, 3)

    def start(kind):
        reset()
        for a in (PARTX, SRAM):
            track(4, kind, a)
            u.mem_write(a + K1 + 120, X[:6])
            u.mem_write(a + K2 + 120, X[6:])
            u.mem_write(a + 0x11A + 96, POISON)                        # LFO and AMP: a change resets them

    def as_list(kind, row, m, s):
        """mc_page_change from kind's track == mc_commit(row) from the same start: both copies, the hooks."""
        start(kind)
        ran = change(4, m, s)
        got = rb(PARTX, 0x18B2), rb(SRAM, 0x18B2), rd(SIGNS), rd(CHANGES)
        start(kind)
        run(sym["mc_commit"], DONE, stack=(DONE, PARTX, 4, row))
        return ran and got == (rb(PARTX, 0x18B2), rb(SRAM, 0x18B2), rd(SIGNS), rd(CHANGES))

    POISON = bytes(range(0x11, 0x1D))
    rd = lambda a: int.from_bytes(rb(a, 4), "big")                    # noqa: E731
    listed = (as_list("flex", rows["TB"], FLEX, sig["TB"]), as_list("TB", FLEX, FLEX, bytes(3)),
              as_list("TB", 0, 0, sig["TB"]))
    start("flex")
    ran = change(4, FLEX, sig["TB"])                                  # TB's page onto a FLEX track
    reset_amp = all(rb(a + 0x11A + 96, 12) != POISON for a in (PARTX, SRAM))
    enter = (ran, sigs(4) == (sig["TB"], sig["TB"]), both(4, DEFAULTS["TB"]), reset_amp, rd(SIGNS) == 2)
    u.mem_write(PARTX + 0x11A + 96, POISON)
    u.mem_write(SRAM + 0x11A + 96, POISON)
    ran = change(4, FLEX, bytes(3))                                   # FLEX's page onto the TB track
    leave = (ran, sig["TB"] not in sigs(4), both(4, X),                  # TB's knobs parked there
             all(rb(a + 0x11A + 96, 12) != POISON for a in (PARTX, SRAM)))
    change(4, FLEX, sig["TB"])
    ran = change(4, 0, sig["TB"])                                     # STATIC's page: TB's signature is FLEX's
    static = (ran, sig["TB"] not in sigs(4), both(4, X))
    reset()
    track(4, "static")
    track(4, "static", SRAM)
    ran = change(4, 0, bytes(3))                                      # no client either side: nothing
    none = (ran, rb(PARTX, 0x18B2) == bytes(0x18B2) and rb(SRAM, 0x18B2) == bytes(0x18B2))
    check(all(listed) and all(enter) and all(leave) and all(static) and all(none),
          f"[{name}] mc_page_change: TB's FLEX page onto a FLEX track signs it in both copies with TB's defaults "
          f"(FLEX's values stashed), AMP and LFO reset and TB's sign hook run, exactly as mc_commit from the same start "
          f"(the list's change; also leaving for FLEX and STATIC); FLEX's page onto it unsigns it with FLEX's values back (TB's parked); STATIC's "
          f"page unsigns it too (a client's signature is its base's); a stock page onto a stock track writes nothing "
          f"({listed}, {enter}, {leave}, {static}, {none})")


def own_knobs(u, sym, run, reset, track, rb, wr, rows, clients, name):
    K1, K2, N1, N2 = 0x30, 0x1E0, 0x3C, 0x1EC          # FLEX's bytes and NEIGHBOR's, + 30 * track
    defaults = {c[0]: DEFAULTS[c[0]] for c in clients}
    flex_def = bytes(range(0x40, 0x4C))
    X = bytes([4, 127, 0, 99, 1, 64, 3, 1, 1, 0, 4, 127])            # FLEX: PTCH 4, TSTR 4 (VARI), the edges
    Y = bytes([10, 20, 30, 40, 50, 60, 2, 0, 5, 70, 4, 80])         # TB within its page's ranges
    # TB's page: knob 0 from 4, 121 values; knob 8 hidden (count 0) but parked in three bits (TEST_PARK_BITS)
    tb_counts, tb_mins = [121, 128, 128, 128, 128, 128, 4, 2, 0, 128, 5, 128], [4] + [0] * 11

    def pages():
        for k in range(12):
            wr(PAGES["TB"] + 0x9A + 4 * k, tb_counts[k])
            wr(PAGES["TB"] + 0x6A + 4 * k, tb_mins[k])
            wr(PAGES["TD"] + 0x9A + 4 * k, 0 if k == 3 else 128)
            wr(PAGES["TD"] + 0x6A + 4 * k, 0)

    def put(t, v, parts=(PARTX, SRAM)):
        for a in parts:
            u.mem_write(a + K1 + 30 * t, v[:6])
            u.mem_write(a + K2 + 30 * t, v[6:])

    def get(t, a=PARTX):
        return rb(a + K1 + 30 * t, 6) + rb(a + K2 + 30 * t, 6)

    def nbs(t, a=PARTX):
        return rb(a + N1 + 30 * t, 6) + rb(a + N2 + 30 * t, 6)

    def commit(t, row):
        run(sym["mc_main_commit"], 0x40079822, {0: 0, 1: t, 4: row, 8: PARTX + 0x22 + t, 9: BANK})

    def both(t, want):
        return get(t) == want and get(t, SRAM) == want

    def safe(t, a=PARTX):
        """NEIGHBOR's bytes as VARISPEED, BLACKPYRAMIDS_303 and the signature test read them: every byte
        <= 0x7f; on an unsigned track byte 1 not 0 (VARISPEED's old park), byte 0 not 'P' (the voice's mark),
        no signature's shape."""
        b = nbs(t, a)
        sig_shape = 0x41 <= b[0] <= 0x5A and b[0] != 0x50 and 0x41 <= b[1] <= 0x5A and b[2] == 1
        return all(x <= 0x7F for x in b) and b[1] != 0 and b[0] != 0x50 and not sig_shape

    def parked(t, key, a=PARTX):
        b = nbs(t, a)
        return b[1] == 1 + DECL["park_id"](next(c[2] for c in clients if c[0] == key)) and b[0] <= 0x3F

    reset()
    pages()
    track(4, "flex")
    track(4, "flex", SRAM)
    put(4, X)
    commit(4, rows["TB"])
    enter = (both(4, defaults["TB"]), rb(PARTX + N1 + 120, 3) == b"TB\x02",
             all(x <= 0x7F for x in nbs(4) + nbs(4, SRAM)))
    put(4, Y)
    commit(4, FLEX)
    back = (both(4, X), safe(4) and safe(4, SRAM), parked(4, "TB") and parked(4, "TB", SRAM),
            rb(0x80000810 + 72 * 4, 6) == X[:6] and rb(0x80000810 + 72 * 4 + 0x20, 6) == X[6:])
    held = nbs(4)
    commit(4, 0)                                                       # STATIC: the park stays
    static = nbs(4) == held
    commit(4, rows["TB"])
    again = (both(4, Y), rb(PARTX + N1 + 120, 3) == b"TB\x02")
    commit(4, FLEX)
    twice = both(4, X)
    check(all(enter) and all(back) and static and all(again) and twice,
          f"[{name}] own knobs: FLEX -> TB gives TB its defaults and stashes FLEX's values (TSTR 4, PTCH 4, 127s); "
          f"TB -> FLEX gives FLEX's values back in both copies and the live lane and parks TB's, in bytes every "
          f"reader leaves alone; STATIC keeps the park; FLEX -> TB finds TB's knobs, hidden knob 8 included; "
          f"TB -> FLEX finds FLEX's again ({enter}, {back}, {static}, {again}, {twice})")
    # a track signed before MACHINES kept a stash: FLEX's defaults, as before
    reset()
    pages()
    track(4, "TB")
    track(4, "TB", SRAM)
    put(4, Y)
    commit(4, FLEX)
    check(both(4, flex_def) and parked(4, "TB"),
          f"[{name}] own knobs: a TB track with no stash gives FLEX its defaults, and parks TB's knobs")
    # TA keeps bytes of its own in NEIGHBOR's (as DRUMMER): its defaults, FLEX's stash and a park cleared
    reset()
    pages()
    track(4, "flex")
    track(4, "flex", SRAM)
    put(4, X)
    commit(4, rows["TB"])
    commit(4, rows["TA"])
    from_tb = (both(4, defaults["TA"]), nbs(4)[3:] == bytes(9) and nbs(4, SRAM)[3:] == bytes(9))
    commit(4, FLEX)
    ta_flex = both(4, flex_def) and nbs(4)[3:] == bytes(9)
    reset()
    pages()
    track(4, "flex")
    track(4, "flex", SRAM)
    commit(4, rows["TB"])
    commit(4, FLEX)
    commit(4, rows["TA"])
    from_park = nbs(4)[3:] == bytes(9) and nbs(4, SRAM)[3:] == bytes(9)
    check(all(from_tb) and ta_flex and from_park,
          f"[{name}] own knobs: TA (keeps its own NEIGHBOR bytes) starts from its defaults with FLEX's stash or a "
          f"park cleared, and gives FLEX its defaults ({from_tb}, {ta_flex}, {from_park})")
    # the validator unsigns a second TB with FLEX's values back and TB's parked: the track finds them again
    reset()
    pages()
    for t in (1, 5):
        track(t, "flex")
        track(t, "flex", SRAM)
    put(5, X)
    commit(5, rows["TB"])
    put(5, Y)
    u.mem_write(PARTX + 0x3C + 30, b"TB\x02")                          # a loaded Part: a TB track before it
    u.mem_write(PARTX + 0x22 + 1, b"\x01")
    run(sym["mc_validate_entry"], DONE, stack=(DONE, PARTX))
    val = (get(5) == X, parked(5, "TB"))
    commit(1, FLEX)
    u.mem_write(SRAM, rb(PARTX, 0x18B2))                                # the battery copy as the load left it
    commit(5, rows["TB"])
    check(all(val) and both(5, Y),
          f"[{name}] own knobs: the validator's unsigned TB track plays FLEX's values and keeps TB's knobs, "
          f"which come back with TB ({val})")
    if "TC" in rows:
        # TB -> TC (a change hook): FLEX's values back before TC's hook; TC's takes the room, TB starts fresh
        reset()
        pages()
        track(4, "flex")
        track(4, "flex", SRAM)
        put(4, X)
        commit(4, rows["TB"])
        put(4, Y)
        commit(4, rows["TC"])
        tc = both(4, X)
        commit(4, FLEX)
        tc_flex = both(4, X)
        commit(4, rows["TB"])
        check(tc and tc_flex and both(4, defaults["TB"]),
              f"[{name}] own knobs: TB -> TC (a change hook) gives FLEX's values back before TC's hook, TC -> FLEX "
              f"leaves them to TC's hook, and TB, whose park TC's signature took, starts from its defaults")
    if "TD" in rows:
        # TB -> TD: FLEX's stash kept, TD from its defaults; TD's page: knob 3 hidden, knobs past 76 bits
        reset()
        pages()
        track(4, "flex")
        track(4, "flex", SRAM)
        put(4, X)
        commit(4, rows["TB"])
        put(4, Y)
        commit(4, rows["TD"])
        td = both(4, defaults["TD"])
        Z = bytes(range(101, 113))
        put(4, Z)
        commit(4, FLEX)
        td_flex = both(4, X)
        commit(4, rows["TD"])
        want = bytes(defaults["TD"][k] if k in (3, 11) else Z[k] for k in range(12))
        check(td and td_flex and both(4, want),
              f"[{name}] own knobs: TB -> TD keeps FLEX's stash and starts TD from its defaults; TD -> FLEX gives "
              f"FLEX's values back; TD again finds its knobs but the one its page hides and the one past the "
              f"park's 76 bits ({get(4).hex()} vs {want.hex()})")


def real_clients():
    """The real clients as linked by the build: every name MACHINES's tables give resolves."""
    import re
    keys = {c[0] for c in DECL["CLIENTS"]} | {"MACHINES", "STORE", "PAGES", "MEMORY"}
    inc = DECL["machines_inc"](keys)
    words = {w.strip() for line in inc.splitlines() if ".long" in line for w in line.split(".long")[1].split(",")}
    want = sorted(w for w in words if w and not w.isdigit() and not w.startswith(("0x", "mc_name_")))
    known = registry.modules()
    defined = set()
    for k in (c[0] for c in DECL["CLIENTS"]):
        for u in known[k].linked:
            text = (ROOT / u.source).read_text()
            defined |= {w for w in want if f"{w}:" in text or re.search(rf"\.set\s+{re.escape(w)}\s*,", text)}
    check(set(want) == defined, f"the real clients define every hook their entries name ({', '.join(want)})")


def installed(remix):
    img_path, elf = ROOT / "out/mainos_bus.bin", ROOT / "out/platform/runtime/runtime.elf"
    if not img_path.exists() or not elf.exists():
        print("  [SKIP] installed: no built image")
        return
    r = registry.remix(remix)
    if "MACHINES" not in r.modules:
        print(f"  [SKIP] installed: remix {remix} has no MACHINES")
        return
    img = img_path.read_bytes()
    side = img_path.with_suffix(".remix")
    if side.exists() and side.read_text().split()[0] != r.name:
        print(f"  [SKIP] installed: out/mainos_bus.bin is {side.read_text().split()[0]}, not {r.name}")
        return
    sym = {f[2]: int(f[0], 16) for f in (line.split() for line in
           subprocess.check_output(["m68k-elf-nm", str(elf)], text=True).splitlines()) if len(f) == 3}
    if "mc_machine_name" not in sym:
        print("  [SKIP] installed: the built image is not this remix's")
        return
    rd = lambda a: int.from_bytes(img[a - BASE_IMG:a - BASE_IMG + 4], "big")   # noqa: E731
    bad = [hex(d.site) for d in MC.detours
           if img[d.site - BASE_IMG:d.site - BASE_IMG + 2] not in (b"\x4e\xf9", b"\x4b\xf9")
           or rd(d.site + 2) != sym[d.symbol]]
    check(not bad, f"[{remix}] each of MACHINES's {len(MC.detours)} sites reaches its stub{f' {bad}' if bad else ''}")
    n = len(DECL["present"](set(r.modules)))
    pokes = DECL["pokes"](n)
    bad = [hex(pk.addr) for pk in pokes if img[pk.addr - BASE_IMG:pk.addr - BASE_IMG + len(pk.write)] != pk.write]
    check(not bad, f"[{remix}] the machine list has {5 + n} rows: each of the {len(pokes)} pokes in the image"
                   f"{f' {bad}' if bad else ''}")
    refs = DECL["pb_refs"](n)
    if refs:
        bad = [hex(sr.addr) for sr in refs if rd(sr.addr) != sym[sr.symbol]]
        check(not bad, f"[{remix}] grown mc_pb_table: all {len(refs)} stock PB_TABLE operands point at mc_pb_table"
                       f"{f' {bad}' if bad else ''}")
    else:
        bad = [hex(at) for at in DECL["PB_SITES"] if rd(at) != PB_TABLE]
        check(not bad, f"[{remix}] <= 3 clients: stock PB_TABLE operands stay at 0x400d5f38{f' {bad}' if bad else ''}")


def main():
    for n, what in ((0, "no client"), (1, "one client"), (2, "two clients"),
                    (3, "three clients"), (4, "four clients (grown mc_pb_table)")):
        print(f"machines: MACHINES under Unicorn, {what}")
        unicorn(TEST_CLIENTS[:n])
    print("machines: the real clients")
    real_clients()
    print("machines: the installed image")
    installed(sys.argv[1] if len(sys.argv) > 1 else "machines")
    print(f"machines: {'FAIL' if fails else 'PASS'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
