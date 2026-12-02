"""stock effects with LFO PHASE SMOOTH, its locks and the platform modules they need. The locks' gate's remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="lfo-phase-smooth-locks",
    image_name="LFO-PHS-LOCK",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with LFO PHASE SMOOTH and LFO PHASE SMOOTH LOCKS: step locks and scene locks on PHS and SMT of the audio tracks.",
    modules=("LFO PHASE SMOOTH", "LFO PHASE SMOOTH LOCKS", "LFO WAVES", "STORE", "PAGES", "EVENTS",
             *stock.EFFECTS),
    fallback="NONE",
)
