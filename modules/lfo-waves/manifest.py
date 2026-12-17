"""LFO WAVES -- twelve more LFO waveforms on the audio and MIDI tracks: SIN,
SRND, and TRI, SIN, SAW, SQR and RND each as a one-sided + and - value.

Stock data changed: entries 19..30 of the two waveform handler tables
(audio 0x400d6210, MIDI 0x400d6290; stock fills its 13 unused entries with
SAW's handler) and the WAVE count of both LFO pages (19 -> 31). Stock
routines changed: the WAVE formatter both pages share, for the twelve
labels, and the WAVE knob's widget, which draws nothing past value 19 and
takes its icons from a table of 19: its bound and the table's two
references. Neither LFO engine is touched: a WAVE value past 18 reaches its
handler through stock's own table lookup. unit.s has the ground.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke, SymbolRef

SAW = 0x400038BC                                   # stock's filler in the tables' unused entries
AUDIO_TABLE, MIDI_TABLE = 0x400D6210, 0x400D6290   # 32 handler pointers each
FIRST = 19                                         # the first WAVE value stock does not use
WAVES = ("lw_sin", "lw_srnd", "lw_utri", "lw_ntri", "lw_usin", "lw_nsin",
         "lw_usaw", "lw_nsaw", "lw_usqr", "lw_nsqr", "lw_urnd", "lw_nrnd")
LAST = FIRST + len(WAVES) - 1
COUNT = (FIRST).to_bytes(4, "big")                 # the LFO page's WAVE value count
VALUES = (LAST + 1).to_bytes(4, "big")
ICONS = bytes.fromhex("41f9400bdf36")              # lea 0x400bdf36,%a0: the widget's icon table

MODULE = Module(
    name="lfo-waves",
    key="LFO WAVES",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="SkinyMonkey", author_url="https://github.com/SkinyMonkey",
    evidence=(Evidence(Level.RENDER, ref="verify_lfo_waves_audio"),),
    doc="LFO WAVE gains SIN, SRND (smooth random) and one-sided up and down versions of TRI, SIN, SAW, SQR "
        "and RND on audio and MIDI tracks.",
    linked=(Linked("lfo_waves", "modules/lfo-waves/unit.s", dram=True),),
    symbol_refs=tuple(
        SymbolRef(table + 4 * (FIRST + i), SAW, "lfo_waves", symbol, f"{engine} LFO waveform {FIRST + i}: {symbol}")
        for engine, table in (("audio", AUDIO_TABLE), ("MIDI", MIDI_TABLE))
        for i, symbol in enumerate(WAVES)),
    detours=(
        # movel %sp@(8),%d0; moveq #19,%d1
        Detour(0x4003BE4C, bytes.fromhex("202f0008" "7213"), "lfo_waves", "lw_format",
               f"WAVE formatter (both LFO pages): {FIRST}-{LAST} print SIN, SRND and the + and - of TRI, SIN, SAW, SQR, RND",
               kind="jmp"),
        Detour(0x400469EA, ICONS, "lfo_waves", "lw_icons",
               "WAVE widget, the icon while the knob's label shows: stock's 19 icons and twelve more", kind="lea"),
        Detour(0x40046A54, ICONS, "lfo_waves", "lw_icons",
               "WAVE widget, the icon at rest: stock's 19 icons and twelve more", kind="lea"),
    ),
    pokes=(
        Poke(0x400D38AC, expect=COUNT, write=VALUES, note=f"audio LFO page WAVE count 19 -> {LAST + 1}"),
        Poke(0x400D4218, expect=COUNT, write=VALUES, note=f"MIDI LFO page WAVE count 19 -> {LAST + 1}"),
        # moveq #19,%d0 -> moveq #LAST,%d0
        Poke(0x4004693C, expect=bytes.fromhex("7013"), write=bytes([0x70, LAST]),
             note=f"WAVE widget: draw values up to {LAST}, not 19"),
    ),
    gates=(Gate("tools/verify/verify_lfo_waves_unit.py", remix_arg=False, venv=True),
           Gate("tools/verify/verify_lfo_waves.py", venv=True, stage="image", project=True),
           # the render: fifteen boots with the DSP cores; it runs itself only when the module is modified
           Gate("tools/verify/verify_lfo_waves_audio.py", venv=True, once=True, project=True)),
)
