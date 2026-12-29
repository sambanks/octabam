"""Standard octabam with GRANULAR in place of the mutually exclusive OCTA303, WAVE CF and CX OSC."""
from dataclasses import replace

from remix import registry
from remix.schema import Evidence, Level

BASE = registry.remix("octabam")
_DROP = ("OCTA303", "WAVE CF", "CX OSC", "MACHINE ARP", "HOOKS", "MEMORY")
REMIX = replace(
    BASE,
    name="granular-octabam",
    family="test",
    modules=tuple(key for key in BASE.modules if key not in _DROP) + ("MACHINES", "GRANULAR"),
    settings={k: v for k, v in BASE.settings.items() if k[0] != "ilia.cxosc"},
    evidence=(
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_granular_port.py",
            note=(
                "14-case GRANULAR firmware subset, serialized initialization/boot, menus, USB "
                "enumeration/settings and counted DSP budget pass. MODULATION/SPECTRUM publication "
                "and isolated FX1 audio checked on both cores."
            ),
        ),
    ),
    doc="Standard octabam's utilities, stock and demand-loaded effects, with GRANULAR replacing OCTA303, WAVE CF and CX OSC.",
)
