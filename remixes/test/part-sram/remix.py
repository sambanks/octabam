"""stock effects with PART SRAM: the frame interrupt's per-track recorder calls read the current Part from SRAM."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="part-sram",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with PART SRAM: the frame interrupt's per-track recorder calls read the current Part from SRAM.",
    modules=("PART SRAM",
             *stock.EFFECTS),
    fallback="NONE",
)
