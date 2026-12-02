#!/usr/bin/env python3
"""LFO PHASE SMOOTH on its own under Unicorn: what each engine hook hands its
engine for every PHS and SMT against the integer model
(modules/lfo-phase-smooth/lfo_phase_smooth_ref.py), and the page and the
file with the firmware they call played by the gate.

    python3 tools/verify/verify_lfo_phase_smooth_unit.py

No OS image, project or boot is used.

The engines' hooks: unit.s is assembled and linked at a scratch address with
a waveform handler of the gate's own that records what it is called with.
Each hook is entered with the registers and stack its engine has at the
detour and runs until it jumps back into stock.
  1. lp_call (audio), PHS 0: the handler is called once with the engine's
     phase, the flag stock's two displaced instructions make, the state
     record in a0 and the engine's two stack arguments where stock's
     handlers read them.
  2. lp_call, PHS 1..127, over phases round a cycle, both rests, three TRIG
     control records (free, restarted by a trig, a mode that stops) and two
     step sizes: the handler sees the phase moved on by PHS / 128 of a
     cycle; its flag is set on the pass the moved phase comes round, or on a
     trig, and never in a mode that stops; the engine's phase is back in
     the record afterwards.
  3. lp_value (audio), SMT 0: the engine gets the LFO's value and the held
     value is not touched. SMT 1..127: over a run of values (full swings
     both ways, small steps, a random walk) the value handed over and the
     held value are the model's after every pass, for LFOs 0, 5 and 23,
     each on its own held value and no other.
  4. The model itself: the held value reaches a full swing's target to a
     unit, both ways (every SMT to 96, and 127), never passes it, and
     after 2^(SMT / 8) passes has left what taking 2^-(SMT / 8) of the rest
     each pass leaves, within 3 %.
  5. lp_mcall (MIDI): the same as 1 and 2 in the MIDI engine's registers,
     over its eight TRIG modes and the flags the engine makes (none, the
     phase came round, a trig's bits): a trig's bits are kept, and the pass
     the moved phase comes round is flagged in the modes whose phase comes
     round.
  6. lp_mvalue (MIDI): the engine gets the model's value, shifted and
     multiplied by DEP as the displaced instructions do; with no smoothing
     the held value follows the LFO's.
  7. The MIDI engine's share: SMT less 8 log2 of the two engines' pass
     rates, to the nearest, at every tempo from 30 to 300 BPM, so an SMT
     takes the same time on a MIDI track as on an audio track, within 12 %.
Every hook must keep the registers its engine still reads, and the stack.

The page and the file: the checked-in lfo_phase_smooth_unit.s (page.c,
unit.s and hooks.s; it must be what generate.py writes) is linked whole.
The stock routines it calls and STORE's file calls are addresses the gate
answers: windows and layers are recorded, text is kept as drawn, files live
in a dictionary. The stock variables it reads are memory the gate sets.
  8. lp_page_tick fills both engines' tables for each track from the Part
     the track plays (its own bank and Part, the engine's when it has none,
     nothing when neither is one): the audio engine's SMT as it is, with a
     held value from the LFO's where SMT is 0; the MIDI engine's less the
     share of the tempo played. lp_midi_shift is the model's at every
     tempo.
  9. The page: opened once, as a 60 x 57 window over the LFO page's knobs
     with its layer pushed; it draws the six labels and the values of the
     track and Part the pages edit; an encoder turns its own byte of that
     Part and no other, stops at 0 and 127, and marks the file to write
     only when a value moved. Opened in MIDI mode it shows and turns the
     MIDI track's bytes. The tick follows another track or Part and closes
     the page off the LFO page, in the other mode, under a dialog, under a
     SETUP window, and while a trig (GRID RECORDING) or a scene is held.
     Closed, an encoder changes nothing.
 10. lfophs.work: written only when a value moved, as 'LFPS', version 1,
     12288, the CRC-32 of a copy of the table, then the copy (768 bytes a
     bank: its four Parts, then the copy PART SAVE made of each); read back
     before a load of every bank; a missing file is every Part at 0. A file
     with another magic, version or length (a table with no saved copies
     among them), a wrong CRC or a short payload is refused to STORE
     as client 12, read as nothing and never written over, until STORE's
     prompt answers: replace it, or back it up first. A failed write stays
     to be written. The project store copies it to lfophs.strd and a reload
     copies it back, or starts every Part at 0. Part Clear clears that Part
     of the current bank and its saved copy.
 11. The entries PAGES calls keep d2-d7 and a2-a6.
 12. The current bank in battery RAM (CS1, played by a page of memory whose
     writes are recorded in order). STORE's tocs1 copies that bank's four
     Parts and their saved copies to 0x100fbab0: no magic first, then the
     bank, the copy and its sum, 'LPCS' last, and nothing beside those 784
     bytes; the interrupt
     mask is left as found. A copy that finds one running writes nothing
     and asks it for another pass; a copy asked so (another task played at
     the write of the sum) makes that pass for the bank asked last and
     sets the magic once. fromcs1 takes a whole copy of the bank into the
     table and marks the file due; with no magic, another bank, a wrong
     sum or a changed byte it takes nothing, and the load that follows
     reads that bank from the file with the others. A load of some banks
     reads those and leaves the rest. A turn that moves a value, and Part
     Clear, copy the current bank and mark the bank edited, in RAM and in
     CS1, as a stock edit does; a turn also marks its Part not saved, in
     both, and leaves the other Parts' marks. A new project and a reload
     leave the copy as the table then is.
 13. PART SAVE and RELOAD (STORE's partsaved and partreloaded): the first
     copies that Part of the current bank over its saved copy, the second
     the saved copy back over the Part, and neither moves another byte; the
     file is due, CS1 has the bank with it, the bank is marked edited, and
     the page open on the Part shows what came back. lp_page_tick plays a
     Part's values, never its saved copy's.
 14. STORE's partreloaded on its own: modules/store/store.s assembled with
     the tables of a remix of STORE and this module, its wrapper entered as
     the detour at the tail of stock's Part Reload enters it. After a
     reload (stock's result 1) the unit's handler is called once with the
     Part; with no saved copy (result 0) it is not; the registers stock
     saved come back from its frame, the others and the result are kept
     whatever the handler leaves, and the routine returns to its caller.
 15. A Part copied, pasted and undone (EVENTS' edit.copy_pre, called before
     stock's own copy with its destination, source and length). A Part to
     stock's clipboard, or to its undo buffer, keeps the Part's 96 bytes
     beside that buffer and moves nothing else. The clipboard or the undo
     buffer over a Part puts the kept bytes in the Part: its saved copy and
     every other byte stay, the file is due, CS1 has the bank, the bank is
     marked edited and the open page shows the values. Any other copy
     changes nothing: another length, the Part's copy in CS1, an address
     that is not the start of one of the bank's four Parts, a copy between
     the two buffers or between two Parts.
 16. A bank saved and reloaded on its own (STORE's bankcopy, called after
     stock's copy of a file with the path copied to and the path copied
     from). A bank's .work to its .strd (SAVE CUR BANK): lfophs.strd takes
     that bank's 768 bytes from the table and keeps its other banks, or is
     written with the others at 0 when there is none or it is not the
     unit's; a bank stored as it is already is read and not written. A
     bank's .strd to its .work (RELOAD CUR BANK): the table's bank is
     lfophs.strd's, at 0 with nothing stored; lfophs.work is written for the
     load that follows; CS1 has the bank when it is the current one; the
     bank is not marked edited; the open page shows the values. A reload
     stock had no .strd for changes nothing. Any other copy changes nothing
     and opens no file: another file, two banks, two files of one kind, a
     number that is not 01..16, a name that only ends like a bank's. With
     lfophs.work refused neither touches a file.
 17. Locks, with LFO PHASE SMOOTH LOCKS in the remix (the unit linked a
     second time as that remix builds it, PAGES' locks unit played by the
     gate). PAGES' callbacks: lp_lk_ctx is page 2 on the page's track for
     the open audio page and none otherwise; lp_lk_turn moves a slot's
     value in 0..127 and refuses a seventh slot or another page;
     lp_lk_part is the edited Part's value; lp_lk_redraw draws the open
     page. With a trig or a scene held the audio page stays open, the MIDI
     tracks' page closes, and a slot with a lock shows the lock, marked.
     lp_page_tick gives the audio engine what pg_lk_value answers for each
     of a track's six values, asked with the Part's as base. lp_lk_built
     hands the step built before on a track to pg_lk_step, with its trig,
     once, and nothing at a rebuild (the stopped sequencer, an edit). Built without the locks, the unit links with no symbol of
     PAGES' locks, the page closes while a trig or a scene is held and
     the engine gets the Part's values.
 18. LFO PHASE SMOOTH LOCKS' detour on its own (its step.s, entered as the
     detour at the entry of stock's step builder 0x4009d1e8 enters it):
     lp_lk_built is called once with the builder's track, bank, pattern,
     step and n, and the builder goes on at 0x4009d1f0 with every register as
     its caller left it, the frame its two displaced instructions make,
     and its arguments in place.

Controls: lp_value's run compared against the model for another SMT fails;
the engines' tables compared with the Part beside the one played differ.

SKIPs without unicorn or the m68k binutils. What it cannot see: that the
engines reach the hooks with these registers, a real waveform, the sound,
the screen as stock draws it, STORE's own CRC and card, the keys
(verify_lfo_phase_smooth, under the port).
"""
import math
import pathlib
import random
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
import gatekit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules/lfo-phase-smooth"))
import lfo_phase_smooth_ref as ref  # noqa: E402
from lfo_phase_smooth_ref import CYCLE  # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
    from unicorn import m68k_const as M
except ImportError:
    print("  [SKIP] verify_lfo_phase_smooth_unit: no unicorn (the .venv: make emu-setup)")
    sys.exit(0)

SRC = ROOT / "modules/lfo-phase-smooth/unit.s"
AT = 0x40300000                 # the unit and the gate's handler, linked here
STATE = 0x40320000              # an LFO's state record
RECORD = 0x40321000             # a TRIG mode's control record
STACK = 0x40330000
CALL_BACK, VALUE_BACK = 0x4000d024, 0x4000d05a
MCALL_BACK, MVALUE_BACK = 0x40003f60, 0x40003fac     # the MIDI engine's
FULL = 0x800000
MASK = 0xffffffff
OUTPUT = 0x00abcdef
# A handler that records what it is called with, writes an output, and changes what a handler may.
HANDLER = """
        .text
        .global t_handler, t_seen
t_handler:
        move.l  (%a0),%d1
        move.l  %d1,(t_seen).l
        move.l  %d0,(t_seen+4).l
        move.l  %a0,(t_seen+8).l
        move.l  4(%sp),%d1
        move.l  %d1,(t_seen+12).l
        move.l  8(%sp),%d1
        move.l  %d1,(t_seen+16).l
        addq.l  #1,(t_seen+20).l
        move.l  #0x00abcdef,%d1
        move.l  %d1,4(%a0)
        moveq   #-1,%d0
        moveq   #-1,%d1
        suba.l  %a0,%a0
        suba.l  %a1,%a1
        rts
        .data
        .balign 4
t_seen: .fill   6, 4, 0
"""
# ---- the whole unit: the addresses the gate answers for, and the stock variables page.c reads
WHOLE = ROOT / "modules/lfo-phase-smooth/lfo_phase_smooth_unit.s"
STUB = 0x40200000
STORE = {n: STUB + 16 * i for i, n in enumerate(("store_path", "store_fopen", "store_fread", "store_fwrite", "store_fclose",
                                                 "store_crc32", "store_refuse"))}
LOCKS_API = {n: STUB + 0x80 + 16 * i for i, n in enumerate(("pg_lk_step", "pg_lk_value", "pg_lk_shown"))}    # PAGES' locks unit, played here
LK_PAGE, PATTERNS = 2, 0x400e21e0               # the page's id in PAGES' LOCKS; bank 0's patterns (0x9b340 a bank, 0x8ed8 a pattern, 0x91a a track)
RETURN = STUB + 0x100
STOCK = {0x4005829c: "wcreate", 0x40055db4: "wdestroy", 0x40031494: "lpush", 0x4003146c: "lpop", 0x40035624: "clear",
         0x40012bd8: "text", 0x40012f30: "twidth", 0x40012254: "fill", 0x40016388: "fcopy"}
CUR_TRACK, CUR_PART, CUR_BANK, MIDI_MODE = 0x100b14cc, 0x100b14cf, 0x80000002, 0x80000012
PLAY_BANK, MPLAY_BANK, APPLIED, LFO_VALUE, TEMPO24 = 0x8000182a, 0x8000666e, 0x80001828, 0x800010f0, 0x8000181c
PAGE_SHOWN, SETUP, DIALOG, TRIGS_HELD, SCENE_HELD = 0x460d1684, 0x400bcd14, 0x460e5cd0, 0x460d174a, 0x460d169c
CS1, CS1_B, CS1_MAGIC, EDITED = 0x100fbab0, 784, b"LPCS", 0x100f8598     # battery RAM: the current bank's copy; stock's copy of the bank's edited flag
BANK_PTR, BANK_EDITED, BLOB = 0x46c82456, 0x9b332, 0x46c65000          # -> the current bank in RAM, its edited flag; the gate's bank
PART_LEN, PARTS_AT, PARTS_CS1 = 0x18b2, 0x8ed80, 0x100a4ece    # stock's Part; a bank's four Parts in RAM, the current bank's in CS1
CLIP, UNDO = 0x460c8122, 0x460bf218             # stock's clipboard and its undo buffer
UNSAVED, UNSAVED_CS1 = 0x95048, 0x100b145e      # a bank's Parts edited since their PART SAVE, a bit a Part: in the bank, and stock's copy in CS1
RAM = (0x100b1000, 0x80000000, 0x80001000, 0x80006000, 0x460d1000, 0x460e5000, 0x46c7c000, 0x400bc000,
       CS1 & ~0xfff, EDITED & ~0xfff, BANK_PTR & ~0xfff, (BLOB + BANK_EDITED) & ~0xfff, (BLOB + UNSAVED) & ~0xfff,
       (PATTERNS + 2 * 0x9b340 + 3 * 0x8ed8 + 5 * 0x91a) & ~0xfff)   # bank 3's pattern 4, tracks 6 and 7: their trigs
