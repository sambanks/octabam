"""VIBRATO -- a pitch vibrato: sine, triangle, square or random pitch, on FX1 or FX2.

A per-track insert: one modulated delay per channel, wet only,
MIX blends. DEP is a pitch depth in cents, held as SPD moves (the delay
swing scales as 1/rate, capped by the 1,024-word lines). Each shape is a
pitch trajectory and the delay its integral: SINE is a sine, TRI a triangle
in pitch, SQR a two-note trill (a triangle in delay), RND a new random pitch
each half cycle (the square's step rate), steered so the delay stays in its
swing. SLEW rounds the trajectory (a one-pole on the delay offset, up to a
quarter cycle); WID offsets R's phase by up to half a cycle, and on RND
decorrelates R's random stream instead.

FX1 or FX2. Two 1,024-word lines out of its slot, the base read from the
allocator at init. The SLOTS build setting (the stations' own,
tools/remix/stations.py) decides FX2: `FX1` (the default) makes an FX2
instance a dry pass that writes nothing (`Claims(fx1_only=True)`), so the
module can sit beside the bus servers, whose tanks fill the FX2 slots;
`FX1+FX2` runs it live on both, for a remix without a server. verify_vibrato
proves both. vibrato_ref.py is the float reference and the source of the
P table (103 words). Prototyped in Faust (README, "Design").
"""

import dataclasses
import importlib.util
import pathlib

from remix import stations
from remix.schema import (BusRole, Category, Claims, DspSection, Formatter, Gate, Harness,
                          Kind, Linked, MenuEntry, Module, Param, Evidence, Level, Store, YBase)

_spec = importlib.util.spec_from_file_location("vibrato_ref",
                                               pathlib.Path(__file__).with_name("vibrato_ref.py"))
_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref)

_PLAIN = Formatter.PLAIN
_STEP = Formatter.STEPPED
_BLANK = Param(b"", 0)
_KN = "vibrato_knob"               # func_stops.s: the knob handlers (P+0x12a)
_RO = "vibrato_readout"            # readouts.s: the displayed values (P+0x0ca)

