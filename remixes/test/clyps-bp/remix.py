"""CLYPS beside BLACKPYRAMIDS_303 with the stock effects, SPRING REV and PLATE REV given up: one BLKPYRAMD per DSP core on CLYPS' loads too."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="clyps-bp",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="CLYPS beside BLACKPYRAMIDS_303 with the stock effects, SPRING REV and PLATE REV given up: one BLKPYRAMD per DSP core "
        "on CLYPS' loads too.",
    modules=("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE", "BLACKPYRAMIDS_303", "MACHINES",
             *stock.effects("SPRING REV", "PLATE REV")),
    fallback="NONE",
)
