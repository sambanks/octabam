"""BLACKPYRAMIDS_303 beside VARISPEED. SPRING REV given up (the voice is its code); STORE because VARISPEED is its
client at the PART menu's CLEAR."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="bp-varispeed",
    family="mods", evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM45", date="2026-11-28"),),
    doc="BLACKPYRAMIDS_303 beside VARISPEED.",
    modules=("BLACKPYRAMIDS_303", "VARISPEED", "STORE", *stock.effects("SPRING REV")),
    fallback="NONE",
)
