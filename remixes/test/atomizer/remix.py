"""AtoMizer resident, in the words of the three stock reverbs, beside the other eleven stock effects."""
from remix.schema import Evidence, Level, Remix
from remix import stock
REMIX = Remix(family="effects", evidence=(Evidence(Level.EMULATOR),),
              name="atomizer",
              doc="AtoMizer resident in the stock reverbs' words, beside the other stock effects.",
              modules=("USB", "ATOMIZER", "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER", "CHORUS",
                       "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI", "DELAY"),
              fx1=stock.FX1,
              fallback="NONE",
              settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 0,
                        ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
                        ("octabam.usb", "IN"): "OFF"})
