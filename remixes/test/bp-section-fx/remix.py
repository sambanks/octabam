"""BLACKPYRAMIDS_303 beside DSP modules: MODULATION, DISTORX, DELAY and VERBERATION, with FILTER and EQUALIZER kept.
The build places the voice like any effect's code; the ledger checks its X and Y against the others'."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="bp-section-fx",
    family="mods",
    evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OB_BPSFX1", date="2026-12-15",
                       note="plays and sounds as the author's standalone beside these effects"),),
    doc="BLACKPYRAMIDS_303 (BLKPYRAMD) placed by the builder beside MODULATION, DISTORX, DELAY and "
        "VERBERATION (in place of the stock reverbs); FILTER and EQUALIZER kept.",
    modules=("BLACKPYRAMIDS_303", "MODULATION", "DISTORX", "DELAY",
             "VERBERATION", "VERB PLATE", "VERB ROOM", "VERB HALL", "VERB PARTS",
             "FILTER", "EQUALIZER"),
    fx1=("FILTER", "EQUALIZER", "MODULATION", "DISTORX"),
    hidden=("VERB PLATE", "VERB ROOM", "VERB HALL"),
    fallback="NONE",
)
