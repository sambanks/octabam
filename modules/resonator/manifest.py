"""RESONATOR -- 4 Chamberlin BPs with per-band gains.

Page 1: PIT1..PIT4, DECY, MIX. FX SETUP: GN1..GN4, SCAL, LIM.
SCAL multiplies the bank sum. DECY's upper range is expanded for finer
control of resonance, with the maximum-Q overdrive retained. LIM follows
MIX and reaches a 0.1 FS ceiling; it cannot undo distortion inside the bank.
"""
import math as _m

from remix.peak_limiter import source as peak_limiter_source
from remix.schema import (BusRole, Category, Claims, DspSection, Formatter, Gate,
                          Harness, Kind, MenuEntry, Module, Param, Evidence, Level,
                          YBase)

_FS = 44100.0
_NYQ = _FS * 0.5
_FMIN, _FMAX = 40.0, 4000.0
_DAMP_MIN, _DAMP_MAX = 0.02, 1.6
_PLAIN = Formatter.PLAIN



def _q(v: float) -> int:
    return max(-(1 << 23), min((1 << 23) - 1, int(round(v * (1 << 23))))) & 0xFFFFFF


def _fc(i: int) -> float:
    return _FMIN * (_FMAX / _FMIN) ** (i / 32)


F_TAB = tuple(_q(2.0 * _m.sin(_m.pi * min(_fc(i), _NYQ * 0.45) / _FS))
              for i in range(33))
DAMP_TAB = tuple(_q(_DAMP_MIN * (_DAMP_MAX / _DAMP_MIN) ** ((i / 32) ** 2))
                 for i in range(33))
SCAL_TAB = tuple(_q((70 / 127) * (i / 32)) for i in range(33))

MODULE = Module(
    name="resonator",
    key="RESONATOR",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK,
    author="ilia-murzinov",
    author_url="https://github.com/ilia-murzinov",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Ilia", date="2026-10-19",
        note="remix resonator BUILD RR as RESON RR.RMX, 19 Oct 2026: page-1 GN1–4/DECY/MIX, page-2 PIT1–4/SCAL 8 "
             "and 127, DECY low and high, FX2 dry-pass, two FX1 instances"),
              Evidence(Level.UNIT, unit="MKII", who="Ilia", image="RESO LM4.RMX", date="2026-11-14", commit="0808651e",
        note="low SCAL settings remained clean and the current-block LIM reduced hot output; verify_resonator passed"),
              Evidence(Level.UNIT, unit="MKII", who="Ilia", image="CXRESO 99.RMX", date="2026-11-24",
        commit="8d740dd2",
        note="SCAL sweep was smooth from 0 to 127; limiter worked as expected"),),
    doc="Four pitched resonant band-pass filters in the style of the Torso S-4's RING, with decay and a limiter. FX1 only.",
    menu=MenuEntry(
        # Custom id 0x1e (BBD 0x1b). Selftest fixtures use DELAY 0x08.
        fx2_id=0x1e,
        donor_desc=0x400d58b8,
        abbr=b"RESO",
        fullname=b"RESONATOR",
        build_tag=False,
    ),
    params=(
        Param(b"PIT1", 32, 128, active=True, formatter=_PLAIN,
              doc="band 1 centre pitch"),
        Param(b"PIT2", 48, 128, active=True, formatter=_PLAIN,
              doc="band 2 centre pitch"),
        Param(b"PIT3", 64, 128, active=True, formatter=_PLAIN,
              doc="band 3 centre pitch"),
        Param(b"PIT4", 80, 128, active=True, formatter=_PLAIN,
              doc="band 4 centre pitch"),
        Param(b"DECY", 127, 128, active=True, formatter=_PLAIN,
              doc="high rings longer and drives less; low is wider and tracks the input"),
        Param(b"MIX", 127, 128, active=True, formatter=_PLAIN,
              doc="0 is dry, 127 is wet only; exact passthrough when LIM is 0"),
        Param(b"GN1", 64, 128, active=True, formatter=_PLAIN,
              doc="band 1 level"),
        Param(b"GN2", 64, 128, active=True, formatter=_PLAIN,
              doc="band 2 level"),
        Param(b"GN3", 64, 128, active=True, formatter=_PLAIN,
              doc="band 3 level"),
        Param(b"GN4", 64, 128, active=True, formatter=_PLAIN,
              doc="band 4 level"),
        Param(b"SCAL", 1, 128, active=True, formatter=_PLAIN,
              doc="smooth gain scale: 0 is mute; 127 equals the former SCAL 70 maximum"),
        Param(b"LIM", 0, 128, active=True, formatter=_PLAIN,
              doc="peak limiter after MIX; 0 off, 1..127 ≈ -2.5..-20 dB ceiling"),
    ),
    dsp=DspSection(
        asm="modules/resonator/resonator.asm",
        subst={pl: peak_limiter_source("rspk", 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x2f, knob=0xe, min_ceiling=0.10, smooth_bypass=True) for pl in ("A", "B")},
        ptable=F_TAB + DAMP_TAB + SCAL_TAB,
        # Before VOID (18) on stacks that harvest PHASER first: needs the first
        # contiguous PHASER run (~566 words on payload A).
        priority=17,
        bus_role=BusRole.NONE,
        ybase=YBase.NEVER,
        r7_latch_slot=None,
        gate_label=None,
    ),
    claims=Claims(fx1_only=True),
    harness=Harness(layout_char="W", is_server=False),
    gates=(Gate("tools/verify/verify_resonator.py", remix_arg=False),),
    dear={"GN1": 64, "GN2": 64, "GN3": 64, "GN4": 64,
          "PIT1": 64, "PIT2": 80, "PIT3": 96, "PIT4": 112,
          "SCAL": 1, "DECY": 127, "MIX": 127},
)
