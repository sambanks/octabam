"""stock effects with MIDI HARMONY: a MIDI track's NOTE as a degree of its scale. Its gate's remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="midi-harmony",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with MIDI HARMONY: HARM on NOTE SETUP reads NOTE as a degree of the track's scale "
        "and builds NOT2-4 from its steps.",
    modules=("STORE", "SCALES", "MIDI HARMONY",
             *stock.EFFECTS),
    fallback="NONE",
)
