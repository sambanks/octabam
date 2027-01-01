"""TREMOLO -- an amplitude tremolo that becomes an auto-pan as WID goes to 127.

A per-track insert with no buffer, so it sits on FX1 or FX2, beside the bus
servers too. SINE, TRI, SQR or RND; SKEW sets the fall's share of the cycle
(SQR's duty); SLEW rounds; WID moves R's phase up to half a cycle (on RND, R
moves to L's complement: a random pan). The gain law is equal-power
(g = cos(pi/2 u), u = DEP (1 - c)), never above unity, and every
discontinuity takes at least 2 ms. SYNC: FREE (SPD in Hz), TRIG (Hz, the
phase reset to the peak on the frames the stock record pass marks the
track's trig in its voice word), CLK (SPD in tempo divisions, the phase
locked to the place in a 48-beat window that clock.s publishes each frame
from the firmware's frame clock, zeroed by EVENTS' transport.start) or
CTRG (SPD in tempo divisions, the phase reset on trigs as TRIG's).
tremolo_ref.py is the integer reference and the source of the P table (127
words); tremolo.dsp the Faust listening model.
"""

import importlib.util
import pathlib

from remix.schema import (BusRole, Category, Detour, DspSection, Evidence, Formatter, Gate,
                          Harness, Kind, Level, Linked, MenuEntry, Module, Param, YBase)

_spec = importlib.util.spec_from_file_location("tremolo_ref",
                                               pathlib.Path(__file__).with_name("tremolo_ref.py"))
_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref)

_STEP = Formatter.STEPPED
_BLANK = Param(b"", 0)
_KN = "tremolo_knob"               # func_stops.s: the knob handlers (P+0x12a)
_RO = "tremolo_readout"            # readouts.s: the displayed values (P+0x0ca)
_CK = "tremolo_clock"              # clock.s: the CLK position publisher


def _clock_inc(modules, remix):
    """TREMOLO's id in this remix (registry.assign_ids), for clock.s."""
    return f"        .set    TM_ID, {modules['TREMOLO'].menu.fx2_id}\n"



def _knob(name, default, entry, doc, readout=None):
    """a page-1 knob whose handler walks FUNC stops (VIBRATO's form); one with
    a readout prints the value it sets (readouts.s), on the plain dial"""
    return Param(name, default, active=True, formatter_word=(_RO, readout) if readout else 0, widget_word=0,
                 word_12a=(_KN, entry), doc=doc)

