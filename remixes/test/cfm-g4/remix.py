"""cfm-g4 -- cfm-min plus RELOAD_FROM_PROJECT, RLEN PLEN, ATA WRITE GUARD, EVENTS: LOAD METER and USB alone with the stock effects (PHASER's words hold the meter): the stock
image's frame-interrupt cost, for comparison with octabam on a unit."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-g4",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "LOFI AMF FIX") + ('RELOAD_FROM_PROJECT', 'RLEN PLEN', 'ATA WRITE GUARD', 'EVENTS') + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
