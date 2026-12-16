"""stock effects with PICKUP XFADE: seamless loop-boundary and overdub crossfades on Pickup Machines."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="pickup-xfade",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_pickup_xfade"),),
    doc="stock effects with PICKUP XFADE: seamless loop-boundary and overdub crossfades on Pickup Machines.",
    modules=("PICKUP XFADE", "ATA WRITE GUARD",
             *stock.EFFECTS),
    fallback="NONE",
)
