"""Stereo returns at the core A mixer."""
from remix.schema import Category, Claims, DspHook, DspRange, DspSection, Evidence, Gate, Kind, Level, Module

MODULE = Module(
    name="aux-returns", key="AUX RETURNS", kind=Kind.HYBRID,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR),),
    doc="Mix delay and reverb into MAIN or the master input independently of track levels.",
    requires=("REVERB SERVER", "DELAY SERVER", "SEND"),
    gates=(Gate("tools/verify/verify_aux_returns.py", remix_arg=False),),
    claims=Claims(dsp_ranges=(
        DspRange("y", 0x36200, 0x202, "two eight-block stereo rings and their write offsets"),
    )),
    dsp=DspSection(
        asm="modules/aux-returns/mixer.asm", priority=30, payloads=frozenset({"A"}),
        hooks=(
            DspHook(0x28F, (0x05F420, 0xFFFFFF), "aux_main", "MAIN before recorder packing"),
            DspHook(0x2D3, (0x05F420, 0xFFFFFF), "aux_master", "master input before T8"),
        ),
    ),
)
