"""BLACKPYRAMIDS_303 beside VARISPEED: BLKPYRAMD takes a track off VARI and gives it back on VARI (VARISPEED's
vh_bptake / vh_bpback, assembled into its unit beside this voice). SPRING REV given up (the voice is its code); STORE
because VARISPEED is its client at the PART menu's CLEAR."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="bp-varispeed",
    family="mods", evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM45", date="2026-11-28"),),
    doc="BLACKPYRAMIDS_303 beside VARISPEED: a VARI track through BLKPYRAMD and back keeps its VARI.",
    modules=("BLACKPYRAMIDS_303", "VARISPEED", "STORE",
             "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER",
             "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI",
             "DELAY", "PLATE REV", "DARK REV"),
    fallback="NONE",
)
