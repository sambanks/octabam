"""octabam-bus: the core ColdFire modules plus the delay and reverb bus on independent stereo returns.

Both engines run once per DSP frame, off any track, and return into MAIN (or before T8's
processing with MASTER TRACK on). T1 and T5 are ordinary tracks with SEND on FX2. The bus
controls are in the TEMPO window, stored per bank and Part in auxbus.work: the two engines,
eight DEL and eight REV sends per track, and a tap select (pre or post) per bus. The same 37
controls take CCs on the BUS channel (PROJECT > MIDI > CHANNELS); tools/remix/midi_cc.py has
the numbers.
"""

from remix.schema import Pin, Evidence, Level, Remix
CORE = ("BRAIN", "STORE", "KITS", "MIDI SCENES", "SCENES P2", "PLOCKS P2", "EVENTS",
        "CC MAP", "CC FEEDBACK", "USB",
        "RECORDER LOOP FIX", "BATCH_BUGFIXES", "ERASE_EMPTY_TRIGLESS_LOCKS",
        "QUANTIZE_LIVE_REC_TOGGLE", "REC_TRIG_MUTE", "MUTE_MODES", "PATTERN MUTE",
        "SCALE QUANTIZER", "TUNER", "SCOPE", "DIRECT_JUMP_KYOTI", "RELOAD_FROM_PROJECT", "RLEN PLEN",
        "ATA WRITE GUARD", "ARR ROW CAP", "BROWSE PATH GUARD", "USB RESET FIX",
        "LOAD METER", "FRAME GUARD", "FRAME RECOVERY", "PART SRAM", "PART SWITCH FIX", "TIMER FIX", "CLOCK FIX", "DELAY REST",
        "SAMPLE ADVANCE", "SLIDE REST", "SCENE REST", "LOCK SKIP", "LFO REST", "REMOTE")
# The ColdFire modules octabam carries beyond CORE (FX2 LOCK is in MODULES below).
# Added 7 Nov 2026 (each builds beside the rest; not yet soaked here): SCALES and VARISPEED, as in octabam; CHORDS FACTORY with PAGES, the page
# key it cycles; SCREEN, SLOW LFO, BAR LED and REC CS1 SKIP.
# CX OSC with octabam after #1276 (PLACE=DRAM). The 1 Nov USB-audio stall recipe has not been re-run.
# STEM REC from 2 Dec 2026, as in octabam: its author reports it stable on his MKII after his ColdFire changes.
# Added for 0.7 (each builds beside the rest; not yet soaked here): LAZY CHOP with LAZY CHOP TEMPO, LOCK EDIT,
# SRC3 KEY, TRACK TRIG MODE, XF CURVE and ZOOM KEEP. TRIG MUTE is not here: its trig + FUNC takes the
# trig-held FUNC + knob turn that removes a lock (PLOCKS P2's page 2 included). PAGE LOOP is not here: a
# TRACK PATTERNS change to a shorter pattern leaves its looped page past the pattern's end (issue to its author).
COLDFIRE = ("OCTA303", "WAVE CF", "CX OSC", "MORPH", "REC THRESHOLD", "BUFFER SAVER", "COPY PROJECT",
            "RND NAME", "SEQ",
            "TRACK PATTERNS", "SCALES", "VARISPEED", "LFO RELOAD",
            "CHORDS FACTORY", "PAGES", "SCREEN", "SLOW LFO", "BAR LED", "REC CS1 SKIP",
            "LAZY CHOP", "LAZY CHOP TEMPO", "LOCK EDIT", "SRC3 KEY",
            "TRACK TRIG MODE", "XF CURVE", "ZOOM KEEP",
            "STEM REC", "ONEHANDFILL", "APPLY SCENE")

REMIX = Remix(
    name="octabam-bus",
    family="rig", evidence=(Evidence(Level.EMULATOR),),
    doc="CORE + the extra ColdFire modules of octabam + the delay and reverb bus on independent stereo returns: T1-T7 play and send, and TEMPO and the BUS channel's CCs edit the bus per Part. SPECTRUM, CHARACTER and MODULATION on FX1.",
    modules=("LOFI AMF FIX", "REVERB SERVER", "DELAY SERVER", "SEND", "SPECTRUM", "CHARACTER", "MODULATION",
             "AUX RETURNS", "AUX FRAME", "AUX CONTROL", "TEMPO SYNC", "MODE DEFAULTS", "RIG HOSTS", "BUS PARTS", "TEMPO BUS",
             "DELAY") + CORE + COLDFIRE,   # the chooser cannot change any track's FX2
    # Core A's internal P is full without these two: the homes are octabam's.
    window=(("LOAD METER", 0x37DA3), ("FRAME RECOVERY", 0x37E60), ("AUX RETURNS", 0x37EA0)),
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
