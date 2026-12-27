"""stock effects with LFO PHASE SMOOTH: PHS and SMT per LFO. Its gate's remix."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="lfo-phase-smooth",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with LFO PHASE SMOOTH: PHS and SMT for each LFO, LFO pressed again on the LFO page.",
    modules=("LFO PHASE SMOOTH", "PAGES", "STORE",
             *stock.EFFECTS),
    fallback="NONE",
)
