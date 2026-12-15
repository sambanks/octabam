"""SAWWW alone: the super saw machine with the stock effects but DJ EQ (the curve bank it reads holds the voice's
tables) and LO-FI (its P words hold the voice)."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="sawww",
    family="mods", evidence=(Evidence(Level.EMULATOR, ref="verify_sawww_port",
        note="built; the ColdFire unit in cfsim (tools/supersaw/test_sawww_cf.py), the DSP voice in the dsp56300 "
             "emulator (tools/supersaw/ssawhost.cpp), a SAWWW track played by the sequencer under the port "
             "(verify_sawww_port.py); not flashed"),),
    doc="the SAWWW machine (a super saw: seven detuned saws a note, chords, on the DSP at the track's source) with "
        "the stock effects but DJ EQ and LO-FI.",
    modules=("SAWWW", "FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER",
             "COMPRESSOR", "DELAY", "PLATE REV", "SPRING REV", "DARK REV"),
    fx1=("FILTER", "EQUALIZER", "PHASER", "FLANGER", "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR"),
    fallback="NONE",
)
