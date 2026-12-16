"""MASTERLESS PICKUP -- 8 independent Pickup machines that never overwrite Master Tempo.

Removes the Master/Slave loop-length lock and Pickup-to-Master tempo overwrite while
stamping every recorded Pickup slot with the current Master Tempo (TEMPOx24) so:
  - all 8 Pickup tracks can record and loop at completely different lengths,
  - Master Tempo (and MIDI Clock Receive) is never hijacked by Pickup recording or resume,
  - overdubbing never hits 'P%d DUB ABORTED' due to a guessed-BPM mismatch,
  - playback starts at exact 1.000x speed and per-track TSTR works cleanly if BPM changes later.

Controlled live via BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED (default: ON).
"""

from remix.schema import (Apply, Binary, Category, Detour, Evidence, Gate, Kind, Level,
                          Linked, Module, Scope, Setting, Store)

STORE_ID = "octabam.masterless-pickup"


def mp_inc(modules, remix):
    """remix.inc: get_on reads the ENABLED setting from BRAIN (or constant 1 without BRAIN)."""
    import sys, pathlib
    from remix import schema
    sys.path.insert(0, str(pathlib.Path(schema.__file__).resolve().parents[1]))
    from remix import brain
    mods = modules if isinstance(modules, dict) else {}
    get = brain.read_macro(remix, mods, STORE_ID, "ENABLED", "get_on").rstrip("\n")
    return "| remix.inc -- MASTERLESS PICKUP (modules/masterless-pickup/manifest.py)\n" + get + "\n"


MODULE = Module(
    name="masterless-pickup",
    key="MASTERLESS PICKUP",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="8thmyth",
    author_url="https://github.com/8thmyth",
    evidence=(
        Evidence(Level.EMULATOR, ref="verify_masterless_pickup",
                 note="8-Pickup independent audio-recording emulator suite + stock OFF control"),
        Evidence(Level.UNIT, unit="MKI", who="8thmyth", date="2026-12-16",
                 note="flashed on MKI inside octabam-verbs base (HERBPICKUP 86); Pickup recording and playback verified on hardware"),
    ),
    doc="8 independent Pickup machines with arbitrary loop lengths that never change Master Tempo. "
        "Toggle live via BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED.",
    linked=(Linked("mp", "modules/masterless-pickup/mp.s", dram=True, include=mp_inc),),
    store=Store(STORE_ID),
    settings=(Setting(1, "ENABLED", Binary(), default=1, scope=Scope.CARD, apply=Apply.LIVE,
                      doc="on: all 8 Pickup tracks record and loop at independent lengths without "
                          "changing Master Tempo; off: stock Octatrack Master/Slave Pickup behavior"),),
    detours=(
        Detour(0x40095f22, bytes.fromhex("0c8000007999"), "mp", "mp_rec_finish",
               "finish_recording_metadata: stamp Pickup slot->tempo = TEMPOx24 and skip tail jmp set_tempo"),
        Detour(0x4000527e, bytes.fromhex("4eb94009c708"), "mp", "mp_resume",
               "pickup_resume: skip jsr set_tempo"),
        Detour(0x4000f7c4, bytes.fromhex("2239400d7c4c"), "mp", "mp_play_start",
               "pickup playback start: never crown Master Pickup or snap Slave playhead"),
        Detour(0x400067f2, bytes.fromhex("23c1400d7c4c"), "mp", "mp_recrown",
               "pickup master re-crown: keep Master Pickup cleared (-1 / 0)"),
    ),
    requires=("STORE",),
    gates=(Gate("tools/verify/verify_masterless_pickup.py", venv=True, stage="image"),),
)
