"""stock effects with SIDECHAIN_COMPRESSOR in COMPRESSOR's row, SC MUTE KEY and BRAIN (its setting);
SPRING REV gives up its words for the DSP section, as in test/sidechain-compressor."""

from remix.schema import Evidence, Level, Remix
from remix import stock

REMIX = Remix(
    name="sc-mute-key",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_sc_mute_key"),),
    doc="SIDECHAIN_COMPRESSOR with SC MUTE KEY: BRAIN > SETTINGS > MUTE STOPS makes a muted KEY track stop keying.",
    modules=("BRAIN", "SC MUTE KEY",
             *stock.fx1_effects("COMPRESSOR", "LO-FI"), "SIDECHAIN_COMPRESSOR", "LO-FI",
             "DELAY", "PLATE REV", "DARK REV"),
    fallback="NONE",
)
