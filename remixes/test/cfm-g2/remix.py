"""cfm-g2 -- cfm-min plus CC MAP, CC FEEDBACK, RECORDER LOOP FIX, BATCH_BUGFIXES, ERASE_EMPTY_TRIGLESS_LOCKS, QUANTIZE_LIVE_REC_TOGGLE: LOAD METER and USB alone with the stock effects (PHASER's words hold the meter): the stock
image's frame-interrupt cost, for comparison with octabam on a unit."""
from remix.schema import Evidence, Level, Remix
from remix import stock

DROPPED = ("PHASER",)

REMIX = Remix(
    name="cfm-g2",
    family="probes", evidence=(Evidence(Level.EMULATOR),),
    doc="LOAD METER + USB with the stock effects except PHASER.",
    modules=("USB", "LOAD METER", "LOFI AMF FIX") + ('CC MAP', 'CC FEEDBACK', 'RECORDER LOOP FIX', 'BATCH_BUGFIXES', 'ERASE_EMPTY_TRIGLESS_LOCKS', 'QUANTIZE_LIVE_REC_TOGGLE') + tuple(e for e in stock.EFFECTS if e not in DROPPED),
    fx1=tuple(e for e in stock.EFFECTS[:10] if e not in DROPPED),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 1, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF"},
)
