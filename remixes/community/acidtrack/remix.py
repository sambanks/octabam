"""acidtrack -- aCiDtRacK, MaMarko's live acid rig: two hybrid OCTA-303 tracks with dEVILish, a pedal and a compressor chain, MORPH and KITS."""
from remix.schema import Remix

REMIX = Remix(
    name="acidtrack",
    image_name="ACIDTRACK",
    family="mods",
    doc="aCiDtRacK (MaMarko): the hybrid OCTA-303 (OCTA303 SEAM: filter, FM, VCA, MUFF, DIST and output on the DSP, "
        "so two voices leave the ColdFire room) + dEVILish + DISTORX (BOSS SD-1, Pro Co RAT, Turbo RAT) + VCA160 "
        "(the dbx 160, side-chain KEY from any track through KEYBUS) + FET76 (the UREI 1176LN) + MODULATION + "
        "MORPH + KITS + TRACK PATTERNS + LOAD METER + USB audio out (MASTER) + DELAY REST, PART SRAM and FRAME "
        "GUARD (less ColdFire time a frame); DELAY, and VERBERATION in place "
        "of the stock reverbs (a Part saved with DARK REV opens on it in HALL mode).",
    modules=('OCTA303', 'OCTA303 SEAM', 'DEVILISH', 'MORPH', 'STORE', 'USB', 'BRAIN', 'MEMORY',
             'MODULATION', 'DELAY', 'VERBERATION', 'VERB PLATE', 'VERB ROOM', 'VERB HALL', 'VERB PARTS', 'DISTORX', 'VCA160', 'KEYBUS', 'FET76',
             'LOAD METER', 'TRACK PATTERNS', 'REC CS1 SKIP', 'RECORDER LOOP FIX', 'KITS', 'BATCH_BUGFIXES',
             'FRAME GUARD', 'PART SRAM', 'DELAY REST'),
    fx1=('MODULATION', 'DEVILISH', 'DISTORX', 'VCA160'),
    # the ids the author's saved projects use
    ids={"VCA160": 0x1b, "DISTORX": 0x06},
    # LOAD METER's DSP half in the gap below 0x37F00 (KEYBUS's words at X:0x37F60..0x37F6F)
    window=(("LOAD METER", 0x37DA3), ("LOAD METER:B", 0x37E50)),
    hidden=("VERB PLATE", "VERB ROOM", "VERB HALL"),
    fallback='NONE',
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 0,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 1,
              ("octabam.usb", "IN"): "OFF", ("octabam.usb", "MIDI"): 1},
)
