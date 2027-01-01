"""BLACKPYRAMIDS_303 (BLKPYRAMD, a TB-303 voice as a track machine) with the stock effects, SPRING REV and PLATE REV given up."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="blackpyramids-303",
    family="mods", evidence=(
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM88", date="2026-12-29",
                 note="BLKPYRAMD as a MACHINES client, its section with one-word branches: all good"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OB_BPSEC1", date="2026-12-15",
                 note="this set with the voice as a DSP section: plays and sounds as the author's standalone"),
        Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM43", date="2026-11-19",
                 note="the earlier form, the voice written over SPRING REV (PLATE REV kept)"),),
    doc="BLACKPYRAMIDS_303 (BLKPYRAMD, a TB-303 voice as a track machine) with the stock effects, SPRING REV and PLATE REV given up.",
    modules=("BLACKPYRAMIDS_303", "MACHINES",
             *stock.effects("SPRING REV", "PLATE REV")),
    fallback="NONE",
)
