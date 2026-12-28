"""LFO PHASE SMOOTH -- PHS and SMT for each LFO of the audio and MIDI tracks,
per Part: PHS reads the waveform up to a cycle ahead, SMT glides the LFO's
value. LFO pressed again on the LFO page shows them. After an idea by
SkinyMonkey (#1319).

Four jmp detours, two in each LFO engine (docs/firmware/LFO.md): the
waveform handler's call and the read of the LFO's value before DEP scales
it (engine.s). A fifth in the stock Part Reload copies the saved Part's
values back; three more keep them beside stock's clipboard and undo buffer
at a Part copy and undo snapshot, and put them in at the paste's store
(hooks.s). page.c is the page (a PAGES client on the LFO key in
both modes), the engines' tables (from the Part each track plays, STORE's
context readers), each Part's saved copy (STORE's partsaved and partclear)
and lfophs.work (a STORE client, id 16).
"""
import runpy
from pathlib import Path

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "lps"
IDS = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]


def _inc(modules, remix=None):
    return f".set LPS_CLIENT, {IDS['LFO PHASE SMOOTH']}\n"


MODULE = Module(
    name="lfo-phase-smooth",
    key="LFO PHASE SMOOTH",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="the hooks against their model; the image under the port"),),
    doc="PHS and SMT for each LFO of a track, per Part: PHS starts the waveform up to a cycle ahead, "
        "SMT glides the LFO's value instead of jumping. LFO pressed again on the LFO page shows them "
        "(a PAGES client); saved with the project in lfophs.work (a STORE client).",
    linked=(Linked(U, "modules/lfo-phase-smooth/lps_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        Detour(0x4000D01E, H("204bc0834e91"), U, "lps_call_audio",
               "audio LFO engine, the waveform handler's call: the handler reads the phase PHS on",
               kind="jmp"),
        Detour(0x4000D054, H("222b0008d084"), U, "lps_value_audio",
               "audio LFO engine, the value before DEP scales it: SMT's glide", kind="jmp"),
        Detour(0x40003F5A, H("206f00444e91"), U, "lps_call_midi",
               "MIDI LFO engine, the waveform handler's call: the handler reads the phase PHS on",
               kind="jmp"),
        Detour(0x40003FA6, H("e0804c001800"), U, "lps_value_midi",
               "MIDI LFO engine, the value (held or live) before DEP scales it: SMT's glide", kind="jmp"),
        Detour(0x4004AB6A, H("203c0009b332"), U, "lps_reload",
               "Part Reload, past its has-saved check and its copies: PHS and SMT from the saved Part",
               kind="jmp"),
        Detour(0x4002932C, H("487818b2202f0008"), U, "lps_copy",
               "Part Copy's entry: PHS and SMT beside the clipboard", kind="jmp", pad_to=8),
        Detour(0x400292A0, H("202f000841ef0004"), U, "lps_snap",
               "Part undo snapshot's entry: PHS and SMT beside the undo buffer", kind="jmp", pad_to=8),
        Detour(0x40029A84, H("207946c82456"), U, "lps_paste",
               "Part paste's store (a paste or an undo), after its copy: PHS and SMT from beside its source",
               kind="jmp"),
    ),
    requires=("STORE", "PAGES"),
    gates=(Gate("tools/verify/verify_lfo_phase_smooth_unit.py", remix_arg=False, venv=True),
           Gate("tools/verify/verify_lfo_phase_smooth.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_c_units.py", remix_arg=False)),
)
