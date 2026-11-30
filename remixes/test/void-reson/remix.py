"""VOID + RESONATOR + KEYBUS: dense FX stack (CX-VRES-style words)."""

from remix.schema import Evidence, Level, Remix

_STOCK = (
    "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS",
    "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI", "DELAY",
    "SPRING REV", "DARK REV",
)

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-30",
        note="REMIX=void-reson layout gate; cx-vres K8 hardware pending"),),
    name="void-reson",
    doc="VOID + RESONATOR + KEYBUS; PHASER and friends harvested for placement.",
    modules=("VOID", "RESONATOR", "KEYBUS", *_STOCK),
    fx1=(
        "FILTER",
        "EQUALIZER",
        "VOID",
        "RESONATOR",
        "COMB FILTER",
        "COMPRESSOR",
    ),
    fallback="NONE",
)