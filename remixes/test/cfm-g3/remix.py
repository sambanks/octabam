"""cfm-g3 -- cfm-min plus REC_TRIG_MUTE, MUTE_MODES, SCALE QUANTIZER, TUNER, DIRECT_JUMP_KYOTI: LOAD METER and USB alone with the stock effects (PHASER's words hold the meter): the stock
image's frame-interrupt cost, for comparison with octabam on a unit."""
from remix.schema import Pin, Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-g3",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "LOFI AMF FIX") + ('REC_TRIG_MUTE', 'MUTE_MODES', 'SCALE QUANTIZER', 'TUNER', 'DIRECT_JUMP_KYOTI', 'BATCH_BUGFIXES') + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF", ("kyoti.mute-modes", "PLACE"): Pin("DRAM")},
)
