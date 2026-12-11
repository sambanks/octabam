"""cfm-sw -- cfm-min with CF STOPWATCH: five frame-interrupt calls timed on a unit, near-stock.
(the near-stock image), for a unit."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-sw",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "CF STOPWATCH", "LOFI AMF FIX") + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
