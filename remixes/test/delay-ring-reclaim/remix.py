"""delay-ring-reclaim: octabam-bus with DELAY RING RECLAIM replacing DELAY REST (+8 MiB / +1,366 pages of sample RAM)."""

from remix.official import BUS_COLDFIRE, BUS_CORE
from remix.schema import Evidence, Level, Pin, Remix

_BUS_MODULES = (
    "LOFI AMF FIX", "REVERB SERVER", "DELAY SERVER", "SEND", "SPECTRUM", "CHARACTER", "MODULATION",
    "AUX RETURNS", "AUX FRAME", "AUX CONTROL", "TEMPO SYNC", "MODE DEFAULTS", "RIG HOSTS", "BUS PARTS", "TEMPO BUS",
    "DELAY",
) + BUS_CORE + BUS_COLDFIRE

REMIX = Remix(
    name="delay-ring-reclaim",
    image_name="DELAYRECLM",
    family="rig",
    evidence=(Evidence(
        Level.EMULATOR,
        ref="verify_delay_ring_reclaim",
        note="builds; tools/verify/verify_delay_ring_reclaim.py",
    ),),
    doc=("octabam-bus with DELAY RING RECLAIM in place of DELAY REST: reclaims tracks 1-7's 9.42 MiB "
         "ColdFire delay rings for STEM REC (+1,366 pages = +8.0 MiB of Flex/recorder sample RAM) "
         "while keeping stock Echo Freeze DELAY on track 8."),
    modules=tuple("DELAY RING RECLAIM" if k == "DELAY REST" else k for k in _BUS_MODULES),
    window=(("LOAD METER", 0x37DA3), ("FRAME RECOVERY", 0x37E60), ("AUX RETURNS", 0x37EA0)),
    fallback="SEND",
    hidden=("REVERB SERVER", "DELAY SERVER"),
    host_slots=(("DELAY SERVER", 2), ("REVERB SERVER", 2)),
    locked=("REVERB SERVER", "DELAY SERVER"),
    fx1=("SPECTRUM", "CHARACTER", "MODULATION"),
    name_tag=False,
    settings={
        ("octabam.usb", "TRACKS"): "PRE",
        ("octabam.usb", "MAIN"): 1,
        ("octabam.usb", "CUE"): 1,
        ("octabam.usb", "MASTER"): 0,
        ("octabam.usb", "IN"): "OFF",
        ("kyoti.mute-modes", "PLACE"): Pin("DRAM"),
        ("ilia.cxosc", "PLACE"): Pin("DRAM"),
    },
)
