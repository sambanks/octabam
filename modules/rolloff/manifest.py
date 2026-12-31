"""ROLLOFF -- a cut-only highpass and lowpass, made for sound on sound.

A per-track insert with no buffer, FX1 or FX2. In a track that records itself
a filter is applied again on every pass, so this one sets how much a pass may
remove (HDEP, LDEP), never adds gain at any frequency, and pays for the energy
a moving corner would release: no setting and no modulation can make the loop
grow. HP at 0 with LP at 127 is the input, bit for bit.
rolloff_ref.py is the integer reference and the source of the P table (198
words) and of the readouts; rolloff.dsp the Faust listening model.
"""

import importlib.util
import pathlib

from remix.schema import (BusRole, Category, DspSection, Evidence, Formatter, Gate, Harness, Kind,
                          Level, Linked, MenuEntry, Module, Param, YBase)

_spec = importlib.util.spec_from_file_location("rolloff_ref",
                                               pathlib.Path(__file__).with_name("rolloff_ref.py"))
_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref)

_STEP = Formatter.STEPPED
_BLANK = Param(b"", 0)
_KN = "rolloff_knob"           # func_stops.s: the knob handlers (P+0x12a)
_RO = "rolloff_readout"        # readouts.s: the values as Hz, octaves, dB


def _knob(name, default, entry, doc, readout=None):
    return Param(name, default, active=True, formatter_word=(_RO, readout) if readout else 0,
                 widget_word=0, word_12a=(_KN, entry), doc=doc)


MODULE = Module(
    name="rolloff",
    key="ROLLOFF",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author="Bryan T", author_url="https://github.com/bryantysinger",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Bryan T", image="OCTABAM53", date="2026-12-31",
        note="_bt_mtrx_daily with LOAD METER: sixteen instances, FX1 and FX2 of all eight tracks, eight STATIC "
             "tracks playing. DSP0 / DSP1 22-23 / 14-15 % without; 24-27 / 16-19 % with HP and LP OFF; 41-47 / "
             "34-39 % both at 12DB, still; 39-62 / 32-54 % with LINK and an LFO on HP. ColdFire share unchanged. "
             "No clicks heard under the LFOs. Every FUNC stop, and WDTH's with LINK on FX1 and on FX2"),),
    doc="A highpass and lowpass that never add gain, with a depth in dB each: safe in a sound-on-sound loop.",
    menu=MenuEntry(
        fx2_id=0x1d,                  # a free-pool id; the registry settles a clash
        donor_desc=0x400d58b8,        # DARK REV: 12 active slots
        abbr=b"ROLL",
        fullname=b"ROLLOFF",
        build_tag=False,
    ),
    params=(
        # ---- page 1: the lowpass above, the highpass below: corner, depth, slope
        # FUNC stops: octaves 19.5 Hz .. 10 kHz, OFF; whole octaves of width with LINK
        _knob(b"LP", 127, "ro_knob_lp", readout="ro_fmt_lp",
              doc="lowpass corner: 13 Hz to 18.9 kHz, OFF at 127; LINK: WDTH, its distance above HP"),
        # FUNC stops: 0 0.1 0.25 0.5 1 2 3 6 12 24 dB, FULL
        _knob(b"LDEP", 127, "ro_knob_ldep", readout="ro_fmt_dep",
              doc="the most LP removes in a pass: 0 to 24 dB, FULL at 127"),
        Param(b"LSLP", 0, 2, active=True, formatter=_STEP, labels=("6DB", "12DB"),
              doc="LP slope, dB an octave"),
        # FUNC stops: OFF, the same octaves, 20 kHz
        _knob(b"HP", 0, "ro_knob_hp", readout="ro_fmt_hp",
              doc="highpass corner: OFF at 0, 13.8 Hz to 20 kHz, a semitone a step; LINK: moves both corners"),
        _knob(b"HDEP", 127, "ro_knob_hdep", readout="ro_fmt_dep",
              doc="the most HP removes in a pass: 0 to 24 dB, FULL at 127"),
        Param(b"HSLP", 0, 2, active=True, formatter=_STEP, labels=("6DB", "12DB"),
              doc="HP slope, dB an octave"),
        # ---- page 2 ------------------------------------------------------------
        # stock DELAY's switch; its readout also names the LP knob
        Param(b"LINK", 0, 2, active=True, labels=("OFF", "ON"),
              formatter_word=(_RO, "ro_fmt_link"), widget_word=0x400477d4, word_12a=0,
              doc="ON: HP moves both corners and LP is the distance between them"),
        _BLANK, _BLANK, _BLANK, _BLANK, _BLANK,
    ),
    dsp=DspSection(
        asm="modules/rolloff/rolloff.asm",
        ptable=_ref.TABLE,            # HP6 HP12 LP6 LP12 CUT6 CUT12, 33 each
        priority=34,
        bus_role=BusRole.NONE,        # an insert; never on the bus
        ybase=YBase.NEVER,            # no buffers, nothing in the shared window
        r7_latch_slot=None,
        gate_label=None,
    ),
    harness=Harness(layout_char="=", is_server=False),
    gates=(Gate("tools/verify/verify_rolloff.py", remix_arg=False),
           # the FUNC-stop handlers and the readouts under Unicorn, no image
           Gate("tools/verify/verify_rolloff_knobs.py", remix_arg=False, venv=True)),
    linked=(Linked(_KN, "modules/rolloff/func_stops.s", dram=True),
            Linked(_RO, "modules/rolloff/readouts.s", dram=True,
                   defsyms=(("CLONE_ROLLOFF", 0),))),
    dear={"HP": 40, "LP": 90, "HDEP": 127, "LDEP": 127, "HSLP": 1, "LSLP": 1, "LINK": 0},
)
