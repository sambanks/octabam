"""Per-Part controls for the independent bus engines."""
from remix.schema import Category, Detour, Gate, DspHook, DspSection, Evidence, Kind, Level, Linked, Module


def defaults(modules, remix):
    values = []
    for key in ("DELAY SERVER", "REVERB SERVER"):
        values.extend(p.default or 0 for p in modules[key].params)
    assert len(values) == 24
    # Per box, a bit per slot that is a select: the morph snaps those.
    masks = [sum(1 << i for i, p in enumerate(modules[key].params)
                 if p.count is not None and p.count < 128)
             for key in ("DELAY SERVER", "REVERB SERVER")]
    lines = [".macro AX_SELECTS", f".word {masks[0]:#x}, {masks[1]:#x}", ".endm",
             ".macro AUX_PART", ".byte " + ",".join(map(str, values)), ".space 8", ".endm",
             ".macro AX_DELAY_DEFAULTS"]
    for view in modules["DELAY SERVER"].mode_views:
        lines.extend([f"cmpi.l #{view.mode},%d2", "bne.s 1f"])
        for slot, value in view.defaults.items():
            lines.extend([f"moveq #{value},%d0", f"move.b %d0,{slot}(%a4)"])
        lines.extend(["rts", "1:"])
    return "\n".join(lines + [".endm", ""])


MODULE = Module(
    name="aux-control", key="AUX CONTROL", kind=Kind.HYBRID,
    category=Category.BUS, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR),),
    doc="Edit the bus engines in TEMPO, with scene locks and the crossfader; saved with each bank and Part.",
    requires=("AUX FRAME", "STORE", "TEMPO BUS"),
    linked=(Linked("auxctl", "modules/aux-control/control.s", dram=True, include=defaults),),
    detours=(Detour(0x4000D2E6, bytes.fromhex("207980003c10"), "auxctl", "aux_publish",
                    "level page: send one engine's controls", kind="jsr"),
             Detour(0x400274CC, bytes.fromhex("4fefffe848d700fc"), "auxctl", "ax_scene_copy",
                    "scene copy: its bus locks to the clipboard", pad_to=8),
             Detour(0x40027578, bytes.fromhex("7010b0b9460d0ffa"), "auxctl", "ax_scene_paste",
                    "scene paste: the clipboard's bus locks into the scene", pad_to=8),
             Detour(0x400275A0, bytes.fromhex("4fefffe848d700fc"), "auxctl", "ax_scene_snap",
                    "scene undo snapshot: the bus locks kept; before a clear, cleared", pad_to=8),
             Detour(0x4004AADA, bytes.fromhex("4878000871b9100b14cf"), "auxctl", "ax_part_reload",
                    "Part Reload, past its has-saved check: the bus controls and locks from their saved copy",
                    pad_to=10),
             Detour(0x400276EC, bytes.fromhex("42b9460c80f4"), "auxctl", "ax_scene_undo",
                    "scene undo, after stock restored the scene: its bus locks back"),),
    gates=(Gate("tools/verify/verify_aux_control.py", stage="image"),
           Gate("tools/verify/verify_aux_scenes.py", stage="image")),
    dsp=DspSection(asm="modules/aux-control/control.asm", priority=28, payloads=frozenset({"A"}),
                   hooks=(DspHook(0x2D5, (0x60F000, 0x000206), "aux_controls",
                                  "read controls from the current level page"),)),
)
