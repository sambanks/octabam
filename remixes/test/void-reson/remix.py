"""VOID + RESONATOR + KEYBUS: dense FX stack (CX-VRES-style words).

PHASER is harvested so RESONATOR and VOID both place; same pattern as cx-vres
without the personal ColdFire modules. octabam-verbs keeps RESONATOR at
priority 31 (TRANSIENT owns 17); this carrier proves the VOID + RESONATOR layout.
"""
from remix.schema import Evidence, Level, Remix
from remix import stock

_HARVEST = ("COMB FILTER", "PLATE REV", "SPRING REV", "PHASER",
            "SPATIALIZER", "CHORUS", "FLANGER", "DJ EQ")
_STOCK_FX = stock.effects(*_HARVEST)
_OFF_FX1 = frozenset(_HARVEST)
_FX1 = ["RESONATOR"]
for _fx in stock.FX1:
    if _fx == "COMB FILTER":
        _FX1.append("VOID")
    elif _fx not in _OFF_FX1:
        _FX1.append(_fx)

REMIX = Remix(
    family="effects",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-30",
        note="REMIX=void-reson layout gate; cx-vres K8 hardware pending"),),
    name="void-reson",
    doc="VOID + RESONATOR + KEYBUS; PHASER harvested for placement.",
    modules=("VOID", "RESONATOR", "KEYBUS", *_STOCK_FX),
    fx1=tuple(_FX1),
    fallback="NONE",
)