"""Exercise the repeat-bank probe beside FRAME GUARD."""
from remix import stock
from remix.schema import Remix

REMIX = Remix(
    name="frame-recovery", family="mods",
    doc="FRAME GUARD with the repeated audio bank probe.",
    modules=(*stock.effects("PLATE REV", "SPRING REV", "DARK REV"), "FRAME GUARD", "FRAME RECOVERY"),
    fallback="NONE",
)
