"""delay-pingpong -- the stock DELAY with a knob for X, alone."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="delay-pingpong",
    family="effects",
    evidence=(Evidence(Level.EMULATOR, who="arkaneshiro", ref="tools/verify/verify_delay_pingpong.py"),
              Evidence(Level.UNIT, unit="MKII", who="arkaneshiro", image="OCTABAML6", date="2026-12-02",
                       note="(author's report): X shows -64..63 and turns across it, the knob's arc running from -64 "
                            "at the left; the blend curve below 0 by ear; [FUNC] + turn stopping on each listed value"),
              Evidence(Level.UNIT_MEASURED, unit="MKII", who="arkaneshiro", image="OCTABAMR5", date="2026-12-03",
                       ref="tools/hw/ot_matrix.py",
                       note="a rig image with USB, CC MAP and LOAD METER: DELAY PINGPONG on all eight tracks at 16 X values "
                            "with no crash, freeze, dropout or click; with X set in the Part, the first repeat's left/right "
                            "balance within 0.07 dB of the curve and slide at X 0, -1, -14, -22, -28, -32, -36, -42, -50, "
                            "-64 and 1 (hard-left input) and 1, 2, 16, 32, 48 and 63 (centred), the second repeat crossing "
                            "back at 1 and 63; the frame interrupt's ColdFire share, eight tracks on DELAY, over X 0: "
                            "+0.0 points at 1, +2.0 at -1..-64, +1.0 at 2..63"),),
    doc="DELAY with X as a cross-feed knob, alone.",
    modules=("DELAY PINGPONG",),
    fallback="NONE",
)
