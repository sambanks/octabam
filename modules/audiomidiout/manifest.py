"""AUDIOMIDIOUT -- an audio track's trigs as MIDI notes on the DIN MIDI OUT and, with USB
in the remix, on USB MIDI, on a
channel set per pattern and per track in PATTERN SETTINGS (MIDI OUT: OFF, 1..16),
to the outputs set beside it (MIDI DEST: BOTH, DIN, USB).

For every START on T1..T8 (a sequencer trig, a panel key or a MIDI IN note:
they share one funnel) whose track has a channel in the playing pattern, it
sends a note-on whose number follows the track's PTCH (PTCH 0 = C4, 60;
the whole semitones the PTCH display shows), velocity 100, and a note-off 160 frames (about
58 ms) later; each retrig repeat is the same again. The frame interrupt only
queues; the sys task sends (job 21) to the track's MIDI DEST. BOTH, the
default, is stock's MIDI OUT entry 0x40010bc8: with USB in the remix, USB's
detour at that entry also queues each message for USB MIDI while a host has
the interface configured, then lets it on to DIN. DIN enters the entry past
that detour (DIN only); USB queues the message for USB MIDI only (nothing
without USB in the remix). A note-off goes where its note-on went.

Hooks: a detour at the stock sample renderer's entry 0x40004008 (the end of
every machine chain HOOKS heads at the FLEX kind entry, so that entry is left
to CX OSC), the renderer's retrig call operand 0x4000421e (USB MIDI TRACKS' too: with it in the remix
the operand stays ours and amo_retrig jumps on to its utm_retrig), PATTERN SETTINGS' audio row table (the
eight T1..T8 tabs point at a copy with a seventh and an eighth row and count 8) and the
window's close 0x40082ef8. The per-pattern table is a STORE client (id 12,
audiomidi.work): one byte per track, the channel in the low six bits and MIDI
DEST in the top two (0 = BOTH, so a file from before MIDI DEST reads BOTH).
It has no CS1 copy: a MIDI OUT or MIDI DEST edit is written to
audiomidi.work when the window closes, and at power-up (fromcs1) the current
bank is read from the file with the others. README.md says what is measured
and what is not.
"""
import dataclasses
import runpy
import struct
from pathlib import Path

from remix.schema import (Category, Detour, Evidence, Gate, Keep, Kind, Level, Linked, Module, Override, Poke,
                          SymbolRef)

H = bytes.fromhex

# PATTERN SETTINGS' AUDIO TRACK rows, stock 0x400d12b8: 24 bytes each (name, 0, edit, display, 0, 0).
# The header row has a name only; the cursor skips a row with no edit routine (0x40082e94).
STOCK_ROWS_AT = 0x400D12B8
STOCK_ROWS = (
    (0x400B78B4, 0, 0, 0, 0, 0),                        # AUDIO TRACK (header)
    (0x400B78C9, 0, 0x40082598, 0x40082550, 0, 0),      # START SILENT
    (0x400B78D6, 0, 0x40082470, 0x4008242C, 0, 0),      # PLAYS FREE
    (0x400B78E1, 0, 0x40082314, 0x40082298, 0, 0),      # ONESHOT TRK
    (0x400B6398, 0, 0x4008217C, 0x40082104, 0, 0),      # TRIG MODE
    (0x400B78ED, 0, 0x40081FE8, 0x40081F08, 0, 0),      # TRIG QUANT
)
# The tab records, 28 bytes from 0x400d0f44 (PAT, then T1..T8): +0 the row count the window
# copies at its open (0x40083348), +0x18 the row table. T1..T8 are k = 1..8.
TAB_RECORD = 0x400D0F44
TAB_STRIDE = 0x1C
AUDIO_TABS = range(1, 9)


def machine_sigs(modules):
    """The signatures of HOOKS' machines in a selection (OCTA303, CX OSC, WAVE CF, SAWWW: they render their
    own audio). WAVE and SAWWW call the stock renderer on a START frame, so amo_on refuses their tracks by
    signature; OCTA303 and CX OSC never reach it, and are listed for the same rule."""
    sigs = runpy.run_path(str(Path(__file__).parents[1] / "hooks/manifest.py"))["MACHINE_SIGS"]
    return [sig for k, sig in sigs.items() if k in modules]


def amo_inc(modules, remix):
    """remix.inc: AMO_STOCK_ROWS, the six stock rows as amo_rows' first entries; AMO_NSIGS and AMO_SIGS,
    the machines' signatures amo_machine compares (none: no code)."""
    rows = "\n".join("        .long   " + ", ".join(f"{v:#x}" for v in r) for r in STOCK_ROWS)
    sigs = machine_sigs(modules)
    return ("| remix.inc -- AUDIOMIDIOUT (modules/audiomidiout/manifest.py)\n"
            "        .macro  AMO_STOCK_ROWS\n" + rows + "\n        .endm\n"
            f"        .set    AMO_NSIGS, {len(sigs)}\n"
            "        .macro  AMO_SIGS\n"
            + "".join(f"        .long   0x{int.from_bytes(sig + bytes(1), 'big'):08x}\n" for sig in sigs)
            + "        .endm\n")


