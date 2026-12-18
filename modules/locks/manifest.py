"""Sixteen playable audio parameter snapshots."""

from remix.schema import (
    Module,
    Kind,
    Category,
    Claims,
    DramRegion,
    Linked,
    Detour,
    TableGrow,
    Gate,
    SymbolRef,
    Poke,
    Keep,
)

H = bytes.fromhex
MODULE = Module(
    name="locks",
    key="LOCKS",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="bkkbrls-del2",
    author_url="https://github.com/bkkbrls-del2",
    doc="Audio LOCKS pads/edit/clipboard/native live recording with private working/saved/kit storage. Requires upstream KITS and STORE.",
    requires=("STORE", "KITS"),
    linked=tuple(
        Linked(label, "modules/locks/" + src, dram=True)
        for label, src in (
            ("locked1", "locks.s"),
            ("lkslink", "link.s"),
            ("lksstore", "storage.s"),
            ("lksadapt", "store-adapter.s"),
            ("lkskit", "kit-adapter.s"),
            ("lklive", "live-base.s"),
            ("lk_icons", "icons.s"),
        )
    ),
    detours=(
        Detour(
            0x4004E978,
            H("700123c0460d168c"),
            "locked1",
            "lk_cue_on",
            "CUE edits LOCKS without cue-level shift",
            pad_to=8,
        ),
        Detour(
            0x4004E968,
            H("42b9460d168c"),
            "locked1",
            "lk_cue_off",
            "CUE releases LOCKS edit",
        ),
    )
    + tuple(
        Detour(a, H(expected), unit, sym, note, pad_to=n)
        for a, expected, unit, sym, note, n in (
            (
                0x400501EA,
                "103c0005b0b9460d16f0",
                "locked1",
                "lk_keys",
                "LOCKS pads",
                10,
            ),
            (0x40044006, "2039460d16f06676", "locked1", "lk_leds", "LOCKS paint", 8),
            (0x40055008, "4fefffd048d77cfc", "locked1", "lk_enc", "LOCKS edit", 8),
            (
                0x4004E778,
                "226effe020690030",
                "locked1",
                "lk_dial_overlay",
                "LOCKS grey values",
                8,
            ),
            (
                0x40031734,
                "4feffff048d7041c",
                "locked1",
                "lk_locked_keys",
                "LOCKS clipboard",
                8,
            ),
            (
                0x400358CC,
                "2039460d16f026760ce8",
                "lk_icons",
                "lk_icon_track",
                "bounded mode icon",
                10,
            ),
            (
                0x4003CF84,
                "2039460d16f02f360ce8",
                "lk_icons",
                "lk_icon_grid",
                "bounded mode grid icon",
                10,
            ),
            (
                0x400625B8,
                "42b9460d1a50",
                "locked1",
                "lk_record_event",
                "synchronous live rec",
                6,
            ),
        )
    ),
    tables=(
        TableGrow(
            "LOCKS name",
            old=0x400BEB72,
            count=6,
            symbols=(("locked1", "lbl_locked"),),
            refs=((0x400359FC, 0x400BEB72), (0x40036048, 0x400BEB72)),
        ),
        TableGrow(
            "LOCKS icon",
            old=0x400BEB8A,
            count=6,
            symbols=(("locked1", "ico_locked"),),
            refs=((0x40035856, 0x400BEB8A), (0x40035A46, 0x400BEB8A)),
        ),
    ),
    symbol_refs=tuple(
        SymbolRef(a, 0x400A74A8, "locked1", "audio_ids_locked", "seven audio modes")
        for a in (0x40035A32, 0x40051F0A, 0x40051F7A)
    ),
    pokes=(Poke(0x4005872A, H("7006"), H("7007"), "seven audio modes"),),
    keeps=tuple(
        Keep(a - 2, H("b7fc400a74a8"), "native sixteen LED loop end")
        for a in (0x400351D8, 0x40035264, 0x40035336, 0x40035614, 0x4004A0F0)
    ),
)

import dataclasses

