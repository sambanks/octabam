"""VOID beside stock FX; PLATE REV and SPRING REV words host its DSP."""

from remix.schema import Evidence, Level, Remix
from remix import stock

_HARVEST = ("PLATE REV", "SPRING REV")

REMIX = Remix(
    family="effects",
    evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-20",
                 note="Earlier VOID version: SRC=TRCK with KEYBUS track selection; MKII tip 2026-11-20"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 87.RMX",
                 date="2026-11-30", commit="df97c340",
                 note="Ilia: VOID 87 on unit, all good."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 90.RMX",
                 date="2026-12-01", commit="65e23638",
                 note="VOID 0x0f beside COMB; Ilia: all good."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM85.bin",
                 date="2026-12-01",
                 note="PR 1324 tip 311edb97 plus AB/CD input, EXT, and no KEYBUS; Ilia: all works."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM87.bin",
                 date="2026-12-01",
                 note="Ilia confirmed BUILD 87 with SRC=LFO/TRCK/AB/CD, EXT, and MODE label on MKII; all works"),
    ),
    name="void",
    doc="VOID beside stock FX; PLATE+SPRING harvested for VOID DSP.",
    modules=("VOID", *stock.effects(*_HARVEST)),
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
