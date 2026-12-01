"""VOID + RESONATOR: dense FX stack (CX-VRES-style words)."""

from remix.schema import Evidence, Level, Remix
from remix import stock

_HARVEST = (
    "PLATE REV", "SPRING REV", "PHASER", "SPATIALIZER", "CHORUS", "FLANGER", "DJ EQ",
)

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-30",
        note="REMIX=void-reson layout gate; cx-vres K8 hardware pending"),),
    name="void-reson",
    doc="VOID + RESONATOR; PHASER and friends harvested for placement.",
    modules=("VOID", "RESONATOR", *stock.effects(*_HARVEST)),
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
