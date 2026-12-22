"""SLIDE REST skips interpolation of an empty track record."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

MODULE = Module(
    name="slide-rest", key="SLIDE REST", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    doc="Skip redundant parameter calculations on tracks with empty slide records.",
    evidence=(Evidence(Level.UNIT_MEASURED, unit="MKII", who="sambanks", ref="verify_slide_rest",
                       note="Eight FLEX tracks without slides: 6.0 us less mean interrupt time per frame on top of SAMPLE ADVANCE. Empty, active and mixed records compared with stock."),),
    gates=(Gate("tools/verify/verify_slide_rest.py", remix_arg=False, venv=True, stage="image"),),
    linked=(Linked("sliderest", "modules/slide-rest/slide.s", cpu="5475", dram=True),),
    detours=(Detour(0x4000cbfc, bytes.fromhex("224c79db7206"), "sliderest", "sl_entry",
                    "empty parameter records", kind="jmp"),),
)