MODULE = dataclasses.replace(
    MODULE,
    linked=MODULE.linked
    + (
        Linked("lkmap", "modules/locks/midi-map.s", dram=True),
        Linked("lkmaphooks", "modules/locks/midi-map-hooks.s", dram=True),
    ),
    detours=MODULE.detours
    + (
        Detour(
            0x4000E018,
            H("4fefffd448d77cfc"),
            "lkmaphooks",
            "lkm_life_on",
            "separate internal note lifetime from incoming MIDI recording",
            pad_to=8,
        ),
        Detour(
            0x4000E34C,
            H("1a398000004b6700043e"),
            "lkmaphooks",
            "lkm_on_hook",
            "LOCKS mapped incoming note-on",
            pad_to=10,
        ),
        Detour(
            0x4000DB98,
            H("4fefffd448d77cfc"),
            "lkmaphooks",
            "lkm_off_hook",
            "LOCKS mapped incoming note-off",
            pad_to=8,
        ),
    ),
    symbol_refs=MODULE.symbol_refs
    + (
        SymbolRef(0x4007C16E, 0x400D0230, "locked1", "lk_map_names", "LOCKS map label"),
        SymbolRef(0x4007C162, 0x400D0248, "locked1", "lk_map_icons", "LOCKS map icon"),
    ),
    pokes=MODULE.pokes
    + (Poke(0x4007C3C8, H("48780006"), H("48780007"), "seven MIDI MAP choices"),),
)

MODULE = dataclasses.replace(
    MODULE,
    detours=MODULE.detours
    + (
        Detour(
            0x4007C390,
            H("711822c0b1fc8000006b"),
            "lkmaphooks",
            "lkm_menu_read",
            "MIDI map visible order only",
            pad_to=10,
        ),
        Detour(
            0x4007C2EE,
            H("41f980000062"),
            "lkmaphooks",
            "lkm_menu_write_up",
            "MIDI map preserve stored ids",
        ),
        Detour(
            0x4007C34A,
            H("41f980000062"),
            "lkmaphooks",
            "lkm_menu_write_down",
            "MIDI map preserve stored ids",
        ),
    ),
)

from pathlib import Path
import runpy

_COMPAT = runpy.run_path(str(Path(__file__).with_name("compat.py")))
MODULE = dataclasses.replace(
    MODULE,
    tables=(MODULE.tables[1],),
    symbol_refs=MODULE.symbol_refs
    + tuple(
        SymbolRef(a, 0x400BEB72, "locked1", "lks_mode_names", "LOCKS extended names")
        for a in (0x400359FC, 0x40036048)
    ),
)
MODULE = dataclasses.replace(
    MODULE,
    gates=(
        Gate("tools/verify/verify_locks_scopes.py", remix_arg=False),
        Gate("tools/verify/verify_locks_review.py", remix_arg=False),
        Gate("tools/verify/verify_locks_store_ids.py", remix_arg=False),
        Gate("tools/verify/verify_locks_storage.py", remix_arg=False),
        Gate(
            "tools/verify/verify_locks_shared_hooks.py",
            stage="image",
            venv=True,
            remix_arg=False,
        ),
        Gate("tools/verify/verify_locks_kit_clipboard.py", remix_arg=False),
        Gate(
            "tools/verify/verify_locks_dirty_start.py",
            stage="image",
            venv=True,
            remix_arg=False,
        ),
    ),
)
_BASE = MODULE


def select(modules):
    result = _COMPAT["bind_leds"](modules, _BASE)
    result["gates"] = _BASE.gates + (
        (
            Gate(
                "tools/verify/verify_locks_kit_callbacks.py",
                stage="image",
                venv=True,
                remix_arg=False,
            ),
        )
        if "KITS" in modules
        else ()
    )
    if "NEIGHBOR LINK" in modules:
        result["gates"] += (
            Gate(
                "tools/verify/verify_locks_link_record.py",
                stage="image",
                venv=True,
                remix_arg=False,
            ),
            Gate(
                "tools/verify/verify_locks_transport.py",
                stage="image",
                venv=True,
                remix_arg=False,
            ),
            Gate(
                "tools/verify/verify_locks_overlap.py",
                stage="image",
                venv=True,
                remix_arg=False,
            ),
        )
    return result


MODULE = dataclasses.replace(
    MODULE,
    select=select,
    doc="Sixteen audio parameter-lock pads with CUE editing, live recording and project/Part storage.",
)
