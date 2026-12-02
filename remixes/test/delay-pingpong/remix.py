"""delay-pingpong -- the stock DELAY with a knob for X, alone."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="delay-pingpong",
    family="effects",
    evidence=(Evidence(Level.EMULATOR, who="arkaneshiro", ref="tools/verify/verify_delay_pingpong.py"),
              Evidence(Level.UNIT, unit="MKII", who="arkaneshiro", image="OCTABAM1", commit="32c13411", date="2026-12-01",
                       note="(author's report): X 0 and 64 as stock OFF and ON, the 1-63 blend, the 65-127 slide, "
                            "dry unchanged, X saved and reloaded, a stock project's X ON opening at 1, eight tracks "
                            "on DELAY with the sequencer running"),
              Evidence(Level.UNIT_MEASURED, unit="MKII", who="arkaneshiro", image="OCTABAMR2", commit="8ac06af4",
                       date="2026-12-02", ref="tools/hw/ot_matrix.py",
                       note="a rig image with USB, CC MAP and LOAD METER: DELAY PINGPONG on all eight tracks with no crash, "
                            "freeze, dropout or click; with X set in the Part, the first repeat's left/right balance within "
                            "0.13 dB of the blend and slide formulas at X 0, 1, 16, 32, 48, 63 and 64 (hard-left input) and "
                            "64, 65, 80, 96, 112 and 127 (centred), the second repeat crossing back at 64 and 127; the frame "
                            "interrupt's ColdFire share, eight tracks on DELAY, over X 0: +0.1 points at 64, +2.3 at 1-63, "
                            "+1.0 at 65-127"),),
    doc="DELAY with X as a cross-feed knob, alone.",
    modules=("DELAY PINGPONG",),
    fallback="NONE",
)
