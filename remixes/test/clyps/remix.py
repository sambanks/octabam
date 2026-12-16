"""stock effects with CLYPS: load any pattern's sequence for one track while the pattern plays."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="clyps",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with CLYPS: load any pattern's sequence for one track while the pattern plays.",
    modules=("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE",
             *stock.EFFECTS),
    fallback="NONE",
)
