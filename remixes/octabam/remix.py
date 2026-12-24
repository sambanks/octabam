"""octabam -- the core ColdFire modules, SCOPE and TUNER, every other ColdFire module that fits (including RND NAME), all 14 stock effects, and MODULATION, SPECTRUM, CHARACTER and SHATTER loaded on demand, with COMPRESSOR's side-chain (SIDECHAIN_COMPRESSOR) loaded the same way. TRANSIENT and DISTORX are not in this remix."""
from remix.schema import Pin, Evidence, Level, Remix

CORE = ("BRAIN", "STORE", "KITS", "MIDI SCENES", "SCENES P2", "PLOCKS P2",
        "CC MAP", "CC FEEDBACK", "USB",
        "RECORDER LOOP FIX", "BATCH_BUGFIXES", "ERASE_EMPTY_TRIGLESS_LOCKS",
        "QUANTIZE_LIVE_REC_TOGGLE", "REC_TRIG_MUTE", "MUTE_MODES", "PATTERN MUTE",
        "SCALE QUANTIZER", "TUNER", "SCOPE", "DIRECT_JUMP_KYOTI", "RELOAD_FROM_PROJECT", "RLEN PLEN",
        "ATA WRITE GUARD", "ARR ROW CAP", "BROWSE PATH GUARD", "USB RESET FIX", "EVENTS",
        "LOAD METER", "FRAME GUARD", "FRAME RECOVERY", "PART SRAM", "PART SWITCH FIX", "TIMER FIX", "CLOCK FIX", "DELAY REST",
        "SAMPLE ADVANCE", "SLIDE REST", "SCENE REST", "LOCK SKIP", "LFO REST", "REMOTE")
# COMPRESSOR's row is SIDECHAIN_COMPRESSOR's: stock COMPRESSOR with a side-chain KEY on page 2, its DSP
# loaded on demand while a track uses COMPRESSOR (docs/contributing/DEMAND_LOADER.md). Out 1 Nov 2026 (433e22e)
# with TRANSIENT and DISTORX, back 4 Nov 2026: KEY reads "--" while the side-chain is not loaded (#934).
STOCK14 = ("FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER",
           "COMB FILTER", "SIDECHAIN_COMPRESSOR", "LO-FI", "DELAY", "PLATE REV", "SPRING REV", "DARK REV")
OURS = ("MODULATION", "SPECTRUM", "CHARACTER", "SHATTER")
# Every other ColdFire module that can share this image (the ledger; HOOKS joins the pairs that
# share a stock site). Not here: ANALOG BD (its fixed pre-boot DSP scratch 0x40b00000 is under
# this much DRAM code), SYNTH MACHINE (the cave 0x400d24d0 the stock DELAY reads, and OCTA303's
# renderer and resolver; CX OSC takes that machine slot instead),
# CF METER IDLE and WAVE LOAD (CF METER's FX2 id is MODULATION's),
# DIRECT JUMP and PERSISTENT BUFFERS (DIRECT_JUMP_KYOTI and BUFFER
# SAVER do their jobs), and the bus and diagnostic modules (TEMPO SYNC, TEMPO BUS, RIG HOSTS, BOOT TRACE).
# MIDI SCALES is omitted: images with it left program changes
# unapplied in a loader soak (2 to 5 of 32 transitions; none in the images without them) on Sam's MKII, 1 Nov 2026.
# RND NAME returns here (pools grown to 128x128); re-soak on this composition is still open
# (docs/contributing/FAILURE_MODES.md).
# STEM REC was left out with MIDI SCALES and is back from 2 Dec 2026: its author reports it stable on his MKII after his ColdFire changes.
# FX2 LOCK is not here: it makes the FX2 chooser's YES close without selecting, and this remix has no engine to lock to a track.
# Added 7 Nov 2026 (each builds beside the rest; not yet soaked here): CHORDS FACTORY with PAGES, the page
# key it cycles; SCREEN, SLOW LFO, BAR LED and REC CS1 SKIP.
# CX OSC back in after #1276 (mono renderer cost roughly halved). The 1 Nov 2026 USB-audio + continuous
# clock + program-change stall recipe has not been re-run on this tip (FAILURE_MODES.md); PLACE=DRAM
# so the PLAYBACK page chains beside OCTA303 and leaves the stock DELAY Keep alone.
# Added for 0.7 (each builds beside the rest; not yet soaked here): LAZY CHOP with LAZY CHOP TEMPO, LOCK EDIT,
# SRC3 KEY, TRACK TRIG MODE, XF CURVE and ZOOM KEEP. TRIG MUTE is not here: its trig + FUNC takes the
# trig-held FUNC + knob turn that removes a lock (PLOCKS P2's page 2 included). PAGE LOOP is not here: a
# TRACK PATTERNS change to a shorter pattern leaves its looped page past the pattern's end (issue to its author).
COLDFIRE = ("SCALES", "OCTA303", "WAVE CF", "CX OSC", "MORPH", "REC THRESHOLD", "BUFFER SAVER", "COPY PROJECT",
            "RND NAME", "SEQ",
            "TRACK PATTERNS", "VARISPEED", "LFO RELOAD",
            "CHORDS FACTORY", "PAGES", "SCREEN", "SLOW LFO", "BAR LED", "REC CS1 SKIP",
            "LAZY CHOP", "LAZY CHOP TEMPO", "LOCK EDIT", "SRC3 KEY",
            "TRACK TRIG MODE", "XF CURVE", "ZOOM KEEP",
            "MIDI LOOPBACK", "MIDI LOOPBACK SCENES", "STEM REC", "ONEHANDFILL", "APPLY SCENE", "STOCK VERB PARTS")