SETUP_RECORD, WINDOW = 0x40322000, 0x40323000
KIND_B, PART_B, CLIENT = 2 * ref.LFOS, 4 * ref.LFOS, 12         # a Part: the audio tracks' 48 bytes, the MIDI tracks'
SAVED_B = 4 * PART_B            # a bank in the table: its four Parts, then the copy PART SAVE made of each
BANK_B = 2 * SAVED_B
FILE_B = 16 * BANK_B
DIR = "/SET/PROJECT"
WORK, STRD, BAK = (f"{DIR}/lfophs.{e}" for e in ("work", "strd", "bak"))
KEPT = ("d2", "d3", "d4", "d5", "d6", "d7", "a2", "a3", "a4", "a5", "a6")

REGS = {**{f"d{n}": getattr(M, f"UC_M68K_REG_D{n}") for n in range(8)},
        **{f"a{n}": getattr(M, f"UC_M68K_REG_A{n}") for n in range(7)}}

GATE = gatekit.Gate()
check = GATE.check


def assemble(d):
    d = pathlib.Path(d)
    (d / "t.s").write_text(HANDLER)
    for name, src in (("u", SRC), ("t", d / "t.s")):
        subprocess.run(["m68k-elf-as", "-mcpu=54455", "-o", str(d / f"{name}.o"), str(src)], check=True)
    subprocess.run(["m68k-elf-ld", "-N", "-Ttext", hex(AT), "-e", "lp_call", "-o", str(d / "u.elf"), str(d / "u.o"), str(d / "t.o")],
                   check=True, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(d / "u.elf"), str(d / "u.bin")], check=True)
    nm = subprocess.check_output(["m68k-elf-nm", str(d / "u.elf")], text=True)
    return (d / "u.bin").read_bytes(), {ln.split()[2]: int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3}


class Unit:
    def __init__(self, code, syms):
        self.syms = syms
        uc = self.uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(M.UC_CPU_M68K_CFV4E)
        uc.mem_map(AT, STACK + 0x1000 - AT)             # the unit, the records, the stack
        uc.mem_map(CALL_BACK & ~0xfff, 0x1000)          # the audio engine's ways back are in one page of stock,
        uc.mem_map(MCALL_BACK & ~0xfff, 0x1000)         # the MIDI engine's in another
        uc.mem_write(AT, code)
        self.left = None
        for stop in (CALL_BACK, VALUE_BACK, MCALL_BACK, MVALUE_BACK):
            uc.hook_add(UC_HOOK_CODE, self._stop, begin=stop, end=stop)

    def _stop(self, uc, addr, _size, _data):
        self.left = addr
        uc.emu_stop()

    def longs(self, at, n):
        return list(struct.unpack(f">{n}I", self.uc.mem_read(at, 4 * n)))

    def table(self, name, values, size=1):
        self.uc.mem_write(self.syms[name], b"".join(v.to_bytes(size, "big", signed=v < 0) for v in values))

    def enter(self, symbol, stack, free, **regs):
        """Run `symbol` on `stack` (longs from sp up) with `regs` set -> (where it left, the registers by name,
        the registers outside `free` that it changed, how far sp moved)."""
        uc = self.uc
        sp = STACK - 4 * len(stack)
        uc.mem_write(sp, struct.pack(f">{len(stack)}I", *(v & MASK for v in stack)))
        uc.reg_write(M.UC_M68K_REG_SR, 0x2000)          # supervisor first: a7 written after it is the stack in use
        before = {name: regs.get(name, 0x5a000000 + n) & MASK for n, name in enumerate(REGS)}
        for name, reg in REGS.items():
            uc.reg_write(reg, before[name])
        uc.reg_write(M.UC_M68K_REG_A7, sp)
        self.left = None
        uc.emu_start(self.syms[symbol], 0, count=10_000)
        after = {name: uc.reg_read(reg) for name, reg in REGS.items()}
        return self.left, after, [n for n in REGS if n not in free and after[n] != before[n]], uc.reg_read(M.UC_M68K_REG_A7) - sp


def call(unit):
    uc = unit.uc
    free = ("d0", "d1", "d3", "d4", "d6", "a0", "a1")   # a handler's own four, and what stock reloads
    # control records: (name, byte 14, byte 15, what stock's `orl` has left in d0 for a pass that came round or did not)
    records = (("free", 0, 0xff), ("restarted by a trig", 1, 0xff), ("a mode that stops", 0, 0))
    phases = [0, 1, 0x1234, 0x1fffff, 0x3fffff, 0x400000, 0x400001, 0x7ffff0, 0x7fffff, 0x800000]
    wrong, broke = {False: [], True: []}, set()
    for counter in (0, 11, 23):
        for phs in (0, 1, 31, 32, 64, 96, 127):
            unit.table("lp_phase", [phs if i == counter else (0 if phs else 99) for i in range(ref.LFOS)])
            near = [(CYCLE - (phs << 16) + d) % (CYCLE + 1) for d in (-0x50, -1, 0, 1, 0x50, 0x20000)] if phs else []
            for name, b14, b15 in records:
                for step in (0x40, 0x17c00):
                    for p in phases + near:
                        for came_round in (0, MASK):
                            uc.mem_write(STATE, struct.pack(">7I", p, 0x1111, 0x2222, 3, 5, 6, 0x7777))
                            uc.mem_write(RECORD, struct.pack(">3I4B", 0x800000, 0, 0x7fffff, 8, 0xff, b14, b15))
                            uc.mem_write(unit.syms["t_seen"], bytes(24))
                            left, _r, b, moved = unit.enter("lp_call", [step, counter], free, d0=came_round | b14, d3=b15,
                                                            a1=unit.syms["t_handler"], a3=STATE, a6=RECORD)
                            saw, flag, a0, arg1, arg2, calls = unit.longs(unit.syms["t_seen"], 6)
                            want = (ref.seen(p, phs), ref.restart(p, phs, step, (came_round | b14) & b15, b14, b15))
                            state = unit.longs(STATE, 7)
                            broke |= set(b) | ({"the stack"} if moved else set())
                            if (left, saw, flag, a0, arg1, arg2, calls) != (CALL_BACK, *want, STATE, step, counter, 1) \
                                    or state != [p, OUTPUT, 0x2222, 3, 5, 6, 0x7777]:
                                wrong[bool(phs)].append(f"LFO {counter} PHS {phs} phase {p:#x} step {step:#x} {name}: saw {saw:#x} flag {flag:#x}, "
                                                        f"want {want[0]:#x} {want[1]:#x}; the record after {[hex(v) for v in state[:2]]}")
    check("lp_call at PHS 0 calls the handler as stock does", not wrong[False], "; ".join(wrong[False][:2]))
    check("lp_call at PHS 1..127 shows the handler the moved phase, makes its flag, and puts the engine's phase back",
          not wrong[True], "; ".join(wrong[True][:2]))
    check("lp_call keeps the registers the engine still reads, and the stack", not broke, ", ".join(sorted(broke)))


def swings(rng):
    """Values an LFO hands over: full swings both ways, small steps, then a random walk."""
    out = [-FULL] * 30 + [FULL] * 60 + [-FULL] * 60 + [100] * 20 + [101] * 20 + [99] * 20
    v = 0
    for _ in range(120):
        v = max(-FULL, min(FULL, v + rng.randrange(-400000, 400001)))
        out.append(v)
    return out


def value(unit):
    uc, rng = unit.uc, random.Random(3)
    free = ("d0", "d1", "d3", "d6", "a0")               # d0 and d1 are the results; the rest stock reloads
    run = swings(rng)
    wrong, broke, control = [], set(), 0
    for counter in (0, 5, 23):
        for smt in (0, 1, 7, 8, 9, 23, 40, 64, 100, 127):
            unit.table("lp_smooth", [smt if i == counter else (0 if smt else 77) for i in range(ref.LFOS)])
            start = [0x100 + i for i in range(ref.LFOS)]
            unit.table("lp_held", [0x3000 if i == counter else v for i, v in enumerate(start)], size=4)
            held, other = 0x3000, 0x3000
            for n, x in enumerate(run):
                uc.mem_write(STATE, struct.pack(">7I", 0x1234, 0x1111, x & MASK, 3, 5, 6, 0x7777))
                left, r, b, moved = unit.enter("lp_value", [0x40, counter], free, d0=0x4000, d4=0x100, a3=STATE)
                out, held = ref.smooth(held, x, smt)
                _o, other = ref.smooth(other, x, smt + 1 if smt < 127 else 126)
                table = unit.longs(unit.syms["lp_held"], ref.LFOS)
                got = table[counter] - (1 << 32) if table[counter] & 0x80000000 else table[counter]
                d1 = r["d1"] - (1 << 32) if r["d1"] & 0x80000000 else r["d1"]
                broke |= set(b) | ({"the stack"} if moved else set())
                control += got != other
                if (left, d1, got, r["d0"]) != (VALUE_BACK, out, held, 0x4100) \
                        or [v for i, v in enumerate(table) if i != counter] != [v for i, v in enumerate(start) if i != counter]:
                    wrong.append(f"LFO {counter} SMT {smt} pass {n} value {x:#x}: handed {d1:#x} held {got:#x}, want {out:#x} {held:#x}")
                    break
    check("lp_value hands the engine the model's value and keeps the LFO's held value, no other", not wrong, "; ".join(wrong[:2]))
    check("lp_value keeps the registers the engine still reads, and the stack", not broke, ", ".join(sorted(broke)))
    check("control: the same runs are not the model's for the next SMT", control > 1000, f"{control} passes differ")


def model():
    late, passed, off = [], [], []
    for smt in range(1, 128):
        for start, target in ((-FULL, FULL), (FULL, -FULL)):
            held, n, tau, at_tau = start, 0, ref.passes(smt), None
            to_the_end = smt <= 96 or smt == 127             # the slowest take a million passes: one of them does
            while abs(target - held) > 1 and n < (60 * tau + 100 if to_the_end else 2 * tau):
                before = held
                _out, held = ref.smooth(held, target, smt)
                n += 1
                if (held - before) * (target - start) < 0 or (target - held) * (target - start) < 0:
                    passed.append(smt)
                if at_tau is None and n >= tau:
                    at_tau = (abs(target - held) / (2 * FULL), (1 - 1 / tau) ** n)
            if to_the_end and abs(target - held) > 1:
                late.append(smt)
            if smt >= 8 and at_tau and abs(at_tau[0] / at_tau[1] - 1) > 0.03:
                off.append(f"SMT {smt}: {at_tau[0]:.4f} left after {tau:.0f} passes, {at_tau[1]:.4f} wanted")
    check("the model's held value arrives at a full swing's target to a unit, both ways", not late, f"SMT {sorted(set(late))[:8]}")
    check("the model's held value never passes its target or turns back", not passed, f"SMT {sorted(set(passed))[:8]}")
    check("the model takes 2^-(SMT / 8) of the rest each pass, within 3 % after 2^(SMT / 8) passes", not off, "; ".join(off[:3]))


def mcall(unit):
    uc = unit.uc
    free = ("d0", "d1", "d2", "a0", "a1")               # a handler's own four, and d2, which stock loads again before it reads it
    phases = [0, 1, 0x1234, 0x1fffff, 0x3fffff, 0x400000, 0x400001, 0x7ffff0, 0x7fffff, 0x800000]
    wrong, broke = {False: [], True: []}, set()
    for counter in (0, 11, 23):
        for phs in (0, 1, 32, 64, 96, 127):
            unit.table("lp_mphase", [phs if i == counter else (0 if phs else 99) for i in range(ref.LFOS)])
            near = [(CYCLE - (phs << 16) + d) % (CYCLE + 1) for d in (-0x50, -1, 0, 1, 0x50, 0x20000)] if phs else []
            for mode in range(8):
                for step in (0x40, 0x17c00):
                    for p in phases + near:
                        for stock in (0, 1, 8, 16, 24):         # nothing, the phase came round, a trig's bits
                            uc.mem_write(STATE, struct.pack(">7I", p, 0x1111, 0x2222, 3, 5, 6, 0x7777))
                            uc.mem_write(unit.syms["t_seen"], bytes(24))
                            stack = [step, counter] + [0x77000000 + n for n in range(15)] + [STATE]      # 68(sp): the record
                            left, _r, b, moved = unit.enter("lp_mcall", stack, free, d0=stock, d4=mode, d5=counter % 3,
                                                            d7=counter - counter % 3, a1=unit.syms["t_handler"], a2=STATE)
                            saw, flag, a0, arg1, arg2, calls = unit.longs(unit.syms["t_seen"], 6)
                            want = (ref.seen(p, phs), ref.midi_restart(p, phs, step, stock, mode))
                            state = unit.longs(STATE, 7)
                            broke |= set(b) | ({"the stack"} if moved else set())
                            if (left, saw, flag, a0, arg1, arg2, calls) != (MCALL_BACK, *want, STATE, step, counter, 1) \
                                    or state != [p, OUTPUT, 0x2222, 3, 5, 6, 0x7777]:
                                wrong[bool(phs)].append(f"LFO {counter} PHS {phs} phase {p:#x} step {step:#x} mode {mode} flag {stock}: saw {saw:#x} "
                                                        f"flag {flag:#x}, want {want[0]:#x} {want[1]:#x}; the record after {[hex(v) for v in state[:2]]}")
    check("lp_mcall at PHS 0 calls the handler as stock does", not wrong[False], "; ".join(wrong[False][:2]))
    check("lp_mcall at PHS 1..127 shows the handler the moved phase, keeps a trig's flag, flags the pass the moved phase comes round "
          "in the modes that come round, and puts the engine's phase back", not wrong[True], "; ".join(wrong[True][:2]))
    check("lp_mcall keeps the registers the engine still reads, and the stack", not broke, ", ".join(sorted(broke)))


