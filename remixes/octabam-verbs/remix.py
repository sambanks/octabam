"""octabam-verbs -- octabam with VERBERATION in place of the three stock reverbs: the core ColdFire modules, every other ColdFire module that fits, the 11 other stock effects, and MODULATION, SPECTRUM, CHARACTER, SHATTER, LOFI2, TUNED COMB, ROLLOFF and COMPRESSOR's side-chain loaded on demand, and VIBRATO, TRANSIENT and RESONATOR resident in the reverbs' words. PLATE REV, SPRING REV and DARK REV are off both choosers and their ids are VERB PLATE, VERB ROOM and VERB HALL: VERBERATION's code starting in PLATE, ROOM and HALL mode."""
from remix.schema import Pin, Evidence, Level, Remix
from remix.official import CORE, COLDFIRE

# COMPRESSOR's row is SIDECHAIN_COMPRESSOR's: stock COMPRESSOR with a side-chain KEY on page 2, its DSP
# loaded on demand while a track uses COMPRESSOR (docs/contributing/DEMAND_LOADER.md). Out 1 Nov 2026 (433e22e)
# with TRANSIENT and DISTORX, back 4 Nov 2026: KEY reads "--" while the side-chain is not loaded (#934).
STOCK11 = ("FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER",
           "COMB FILTER", "SIDECHAIN_COMPRESSOR", "LO-FI", "DELAY")
OURS = ("MODULATION", "SPECTRUM", "CHARACTER", "SHATTER", "LOFI2", "TUNED COMB", "ROLLOFF", "VERBERATION", "VERB PLATE", "VERB ROOM", "VERB HALL")
# Resident beside VERBERATION in the stock reverbs' harvested words (2,724 a payload; with these, about 560 free on
# each): not demand-loaded, so they take no window block. VIBRATO and TRANSIENT on FX1 and
# FX2, RESONATOR on FX1 (its FX2 instance is a dry pass). octabam keeps every stock effect, so it has no such words.
RESIDENT = ("VIBRATO", "TRANSIENT", "RESONATOR")
# VERB PARTS converts a Part saved with a stock reverb to its row's defaults as the firmware applies it.
VERB_PARTS = ("VERB PARTS",)
STOCK_FX1 = ("FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER",
             "COMB FILTER", "SIDECHAIN_COMPRESSOR", "LO-FI")

