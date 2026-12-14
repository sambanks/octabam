from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="machine-notes",
    image_name="MACH-NOTES",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_machine_notes",
        note="verify_machine_notes: mn_on / mn_off on each machine under the port"),),
    doc="MACHINE NOTES with OCTA303, WAVE CF and CX OSC: a note started and released on each machine's "
        "track from code, as a MIDI note would.",
    modules=("MACHINE NOTES", "STORE", "OCTA303", "WAVE CF", "CX OSC", "ATA WRITE GUARD", *stock.EFFECTS),
    fallback="NONE",
)
