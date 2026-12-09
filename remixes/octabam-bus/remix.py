"""octabam-bus -- the core ColdFire modules plus the delay and reverb bus.

CORE and the extra ColdFire modules of octabam (OCTA303, CX OSC, MORPH, REC THRESHOLD, BUFFER SAVER,
COPY PROJECT, RND NAME, SEQ, FX2 LOCK, TRACK PATTERNS, SCALES, VARISPEED, CHORDS FACTORY
with PAGES, SCREEN, SLOW LFO, BAR LED, REC CS1 SKIP, STEM REC) with the bus effects: BusDelay on T1's FX2, BusVerb on T5's FX2,
SEND on every other track's FX2, the stock DELAY on T8, TEMPO SYNC, TEMPO BUS, MODE
DEFAULTS, RIG HOSTS and FX2 LOCK, and LOFI AMF FIX. USB is MAIN CUE.

FX1 lists SPECTRUM, CHARACTER and MODULATION. The 13 stock effects give up their DSP
code: the servers, SEND, the stations and LOAD METER's DSP half run from internal P, with
no window pins. The three stock reverbs have no chooser row: FX2 is locked and BusVerb
replaces them.
"""

from remix.schema import Pin, Evidence, Level, Remix

# PATTERN MUTE is not here (out 9 Dec 2026); test/pattern-mute and test/pattern-mute-modes carry it.
CORE = ("BRAIN", "STORE", "KITS", "MIDI SCENES", "SCENES P2", "PLOCKS P2", "EVENTS",
        "CC MAP", "CC FEEDBACK", "USB",
        "RECORDER LOOP FIX", "BATCH_BUGFIXES", "ERASE_EMPTY_TRIGLESS_LOCKS",
        "QUANTIZE_LIVE_REC_TOGGLE", "REC_TRIG_MUTE", "MUTE_MODES",
        "SCALE QUANTIZER", "TUNER", "DIRECT_JUMP_KYOTI", "RELOAD_FROM_PROJECT", "RLEN PLEN",
        "ATA WRITE GUARD", "ARR ROW CAP", "BROWSE PATH GUARD", "USB RESET FIX",
        "LOAD METER", "FRAME GUARD", "REMOTE")
# The ColdFire modules octabam carries beyond CORE (FX2 LOCK is in MODULES below).
# Added 7 Nov 2026 (each builds beside the rest; not yet soaked here): SCALES and VARISPEED, as in octabam; CHORDS FACTORY with PAGES, the page
# key it cycles; SCREEN, SLOW LFO, BAR LED and REC CS1 SKIP.
# CX OSC with octabam after #1276 (PLACE=DRAM). The 1 Nov USB-audio stall recipe has not been re-run.
# STEM REC from 2 Dec 2026, as in octabam: its author reports it stable on his MKII after his ColdFire changes.
# Added for 0.7 (each builds beside the rest; not yet soaked here): LAZY CHOP with LAZY CHOP TEMPO, LOCK EDIT,
# SRC3 KEY, TRACK TRIG MODE, XF CURVE and ZOOM KEEP. TRIG MUTE is not here: its trig + FUNC takes the
# trig-held FUNC + knob turn that removes a lock (PLOCKS P2's page 2 included). PAGE LOOP is not here: a
# TRACK PATTERNS change to a shorter pattern leaves its looped page past the pattern's end (issue to its author).
COLDFIRE = ("OCTA303", "CX OSC", "MORPH", "REC THRESHOLD", "BUFFER SAVER", "COPY PROJECT",
            "RND NAME", "SEQ",
            "TRACK PATTERNS", "SCALES", "VARISPEED",
            "CHORDS FACTORY", "PAGES", "SCREEN", "SLOW LFO", "BAR LED", "REC CS1 SKIP",
            "LAZY CHOP", "LAZY CHOP TEMPO", "LOCK EDIT", "SRC3 KEY",
            "TRACK TRIG MODE", "XF CURVE", "ZOOM KEEP",
            "STEM REC")

REMIX = Remix(
    name="octabam-bus",
    family="rig", evidence=(Evidence(Level.EMULATOR),
        Evidence(Level.UNIT_MEASURED, unit="MKII", who="sambanks", image="OCTABAM-BUS 05 (REMIX SWITCH)", date="2026-11-22",
            commit="382a478b03a1f788a335e57f318a234d29b194d0",
            note='OCTABAM-BUS 05, built from main at 382a478b plus the v0.5 release commit and booted by REMIX SWITCH from the flashed image (not flashed itself). pre-meter, pre-transport, pre-usb and dsp-watch pass; 32 program changes (SPECTRUM FX1 dear, CHARACTER FX1 dear, BASE): 0 unapplied, 0 bad DSP records, longest silence 340 ms. On the earlier BUILD 05 (5b991c85) also fx01 (28 layouts), kits-identity, scenes-sweep, scenes-latency and djump-off ran. Not run: djump-on, djump-burst, mix-soak, the loader phases (this remix has no loader).')),
    doc="CORE + the extra ColdFire modules of octabam + the delay and reverb bus (BusDelay on T1's FX2, BusVerb on T5's FX2, SEND on every other track's FX2, the stock DELAY on T8) + SPECTRUM, CHARACTER and MODULATION on FX1.",
    modules=("LOFI AMF FIX", "REVERB SERVER", "DELAY SERVER", "SEND", "SPECTRUM", "CHARACTER", "MODULATION",
             "TEMPO SYNC", "MODE DEFAULTS", "RIG HOSTS", "TEMPO BUS",
             "DELAY",       # the stock DELAY keeps its chooser row: T8 hosts it
             "FX2 LOCK") + CORE + COLDFIRE,   # the chooser cannot change any track's FX2
    fallback="SEND",
    hidden=("REVERB SERVER", "DELAY SERVER"),
    host_slots=(("DELAY SERVER", 2), ("REVERB SERVER", 2)),
    locked=("REVERB SERVER", "DELAY SERVER"),
    fx1=("SPECTRUM", "CHARACTER", "MODULATION"),
    name_tag=False,   # names as the manifests spell them; NAMETAG=1 puts the build number back
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF",
              ("kyoti.mute-modes", "PLACE"): Pin("DRAM"),
              ("ilia.cxosc", "PLACE"): Pin("DRAM")},
)
