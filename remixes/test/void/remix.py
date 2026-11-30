"""VOID beside stock FX; PLATE REV and SPRING REV words host its DSP."""

from remix.schema import Evidence, Level, Remix

_STOCK = (
    "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS",
    "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI", "DELAY", "DARK REV",
)

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.UNIT, unit="MKII",
        who="ilia-murzinov", date="2026-11-20",
        note="SRC=TRCK KEY=T1 drives VOID noise; MKII tip 2026-11-20; verify_void.py"),),
    name="void",
    doc="VOID beside stock FX; PLATE+SPRING harvested for VOID DSP.",
    modules=("VOID", "KEYBUS", *_STOCK),
    fx1=(
        "FILTER",
        "EQUALIZER",
        "DJ EQ",
        "PHASER",
        "FLANGER",
        "CHORUS",
        "SPATIALIZER",
        "COMB FILTER",
        "VOID",
        "COMPRESSOR",
        "LO-FI",
    ),
    fallback="NONE",
)