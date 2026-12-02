"""stock effects with LFO WAVES: twelve more LFO waveforms. Its gate's remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="lfo-waves",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with LFO WAVES: LFO WAVE gains SIN, SRND and one-sided up and down TRI, SIN, SAW, SQR and RND.",
    modules=("LFO WAVES",
             *stock.EFFECTS),
    fallback="NONE",
)
