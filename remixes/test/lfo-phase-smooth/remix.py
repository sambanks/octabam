"""stock effects with LFO PHASE SMOOTH, LFO WAVES and the three platform modules it needs. Its gates' remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="lfo-phase-smooth",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with LFO PHASE SMOOTH, LFO WAVES, STORE, PAGES and EVENTS: a phase offset and a smoothing per LFO, on a page after the LFO page.",
    modules=("LFO PHASE SMOOTH", "LFO WAVES", "STORE", "PAGES", "EVENTS",
             *stock.EFFECTS),
    fallback="NONE",
)
