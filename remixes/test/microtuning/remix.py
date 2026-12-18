"""MICROTUNING with BRAIN and STORE on the stock effects: microtonal and psychoacoustic tunings chosen in PROJ > BRAIN > SETTINGS."""

from remix import stock
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="microtuning",
    image_name="MICROTUNE",
    family="mods",
    evidence=(Evidence(
        Level.EMULATOR,
        ref="verify_microtuning",
        note="builds; tools/verify/verify_microtuning.py",
    ),),
    doc="MICROTUNING (Just Intonation, 7-limit harmonic, Pythagorean, Maqam Rast/Bayati, Bohlen-Pierce, Carlos Alpha in BRAIN > SETTINGS) with BRAIN, STORE and the stock effects.",
    modules=("MICROTUNING", "BRAIN", "STORE", *stock.EFFECTS),
    fallback="NONE",
)
