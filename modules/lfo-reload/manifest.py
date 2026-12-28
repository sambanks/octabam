"""LFO RELOAD -- the stock LFO reload at a pattern change, the same writes in about half the instructions.

With LFO AUTO CHANGE on (the default), the pattern-change Part apply 0x40009e00(bank, p) reloads every track's
three LFOs from the Part. On a pattern loop it runs inside the frame interrupt, on step 1's frame, which is the
frame that arrives late. The stock loop recomputes each address on every pass (~1,930 instructions for the 16
tracks); this module's loop walks pointers and writes the same bytes to the same places (~1,000). Nothing a
musician sets or hears changes: LFO AUTO CHANGE behaves as stock, on or off.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

MODULE = Module(
    name="lfo-reload", key="LFO RELOAD", kind=Kind.CF_PATCH,
    category=Category.PARTS, author="sambanks", author_url="https://github.com/sambanks",
    doc="The pattern-change LFO reload (LFO AUTO CHANGE) in about half the instructions; the same writes.",
    evidence=(Evidence(Level.UNIT, unit="MKI", who="sambanks", ref="verify_lfo_reload",
        note="unit, FORSAM A09 with one OCTA303: the frame after step 1 2 to 4 us less late in each of 4 alternating "
             "pairs; the writes equal stock's on 80 randomised Parts (verify_lfo_reload)"),),
    linked=(Linked("lforeload", "modules/lfo-reload/lforeload.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_lfo_reload.py", venv=True, once=True),),
    detours=(
        # The LFO loop's first instruction, after stock's `tst.b 0x80000050` / `beq.w 0x4000a138` (DIRECT JUMP
        # KYOTI's dj_lfoq holds the tst); 0x4000a138 (the two sys posts) reads only d5 and d6.
        Detour(0x40009ec8, bytes.fromhex("41f980000dbc"), "lforeload", "lr_reload",
               "pattern-change apply: the LFO AUTO CHANGE reload", kind="jmp"),
    ),
)
