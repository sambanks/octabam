from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="audiomidiout-usb",
    family="test",
    evidence=(Evidence(Level.EMULATOR,
        note="AUDIOMIDIOUT with USB MIDI TRACKS: one retrig chain"),),
    doc="AUDIOMIDIOUT with USB and USB MIDI TRACKS: the shared retrig operand chains both",
    modules=("AUDIOMIDIOUT", "STORE", "USB", "USB MIDI TRACKS", *stock.EFFECTS),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 0,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF",
              ("octabam.usb-midi-tracks", "SEND"): "NOTES+CC"},
)
