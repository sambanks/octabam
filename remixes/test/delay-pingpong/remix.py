"""delay-pingpong -- the stock DELAY with a knob for X, alone."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="delay-pingpong",
    family="effects",
    evidence=(Evidence(Level.EMULATOR, who="arkaneshiro", ref="tools/verify/verify_delay_pingpong.py"),
              Evidence(Level.UNIT, unit="MKII", who="arkaneshiro", image="OCTABAM1", commit="32c13411", date="2026-12-01",
                       note="(author's report): X 0 and 64 as stock OFF and ON, the 1-63 blend, the 65-127 slide, "
                            "dry unchanged, X saved and reloaded, a stock project's X ON opening at 1, eight tracks "
                            "on DELAY with the sequencer running"),),
    doc="DELAY with X as a cross-feed knob, alone.",
    modules=("DELAY PINGPONG",),
    fallback="NONE",
)
