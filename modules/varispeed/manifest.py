"""VARISPEED -- STATIC/FLEX TSTR VARI: tempo-locked varispeed, QUAN on PTCH, nothing emulated.

Source: `upstream/` is Zac Kyoti's repository, pinned to `dca2659`. The declaration is
`upstream/octabam-modules/varispeed/manifest.py`: the linked unit `vari_cf`
(`varispeed.s`, VARISPEED_EMUS's source with VEM_EMUS off, read from
`../varispeed-emus/` in the same checkout, with QUAN's rotary switch `tools/ui_switch.s`
inlined, its symbols local), re-linked and compared with the author's own
bytes (`reference`) every build, and `vari_store` (`varispeed_store.s`, its STORE handlers),
both placed in DRAM or a ROM cave by the `PLACE` setting (default DRAM); 16 detours and four
pokes; no DSP section. It requires STORE: the PART menu's CLEAR (0x4004a9d0) is STORE's
site, and VARISPEED holds and forgets there as a client (partclear, partsaved). Its source paths are
derived from its own directory, so it is executed here from the source on disk,
as the registry does for every manifest, and this file only re-exports its
MODULE. Nothing inside `upstream/` is edited here.
"""

import dataclasses
import pathlib
import runpy

from remix.schema import Category, Evidence, Level

_UPSTREAM = pathlib.Path(__file__).resolve().parent / "upstream" / "octabam-modules" / "varispeed" / "manifest.py"

MODULE = runpy.run_path(str(_UPSTREAM), run_name="remix_manifest_varispeed")["MODULE"]
# The build passes (modules, remix) to every include so a unit can resolve
# the remix's settings; the author's include takes only (modules). Adapted
# here, not in `upstream/`, as for MUTE_MODES: both the units themselves and
# the PLACE variant, which rebuilds `linked` from the author's own tuple.
def _adapt_unit(_unit):
    if callable(getattr(_unit, "include", None)):
        return dataclasses.replace(_unit, include=(lambda modules, remix, _inc=_unit.include: _inc(modules)))
    return _unit

_author_variant = MODULE.variant

def _adapted_variant(values):
    _out = dict(_author_variant(values)) if _author_variant else {}
    if "linked" in _out:
        _out["linked"] = tuple(_adapt_unit(_u) for _u in _out["linked"])
    return _out

# The module table's fields are octabam's (README.md, `make docs`), so they
# are added here rather than in the author's manifest.
MODULE = dataclasses.replace(
    MODULE, linked=tuple(_adapt_unit(_u) for _u in MODULE.linked), variant=_adapted_variant,
    category=Category.MACHINES, author="Zac Kyoti", author_url="https://github.com/Zac-Kyoti",
    evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", date="2026-10-15",
        note="(the VARI1 build, standalone image); QUAN's rotary switch, 23 Oct 2026 (standalone image)"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="KY18BC RC1", date="2026-11-20",
        note="VRG3 in KYOTI V1.8BC / V1.8C release candidates and VARISPEED_EMUS 140CVEMRC1 (the same source): "
             "QUAN 1/1 on entering VARI, its memory across a save, a project from an earlier build, a held VARI "
             "note's speed through a Part switch"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM45", date="2026-11-28",
        note="this octabam form beside BLACKPYRAMIDS_303 (VEM_BP, remixes/test/bp-varispeed; OCTABAM44 2026-11-27 "
             "the same VARISPEED bytes): VARI round trips through BLKPYRAMD (FLEX and STATIC come back on VARI with "
             "PTCH and QUAN; an ex-BLKPYRAMD track enters VARI at 1/1)"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="BC_VARI1", date="2026-12-28",
        note="this source (the frame poll's fast path, the light Part apply forgetting only on a bank / Part "
             "change, the per-voice trims) in a KYOTI V1.9BC test image, not this octabam form: VARI across "
             "pattern loops and Part changes, QUAN edits while playing, a project round trip, beside "
             "BLACKPYRAMIDS_303 and SIDECHAIN_COMPRESSOR"),))
