from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="audio-arp",
    image_name="AUDIO-ARP",
    family="mods",
    evidence=(Evidence(Level.EMULATOR, ref="verify_audio_arp",
        note="verify_audio_arp: a chord held on CHORDS FACTORY's keys arpeggiated on OCTA-303, CX OSC and WAVE"),),
    doc="AUDIO ARP beside the three machines and CHORDS FACTORY: a chord held on the trig keys in CHORDS, "
        "arpeggiated on an OCTA-303, CX OSC or WAVE track.",
    modules=("AUDIO ARP", "MACHINE NOTES", "CHORDS FACTORY", "OCTA303", "CX OSC", "WAVE CF", "STORE", "PAGES", "ATA WRITE GUARD",
             *stock.EFFECTS),
    fallback="NONE",
)
