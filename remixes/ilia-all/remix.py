"""ilia-all -- CX OSC plus every Ilia insert that fits one image.

SHATTER + RESONATOR + VOID + KEYBUS + SCOPE + SCREEN + COPY. Stock
SIDECHAIN COMPRESSOR conflicts with KEYBUS / LOAD METER hooks in this stack, so
stock COMPRESSOR stays. No STUTTR (build conflict with SHATTER). PLATE / SPRING /
PHASER / SPATIALIZER / LO-FI harvested. Stock FILTER, COMB, DARK, DELAY.
"""

from remix.schema import Pin, Proof, Remix
from remix.personal import personal_modules

_DROP = frozenset({"PHASER", "SPATIALIZER", "LO-FI", "EQUALIZER", "DJ EQ"})
_CORE = personal_modules(
    "CX OSC",
    before_fx=("SHATTER", "RESONATOR", "KEYBUS", "VOID"),
    core_extra=("SCREEN",),
)

REMIX = Remix(
    name="ilia-all",
    family="mods",
    proof=Proof.RENDER,
    proof_note="CX OSC + SHATTER + RESONATOR + VOID + KEYBUS + SCOPE + SCREEN + COPY; stock COMP; "
    "FILTER / COMB / DARK / DELAY kept.",
    doc="CORE + STEM REC + CX OSC + SHATTER + RESONATOR + KEYBUS + VOID + SCOPE + SCREEN "
    "+ DARK REV + DELAY + COPY PROJECT + stock COMP.",
    modules=tuple(m for m in _CORE if m not in _DROP),
    fx1=(
        "FILTER",
        "FLANGER",
        "CHORUS",
        "VOID",
        "RESONATOR",
        "COMB FILTER",
        "COMPRESSOR",
    ),
    fallback="NONE",
    settings={
        ("octabam.usb", "TRACKS"): "OFF",
        ("octabam.usb", "MAIN"): 1,
        ("octabam.usb", "CUE"): 0,
        ("octabam.usb", "MASTER"): 0,
        ("octabam.usb", "IN"): "OFF",
        ("kyoti.mute-modes", "PLACE"): Pin("DRAM"),
    },
)