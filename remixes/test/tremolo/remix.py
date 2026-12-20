"""TREMOLO on FX1 and FX2 beside the stock effects: PLATE REV gives up its words."""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.EMULATOR),),
    name="tremolo",
    doc="TREMOLO on FX1 and FX2 beside the stock effects (all but PLATE REV).",
    modules=("TREMOLO", "EVENTS",
             *stock.effects("PLATE REV")),
    fx1=("TREMOLO",
         *stock.FX1),
    fallback="NONE",
)
