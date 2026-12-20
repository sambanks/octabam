"""TREMOLO -- an amplitude tremolo that becomes an auto-pan as WID goes to 127.

A per-track insert with no buffer, so it sits on FX1 or FX2, beside the bus
servers too. SINE, TRI, SQR or RND; SKEW sets the fall's share of the cycle
(SQR's duty); SLEW rounds; WID moves R's phase up to half a cycle (on RND, R
moves to L's complement: a random pan). The gain law is equal-power
(g = cos(pi/2 u), u = DEP (1 - c)), never above unity, and every
discontinuity takes at least 2 ms. SYNC: FREE (SPD in Hz), TRIG (Hz, the
phase reset to the peak on the track's trigs) or CLK (SPD in tempo
divisions, the phase locked to the published clock position). Without the
ColdFire publisher, CLK runs at the tempo with a free phase and TRIG never
fires. tremolo_ref.py is the integer reference and the source of the P table
(127 words); tremolo.dsp the Faust listening model.
"""

import importlib.util
import pathlib

from remix.schema import (BusRole, Category, DspSection, Formatter, Gate, Harness,
                          Kind, MenuEntry, Module, Param, YBase)

_spec = importlib.util.spec_from_file_location("tremolo_ref",
                                               pathlib.Path(__file__).with_name("tremolo_ref.py"))
_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref)

_P = Formatter.PLAIN
_STEP = Formatter.STEPPED
_BLANK = Param(b"", 0)

MODULE = Module(
    name="tremolo",
    key="TREMOLO",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author="Bryan T", author_url="https://github.com/bryantysinger",
    # not yet run on a unit: in a test remix verify_dsp_forms reports its
    # forms with no stock site instead of refusing them (replace with
    # Evidence(Level.UNIT, ...) once it has played on one)
    bench_only=True,
    doc="Tremolo to auto-pan (WID): SINE, TRI, SQR or RND, SKEW, equal-power; FREE, TRIG or CLK sync.",
    menu=MenuEntry(
        fx2_id=0x17,                  # a free-pool id; the registry settles a clash
        donor_desc=0x400d58b8,        # DARK REV: 12 active slots
        abbr=b"TREM",
        fullname=b"TREMOLO",
        build_tag=False,
    ),
    params=(
        # ---- page 1 ----------------------------------------------------------
        Param(b"SPD", 80, 128, active=True, formatter=_P,
              doc="rate: FREE and TRIG 0.125 to 16 Hz, exponential; CLK 14 divisions, 4 bars to 1/32"),
        Param(b"DEP", 96, 128, active=True, formatter=_P,
              doc="depth: 0 is the dry, 64 dips 3 dB, 96 8.5 dB, 112 15 dB, 127 to silence"),
        Param(b"SLEW", 0, 128, active=True, formatter=_P,
              doc="rounds the shape: 0 is none, 127 a quarter-cycle time constant"),
        Param(b"WID", 0, 128, active=True, formatter=_P,
              doc="R's phase lead up to half a cycle: 0 tremolo, 64 quadrature, 127 auto-pan"),
        Param(b"SKEW", 64, 128, active=True, formatter=_P,
              doc="the fall's share of the cycle (64 even): low swells backwards, high pulses; SQR's duty"),
        _BLANK,                       # r6+$5: the CLOCK position (the ColdFire unit)
        # ---- page 2 ----------------------------------------------------------
        Param(b"SHP", 0, 4, active=True, formatter=_STEP,
              labels=("SINE", "TRI", "SQR", "RND"),
              doc="shape: SINE, TRI, SQR (a chop; SKEW is its duty) or RND (a new level each half cycle)"),
        _BLANK,
        Param(b"SYNC", 0, 3, active=True, formatter=_STEP,
              labels=("FREE", "TRIG", "CLK"),
              doc="FREE runs; TRIG restarts at full level on each trig; CLK locks to the tempo"),
        _BLANK,
        _BLANK, _BLANK,               # r6+$e: CLOCK low bits and the TRIG counter
    ),
    dsp=DspSection(
        asm="modules/tremolo/tremolo.asm",
        ptable=_ref.TABLE,            # INC, SIN2, NEGH (33 each), M, DIVK16 (14 each)
        # the LFSR's per-payload seed word (eor r7 << 8 at init)
        subst={p: {"@SEED@": f"${_ref.SEEDS[p]:06x}"} for p in ("A", "B")},
        priority=31,
        bus_role=BusRole.NONE,        # an insert; never on the bus
        ybase=YBase.NEVER,            # no buffers, nothing in the shared window
        r7_latch_slot=None,
        gate_label=None,
    ),
    harness=Harness(layout_char="T", is_server=False),
    gates=(Gate("tools/verify/verify_tremolo.py", remix_arg=False),),
    dear={"SPD": 127, "DEP": 127, "SLEW": 127, "WID": 127, "SKEW": 0, "SHP": 1, "SYNC": 2},
)
