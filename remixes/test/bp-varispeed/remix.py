"""BLACKPYRAMIDS_303 beside VARISPEED: BLKPYRAMD takes a track off VARI and gives it back on VARI (VARISPEED's
vh_bptake / vh_bpback, assembled into its unit beside this voice). SPRING REV and PLATE REV given up (their words hold the voice); STORE
because VARISPEED is its client at the PART menu's CLEAR."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="bp-varispeed",
    family="mods", evidence=(Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM45", date="2026-11-28",
                                         note="the earlier form, the voice written over SPRING REV (PLATE REV kept)"),),
    doc="BLACKPYRAMIDS_303 beside VARISPEED: a VARI track through BLKPYRAMD and back keeps its VARI.",
    modules=("BLACKPYRAMIDS_303", "MACHINES", "VARISPEED", "STORE", *stock.effects("SPRING REV", "PLATE REV")),
    fallback="NONE",
)
