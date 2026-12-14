from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="wave-chords",
    image_name="WAVE-CHORDS",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_wave_slots",
        note="verify_wave_slots: a CHRD lock on a CHORDS FACTORY slot plays the slot's notes"),),
    doc="WAVE beside CHORDS FACTORY: CHRD 32..47 (SL1..SL16) play the bank's chord slots on a WAVE track.",
    modules=("WAVE CF", "CHORDS FACTORY", "STORE", "PAGES", *stock.EFFECTS),
    fallback="NONE",
)
