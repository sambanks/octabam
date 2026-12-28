"""CLYPS beside SAWWW: CLYPS keeps a machine's limit by asking it (HOOKS' mc_admit_track), with no rule of its own."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="clyps-sawww",
    image_name="CLYPS-SW",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="CLYPS beside SAWWW with the stock effects but DJ EQ and LO-FI: a load with its sound that would take a Part "
        "past SAWWW's limit is refused whole with SAWWW's own message (MAX 2 MACHINES).",
    modules=("CLYPS", "DIRECT_JUMP_KYOTI", "BATCH_BUGFIXES", "STORE", "SAWWW",
             "FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER",
             "COMPRESSOR", "DELAY", "PLATE REV", "SPRING REV", "DARK REV"),
    fx1=("FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR"),
    fallback="NONE",
)
