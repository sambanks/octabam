"""Stereo returns with engines outside the track dispatcher."""
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="aux-frame", family="rig", evidence=(Evidence(Level.EMULATOR),),
    doc="One delay and one reverb per frame with independent controls and stereo mixer returns.",
    modules=("REVERB SERVER", "DELAY SERVER", "SEND", "FILTER", "AUX RETURNS", "AUX FRAME"),
    fallback="SEND", hidden=("REVERB SERVER", "DELAY SERVER"),
)
