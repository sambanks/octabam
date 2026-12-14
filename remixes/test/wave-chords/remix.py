from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="wave-chords",
    image_name="WAVE-CHORDS",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_wave_slots",
        note="verify_wave_slots: a CHRD lock on a CHORDS FACTORY slot plays the slot's notes; the trig keys in CHORDS play and place them"),),
    doc=("WAVE beside CHORDS FACTORY: CHRD 32..47 (SL1..SL16) play the bank's chord slots on a WAVE track, and "
         "with MACHINE NOTES the CHORDS trig mode plays them from the trig keys."),
    modules=("WAVE CF", "CHORDS FACTORY", "MACHINE NOTES", "STORE", "PAGES", "ATA WRITE GUARD", *stock.EFFECTS),
    fallback="NONE",
)
