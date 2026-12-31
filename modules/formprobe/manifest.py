"""FORM PROBE -- does the chip run an instruction form as the manual says?

A measurement source, not an effect: an insert that replaces its track's audio
with a report. With GO on it runs one DSP instruction at a time from known
registers and memory, and sends every register, the condition codes and the
memory back in the audio; modules/formprobe/decode.py reads a capture of the
track and compares it with the manual's answer (model.py). A form that stops
the core leaves its number in the audio. modules/formprobe/README.md is the procedure.

A test instrument: it ships in no remix but remixes/test/form-probe.
"""
import importlib.util
import pathlib

from remix.schema import (BusRole, Category, Claims, DspSection, Evidence, Formatter, Gate, Harness, Kind, Level,
                          MenuEntry, Module, Param, YBase)

_spec = importlib.util.spec_from_file_location("gen_formprobe", pathlib.Path(__file__).with_name("gen_formprobe.py"))
_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gen)

_BLANK = Param(b"", 0)

MODULE = Module(
    name="formprobe",
    key="FORM PROBE",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author="Bryan T", author_url="https://github.com/bryantysinger",
    bench_only=True,
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Bryan T", date="2026-12-31",
                       note="T1 and T5, both cores: OCTABAM54 38 PASS 1 CAUGHT each, OCTABAM58 98 PASS 1 CAUGHT each"),),
    doc="Measurement instrument: runs single DSP instructions from known states and reports the results in the track's audio.",
    menu=MenuEntry(
        fx2_id=12,                    # EQUALIZER's id, as PEXT PROBE: the probe replaces one stock effect
        replaces="EQUALIZER",
        donor_desc=0x400d58b8,        # DARK REV
        abbr=b"FMPR",
        fullname=b"FORM PROBE",
        build_tag=False,
    ),
    params=(
        Param(b"GO", 0, 2, active=True, formatter=Formatter.STEPPED, labels=("OFF", "RUN"),
              doc="OFF idle; RUN goes round the rungs until it is turned off"),
        _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK, _BLANK,
    ),
    dsp=DspSection(
        asm="modules/formprobe/formprobe.asm",
        ptable=_gen.table(),          # the rungs' setups, the vectors, the scratch's contents
        priority=18,
        bus_role=BusRole.NONE,        # an insert
        ybase=YBase.NEVER,
        r7_latch_slot=None,
        gate_label=None,
    ),
    # The Y rungs use the first 40 words of the FX1 slot's own buffer; on FX2 the probe is silent
    claims=Claims(stock_instance_buffer=True, buffer_words=40, fx1_only=True),
    harness=Harness(layout_char=None, is_server=False),
    gates=(Gate("tools/verify/verify_formprobe.py", remix_arg=False),),
)
