"""WAVE (ColdFire) with CHORDS FACTORY: a WAVE track plays the bank's chords. SCALE QUANTIZER gives the keys
the octave -4..+4 that reaches octave 3, where a chord plays as built (verify_chords_wave)."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="wavecf-chords",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_chords_wave",
        note="CHORDS on a WAVE track under the port: SL steps, keys, octave, chooser, live recording, the page"),),
    doc="the WAVE machine with CHORDS FACTORY: a WAVE track plays the bank's chords (CHRD SL1..SL16, the CHORDS "
        "trig mode, the CHORDS page on SRC).",
    modules=("WAVE CF", "CHORDS FACTORY", "STORE", "PAGES", "SCALE QUANTIZER", *stock.EFFECTS),
    fallback="NONE",
)
