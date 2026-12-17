"""Optional companion lifecycle callbacks. Empty selection emits no code."""

import re

CLIENTS = (("LOCKS", "lks"),)
EVENTS = ("save", "stage", "reload", "clone", "clip", "edit", "undo")


def client_inc(modules):
    lines = []
    active = [prefix for key, prefix in CLIENTS if key in modules]
    for prefix in active:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", prefix):
            raise ValueError("invalid KITS client prefix")
    for event in EVENTS:
        lines.append(".macro KITS_CLIENT_" + event.upper())
        for prefix in active:
            lines += [
                " lea -60(%sp),%sp",
                " movem.l %d0-%d7/%a0-%a6,(%sp)",
                *(
                    {
                        "save": [
                            " move.l %d3,%d0",
                            " moveq #0,%d1",
                            " move.b CUR_BANK,%d1",
                            " move.l %d4,%d2",
                        ],
                        "stage": [
                            " move.l %d6,%d0",
                            " move.l %d4,%d1",
                            " move.l %d3,%d2",
                        ],
                        "reload": [
                            " move.l %d5,%d0",
                            " move.l %d6,%d1",
                            " move.l %d7,%d2",
                        ],
                        "clone": [],
                        "clip": [" move.l %d1,%d0"],
                        "edit": [" move.l %d4,%d0", " move.l %d5,%d1"],
                        "undo": [" move.l KUNDO_K,%d0"],
                    }[event]
                ),
                " jsr " + prefix + "_kit_" + event,
                " movem.l (%sp),%d0-%d7/%a0-%a6",
                " lea 60(%sp),%sp",
            ]
        lines.append(".endm")
    lines += [".macro KITS_CLIENT_LOOKUP"]
    if active:
        lines += [
            " .text",
            ".global kits_companion_key",
            "kits_companion_key:",
            " move.l 4(%sp),%d0",
            " cmpi.l #16,%d0",
            " bcc 1f",
            " move.l 8(%sp),%d1",
            " cmpi.l #4,%d1",
            " bcc 1f",
            " tst.l READY",
            " beq 1f",
            " lsl.l #2,%d0",
            " add.l %d1,%d0",
            " lea KIMG+O_RESID,%a0",
            " mvzb (%a0,%d0.l),%d0",
            " rts",
            "1: moveq #-1,%d0",
            " rts",
        ]
    lines += [".endm"]
    return "\n".join(lines) + "\n"
