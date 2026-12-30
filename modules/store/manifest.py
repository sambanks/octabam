"""STORE -- the stock sites where a project's side files are written, read,
copied and cleared, and where a Part is saved or cleared, owned once.

KITS (kits.work), PLOCKS P2 (p2lkNN.work), MIDI SCENES' storage and PERSISTENT BUFFERS (BUFFERS/RECn.wav) each need the same stock events: a load of
every bank, a masked bank load, a new project, the bank writer, the project
store and reload, the bank file copy, the bank to and from CS1, and the Part
Save and Part Clear. The ledger allows one detour on a site, so STORE holds
the detours and calls each client's handler at the event
(modules/store/store.s). A client names its handlers in CLIENTS below; a
client that is not in the remix is left out of the tables.
"""

import runpy
from pathlib import Path

from remix.schema import Category, Detour, Kind, Linked, Module, Evidence, Level

H = bytes.fromhex

# Events, in the order a table lists a client's handler. A handler is
# `<prefix>_st_<event>`; d0, d1, d2 carry the arguments store.s documents.
EVENTS = (
    "loadall_pre", "loadall_post", "loadmask_pre", "loadmask_post", "newproj",
    "bankw_pre", "bankw_post", "pstore_pre", "pstore_post", "preload_post",
    "bankcopy", "tocs1", "fromcs1", "partsaved", "partclear", "partreload", "partcopy", "partsnap", "partpaste",
)
# The events whose sites are detoured only with a client of theirs.
PART_EVENTS = ("partreload", "partcopy", "partsnap", "partpaste")

# (module key, symbol prefix, events handled). Table order is run order. A key may
# be a tuple of module keys: the client is in when all of them are.
# PAGES' locks: PAGES, EVENTS, STORE and one of its LOCKS clients (one key, from LOCKS).
PAGES_LOCKS = runpy.run_path(str(Path(__file__).parents[1] / "pages/manifest.py"))["LOCKS_KEY"]


def present(key, modules):
    """A registration's module key in the remix: a tuple needs each of its keys, a
    tuple nested in it any one of its (pages/manifest.py LOCKS_KEY)."""
    return all((any(m in modules for m in k) if isinstance(k, tuple) else k in modules)
               for k in (key if isinstance(key, tuple) else (key,)))