MODULE = Module(
    name="vibrato",
    key="VIBRATO",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author="Bryan T", author_url="https://github.com/bryantysinger",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Bryan T", date="2026-11-04",
        note="_bt_oct with VIBRATO and LOAD METER, 4 Nov 2026: 4.5 % a slot (LOAD METER over USB); SLOTS FX1+FX2: "
             "sixteen instances, FX1 and FX2 of all eight tracks, both cores at 59 % / 51 %"),
              Evidence(Level.UNIT, unit="MKII", who="Bryan T", image="OCTABAM59", date="2026-12-31",
        note="the inline loop and the readouts (`_bt_mtrx_daily`): FX1 of all eight tracks, LOAD METER 34-35 % / "
             "27-28 %, 22-23 % / 16 % without, 3 % a slot; sounds as before; the FUNC stops by name")),
    doc="Pitch vibrato on FX1, or FX1 and FX2 (SLOTS) -- sine, triangle, square trill or random; depth in cents.",
    menu=MenuEntry(
        # 0x0b: a free-pool id; WAVE (an experiment) prefers it too, and the
        # registry settles a remix carrying both (registry.assign_ids).
        fx2_id=0x0b,
        donor_desc=0x400d58b8,        # DARK REV: 12 active slots, selects 7/9/11
        abbr=b"VIBR",
        fullname=b"VIBRATO",
        build_tag=False,
    ),
    params=(
        # ---- page 1: the LFO on top, WID and MIX beneath --------------------
        # FUNC stops: octaves 0.25 .. 8 Hz, 15.5
        Param(b"SPD", 80, active=True, formatter_word=(_RO, "vb_fmt_spd"), widget_word=0, word_12a=(_KN, "vb_knob_spd"),
              doc="rate, 0.25 to 15.5 Hz, exponential (80 is 3.4 Hz; 21 steps an octave)"),
        # FUNC stops: 0 1.2 4.9 9.9 25.4 50.2 75 100 cents
        Param(b"DEP", 48, active=True, formatter_word=(_RO, "vb_fmt_dep"), widget_word=0, word_12a=(_KN, "vb_knob_dep"),
              doc="peak pitch deviation, 100 (k/127)^2 cents: 14 at 48, 25 at 64, 100 at 127"),
        # FUNC stops: quarters
        Param(b"SLEW", 0, active=True, formatter_word=0, widget_word=0, word_12a=(_KN, "vb_knob_slew"),
              doc="rounds the shape: 0 is none, 127 a quarter-cycle time constant"),
        # FUNC stops: every 30 deg
        Param(b"WID", 0, active=True, formatter_word=(_RO, "vb_fmt_wid"), widget_word=0, word_12a=(_KN, "vb_knob_wid"),
              doc="R's LFO lead, up to half a cycle; on RND, decorrelates R's random pitch"),
        _BLANK,
        # FUNC stops: quarters
        Param(b"MIX", 127, active=True, formatter_word=0, widget_word=0, word_12a=(_KN, "vb_knob_mix"),
              doc="dry/wet; 127 is the vibrato alone, 0 is exact passthrough"),
        # ---- page 2: SHP on slot 6, as MODE is on every effect -------------
        Param(b"SHP", 0, 4, active=True, formatter=_STEP,
              labels=("SINE", "TRI", "SQR", "RND"),
              doc="pitch shape: SINE, TRI, SQR (a two-note trill) or RND (stepped random)"),
        _BLANK, _BLANK, _BLANK, _BLANK, _BLANK,
    ),
    dsp=DspSection(
        asm="modules/vibrato/vibrato.asm",
        ptable=_ref.TABLE,            # INC, PERW, DEV8 (33 words each), FACW (4)
        # the LFSR's per-payload seed word (eor r7 << 8 at init): tracks on
        # the two cores never share a random sequence
        subst={p: {"@SEED@": f"${_ref.SEEDS[p]:06x}"} for p in ("A", "B")},
        priority=32,
        bus_role=BusRole.NONE,        # an insert; it writes nothing to the bus
        ybase=YBase.NEVER,
        r7_latch_slot=None,
        gate_label=None,
    ),
    # Two 1,024-word lines out of the 3,072 an FX1 slot gives; `fx1_only` is
    # the promise that an FX2 instance writes nothing (verify_vibrato).
    claims=Claims(stock_instance_buffer=True, buffer_words=2048, fx1_only=True),
    harness=Harness(layout_char="9", is_server=False, bus_client=False),
    store=Store("octabam.vibrato"),
    settings=(stations.setting(),),
    variant=lambda values: _slots(values),
    gates=(Gate("tools/verify/verify_vibrato.py", remix_arg=False),
           # the FUNC-stop handlers and the readouts under Unicorn, no image
           Gate("tools/verify/verify_vibrato_knobs.py", remix_arg=False, venv=True)),
    # ColdFire: FUNC + turn walks per-knob stops (P+0x12a handlers).
    linked=(Linked(_KN, "modules/vibrato/func_stops.s"),
            # the values in Hz, cents and degrees: 1 KB, so DRAM
            Linked(_RO, "modules/vibrato/readouts.s", dram=True)),
    dear={"SPD": 127, "DEP": 127, "SLEW": 127, "WID": 127, "MIX": 127, "SHP": 3},
)


def _slots(values):
    """SLOTS = FX1+FX2: the stations' variant (the dry flag's line becomes a
    nop, fx1_only lifted), merged into VIBRATO's own substitutions so the
    per-payload LFSR seed survives (stations.variant replaces them whole)."""
    if values["SLOTS"] != "FX1+FX2":
        return {}
    subst = {p: {**MODULE.dsp.subst[p], stations.DRY_FLAG: stations.LIVE_FLAG} for p in ("A", "B")}
    return {"dsp": dataclasses.replace(MODULE.dsp, subst=subst),
            "claims": dataclasses.replace(MODULE.claims, fx1_only=False)}
