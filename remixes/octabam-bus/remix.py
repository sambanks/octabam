"""octabam-bus: the core ColdFire modules plus the delay and reverb bus on independent stereo returns.

Both engines run once per DSP frame, off any track, and return into MAIN (or before T8's
processing with MASTER TRACK on). T1 and T5 are ordinary tracks with SEND on FX2. The bus
controls are in the TEMPO window, stored per bank and Part in auxbus.work: the two engines,
eight DEL and eight REV sends per track, and a tap select (pre or post) per bus. The same 37
controls take CCs on the BUS channel (PROJECT > MIDI > CHANNELS); tools/remix/midi_cc.py has
the numbers.
"""

from remix.schema import Pin, Evidence, Level, Remix
from remix.official import BUS_CORE, BUS_COLDFIRE

REMIX = Remix(
    name="octabam-bus",
    family="rig", evidence=(Evidence(Level.EMULATOR),),
    doc="CORE + the extra ColdFire modules of octabam + the delay and reverb bus on independent stereo returns: T1-T7 play and send, and TEMPO and the BUS channel's CCs edit the bus per Part. SPECTRUM, CHARACTER and MODULATION on FX1.",
    modules=("LOFI AMF FIX", "REVERB SERVER", "DELAY SERVER", "SEND", "SPECTRUM", "CHARACTER", "MODULATION",
             "KEYBUS", "AUX RETURNS", "AUX FRAME", "AUX CONTROL", "TEMPO SYNC", "MODE DEFAULTS", "RIG HOSTS", "BUS PARTS", "TEMPO BUS",
             "DELAY") + BUS_CORE + BUS_COLDFIRE,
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
