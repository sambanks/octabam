"""MIDI tracks that play an audio track directly: CHAN T1..T8.

A local fork of radiohagen's MIDI Loopback (https://github.com/radiohagen/octatrack-modules,
modules/midi-loopback at 0ebe11e7f19fd6c48bf0109544d5da84326db86d, MIT; NOTICE beside this file).
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parent
from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Override, Poke, Proof, SymbolRef

# LOCKS' MIDI map hooks the same note-on check (0x4000e34c) to map incoming notes.
# With LOCKS in the remix our hook stands in for its: a note for a T1..T8
# target goes on as before, and any other note goes through LOCKS' lkm_on_hook.
NOTE_IN = 0x4000e34c


def _producers_inc(modules, remix=None):
    out = ''
    if 'LOCKS' in modules:
        out += '.set HAVE_LOCKS_MAP,1\n'
    return out


def _select(keys):
    return {'overrides': (Override(NOTE_IN, 'LOCKS'),)} if 'LOCKS' in keys else {}


MODULE = Module(
    name="midi-routing", key="MIDI ROUTING", kind=Kind.CF_PATCH,
    category=Category.MIDI_USB, author='radiohagen',
    author_url="https://github.com/radiohagen/octatrack-modules",
    doc="A MIDI track's CHAN runs on past 16 to T1..T8: its notes, pitch bend and per-track CCs play that audio track directly.",
    proof=Proof.PORT,
    proof_note="STORE native Part/context and client machine checks pass; hardware testing outstanding",
    requires=("STORE",),
    linked=(Linked("loopback", str(Path(__file__).resolve().parent / 'loopback.s'), cpu="54455", dram=True),
            Linked("loopbackproducers", str(Path(__file__).resolve().parent / 'producers.s'), dram=True,
                   include=_producers_inc),
            Linked("loopbacksettings", str(Path(__file__).resolve().parent / 'settings.s'), dram=True),
            Linked("loopbackpage", str(Path(__file__).resolve().parent / 'page.s'), dram=True)),
    detours=(
        *(Detour(site, bytes.fromhex("41f946c7febe"), "loopbackproducers", "lb_rx_map",
                 "internal receive map excludes MIDI-track forwarding", kind="jsr")
          for site in (0x4000a3fe,0x4000a53a,0x4000a654,0x4000da58,0x4000e058,0x4000e7bc)),
        Detour(0x4009f288, bytes.fromhex("4fefffec48d70c1c"),
               "loopbackproducers", "lb_panic", "panic follows assigned track destinations", pad_to=8),
        Detour(0x4009f794, bytes.fromhex("4e56ff9848d73cfc"),
               "loopback", "lb_tick", "release held destinations after route/channel changes", pad_to=8),
        Detour(0x40005558, bytes.fromhex("487946c7e9744e93"),
               "loopback", "lb_receive", "MIDI task receives complete internal messages", pad_to=8),
        Detour(0x4009f26e, bytes.fromhex("4cd77cfc4fef003c"),
               "loopbackproducers", "lb_control_tail", "route live CC/bend/pressure before restoring source track", pad_to=8),
        Detour(NOTE_IN, bytes.fromhex("1a398000004b6700043e"),
               "loopbackproducers", "lb_note_in", "a target note plays with AUDIO NOTE IN off", pad_to=10),
        Detour(0x4000e3b0, bytes.fromhex("71398000004b7203b28066000096"),
               "loopbackproducers", "lb_note_map", "a target note uses the STANDARD map", pad_to=14),
        Detour(0x4000e002, bytes.fromhex("16398000004b6600fd10"),
               "loopbackproducers", "lb_note_off_in", "a target note's release with AUDIO NOTE IN off", pad_to=10),
        Detour(0x4000d0a0, bytes.fromhex("4fef0008202f0084"),
               "loopback", "lb_bend_frame", "a T1..T8 track's pitch bend on its audio track's PTCH word", pad_to=8),
        Detour(0x4004b00e, bytes.fromhex("7184b0b9460d5cb4"),
               "loopbackpage", "lb_yes_compare", "YES: a shown T1..T8 was committed as CHAN OFF", pad_to=8),
        Detour(0x4003666e, bytes.fromhex("71902f400030"),
               "loopbackpage", "lb_hl_applied", "NOTE SETUP: an applied T1..T8 is not highlighted as changed"),
        Detour(0x4005991c, bytes.fromhex("4879400bc60a"),
               "loopbackpage", "lb_stage_open", "NOTE SETUP shows a target as CHAN T1..T8"),
    ),
    pokes=(Poke(0x400d3ef0, bytes.fromhex("00000011"), bytes.fromhex("00000019"),
                "NOTE SETUP CHAN: OFF, 1..16, then T1..T8"),),
    symbol_refs=tuple(SymbolRef(site, 0x40010bc8, "loopback", "lb_send",
                                "route a proven MIDI-track producer before DIN/USB")
                      for site in (0x4009fbae, 0x4009fcf6, 0x4009feee, 0x4009ffba,
                                   0x4009f8be, 0x4009fc50, 0x4009fcd4,
                                   0x4009f328, 0x400a0020)) + tuple(
        SymbolRef(site, 0x40010bc8, "loopbackproducers", symbol, "route track-owned channel output")
        for symbol, sites in (
            ("lb_track_send", (0x4009fdc0, 0x4009fe2e)),
            ("lb_key_send", (0x4009ea68, 0x4009ea96, 0x4009eb50)),
            ("lb_setup_send", (0x4009ecb4,)),
            ("lb_control_send", (0x4009efe4, 0x4009f096, 0x4009f236)),
        ) for site in sites) + (
        *(SymbolRef(site, 0x4004ae08, "loopbackpage", "lb_slot_commit", "CHAN press and release apply as stock; T1..T8 as CHAN OFF + target")
          for site in (0x400bc556, 0x400bc55a)),
        SymbolRef(0x400d3f20, 0x4003c770, "loopbackpage", "lb_channel_format", "CHAN shows T1..T8"),
        SymbolRef(0x4004b00a, 0x40036548, "loopbackpage", "lb_yes_redraw", "YES redraws NOTE SETUP with the target shown"),
        *(SymbolRef(site, 0x4003b928, "loopbackpage", "lb_setup_format", "BANK/SBNK/PROG show -- on a T1..T8 track")
          for site in (0x400d3f24, 0x400d3f28, 0x400d3f30)),
        *(SymbolRef(site, stock, "loopbackpage", symbol, "a control that cannot reach a T1..T8 target shows --")
          for site, stock, symbol in ((0x400d43c2, 0x4003c62c, "lb_ctrl_at"),
                                      (0x400d43c6, 0x4003c5b8, "lb_ctrl_cc1"),
                                      (0x400d43ca, 0x4003c544, "lb_ctrl_cc2"),
                                      (0x400d43ce, 0x4003c4d0, "lb_ctrl_cc3"),
                                      (0x400d43d2, 0x4003c45c, "lb_ctrl_cc4"),
                                      (0x400d4550, 0x4003c3e4, "lb_ctrl_cc5"),
                                      (0x400d4554, 0x4003c36c, "lb_ctrl_cc6"),
                                      (0x400d4558, 0x4003c2f8, "lb_ctrl_cc7"),
                                      (0x400d455c, 0x4003c284, "lb_ctrl_cc8"),
                                      (0x400d4560, 0x4003c20c, "lb_ctrl_cc9"),
                                      (0x400d4564, 0x4003c194, "lb_ctrl_cc10"))),),
    gates=(Gate('tools/verify/verify_midi_routing_reference.py', stage='image', venv=True),
           Gate("tools/verify/verify_midi_routing_producers.py", venv=True, stage="image"),
           Gate('tools/verify/verify_midi_routing_settings.py', venv=True, stage='image'),
           Gate('tools/verify/verify_midi_routing_context.py', venv=True, stage='image'),
           Gate('tools/verify/verify_midi_routing_stress.py', venv=True, stage='image'),
           Gate("tools/verify/verify_midi_routing.py", venv=True, stage="image"),
           Gate("tools/verify/verify_midi_routing_tracks.py", remix_arg=False, venv=True, stage="image", project=True),
           Gate("tools/verify/verify_midi_routing_wave.py", remix_arg=False, venv=True, stage="image", project=True),),
    select=_select,
)