CLIENTS = (
    ("PLOCKS P2", "plk", ("loadall_pre", "loadmask_pre", "newproj", "bankw_pre",
                          "bankcopy", "tocs1", "fromcs1")),
    # Before KITS: a Kit's bus settings go over what auxbus.work gave its slot (kits.s bus_sync).
    ("AUX CONTROL", "ax", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post",
                           "pstore_pre", "pstore_post", "preload_post", "fromcs1", "partsaved", "partclear")),
    # arp.work: each Part's chords and arps (modules/machine-arp); no CS1 copy. Before KITS: a Kit takes them from its slot.
    ("MACHINE ARP", "ar", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post",
                           "pstore_pre", "pstore_post", "preload_post", "bankcopy", "partsaved",
                           "partclear", "partreload", "partcopy", "partsnap", "partpaste")),
    ("KITS", "kits", ("loadall_pre", "loadall_post", "loadmask_pre", "loadmask_post",
                      "newproj", "bankw_post", "pstore_pre", "pstore_post",
                      "preload_post", "partsaved", "partclear")),
    ("MIDI SCENES", "scn", ("loadall_pre", "loadall_post", "loadmask_pre", "loadmask_post", "newproj", "bankw_post",
                            "pstore_pre", "pstore_post", "preload_post", "tocs1",
                            "fromcs1", "partclear")),
    ("PERSISTENT BUFFERS", "pbf", ("loadall_post", "loadmask_post", "pstore_pre",
                               "preload_post")),
    ("MORPH", "mrp", ("loadall_post", "loadmask_post", "newproj", "bankw_post",
                      "pstore_pre", "pstore_post", "preload_post")),
    ("FREE LOOP", "fl", ("loadall_post", "loadmask_post", "newproj", "bankw_post",
                         "pstore_pre", "pstore_post", "preload_post")),
    ("SCALES", "sc", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post", "pstore_pre",
                      "pstore_post", "preload_post", "partclear")),
    ("CHORDS FACTORY", "ch", ("loadall_post", "loadmask_post", "newproj", "bankw_post",
                              "pstore_pre", "pstore_post", "preload_post")),
    ("DRUMMER", "dr", ("loadall_pre", "loadall_post", "loadmask_pre", "loadmask_post", "newproj", "bankw_post",
                       "pstore_pre", "pstore_post", "preload_post")),
    ("SEQ", "ef", ("loadall_post", "loadmask_post", "newproj", "bankw_post",
                           "pstore_pre", "pstore_post", "preload_post")),
    # PAGES' locks (pages/locks.c, PGLOCKS.WORK): present when PAGES links its locks
    # unit -- PAGES, EVENTS, STORE and a LOCKS client (pages/manifest.py LOCKS_KEY).
    (PAGES_LOCKS, "pg", ("loadall_pre", "loadall_post", "loadmask_post", "newproj", "bankw_post",
                         "pstore_pre", "pstore_post", "preload_post")),
    # No side file: partclear holds its per-track state and the partsaved that ends
    # the clear lets it go (stock Part Clear tail-jumps into Part Save).
    ("VARISPEED", "vs", ("partsaved", "partclear")),
    # No side file: a record in REMOTE's ring at each event (modules/remote).
    ("REMOTE", "rmt", ("loadall_post", "loadmask_post", "newproj", "bankw_post", "pstore_post", "preload_post")),
    # pmute.work and the current bank's copy in CS1 (modules/pattern-mute, sambanks/octabam#1143)
    ("PATTERN MUTE", "pm", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post", "pstore_pre",
                            "pstore_post", "preload_post", "tocs1", "fromcs1")),
    # No side file of STORE's (clypsNN.work is its own, beside the bank files): the banks as loaded,
    # Part save and the power-on restore retake its originals (modules/clyps). Last: it snapshots what
    # the other clients' handlers leave.
    # audiomidi.work: each pattern's MIDI OUT channel per audio track (modules/audiomidiout); no CS1 copy,
    # so fromcs1 has the power-up's masked load read the current bank from the file too
    ("AUDIOMIDIOUT", "amo", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post", "pstore_pre",
                             "pstore_post", "preload_post", "fromcs1")),
    # filler.work: each pattern's FILL track mask (modules/filler); no CS1 copy, as AUDIOMIDIOUT
    ("FILLER", "flr", ("loadall_pre", "loadmask_pre", "newproj", "bankw_post", "pstore_pre",
                      "pstore_post", "preload_post", "fromcs1")),
    ("LOCKS", "lks", ("loadall_post", "loadmask_post", "newproj", "bankw_post", "pstore_pre",
                      "pstore_post", "preload_post", "partsaved", "partclear")),
    ("CLYPS", "cl", ("loadmask_pre", "loadmask_post", "fromcs1", "partsaved")),
    # lfophs.work: PHS and SMT of every Part's LFOs (modules/lfo-phase-smooth); no CS1 copy
    ("LFO PHASE SMOOTH", "lps", ("loadall_post", "loadmask_post", "newproj", "bankw_post",
                                 "pstore_pre", "pstore_post", "preload_post", "bankcopy", "partsaved",
                                 "partclear", "partreload", "partcopy",
                                 "partsnap", "partpaste")),
)


def part_events(modules):
    return any(present(key, modules) and set(PART_EVENTS) & set(events) for key, _prefix, events in CLIENTS)


# A client's number in the refusal registry (store_refuse) and in ans_tab: only the
# clients that keep a side file (VARISPEED keeps none and has no entry).
CLIENT_IDS = {"PLOCKS P2": 0, "KITS": 1, "MIDI SCENES": 2, "PERSISTENT BUFFERS": 3, "MORPH": 4,
              "FREE LOOP": 5, "SCALES": 6, "CHORDS FACTORY": 7, "DRUMMER": 8, "SEQ": 9, PAGES_LOCKS: 10,
              "PATTERN MUTE": 11, "AUDIOMIDIOUT": 12, "FILLER": 13, "LOCKS": 14, "AUX CONTROL": 15,
              "LFO PHASE SMOOTH": 16, "MACHINE ARP": 17}
# Ids past the last one every remix carries: their name_tab, ans_tab and store_info_text
# entries are emitted only when the client is in the remix, so a remix without one is
# the same bytes as before the id existed. They must stay the highest ids.
TAIL_IDS = ("AUDIOMIDIOUT", "FILLER", "LOCKS", "AUX CONTROL", "LFO PHASE SMOOTH", "MACHINE ARP")


def _tails(modules):
    """The tail ids a remix's tables carry: up to the highest one present, a missing one below it as
    a zero entry (ids index the tables)."""
    have = [k for k in TAIL_IDS if present(k, modules)]
    return TAIL_IDS[:TAIL_IDS.index(have[-1]) + 1] if have else ()


