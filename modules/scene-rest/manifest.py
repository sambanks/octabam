"""SCENE REST -- the crossfader's morph leaves out the parameters neither scene locks.

The frame builder mixes 30 parameters on each of eight tracks between scene A and scene B every frame, locked
or not. A parameter with no lock on either side gets its own value back. rest.s replaces the three loops (no
scene muted, A muted, B muted): it passes over the unlocked parameters and mixes the others as stock does. It
also replaces the copy a track's first trig makes when its Part has changed, which worked out the scene rows'
addresses for every byte. README.md says what it changes for a musician.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "scenerest"

MODULE = Module(
    name="scene-rest", key="SCENE REST", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="the morph's output against stock's on 512 random scene sets, on the port"),),
    doc="Parameters no scene locks skip the crossfader's maths: less ColdFire time every frame.",
    linked=(Linked(U, "modules/scene-rest/rest.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_scene_rest.py", remix_arg=False, venv=True, stage="image"),),
    detours=(
        Detour(0x4000ce42, H("286f003c266f0088"), U, "sr_morph", "the morph with neither scene muted", kind="jmp"),
        Detour(0x4000cc96, H("49f980000ed4"), U, "sr_bonly", "the morph with scene A muted", kind="jmp"),
        Detour(0x4000cd7a, H("286f003c266f0088"), U, "sr_aonly", "the morph with scene B muted", kind="jmp"),
        Detour(0x4000c0b4, H("263c000018b2"), U, "sr_part",
               "a track's first trig in a new Part: its values, setup and scene rows into the live records", kind="jmp"),
    ),
)
