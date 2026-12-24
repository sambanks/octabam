"""One engine after each core's four track calls."""
from remix.schema import Category, Claims, DspHook, DspRange, DspSection, Evidence, Gate, Kind, Level, Module

MODULE = Module(
    name="aux-frame", key="AUX FRAME", kind=Kind.HYBRID,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR),),
    doc="Run each bus engine once per frame with independent state and parameters.",
    requires=("AUX RETURNS",),
    gates=(Gate("tools/verify/verify_aux_frame.py", remix_arg=False),),
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x36500, 0x200, "reverb and delay state, controls and silent stereo input"),
    )),
    dsp=DspSection(
        asm="modules/aux-frame/frame.asm", priority=27,
        hooks=(DspHook({"A": 0x54B, "B": 0x340}, (0x66F400, 0x000421), "aux_frame",
                       "after the fourth track, after the record swap"),
               DspHook({"B": 0x76}, (0x667000, 0x000207), "aux_label",
                       "core B's frame head, between the two handshakes: this frame's block label")),
    ),
)
