"""cfm-cal -- LOAD METER and USB with CF CALIB: ten ColdFire kernels timed on a unit, near-stock."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-cal",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB + CF CALIB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "CF CALIB", "LOFI AMF FIX") + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
