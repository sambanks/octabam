"""stock effects with MIDI HARMONY: a MIDI track's notes follow its scale. Its gate's remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="midi-harmony",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with MIDI HARMONY: HARM ON on NOTE SETUP makes every note a MIDI track plays "
        "follow its scale.",
    modules=("STORE", "SCALES", "MIDI HARMONY",
             *stock.EFFECTS),
    fallback="NONE",
)
