"""ColdFire selection shared by Octabam, Octabam Verbs and Octabam Bus.

The order of linked units affects placement. Keep EVENTS and SCALES in
their original positions on Bus. Each remix supplies its own DSP support
and Part conversion alongside these groups.
"""

_COMMON = ("BRAIN", "STORE", "KITS", "MIDI SCENES", "SCENES P2", "PLOCKS P2")
_EVENTS = ("EVENTS",)
_CONTROLS = (
    "CC MAP", "CC FEEDBACK", "USB",
    "RECORDER LOOP FIX", "BATCH_BUGFIXES", "ERASE_EMPTY_TRIGLESS_LOCKS",
    "QUANTIZE_LIVE_REC_TOGGLE", "REC_TRIG_MUTE", "MUTE_MODES", "PATTERN MUTE",
    "SCALE QUANTIZER", "TUNER", "SCOPE", "DIRECT_JUMP_KYOTI", "RELOAD_FROM_PROJECT", "RLEN PLEN",
    "ATA WRITE GUARD", "ARR ROW CAP", "BROWSE PATH GUARD", "USB RESET FIX",
)
_FRAME = (
    "LOAD METER", "FRAME GUARD", "FRAME RECOVERY", "PART SRAM", "PART SWITCH FIX",
    "TIMER FIX", "CLOCK FIX", "DELAY REST", "SAMPLE ADVANCE", "SLIDE REST",
    "FRAME LOOPS", "LOCK SKIP", "LFO REST", "REMOTE",
)
CORE = _COMMON + _CONTROLS + _EVENTS + _FRAME
BUS_CORE = _COMMON + _EVENTS + _CONTROLS + _FRAME

# CX OSC lives in DRAM to keep DELAY's bytes and chain the PLAYBACK page
# beside OCTA303. ANALOG BD's fixed scratch overlaps the linked runtime.
# TRIG MUTE would take the held-trig gesture that removes a lock.
_SCALES = ("SCALES",)
_MACHINES = (
    "OCTA303", "WAVE CF", "CX OSC", "MORPH", "REC THRESHOLD", "BUFFER SAVER",
    "COPY PROJECT", "RND NAME", "SEQ", "TRACK PATTERNS",
)
_EDITORS = (
    "VARISPEED", "LFO RELOAD", "CHORDS FACTORY", "PAGES", "SCREEN", "SLOW LFO",
    "BAR LED", "REC CS1 SKIP", "LAZY CHOP", "LAZY CHOP TEMPO", "LOCK EDIT",
    "SRC3 KEY", "TRACK TRIG MODE", "XF CURVE", "ZOOM KEEP",
)
_LOOPBACK = ("MIDI LOOPBACK", "MIDI LOOPBACK SCENES")
_TAIL = ("STEM REC", "ONEHANDFILL", "APPLY SCENE")
COLDFIRE = _SCALES + _MACHINES + _EDITORS + _LOOPBACK + _TAIL
BUS_COLDFIRE = _MACHINES + _SCALES + _EDITORS + _TAIL
