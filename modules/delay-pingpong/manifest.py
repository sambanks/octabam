"""DELAY PINGPONG -- the stock DELAY's X switch becomes a 0..127 knob.

0 is stock OFF, 64 is stock ON (full cross-fed feedback); between them the
two channels' repeats blend into each other (32 is mono), so a stereo
source's repeats narrow and widen. Above 64 the feedback stays fully crossed
and the signal written into the delay slides to a mono sum on the right only;
the crossed read-back then starts the repeats on the left. A mono source
ping-pongs audibly only above 64.
A stock project saved with X ON stores 1, which plays as a 1/64 blend.
The stock DELAY routine, rings and DSP passthrough are kept. One detour at
stock's X test takes stock's swapped tap loop for X 64 and above, one blends
the read-back for X 1..63, and one replaces the mix/feedback loop for X above
64 with the slide folded into the SEND gain ramps.
"""

from remix.stock import DELAY_KEEP_END, DELAY_TABLE_END
from remix.schema import (Gate, Category, BusRole, Detour, DspSection, Evidence, Formatter,
                          Harness, Keep, Kind, Level, Linked, MenuEntry, Module, Param, YBase)

_PLAIN = Formatter.PLAIN
_TIME_A = 0x4003c718                # stock DELAY TIME's formatter: draws the value + 1 (1-128)
_SWITCH = dict(formatter_word=0x4003c14c, widget_word=0x400477d4, word_12a=0)   # stock DELAY's OFF/ON switch
H = bytes.fromhex

MODULE = Module(
    name="delay-pingpong",
    key="DELAY PINGPONG",
    kind=Kind.HYBRID,
    category=Category.TRACK, author="arkaneshiro", author_url="https://github.com/arkaneshiro",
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
    doc="Stock DELAY with X as a knob: 0 = no ping-pong, 64 = stock ping-pong, between = cross-feed, above = input slides to the right.",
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
        # X becomes a 0..127 knob, so it is PLAIN.
        Param(b"TIME", 47, active=True, formatter_word=_TIME_A, widget_word=0, doc="delay length in 256th notes; 64 = one beat"),
        Param(b"FB", 0, active=True, doc="feedback"),
        Param(b"VOL", 127, active=True, doc="delay output volume"),
        Param(b"BASE", 0, active=True, doc="high-pass on the feedback loop"),
        Param(b"WDTH", 127, active=True, doc="low-pass on the feedback loop, relative to BASE"),
        Param(b"SEND", 0, active=True, doc="input send into the delay"),
        Param(b"X", 0, 128, active=True, formatter=_PLAIN,
              doc="0 straight; 1..63 cross blend, 32 mono; 64 stock ping-pong; 65..127 input slides right"),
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
                    "DELAY PINGPONG X test: X >= 64 takes stock's swapped tap loop", pad_to=8),
             Detour(0x40003704, H("226f0060282f0034"), "dpp", "dpp_hook",
                    "DELAY PINGPONG cross-feed after the tap loop", pad_to=8),
             Detour(0x4000372e, H("2079800000e8"), "dpp", "dpp_hook2",
                    "DELAY PINGPONG input slide in the mix/feedback loop", pad_to=6),),
    keeps=(Keep(DELAY_TABLE_END, bytes(DELAY_KEEP_END - DELAY_TABLE_END),
                "stock DELAY's table read past its curve (remix.stock), kept as stock"),),
    harness=Harness(layout_char=None, is_server=False),
    gates=(Gate('tools/verify/verify_delay_pingpong.py', venv=True, stage='image'),),
)
