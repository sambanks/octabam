"""Bench probe for a repeated audio bank after a late ColdFire frame."""
from remix.schema import Category, Claims, DspHook, DspRange, DspSection, Evidence, Gate, Kind, Level, Module

MODULE = Module(
    name="frame-recovery", key="FRAME RECOVERY", kind=Kind.HYBRID,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks", bench_only=True,
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_frame_recovery.py"),),
    doc="Skip the audio join of a bank the ColdFire did not refill after a missed frame, so it plays a repeated frame instead of a full-scale one.",
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x37F3A, 4, "each bank's sum after the CUE mix"),
        DspRange("x", 0x37F80, 3, "scratch for a one-sample join"),
    )),
    gates=(Gate("tools/verify/verify_frame_recovery.py", remix_arg=False),),
    dsp=DspSection(
        asm="modules/frame-recovery/recovery.asm", priority=26, payloads=frozenset({"A"}),
        hooks=(
            DspHook(0xEB, (0x70F400, 0x000100), "fr_check", "core 0 before the in-place audio join"),
            DspHook(0x35D, (0x60F000, 0x000207), "fr_keep", "core 0 after the CUE mix"),
        ),
    ),
)
