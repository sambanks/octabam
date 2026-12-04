"""DELAY PINGPONG -- the stock DELAY's X switch becomes a signed knob, -64..+63.

0 and 1 are stock OFF and ON, stored as stock stores them, so a project moves between this and a stock
OS with its X intact. 2..63 keep the full cross and slide the signal written into the delay to a mono sum
on the right only; the crossed read-back then starts the repeats on the left, so a mono source
ping-pongs. -1..-64 blend each side's repeats into the other: -1 barely, -32 mono, -64 nearly swapped,
on a curve that gives most of the knob to the two ends (x_curve.py).
The stock DELAY routine, rings and DSP passthrough are kept. One detour at stock's X test takes stock's
swapped tap loop for stored 1..63, one blends the read-back for stored 64..127 (-64..-1), and one replaces
the mix/feedback loop for stored 2..63 with the slide folded into the SEND gain ramps. X's slot draws and
turns the stored byte as the signed value.
"""

from remix.stock import DELAY_KEEP_END, DELAY_TABLE_END
from remix.schema import (Gate, Category, BusRole, Detour, DspSection, Evidence,
                          Harness, Keep, Kind, Level, Linked, MenuEntry, Module, Param, YBase)

_TIME_A = 0x4003c718                # stock DELAY TIME's formatter: draws the value + 1 (1-128)
_SWITCH = dict(formatter_word=0x4003c14c, widget_word=0x400477d4, word_12a=0)   # stock DELAY's OFF/ON switch
H = bytes.fromhex

MODULE = Module(
    name="delay-pingpong",
    key="DELAY PINGPONG",
    kind=Kind.HYBRID,
    category=Category.TRACK, author="arkaneshiro", author_url="https://github.com/arkaneshiro",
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
    doc="Stock DELAY with X as a signed knob: 0 and 1 stock OFF and ON, 2..63 the input slides right, -1..-64 a cross blend.",
    menu=MenuEntry(
        fx2_id=0x08,
        replaces="DELAY",
        donor_desc=0x400d4a96,
        abbr=b"DEL",
        fullname=b"DELAY",
        build_tag=False,
    ),
    params=(
        # Every slot but X keeps stock DELAY's own descriptor words. TIME's formatter draws 1-128 and the
        # four switches keep stock's switch formatter and widget; both are declared so verify_menu checks
        # them as written (a 128-value knob with a formatter, a 2-value select with stock's widget).
        # X stores 0..127 and shows it signed (hook.s: dpp_xfmt, dpp_xwidget, dpp_xknob).
        Param(b"TIME", 47, active=True, formatter_word=_TIME_A, widget_word=0, doc="delay length in 256th notes; 64 = one beat"),
        Param(b"FB", 0, active=True, doc="feedback"),
        Param(b"VOL", 127, active=True, doc="delay output volume"),
        Param(b"BASE", 0, active=True, doc="high-pass on the feedback loop"),
        Param(b"WDTH", 127, active=True, doc="low-pass on the feedback loop, relative to BASE"),
        Param(b"SEND", 0, active=True, doc="input send into the delay"),
        Param(b"X", 0, 128, active=True, formatter_word=("dpp", "dpp_xfmt"), widget_word=("dpp", "dpp_xwidget"),
              word_12a=("dpp", "dpp_xknob"),
              doc="0 stock OFF, 1 ON; 2..63 ON, input slides right; -1..-64 cross blend, -32 mono"),
        Param(b"TAPE", 1, active=True, **_SWITCH, doc="pitch glide on TIME change"),
        Param(b"DIR", 127, active=True, doc="dry level"),
        Param(b"SYNC", 1, active=True, **_SWITCH, doc="tempo sync"),
        Param(b"LOCK", 0, active=True, **_SWITCH, doc="repeater"),
        Param(b"PASS", 0, active=True, **_SWITCH, doc="dry through in LOCK"),
    ),
    dsp=DspSection(
        asm="modules/delay-pingpong/passthrough.asm",
        priority=29,
        bus_role=BusRole.NONE,
        ybase=YBase.NEVER,
        r7_latch_slot=None,
        gate_label=None,
    ),
    linked=(Linked("dpp", "modules/delay-pingpong/hook.s", cpu="5475", dram=True),),
    detours=(Detour(0x4000365c, H("4a154be800a06746"), "dpp", "dpp_xtest",
                    "DELAY PINGPONG X test: stored 1..63 takes stock's swapped tap loop", pad_to=8),
             Detour(0x40003704, H("226f0060282f0034"), "dpp", "dpp_hook",
                    "DELAY PINGPONG cross-feed after the tap loop", pad_to=8),
             Detour(0x4000372e, H("2079800000e8"), "dpp", "dpp_hook2",
                    "DELAY PINGPONG input slide in the mix/feedback loop", pad_to=6),),
    keeps=(Keep(DELAY_TABLE_END, bytes(DELAY_KEEP_END - DELAY_TABLE_END),
                "stock DELAY's table read past its curve (remix.stock), kept as stock"),),
    harness=Harness(layout_char=None, is_server=False),
    gates=(Gate('tools/verify/verify_delay_pingpong.py', venv=True, stage='image'),),
)