REMIX = Remix(
    name="octabam-verbs",
    image_name="OCTABAM-VRB",   # "OCTABAM-VERBS" + a two-character build tag is 16 characters: the tag was cut
    family="mods", evidence=(Evidence(Level.EMULATOR,
        note="`make check` (CI)"),
        Evidence(Level.UNIT_MEASURED, unit="MKII", who="sambanks", image="OCTABAM-VRB 05 (REMIX SWITCH)", date="2026-11-22",
            commit="382a478b03a1f788a335e57f318a234d29b194d0",
            note="OCTABAM-VRB 05, built from main at 382a478b plus the v0.5 release commit and booted by REMIX SWITCH from the flashed image (not flashed itself). pre-meter, pre-transport, pre-usb and dsp-watch pass; 32 program changes (MODULATION FX2 dear, SPECTRUM FX2 dear, BASE): 0 unapplied, 32 bad DSP records (1 per transition, at the dear layouts' load; octabam's MODULATION dear logs the same), longest silence 340 ms. On the earlier BUILD 05 (5b991c85) also fx01-fx04 (VERBERATION in each MODE, VERB PLATE, ROOM and HALL), loader01-02, kits-identity, scenes-sweep, scenes-latency and djump-off ran. Not run: djump-on, djump-burst, mix-soak. The DARK REV stall of octabam needs the stock DARK REV, which this remix does not carry; not run to confirm.")),
    doc="octabam with VERBERATION and its PLATE, ROOM and HALL rows in place of PLATE REV, SPRING REV and DARK REV: the core ColdFire modules and every other ColdFire module that fits, the 11 other stock effects, and SPECTRUM, CHARACTER, MODULATION, SHATTER, LOFI2, TUNED COMB, ROLLOFF and COMPRESSOR's side-chain loaded on demand, with VIBRATO, TRANSIENT and RESONATOR resident in the reverbs' words.",
    modules=CORE + ("LOFI AMF FIX", "MODE DEFAULTS", "DLPUMP", "DLCOPY", "SC LOAD METER BRIDGE",
                     "KEYBUS", "SC KEYBUS BRIDGE") + STOCK11 + OURS
            + RESIDENT + COLDFIRE + VERB_PARTS,
    # The window layout is octabam's (docs/contributing/DEMAND_LOADER.md) with three more demand effects, LOFI2,
    # TUNED COMB and ROLLOFF: DLCOPY,
    # the stub and LOAD METER's DSP
    # half resident above offset 0x3da3 of the slots and below 0x37f00, where payload B's boot zero loop
    # starts; the demand effects at offset 0x3820 of the four FX2 slots in the window (core A tracks 7 and 8,
    # core B tracks 3 and 4). What writes there is different. The stock reverbs are off both choosers, so
    # their code is harvested and no window_guard is needed: the remaining stock effects stop by offset 0xbff,
    # MODULATION's FX2 buffer is 2,048 words, and VERBERATION's ring is 14,366 words, to offset 0x381d,
    # just below the homes (modules/verberation/README.md). So every home is always free of a reverb, and
    # SIDECHAIN_COMPRESSOR's one home, the fourth block's top, is never under one either.
    # The VERB rows hold the stock reverbs' ids with no chooser row: VERB PARTS turns a Part that names one into
    # VERBERATION in the matching mode, and an id that reached the engine some other way still runs its code.
    hidden=("VERB PLATE", "VERB ROOM", "VERB HALL"),
    # The choosers: stock's FX1 effects first, then the stations (they also run live on FX2: SLOTS pin below)
    # and RESIDENT, whose RESONATOR is FX1 only and so is FX1's last row. FX2 lists FX1's other rows first, in
    # FX1's order, so every effect has the same row on both; the FX2-only effects follow, stock ones first.
    # `modules` keeps the placement order, so no code moves.
    fx1=STOCK_FX1 + ("SPECTRUM", "CHARACTER", "MODULATION", "LOFI2", "TUNED COMB", "ROLLOFF") + RESIDENT,
    fx2=STOCK_FX1 + ("SPECTRUM", "CHARACTER", "MODULATION", "LOFI2", "TUNED COMB", "ROLLOFF",
                     "VIBRATO", "TRANSIENT",
                     "DELAY", "VERBERATION", "SHATTER"),
    name_tag=False,   # names as the manifests spell them; NAMETAG=1 puts the build number back
    # DLCOPY follows the eight demand entries (x:$33da3 + 8 k, k = 0..7).
    window=(("DLCOPY", 0x33DE3), ("KEYBUS", 0x37EA0), ("LOAD METER", 0x37DA3),
            ("SPECTRUM", 0x33820), ("CHARACTER", 0x3B820), ("MODULATION", 0x37820),
            ("SIDECHAIN_COMPRESSOR", 0x3F820), ("SHATTER", 0x33820), ("LOFI2", 0x33820),
            ("TUNED COMB", 0x33820), ("ROLLOFF", 0x33820)),
    # DLPUMP loads in this order, and the first free home wins: SIDECHAIN_COMPRESSOR has one home, the fourth
    # block, which the others reach only as their second or later home.
    # MODULATION, SPECTRUM and SHATTER (FX2 only) try the first two blocks first, CHARACTER the third.
    # SHATTER's home in the third block is above the highest word DARK REV writes (offset 0x3da2) and ends
    # by 0x3c000, where T4's FX2 buffer starts.
    window_demand=("MODULATION", "SPECTRUM", "CHARACTER", "SIDECHAIN_COMPRESSOR", "SHATTER", "LOFI2",
                   "TUNED COMB", "ROLLOFF"),
    # The other homes: each effect can be loaded into any block it fits (the code is assembled once per home). The loader
    # sends the first home whose block holds no other demand effect (no reverb here reaches a home).
    # The first two blocks end at the loader, 1,411 words above 0x3820; the third and fourth have 2,016.
    window_homes=(("MODULATION", 0x33820), ("MODULATION", 0x3B820), ("MODULATION", 0x3F820),
                  ("SPECTRUM", 0x37820), ("SPECTRUM", 0x3B820), ("SPECTRUM", 0x3F820),
                  ("CHARACTER", 0x33820), ("CHARACTER", 0x37820), ("CHARACTER", 0x3F820),
                  ("SHATTER", 0x37820), ("SHATTER", 0x3BDA3), ("SHATTER", 0x3F820),
                  ("LOFI2", 0x37820), ("LOFI2", 0x3B820), ("LOFI2", 0x3F820),
                  ("TUNED COMB", 0x37820), ("TUNED COMB", 0x3B820), ("TUNED COMB", 0x3F820),
                  ("ROLLOFF", 0x37820), ("ROLLOFF", 0x3B820), ("ROLLOFF", 0x3F820)),
    # The loader follows DLCOPY (164 words, one free word between); the stub and SC's hook stubs then end at 0x33F1D.
    # KEYBUS (27 words) sits in the gap above LOAD METER.
    window_loader=0x33E88,
    # The three effects' FUNC-stop code and FX1 rows do not fit the clone window beside LAZY CHOP's menu tables at 128-byte alignment.
    pack_tables=True,
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF",
              ("kyoti.mute-modes", "PLACE"): Pin("DRAM"),
              ("octabam.sidechain-compressor", "FORM"): Pin("SHARED"),
              ("octabam.sidechain-compressor", "PLACE"): Pin("DRAM"),
              ("ilia.cxosc", "PLACE"): Pin("DRAM"),
              # no bus here, so the cycle envelope is not priced with the stations on FX1 only
              **{(f"octabam.{k.lower()}", "SLOTS"): Pin("FX1+FX2")
                 for k in ("SPECTRUM", "CHARACTER", "MODULATION", "VIBRATO", "TUNED-COMB")}},
)