MODULE = Module(
    name="tremolo",
    key="TREMOLO",
    kind=Kind.HYBRID,                 # the DSP engine, and the clock publisher on the ColdFire
    category=Category.TRACK, author="Bryan T", author_url="https://github.com/bryantysinger",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Bryan T", image="OCTABAM51", date="2026-12-20",
        note="test remix tremolo (OCTABAM2..6), then _bt_mtrx_daily with LOAD METER, 20 Dec 2026: sixteen "
             "instances, FX1 and FX2 of all eight tracks, both cores at 40 % / 33 % (23 % / 15 % without); "
             "TRIG restarts on sample and trigless trigs; a few hours' playing"),
              Evidence(Level.UNIT, unit="MKII", who="Bryan T", image="OCTABAM59", date="2026-12-31",
        note="readouts (`_bt_mtrx_daily`): SPD in Hz in FREE and divisions in CLK, the FUNC stops by name, SKEW in %")),
    doc="Tremolo to auto-pan (WID): SINE, TRI, SQR or RND, SKEW, start phase, equal-power; FREE, TRIG, CLK or CTRG sync.",
    menu=MenuEntry(
        fx2_id=0x17,                  # a free-pool id; the registry settles a clash
        donor_desc=0x400d58b8,        # DARK REV: 12 active slots
        abbr=b"TREM",
        fullname=b"TREMOLO",
        build_tag=False,
    ),
    params=(
        # ---- page 1 ----------------------------------------------------------
        # FUNC stops: octaves 0.125 .. 16 Hz; in CLK and CTRG the 14 divisions
        _knob(b"SPD", 80, "tm_knob_spd", readout="tm_fmt_spd", doc="rate: 0.125 to 16 Hz (FREE, TRIG); 14 divisions, 4 bars to 1/32 (CLK, CTRG)"),
        # FUNC stops: dips of 0 1 3 6 12 24 dB, silence
        _knob(b"DEP", 96, "tm_knob_dep", readout="tm_fmt_dep", doc="depth: 0 is the dry, 64 dips 3 dB, 96 8.5 dB, 112 15 dB, 127 to silence"),
        # FUNC stops: quarters
        _knob(b"SLEW", 0, "tm_knob_slew", doc="rounds the shape: 0 is none, 127 a quarter-cycle time constant"),
        # FUNC stops: 0 45 90 135 180 degrees
        _knob(b"WID", 0, "tm_knob_wid", readout="tm_fmt_wid", doc="R's phase lead up to half a cycle: 0 tremolo, 64 quadrature, 127 auto-pan"),
        # FUNC stops: eighths
        _knob(b"SKEW", 64, "tm_knob_skew", readout="tm_fmt_skew",
              doc="the fall's share of the cycle, 0 to 99 % (50 even): backward swells to pulses; SQR's duty"),
        # FUNC stops: eighths of a cycle (45 degrees)
        _knob(b"SPH", 0, "tm_knob_sph", readout="tm_fmt_sph",
              doc="start phase, k/128 cycle: where TRIG/CTRG restart, CLK's beat offset; 0 full level"),
        # ---- page 2 ----------------------------------------------------------
        Param(b"SHP", 0, 4, active=True, formatter=_STEP,
              labels=("SINE", "TRI", "SQR", "RND"),
              doc="shape: SINE, TRI, SQR (a chop; SKEW is its duty) or RND (a new level each half cycle)"),
        _BLANK,                       # bits 14-8: CLOCK position bits 22-16 (the ColdFire unit)
        Param(b"SYNC", 0, 4, active=True, formatter=_STEP,
              labels=("FREE", "TRIG", "CLK", "CTRG"),
              doc="FREE runs; TRIG restarts on trigs; CLK locks to the beat; CTRG: tempo rate, trig restart"),
        _BLANK,                       # bits 14-8: CLOCK position bits 15-9
        _BLANK,                       # slot 10: free
        _BLANK,                       # bits 14-8: CLOCK position bits 8-2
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
    harness=Harness(layout_char="+", is_server=False),
    gates=(Gate("tools/verify/verify_tremolo.py", remix_arg=False),
           # the FUNC-stop handlers and the readouts under Unicorn, no image
           Gate("tools/verify/verify_tremolo_knobs.py", remix_arg=False, venv=True),
           # the clock publisher under Unicorn: assembled alone, no image
           Gate("tools/verify/verify_tremolo_clock.py", remix_arg=False, venv=True)),
    # EVENTS' transport.start zeroes the CLK position (modules/events/manifest.py).
    requires=("EVENTS",),
    # ColdFire: FUNC + turn walks per-knob stops (P+0x12a handlers); the
    # clock publisher, in DRAM for its three words of state.
    linked=(Linked(_KN, "modules/tremolo/func_stops.s"),
            # the values in Hz, divisions, dB, degrees and %: 2 KB, so DRAM
            Linked(_RO, "modules/tremolo/readouts.s", dram=True),
            Linked(_CK, "modules/tremolo/clock.s", cpu="5475", dram=True, include=_clock_inc)),
    # Each frame, after the record packer, the scenes and the LFOs (EUCLID's
    # publisher at 0x4000d562 hands back to this instruction, so both chain):
    # the CLK position into TREMOLO's blank record words.
    detours=(
        Detour(0x4000d568, bytes.fromhex("203c75180000"), _CK, "tm_frame_hook",
               "Publish TREMOLO's CLK position after the final scene and LFO writes"),
    ),
    dear={"SPD": 127, "DEP": 127, "SLEW": 127, "WID": 127, "SKEW": 0, "SPH": 96, "SHP": 1, "SYNC": 2},
)