def mvalue(unit):
    uc, rng = unit.uc, random.Random(4)
    free = ("d0", "d1", "d3", "a1")                     # d0 and d1 are the results; d3 and a1 stock loads again
    run = swings(rng)
    depth = 0x64
    wrong, broke = [], set()
    for counter in (0, 5, 23):
        for n in (0, 1, 7, 8, 9, 23, 40, 64, 100, 127):
            unit.table("lp_msmooth", [n if i == counter else 77 for i in range(ref.LFOS)])
            start = [0x100 + i for i in range(ref.LFOS)]
            unit.table("lp_mheld", [0x3000 if i == counter else v for i, v in enumerate(start)], size=4)
            held = 0x3000
            for k, x in enumerate(run):
                left, r, b, moved = unit.enter("lp_mvalue", [0x40, 0x41], free, d0=x, d1=depth, d2=0x40, d5=counter % 3, d7=counter - counter % 3)
                out, held = ref.smooth(held, x, n) if n else (x, x)          # with no smoothing the held value follows
                table = unit.longs(unit.syms["lp_mheld"], ref.LFOS)
                got = table[counter] - (1 << 32) if table[counter] & 0x80000000 else table[counter]
                broke |= set(b) | ({"the stack"} if moved else set())
                if (left, got, r["d0"], r["d1"]) != (MVALUE_BACK, held, (out >> 8) & MASK, (out >> 8) * depth & MASK) \
                        or [v for i, v in enumerate(table) if i != counter] != [v for i, v in enumerate(start) if i != counter]:
                    wrong.append(f"LFO {counter} n {n} pass {k} value {x:#x}: d0 {r['d0']:#x} d1 {r['d1']:#x} held {got:#x}, "
                                 f"want {(out >> 8) & MASK:#x} {(out >> 8) * depth & MASK:#x} {held:#x}")
                    break
    check("lp_mvalue hands the MIDI engine the model's value times DEP, keeps the LFO's held value (the LFO's own with no smoothing), no other",
          not wrong, "; ".join(wrong[:2]))
    check("lp_mvalue keeps the registers the engine still reads, and the stack", not broke, ", ".join(sorted(broke)))


def tempo():
    """The MIDI engine's n against the times it stands for."""
    off, far = [], []
    for tempo24 in range(720, 7201, 24):
        exact = 8 * math.log2(ref.AUDIO_PASSES * 60 / (tempo24 / 24 * ref.MIDI_PASSES))
        if abs(ref.midi_shift(tempo24) - exact) > 0.56:
            off.append(f"{tempo24 / 24:g} BPM: {ref.midi_shift(tempo24)}, exactly {exact:.2f}")
        for smt in range(1, 128):
            n = ref.midi_n(smt, tempo24)
            if n >= 8:
                audio = ref.passes(smt) / ref.AUDIO_PASSES
                midi = ref.passes(n) / (tempo24 / 24 * ref.MIDI_PASSES / 60)
                if abs(midi / audio - 1) > 0.12:
                    far.append(f"SMT {smt} at {tempo24 / 24:g} BPM: {1000 * midi:.1f} ms on a MIDI track, {1000 * audio:.1f} ms on an audio track")
    check("the MIDI engine's n is SMT less 8 log2 of the two engines' pass rates, to the nearest, from 30 to 300 BPM", not off, "; ".join(off[:3]))
    check("so an SMT takes the same time on a MIDI track as on an audio track, within 12 %, at every tempo (from 8 passes of the MIDI engine up)",
          not far, f"{len(far)}: " + "; ".join(far[:3]))
    check("out of its range a tempo counts as 120 BPM", ref.midi_shift(0) == ref.midi_shift(719) == ref.midi_shift(7201) == ref.midi_shift(2880) == 31,
          f"{ref.midi_shift(0)}, {ref.midi_shift(719)}, {ref.midi_shift(7201)}, {ref.midi_shift(2880)}")


class Whole:
    """page.c, unit.s and hooks.s as checked in, with the firmware they call played here."""

    def __init__(self, d, locks=0):
        """`locks`: built as in a remix with LFO PHASE SMOOTH LOCKS, PAGES' locks unit played here; else it must link without one."""
        d = pathlib.Path(d) / f"locks{locks}"
        d.mkdir()
        (d / "remix.inc").write_text(f".set LP_CLIENT, {CLIENT}\n.set LP_LOCKS, {locks}\n")
        stubs = {**STORE, **(LOCKS_API if locks else {})}
        subprocess.run(["m68k-elf-as", "-mcpu=5475", "-I", str(d), "-o", str(d / "w.o"), str(WHOLE)], check=True)
        subprocess.run(["m68k-elf-ld", "-N", "-Ttext", hex(AT), "-e", "lp_page_tick", "-o", str(d / "w.elf"), str(d / "w.o"),
                        *[f"--defsym={n}={a:#x}" for n, a in stubs.items()]], check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(d / "w.elf"), str(d / "w.bin")], check=True)
        nm = subprocess.check_output(["m68k-elf-nm", str(d / "w.elf")], text=True)
        self.syms = {ln.split()[2]: int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3}
        uc = self.uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(M.UC_CPU_M68K_CFV4E)
        uc.mem_map(AT, STACK + 0x1000 - AT)
        uc.mem_write(AT, (d / "w.bin").read_bytes())
        self.names = {**{a: n for n, a in stubs.items()}, **STOCK}
        self.locked, self.held = {}, {}                 # pg_lk_value's and pg_lk_shown's answers, by (track, slot)
        for page in sorted({a & ~0xfff for a in self.names} | set(RAM)):
            uc.mem_map(page, 0x1000)
            if page not in RAM:
                uc.mem_write(page, bytes.fromhex("4e75") * 0x800)        # every routine the gate answers for returns at once
        for a in (*self.names, RETURN):
            uc.hook_add(UC_HOOK_CODE, self._answer, begin=a, end=a)
        self.put(SETUP, SETUP_RECORD, 4)
        self.put(BANK_PTR, BLOB, 4)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._battery, begin=CS1 & ~0xfff, end=(CS1 & ~0xfff) + 0xfff)
        self.calls, self.files, self.file, self.fail, self.writes, self.on_write = [], {}, None, set(), [], None

    # -- memory
    def put(self, at, value, size=1):
        self.uc.mem_write(at, (value & ((1 << 8 * size) - 1)).to_bytes(size, "big"))

    def get(self, at, size=1):
        return int.from_bytes(self.uc.mem_read(at, size), "big")

    def var(self, name, size=1):
        return self.get(self.syms[name], size)

    def text(self, at):
        out = b""
        while (c := bytes(self.uc.mem_read(at + len(out), 1))) != b"\0":
            out += c
        return out.decode("latin-1")

    def table(self):
        return bytes(self.uc.mem_read(self.syms["lp_parts"], FILE_B))

    def set_table(self, data):
        self.uc.mem_write(self.syms["lp_parts"], bytes(data))

    def _battery(self, uc, _access, addr, size, value, _data):
        """Every write to CS1's page, in order; on_write plays another task coming in at one."""
        self.writes.append((addr, size, value & ((1 << 8 * size) - 1)))
        if self.on_write:
            self.on_write(addr)

    def copy(self):
        return bytes(self.uc.mem_read(CS1, CS1_B))

    # -- the firmware's side
    def _answer(self, uc, addr, _size, _data):
        if addr == RETURN:
            uc.emu_stop()
            return
        name, sp = self.names[addr], uc.reg_read(M.UC_M68K_REG_A7)
        arg = lambda n: self.get(sp + 4 + 4 * n, 4)                       # noqa: E731  (a C argument)
        d0, d1, a0, a1 = (uc.reg_read(getattr(M, f"UC_M68K_REG_{r}")) for r in ("D0", "D1", "A0", "A1"))
        out = 0
        if name == "wcreate":
            self.calls.append((name, *[arg(n) - (1 << 32) if arg(n) & 0x80000000 else arg(n) for n in range(5)], arg(5)))
            out = 0 if "wcreate" in self.fail else WINDOW
        elif name == "wdestroy":
            self.calls.append((name, arg(0)))
            self.put(arg(0), 0, 4)
        elif name in ("lpush", "lpop"):
            self.calls.append((name, arg(0)))
        elif name == "text":
            self.calls.append((name, arg(2), arg(3), self.text(arg(5))))
        elif name == "twidth":
            out = 4 * len(self.text(arg(2))) - 1
        elif name == "fcopy":
            to, source = self.text(arg(0)), self.text(arg(1))
            self.calls.append((name, to, source))
            out = 0 if source in self.files else MASK
            if source in self.files:
                self.files[to] = self.files[source]
        elif name == "store_path":
            uc.mem_write(a1, self.text(a0).replace("%s", DIR).encode() + b"\0")
        elif name == "store_fopen":
            path, mode = self.text(a0), self.text(a1)
            self.calls.append((name, path, mode))
            ok = path in self.files if mode == "r" else "open" not in self.fail
            self.file = [path, mode, bytearray(), 0] if ok else None
            out = 0 if ok else MASK
        elif name == "store_fread":
            data = self.files[self.file[0]][self.file[3]:self.file[3] + d0]
            out = int(len(data) == d0)
            if out:
                uc.mem_write(a0, data)
                self.file[3] += d0
        elif name == "store_fwrite":
            out = int("write" not in self.fail)
            self.file[2] += uc.mem_read(a0, d0) if out else b""
        elif name == "store_fclose":
            if self.file[1] == "w":
                self.files[self.file[0]] = bytes(self.file[2])
            self.file = None
        elif name == "store_crc32":
            out = zlib.crc32(bytes(uc.mem_read(a0, d0)), d1)
        elif name == "store_refuse":
            self.calls.append((name, d0, d1))
        elif name == "fill":
            if arg(5) == MASK:                          # a toggle: a value shown as a lock
                self.calls.append((name, *[arg(n) for n in range(1, 5)]))
        elif name == "pg_lk_step":
            self.calls.append((name, *[arg(n) for n in range(6)]))
        elif name == "pg_lk_value":
            self.calls.append((name, *[arg(n) for n in range(4)]))
            out = self.locked.get((arg(1), arg(2)), arg(3)) if arg(0) == LK_PAGE else 0x55
        elif name == "pg_lk_shown":
            out = self.held.get((arg(1), arg(2)), self.held.get("all", 0xffff)) if arg(0) == LK_PAGE else 0x155
        uc.reg_write(M.UC_M68K_REG_D0, out)

    def run(self, symbol, *args, d0=0, d1=None, d2=None):
        """Call a routine of the unit, C arguments on the stack, d0, d1 and d2 as given -> (d0, the registers it must keep that it changed)."""
        uc = self.uc
        if symbol not in self.syms:
            check(f"the unit has {symbol}", False)
            return 0, []
        sp = STACK - 4 * (len(args) + 1)
        uc.mem_write(sp, struct.pack(f">{len(args) + 1}I", RETURN, *(v & MASK for v in args)))
        uc.reg_write(M.UC_M68K_REG_SR, 0x2000)
        before = {name: 0x5a000000 + n for n, name in enumerate(REGS)}
        for name, reg in REGS.items():
            uc.reg_write(reg, before[name])
        uc.reg_write(M.UC_M68K_REG_D0, d0)
        if d1 is not None:
            uc.reg_write(M.UC_M68K_REG_D1, d1)
        if d2 is not None:
            uc.reg_write(M.UC_M68K_REG_D2, d2)
        uc.reg_write(M.UC_M68K_REG_A7, sp)
        self.calls, self.writes = [], []
        uc.emu_start(self.syms[symbol], 0, count=2_000_000)
        return uc.reg_read(M.UC_M68K_REG_D0), [n for n in KEPT if uc.reg_read(REGS[n]) != before[n]]

    def drawn(self):
        return [c[3] for c in self.calls if c[0] == "text"]


