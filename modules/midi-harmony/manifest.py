"""MIDI HARMONY -- a MIDI track's NOTE read as a degree of its scale, so a
change of KEY moves every note with it, and chords built from the scale.
After an idea by radiohagen (#1019).

HARM is NOTE SETUP's encoder F (FUNC + SRC), a slot stock leaves empty: the
setup record's byte +5, which stock already saves with the Part, copies with
it and applies to the live record. OFF plays as stock. NOTE reads NOTE as a
degree (its white key in C and its octave) on the track's scale (SCALES:
ARP SETUP's KEY, or the Part scale); NOT2-4 stay semitone offsets from that
pitch. CHORD counts NOT2-4 in steps of the scale: +2 and +4 is the scale's
triad on the degree.

Stock data changed: NOTE SETUP slot F's name, count, widget, formatter and
enable bit; the formatters of NOTE and NOT2-4, which show the degree and the
notes a chord plays. The trig's detour (0x4009fa2a) rewrites the four notes
stock built from NOTE and NOT2-4 before they reach the arpeggiator.
harmony.c has the musical rules, hooks.s the stock-facing entries.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke, SymbolRef

U = "harmony"
NOTE_PAGE = 0x400D3E06          # the MIDI NOTE page's descriptor entry (E, PARAM_PAGES.md section 2)
SLOT_F = 11                     # NOTE SETUP's encoder F: page 2's sixth slot
STOCK_NOTE_FMT, STOCK_NOT_FMT = 0x4003B9C4, 0x4003BA68
THREE_WIDGET = 0x40047424       # stock's 3-position select (SPRING TYPE)


def field(offset, slot):
    return NOTE_PAGE + offset + 4 * slot


MODULE = Module(
    name="midi-harmony",
    key="MIDI HARMONY",
    kind=Kind.CF_PATCH,
    category=Category.MIDI_USB, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="the routines against their model; trigs played under the port"),),
    doc="HARM on a MIDI track's NOTE SETUP: NOTE reads each step's NOTE as a degree of the track's scale, so "
        "changing KEY moves the whole part with it; CHORD also builds NOT2-4 from steps of the scale. "
        "After an idea by radiohagen.",
    linked=(Linked(U, "modules/midi-harmony/harmony_unit.s", cpu="5475", dram=True),),
    pokes=(
        Poke(NOTE_PAGE + 0x4E + 6 * SLOT_F, b"----\0\0", b"HARM\0\0", "NOTE SETUP F's name"),
        Poke(field(0xD2, SLOT_F), (128).to_bytes(4, "big"), (3).to_bytes(4, "big"),
             "NOTE SETUP F: three values, OFF NOTE CHORD"),
        Poke(field(0x132, SLOT_F), bytes(4), THREE_WIDGET.to_bytes(4, "big"),
             "NOTE SETUP F's widget: stock's 3-position select"),
        Poke(NOTE_PAGE + 0x1C4, b"\x01", b"\x11", "NOTE SETUP's enable bits: F on beside SBNK"),
    ),
    symbol_refs=(
        SymbolRef(field(0x102, SLOT_F), 0, U, "hm_harm_fmt", "NOTE SETUP F's formatter: OFF NOTE CHORD"),
        SymbolRef(field(0x102, 0), STOCK_NOTE_FMT, U, "hm_note_fmt", "NOTE's formatter: the degree under HARM"),
        *(SymbolRef(field(0x102, slot), STOCK_NOT_FMT, U, "hm_not_fmt",
                    f"NOT{slot - 1}'s formatter: the note it plays under HARM") for slot in (3, 4, 5)),
    ),
    detours=(
        Detour(0x4009FA2A, bytes.fromhex("240e59822f02"), U, "hm_seq",
               "a MIDI trig's four notes, built from NOTE and NOT2-4, before the arpeggiator: HARM's"),
    ),
    requires=("SCALES", "STORE"),
    gates=(Gate("tools/verify/verify_midi_harmony.py", venv=True, stage="image"),),
)
