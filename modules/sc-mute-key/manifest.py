"""SC MUTE KEY -- with its setting on, a muted KEY track stops keying SIDECHAIN_COMPRESSOR.

Stock mutes a track by cutting its level after the FX, and SIDECHAIN_COMPRESSOR taps
the key before them, so a muted kick keeps ducking. One detour at the frame builder's
call of the voice-record writer (`jsr 0x40004bd4` at `0x4000d0e4`) replays the call and
then, for every COMPRESSOR slot whose KEY track is silenced (muted, or cut by another
track's solo: stock's own rule), sets bit 7 of the KGN byte in that frame's voice record.
SIDECHAIN_COMPRESSOR's DSP reads a zero KEY GAIN for it and the key glides to silence (a
5 ms glide: -40 dB after about 23 ms). The setting is BRAIN's, live; off is stock's behaviour.
"""

from remix.schema import (Binary, Category, Detour, Evidence, Gate, Kind, Level, Linked, Module,
                          Scope, Setting, Store, Apply)

STORE_ID = "octabam.sc-mute-key"


def smk_inc(modules, remix):
    """remix.inc: get_on reads the setting; COMP_ID is COMPRESSOR's id in this remix."""
    import pathlib
    import sys
    from remix import schema
    sys.path.insert(0, str(pathlib.Path(schema.__file__).resolve().parents[1]))
    from remix import brain
    mods = modules if isinstance(modules, dict) else {}
    # BRAIN's live value, or without BRAIN the remix's value (default off) as a constant
    get = brain.read_macro(remix, mods, STORE_ID, "MUTE STOPS", "get_on").rstrip("\n")
    comp = mods["SIDECHAIN_COMPRESSOR"].menu.fx2_id if "SIDECHAIN_COMPRESSOR" in mods else 0x18
    return ("| remix.inc -- SC MUTE KEY (modules/sc-mute-key/manifest.py)\n" + get + "\n"
            f"        .equ    COMP_ID, 0x{comp:02x}\n")


MODULE = Module(
    name="sc-mute-key",
    key="SC MUTE KEY",
    kind=Kind.CF_PATCH,
    category=Category.TRACK, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_sc_mute_key.py"),),
    doc="With its BRAIN setting on, a muted (or soloed-out) KEY track stops keying SIDECHAIN_COMPRESSOR.",
    requires=("SIDECHAIN_COMPRESSOR",),
    linked=(Linked("scmutekey", "modules/sc-mute-key/scmutekey.s", cpu="5475", dram=True,
                   include=smk_inc),),
    detours=(Detour(0x4000D0E4, bytes.fromhex("4eb940004bd4"), "scmutekey", "smk_back",
                    "after the voice-record writer: silence the KEY of a muted track"),),
    store=Store(STORE_ID),
    settings=(Setting(1, "MUTE STOPS", Binary(), default=0, scope=Scope.CARD, apply=Apply.LIVE,
                      doc="on: a KEY track that is muted, or cut by another track's solo, stops keying "
                          "SIDECHAIN_COMPRESSOR (its key fades out, -40 dB in about 25 ms); off: stock, a muted "
                          "key keeps ducking"),),
    gates=(Gate("tools/verify/verify_sc_mute_key.py", remix_arg=False, venv=True, stage="image"),),
)
