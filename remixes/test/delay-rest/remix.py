"""stock effects with DELAY REST: tracks whose stock DELAY is silent skip the delay's ring transfers."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="delay-rest",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with DELAY REST: tracks whose stock DELAY is silent skip the delay's ring transfers.",
    modules=("DELAY REST",
             *stock.EFFECTS),
    fallback="NONE",
)
