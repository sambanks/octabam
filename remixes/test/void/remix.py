"""VOID beside stock FX; PLATE REV and SPRING REV words host its DSP."""

from remix.schema import Evidence, Level, Remix
from remix import stock

_HARVEST = ("PLATE REV", "SPRING REV")

REMIX = Remix(
    family="effects",
    evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-20",
                 note="SRC=TRCK KEY=T1 drives VOID noise; MKII tip 2026-11-20; verify_void.py"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 87.RMX",
                 date="2026-11-30", commit="df97c340",
                 note="Ilia: VOID 87 on unit, all good."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 90.RMX",
                 date="2026-12-01", commit="65e23638",
                 note="VOID 0x0f beside COMB; Ilia: all good."),
    ),
    name="void",
    doc="VOID beside stock FX; PLATE+SPRING harvested for VOID DSP.",
    modules=("VOID", "KEYBUS", *stock.effects(*_HARVEST)),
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