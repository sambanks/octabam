"""STOCK VERB PARTS -- a Part saved with VERBERATION opens on the stock reverb of its mode, at the nearest settings.

The way back from octabam-verbs, for a remix with PLATE, SPRING and DARK REV and no VERBERATION: PLATE becomes PLATE
REV, ROOM SPRING REV, HALL DARK REV and 80S PLATE REV with its gate on. VERB PARTS' source and tables
(modules/verb-parts), built the other way round.
"""
import importlib.util
import pathlib

from remix.schema import Category, Gate, Kind, Linked, Module, Evidence, Level

_spec = importlib.util.spec_from_file_location(
    "verb_parts_manifest", pathlib.Path(__file__).resolve().parents[1] / "verb-parts/manifest.py")
_fwd = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fwd)
convert = _fwd.convert

STOCK = ("PLATE REV", "SPRING REV", "DARK REV")       # ids 0x14, 0x15, 0x16, in that order: vp_tab's rows


def modes():
    """VERBERATION's twelve default bytes per TYPE, from its manifest."""
    from remix import registry
    m = registry.modules()["VERBERATION"]
    base = [p.default or 0 for p in m.params][:12]
    out = []
    for t in range(4):
        row = list(base)
        for slot, v in next(v for v in m.mode_views if v.mode == t).defaults.items():
            row[slot] = v
        row[6] = t
        out.append(row)
    return out


def table_inc(modules, remix):
    from remix import registry
    stock = [[p.default or 0 for p in modules[k].params][:12] for k in STOCK]
    for i, k in enumerate(STOCK):
        if modules[k].menu.fx2_id != 0x14 + i:
            raise ValueError(f"STOCK VERB PARTS: {k} is on id 0x{modules[k].menu.fx2_id:02x}, not 0x{0x14 + i:02x}")
    words, octets = convert.back_tables(modes(), stock)
    out = ["        .set    VP_BACK, 1", f"        .set    VB_ID, {registry.modules()['VERBERATION'].menu.fx2_id}",
           "        .data", "        .balign  2"]
    for name, label in (("stock", "vp_stock"), ("verb", "vp_verb"), ("size", "vp_sizes")):
        out += convert.rows(label, words[name], ".word")
    out += convert.rows("vp_tab", sum(stock, [])) + convert.rows("vp_kind", convert.KIND_OF)
    for name, vals in octets.items():
        out += convert.rows(f"vp_{name}", vals)
    return "\n".join(out) + "\n"


MODULE = Module(
    name="verb-parts-back", key="STOCK VERB PARTS", kind=Kind.CF_PATCH,
    category=Category.PARTS, author="sambanks", author_url="https://github.com/sambanks",
    doc="A Part saved with VERBERATION opens on PLATE, SPRING or DARK REV, whichever its mode is nearest to, at the nearest settings.",
    evidence=(Evidence(Level.EMULATOR, ref="verify_verb_parts",
        note="verify_verb_parts (the port); not run on a unit"),),
    requires=STOCK,
    conflicts=(("VERBERATION", "its Parts are its own there, with nothing to convert"),
               ("VERB PARTS", "the same conversion the other way round")),
    linked=(Linked("verbpartsback", "modules/verb-parts/verbparts.s", cpu="5475", include=table_inc, dram=True),),
    gates=(Gate("tools/verify/verify_verb_parts.py", venv=True, project=True),),
    detours=_fwd.detours("verbpartsback"),
)
