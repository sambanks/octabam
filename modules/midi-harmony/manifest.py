"""MIDI HARMONY -- HARM ON makes a MIDI track's notes follow its scale, so a
change of KEY moves every note with it. After an idea by radiohagen (#1019).

HARM is NOTE SETUP's encoder F (FUNC + SRC), a slot stock leaves empty: the
setup record's byte +5, which stock already saves with the Part, copies with
it and applies to the live record. OFF plays as stock. ON reads every note
the track plays (NOTE, and NOTE plus each NOT2-4 offset) as a key in C
major: its white key is a degree and plays that degree of the track's scale
(SCALES: ARP SETUP's KEY, or the Part scale). A scale of seven notes plays
degree for degree; any other plays the note it has closest to the key's
place in C major, in the key's own octave.

Stock data changed: NOTE SETUP slot F's name, count, widget, formatter and
enable bit; the formatters of NOTE and NOT2-4, which show the degree and the
notes the trig plays. The trig's detour (0x4009fa2a) rewrites the four notes
stock built from NOTE and NOT2-4 before they reach the arpeggiator.
harmony.c has the musical rules, hooks.s the stock-facing entries.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke, SymbolRef

U = "harmony"
NOTE_PAGE = 0x400D3E06          # the MIDI NOTE page's descriptor entry (E, PARAM_PAGES.md section 2)
SLOT_F = 11                     # NOTE SETUP's encoder F: page 2's sixth slot
STOCK_NOTE_FMT, STOCK_NOT_FMT = 0x4003B9C4, 0x4003BA68
SWITCH_WIDGET = 0x400477D4      # stock's boolean (DELAY's switches)


def field(offset, slot):
    return NOTE_PAGE + offset + 4 * slot


MODULE = Module(
    name="midi-harmony",
    key="MIDI HARMONY",
    kind=Kind.CF_PATCH,
    category=Category.MIDI_USB, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="the routines against their model; trigs played under the port"),),
    doc="HARM on a MIDI track's NOTE SETUP: ON makes every note the track plays follow its scale, read as "
        "a degree from its white key, so changing KEY moves the whole part with it. After an idea by radiohagen.",
    linked=(Linked(U, "modules/midi-harmony/harmony_unit.s", cpu="5475", dram=True),),
    pokes=(
        Poke(NOTE_PAGE + 0x4E + 6 * SLOT_F, b"----\0\0", b"HARM\0\0", "NOTE SETUP F's name"),
        Poke(field(0xD2, SLOT_F), (128).to_bytes(4, "big"), (2).to_bytes(4, "big"),
             "NOTE SETUP F: two values, OFF ON"),
        Poke(field(0x132, SLOT_F), bytes(4), SWITCH_WIDGET.to_bytes(4, "big"),
             "NOTE SETUP F's widget: stock's boolean"),
        Poke(NOTE_PAGE + 0x1C4, b"\x01", b"\x11", "NOTE SETUP's enable bits: F on beside SBNK"),
    ),
    symbol_refs=(
        SymbolRef(field(0x102, SLOT_F), 0, U, "hm_harm_fmt", "NOTE SETUP F's formatter: OFF ON"),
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
