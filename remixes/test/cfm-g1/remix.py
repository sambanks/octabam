"""cfm-g1 -- cfm-min plus BRAIN, STORE, KITS, MIDI SCENES, SCENES P2, PLOCKS P2: LOAD METER and USB alone with the stock effects (PHASER's words hold the meter): the stock
image's frame-interrupt cost, for comparison with octabam on a unit."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-g1",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "LOFI AMF FIX") + ('BRAIN', 'STORE', 'KITS', 'MIDI SCENES', 'SCENES P2', 'PLOCKS P2', 'BATCH_BUGFIXES', 'EVENTS') + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
