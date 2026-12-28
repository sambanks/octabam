"""BUS PARTS -- a Part that hosted a bus engine on T1's or T5's FX2 opens with SEND there.

With AUX FRAME the engines run off the tracks, and an effect the remix lacks is dry. The two engines' ids belong to
that rule too, because another remix can give them to another effect; this module keeps the sends of the older bus
projects that hosted an engine on one.
"""
from remix.schema import Category, Detour, Evidence, Kind, Level, Linked, Module


def ids_inc(modules, remix):
    return "".join(f"        .set    {name}, {modules[key].menu.fx2_id}\n"
                   for name, key in (("ID_DELAY", "DELAY SERVER"), ("ID_VERB", "REVERB SERVER"), ("ID_SEND", "SEND")))


MODULE = Module(
    name="bus-parts", key="BUS PARTS", kind=Kind.CF_PATCH,
    category=Category.BUS, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR),),
    doc="A Part from an older bus project, with an engine hosted on T1's or T5's FX2, opens with SEND there at the same levels.",
    requires=("AUX FRAME", "DELAY SERVER", "REVERB SERVER", "SEND"),
    linked=(Linked("busparts", "modules/bus-parts/busparts.s", cpu="5475", include=ids_inc, dram=True),),
    detours=(
        Detour(0x40002320, bytes.fromhex("206f00644a280010"), "busparts", "bp_validate",
               "the Part validator's body (a bank's Parts at its load, KITS' library): an engine's host becomes SEND",
               pad_to=8, kind="jmp"),
    ),
)
