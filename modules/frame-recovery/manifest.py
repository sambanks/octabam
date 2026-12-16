"""Bench probe for a repeated audio bank after a late ColdFire frame."""
from remix.schema import Category, Claims, DspHook, DspRange, DspSection, Evidence, Gate, Kind, Level, Module

MODULE = Module(
    name="frame-recovery", key="FRAME RECOVERY", kind=Kind.HYBRID,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks", bench_only=True,
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_frame_recovery.py"),),
    doc="Preserve already unpacked track audio if a late frame leaves the same bank in place.",
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x3BE00, 512, "late frame's joined audio"),
        DspRange("x", 0x37F80, 3, "saved bank and scratch for a one-sample join"),
        DspRange("x", 0x37F3E, 2, "H7 counters, published by LOAD METER"),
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
