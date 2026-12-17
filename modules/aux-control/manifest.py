"""Per-Part controls for the independent bus engines."""
from remix.schema import Category, Detour, DspHook, DspSection, Evidence, Kind, Level, Linked, Module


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
                    "level page: send one engine's controls", kind="jsr"),),
    dsp=DspSection(asm="modules/aux-control/control.asm", priority=28, payloads=frozenset({"A"}),
                   hooks=(DspHook(0x2D5, (0x60F000, 0x000206), "aux_controls",
                                  "read controls from the current level page"),)),
)
