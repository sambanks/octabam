"""stock effects with REC CROSS-TRACK FIX: active R1-R8 buffers stay readable across tracks."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="rec-crosstrack-fix",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_rec_crosstrack_fix.py"),),
    doc="stock effects with REC CROSS-TRACK FIX: active R1-R8 buffers stay readable across tracks.",
    modules=("REC CROSS-TRACK FIX", *stock.EFFECTS),
    fallback="NONE",
)