def follow(w):
    rng = random.Random(5)
    parts = bytes(0 if rng.random() < 0.3 else rng.randrange(128) for _ in range(FILE_B))
    w.set_table(parts)
    # each track's bank and Part; 0xff, a 17th bank and a 5th Part are no Part of its own
    plays = [(0, 0), (3, 2), (15, 3), (0xff, 0xff), (16, 0), (2, 4), (7, 1), (0, 3)]
    mplays = [(1, 1), (0xff, 0), (15, 0), (4, 2), (0, 0), (9, 9), (2, 3), (12, 1)]
    wrong, beside, kept, shifts = [], 0, 0, []
    for applied, tempo24 in (((5, 1), 2880), ((0xff, 0), 2160), ((0, 9), 4320), ((6, 2), 7200)):
        for t in range(8):
            w.put(PLAY_BANK + t, plays[t][0]), w.put(PLAY_BANK + 8 + t, plays[t][1])
            w.put(MPLAY_BANK + t, mplays[t][0]), w.put(MPLAY_BANK + 8 + t, mplays[t][1])
        w.put(APPLIED, applied[0]), w.put(APPLIED + 1, applied[1])
        w.put(TEMPO24, tempo24, 4)
        for i in range(ref.LFOS):
            w.put(LFO_VALUE + 28 * i, 0x1000 * i + 7, 4)
        names = ("lp_phase", "lp_smooth", "lp_mphase", "lp_msmooth")
        before = [bytes(w.uc.mem_read(w.syms[n], ref.LFOS)) for n in names]
        w.uc.mem_write(w.syms["lp_held"], struct.pack(f">{ref.LFOS}I", *(0x55 + i for i in range(ref.LFOS))))
        w.run("lp_page_tick")
        got = [bytes(w.uc.mem_read(w.syms[n], ref.LFOS)) for n in names]
        held = struct.unpack(f">{ref.LFOS}I", w.uc.mem_read(w.syms["lp_held"], 4 * ref.LFOS))
        for midi, table in enumerate((plays, mplays)):
            for t, (b, p) in enumerate(table):
                if b > 15 or p > 3:
                    b, p = applied
                for i in range(3 * t, 3 * t + 3):
                    seen = (got[2 * midi][i], got[2 * midi + 1][i], 0 if midi else held[i])
                    if b > 15 or p > 3:
                        want = (before[2 * midi][i], before[2 * midi + 1][i], 0 if midi else 0x55 + i)
                    else:
                        at = b * BANK_B + p * PART_B + midi * KIND_B + i
                        phs, smt = parts[at], parts[at + ref.LFOS]
                        kept += (phs, smt) != (parts[at + SAVED_B], parts[at + SAVED_B + ref.LFOS])
                        want = (phs, ref.midi_n(smt, tempo24), 0) if midi else (phs, smt, 0x55 + i if smt else 0x1000 * i + 7)
                        other = (at + PART_B) % FILE_B
                        beside += (phs, smt) != (parts[other], parts[other + ref.LFOS])
                    if seen != want:
                        wrong.append(f"{'MIDI' if midi else 'audio'} track {t + 1} LFO {i % 3 + 1}, the engine's Part {applied}, "
                                     f"tempo x 24 {tempo24}: {seen}, want {want}")
        shifts.append((tempo24, w.run("lp_midi_shift", tempo24)[0]))
    check("lp_page_tick gives each engine each track's PHS and SMT from the Part the track plays: the audio engine's SMT as it is, with a held "
          "value from the LFO's at SMT 0; the MIDI engine's less the tempo's shift", not wrong, f"{len(wrong)}: " + "; ".join(wrong[:2]))
    check("control: those are not the values of the Part beside it, nor of the Part's saved copy", beside > 100 and kept > 100,
          f"{beside} and {kept} of them differ")
    every = [(t, w.run("lp_midi_shift", t)[0], ref.midi_shift(t)) for t in (0, 719, *range(720, 7201, 8), 7201, 1 << 20)]
    check("lp_midi_shift is the model's for every tempo", all(got == want for _t, got, want in every),
          "; ".join(f"{t}: {got}, want {want}" for t, got, want in every if got != want)[:200])


def page(w):
    rng = random.Random(8)
    parts = bytearray(rng.randrange(3, 125) for _ in range(FILE_B))
    track, bank, part = 2, 3, 1

    def at(index, t=track, p=part, midi=0):
        return bank * BANK_B + p * PART_B + midi * KIND_B + 3 * t + (index if index < 3 else ref.LFOS + index - 3)

    def stock(page=1, midi=0, dialog=0, setup=0, trigs=0, scene=0, t=track, p=part):
        w.put(CUR_TRACK, t), w.put(CUR_PART, p), w.put(CUR_BANK, bank)
        w.put(TRIGS_HELD, trigs, 2), w.put(SCENE_HELD, scene, 4)
        w.put(PAGE_SHOWN, page, 4), w.put(MIDI_MODE, midi, 4), w.put(DIALOG, dialog, 4), w.put(SETUP_RECORD + 8, setup, 4)
        for t2 in range(8):                             # every track plays the engine's Part, bank 1 Part 1
            w.put(PLAY_BANK + t2, 0xff)
        w.put(APPLIED, 0), w.put(APPLIED + 1, 0)

    def values(t=track, p=part, midi=0):
        return [str(parts[at(k, t, p, midi)]) for k in range(6)]

    labels = ["PHS1", "PHS2", "PHS3", "SMT1", "SMT2", "SMT3"]
    w.set_table(parts)
    stock()
    kept = set()
    shown0, _k = w.run("lp_page_shown")
    _d, k = w.run("lp_page_open")
    kept |= set(k)
    opened = list(w.calls)
    shown1, k = w.run("lp_page_shown")
    kept |= set(k)
    want = [("wcreate", 60, 57, 25, 4, 6, w.syms["lp_win_closed"]), ("lpush", w.syms["lp_layer"])]
    check("the page opens as a 60 x 57 window over the LFO page's knobs, and pushes its layer",
          (shown0, shown1) == (0, 1) and [c for c in opened if c[0] != "text"] == want, f"shown {shown0} then {shown1}; {opened[:2]}")
    drawn = [c[3] for c in opened if c[0] == "text"]
    check("it draws the six labels and the values of the track and Part the pages edit",
          sorted(drawn) == sorted(labels + values()), f"{drawn}, want {labels + values()}")
    _d, k = w.run("lp_page_open")
    kept |= set(k)
    check("opened again while open, it opens nothing", not w.calls, f"{w.calls[:2]}")

    wrong = []
    for index in range(6):
        for delta, note in ((5, ""), (-3, ""), (200, "stops at 127"), (-300, "stops at 0"), (-1, "stays at 0"), (1, "")):
            w.uc.mem_write(w.syms["lp_dirty"], b"\0")
            was = parts[at(index)]
            now = max(0, min(127, was + delta))
            _d, k = w.run("lp_page_enc", index, delta)
            kept |= set(k)
            parts[at(index)] = now
            shows = "OFF" if index >= 3 and not now else str(now)
            if w.table() != bytes(parts) or w.var("lp_dirty") != int(now != was) or shows not in w.drawn():
                wrong.append(f"encoder {'ABCDEF'[index]} {delta:+d} from {was} {note}: byte {w.table()[at(index)]}, "
                             f"to write {w.var('lp_dirty')}, drawn {w.drawn()[-6:]}")
    check("an encoder turns its own byte of that Part and no other, stops at 0 and 127, shows it (SMT 0 as OFF), "
          "and marks the file only when the value moved", not wrong, "; ".join(wrong[:2]))
    w.run("lp_page_enc", 6, 1)
    check("a seventh encoder changes nothing", w.table() == bytes(parts))

    for name, t, p in (("another track", 5, part), ("another Part", 5, 2)):
        stock(t=t, p=p)
        _d, k = w.run("lp_page_tick")
        kept |= set(k)
        drawn = w.drawn()
        w.run("lp_page_enc", 4, 1)
        parts[at(4, t, p)] += 1
        check(f"the tick follows {name}: its values drawn, its byte turned",
              sorted(drawn) == sorted(labels + [str(v) for v in [parts[at(k2, t, p)] - (k2 == 4) for k2 in range(6)]])
              and w.table() == bytes(parts), f"{drawn}")
    stock(t=5, p=2)
    w.run("lp_page_tick")
    check("a tick with nothing moved draws nothing", not w.calls, f"{w.calls[:2]}")

    closing = [("wdestroy", w.syms["lp_win"]), ("lpop", w.syms["lp_layer"])]
    # the MIDI tracks' page: the same window in MIDI mode, on the Part's other 48 bytes
    stock()
    w.run("lp_page_close")
    stock(midi=1)
    _d, k = w.run("lpm_page_open")
    kept |= set(k)
    drawn = w.drawn()
    w.run("lp_page_enc", 1, 3)
    w.run("lp_page_enc", 5, -2)
    parts[at(1, midi=1)] += 3
    parts[at(5, midi=1)] -= 2
    check("opened in MIDI mode the page shows and turns the MIDI track's values, and no audio track's",
          sorted(drawn) == sorted(labels + [str(parts[at(k2, midi=1)] - (3 if k2 == 1 else -2 if k2 == 5 else 0)) for k2 in range(6)])
          and w.table() == bytes(parts) and w.run("lpm_page_shown")[0] == 1, f"{drawn}")
    stock(midi=0)
    w.run("lp_page_tick")
    calls = list(w.calls)
    check("back in audio mode the tick closes it", calls == closing and w.run("lp_page_shown")[0] == 0, f"{calls}")
    w.run("lpm_page_tick")
    check("PAGES' second tick, for the key in MIDI mode, does nothing", not w.calls)

    wrong = []
    for name, state in (("off the LFO page", dict(page=2)), ("in MIDI mode", dict(midi=1)), ("under a dialog", dict(dialog=1)),
                        ("under a SETUP window", dict(setup=1)), ("with a trig held", dict(trigs=0x0100)),
                        ("with scene A held", dict(scene=1)), ("with scene B held", dict(scene=2))):
        stock()
        w.run("lp_page_close")
        w.run("lp_page_open")
        stock(**state)
        _d, k = w.run("lp_page_tick")
        kept |= set(k)
        calls = list(w.calls)
        if calls != closing or w.run("lp_page_shown")[0] != 0:
            wrong.append(f"{name}: {calls}")
    check("the tick closes the page off the LFO page, in MIDI mode, under a dialog, under a SETUP window, and while a trig or a scene is held",
          not wrong, "; ".join(wrong))
    stock()
    w.run("lp_page_open")
    _d, k = w.run("lp_page_close")
    kept |= set(k)
    calls = list(w.calls)
    w.run("lp_page_close")
    check("closed by PAGES, the window goes and the layer is popped once", calls == closing and not w.calls, f"{calls} then {w.calls}")
    w.run("lp_page_enc", 0, 9)
    check("closed, an encoder changes nothing and draws nothing", w.table() == bytes(parts) and not w.drawn())
    w.fail = {"wcreate"}
    w.run("lp_page_open")
    calls = list(w.calls)
    w.fail = set()
    check("with no window to be had, no layer is pushed and no page is shown",
          [c[0] for c in calls] == ["wcreate"] and w.run("lp_page_shown")[0] == 0, f"{calls}")
    check("the entries PAGES and the layer call keep d2-d7 and a2-a6", not kept, ", ".join(sorted(kept)))


def packed(payload, magic=b"LFPS", version=1, length=FILE_B, crc=None):
    """lfophs.work with that table."""
    return magic + struct.pack(">3I", version, length, zlib.crc32(payload) if crc is None else crc) + payload