def store_inc(modules, remix):
    amo = present("AUDIOMIDIOUT", modules)
    fil = present("FILLER", modules)
    aux = present("AUX CONTROL", modules)
    tails = _tails(modules)
    labels = {"AUDIOMIDIOUT": "nm_amo", "FILLER": "nm_fil", "LOCKS": "nm_lks", "AUX CONTROL": "nm_ax",
              "LFO PHASE SMOOTH": "nm_lps", "MACHINE ARP": "nm_ar"}
    out = ["ev_ctl:", "        .long   kits_level" if "KITS" in modules else "        .long   0",
           "cp_cbs:", "        .long   name_fp" if "COPY PROJECT" in modules else "        .long   0",
           "name_tab:", "        .long   nm_plk, nm_kits, nm_scn, nm_pbf, nm_mrp, nm_fl, nm_sc, nm_ch, nm_dr, nm_ef, nm_pg, nm_pm"
           + "".join(", " + (labels[k] if present(k, modules) else "0")
                     for k in tails),
           'nm_plk: .asciz "P2LK%02d.WORK"', 'nm_kits: .asciz "KITS.WORK"',
           'nm_scn: .asciz "SCENES.WORK"', 'nm_pbf: .asciz "BUFFERS/REC%d.WAV"',
           'nm_mrp: .asciz "MORPH.WORK"', 'nm_fl: .asciz "FREELOOP.WORK"',
           'nm_sc: .asciz "SCALES.WORK"', 'nm_ch: .asciz "CHORDS.WORK"',
           'nm_dr: .asciz "DRUMMER.WORK"', 'nm_ef: .asciz "EUCLID.WORK"', 'nm_pg: .asciz "PGLOCKS.WORK"',
           'nm_pm: .asciz "PMUTE.WORK"']
    if amo:
        out += ['nm_amo: .asciz "AUDIOMIDI.WORK"', "        .set    STORE_AMO, 1"]
    if fil:
        out += ['nm_fil: .asciz "FILLER.WORK"', "        .set    STORE_FIL, 1"]
    if present("LOCKS", modules):
        out += ['nm_lks: .asciz "LOCKS.WORK"', "        .set    STORE_LOCKS, 1"]
    if aux:
        out += ['nm_ax: .asciz "AUXBUS.WORK"', "        .set    STORE_AUX, 1"]
    if present("LFO PHASE SMOOTH", modules):
        out += ['nm_lps: .asciz "LFOPHS.WORK"', "        .set    STORE_LPS, 1"]
    if present("MACHINE ARP", modules):
        out += ['nm_ar: .asciz "ARP.WORK"', "        .set    STORE_ARP, 1"]
    if part_events(modules):
        out += ["        .set    STORE_PARTEV, 1"]
    for n, sym in ((1, "STORE_TAIL12"), (2, "STORE_TAIL13"), (3, "STORE_TAIL14"), (4, "STORE_TAIL15"), (5, "STORE_TAIL16")):
        if len(tails) > n:
            out += [f"        .set    {sym}, 1"]
    out += [".balign 2", "ans_tab:"]
    for key, _prefix, _events in sorted((c for c in CLIENTS if c[0] in CLIENT_IDS),
                                        key=lambda c: CLIENT_IDS[c[0]]):
        if key in TAIL_IDS and key not in tails:
            continue
        pre = {k: p for k, p, _e in CLIENTS}[key]
        out.append(f"        .long   {pre}_st_answer" if present(key, modules) else "        .long   0")
    for ev in EVENTS:
        if ev in PART_EVENTS and not part_events(modules):
            continue
        out.append(f"ev_{ev}:")
        for key, prefix, handled in CLIENTS:
            if present(key, modules) and ev in handled:
                out.append(f"        .long   {prefix}_st_{ev}")
        out.append("        .long   0")
    return "\n".join(out) + "\n"