STOCK_FX1 = ("FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER",
             "COMB FILTER", "SIDECHAIN_COMPRESSOR", "LO-FI")

REMIX = Remix(
    name="octabam",
    family="mods", evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTA S3.RMX", date="2026-11-16",
            commit="854ea9c055d9dea89a91763ed43f065e3a24de10",
            note="Author confirmed the OCTA S3 handoff checklist: loads in BRAIN, SEQ PTCH opens Harmony, "
                 "and THRU INAB has no RIGHT hint. This report covers those checks only."),
        Evidence(Level.EMULATOR,
        note="Without SIDECHAIN_COMPRESSOR: Sam's MKII, image OCTABAMR3 (this remix before the rebase onto "
             "fa49e92f), USB TRACKS PRE, 1 Nov 2026: ot_suite.py phases pre-meter, pre-transport, pre-usb, dsp-"
             "watch, fx01-fx03 (74 layouts, no crash), loader01-02, kits-identity, scenes-sweep, scenes-latency, "
             "djump-off/on/burst; mix-soak and the manual plan not run (docs/contributing/HARDWARE_SUITE.md). With"
             " it: not flashed. SCOPE/TUNER loader A/B on the S2 unit image, 15 Nov 2026: 30 transitions closed "
             "and 30 open; zero bad records in both. Median window CF peak 537.36/544.96 us, steady CF "
             "355.77/359.37 us, DSP window max 49/48%, DSP steady max 49/48%, and audio gap 340/340 ms "
             "(closed/open). Maximum gap 1,480/360 ms; all transitions carried the 40 ms GAP flag because the "
             "loader silence is about 340 ms. This compares SCOPE closed/open on that image only."),
        Evidence(Level.UNIT_MEASURED, unit="MKII", who="sambanks", image="OCTABAM 05 (REMIX SWITCH)", date="2026-11-22",
            commit="382a478b03a1f788a335e57f318a234d29b194d0",
            note="OCTABAM 05, built from main at 382a478b plus the v0.5 release commit and booted by REMIX SWITCH from the flashed OCTABAM N1 (not flashed itself). pre-meter, pre-transport, pre-usb and dsp-watch pass; 32 program changes (MODULATION FX2 def, PLATE REV FX2 def, BASE): 3 unapplied, 0 bad DSP records, longest silence 340 ms. KNOWN FAULT: with MODULATION loaded in T3's block, a program change that puts DARK REV on all 8 tracks, then START, stops the DSP frame count (a power-cycle clears it): it stalled in cycle 0 of the one-minute reproduction; with SPECTRUM loaded instead 0 stalls in 25 cycles; on the stock effects with no loader 0 in 60 DARK REV STARTs. The longer replay on the earlier BUILD 05 (5b991c85) stalled in 5 of 7 runs with DARK REV on 8 tracks, 1 of 6 on 4 tracks, 0 of 2 on one track. Cause not known (docs/contributing/FAILURE_MODES.md). Also on 5b991c85: fx01-fx03, loader01-02, pc-soak, kits-identity, scenes-sweep, scenes-latency, djump-off, djump-on and djump-burst ran; mix-soak did not complete."),
        Evidence(Level.UNIT_MEASURED, image="OCTA S2", date="2026-11-15",
            note="Flashed S2 image. With SCOPE closed/open, 30 loader transitions per state "
                 "had zero bad records. Median CF window peak 537.36/544.96 us, steady 355.77/359.37 us; median "
                 "DSP window max 49/48%, steady max 49/48%; median audio gap 340/340 ms. Maximum gap "
                 "1,480/360 ms. The 40 ms GAP flag appeared on all transitions because the loader silence is "
                 "about 340 ms. These results cover this flashed image and transition set.")),
    doc="The core ColdFire modules, SCOPE and TUNER, every other ColdFire module that fits, all 14 stock effects, and SPECTRUM, CHARACTER and MODULATION, loaded on demand, with COMPRESSOR's side-chain.",
    modules=CORE + ("LOFI AMF FIX", "MODE DEFAULTS", "DLPUMP", "DLCOPY", "SC LOAD METER BRIDGE",
                     "KEYBUS", "SC KEYBUS BRIDGE") + STOCK14 + OURS
            + COLDFIRE,
    # The window words no stock effect writes (docs/contributing/DEMAND_LOADER.md): the top of each FX2
    # slot from 0x3da3 up, and below 0x37f00, where payload B's boot zero loop starts. DLCOPY is the
    # lowest upload; the stub and the reverb guards follow it (window_loader); LOAD METER's DSP half
    # (one copy for both cores) and FRAME RECOVERY fill the next gap. The three effects sit at offset 0x3820 of three of the four slots (core A tracks 7
    # and 8, core B tracks 3 and 4) and are not uploaded: PLATE REV writes up to offset 0x37ff and SPRING REV up to 0xfff,
    # so only DARK REV (0x3da2) reaches the code. SIDECHAIN_COMPRESSOR's one copy (the shared form: code, its two
    # tables, then its key window and counters as zero words, 1,712 words) has one home, the fourth block's top,
    # which only DARK REV on T4's FX2 reaches; its four hooks go to resident stubs.
    # The choosers: stock's FX1 effects first, then the stations (they also run live on FX2: SLOTS pin below).
    # FX2 lists FX1's rows first, in FX1's order, so every effect has the same row on both; the FX2-only
    # effects follow, stock ones first. `modules` keeps the placement order, so no code moves.
    fx1=STOCK_FX1 + ("SPECTRUM", "CHARACTER", "MODULATION"),
    fx2=STOCK_FX1 + ("SPECTRUM", "CHARACTER", "MODULATION",
                     "DELAY", "PLATE REV", "SPRING REV", "DARK REV", "SHATTER"),
    name_tag=False,   # names as the manifests spell them; NAMETAG=1 puts the build number back
    # DLCOPY follows the five demand entries (x:$33da3 + 8 k, k = 0..4).
    window=(("DLCOPY", 0x33DCB), ("KEYBUS", 0x37EA0), ("LOAD METER", 0x37DA3), ("FRAME RECOVERY", 0x37E60),
            ("SPECTRUM", 0x33820), ("CHARACTER", 0x37820), ("MODULATION", 0x3B820),
            ("SIDECHAIN_COMPRESSOR", 0x3F820), ("SHATTER", 0x3BE00)),
    # DLPUMP loads in this order, and the first free home wins: SIDECHAIN_COMPRESSOR has one home, the fourth
    # block, which the others reach only as their second or later home.
    # SHATTER (FX2 only) used to sit behind CHARACTER at 0x37c10 (378 words). CHARACTER grew to
    # 1,029 words (ends 0x37c25) and LIM pushed SHATTER over the LOAD METER floor at 0x37da3, so
    # its window record now sits after MODULATION (ends 0x3bdda) at 0x3be00. Demand homes omit the same block; the fourth block (SC's only home) stays last.
    window_demand=("MODULATION", "SPECTRUM", "CHARACTER", "SIDECHAIN_COMPRESSOR", "SHATTER"),
    # The other homes: each effect can be loaded into any block it fits (the code is assembled once per home). The loader
    # sends the first home whose block holds no other demand effect and whose FX2 slot is not a stock reverb that reaches
    # the code, and moves a loaded effect when such a reverb arrives. MODULATION (1,561 words) needs a block with 2,016
    # words above 0x3820, which the third and fourth have; the first two end at the loader (1,411 words).
    window_homes=(("MODULATION", 0x3F820),
                  ("SPECTRUM", 0x37820), ("SPECTRUM", 0x3B820), ("SPECTRUM", 0x3F820),
                  ("CHARACTER", 0x33820), ("CHARACTER", 0x3B820), ("CHARACTER", 0x3F820),
                  ("SHATTER", 0x33820), ("SHATTER", 0x3F820)),
    window_guard=("PLATE REV", "DARK REV", "SPRING REV"),
    # The loader follows DLCOPY (164 words, one free word between); SC's bridged stubs then end at 0x33FFE, two
    # words below the block's end. KEYBUS (27 words) sits in the gap above LOAD METER.
    window_loader=0x33E70,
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
                 for k in ("SPECTRUM", "CHARACTER", "MODULATION")}},
)