def file(w):
    rng = random.Random(11)
    parts = bytes(rng.randrange(128) for _ in range(FILE_B))

    def flags():
        return tuple(w.var(n) for n in ("lp_dirty", "lp_nowrite", "lp_backup"))

    def state(dirty=0, nowrite=0, backup=0, table=parts, files=None):
        for n, v in (("lp_dirty", dirty), ("lp_nowrite", nowrite), ("lp_backup", backup), ("lp_needfile", 0)):
            w.put(w.syms[n], v)
        w.set_table(table)
        w.files, w.fail = dict(files or {}), set()

    wrong = []
    for event in ("lp_st_bankw_post", "lp_st_pstore_pre"):
        state()
        w.run(event)
        if w.calls or w.files:
            wrong.append(f"{event} with nothing moved: {w.calls}")
        state(dirty=1)
        w.run(event)
        if w.files != {WORK: packed(parts)} or flags() != (0, 0, 0):
            wrong.append(f"{event}: {sorted(w.files)}, {len(w.files.get(WORK, b''))} B, flags {flags()}")
    check("lfophs.work is written at the bank writer and before the project store, only when a value moved: "
          "'LFPS', 1, 12288, the CRC-32, the table", not wrong, "; ".join(wrong))

    wrong = []
    for what in ("open", "write"):
        state(dirty=1)
        w.fail = {what}
        w.run("lp_st_bankw_post")
        if flags()[0] != 1:
            wrong.append(f"a failed {what} left nothing to write")
    check("a write that fails stays to be written", not wrong, "; ".join(wrong))

    wrong = []
    high = bytes(v | 0x80 if i % 5 == 0 else v for i, v in enumerate(parts))       # a byte past 127 reads as its low seven bits
    for event in ("lp_st_loadall_pre", "lp_st_loadmask_pre"):
        state(dirty=1, nowrite=1, backup=1, table=bytes(FILE_B), files={WORK: packed(high)})
        w.run(event, d1=0xffff)
        if w.table() != parts or flags() != (0, 0, 0) or any(c[0] == "store_refuse" for c in w.calls):
            wrong.append(f"{event}: flags {flags()}, table {'right' if w.table() == parts else 'wrong'}")
        state(dirty=1, table=parts)
        w.run(event, d1=0xffff)
        if w.table() != bytes(FILE_B) or flags() != (0, 0, 0) or any(c[0] == "store_refuse" for c in w.calls):
            wrong.append(f"{event} with no file: flags {flags()}")
    check("a load of every bank reads the file back, each value 0..127, with nothing left to write; with no file every Part is at 0 "
          "and nothing is refused", not wrong, "; ".join(wrong))

    wrong = []
    bad = {"another magic": packed(parts, magic=b"LFPX"), "another version": packed(parts, version=2),
           "another length": packed(parts, length=FILE_B - 1), "a wrong CRC": packed(parts, crc=1),
           "the length of a table with no saved copies": packed(parts[:FILE_B // 2], length=FILE_B // 2),
           "a short payload": packed(parts)[:-1], "a short header": packed(parts)[:10]}
    for name, data in bad.items():
        state(table=parts, files={WORK: data})
        w.run("lp_st_loadall_pre")
        refused = [c for c in w.calls if c[0] == "store_refuse"]
        w.put(w.syms["lp_dirty"], 1)
        w.run("lp_st_bankw_post")
        w.run("lp_st_pstore_post")
        if refused != [("store_refuse", CLIENT, 0)] or w.table() != bytes(FILE_B) or w.files != {WORK: data}:
            wrong.append(f"{name}: refused {refused}, files {sorted(w.files)}")
    check(f"a file with {', '.join(bad)} is refused to STORE as client {CLIENT}, read as nothing, and not written over or copied",
          not wrong, "; ".join(wrong))

    wrong = []
    old = bad["a wrong CRC"]
    for answer, want in ((0, {WORK: old}), (1, {WORK: packed(parts)}), (2, {WORK: packed(parts), BAK: old})):
        state(nowrite=1, table=parts, files={WORK: old})
        w.run("lp_st_answer", d0=answer)
        w.run("lp_st_bankw_post")
        if w.files != want:
            wrong.append(f"answer {answer}: {sorted(w.files)}")
    check("STORE's prompt: kept, the file stays; replaced, the next save writes it; backed up, lfophs.bak is the old file first",
          not wrong, "; ".join(wrong))

    state(table=parts, files={WORK: packed(parts)})
    w.run("lp_st_pstore_post")
    stored = dict(w.files)
    state(dirty=1, table=bytes(FILE_B), files={STRD: packed(parts), WORK: packed(bytes(FILE_B))})
    w.run("lp_st_preload_post")
    back = (w.table(), w.files.get(WORK), flags())
    state(table=parts, files={WORK: packed(parts)})
    w.run("lp_st_preload_post")
    none = (w.table(), flags())
    w.run("lp_st_bankw_post")
    check("the project store copies the file to lfophs.strd; a reload copies it back and reads it; with nothing stored a reload "
          "puts every Part at 0 and the next save writes that",
          stored == {WORK: packed(parts), STRD: packed(parts)} and back == (parts, packed(parts), (0, 0, 0))
          and none == (bytes(FILE_B), (1, 0, 0)) and w.files == {WORK: packed(bytes(FILE_B))},
          f"stored {sorted(stored)}; back {back[2]}; none {none[1]}; then {sorted(w.files)}")

    state(dirty=1, nowrite=1, backup=1, table=parts)
    w.run("lp_st_newproj")
    check("a new project has every Part at 0 and nothing to write", w.table() == bytes(FILE_B) and flags() == (0, 0, 0), f"{flags()}")

    state(table=parts)
    w.put(CUR_BANK, 3)
    w.run("lp_st_partclear", d0=2)
    want = bytearray(parts)
    for at in (3 * BANK_B + 2 * PART_B, 3 * BANK_B + SAVED_B + 2 * PART_B):
        want[at:at + PART_B] = bytes(PART_B)
    check("Part Clear puts that Part of the current bank and its saved copy at 0, no other, and marks the file",
          w.table() == bytes(want) and flags() == (1, 0, 0), f"{flags()}")


def battery(w):
    rng = random.Random(21)
    parts = bytes(rng.randrange(128) for _ in range(FILE_B))
    other = bytes(rng.randrange(128) for _ in range(FILE_B))
    bank_of = lambda table, bank: table[bank * BANK_B:(bank + 1) * BANK_B]                     # noqa: E731

    def block(bank, data, magic=CS1_MAGIC, total=None):
        """CS1's 784 bytes for that bank's copy; the header's fourth long is not the unit's."""
        total = (bank + sum(struct.unpack(f">{BANK_B // 4}I", data))) & MASK if total is None else total
        return magic + struct.pack(">2I", bank, total) + b"\xa5" * 4 + data

    def holds(bank, table=parts):
        return w.copy() == block(bank, bank_of(table, bank))

    def flag(name):
        return w.var(name)

    def marks():
        """The bank edited, in RAM and in CS1; its Parts not saved, in RAM and in CS1."""
        return w.get(BLOB + BANK_EDITED, 4), w.get(EDITED, 4), w.get(BLOB + UNSAVED), w.get(UNSAVED_CS1)

    def reset(table=parts, bank=3, dirty=0, files=None):
        w.set_table(table)
        w.uc.mem_write(CS1 & ~0xfff, b"\xa5" * 0x1000)
        for n, v in (("lp_dirty", dirty), ("lp_nowrite", 0), ("lp_backup", 0), ("lp_needfile", 0), ("lp_cs1_busy", 0), ("lp_cs1_again", 0)):
            w.put(w.syms[n], v)
        w.put(CUR_BANK, bank), w.put(EDITED, 0, 4), w.put(BLOB + BANK_EDITED, 0, 4)
        w.put(BLOB + UNSAVED, 8), w.put(UNSAVED_CS1, 8)                 # Part 4 has an edit of stock's not saved
        w.files, w.fail, w.on_write = dict(files or {}), set(), None

    def masked():
        return w.uc.reg_read(M.UC_M68K_REG_SR) & 0x0700

    magic = (CS1, 4, int.from_bytes(CS1_MAGIC, "big"))
    wrong = []
    for d0 in (0, 5, 15, 0x35):
        bank = d0 & 15
        reset()
        w.run("lp_st_tocs1", d0=d0)
        page = bytes(w.uc.mem_read(CS1 & ~0xfff, 0x1000))
        at = CS1 & 0xfff
        if not holds(bank) or holds(bank ^ 1) or page[:at] + page[at + CS1_B:] != b"\xa5" * (0x1000 - CS1_B):
            wrong.append(f"bank {d0:#x}: head {w.copy()[:16].hex()}, want {block(bank, bank_of(parts, bank))[:16].hex()}")
        if w.writes[0] != (CS1, 4, 0) or w.writes[-1] != magic or w.writes.count(magic) != 1 or masked():
            wrong.append(f"bank {d0:#x}: first write {w.writes[0]}, last {w.writes[-1]}, interrupt mask {masked() >> 8}")
    check("stock's copy of a bank into CS1 (tocs1) copies that bank's four Parts and their saved copies to 0x100fbab0: no magic first, then "
          "the bank, the copy and the sum, 'LPCS' last; nothing beside the 784 bytes is written and the interrupt mask is as it was",
          not wrong, "; ".join(wrong[:2]))

    reset()
    w.put(w.syms["lp_cs1_busy"], 1)
    w.run("lp_st_tocs1", d0=7)
    check("a copy that finds one running writes nothing: it leaves its bank and asks the running one for another pass",
          not w.writes and (flag("lp_cs1_again"), flag("lp_cs1_want")) == (1, 7) and not masked(),
          f"{len(w.writes)} writes, again {flag('lp_cs1_again')}, want {flag('lp_cs1_want')}")

    # another task comes in as the first pass ends (its sum is written): it turns a value of bank 9 and asks for bank 9
    reset()
    turned = bytearray(parts)
    turned[9 * BANK_B + 40] ^= 0x15
    came = []

    def comes_in(addr):
        if addr == CS1 + 8 and not came:
            came.append(len(w.writes))
            w.set_table(turned)
            w.put(w.syms["lp_cs1_want"], 9), w.put(w.syms["lp_cs1_again"], 1)
    w.on_write = comes_in
    w.run("lp_st_tocs1", d0=3)
    w.on_write = None
    check("a copy asked for another pass makes it, for the bank asked last and with what the table then holds, and sets 'LPCS' once, last",
          came and holds(9, turned) and not holds(3) and w.writes.count(magic) == 1 and w.writes[-1] == magic
          and (flag("lp_cs1_busy"), flag("lp_cs1_again")) == (0, 0) and not masked(),
          f"came in at write {came}, {len(w.writes)} writes, head {w.copy()[:12].hex()}, busy {flag('lp_cs1_busy')}, again {flag('lp_cs1_again')}")

    # the power-up: the bank from CS1
    high = bytes(v | 0x80 if i % 7 == 0 else v for i, v in enumerate(bank_of(parts, 6)))      # a byte past 127 reads as its low seven bits
    reset(table=other)
    w.uc.mem_write(CS1, block(6, high))
    w.run("lp_st_fromcs1", d0=6)
    want = other[:6 * BANK_B] + bank_of(parts, 6) + other[7 * BANK_B:]
    check("the power-up's bank from CS1 (fromcs1): a whole copy of that bank replaces the table's, each value 0..127, no other bank moves, "
          "and the file is due", w.table() == want and (flag("lp_dirty"), flag("lp_needfile")) == (1, 0),
          f"to write {flag('lp_dirty')}, to read {flag('lp_needfile')}, table {'right' if w.table() == want else 'wrong'}")

    wrong = []
    data = bank_of(parts, 0)
    flipped = bytes([data[0] ^ 1]) + data[1:]
    total = sum(struct.unpack(f">{BANK_B // 4}I", data)) & MASK                              # bank 0's sum
    bad = {"no magic": block(0, data, magic=b"\0\0\0\0"), "another bank's copy": block(1, data),
           "another bank's number over this bank's sum": block(1, data, total=total), "a wrong sum": block(0, data, total=1),
           "a byte that is not the sum's": block(0, flipped, total=total)}
    for name, cs in bad.items():
        reset(table=other, files={WORK: packed(parts)})
        w.uc.mem_write(CS1, cs)
        w.run("lp_st_fromcs1", d0=0)
        after = (w.table() == other, flag("lp_dirty"), flag("lp_needfile"))
        w.run("lp_st_loadmask_pre", d1=0xfffe)
        if after != (True, 0, 1) or w.table() != parts or flag("lp_needfile"):
            wrong.append(f"{name}: after fromcs1 {after}, after the load the table is {'the file' if w.table() == parts else 'not the file'}")
    check(f"with {', '.join(bad)} in CS1 nothing is taken from it, and the load of the other banks that follows reads that bank from "
          "lfophs.work too", not wrong, "; ".join(wrong))

    # the power-up's load: every bank but the current one, which came from CS1
    wrong = []
    kept = bank_of(other, 0)
    for name, files, rest, refused in (("the file", {WORK: packed(parts)}, parts[BANK_B:], 0), ("no file", {}, bytes(FILE_B - BANK_B), 0),
                                       ("a file with a wrong CRC", {WORK: packed(parts, crc=1)}, bytes(FILE_B - BANK_B), 1)):
        reset(table=other, files=files)
        w.uc.mem_write(CS1, block(0, kept))
        w.run("lp_st_fromcs1", d0=0)
        for _twice in range(2):                         # stock makes that load twice
            w.run("lp_st_loadmask_pre", d1=0xfffe)
        got = (w.table() == kept + rest, flag("lp_dirty"), flag("lp_nowrite"), dict(w.files) == files)
        if got != (True, 1, refused, True):
            wrong.append(f"{name}: {got}")
    check("a load of the other banks reads them from lfophs.work and leaves the bank that came from CS1, still due: with the file, with "
          "none (the others at 0), and with one that is refused (the others at 0, the file kept)", not wrong, "; ".join(wrong))

    # what changes the current bank's values puts them in CS1
    track, bank, part = 2, 3, 1
    at = bank * BANK_B + part * PART_B + 3 * track
    reset(bank=bank)
    w.put(CUR_TRACK, track), w.put(CUR_PART, part), w.put(TRIGS_HELD, 0, 2), w.put(SCENE_HELD, 0, 4)
    w.put(PAGE_SHOWN, 1, 4), w.put(MIDI_MODE, 0, 4), w.put(DIALOG, 0, 4), w.put(SETUP_RECORD + 8, 0, 4)
    w.run("lp_page_close")
    w.run("lp_page_open")
    w.run("lp_page_enc", 0, 200)
    turned = parts[:at] + b"\x7f" + parts[at + 1:]
    moved = (w.table() == turned, holds(bank, turned), marks(), flag("lp_dirty"))
    reset(table=turned, bank=bank)
    w.run("lp_page_enc", 0, 1)
    still = (w.table() == turned, len(w.writes), marks(), flag("lp_dirty"))
    w.run("lp_page_close")
    check("a turn that moves a value copies the current bank to CS1 and marks the bank edited and that Part not saved (Part 4 stays so), in "
          "RAM and in CS1, as a stock edit does; a turn at the stop writes nothing",
          moved == (True, True, (1, 1, 10, 10), 1) and still == (True, 0, (0, 0, 8, 8), 0), f"moved {moved}, at the stop {still}")

    a = bank * BANK_B + 2 * PART_B                      # Part 3 of the current bank; its saved copy is SAVED_B on
    reset(bank=bank)
    w.run("lp_st_partclear", d0=2)
    cleared = parts[:a] + bytes(PART_B) + parts[a + PART_B:a + SAVED_B] + bytes(PART_B) + parts[a + SAVED_B + PART_B:]
    check("Part Clear copies the bank to CS1 with the Part and its saved copy at 0, and marks the bank edited; the Parts not saved are stock's "
          "to mark", w.table() == cleared and holds(bank, cleared) and marks() == (1, 1, 8, 8), f"marks {marks()}")

    # PART SAVE and RELOAD: the Part's saved copy
    reset(bank=bank)
    w.run("lp_st_partsaved", d0=2)
    kept = parts[:a + SAVED_B] + parts[a:a + PART_B] + parts[a + SAVED_B + PART_B:]
    check("PART SAVE (partsaved) copies that Part of the current bank over its saved copy and moves nothing else; the file is due, CS1 has "
          "the bank with it and the bank is marked edited", w.table() == kept and holds(bank, kept) and marks() == (1, 1, 8, 8)
          and flag("lp_dirty") == 1, f"table {'right' if w.table() == kept else 'wrong'}, CS1 {holds(bank, kept)}, marks {marks()}, "
          f"to write {flag('lp_dirty')}")
    reset(bank=bank)
    w.put(CUR_PART, 2)
    w.run("lp_page_open")
    w.run("lp_st_partreloaded", d0=2)
    drawn = w.drawn()
    w.run("lp_page_close")
    back = parts[:a] + parts[a + SAVED_B:a + SAVED_B + PART_B] + parts[a + PART_B:]
    shown = [str(back[a + 3 * track + k]) for k in range(3)] + [str(v) if v else "OFF" for v in back[a + 3 * track + ref.LFOS:][:3]]
    check("PART RELOAD (partreloaded) copies the saved copy back over that Part and moves nothing else; the file is due, CS1 has the bank "
          "with it, the bank is marked edited, and the page open on that Part shows the values",
          w.table() == back and holds(bank, back) and marks() == (1, 1, 8, 8) and flag("lp_dirty") == 1 and all(v in drawn for v in shown),
          f"table {'right' if w.table() == back else 'wrong'}, CS1 {holds(bank, back)}, marks {marks()}, to write {flag('lp_dirty')}, "
          f"drawn {drawn}, want {shown}")

    reset(bank=bank, dirty=1)
    w.run("lp_st_newproj")
    new = holds(bank, bytes(FILE_B))
    reset(table=other, bank=bank, files={STRD: packed(parts)})
    w.run("lp_st_preload_post")
    back = holds(bank, parts)
    reset(table=other, bank=bank)
    w.run("lp_st_preload_post")
    check("a new project and a reload leave the current bank's copy in CS1 as the table then is: at 0, as stored, and at 0 with nothing stored",
          new and back and holds(bank, bytes(FILE_B)), f"new {new}, reloaded {back}")


def copied(w):
    """A Part copied, pasted and undone: EVENTS' edit.copy_pre (d0 destination, d1 source, d2 length), before stock's own copy."""
    if not check("the unit follows a Part's copies: lp_ed_copy_pre, lp_clip, lp_undo",
                 all(n in w.syms for n in ("lp_ed_copy_pre", "lp_clip", "lp_undo"))):
        return
    rng = random.Random(41)
    parts = bytes(rng.randrange(128) for _ in range(FILE_B))
    one, two = (bytes(rng.randrange(128) for _ in range(PART_B)) for _ in range(2))
    bank, track = 6, 2
    part = lambda p: BLOB + PARTS_AT + p * PART_LEN                                             # noqa: E731  (stock's Part p of the bank)
    at = lambda p: bank * BANK_B + p * PART_B                                                   # noqa: E731  (the unit's)

    def reset(clip=one, undo=two):
        w.set_table(parts)
        w.uc.mem_write(CS1 & ~0xfff, b"\xa5" * 0x1000)
        for n, v in (("lp_dirty", 0), ("lp_nowrite", 0), ("lp_backup", 0), ("lp_needfile", 0), ("lp_cs1_busy", 0), ("lp_cs1_again", 0)):
            w.put(w.syms[n], v)
        w.put(CUR_BANK, bank), w.put(EDITED, 0, 4), w.put(BLOB + BANK_EDITED, 0, 4)
        w.uc.mem_write(w.syms["lp_clip"], clip), w.uc.mem_write(w.syms["lp_undo"], undo)

    def state():
        """The table, the two kept Parts, the file due, the bank marked edited (RAM, CS1), the writes to CS1."""
        return (w.table(), bytes(w.uc.mem_read(w.syms["lp_clip"], PART_B)), bytes(w.uc.mem_read(w.syms["lp_undo"], PART_B)),
                w.var("lp_dirty"), w.get(BLOB + BANK_EDITED, 4), w.get(EDITED, 4), len(w.writes))

    def notify(dst, src, length=PART_LEN):
        w.run("lp_ed_copy_pre", d0=dst, d1=src, d2=length)
        return state()

    still = (parts, one, two, 0, 0, 0, 0)
    reset()
    got = notify(CLIP, part(2))
    check("COPY (a Part to stock's clipboard): the Part's 96 bytes are kept beside it, and nothing else moves or is due",
          got == (parts, parts[at(2):at(2) + PART_B], two, 0, 0, 0, 0), f"kept {got[1][:6].hex()}, want {parts[at(2):at(2) + 6].hex()}; {got[3:]}")
    reset()
    got = notify(UNDO, part(1))
    check("a Part to stock's undo buffer (before a paste or a clear): its 96 bytes are kept for the undo, and nothing else moves",
          got == (parts, one, parts[at(1):at(1) + PART_B], 0, 0, 0, 0), f"kept {got[2][:6].hex()}, want {parts[at(1):at(1) + 6].hex()}; {got[3:]}")

    wrong = []
    for name, src, held, p in (("PASTE", CLIP, one, 3), ("UNDO", UNDO, two, 0)):
        reset()
        w.put(CUR_TRACK, track), w.put(CUR_PART, p), w.put(TRIGS_HELD, 0, 2), w.put(SCENE_HELD, 0, 4)
        w.put(PAGE_SHOWN, 1, 4), w.put(MIDI_MODE, 0, 4), w.put(DIALOG, 0, 4), w.put(SETUP_RECORD + 8, 0, 4)
        w.run("lp_page_close")
        w.run("lp_page_open")
        got = notify(part(p), src)
        drawn = w.drawn()
        w.run("lp_page_close")
        want = parts[:at(p)] + held + parts[at(p) + PART_B:]
        cs1 = w.copy()
        shown = [str(held[3 * track + k]) for k in range(3)] + [str(v) if v else "OFF" for v in held[3 * track + ref.LFOS:][:3]]
        if (got[:6] != (want, one, two, 1, 1, 1) or cs1[:4] != CS1_MAGIC or cs1[16:] != want[bank * BANK_B:(bank + 1) * BANK_B]
                or not all(v in drawn for v in shown)):
            wrong.append(f"{name}: table {'right' if got[0] == want else 'wrong'}, due and marks {got[3:6]}, CS1 "
                         f"{'right' if cs1[16:] == want[bank * BANK_B:(bank + 1) * BANK_B] else 'wrong'}, drawn {drawn}")
    check("PASTE and UNDO (the clipboard, the undo buffer over a Part): the 96 bytes kept from that buffer replace the Part's, its saved "
          "copy and every other byte stay; the file is due, CS1 has the bank, the bank is marked edited and the page shows the values",
          not wrong, "; ".join(wrong))

    wrong = []
    for name, dst, src, length in (("a track's length to the clipboard", CLIP, part(2), 0x91a), ("a track's length over a Part", part(2), CLIP, 0x91a),
                                   ("the Part's copy in CS1", PARTS_CS1 + 2 * PART_LEN, CLIP, PART_LEN),
                                   ("into the middle of a Part", part(2) + 2, CLIP, PART_LEN), ("from the middle of a Part", CLIP, part(2) + 2, PART_LEN),
                                   ("past the fourth Part", part(4), UNDO, PART_LEN), ("from past the fourth Part", UNDO, part(4), PART_LEN),
                                   ("under the first Part", part(0) - PART_LEN, CLIP, PART_LEN), ("the clipboard to the undo buffer", UNDO, CLIP, PART_LEN),
                                   ("the undo buffer to the clipboard", CLIP, UNDO, PART_LEN), ("a Part over a Part", part(1), part(2), PART_LEN)):
        reset()
        got = notify(dst, src, length)
        if got != still:
            wrong.append(f"{name}: table {'kept' if got[0] == parts else 'moved'}, clipboard {'kept' if got[1] == one else 'moved'}, "
                         f"undo {'kept' if got[2] == two else 'moved'}, {got[3:]}")
    check("any other copy changes nothing: another length, the Part's copy in CS1, an address that is not a Part's start or is outside the "
          "bank's four, and a copy between the two buffers or between two Parts", not wrong, "; ".join(wrong))

    reset()
    notify(CLIP, part(2))
    notify(UNDO, part(0))
    pasted = notify(part(0), CLIP)[0]
    undone = notify(part(0), UNDO)[0]
    check("a Part copied, pasted over another and undone: the other Part has the first's values, then its own again",
          pasted == parts[:at(0)] + parts[at(2):at(2) + PART_B] + parts[at(0) + PART_B:] and undone == parts,
          f"pasted {'right' if pasted != parts else 'nothing'}, undone {'right' if undone == parts else 'wrong'}")


def bank_stored(w):
    """SAVE CUR BANK and RELOAD CUR BANK: STORE's bankcopy (d0 the file stock copied to, d1 the one it copied from), after stock's copy."""
    clients = runpy.run_path(str(ROOT / "modules/store/manifest.py"))["CLIENTS"]
    if not check("the unit follows a bank's save and reload: lp_st_bankcopy, registered with STORE",
                 "lp_st_bankcopy" in w.syms and any(c[1] == "lp" and "bankcopy" in c[2] for c in clients)):
        return
    rng = random.Random(51)
    parts, stored, old = (bytes(rng.randrange(128) for _ in range(FILE_B)) for _ in range(3))
    high = bytes(v | 0x80 if i % 7 == 0 else v for i, v in enumerate(stored))                   # a byte past 127 reads as its low seven bits
    bank_of = lambda table, b: table[b * BANK_B:(b + 1) * BANK_B]                               # noqa: E731
    with_bank = lambda table, b, data: table[:b * BANK_B] + data + table[(b + 1) * BANK_B:]     # noqa: E731
    path = lambda b, kind: f"{DIR}/bank{b + 1:02d}.{kind}"                                      # noqa: E731  (stock's "%s/bank%02d.work")
    bad = {"none": None, "a wrong CRC": packed(stored, crc=1), "another length": packed(stored[:FILE_B // 2], length=FILE_B // 2)}

    def reset(current=3, dirty=0, nowrite=0, table=parts, files=None):
        w.set_table(table)
        w.uc.mem_write(CS1 & ~0xfff, b"\xa5" * 0x1000)
        for n, v in (("lp_dirty", dirty), ("lp_nowrite", nowrite), ("lp_backup", 0), ("lp_needfile", 0), ("lp_cs1_busy", 0), ("lp_cs1_again", 0)):
            w.put(w.syms[n], v)
        w.put(CUR_BANK, current), w.put(EDITED, 0, 4), w.put(BLOB + BANK_EDITED, 0, 4)
        w.files, w.fail = {k: v for k, v in (files or {}).items() if v is not None}, set()

    def copy(to, source):
        """Stock copied `source` to `to` -> the table, the files, the file due, the bank marked edited (RAM, CS1), the writes to CS1."""
        w.uc.mem_write(STATE, to.encode() + b"\0")
        w.uc.mem_write(STATE + 0x200, source.encode() + b"\0")
        w.run("lp_st_bankcopy", d0=STATE, d1=STATE + 0x200)
        return w.table(), dict(w.files), w.var("lp_dirty"), w.get(BLOB + BANK_EDITED, 4), w.get(EDITED, 4), len(w.writes)

    wrong = []
    for b in (0, 3, 15):
        mine = {path(b, "work"): b"stock's", path(b, "strd"): b"stock's"}
        reset(files={STRD: packed(stored), **mine})
        got = copy(path(b, "strd"), path(b, "work"))
        if got != (parts, {STRD: packed(with_bank(stored, b, bank_of(parts, b))), **mine}, 0, 0, 0, 0):
            wrong.append(f"bank {b + 1}: table {'kept' if got[0] == parts else 'moved'}, files {sorted(got[1])}, lfophs.strd "
                         f"{'right' if got[1].get(STRD) == packed(with_bank(stored, b, bank_of(parts, b))) else 'wrong'}, {got[2:]}")
    check("SAVE CUR BANK (a bank's .work copied to its .strd): lfophs.strd takes that bank's 768 bytes from the table and keeps its other "
          "banks; the table, lfophs.work, the marks and CS1 are not touched", not wrong, "; ".join(wrong))

    wrong = []
    for name, data in bad.items():
        mine = {path(5, "work"): b"stock's", path(5, "strd"): b"stock's"}
        reset(files={STRD: data, **mine})
        got = copy(path(5, "strd"), path(5, "work"))
        if got[1] != {STRD: packed(with_bank(bytes(FILE_B), 5, bank_of(parts, 5))), **mine} or got[0] != parts:
            wrong.append(f"{name}: files {sorted(got[1])}")
    check(f"with no lfophs.strd, or one that is not the unit's ({', '.join(n for n in bad if n != 'none')}), it is written with that bank "
          "and every other bank at 0", not wrong, "; ".join(wrong))

    wrong = []
    track, p = 2, 1
    for b, current in ((3, 3), (0, 0), (15, 15), (3, 9)):
        mine = {path(b, "work"): b"stock's", path(b, "strd"): b"stock's"}
        reset(current=current, files={STRD: packed(high), WORK: packed(old), **mine})
        w.put(CUR_TRACK, track), w.put(CUR_PART, p), w.put(TRIGS_HELD, 0, 2), w.put(SCENE_HELD, 0, 4)
        w.put(PAGE_SHOWN, 1, 4), w.put(MIDI_MODE, 0, 4), w.put(DIALOG, 0, 4), w.put(SETUP_RECORD + 8, 0, 4)
        w.run("lp_page_close")
        w.run("lp_page_open")
        got = copy(path(b, "work"), path(b, "strd"))
        drawn, cs1 = w.drawn(), w.copy()
        w.run("lp_page_close")
        want = with_bank(parts, b, bank_of(stored, b))
        held = bank_of(want, current)[p * PART_B:(p + 1) * PART_B]
        shown = [str(held[3 * track + k]) for k in range(3)] + [str(v) if v else "OFF" for v in held[3 * track + ref.LFOS:][:3]]
        in_cs1 = cs1[:4] == CS1_MAGIC and cs1[16:] == bank_of(want, b) if b == current else got[5] == 0
        if (got[:5] != (want, {STRD: packed(high), WORK: packed(want), **mine}, 0, 0, 0) or not in_cs1
                or not all(v in drawn for v in shown)):
            wrong.append(f"bank {b + 1} with bank {current + 1} current: table {'right' if got[0] == want else 'wrong'}, lfophs.work "
                         f"{'right' if got[1].get(WORK) == packed(want) else 'wrong'}, due and marks {got[2:5]}, CS1 "
                         f"{'right' if in_cs1 else 'wrong'}, drawn {drawn}")
    check("RELOAD CUR BANK (a bank's .strd copied to its .work): the table's bank is lfophs.strd's, each value 0..127, and no other bank "
          "moves; lfophs.work is written with it for the load that follows, nothing is left due, the bank is not marked edited, the "
          "open page shows the values, and CS1 has the bank when it is the current one and is not written for another", not wrong,
          "; ".join(wrong))

    wrong = []
    mine = {path(3, "work"): b"stock's", path(3, "strd"): b"stock's"}
    same = with_bank(parts, 3, bank_of(stored, 3))                  # the table's bank is what is stored already
    reset(dirty=1, table=same, files={STRD: packed(stored), WORK: packed(old), **mine})
    got = copy(path(3, "work"), path(3, "strd"))
    if got[:3] != (same, {STRD: packed(stored), WORK: packed(same), **mine}, 0):
        wrong.append(f"turned back and not written: lfophs.work {'right' if got[1].get(WORK) == packed(same) else 'not the table'}, due {got[2]}")
    reset(table=same, files={STRD: packed(stored), WORK: packed(old), **mine})
    got = copy(path(3, "work"), path(3, "strd"))
    if got[:3] != (same, {STRD: packed(stored), WORK: packed(old), **mine}, 0) or any(c[:1] == ("store_fopen",) and c[2] == "w" for c in w.calls):
        wrong.append(f"nothing moved: {[c for c in w.calls if c[0] == 'store_fopen']}")
    reset(table=same, files={STRD: packed(stored), **mine})
    got = copy(path(3, "strd"), path(3, "work"))
    if got[:2] != (same, {STRD: packed(stored), **mine}) or any(c[:1] == ("store_fopen",) and c[2] == "w" for c in w.calls):
        wrong.append(f"a save with nothing to store: {[c for c in w.calls if c[0] == 'store_fopen']}")
    check("a bank that is as stored already. Reloaded: values turned back and not yet written are written, so the load that follows "
          "reads them, and with nothing due no file is written. Saved: lfophs.strd is read and not written", not wrong, "; ".join(wrong))

    wrong = []
    for name, data in bad.items():
        reset(files={STRD: data, WORK: packed(old), **mine})
        got = copy(path(3, "work"), path(3, "strd"))
        want = with_bank(parts, 3, bytes(BANK_B))
        if got[0] != want or got[1].get(WORK) != packed(want) or got[2]:
            wrong.append(f"{name}: table {'right' if got[0] == want else 'wrong'}, due {got[2]}")
    check("a bank reloaded with no lfophs.strd, or one that is not the unit's, has every Part at 0, as a project reloaded with nothing "
          "stored; the other banks stay", not wrong, "; ".join(wrong))

    reset(files={STRD: packed(stored), WORK: packed(old), path(3, "work"): b"stock's"})
    files = dict(w.files)
    got = copy(path(3, "work"), path(3, "strd"))
    check("a reload stock had no stored bank for (its copy failed: no bank04.strd) changes nothing",
          got == (parts, files, 0, 0, 0, 0), f"table {'kept' if got[0] == parts else 'moved'}, files {sorted(got[1])}, {got[2:]}")

    wrong = []
    project = f"{DIR}/project"
    others = {"the project's file": (f"{project}.strd", f"{project}.work"), "two banks": (path(3, "strd"), path(4, "work")),
              "two banks back": (path(3, "work"), path(4, "strd")),
              "a .work to a .work": (path(3, "work"), path(3, "work")), "a .strd to a .strd": (path(3, "strd"), path(3, "strd")),
              "bank00": (f"{DIR}/bank00.strd", f"{DIR}/bank00.work"), "bank17": (f"{DIR}/bank17.work", f"{DIR}/bank17.strd"),
              "one digit": (f"{DIR}/bank4.strd", f"{DIR}/bank4.work"), "letters for the number": (f"{DIR}/bankAB.work", f"{DIR}/bankAB.strd"),
              "the character after 9 for a digit": (f"{DIR}/bank0:.work", f"{DIR}/bank0:.strd"),
              "a longer name": (f"{DIR}/xbank04.strd", f"{DIR}/xbank04.work"), "a directory named as a bank": (f"{DIR}/bank04.work/a", f"{DIR}/bank04.strd/a"),
              "another kind": (f"{DIR}/bank04.bak", f"{DIR}/bank04.work"), "another kind back": (f"{DIR}/bank04.work", f"{DIR}/bank04.bak"),
              "capitals": (f"{DIR}/BANK04.STRD", f"{DIR}/BANK04.WORK"), "empty paths": ("", "")}
    for name, (to, source) in others.items():
        reset(files={STRD: packed(stored), WORK: packed(old), to: b"stock's", source: b"stock's"})
        files = dict(w.files)
        got = copy(to, source)
        if got != (parts, files, 0, 0, 0, 0) or any(c[0].startswith("store_f") for c in w.calls):
            wrong.append(f"{name}: table {'kept' if got[0] == parts else 'moved'}, files {'kept' if got[1] == files else 'changed'}, {w.calls[:2]}")
    check(f"any other copy changes nothing and opens no file: {', '.join(others)}", not wrong, "; ".join(wrong))

    wrong = []
    for name, (to, source) in (("save", (path(3, "strd"), path(3, "work"))), ("reload", (path(3, "work"), path(3, "strd")))):
        reset(nowrite=1, files={STRD: packed(stored), WORK: packed(old), **mine})
        files = dict(w.files)
        got = copy(to, source)
        if got != (parts, files, 0, 0, 0, 0):
            wrong.append(f"{name}: table {'kept' if got[0] == parts else 'moved'}, files {'kept' if got[1] == files else 'changed'}")
    check("with lfophs.work refused and not replaced, a bank's save and reload touch neither the table nor a file", not wrong, "; ".join(wrong))


def locks(w0, w):
    """Step and scene locks: the unit as built with LFO PHASE SMOOTH LOCKS (`w`, PAGES' locks unit played by the gate) and without (`w0`)."""
    need = ("lp_lk_ctx", "lp_lk_turn", "lp_lk_part", "lp_lk_redraw", "lp_lk_built")
    if not check("the unit has PAGES' four lock callbacks and the step entry, with the locks and without",
                 all(n in x.syms for n in need for x in (w, w0)), f"{[n for n in need if n not in w.syms]}"):
        return
    rng = random.Random(51)
    parts = bytes(rng.randrange(1, 120) for _ in range(FILE_B))
    track, bank, part = 2, 3, 1
    here = bank * BANK_B + part * PART_B + 3 * track            # the page's Part and track: PHS 1-3, then SMT 1-3 LFOS on

    def stock(x, midi=0, trigs=0, scene=0):
        x.set_table(parts)
        x.put(CUR_TRACK, track), x.put(CUR_PART, part), x.put(CUR_BANK, bank)
        x.put(TRIGS_HELD, trigs, 2), x.put(SCENE_HELD, scene, 4)
        x.put(PAGE_SHOWN, 1, 4), x.put(MIDI_MODE, midi, 4), x.put(DIALOG, 0, 4), x.put(SETUP_RECORD + 8, 0, 4)
        for t in range(8):                              # every track plays the page's Part
            x.put(PLAY_BANK + t, bank), x.put(PLAY_BANK + 8 + t, part)
            x.put(MPLAY_BANK + t, bank), x.put(MPLAY_BANK + 8 + t, part)
        x.locked, x.held = {}, {}

    def opened(x, midi=0, **state):
        stock(x, midi)
        x.run("lp_page_close")
        x.run("lpm_page_open" if midi else "lp_page_open")
        stock(x, midi, **state)

    # PAGES' callbacks
    opened(w)
    ctx = [w.run("lp_lk_ctx")[0]]
    w.run("lp_page_close")
    ctx.append(w.run("lp_lk_ctx")[0])
    opened(w, midi=1)
    ctx.append(w.run("lp_lk_ctx")[0])
    w.run("lp_page_close")
    check("lp_lk_ctx: the audio page in front is PAGES' page 2 on its track; closed, or the MIDI tracks' page, it is none",
          ctx == [0x8000 | LK_PAGE << 8 | track, 0, 0], f"{[hex(c) for c in ctx]}")
    turns = [(LK_PAGE, 0, 10, 5, 15), (LK_PAGE, 5, 126, 9, 127), (LK_PAGE, 3, 2, -9, 0), (LK_PAGE, 1, 77, 0, 77), (LK_PAGE, 6, 10, 1, MASK),
             (1, 0, 10, 1, MASK), (3, 2, 10, 1, MASK)]
    got = [w.run("lp_lk_turn", p, slot, value, delta)[0] for p, slot, value, delta, _want in turns]
    check("lp_lk_turn: a turn of one of the page's six slots gives the value moved and held in 0..127, the value itself for no turn; a "
          "seventh slot or another page takes no lock", got == [t[4] for t in turns], f"{got}")
    stock(w)
    got = [w.run("lp_lk_part", LK_PAGE, t, slot)[0] for t in (track, 7) for slot in range(6)]
    want = [parts[bank * BANK_B + part * PART_B + 3 * t + (slot if slot < 3 else ref.LFOS + slot - 3)] for t in (track, 7) for slot in range(6)]
    check("lp_lk_part: the slot's value in the Part the pages edit, where a new lock starts", got == want, f"{got}, want {want}")
    opened(w)
    w.run("lp_lk_redraw", LK_PAGE)
    drawn = len(w.drawn())
    w.run("lp_lk_redraw", 1)
    other = len(w.drawn())
    w.run("lp_page_close")
    w.run("lp_lk_redraw", LK_PAGE)
    check("lp_lk_redraw draws the open page for its own id, and nothing for another page's or when closed",
          (drawn, other, len(w.drawn())) == (12, 0, 0), f"{drawn}, {other}, {len(w.drawn())} texts")

    # the page while a trig or a scene is held
    wrong = []
    for name, state in (("a trig", dict(trigs=0x0010)), ("scene A", dict(scene=1)), ("scene B", dict(scene=2))):
        opened(w, **state)
        w.run("lp_page_tick")
        stays = w.run("lp_page_shown")[0]
        opened(w, midi=1, **state)
        w.run("lp_page_tick")
        midi = w.run("lp_page_shown")[0]
        opened(w0, **state)
        w0.run("lp_page_tick")
        if (stays, midi, w0.run("lp_page_shown")[0]) != (1, 0, 0):
            wrong.append(f"{name}: with the locks the audio page is {'open' if stays else 'closed'}, the MIDI page "
                         f"{'open' if midi else 'closed'}; without them the audio page is {'open' if w0.run('lp_page_shown')[0] else 'closed'}")
    check("with the locks the audio page stays open while a trig or a scene is held, the turn being PAGES' lock; the MIDI tracks' page "
          "closes, and without the locks so does the audio page", not wrong, "; ".join(wrong))
    w.run("lp_page_close"), w0.run("lp_page_close")

    opened(w, trigs=0x0010)
    w.held = {(track, 0): 0x100 | 99, (track, 4): 0x100 | 0, (track, 5): 0, "all": 0}      # held: PHS 1 locked at 99, SMT 2 at OFF
    w.run("lp_lk_redraw", LK_PAGE)
    drawn, marks = w.drawn(), [c for c in w.calls if c[0] == "fill"]
    values = ["99", str(parts[here + 1]), str(parts[here + 2]), str(parts[here + ref.LFOS]), "OFF", str(parts[here + ref.LFOS + 2])]
    w.held = {}
    w.run("lp_lk_redraw", LK_PAGE)
    plain, none = w.drawn(), [c for c in w.calls if c[0] == "fill"]
    w.run("lp_page_close")
    check("drawn with a trig or a scene held, a slot with a lock shows the lock's value, marked, and the others the Part's; with none "
          "held every slot shows the Part's and none is marked",
          all(v in drawn for v in values) and len(marks) == 2 and not none
          and all(str(parts[here + (k if k < 3 else ref.LFOS + k - 3)]) in plain for k in range(6)), f"{drawn}, {len(marks)} marked; {plain}, {len(none)}")

    # what the audio engine plays
    stock(w)
    w.locked = {(track, 0): 100, (track, 4): 0, (5, 2): 200}      # PHS 1 and SMT 2 of the track, PHS 3 of track 6 (past 127: its low bits)
    w.put(TEMPO24, 2880, 4)
    w.run("lp_page_tick")
    asked = [c[1:] for c in w.calls if c[0] == "pg_lk_value"]
    phase, smooth = (bytes(w.uc.mem_read(w.syms[n], ref.LFOS)) for n in ("lp_phase", "lp_smooth"))
    mphase = bytes(w.uc.mem_read(w.syms["lp_mphase"], ref.LFOS))
    base = lambda t, slot: parts[bank * BANK_B + part * PART_B + 3 * t + (slot if slot < 3 else ref.LFOS + slot - 3)]     # noqa: E731
    want_p = bytes(w.locked.get((i // 3, i % 3), base(i // 3, i % 3)) & 127 for i in range(ref.LFOS))
    want_s = bytes(w.locked.get((i // 3, 3 + i % 3), base(i // 3, 3 + i % 3)) & 127 for i in range(ref.LFOS))
    check("lp_page_tick asks PAGES' locks for each audio track's six values, with the Part's as the base, and gives the engine what "
          "they answer in 0..127; the MIDI engine's are the Part's, unasked",
          sorted(asked) == sorted((LK_PAGE, t, slot, base(t, slot)) for t in range(8) for slot in range(6))
          and (phase, smooth) == (want_p, want_s) and mphase == bytes(parts[bank * BANK_B + part * PART_B + KIND_B:][:ref.LFOS]),
          f"{len(asked)} asked; PHS {phase[6:9].hex()} want {want_p[6:9].hex()}, SMT {smooth[6:9].hex()} want {want_s[6:9].hex()}")
    stock(w0)
    w0.run("lp_page_tick")
    check("without the locks the engine gets the Part's values and nothing of PAGES' locks is called (the unit links without them)",
          bytes(w0.uc.mem_read(w0.syms["lp_phase"], ref.LFOS)) == bytes(base(i // 3, i % 3) for i in range(ref.LFOS))
          and not any(c[0].startswith("pg_lk") for c in w0.calls))

    # a step built: its locks play when the next one is built, which is when it starts
    pat = lambda b, p, t, step, less=0: PATTERNS + b * 0x9b340 + p * 0x8ed8 + t * 0x91a + 0x10 * less + 7 - step // 8      # noqa: E731
    w.put(pat(2, 3, 5, 9), 1 << 1), w.put(pat(2, 3, 5, 9, 1), 0)                 # step 10 has a trig; step 11 none; step 12 a trigless one
    w.put(pat(2, 3, 5, 0), 0), w.put(pat(2, 3, 5, 0, 1), 0), w.put(pat(2, 3, 5, 11, 1), 1 << 3 | w.get(pat(2, 3, 5, 11, 1)))
    seen = []
    # (track, step, the builder's n: -1 from the rebuild, which the stopped sequencer and an edit make)
    for t, step, n in ((5, 9, 0), (5, 9, 1), (5, 10, 0), (5, 11, 1), (5, 12, 0), (6, 3, 0), (6, 4, 0), (5, 0, -1), (5, 0, -1), (5, 1, 0),
                       (8, 1, 0), (8, 2, 0)):
        w.run("lp_lk_built", t, 2, 3, step, n)
        seen.append([c[1:] for c in w.calls if c[0] == "pg_lk_step"])
    w0.run("lp_lk_built", 5, 2, 3, 9, 0)
    w0.run("lp_lk_built", 5, 2, 3, 10, 0)
    check("lp_lk_built (stock builds a step one ahead): the step built before on that track is handed to PAGES' locks, with whether it "
          "carries a trig or a trigless trig; the same step built again hands nothing; a rebuild hands nothing, the step built before it "
          "never started, and the step it builds is handed at the next; each track keeps its own, and a ninth track none",
          seen == [[], [], [(LK_PAGE, 5, 2, 3, 9, 1)], [(LK_PAGE, 5, 2, 3, 10, 0)], [(LK_PAGE, 5, 2, 3, 11, 1)], [], [(LK_PAGE, 6, 2, 3, 3, 0)],
                   [], [], [(LK_PAGE, 5, 2, 3, 0, 0)], [], []]
          and not any(c[0] == "pg_lk_step" for c in w0.calls), f"{seen}")


def step_wrapper():
    """LFO PHASE SMOOTH LOCKS' detour at the entry of stock's step builder (modules/lfo-phase-smooth-locks/step.s), on its own."""
    builder = 0x4009d1f0                            # where the builder goes on, past the two instructions the detour displaced
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        subprocess.run(["m68k-elf-as", "-mcpu=5475", "-o", str(d / "s.o"), str(ROOT / "modules/lfo-phase-smooth-locks/step.s")], check=True)
        subprocess.run(["m68k-elf-ld", "-N", "-Ttext", hex(AT), "-e", "lpl_built", "-o", str(d / "s.elf"), str(d / "s.o"),
                        f"--defsym=lp_lk_built={STUB + 0x200:#x}"], check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(d / "s.elf"), str(d / "s.bin")], check=True)
        code = (d / "s.bin").read_bytes()
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(M.UC_CPU_M68K_CFV4E)
    uc.mem_map(AT, STACK + 0x1000 - AT)
    uc.mem_write(AT, code)
    for page in (STUB, builder & ~0xfff):
        uc.mem_map(page, 0x1000)
        uc.mem_write(page, bytes.fromhex("4e75") * 0x800)
    heard, left = [], []

    def hook(uc, addr, _size, _data):
        if addr == builder:
            left.append(addr)
            uc.emu_stop()
            return
        sp = uc.reg_read(M.UC_M68K_REG_A7)
        heard.append(struct.unpack(">5I", uc.mem_read(sp + 4, 20)))
        for n in ("d0", "d1", "a0", "a1"):              # what a C routine may change
            uc.reg_write(REGS[n], 0x0bad0bad)
    for a in (STUB + 0x200, builder):
        uc.hook_add(UC_HOOK_CODE, hook, begin=a, end=a)
    wrong = []
    for args in ((0, 0, 0, 0, MASK), (7, 15, 15, 63, 3), (3, 2, 9, 17, 1)):       # (track, bank, pattern, step, n)
        stack = [0x4009dca2, *args]
        sp = STACK - 4 * len(stack)
        uc.mem_write(sp, struct.pack(f">{len(stack)}I", *stack))
        uc.reg_write(M.UC_M68K_REG_SR, 0x2000)
        before = {n: 0x5a000000 + i for i, n in enumerate(REGS)}
        for n, reg in REGS.items():
            uc.reg_write(reg, before[n])
        uc.reg_write(M.UC_M68K_REG_A7, sp)
        heard.clear(), left.clear()
        uc.emu_start(AT, 0, count=10_000)
        after = {n: uc.reg_read(reg) for n, reg in REGS.items()}
        now = uc.reg_read(M.UC_M68K_REG_A7)
        frame = list(struct.unpack(">11I", uc.mem_read(now, 44))) if now == sp - 104 else []
        got = (list(heard), {n: f"{v:#x}" for n, v in after.items() if v != before[n]}, now - sp, bool(left),
               frame == [before[n] for n in ("d2", "d3", "d4", "d5", "d6", "d7", "a2", "a3", "a4", "a5", "a6")],
               list(struct.unpack(f">{len(stack)}I", uc.mem_read(sp, 4 * len(stack)))) == stack)
        if got != ([args], {}, -104, True, True, True):
            wrong.append(f"{args}: lp_lk_built called with {got[0]}, registers changed {got[1]}, sp moved {got[2]}, "
                         f"{'went on' if got[3] else 'did not go on'}, frame {'right' if got[4] else 'wrong'}, arguments "
                         f"{'kept' if got[5] else 'changed'}")
    check("LFO PHASE SMOOTH LOCKS' detour at the step builder's entry: lp_lk_built is called once with the builder's track, bank, pattern, "
          "step and n; the builder then goes on with every register as its caller left it, its frame made as the displaced instructions "
          "make it, and its arguments in place", not wrong, "; ".join(wrong))


def store_event():
    """STORE's partreloaded: store.s assembled with the tables of a remix of STORE and this module, its wrapper entered as the
    detour at the tail of stock's Part Reload (0x4004abc0) enters it, the client's handler played here."""
    inc = runpy.run_path(str(ROOT / "modules/store/manifest.py"))["store_inc"]({"STORE", "LFO PHASE SMOOTH"}, None)
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "remix.inc").write_text(inc)
        subprocess.run(["m68k-elf-as", "-mcpu=5475", "-I", str(d), "-o", str(d / "s.o"), str(ROOT / "modules/store/store.s")], check=True)
        missing = [ln.split()[-1] for ln in subprocess.check_output(["m68k-elf-nm", "-u", str(d / "s.o")], text=True).splitlines()]
        stubs = {n: STUB + 0x200 + 16 * i for i, n in enumerate(missing)}
        subprocess.run(["m68k-elf-ld", "-N", "-Ttext", hex(AT), "-e", "0", "-o", str(d / "s.elf"), str(d / "s.o"),
                        *[f"--defsym={n}={a:#x}" for n, a in stubs.items()]], check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(d / "s.elf"), str(d / "s.bin")], check=True)
        nm = subprocess.check_output(["m68k-elf-nm", str(d / "s.elf")], text=True)
        syms = {ln.split()[2]: int(ln.split()[0], 16) for ln in nm.splitlines() if len(ln.split()) == 3}
        code = (d / "s.bin").read_bytes()
    name = "STORE's partreloaded, at the tail of stock's Part Reload: after a reload each client's handler is called once with the Part; " \
           "with no saved copy (stock returned 0) none is; either way the registers stock saved come back from its frame, the others " \
           "and stock's result are kept whatever a handler leaves, and the routine returns to its caller"
    if not check("store.s has the wrapper and the unit's handler is in its table", "store_partreloaded" in syms
                 and "lp_st_partreloaded" in stubs and len(stubs) < 200, f"{sorted(n for n in syms if 'part' in n)}"):
        check(name, False, "no wrapper")
        return
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(M.UC_CPU_M68K_CFV4E)
    uc.mem_map(AT, STACK + 0x1000 - AT)
    uc.mem_write(AT, code)
    uc.mem_map(STUB, 0x1000)
    uc.mem_write(STUB, bytes.fromhex("4e75") * 0x800)
    heard = []

    def handler(uc, addr, _size, _data):
        if addr == RETURN:
            uc.emu_stop()
            return
        heard.append(uc.reg_read(M.UC_M68K_REG_D0))
        for reg in REGS.values():                       # a handler may leave every register changed
            uc.reg_write(reg, 0x0bad0bad)
    for a in (stubs["lp_st_partreloaded"], RETURN):
        uc.hook_add(UC_HOOK_CODE, handler, begin=a, end=a)
    frame = [0x11110000 + n for n in range(6)] + [0x22220001, 0x22220002]      # d2-d5, a2, a3 as Part Reload saved them; its eight bytes
    saved = dict(zip(("d2", "d3", "d4", "d5", "a2", "a3"), frame))
    wrong = []
    for result, part in ((1, 2), (1, 0), (0, 3)):
        sp = STACK - 4 * (len(frame) + 1)
        uc.mem_write(sp, struct.pack(f">{len(frame) + 1}I", *frame, RETURN))
        uc.reg_write(M.UC_M68K_REG_SR, 0x2000)
        before = {n: 0x5a000000 + i for i, n in enumerate(REGS)} | {"d0": result, "d4": part}
        for n, reg in REGS.items():
            uc.reg_write(reg, before[n])
        uc.reg_write(M.UC_M68K_REG_A7, sp)
        heard.clear()
        uc.emu_start(syms["store_partreloaded"], 0, count=10_000)
        after = {n: uc.reg_read(reg) for n, reg in REGS.items()}
        got = (list(heard), {n: f"{v:#x}" for n, v in after.items() if v != (before | saved)[n]}, uc.reg_read(M.UC_M68K_REG_A7) - sp,
               uc.reg_read(M.UC_M68K_REG_PC) == RETURN)
        if got != ([part] if result else [], {}, 4 * (len(frame) + 1), True):
            wrong.append(f"stock's result {result}, Part {part}: handlers called with {got[0]}, registers {got[1]}, sp moved {got[2]}, "
                         f"{'returned' if got[3] else 'did not return'}")
    check(name, not wrong, "; ".join(wrong))


def main():
    if not shutil.which("m68k-elf-as"):
        GATE.skip("verify_lfo_phase_smooth_unit", "no m68k-elf binutils (make setup-mac / make setup-linux)")
        return 0
    with tempfile.TemporaryDirectory() as d:
        unit = Unit(*assemble(d))
        whole, locked = Whole(d), Whole(d, locks=1)
    call(unit)
    value(unit)
    model()
    mcall(unit)
    mvalue(unit)
    tempo()
    stale = subprocess.run([sys.executable, str(WHOLE.parent / "generate.py"), "--check"], capture_output=True, text=True) \
        if shutil.which("m68k-elf-gcc") else None
    check("lfo_phase_smooth_unit.s is what generate.py writes from page.c, unit.s and hooks.s",
          stale is None or stale.returncode == 0, "no m68k-elf-gcc: not compared" if stale is None else (stale.stdout + stale.stderr).strip()[-200:])
    follow(whole)
    page(whole)
    file(whole)
    battery(whole)
    copied(whole)
    bank_stored(whole)
    locks(whole, locked)
    step_wrapper()
    store_event()
    print(f"verify_lfo_phase_smooth_unit: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
