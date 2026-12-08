"""NEIGHBOR RETURN on the stock effects: a NEIGHBOR chain plays out of its source track."""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="neighbor-return", family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_neighbor_return",
        note="tools/verify/verify_neighbor_return.py"),),
    doc="NEIGHBOR RETURN (a NEIGHBOR chain plays out of its source track) with the stock effects.",
    modules=("NEIGHBOR RETURN", *stock.EFFECTS),
    fallback="NONE",
)
