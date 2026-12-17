"""Bound LED ownership, using the platform's explicit Override contract."""

from remix.schema import Linked, Override, Detour
from dataclasses import replace

PARTICIPANTS = (("BLACKPYRAMIDS_303", "LKS_BP"), ("CHORDS FACTORY", "LKS_CHORDS"))


def led_include(modules, remix=None):
    return "".join(
        ".set " + flag + "," + str(int(key in modules)) + "\n"
        for key, flag in PARTICIPANTS
    )


def bind_leds(modules, baseline):
    peers = [key for key, _ in PARTICIPANTS if key in modules]
    if not peers:
        return {
            "linked": baseline.linked,
            "detours": baseline.detours,
            "overrides": baseline.overrides,
        }
    hooks = tuple(
        replace(d, unit="lksledshared", symbol="lks_shared_leds")
        if d.site == 0x40044006
        else d
        for d in baseline.detours
    )
    names = baseline.symbol_refs
    extra = []
    overrides = [Override(0x40044006, key) for key in peers]
    if "CHORDS FACTORY" in modules:
        names = tuple(r for r in names if r.addr not in (0x400359FC, 0x40036048))
        extra = [
            Detour(
                0x400359FA,
                bytes.fromhex("2c3c400beb72"),
                "lksledshared",
                "lks_shared_list",
                "audio LOCKS names or MIDI CHORDS names",
            ),
            Detour(
                0x40036046,
                bytes.fromhex("41f9400beb72"),
                "lksledshared",
                "lks_shared_bar",
                "audio LOCKS title or MIDI CHORDS title",
            ),
        ]
        overrides += [Override(a, "CHORDS FACTORY") for a in (0x400359FA, 0x40036046)]
    return dict(
        linked=baseline.linked
        + (
            Linked(
                "lksledshared",
                "modules/locks/shared-leds.s",
                dram=True,
                include=led_include,
            ),
        ),
        detours=hooks + tuple(extra),
        symbol_refs=names,
        overrides=baseline.overrides + tuple(overrides),
    )
