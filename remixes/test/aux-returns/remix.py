"""Independent mixer returns with the existing host controls."""
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="aux-returns", family="rig", evidence=(Evidence(Level.EMULATOR),),
    doc="Stereo delay and reverb returns at the mixer, with T1 and T5 as send sources.",
    modules=("REVERB SERVER", "DELAY SERVER", "SEND", "AUX RETURNS",
             "TEMPO SYNC", "MODE DEFAULTS", "RIG HOSTS"),
    fallback="SEND", hidden=("REVERB SERVER", "DELAY SERVER"),
    locked=("REVERB SERVER", "DELAY SERVER"),
)
