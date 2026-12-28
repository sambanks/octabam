"""LFO WAVES -- twelve more LFO waveforms on the audio and MIDI tracks: SIN,
SRND (a random that glides), and one-sided + and - versions of TRI, SIN,
SAW, SQR and RND. After an idea by SkinyMonkey (#1314).

Stock data changed: entries 19..30 of the two waveform handler tables
(audio 0x400d6210, MIDI 0x400d6290; stock pads its unused entries with
SAW's handler), the WAVE count of both LFO pages (19 -> 31), and the bounds
of the WAVE formatter and the WAVE widget. Their label and icon tables are
read from 31-entry copies in the unit (three `lea` operands). Neither LFO
engine is touched: the engines reach a new value through stock's own table
lookup. unit.s has the handlers and the data.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke, SymbolRef

U = "lfo_waves"
SAW = 0x400038BC                                   # stock's filler in the tables' unused entries
AUDIO_TABLE, MIDI_TABLE = 0x400D6210, 0x400D6290   # 32 handler pointers each
LABELS, ICONS = 0x400BE38E, 0x400BDF36             # WAVE's 19 labels and 19 icon records
LEA_A0 = bytes.fromhex("41f9")                     # lea abs.l,%a0
FIRST = 19                                         # the first WAVE value stock does not use
NAMES = ("sin", "srnd", "utri", "ntri", "usin", "nsin", "usaw", "nsaw", "usqr", "nsqr", "urnd", "nrnd")
LAST = FIRST + len(NAMES) - 1                      # 30, -RND


def moveq(n, reg=0):
    """moveq #n,%d<reg>"""
    return bytes([0x70 | reg << 1, n])


MODULE = Module(
    name="lfo-waves",
    key="LFO WAVES",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="handlers against their model; the image under the port"),),
    doc="LFO WAVE gains SIN, SRND (a random that glides) and one-sided up and down versions of TRI, SIN, "
        "SAW, SQR and RND on audio and MIDI tracks.",
    linked=(Linked(U, "modules/lfo-waves/unit.s", cpu="5475", dram=True),),
    symbol_refs=tuple(
        SymbolRef(table + 4 * (FIRST + i), SAW, U, f"lw_{name}", f"{engine} LFO waveform {FIRST + i}")
        for engine, table in (("audio", AUDIO_TABLE), ("MIDI", MIDI_TABLE))
        for i, name in enumerate(NAMES)),
    detours=(
        # lea <table>,%a0: the operand becomes the unit's 31-entry copy
        Detour(0x4003BE5A, LEA_A0 + LABELS.to_bytes(4, "big"), U, "lw_labels",
               "WAVE formatter: the label table, stock's 19 and twelve more", kind="lea"),
        Detour(0x400469EA, LEA_A0 + ICONS.to_bytes(4, "big"), U, "lw_icons",
               "WAVE widget, the icon while the knob's label shows: stock's 19 and twelve more", kind="lea"),
        Detour(0x40046A54, LEA_A0 + ICONS.to_bytes(4, "big"), U, "lw_icons",
               "WAVE widget, the icon at rest: stock's 19 and twelve more", kind="lea"),
    ),
    pokes=(
        Poke(0x400D38AC, expect=FIRST.to_bytes(4, "big"), write=(LAST + 1).to_bytes(4, "big"),
             note=f"audio LFO page: WAVE count 19 -> {LAST + 1}"),
        Poke(0x400D4218, expect=FIRST.to_bytes(4, "big"), write=(LAST + 1).to_bytes(4, "big"),
             note=f"MIDI LFO page: WAVE count 19 -> {LAST + 1}"),
        Poke(0x4003BE50, expect=moveq(FIRST, 1), write=moveq(LAST + 1, 1),
             note="WAVE formatter: a value below 31, not 19, reads its own label"),
        Poke(0x4004693C, expect=moveq(FIRST), write=moveq(LAST),
             note=f"WAVE widget: draws values up to {LAST}, not 19"),
    ),
    gates=(Gate("tools/verify/verify_lfo_waves_unit.py", remix_arg=False, venv=True),
           Gate("tools/verify/verify_lfo_waves.py", venv=True, stage="image", project=True)),
)