MODULE = Module(
    name="store",
    key="STORE",
    kind=Kind.CF_PATCH,
    category=Category.PARTS, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="sambanks", date="2026-10-16",
        note="cursory testing on Sam's MKII (owner report, 16 Oct 2026)"),),
    doc="Platform: the stock save, load, copy, CS1 and Part sites STORE clients share.",
    linked=(Linked("store", "modules/store/store.s", dram=True, include=store_inc),),
    detours=(
        Detour(0x40090504, H("4feffeb848d77cfc"), "store", "store_loadall",
               "a load of every bank", pad_to=8),
        Detour(0x400905D4, H("4feffeb848d77cfc"), "store", "store_loadmask",
               "a masked bank load (LOAD PROJECT, the power-up, reloads)", pad_to=8),
        Detour(0x400909D8, H("2f0a42a74eb94000fd34"), "store", "store_newproj",
               "a new, empty project", pad_to=10),
        Detour(0x400917C8, H("4e56febc48d73cfc"), "store", "store_bankw",
               "the bank writer: after the banks", pad_to=8),
        Detour(0x400918AA, H("45f9400e21e0"), "store", "store_bankw_mid",
               "inside the bank writer, after the project directory is made and before "
               "the first bankNN.work", kind="jmp", pad_to=6),
        Detour(0x4008EE74, H("4e56fdd048d73cfc"), "store", "store_pstore",
               "the project store (.work -> .strd)", pad_to=8),
        Detour(0x4008F180, H("4e56fdd048d73cfc"), "store", "store_preload",
               "the project reload (.strd -> .work)", pad_to=8),
        Detour(0x4008EE42, H("4eb940016388"), "store", "store_fcopy",
               "bank store's .work -> .strd copy", kind="jsr"),
        Detour(0x4008F14E, H("4eb940016388"), "store", "store_fcopy",
               "bank reload's .strd -> .work copy", kind="jsr"),
        Detour(0x4008EF9A, H("2a3c40016388"), "store", "store_d5_ef9a",
               "project store: the copy each bank file goes through",
               kind="jmp", pad_to=6),
        Detour(0x4008F02E, H("2a3c40016388"), "store", "store_d5_f02e",
               "project store: the copy each bank file goes through",
               kind="jmp", pad_to=6),
        Detour(0x4008F2A6, H("2a3c40016388"), "store", "store_d5_f2a6",
               "project reload: the copy each bank file goes through",
               kind="jmp", pad_to=6),
        Detour(0x4008F33A, H("2a3c40016388"), "store", "store_d5_f33a",
               "project reload: the copy each bank file goes through",
               kind="jmp", pad_to=6),
        Detour(0x4000FAF0, H("2f0a2f022f3c0008ed80"), "store", "store_tocs1",
               "stock copies the current bank into CS1", kind="jmp", pad_to=10),
        Detour(0x40025808, H("4eb94000fbb4"), "store", "store_fromcs1",
               "power-up: the bank back from CS1", kind="jsr"),
        Detour(0x4004A9C4, H("4cd70c1c4fef00144e75"), "store", "store_partsaved",
               "the Part Save's tail", pad_to=10),
        Detour(0x4004A9D0, H("4feffff048d70c0c"), "store", "store_partclear",
               "the Part Clear's entry", pad_to=8),
        Detour(0x40061E00, H("4eb940031944"), "store", "store_ctl",
               "the encoder dispatch call: a refused file's prompt opens at an encoder turn, "
               "LEVEL scrolls it; else KITS' list scroll or stock's dispatch", kind="jsr"),
    ),
)


# Native Part access is selected independently of side-file clients.
from pathlib import Path
import runpy
_PARTS = runpy.run_path(str(Path(__file__).with_name('parts.py')))
_BASE = MODULE

_PART_DETOURS = (
    Detour(0x4004AB6A, H("203c0009b332"), "store", "store_partreload",
           "Part Reload, past its has-saved check and its copies", kind="jmp"),
    Detour(0x4002932C, H("487818b2202f0008"), "store", "store_partcopy", "Part Copy's entry", kind="jmp", pad_to=8),
    Detour(0x400292A0, H("202f000841ef0004"), "store", "store_partsnap",
           "the Part undo snapshot's entry", kind="jmp", pad_to=8),
    Detour(0x40029A84, H("207946c82456"), "store", "store_partpaste",
           "Part paste's store (a paste or an undo), after its copy", kind="jmp"),
)

def select(modules):
    extra = _PARTS['additions'](modules)
    return dict(linked=_BASE.linked + extra['linked'],
                detours=_BASE.detours + (_PART_DETOURS if part_events(modules) else ()) + extra['detours'],
                pokes=_BASE.pokes + extra['pokes'],
                claims=extra['claims'], gates=_BASE.gates + extra['gates'])

from dataclasses import replace
MODULE = replace(MODULE, select=select,
    proof_note=MODULE.proof_note + "; native Part access extension: hardware testing outstanding")
