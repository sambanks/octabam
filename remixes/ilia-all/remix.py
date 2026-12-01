"""ilia-all -- CX OSC plus every Ilia insert that fits one image.

SHATTER + RESONATOR + VOID + SCOPE + SCREEN + COPY. SIDECHAIN_COMPRESSOR
replaces stock COMPRESSOR. KEYBUS and LOAD METER are out: they share
SIDECHAIN's dispatcher taps, and SC LOAD METER BRIDGE is demand-loader only.
VOID does not need KEYBUS. No STUTTR (build conflict with SHATTER).
PLATE / SPRING / PHASER / SPATIALIZER / LO-FI / EQUALIZER / DJ EQ harvested
so VOID fits. Stock FILTER, COMB, DARK, DELAY.
"""

from remix.schema import Pin, Proof, Remix
from remix.personal import personal_modules

# EQ / DJ EQ stay harvested: keeping them splits the donor runs and VOID
# (needs one opening > ~537 words beyond LO-FI alone) does not fit.
_DROP = frozenset({
    "PHASER", "SPATIALIZER", "LO-FI", "EQUALIZER", "DJ EQ", "LOAD METER",
})
_CORE = personal_modules(
    "CX OSC",
    before_fx=("SHATTER", "RESONATOR", "VOID"),
    core_extra=("SCREEN",),
)
_MODULES = tuple(
    ("SIDECHAIN_COMPRESSOR" if m == "COMPRESSOR" else m)
    for m in _CORE
    if m not in _DROP
) + ("COMB FILTER",)

REMIX = Remix(
    name="ilia-all",
    family="mods",
    proof=Proof.RENDER,
    proof_note="CX OSC + SHATTER + RESONATOR + VOID + SCOPE + SCREEN + COPY; "
    "SIDECHAIN (no KEYBUS / LOAD METER); FILTER / COMB / DARK / DELAY kept.",
    doc="CORE + STEM REC + CX OSC + SHATTER + RESONATOR + VOID + SCOPE + SCREEN "
    "+ DARK REV + DELAY + COPY PROJECT + SIDECHAIN.",
    modules=_MODULES,
    fx1=(
        "FILTER",
        "FLANGER",
        "CHORUS",
        "VOID",
        "RESONATOR",
        "COMB FILTER",
        "SIDECHAIN_COMPRESSOR",
    ),
    fallback="NONE",
    settings={
        ("octabam.usb", "TRACKS"): "OFF",
        ("octabam.usb", "MAIN"): 1,
        ("octabam.usb", "CUE"): 0,
        ("octabam.usb", "MASTER"): 0,
        ("octabam.usb", "IN"): "OFF",
        ("kyoti.mute-modes", "PLACE"): Pin("DRAM"),
        ("octabam.sidechain-compressor", "PLACE"): Pin("DRAM"),
        ("octabam.sidechain-compressor", "FORM"): Pin("PER_CORE"),
    },
)
