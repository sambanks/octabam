"""delay-pingpong -- the stock DELAY with a knob for X, alone."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="delay-pingpong",
    family="effects",
    evidence=(Evidence(Level.EMULATOR, who="arkaneshiro", ref="tools/verify/verify_delay_pingpong.py",
                       note="not heard on a unit"),),
    doc="DELAY with X as a cross-feed knob, alone.",
    modules=("DELAY PINGPONG",),
    fallback="NONE",
)
