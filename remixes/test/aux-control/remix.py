"""The frame bus with Part storage and the TEMPO editor."""
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="aux-control", family="rig", evidence=(Evidence(Level.EMULATOR),),
    doc="Edit independent delay and reverb returns per Part in TEMPO.",
    modules=("STORE", "REVERB SERVER", "DELAY SERVER", "SEND", "FILTER",
             "AUX RETURNS", "AUX FRAME", "AUX CONTROL", "TEMPO SYNC", "TEMPO BUS"),
    fallback="SEND", hidden=("REVERB SERVER", "DELAY SERVER"),
    host_slots=(("DELAY SERVER", 2), ("REVERB SERVER", 2)),
)
