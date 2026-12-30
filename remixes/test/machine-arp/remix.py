"""MACHINE ARP beside the three machines it plays."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="machine-arp",
    image_name="MACHINE-ARP",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_machine_arp",
        note="verify_machine_arp: the arp on WAVE, CX OSC and OCTA-303 from the track's trigs"),),
    doc="MACHINE ARP beside the three machines it plays: an arpeggiator on WAVE, CX OSC and OCTA-303 tracks.",
    modules=("MACHINE ARP", "CHORDS FACTORY", "OCTA303", "CX OSC", "WAVE CF", "SCALES", "KITS", "MIDI SCENES", "BATCH_BUGFIXES", "STORE", "PAGES",
             "ATA WRITE GUARD",
             *stock.EFFECTS),
    fallback="NONE",
)
