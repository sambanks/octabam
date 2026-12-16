"""CLYPS beside MORPH: HOOKS builds the [TRACK]-held key table (CLYPS' YES / NO, MORPH's UP / DOWN)."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="hooks-clyps",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_hooks",
        note="verify_hooks: the [TRACK]-held table in this image, decoded"),),
    doc="CLYPS beside MORPH: HOOKS builds the [TRACK]-held key table (CLYPS' YES / NO, MORPH's UP / DOWN).",
    modules=("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE", "MORPH",
             *stock.EFFECTS),
    fallback="NONE",
)
