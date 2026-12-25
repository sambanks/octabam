"""MIDI Routing with MIDI Scenes and the bridge that routes scene CCs, on the stock effects."""
from remix.schema import Remix
from remix import stock

REMIX = Remix(
    name="midi-routing-scenes", family="mods",
    doc="Stock effects plus MIDI Routing, MIDI Scenes and their bridge: scene CCs follow each track's DEST.",
    modules=("STORE", "USB", "MIDI SCENES", "MIDI ROUTING", "MIDI ROUTING SCENES",
             *stock.EFFECTS),
    fallback="NONE",
)
