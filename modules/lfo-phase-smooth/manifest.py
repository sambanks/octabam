"""LFO PHASE SMOOTH -- a phase offset (PHS) and a smoothing (SMT) for each LFO of the audio and
the MIDI tracks, on a page after the LFO page, kept for each Part.

Stock routines changed: in each LFO engine, the call of the waveform handler
and the read of the LFO's value before DEP scales it -- 0x4000d01e and
0x4000d054 in the audio engine (inline in the frame builder), 0x40003f5a and
0x40003fa6 in the MIDI engine. Each hook reads one byte per LFO from the
unit's own tables; a byte of 0 runs stock's displaced instructions. unit.s
has the ground.

The page is a PAGES client (LFO again on the LFO page, in audio and in MIDI
mode); the values are a STORE client's file, lfophs.work, and the current
bank's are in battery RAM as stock's bank is; a Part copied, pasted or
undone takes them along as an EVENTS client (edit.copy_pre). page.c has
all four.
"""

import runpy
from pathlib import Path

from remix.schema import Category, Claims, Detour, Evidence, Gate, Kind, Level, Linked, Module


def _inc(modules, _remix):
    """remix.inc: the module's number in STORE's refusal registry, and LP_LOCKS: PAGES' locks take
    its page (LFO PHASE SMOOTH LOCKS in the remix: pages/manifest.py LOCKS_WITH)."""
    here = Path(__file__).parents[1]
    ids = runpy.run_path(str(here / "store/manifest.py"))["CLIENT_IDS"]
    locks = any(entry[0] == "LFO PHASE SMOOTH" for entry in runpy.run_path(str(here / "pages/manifest.py"))["lock_clients"](modules))
    return f".set LP_CLIENT, {ids['LFO PHASE SMOOTH']}\n.set LP_LOCKS, {int(locks)}\n"


MODULE = Module(
    name="lfo-phase-smooth",
    key="LFO PHASE SMOOTH",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="SkinyMonkey", author_url="https://github.com/SkinyMonkey",
    evidence=(Evidence(Level.RENDER, ref="verify_lfo_phase_smooth_audio"),),
    doc="PHS and SMT for each LFO of the audio and MIDI tracks, on a page after the LFO page: where in its cycle an LFO is read, and how smoothly its value follows.",
    linked=(Linked("lfo_phase_smooth", "modules/lfo-phase-smooth/lfo_phase_smooth_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        # moveal %a3,%a0; andl %d3,%d0; jsr %a1@
        Detour(0x4000D01E, bytes.fromhex("204b" "c083" "4e91"), "lfo_phase_smooth", "lp_call",
               "audio LFO engine, the waveform handler's call: the handler sees the phase moved on by PHS", kind="jmp"),
        # movel %a3@(8),%d1; addl %d4,%d0
        Detour(0x4000D054, bytes.fromhex("222b0008" "d084"), "lfo_phase_smooth", "lp_value",
               "audio LFO engine, the value DEP scales: a held value that follows the LFO's at SMT's rate", kind="jmp"),
        # moveal %sp@(68),%a0; jsr %a1@
        Detour(0x40003F5A, bytes.fromhex("206f0044" "4e91"), "lfo_phase_smooth", "lp_mcall",
               "MIDI LFO engine, the waveform handler's call: the handler sees the phase moved on by PHS", kind="jmp"),
        # asrl #8,%d0; mulsl %d0,%d1
        Detour(0x40003FA6, bytes.fromhex("e080" "4c001800"), "lfo_phase_smooth", "lp_mvalue",
               "MIDI LFO engine, the value DEP scales: a held value that follows the LFO's, as long as on an audio track", kind="jmp"),
    ),
    requires=("STORE", "PAGES", "EVENTS"),
    # page.c's CS1: 16 bytes of header, the current bank's four Parts and their saved copies, from the top of PLOCKS P2's range
    claims=Claims(sram=((0x100FBAB0, 0x310, "LFO PHASE SMOOTH: the current bank's PHS and SMT"),)),
    gates=(Gate("tools/verify/verify_lfo_phase_smooth_unit.py", remix_arg=False, venv=True),
           Gate("tools/verify/verify_lfo_phase_smooth.py", venv=True, stage="image", project=True),
           # the render: eight boots with the DSP cores; it runs itself only when the module is modified
           Gate("tools/verify/verify_lfo_phase_smooth_audio.py", venv=True, once=True, project=True),
           Gate("tools/verify/verify_c_units.py", remix_arg=False)),
)