_UTM = "USB MIDI TRACKS"
_USB = "USB"


def _select(keys):
    """With USB in the remix, MIDI DEST's USB value queues a message for USB MIDI only, through USB's
    usbmidi_tx_append (AMO_USB); without it there is no USB MIDI and that value sends nothing. With USB
    MIDI TRACKS in the remix, the retrig call operand 0x4000421e is shared: it stays ours
    (amo_retrig), whose last jump goes to USB MIDI TRACKS' utm_retrig (AMO_UTM), which jumps to stock's
    handler. The render entry needs nothing: USB MIDI TRACKS' kind table entries run utm_render, which
    jumps to 0x40004008, where our detour is."""
    defsyms = ((("AMO_USB", 1),) if _USB in keys else ()) + ((("AMO_UTM", 1),) if _UTM in keys else ())
    if not defsyms:
        return {}
    out = {"linked": (dataclasses.replace(MODULE.linked[0], defsyms=defsyms),)}
    if _UTM in keys:
        out["overrides"] = (Override(0x4000421E, _UTM),)
    return out


MODULE = Module(
    name="audiomidiout", key="AUDIOMIDIOUT", kind=Kind.CF_PATCH,
    category=Category.MIDI_USB, author="24piccolidemoni",
    author_url="https://github.com/24piccolidemoni",
    evidence=(Evidence(Level.EMULATOR, ref="verify_audiomidiout",
                       note="under the port: the seventh and eighth PATTERN SETTINGS rows scroll into view "
                            "and edit OFF..16 and BOTH/DIN/USB, each keeping the other's bits; note-on / note-off "
                            "on the DIN MIDI OUT on the pattern's channel; the pitch over every PTCH value "
                            "against stock's formatter; a pattern change closes the note; each MIDI DEST's "
                            "notes, retrigs and mutes on DIN and in USB MIDI's queue, a note-off where its "
                            "note-on went after a MIDI DEST edit; an unsaved and a saved edit over a power "
                            "cycle (CS1 kept)"),
              Evidence(Level.UNIT, unit="MKI", who="24piccolidemoni", date="2026-12-14",
                       note="the seven-row list and its scroll, AUDIOMIDI.WORK saved, notes on DIN, "
                            "the pattern change; the pitch rule, 60 + the semitones PTCH shows, "
                            "is checked under the port only"),),
    doc="PATTERN SETTINGS > T1..T8 > MIDI OUT (OFF, 1-16, per pattern): the track's trigs as notes on the DIN "
        "MIDI OUT and, with USB in the remix, on USB MIDI (MIDI DEST: BOTH, DIN or USB), the note from PTCH "
        "(0 = C4, 60), velocity 100, a fixed gate.",
    requires=("STORE",),
    linked=(Linked("amo", "modules/audiomidiout/amo.s", cpu="54455", dram=True, include=amo_inc),),
    detours=(
        Detour(0x40004008, H("4fefffd048d77cfc"), "amo", "amo_render",
               "the stock sample renderer's entry: on a START frame's second call, the track's note-on on "
               "its pattern's channel; the gate's note-off; then the renderer", kind="jmp", pad_to=8),
        Detour(0x40082EF8, H("4ab9460fab34"), "amo", "amo_close",
               "PATTERN SETTINGS' close (tst.l of its window): a MIDI OUT edited in the open window is "
               "written to audiomidi.work, so a power-off without SAVE keeps it", kind="jmp"),
    ),
    symbol_refs=(
        # The stock renderer's retrig restart: jsr $4000f450 at 0x4000421c, the operand at 0x4000421e.
        SymbolRef(0x4000421E, 0x4000F450, "amo", "amo_retrig",
                  "renderer's start-handler call on a retrig -> amo_retrig: note-off, the note again"),
    ) + tuple(
        SymbolRef(TAB_RECORD + TAB_STRIDE * k + 0x18, STOCK_ROWS_AT, "amo", "amo_rows",
                  f"PATTERN SETTINGS T{k}'s row table -> amo_rows (the stock six, MIDI OUT and MIDI DEST)")
        for k in AUDIO_TABS),
    pokes=tuple(
        Poke(TAB_RECORD + TAB_STRIDE * k, H("00000006"), H("00000008"),
             f"PATTERN SETTINGS T{k}: eight rows (six shown, the list scrolls)")
        for k in AUDIO_TABS),
    keeps=(Keep(STOCK_ROWS_AT, b"".join(struct.pack(">6I", *r) for r in STOCK_ROWS),
                "the stock AUDIO TRACK rows amo_rows copies"),),
    select=lambda keys: _select(keys),
    gates=(Gate("tools/verify/verify_audiomidiout.py", stage="image", venv=True, project=True),),
)
