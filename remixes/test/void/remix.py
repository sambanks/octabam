"""VOID + octabam CORE beside stock FX; PLATE+SPRING words host VOID DSP."""

from remix.schema import Evidence, Level, Remix
from remix import stock

# Same CORE tuple as remixes/octabam/remix.py (ColdFire unit baseline).
CORE = ("BRAIN", "STORE", "KITS", "MIDI SCENES", "SCENES P2", "PLOCKS P2",
        "CC MAP", "CC FEEDBACK", "USB",
        "RECORDER LOOP FIX", "BATCH_BUGFIXES", "ERASE_EMPTY_TRIGLESS_LOCKS",
        "QUANTIZE_LIVE_REC_TOGGLE", "REC_TRIG_MUTE", "MUTE_MODES", "PATTERN MUTE",
        "SCALE QUANTIZER", "TUNER", "SCOPE", "DIRECT_JUMP_KYOTI", "RELOAD_FROM_PROJECT", "RLEN PLEN",
        "ATA WRITE GUARD", "ARR ROW CAP", "BROWSE PATH GUARD", "EVENTS",
        "LOAD METER", "FRAME GUARD", "REMOTE")

_HARVEST = ("PLATE REV", "SPRING REV")

REMIX = Remix(
    family="effects",
    evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-20",
                 note="Earlier VOID version: SRC=TRCK with KEYBUS track selection; MKII tip 2026-11-20"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 87.RMX",
                 date="2026-11-30", commit="df97c340",
                 note="Ilia: VOID 87 on unit, all good."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 90.RMX",
                 date="2026-12-01", commit="65e23638",
                 note="VOID 0x0f beside COMB; Ilia: all good."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM85.bin",
                 date="2026-12-01",
                 note="PR 1324 tip 311edb97 plus AB/CD input, EXT, and no KEYBUS; Ilia: all works."),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM87.bin",
                 date="2026-12-01",
                 note="Ilia confirmed BUILD 87 with SRC=LFO/TRCK/AB/CD, EXT, and MODE label on MKII; all works"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM12.bin",
                 date="2026-12-01", commit="1ffa36dd",
                 note="CORE + VOID tip; Ilia: fixed and tested on MKII"),
    ),
    name="void",
    doc="octabam CORE + VOID beside stock FX; PLATE+SPRING harvested for VOID DSP.",
    modules=CORE + ("LOFI AMF FIX", "VOID", *stock.effects(*_HARVEST)),
    # VOID stays FX2-only here: listing it on FX1 too prices 8×void and
    # blows the 3120-cycle worst-core budget (void:cycles).
    fx1=(
        "FILTER",
        "EQUALIZER",
        "DJ EQ",
        "PHASER",
        "FLANGER",
        "CHORUS",
        "SPATIALIZER",
        "COMB FILTER",
        "COMPRESSOR",
        "LO-FI",
    ),
    fallback="NONE",
)
