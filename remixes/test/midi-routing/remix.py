"""MIDI Routing on stock effects, isolated from personal remixes."""
from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="midi-routing", family="mods", evidence=(Evidence(Level.EMULATOR,
        note="routing previously tested on MKII; STORE Part migration requires new hardware qualification"),),
    doc="Stock effects plus the Part-scoped per-track MIDI routing.",
    modules=("STORE", "MIDI ROUTING", *stock.EFFECTS),
    fallback="NONE",
)
