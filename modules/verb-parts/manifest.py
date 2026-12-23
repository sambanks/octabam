"""VERB PARTS -- a Part saved with a stock reverb opens on VERBERATION, in the matching mode at the nearest settings.

octabam-verbs gives up PLATE, SPRING and DARK REV and offers one reverb row, VERBERATION. This module converts a Part
that holds one of the stock reverbs' ids before the firmware reads it: in the stock Part validator (every Part of a
bank as it is loaded, every Kit of kits.work) and in the two routines that apply a Part to the engine. PLATE REV
becomes PLATE, SPRING REV ROOM and DARK REV HALL, with TIME, MIX, HP, LP, DAMP, GATE and PRE carried over
(convert.py). VERB PLATE, ROOM and HALL stay on the three ids as hidden rows (no chooser row): they hold each mode's
defaults for the table, and an id that reached the engine some other way would still run VERBERATION's code. STOCK
VERB PARTS (modules/verb-parts-back) is the way back, for a remix with the stock reverbs.
"""
import importlib.util
import pathlib

from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Evidence, Level

_spec = importlib.util.spec_from_file_location("verb_parts_convert", pathlib.Path(__file__).with_name("convert.py"))
convert = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(convert)

ROWS = ("VERB PLATE", "VERB ROOM", "VERB HALL")      # ids 0x14, 0x15, 0x16, in that order: vp_tab's rows


def table_inc(modules, remix):
    """VB_ID (VERBERATION's id in this remix), vp_tab (per stock id, the mode's twelve default bytes, from the hidden
    rows' manifests: each is VERBERATION's knobs in one mode) and convert.py's forward tables."""
    modes = []
    for i, key in enumerate(ROWS):
        m = modules[key]
        if m.menu.fx2_id != 0x14 + i:
            raise ValueError(f"VERB PARTS: {key} is on id 0x{m.menu.fx2_id:02x}, not 0x{0x14 + i:02x}")
        modes.append([p.default or 0 for p in m.params][:12])
    out = ["        .set    VP_BACK, 0", f"        .set    VB_ID, {modules['VERBERATION'].menu.fx2_id}", "        .data"]
    out += convert.rows("vp_tab", sum(modes, []))
    for name, vals in convert.forward_tables(modes).items():
        out += convert.rows(f"vp_{name}", vals)
    return "\n".join(out) + "\n"


def detours(unit):
    """Not at the entries of the two apply routines: those are VARISPEED's (rp_apply1, rp_apply2), whose stubs replay
    the prologue and come back. Nothing before these sites reads the Part."""
    return (
        Detour(0x40002320, bytes.fromhex("206f00644a280010"), unit, "vp_validate",
               "the Part validator's body (a bank's Parts at its load, KITS' library): convert the Part first", pad_to=8, kind="jmp"),
        Detour(0x400090aa, bytes.fromhex("13c080001828"), unit, "vp_apply",
               "Part apply (bank in a5, p in a6): convert the Part's FX2 pages before it is read", kind="jmp"),
        Detour(0x40009e10, bytes.fromhex("13c680001828"), unit, "vp_patapply",
               "pattern-change apply (bank in d6, p in d5): the same", kind="jmp"),
    )


MODULE = Module(
    name="verb-parts", key="VERB PARTS", kind=Kind.CF_PATCH,
    category=Category.PARTS, author="sambanks", author_url="https://github.com/sambanks",
    doc="A Part saved with PLATE, SPRING or DARK REV opens on VERBERATION, in PLATE, ROOM or HALL mode at the nearest settings.",
    evidence=(Evidence(Level.EMULATOR, ref="verify_verb_parts",
        note="verify_verb_parts (the port); not run on a unit"),),
    requires=ROWS + ("VERBERATION",),
    linked=(Linked("verbparts", "modules/verb-parts/verbparts.s", cpu="5475", include=table_inc, dram=True),),
    gates=(Gate("tools/verify/verify_verb_parts.py", venv=True, project=True),),
    detours=detours("verbparts"),
)
