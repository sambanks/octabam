"""stock effects with USB RESET FIX: a bus reset clears every mass-storage transfer slot."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="usb-reset-fix",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with USB RESET FIX: a bus reset clears every mass-storage transfer slot.",
    modules=("USB RESET FIX",
             *stock.EFFECTS),
    fallback="NONE",
)
