"""cfm-swf -- cfm-calf with CF STOPWATCH: five frame-interrupt calls timed on a unit while FLEX voices play, near-stock."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-swf",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB + CF STOPWATCH, with REMIX SWITCH and REMOTE so the unit tools reach it, and the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "CF STOPWATCH", "LOFI AMF FIX", "BRAIN", "MEMORY", "STORE", "REMIX SWITCH", "REMOTE", "FRAME GUARD") + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
