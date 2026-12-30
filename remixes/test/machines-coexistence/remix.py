"""machines-coexistence -- four MACHINES clients (grown mc_pb_table) beside GRANULAR, SCALE QUANTIZER and USB MIDI TRACKS."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="machines-coexistence",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_machines_coexistence",
        note="nine-row machine list with DRUMMER, WAVE, OCTA-303 and SAWWW on grown mc_pb_table in DRAM, "
             "chained FLEX/STATIC renderers, RETRIG and CHROMATIC pitch with GRANULAR, SCALE QUANTIZER and "
             "USB MIDI TRACKS, simultaneous multi-track audio and USB MIDI under the port "
             "(verify_machines_coexistence.py); not flashed"),),
    doc="DRUMMER, WAVE, OCTA-303 and SAWWW on MACHINES (grown mc_pb_table, nine rows) beside GRANULAR, "
        "SCALE QUANTIZER and USB MIDI TRACKS, with the stock effects but DJ EQ and LO-FI.",
    modules=("MACHINES", "DRUMMER", "WAVE CF", "OCTA303", "SAWWW",
             "GRANULAR", "SCALE QUANTIZER", "USB", "USB MIDI TRACKS",
             "STORE", "PAGES", "EVENTS",
             "FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER",
             "COMPRESSOR", "DELAY", "PLATE REV", "SPRING REV", "DARK REV"),
    fx1=("FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR"),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 0,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF",
              ("octabam.usb-midi-tracks", "SEND"): "NOTES+CC"},
)
