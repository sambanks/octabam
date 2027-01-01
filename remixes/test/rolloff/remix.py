"""ROLLOFF on FX1 and FX2 beside the stock effects: PLATE REV gives up its words."""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.EMULATOR),),
    name="rolloff",
    doc="ROLLOFF on FX1 and FX2 beside the stock effects (all but PLATE REV).",
    modules=("ROLLOFF",
             *stock.effects("PLATE REV")),
    fx1=("ROLLOFF",
         *stock.FX1),
    fallback="NONE",
)
