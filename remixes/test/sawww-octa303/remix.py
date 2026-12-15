"""SAWWW and OCTA303 in one image: two machines on the list, one limit of two machines a Part."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="sawww-octa303",
    family="mods", evidence=(Evidence(Level.BUILD,
        note="built; the rows and the chains under Unicorn (verify_hooks.py); not flashed"),),
    doc="SAWWW and OCTA303 (the ColdFire voice) in one image: HOOKS gives the track's machine list seven rows, "
        "OCTA-303 on row 5 and SAWWW on row 6; a Part holds two machines of either kind.",
    modules=("OCTA303", "SAWWW", "FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER",
             "COMPRESSOR", "DELAY", "PLATE REV", "SPRING REV", "DARK REV"),
    fx1=("FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR"),
    fallback="NONE",
)
