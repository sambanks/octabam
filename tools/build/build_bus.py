#!/usr/bin/env python3
"""THE build: a remix and the user's stock OS image -> out/mainos_bus.bin.

    REMIX=<name> [BUILD=nn] [XBUS=1 SPEC=1 DEV=1 ...] python3 tools/build/build_bus.py

Assembles every selected DSP module, places it in the donor region (the
three stock reverbs' P code, and any other stock effect on neither chooser)
of each payload, writes the FX2/FX1 choosers and the descriptor clones,
installs every ColdFire cave, detour, poke and table, links the DRAM units
into the platform runtime and appends it behind the loader with any other
payload, and prints a report every gate parses. `make bus` is XBUS=1
SPEC=1; `make check` runs the gates over it.

Module order in a payload is `DspSection.priority`; the report shows the
live word count per module and the region's FREE. The records are
contiguous in loaded P memory but separated by headers in the file, so a
stream spanning them is split per record on the way in; contiguity is
asserted, not assumed.

Payload A's half of the 64K shared window is 0x30000-0x37FFF and payload
B's 0x38000-0x3FFFF, so `_sub` rewrites the literal `$30000` to
PP[tag]["ybase"] in a module's source text before assembling. It is a
blanket string replace over the whole source, comments included, applied
under XBUS to SEND and REVERB SERVER as well as DELAY SERVER: a
shared-window address that must not move on payload B is spelled as an
offset from a register-held base, never as `$30000`, and the count of that
literal is censused.
"""
import dataclasses, hashlib, json, os, pathlib, re, subprocess, sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
from dsp_modmap import BASE, IMG, PAYLOADS, modules  # noqa: E402
from remix import registry as remix_registry  # noqa: E402
from remix.schema import (DEFAULT_HARVEST, NO_FALLBACK, Linked, YBase, enable_words)
from remix.state import fx1_hazard  # noqa: E402
from remix import stock as stock_mod  # noqa: E402
from remix import brain as brain_mod, keep as keep_mod  # noqa: E402
from remix import arena, platform_build  # noqa: E402
import label_fmt  # noqa: E402
from norep import refuse_rep  # noqa: E402
from nolabelprefix import refuse_label_prefix  # noqa: E402
import mode_names  # noqa: E402
import wide_dial  # noqa: E402
from remix import dsp_ranges, ledger  # noqa: E402
from remix import ybase as ybase_lit  # noqa: E402
import idspace  # noqa: E402

OUT = pathlib.Path("out/mainos_bus.bin")
DIS = pathlib.Path("vendor/dsp56300/build/source/dsp_host/dsp_asm")
DISASM = pathlib.Path("vendor/dsp56300/build/source/disassemble/dsp56kDisassemble")

# ---- ColdFire menu tables (task 11, tools/build/build_menu.py, reproduced here) --
FX2_IDS = 0x400d5fdc
_STOCK_FX2_IDS = FX2_IDS
# ---- FX1's OWN descriptor tables ------------------------------------------
# The DSP dispatch is ONE table shared by both menus, but the descriptors are
# not: FX1 resolves its own. So a module replacing a stock effect runs from
# FX1 the moment it takes the id, while FX1's PAGE would still draw the stock
# effect's knob names unless these two are repointed as well -- the "a slot
# can draw a knob and publish nothing" family, in reverse.
#
# For a REPLACEMENT both writes are IN PLACE, because the effect is already
# on FX1: there is no list to grow and no cave to relocate into. (That is
# what tools/build/build_fx1.py's experiment needed, because it ADDS entries --
# the list ends at 0x400d608c and the FX2 list starts at 0x400d6090.)
FX1_IDS = 0x400d5f58        # id-indexed, 32 slots; NONE for an FX2-only effect
FX1_LIST = 0x400d6060       # the chooser list FX1 scrolls, NUL-terminated
FX1_NONE = 0x400d4618       # the descriptor every unused id points at
# FX1's OWN cursor-position table, the exact analogue of ID2POS below, found
# by reading the four tables in address order: FX1_LIST (11
# entries) at 0x400d6060, FX2_LIST (15) at 0x400d6090, then two 32-entry
# id->row tables back to back. It is FX1's because its FX2-only ids are all
# zero -- DELAY (0x08) and the three reverbs (0x14-0x16) -- where ID2POS
# gives them rows 0x0b and 0x0c-0x0e. tools/build/build_fx1.py's experiment never
# wrote it, which is a real gap: without it a project that has one of our
# effects stored on FX1 opens the chooser with the cursor on row 0.
FX1_ID2POS = 0x400d60d0
# The `lea.l FX1_LIST,aN` sites, the FX1 counterparts of LIST_REFS. Measured
# by tools/build/build_fx1.py, which repoints exactly these three.
FX1_LIST_REFS = [0x40037990, 0x40052706, 0x40059bd2]
# FX1's viewport literal, the analogue of ROWCOUNT_AT below. Located 3 Sep
# 2026: FX1's setup code is BYTE-IDENTICAL to FX2's apart from the list
# address, and this sits at the identical offset (+0x14) from FX1's own list
# reference, as `pea (0x7).w` = 4878 0007. It is what makes an FX1 list
# SHORTER than stock's eleven safe.
FX1_ROWCOUNT_INSN = 0x40059be4
FX1_ROWCOUNT_AT = 0x40059be6
FX2_LIST = 0x400d6090
ID2POS = 0x400d6150
LIST_REFS = [0x400375f4, 0x40052496, 0x40059a42]
DESC_LEN = 0x192
NEW_LIST = 0x400d6b00
# The other unclaimed zero run docs/firmware/MAINMENU.md section 5 names -- 2,064 bytes
# at 0x400d24d0. The menu shortcut cave is pinned at its start; label
# formatters overflow into it when the clone window is full (the character
# station's BUS-mode renames tipped the rig over by 56 bytes).
OVERFLOW_RUN = 0x400d24d0
OVERFLOW_RUN_END = 0x400d2ce0
SAFE_CAVE_CEIL = 0x400d8000
CLONE_BASE = 0x400d6b20
CLONE_STRIDE = 0x1a0
# NEW_LIST holds SEVEN rows plus its terminator before it runs into the
# first clone. A remix that keeps stock effects in the chooser
# can have more, so a longer list goes at the tail of the stock zero run
# instead -- 0x400d7bbc..0x400d7c3c, 32 entries -- and the clones and caves
# must stay below it. A list of seven or fewer stays at NEW_LIST, so every
# image that could be built before is byte-identical (refhash).
LONG_LIST = 0x400d7bbc
ZERO_RUN_END = 0x400d7c3c
# The chooser draws this many rows and scrolls a longer list, as stock does
# with its fifteen. A shorter list shrinks the viewport to match (below);
# a longer one must NOT grow it past the screen.
CHOOSER_ROWS = 7


# The chooser's viewport height: FUN_4005996c pushes a literal 7 to
# FUN_4007ec60, which stores it as the number of rows FUN_40037590's draw loop
# iterates -- independently of the real list length. With a short list the
# extra rows read past the terminator and render raw memory as text (the
# "bunch of symbols" of hardware test 1). Patching the immediate to match the
# real list is the clean fix; it sits inside the FX2-specific setup function,
# so FX1's menu is unaffected. `pea (0x7).w` = 4878 0007 at 0x40059a54.
ROWCOUNT_AT = 0x40059a56        # the 16-bit immediate itself
ROWCOUNT_INSN = 0x40059a54
NONE_ID = 0x00                  # a fresh part's FX2 id -- aliased to SEND below

# WHICH MODULES THIS IMAGE CARRIES. REMIX=<name> selects remixes/<name>.py;
# bus is the plain two-server selection and the one every refactor proves
# itself against (scripts/refhash.sh); there is no default. A module with no menu entry (a ColdFire patch) takes no chooser row,
# so ORDER is the menu modules alone, in the remix's declared order.
REMIX = remix_registry.remix(os.environ.get("REMIX"))
# 32: stock's id space; 64: tools/build/idspace.py converts the finished image. A 64-id
# build writes its id tables to a virtual window (idspace.VIRT) and the DSP dispatch
# entries at idspace.PROC_OFF + id instead of 32 + id.
ID_SPACE = REMIX.id_space
PROC_OFF = idspace.PROC_OFF if ID_SPACE == 64 else 32
if ID_SPACE == 64:
    FX2_IDS = idspace.V_FX2_IDS
    ID2POS = idspace.V_ID2POS
# Every module, the selected ones bound to the remix's build-time settings
# (schema.Module.bind): the build reads a module's code from here only.
_BOUND = remix_registry.bound(REMIX)
# EFFECT CODE IN THE SHARED WINDOW (schema.Remix.window): {module key: P address}. The
# module is assembled once at that address, written as a record of payload A's upload,
# and both payloads' dispatch entries for its id point at it.
WINDOW = dict(REMIX.window)
WINDOW_KEYS = {_k.removesuffix(":B") for _k in WINDOW}   # modules with window code; "KEY:B" is payload B's own copy
DEMAND = {_dk: _i for _i, _dk in enumerate(REMIX.window_demand)}      # key -> index k
HOMES = {}                                                              # key -> the addresses of its other homes (Remix.window_homes)
for _hk, _ha in REMIX.window_homes:
    HOMES.setdefault(_hk, []).append(_ha)
DL_ENTRY, DL_STRIDE = 0x33DA3, 8         # effect k's entry is x:$33da3 + 8 k (modules/dlcopy/dlcopy.asm)
DL_BOUND = 0xB0A5ED                      # the entry's +0 while the code is resident (dlcopy.asm, dlstub.asm, dlwrap.asm)
DL_SLOTS = max(4, len(DEMAND))          # entries the reverb guard checks: 4 as before, more when the remix has more
if DEMAND and DL_ENTRY + DL_STRIDE * len(DEMAND) > WINDOW.get("DLCOPY", 0x33DC3):
    sys.exit(f"Remix.window_demand: {len(DEMAND)} effects; their entries end at x:${DL_ENTRY + DL_STRIDE * len(DEMAND):x}, "
             f"past DLCOPY at P:0x{WINDOW.get('DLCOPY', 0x33DC3):05x}: move DLCOPY (Remix.window) up {DL_STRIDE} words an effect")
for _dk in DEMAND:
    if _dk not in WINDOW:
        sys.exit(f"Remix.window_demand names {_dk!r}, which Remix.window does not place")
GUARD = list(REMIX.window_guard)
for _gk in GUARD:
    if _gk not in stock_mod.SLOT_EXTENT or _gk not in REMIX.modules:
        sys.exit(f"Remix.window_guard names {_gk!r}, which is not a stock buffered reverb the remix carries")
if (DEMAND or GUARD) and not 0x30000 <= REMIX.window_loader < 0x40000:
    sys.exit("Remix.window_demand / window_guard need Remix.window_loader: a P address in the shared window")
for _wk, _wa in WINDOW.items():
    if _wk.removesuffix(":B") not in REMIX.modules:
        sys.exit(f"Remix.window names {_wk!r}, which the remix does not carry")
    if not 0x30000 <= _wa < 0x40000:
        sys.exit(f"Remix.window: {_wk} at P:0x{_wa:05x} is outside the shared window "
                 f"P:0x30000..0x3ffff")
for _v in ("NOTEMPO", "TEMPOCAVE"):
    if os.environ.get(_v):
        sys.exit(f"{_v} is TEMPO SYNC's CAVE setting since 11 Oct 2026: "
                 f"REMIX=test/bus-notempo or test/bus-tempo-replay, or "
                 f"settings={{('octabam.tempo-sync', 'CAVE'): Pin('OFF' | 'REPLAY')}} in a remix")
# TEMPO SYNC's CAVE diagnostic (ON when the remix does not carry it)
TEMPO_CAVE_MODE = _BOUND["TEMPO SYNC"].build_values.get("CAVE", "ON") \
    if "TEMPO SYNC" in REMIX.modules else "ON"


def remix_modules():
    return _BOUND


ORDER = [k for k in REMIX.modules
         if remix_modules()[k].menu is not None]
# A HIDDEN module (schema.Remix.hidden) is placed, dispatched and cloned but
# takes no chooser row: it reaches a track through the project's stored id,
# never through the panel. ORDER is what the chooser lists; CARRIED is what
# gets a clone, code and a dispatch entry. CARRIED keeps the order of
# `modules`, which decides placement; ORDER is the panel's, Remix.fx2 when
# the remix sets one (registry.fx2_order), so reordering the chooser moves
# no code.
CARRIED = ORDER
HIDDEN = [k for k in CARRIED if k in REMIX.hidden]
ORDER = remix_registry.fx2_order(REMIX, remix_modules())
# THE FIRMWARE'S OWN NONE AS THE FALLBACK, for a remix with no bus (see
# schema.NO_FALLBACK, which is also what refuses it beside a bus
# participant). Unimplemented ids -- and id 0, a fresh part's -- then resolve
# to stock's NONE descriptor and to the payload's null stub, instead of to a
# module of ours that has to be listed and placed. The one thing it costs is
# a chooser row, restored at position 0 where a stock unit has it.
NO_FB = REMIX.fallback == NO_FALLBACK

BUILD_TAG = os.environ.get("BUILD", "79").encode()
# Two characters: `Modulation` + the tag fills the 12 the field holds.
# Past image 99 the first character is a letter: A0 = 100, A1 .. A9, B0 = 110.
if not (BUILD_TAG.isalnum() and BUILD_TAG.isascii() and 1 <= len(BUILD_TAG) <= 2):
    sys.exit(f"BUILD={BUILD_TAG.decode()!r}: the tag is appended to a 13-byte "
             f"name field, so it is one or two letters or digits (A0 = image 100)")
# The tag on the names that ask for it (MenuEntry.build_tag): this remix's
# Remix.name_tag, or any build run with NAMETAG=1 (registry.name_tag). The
# diagnostic names below keep BUILD_TAG itself: they say which debug image
# is running.
NAME_TAG = BUILD_TAG if remix_registry.name_tag(REMIX) else b""

# ---- the module tables, derived from modules/*/manifest.py ------------------
# One statement per fact, living in the module that owns it. These dicts keep
# their old shapes because the writers below are unchanged: what moved is
# where the data lives, not what it says.
#
# Ids are 0x06/0x07/0x09 rather than 0x01/0x02/0x03 because the first hardware
# test used the latter and got correct chooser names with dead knobs and
# garbage audio: 0x00-0x03 are the four values stock has always treated as
# bare synonyms for "no effect". 0x06 is the exact id tools/build/build_dspprobe.py
# proved runs custom DSP code on real hardware. schema.py enforces the range.
_MODS = remix_modules()
_SEL = [_MODS[k] for k in CARRIED]
# A STOCK row (tools/remix/stock.py) gets no clone, no code and no words:
# its descriptor and dispatch are where stock put them. The build writes
# its list row and cursor position and nothing else, so everything derived
# below that feeds a clone or a placement is over the CLONED modules only.
_CLONED = [m for m in _SEL if not m.is_stock]
CLONED_ORDER = [m.key for m in _CLONED]
STOCK_ROWS = [m.key for m in _SEL if m.is_stock]

DESC_DONORS = {m.key: m.menu.donor_desc for m in _CLONED}
NEW_IDS = {m.key: m.menu.fx2_id for m in _SEL}
ABBR = {m.key: m.menu.abbr for m in _CLONED}
FULLNAME = {m.key: m.menu.fullname + (NAME_TAG if m.menu.build_tag else b"")
            for m in _CLONED}
# A name of None means "leave the donor's", which is a different thing from
# b"" (blank the slot). Both are in use: SEND blanks ten of FILTER's names.
# A HIDDEN module's twelve names are blanked (b"" -- not None, which would
# leave the donor's), so its track page draws no knobs. Counts, defaults and
# enable bits are untouched, which is what keeps the parameter writer and the
# frame builder working for the menu screen that edits it.
# ⚠️ NOT EVERY HIDDEN MODULE GETS BLANK NAMES. One descriptor serves BOTH
# menus, so blanking a module that is also on the FX1 chooser would empty its
# FX1 page too. A hidden module on FX1 loses its FX2 row and keeps its names;
# only a hidden module that is nowhere on FX1 is drawn empty.
BLANKED = [k for k in HIDDEN if k in REMIX.blanked]   # schema.Remix.blanked


def _clone_sym(key: str) -> str:
    """A descriptor clone's build export (CLONE_SPECTRUM for SPECTRUM)."""
    return "CLONE_" + re.sub(r"\W", "_", key)
# A host_slots module's page draws its first n slots, under their names.
HOST_SLOTS = {k: n for k, n in REMIX.host_slots if k in HIDDEN}
# a stock `rts` (the tail of the TEMPO window's FUNC-release handler,
# 0x400568e4): a widget that draws nothing
NO_WIDGET = 0x4005692e
RENAMES = {m.key: ([(i, b"") for i in range(12)] if m.key in BLANKED else
                   [(i, m.params[i].name if i < HOST_SLOTS[m.key] else b"")
                    for i in range(12)]
                   if m.key in HOST_SLOTS else
                   [(i, p.name) for i, p in enumerate(m.params)
                    if p.name is not None]) for m in _CLONED}
# Explicit per-knob defaults -- NOT the donor's, which are sized for a
# different algorithm on that slot. DARK REV's MIX default is 0 (a freshly
# selected reverb would be silent) and SPRING's TONE-slot default is 0 (our
# darkest setting); both look exactly like "the effect does nothing".
DEFAULTS = {m.key: [(i, p.default) for i, p in enumerate(m.params)
                    if p.default is not None] for m in _CLONED}
# The enable bitmap. A slot missing here is unreachable on hardware no matter
# how completely it is named, defaulted, counted and implemented -- and the
# inverse of the trap that a slot can draw a knob and publish nothing. Both
# have shipped.
ACTIVE_PARAMS = {m.key: m.active_params for m in _CLONED}
LINKED_PARAMS = {m.key: m.linked_params for m in _CLONED}
# a host page draws its first n slots only, so a link element on a later slot
# would be drawn alone between two blank spots
for _k, _n in HOST_SLOTS.items():
    LINKED_PARAMS[_k] = tuple(i for i in LINKED_PARAMS[_k] if i < _n)
# Value counts. Page 2 pairs a knob field and a companion field per word (any
# count on either -- stock puts selects on even slots and knobs on odd; see
# docs/firmware/MAINMENU.md 9e). Historically "three knobs and three selects": the knob fields take
# 128, the companion byte fields take a small step count. Setting a companion
# to 128 does not make it continuous -- it stays a select and reads as a
# near-boolean, which is what hardware showed.
PAGE2_COUNTS = {m.key: {i: p.count for i, p in enumerate(m.params)
                        if p.count is not None} for m in _CLONED}
# Membership here also GATES the all-slots formatter reset below: a module
# with no stepped slot keeps its donor's formatters on every slot it does not
# declare, which is what SEND wants (FILTER's plain-numeric zeros,
# hardware-confirmed). A slot declared Formatter.PLAIN is zeroed either way.
STEPPED_SLOTS = {m.key: m.stepped_slots for m in _CLONED if m.stepped_slots}
BIPOLAR_SLOTS = {m.key: m.bipolar_slots for m in _CLONED if m.bipolar_slots}
PLAIN_SLOTS = {m.key: m.plain_slots for m in _CLONED if m.plain_slots}
_DEF_ASM = {m.key: m.dsp.asm for m in _CLONED if m.dsp is not None}   # a MenuEntry.dsp_of row has none
# DSP code reached from STOCK code rather than a chooser row
# (schema.DspSection.hooks with no MenuEntry): placed like an effect, on
# the payloads it names, with no dispatch entry. USB's audio-in RX inject.
HOOKED = [k for k in REMIX.modules
          if _MODS[k].dsp is not None and _MODS[k].menu is None]
for _k in HOOKED:
    _DEF_ASM[_k] = _MODS[_k].dsp.asm
# A replacement that keeps the stock effect's own DSP (MenuEntry.stock_dsp):
# cloned like any menu module, its section placed like a HOOKED one -- on
# its payloads, with no dispatch entry.
STOCK_DSP = [k for k in CARRIED if _MODS[k].menu.stock_dsp]
if REMIX.fallback in STOCK_DSP:
    sys.exit(f"fallback={REMIX.fallback!r} keeps stock's dispatch entry "
             f"(MenuEntry.stock_dsp), so it has no entry points to alias id 0 to")


def _harvest_listed():
    """The stock effects this remix lists, which keep their DSP code: the
    modules plus FX1's chooser (every stock FX1 effect when the remix names
    none). The DSP pass derives the donor region from it."""
    return set(REMIX.modules) | set(
        REMIX.fx1 or [k for k in stock_mod.p_spans("A")
                      if _MODS[k].menu.fx2_id in stock_mod.fx1_ids()])


# THE TAIL (schema.DspSection.tail): {payload: [module keys]} placed above
# the payload's code in a load record of their own, which happens only
# where nothing is harvested -- the case that refused to build before, so
# no remix that built then moves a byte. DEV always harvests CHORUS.
# Filled by _tail_plan() once DEV is known; TAIL_REGION names each
# payload's DRAM region for the pre-boot copy (unpacked, then packed).
TAIL_REGION = "dsp_tail_%s"
TAIL_SLACK = 0x1000         # bytes over the payload's length, each half of the region
WINDOW_SLACK = 0x9000       # the same where Remix.window adds records to payload A: 12,288 words, the window's free ground and then some


def _tail_plan():
    if DEV or stock_mod.region_of(stock_mod.harvested(_harvest_listed())):
        return {}
    plan = {}
    for _k in CARRIED + HOOKED:
        _d = _MODS[_k].dsp
        if _d is not None and _d.tail:
            for _tag in sorted(_d.payloads):
                plan.setdefault(_tag, []).append(_k)
    return plan


# ---- P-relative field offsets (PARAM_PAGES.md section 5b) ------------------
# The record's canonical base is P = E + 0x38 and it is 0x192 bytes long
# MEASURED FROM P, so section 2's E-relative table is 0x38 high throughout.
P_ID_BYTE, P_ABBR, P_FULLNAME = 0x03, 0x04, 0x09
P_PARAM_NAMES, P_DEFAULTS = 0x16, 0x5e
# per-parameter enable bitmap, one nibble each, bit 0 = "draw this knob".
# P+0x18e = params 0..7 (low nibble = param 0), P+0x18a = params 8..11.
# Copying from E instead of P loses these (they sit in the record's last
# 0x38 bytes) and every knob silently disappears -- the bug the first two
# hardware flashes shipped. See BUS.md's "Hardware test 1/2" section.
P_PENABLE_LO, P_PENABLE_HI = 0x18e, 0x18a




# ---- PROBE MODE (PROBE=1): swap BusVerb for dsp/page2_probe.asm and expose
# all six page-2 display slots, to measure display-slot -> r6-offset directly.
# Temporary diagnostic; the normal build is unaffected.
#
# Slots 9 and 11 inherit DARK's value COUNT of 2 (booleans, 0/1) -- and a knob
# that maxes at 1 can never cross the probe's >64 threshold, so they read as
# "does nothing" whether or not they are wired. Force every page-2 slot to a
# full 0..127 range so all six are actually sweepable.
#
# ⚠️ AT MODULE LEVEL DELIBERATELY. This sat INSIDE the TPROBE block below,
# where it was defined for the one mode that never reads it and undefined for
# the mode that does -- so PROBE=1 died on a NameError at the point of use,
# in every combination, for as long as anyone can tell. Only the PROBE arm
# applies these counts; keeping the table unconditional is what stops the
# definition and the use drifting into different branches again.
PROBE_COUNTS = {6: 128, 7: 3, 8: 128, 9: 3, 10: 128, 11: 3}

# True when the reverb's engine has been swapped for a diagnostic. Read below
# where the bus relocation is applied: a probe is not a bus client, so it is
# exempt from a check that exists to catch a real server reading the wrong
# memory.
_REVERB_IS_PROBE = any(os.environ.get(v) == "1"
                       for v in ("PROBE", "XPROBE", "TPROBE"))

if os.environ.get("PROBE") == "1" or os.environ.get("XPROBE") == "1":
    FULLNAME["REVERB SERVER"] = b"X MEM PROBE" if os.environ.get("XPROBE") == "1" else b"P2 PROBE"
if os.environ.get("TPROBE") == "1":
    FULLNAME["REVERB SERVER"] = b"TEMPO PROBE"    # streams the 0x30000 staging
                                                  # block; see dsp/tempoprobe.asm
    ABBR["REVERB SERVER"] = b"PROB"
    ACTIVE_PARAMS["REVERB SERVER"] = [6, 7, 8, 9, 10, 11]   # page 2 only
    RENAMES["REVERB SERVER"] = [(i, b"") for i in range(6)] + \
                              [(i, f"P{i}".encode()) for i in range(6, 12)]
    DEFAULTS["REVERB SERVER"] = [(i, 0) for i in range(6, 12)]

# ---- BURN MODE (BURN=1): swap BusVerb for dsp/burn_probe.asm, the same
# engine plus a knob-swept cycle burn on p3. Measures the per-DSP cycle
# ceiling, which has never actually been measured -- 1080 is a figure that was
# SURVIVED (REVERB_LOG.md, stageprobe5), not a wall anyone found. The knob is
# renamed BURN so the panel cannot be misread as a working LO control; its
# filter is bypassed in the asm. Everything else about the build is normal, on
# purpose: the number is only meaningful if the engine under it is the real one.
# ---- XBUS MODE (XBUS=1): the CROSS-CORE BUS test ---------------------------
# The bus accumulators move from core-private Y:0x900 into the shared window,
# and housekeeping is gated to payload A. Names say so on the panel, because
# this build's BusVerb is NOT the shipping one and BusDelay is a bare stub.
if os.environ.get("XBUS") == "1":
    if os.environ.get("SPEC") == "1" or os.environ.get("DEV") == "1":
        # The shipping layout: the manifests' names, and the build tag on
        # both servers whenever names carry it (NAME_TAG).
        FULLNAME["REVERB SERVER"] = _MODS["REVERB SERVER"].menu.fullname + NAME_TAG
        FULLNAME["DELAY SERVER"] = _MODS["DELAY SERVER"].menu.fullname + NAME_TAG
    elif not _REVERB_IS_PROBE:
        # ⚠️ `elif not _REVERB_IS_PROBE`, not `else`. This block runs AFTER the
        # probe naming above, so a plain `else` renamed a PROBE build's reverb
        # slot to XVerb -- a diagnostic image whose panel claimed to be the
        # architecture test. That is the exact ambiguity BUILD_TAG exists to
        # remove, and it is worse here than a missing name: three debugging
        # rounds have already been lost to not knowing which firmware was
        # running. A probe keeps the name that says what it is.
        FULLNAME["REVERB SERVER"] = b"XVerb" + BUILD_TAG
        ABBR["REVERB SERVER"] = b"XVRB"
        FULLNAME["DELAY SERVER"] = b"NotUsed" + BUILD_TAG
        ABBR["DELAY SERVER"] = b"NONE"

# ---- MARKER MODE (MARKER=1): staged audible execution markers --------------
if os.environ.get("MARKER") == "1":
    FULLNAME["REVERB SERVER"] = b"MrkVerb" + BUILD_TAG
    ABBR["REVERB SERVER"] = b"MRKV"

# BURN=1 alone is the older diagnostic image: the reverb's own burn
# blocks and the alias probe in the delay's slot. (The RIG BURN shape,
# BURN=1 SPEC=1, a cycle-burn knob on SEND's second slot, was retired
# 14 Oct 2026 -- a temporary diagnostic tool, not a shipping feature; it
# cost payload A the words LOAD METER and PLOCKS P2 later needed. History:
# `git log --all -- tools/verify/verify_burn.py dsp/burn_send.inc`.)
if os.environ.get("BURN") == "1":
    FULLNAME["REVERB SERVER"] = b"BurnProb" + BUILD_TAG
    ABBR["REVERB SERVER"] = b"BURN"
    # BusDelay's slot carries the X/Y ALIAS probe in this build. It is a
    # placeholder algorithm, so its 507 words are the cheapest diagnostic space
    # on the chip. dsp/alias_probe.asm rides the SAME per-payload
    # $30000 -> $38000 substitution DELAY SERVER already uses, but as a BASE
    # rather than a role select: payload A tests its own half of the shared
    # window, payload B tests its own. Both are valid alias tests and it needs
    # no new build machinery.
    #
    # It replaced dsp/shared_probe.asm, which needed TWO instances (a writer
    # and a reader) and so could never run -- two copies of the same effect
    # corrupt audio after ~5.45 s, on the same bank or across banks, whatever
    # address they use (hardware, 7 Aug). The alias question needs only one.
    FULLNAME["DELAY SERVER"] = b"AliasPrb" + BUILD_TAG
    ABBR["DELAY SERVER"] = b"ALIA"

    def _set(table, name, idx, val):
        table[name] = [(i, v) for i, v in table[name] if i != idx] + [(idx, val)]

    _set(RENAMES, "DELAY SERVER", 1, b"ADDR")   # base + 0x1000/3000/5000/7000
    _set(RENAMES, "DELAY SERVER", 2, b"SPACE")  # 0 = read back via X, >0 via P
    _set(DEFAULTS, "DELAY SERVER", 1, 0)        # base + 0x1000
    _set(DEFAULTS, "DELAY SERVER", 2, 0)        # X first -- the safe one
    # APPEND, do not replace. Assigning a fresh list here dropped p9/p10's
    # names and p7's MODE default on the first attempt, and verify_menu.py
    # caught all three -- an out-of-range page-2 default is not cosmetic, it
    # is used as an index and stalled the sequencer on hardware once already.
    RENAMES["REVERB SERVER"].append((3, b"BURN"))
    # DEFAULTS already carries (3, 0), so the knob boots at zero burn with no
    # override needed -- which is the one value that must be safe.

# ---- DEV=1: the local-render escape hatch -----------------------------------
DEV = os.environ.get("DEV") == "1"
if DEV:
    _clash = [v for v in ("BURN", "PROBE", "XPROBE", "TPROBE", "DELAYPROBE")
              if os.environ.get(v) == "1"]
    if _clash:
        sys.exit(f"DEV=1 is a local render build and cannot be combined with "
                 f"{'/'.join(_clash)}=1 -- those replace a server with a probe, "
                 f"which is the opposite of what DEV is for")

# ---- SPEC=1: SPECIALIZE THE PAYLOADS ---------------------------------------
SPEC = os.environ.get("SPEC") == "1"
if SPEC:
    if os.environ.get("XBUS") != "1":
        sys.exit("SPEC=1 requires XBUS=1. Specializing without relocating the "
                 "bus into the shared window leaves the accumulators in "
                 "core-private Y:0x900, so each core's tracks would feed only "
                 "the one server their own core carries and could never reach "
                 "the other. That is not the target architecture and it would "
                 "still make sound, which is the dangerous part -- run "
                 "XBUS=1 SPEC=1")
    if DEV:
        # DEV=1 + SPEC=1: payload placement follows SPEC rules (reverb→A,
        # delay→B) but the build writes the DEV output paths. dsp_host can
        # still render the reverb from payload A; the delay has no local
        # render any more -- it outgrew payload A with the 8-line engine.
        print("  DEV=1 + SPEC=1: rendering reverb only (delay is on payload B, "
              "which dsp_host cannot boot)")
    _clash = [v for v in ("BURN", "PROBE", "XPROBE", "TPROBE", "DELAYPROBE")
              if os.environ.get(v) == "1"]
    if _clash:
        sys.exit(f"SPEC=1 cannot be combined with {'/'.join(_clash)}=1 -- "
                 f"those replace a server with a probe (the RIG BURN exception "
                 f"to this, BURN=1 SPEC=1, was retired 14 Oct 2026)")

if not SPEC:
    # Without SPEC every carried module is placed on both payloads, so the
    # ledger's per-payload exemption for owns_fx2_buffers does not hold. The
    # two servers overlap there in the pinned non-SPEC images (plain,
    # render-delay, xbus-only); any other owner is refused by name.
    _fx2_own = [k for k in CARRIED if _MODS[k].claims is not None
                and _MODS[k].claims.owns_fx2_buffers]
    _fx2_other = [k for k in _fx2_own if k not in ("REVERB SERVER", "DELAY SERVER")]
    if _fx2_other and len(_fx2_own) > 1:
        sys.exit(f"{', '.join(_fx2_other)} owns the FX2 instance buffers beside "
                 f"{', '.join(k for k in _fx2_own if k not in _fx2_other)}: "
                 f"without SPEC=1 every module is placed on both payloads, so "
                 f"their payloads={{...}} declarations do not separate them")

# ---- DSP code placement (task 13) ------------------------------------------
           # DLSRC= swaps the delay engine for an alternate source file --
           # the same mechanism as RVSRC below, for the same reason: the
           # BusDelay v2 refactor gate (tools/verify/verify_delay.py) builds and
           # renders two engines in one script and compares byte-for-byte.
           # It only means anything where the real delay is placed (DEV/SPEC/
           # plain); the XBUS stub and BURN probe arms ignore it.
           # Any module the three special cases below do not name (a remix
           # contribution like a new insert) builds from its manifest's
           # declared source, unconditionally -- the probe/override arms are
           # all reverb- or delay-shaped and do not apply to it.
ASM_SRC = {k: v for k, v in {**_DEF_ASM,
           "DELAY SERVER": ((os.environ.get("DLSRC") or _DEF_ASM.get("DELAY SERVER"))
                            if DEV or SPEC
                            else "dsp/silence_stub.asm" if os.environ.get("XBUS") == "1"
                            else "dsp/alias_probe.asm" if os.environ.get("BURN") == "1"
                            else os.environ.get("DLSRC") or _DEF_ASM.get("DELAY SERVER")),
           "REVERB SERVER": ((os.environ.get("XPROBE_SRC") or "dsp/xmem_probe.asm") if os.environ.get("XPROBE") == "1"
                             else "dsp/page2_probe.asm" if os.environ.get("PROBE") == "1"
                             else "dsp/tempoprobe.asm" if os.environ.get("TPROBE") == "1"
                             else os.environ.get("RVSRC") or _DEF_ASM.get("REVERB SERVER")),
           "SEND": _DEF_ASM.get("SEND")}.items() if k in CARRIED or k in HOOKED}

# per payload: donor P addresses for CODE space, the proven null stub, the
# X:0x215/X:0x235 module address, and DELAY SERVER's payload-specific Y base
PP = {
    "A": dict(chorus=0x00eb7, plate=0x01000, spring=0x01252, dark=0x01679,
              nul_i=0x007c8, nul_p=0x007c9, xtab=0x400e2345, ybase=0x30000),
    "B": dict(chorus=0x00c77, plate=0x00dc0, spring=0x01012, dark=0x01439,
              nul_i=0x00588, nul_p=0x00589, xtab=0x400f5a10, ybase=0x38000),
}
if ID_SPACE == 64:
    for _t in PP:
        PP[_t]["xtab"] = idspace.V_XTAB[_t]
# DEV only: where the DELAY SERVER's code lives when it is NOT packed into
# the donor region. The hatch region capped
# the delay at ~583 words (24 free after stage 1) vs payload B's ~1,953 --
# the redesign would have outgrown its own render loop one stage in. dsp_host
# has NO 8K P wall and no OMR model (P is flat 0x80000 words, measured
# 12 Aug), so a DEV build can run the delay from any address; the payload
# itself has no room for a new module record (6 bytes of slack, measured), so
# the record is appended to the .mem DUMP instead -- the dump is the only
# thing dsp_host boots, and a DEV image is never flashed. 0x04000 is clear of
# every P record dsp_host loads (stock tops out at 0x01fdf below the shared
# window) and below send_probe's `init < 0x20000` plausibility bound. On
# hardware this address does not exist (the 8K OMR wall) -- which is fine,
# because on hardware the delay ships IN REGION in payload B, unchanged.
DEV_DELAY_P = 0x04000

DONOR_IDS = {"plate": 0x14, "spring": 0x15, "dark": 0x16}
if DEV:
    DONOR_IDS["chorus"] = 0x12      # DEV takes CHORUS's module for the space

# Stock Echo Freeze Delay. Untouched by a normal build: its descriptor, its
# FX2_IDS entry and its (passthrough) dispatch are all stock. DELAYPROBE=1 puts
# it back in the menu and points its dispatch at dsp/silence_stub.asm -- see
# that file for what each audible outcome would mean.
STOCK_DELAY_ID = 0x08
STOCK_DELAY_P = 0x400d4ace          # DELAY's E (0x400d4a96) + 0x38


_SCRATCH = None

# Disassemble what you assemble (AGENTS.md): dsp_asm's own listing (-list)
# against dsp56kDisassemble's decode of the same bytes, instruction by
# instruction -- the mnemonic and every operand field, parallel moves
# included, so a move the encoder dropped stops the build. Fields are
# compared after normalising what the two tools print differently: case, the
# <, << and > size marks, and numbers (decimal or $hex in the source, $hex in
# the decode). A decoded field that is a label (func_0010a6) matches any
# number: a branch displacement in the listing is an absolute target in the
# decode. The decoder omits nop. What this cannot see is a resolver choosing
# the wrong ADDRESS for a symbolic operand (the label-prefix trap): both tools
# decode the bytes dsp_asm wrote. Jannik Aßfalg, PR #380, 22 Sep 2026;
# operands since 4 Oct 2026.
_LISTLINE = re.compile(r"^([0-9a-f]{6}): (\S+)(?:\s+(.*?))?\s*; "
                       r"[0-9a-f]{6}(?: [0-9a-f]{6})?$")
_RT_NUM = re.compile(r"(-?)(\$[0-9a-f]+|[0-9]+)")
_RT_LABEL = re.compile(r"^[a-z][a-z0-9]*_[a-z0-9_]+$")
# The decoder prints peripheral registers and status bits by the names the
# vendored emulator gives them (hdi08.h, esai.h, peripherals.h); the source
# writes the number. Each name here is the value in those headers. A name
# not in the table still fails the comparison, so a new peripheral use is
# added here deliberately.
_RT_SYMS = {
    "m_hcr": "$ffffc2", "m_hsr": "$ffffc3", "m_hpcr": "$ffffc4", "m_hbar": "$ffffc5",
    "m_horx": "$ffffc6", "m_hotx": "$ffffc7", "m_hddr": "$ffffc8", "m_hdr": "$ffffc9",
    "hsr_hrdf": "0", "hsr_htde": "1", "hsr_hcp": "2", "hsr_hf0": "3", "hsr_hf1": "4", "hsr_dma": "7",
    "hpcr_hen": "6",
    "hcr_hrie": "0", "hcr_htie": "1", "hcr_hcie": "2", "hcr_hf2": "3", "hcr_hf3": "4",
    "m_dsr2": "$ffffe7",
    "m_dcr0": "$ffffec", "m_dcr1": "$ffffe8", "m_dcr2": "$ffffe4",
    "m_dcr3": "$ffffe0", "m_dcr4": "$ffffdc", "m_dcr5": "$ffffd8",
    "m_tcr": "$ffffb5", "m_rcr": "$ffffb7", "m_tcr_1": "$ffff95", "m_rcr_1": "$ffff97",
    "m_tcr0": "$ffff8c", "m_tcpr0": "$ffff8d", "m_tlr0": "$ffff8e", "m_tcsr0": "$ffff8f",
}
_RT_SYM = re.compile(r"\b(" + "|".join(sorted(_RT_SYMS, key=len, reverse=True)) + r")\b")

# The placeholder a pinned section's bridge jump carries until the build
# knows where the second piece went (schema.DspSection.pins). A 12-bit
# short-jump target, because that one-word form is the only jmp dsp_asm
# encodes.
PIN_BRIDGE = "$fab"
# The top of P a tail section may reach (schema.DspSection.tail): the
# default memory map's 8K, which stock runs (CHIP.md section 3, Fig 3-2).
TAIL_CEILING = 0x2000

# `mpy` that dsp_asm encodes as `mpysu` is the one mismatch the shipping
# code carries on purpose: the second operand is non-negative at every site
# (AGENTS.md). Sites per assemble() call, by module label and operands. A
# build whose count differs from this table stops with the site list: a new
# site needs its operand audited and this table updated; a vanished site
# needs the table updated so the count stays exact. A module can declare its
# own row instead, in its manifest (schema.DspSection.mpysu_audited).
MPYSU_AUDITED = {
    "CHARACTER TXTR": {"x1,y1,b": 1},   # the same chtube site, in its copy of the source
    "SPECTRUM":      {"x1,y1,b": 1},
}
# These flags substitute or excise module source (probes, the shimmer
# excision, the marker splice, a candidate engine), so the shipping counts
# do not apply: a variant build prints what it found instead.
_VARIANT_FLAGS = ("NOSHIM", "MARKER", "PROBE", "XPROBE", "TPROBE", "DELAYPROBE",
                  "RVSRC", "DLSRC")


def _listing(text):
    out = {}
    for line in text.splitlines():
        m = _LISTLINE.match(line)
        if m:
            out[int(m.group(1), 16)] = (m.group(2), (m.group(3) or "").strip())
    return out


def _rt_fields(ops):
    """Operand tokens (whitespace-separated), each split into its comma
    fields, every field lower case with no size marks and its numbers hex."""
    def field(f):
        f = f.lower().replace("<", "").replace(">", "")
        f = _RT_SYM.sub(lambda m: _RT_SYMS[m.group(1)], f)
        return _RT_NUM.sub(
            lambda m: m.group(1) + format(int(m.group(2)[1:], 16)
                                          if m.group(2)[0] == "$"
                                          else int(m.group(2)), "x"), f)
    return [[field(x) for x in tok.split(",")] for tok in ops.split()]


def _rt_same(sop, dop):
    s, d = _rt_fields(sop), _rt_fields(dop)
    if [len(t) for t in s] != [len(t) for t in d]:
        return False
    return all(sf == df or (_RT_LABEL.match(df) and re.fullmatch(r"-?[0-9a-f]+", sf))
               for st, dt in zip(s, d) for sf, df in zip(st, dt))


def _roundtrip(list_out, blob, org, label):
    src = _listing(list_out)
    if not src:
        return
    if org < 0:
        # a pinned section's second piece is assembled so that IT lands at
        # its pin, which puts the words before it below P:0; they are never
        # placed (build_bus's pinned path), so the check starts at P:0
        blob, org = blob[-org * 3:], 0
    tmp = _SCRATCH / "roundtrip.bin"
    tmp.write_bytes(blob)
    r = subprocess.run([str(DISASM), "-in", str(tmp), "-pc", f"{org:x}", "-le"],
                       capture_output=True, text=True)
    dec = _listing(r.stdout)
    bad, mpysu = [], {}
    for a, (sm, sop) in src.items():
        if a not in dec:
            if sm != "nop":
                bad.append((a, sm, sop, "(nothing decoded here)", ""))
            continue
        dm, dop = dec[a]
        if sm == "lua":
            # lua's only rN+nN mode is (rN)+nN (D = rN+nN); dsp_asm takes
            # (rN+nN) as that encoding and the decoder prints it (rN)+nN.
            sop = re.sub(r"\((r\d)\+(n\d)\)", r"(\1)+\2", sop)
        if not _rt_same(sop, dop):
            bad.append((a, sm, sop, dm, dop))
        elif (sm, dm) == ("mpy", "mpysu"):
            mpysu.setdefault(sop, []).append(a)
        elif dm != sm:
            bad.append((a, sm, sop, dm, dop))
    who = f" in {label}" if label else ""
    if bad:
        detail = "\n".join(f"    P:0x{a:05x}  wrote '{sm} {sop}'  chip runs "
                           f"'{dm} {dop}'" for a, sm, sop, dm, dop in bad)
        sys.exit(f"disassemble-what-you-assemble: dsp_asm wrote bytes{who} that "
                 f"do not decode to the instruction typed:\n{detail}")
    found = {k: len(v) for k, v in mpysu.items()}
    module = remix_registry.modules().get(label)
    audited = dict(module.dsp.mpysu_audited) if module and module.dsp else {}
    audited = audited or MPYSU_AUDITED.get(label, {})
    if any(os.environ.get(k) for k in _VARIANT_FLAGS):
        if found:
            print(f"  mpysu{who} (variant build, table not enforced): {found}")
        return
    if found != audited:
        sites = "\n".join(f"    mpy {k}: {len(v)} site(s) at "
                          + ", ".join(f"P:0x{a:05x}" for a in v)
                          for k, v in sorted(mpysu.items()))
        sys.exit(f"mpysu audit{who}: found {found or 'none'}, MPYSU_AUDITED says "
                 f"{audited or 'none'}. Every mpy encoded as mpysu needs its "
                 f"second operand shown non-negative (AGENTS.md), then the table "
                 f"in tools/build/build_bus.py, or the module's mpysu_audited, updated:\n{sites or '    (no sites)'}")


def assemble_syms(src_text, org, label=""):
    global _SCRATCH
    refuse_rep(src_text, label)
    refuse_label_prefix(src_text, label)
    if _SCRATCH is None:
        import tempfile
        _SCRATCH = pathlib.Path(tempfile.mkdtemp(prefix="build_bus."))
    tmp, binf, symf = (_SCRATCH / n for n in ("src.asm", "out.bin", "out.sym"))
    tmp.write_text(src_text)
    module = remix_registry.modules().get(label)
    short = ["-short"] if module and module.dsp and module.dsp.short_branches else []
    r = subprocess.run([str(DIS), "-in", str(tmp), "-org", f"{org:x}",
                        "-out", str(binf), "-sym", str(symf), "-list", *short],
                       check=True, capture_output=True, text=True)
    blob = binf.read_bytes()
    words = [blob[i] | (blob[i + 1] << 8) | (blob[i + 2] << 16)
             for i in range(0, len(blob), 3)]
    syms = dict((k, int(v, 16)) for k, v in
                (l.split() for l in symf.read_text().split("\n") if l))
    if DISASM.exists() and os.environ.get("NOROUNDTRIP") != "1":
        _roundtrip(r.stdout, blob, org, label)
    return words, syms


def assemble(src_text, org, label=""):
    """(words, init address, proc address) of an effect; a section with no
    dispatch entry (DspSection.hooks only) goes through assemble_syms."""
    words, syms = assemble_syms(src_text, org, label)
    return words, syms["init"], syms["proc"]


def _tree_lock():
    """One build at a time in this tree: every build writes the same
    out/platform (the runtime link and its symbol table) and
    out/mainos_bus.bin, so a second build started beside it would read the
    first one's half-written files. The lock makes it wait. Held until the
    process exits; a build in another worktree has its own."""
    import fcntl
    pathlib.Path("out").mkdir(exist_ok=True)
    f = open("out/.build.lock", "w")
    fcntl.flock(f, fcntl.LOCK_EX)
    return f


def _clone_descriptors(img, rd32, wr32, _dram_clones, _stage_base):
    """The remix's cloned descriptors and the id tables that name them. Returns
    {module key: descriptor P}, the stock rows' own descriptors included."""
    # ---- both name fields are NUL-TERMINATED --------------------------------
    for name in CLONED_ORDER:
        if len(ABBR[name]) > 4:
            sys.exit(f"abbr {ABBR[name]!r} for {name} is {len(ABBR[name])} "
                     f"characters -- the field is 5 bytes NUL-terminated, so "
                     f"4 is the maximum")
        if len(FULLNAME[name]) > 12:
            sys.exit(f"panel name {FULLNAME[name]!r} for {name} is "
                     f"{len(FULLNAME[name])} characters (build tag included) "
                     f"-- the field is 13 bytes NUL-terminated, so 12 is the "
                     f"maximum")

    for _line in brain_mod.report(REMIX, remix_registry.modules()):
        print(_line)
    clone_addr = {}
    print("=== ColdFire: three cloned descriptors (task 11) ===")
    for i, name in enumerate(CLONED_ORDER):
        # from the donor's P, not its E -- the record is 0x192 bytes measured
        # FROM P, and its tail carries the parameter enable bitmap
        donor_P = DESC_DONORS[name] + 0x38
        clone_P = (_stage_base if _dram_clones else CLONE_BASE) + i * CLONE_STRIDE
        img[clone_P - BASE:clone_P - BASE + DESC_LEN] = \
            img[donor_P - BASE:donor_P - BASE + DESC_LEN]
        new_id = NEW_IDS[name]
        img[clone_P - BASE + P_ID_BYTE] = new_id
        img[clone_P - BASE + P_ABBR:clone_P - BASE + P_ABBR + 5] = ABBR[name].ljust(5, b"\0")[:5]
        img[clone_P - BASE + P_FULLNAME:clone_P - BASE + P_FULLNAME + 13] = \
            FULLNAME[name].ljust(13, b"\0")[:13]
        for idx, label in RENAMES[name]:
            a = clone_P + P_PARAM_NAMES + idx * 6
            img[a - BASE:a - BASE + 6] = label.ljust(6, b"\0")[:6]
        for idx, val in DEFAULTS.get(name, []):
            img[clone_P - BASE + P_DEFAULTS + idx] = val
        if name in STEPPED_SLOTS:
            for idx in range(12):
                wr32(clone_P + 0x0ca + idx * 4, 0)
                wr32(clone_P + 0x0fa + idx * 4, 0)
            for step_slot in STEPPED_SLOTS[name]:
                wr32(clone_P + 0x0ca + step_slot * 4, 0x4003c718)
                # CHORUS.TAPS' tick widget has five positions hard-coded and
                # draws nothing above value 4. Wider selects use the plain
                # dial (B=0) while their A formatter still prints each label.
                _count = _MODS[name].params[step_slot].count
                wr32(clone_P + 0x0fa + step_slot * 4,
                     0x40047254 if _count is not None and _count <= 5 else 0)
            # ...and P+0x12a MUST BE ZERO for a stepped control. Surveyed all
            # 20 stepped params in stock FX2 (count < 128): every single one
            # has 0x12a = 0, no exceptions. MODE sits in slot 7 and inherited
            # DARK's 0x400328e4 there, which is why it kept drawing as a plain
            # knob even with the right formatter pair. Slots 9 and 11 already
            # inherit 0x12a = 0 from DARK (its slots 9/11 are 0), so only slot 7
            # needs zeroing -- but do all three explicitly, it is idempotent.
            # The delay needed exactly the same one slot: SPRING's BAL sits in
            # slot 7 too, and carries the same 0x400328e4.
            for step_slot in STEPPED_SLOTS[name]:
                wr32(clone_P + 0x12a + step_slot * 4, 0)
        # A BIPOLAR knob (14 Sep 2026: Character's WDTH and TONE, "0 at
        # neutral, negative for mono"): SPRING BAL's exact triple, read from
        # the stock descriptor at donor_desc + 0x38 -- A = 0x4003c7a0 (the
        # balance dial), B = 0, and 0x12a = 0x400328e4 (the signed number
        # renderer, which DARK's slot 5 already carried). The value the DSP
        # reads is still 0..127; only the drawing changes.
        for bi_slot in BIPOLAR_SLOTS.get(name, ()):
            wr32(clone_P + 0x0ca + bi_slot * 4, 0x4003c7a0)
            wr32(clone_P + 0x0fa + bi_slot * 4, 0)
            wr32(clone_P + 0x12a + bi_slot * 4, 0x400328e4)
        # Formatter.PLAIN: the stock numeric dial, both formatter words zero,
        # whatever the donor drew in that slot (verify_menu's KNOB check).
        for pl_slot in PLAIN_SLOTS.get(name, ()):
            wr32(clone_P + 0x0ca + pl_slot * 4, 0)
            wr32(clone_P + 0x0fa + pl_slot * 4, 0)
        for idx, cnt in PAGE2_COUNTS.get(name, {}).items():
            wr32(clone_P + 0x9a + idx * 4, cnt)     # P+0x9a = value-count array
            wr32(clone_P + 0x6a + idx * 4, 0)       # min 0
        if os.environ.get("PROBE") == "1" and name == "REVERB SERVER":
            for idx, cnt in PROBE_COUNTS.items():
                wr32(clone_P + 0x9a + idx * 4, cnt)
                wr32(clone_P + 0x6a + idx * 4, 0)   # min 0: slot 7 showed -64   # P+0x9a = count array
        # Param(active=None) on a stock_dsp clone: the slot's nibble stays
        # the donor's, already copied into the clone above.
        _inh = _MODS[name].inherited_enable
        lo, hi = enable_words(ACTIVE_PARAMS[name], LINKED_PARAMS.get(name, ()),
                              _inh, (rd32(clone_P + P_PENABLE_LO),
                                     rd32(clone_P + P_PENABLE_HI)))
        wr32(clone_P + P_PENABLE_LO, lo)
        wr32(clone_P + P_PENABLE_HI, hi)
        clone_addr[name] = clone_P
        print(f"  {name:14s} id 0x{new_id:02x}  clone P=0x{clone_P:08x}  "
              f"knobs {ACTIVE_PARAMS[name]}"
              + (f"  donor's nibble {list(_inh)}" if _inh else ""))

    for name in CLONED_ORDER:
        wr32(FX2_IDS + NEW_IDS[name] * 4, clone_addr[name])
    # ---- a REPLACEMENT also takes over the stock effect's FX1 page --------
    for name in CLONED_ORDER:
        rep = _MODS[name].menu.replaces
        if not rep:
            continue
        stock_P = _MODS[rep].menu.donor_desc + 0x38
        slot = FX1_IDS + NEW_IDS[name] * 4
        cur = rd32(slot)
        if cur == FX1_NONE:
            print(f"  {name:14s} replaces {rep}, which FX1 does not list -- "
                  f"its FX1 page is left alone (adding a row needs the list "
                  f"relocated; see tools/build/build_fx1.py)")
            continue
        if cur != stock_P:
            sys.exit(f"{name}: FX1_IDS[0x{NEW_IDS[name]:02x}] is 0x{cur:08x}, "
                     f"not stock {rep}'s 0x{stock_P:08x} -- refusing to "
                     f"repoint a table that is not where we think it is")
        # ⚠️ AN INHERITED FX1 ROW IS STILL AN FX1 ROW. This is the path the
        # schema's `replaces` note described as "Nothing checks this": the
        # module lands on FX1 whether or not it can survive there, and the
        # three ways it cannot are the same three Remix.fx1 refuses. The
        # difference is that here the row is not asked for -- it comes with
        # the id -- so the refusal has to name the way out.
        _hz = fx1_hazard(_MODS[name])
        if _hz:
            sys.exit(f"{name}: replacing {rep} puts it on FX1 too, and "
                     f"{_hz}. Either take an id FX1 does not list, or make "
                     f"it buffer-free (docs/contributing/MODULES.md, 'only a buffer-free "
                     f"insert may take an FX1 row')")
        wr32(slot, clone_addr[name])
        # ...and the row the encoder scrolls, which holds the descriptor
        # pointer directly. Exactly one entry may match, or the assumption
        # about this table is wrong and nothing should be written.
        hits = []
        a = FX1_LIST
        while rd32(a) != 0:
            if rd32(a) == stock_P:
                hits.append(a)
            a += 4
            if a > FX1_LIST + 32 * 4:
                sys.exit("FX1 chooser list has no terminator")
        if len(hits) != 1:
            sys.exit(f"{name}: {rep} appears {len(hits)} times in the FX1 "
                     f"chooser list -- expected exactly one")
        wr32(hits[0], clone_addr[name])
        print(f"  {name:14s} REPLACES stock {rep} on FX1 too: id table "
              f"0x{slot:08x} and chooser row 0x{hits[0]:08x} -> "
              f"0x{clone_addr[name]:08x}")
    # A stock row's descriptor is the one stock ships, at P = E + 0x38, and
    # its FX2_IDS entry must still be stock's -- the two are the same
    # pointer on a pristine image, and nothing above may have touched it.
    # The comparison is against the pristine FX2_IDS entry, not E + 0x38:
    # MULTIBCOMP's id is wired to NONE on a stock image.
    for name in STOCK_ROWS:
        stock_P = _MODS[name].menu.donor_desc + 0x38
        _pa = _STOCK_FX2_IDS + NEW_IDS[name] * 4 - BASE
        if rd32(FX2_IDS + NEW_IDS[name] * 4) != int.from_bytes(
                IMG.read_bytes()[_pa:_pa + 4], "big"):
            sys.exit(f"{name}: FX2_IDS[0x{NEW_IDS[name]:02x}] is not the "
                     f"pristine image's entry -- refusing to list it")
        clone_addr[name] = stock_P
        print(f"  {name:14s} id 0x{NEW_IDS[name]:02x}  STOCK P=0x{stock_P:08x}"
              f"  (no clone, no code: the row is the only edit)")
    return clone_addr


def _fx2_chooser(img, rd32, wr32, cave_end, clone_addr, delayprobe):
    """The FX2 chooser: its list, its viewport and the id-to-cursor table."""
    if delayprobe == "send" and NO_FB:
        sys.exit("DELAYPROBE=send reuses the SEND client, and this remix has "
                 f"no SEND (fallback={NO_FALLBACK})")
    if delayprobe and "DELAY" in ORDER:
        sys.exit("DELAYPROBE puts stock DELAY back in the menu, but this remix "
                 "already lists it -- drop one")

    # Exactly the three real entries -- no NONE. SEND with both levels at 0 is
    # already identical to "no effect" (it never writes the audio buffer, only
    # taps it), and unlike NONE it performs the per-block bus housekeeping, so
    # making every unassigned track a SEND removes the "first track set to NONE
    # stalls the bus" hazard by construction rather than patching around it.
    real = [(n, clone_addr[n]) for n in ORDER]
    if NO_FB:
        # NONE goes back where stock has it: list position 0. It clones no
        # descriptor and places no code -- FX1_NONE is the firmware's own,
        # already in the image -- so the row is four bytes of cave and the
        # only edit.
        real = [("NONE", FX1_NONE)] + real
    if delayprobe:
        # Stock DELAY needs no clone -- it has its own descriptor and its own
        # FX2_IDS entry, both untouched by this build. It only needs putting
        # back in the list so it can be selected.
        real = real + [("DELAY (stock)", STOCK_DELAY_P)]
    entries = [p for _, p in real] + [0]
    if len(entries) * 4 <= CLONE_BASE - NEW_LIST:
        list_addr, cave_limit = NEW_LIST, ZERO_RUN_END
    else:
        # More than seven rows: the list moves to the tail of the zero run
        # and everything else (clones, caves) has to end below it.
        list_addr, cave_limit = LONG_LIST, LONG_LIST
        if len(entries) * 4 > ZERO_RUN_END - LONG_LIST:
            sys.exit(f"chooser list of {len(real)} rows overruns the long "
                     f"list cave ({(ZERO_RUN_END - LONG_LIST) // 4 - 1} max)")
        if any(img[LONG_LIST - BASE:ZERO_RUN_END - BASE]):
            sys.exit("long chooser list cave not free")
        if cave_end > LONG_LIST:
            sys.exit(f"{len(CLONED_ORDER)} descriptor clones run into the "
                     f"long chooser list at 0x{LONG_LIST:08x}")
    if ID_SPACE == 64:
        # the SRAM-init cave and the two FX2 id tables sit just below the long list
        cave_limit = min(cave_limit, idspace.CAVE)
        if cave_end > cave_limit:
            sys.exit(f"{len(CLONED_ORDER)} descriptor clones run into the 64-id reserve "
                     f"at 0x{idspace.CAVE:08x}")
    for i, v in enumerate(entries):
        wr32(list_addr + i * 4, v)

    # and size the viewport: shrink it to a short list so there are no rows
    # left to pad, never grow it past the seven the screen has -- a longer
    # list scrolls, as stock's fifteen-entry list does.
    if rd32(ROWCOUNT_INSN) != 0x48780007:
        sys.exit(f"row-count site 0x{ROWCOUNT_INSN:08x} is not `pea (0x7).w` -- refusing")
    rows = min(CHOOSER_ROWS, len(real))
    img[ROWCOUNT_AT - BASE:ROWCOUNT_AT - BASE + 2] = rows.to_bytes(2, "big")
    for r in LIST_REFS:
        if rd32(r) != FX2_LIST:
            sys.exit(f"list ref at 0x{r:08x} not stock FX2_LIST -- refusing")
        wr32(r, list_addr)
    # The fallback's cursor position. A HIDDEN fallback has no row of its
    # own, so there is no position to point at: park the cursor at 0. A
    # fresh track then dispatches to the fallback's code and its chooser
    # opens on row 0, which in a remix that hides its fallback is whatever
    # row 0 is -- or nothing, if the chooser is empty by design.
    fb_pos = (0 if (NO_FB or REMIX.fallback in HIDDEN)
              else ORDER.index(REMIX.fallback))
    # The cursor position of every listed effect, past the NONE row if one
    # was restored -- ID2POS is an index into `real`, not into ORDER.
    for pos, name in enumerate(ORDER):
        wr32(ID2POS + NEW_IDS[name] * 4, pos + (1 if NO_FB else 0))
    # A HIDDEN module has no row, so it has no cursor position of its own.
    # Point it at the fallback's, so opening the chooser on the track that
    # hosts it lands somewhere real instead of on whatever stock left there.
    for name in HIDDEN:
        wr32(ID2POS + NEW_IDS[name] * 4, fb_pos)
    return cave_limit, fb_pos, list_addr, real, rows


def _raw_descriptor_words(wr32, _sym, _wrapping, clone_addr):
    """The descriptor words a manifest gives outright, over what the passes above wrote."""
    # ---- raw descriptor words (Param.formatter_word/widget_word/word_12a) --
    # Written last of the descriptor passes, so they are what the slot
    # holds. A raw slot's undeclared words are put back to the donor's: the
    # stepped pass above zeroes A and B for every slot of a module with a
    # stepped select.
    _pristine_desc = IMG.read_bytes()
    _regd = {(c.registers_formatter.module, c.registers_formatter.slot)
             for k in REMIX.modules
             for c in (*remix_modules()[k].cf_patches, *remix_modules()[k].linked)
             if c.registers_formatter is not None and not c.registers_formatter.wraps}
    for name in CLONED_ORDER:
        for idx, _pr in enumerate(_MODS[name].params):
            if not _pr.has_raw_words:
                continue
            if (name, idx) in _regd:
                sys.exit(f"{name} p{idx}: raw descriptor words and a "
                         f"FormatterReg both draw this slot")
            _out = []
            for _off, _w in zip((0x0ca, 0x0fa, 0x12a), _pr.raw_words):
                _a = clone_addr[name] + _off + idx * 4
                if _w is None:
                    _da = DESC_DONORS[name] + 0x38 + _off + idx * 4 - BASE
                    _v = int.from_bytes(_pristine_desc[_da:_da + 4], "big")
                elif isinstance(_w, tuple):
                    if _w[0] not in _sym or _w[1] not in _sym[_w[0]]:
                        sys.exit(f"{name} p{idx}: {_w[0]}:{_w[1]} is not a "
                                 f"symbol of a unit in this remix")
                    _v = _sym[_w[0]][_w[1]]
                else:
                    _v = _w
                wr32(_a, _v)
                _out.append(_v)
            print(f"  {name} p{idx} {(_pr.name or b'').decode()}: descriptor words "
                  f"A 0x{_out[0]:08x} B 0x{_out[1]:08x} 0x12a 0x{_out[2]:08x}")
    # Wrapping formatters (FormatterReg.wraps): over A only, after the raw
    # words, so the declared formatter they wrap stays the B/0x12a slot's.
    for _mk, _ul, _reg, _fa in _wrapping:
        _pr = _MODS[_reg.module].params[_reg.slot]
        if not (_pr.has_raw_words and isinstance(_pr.formatter_word, tuple)):
            sys.exit(f"{_mk} {_ul}: wraps {_reg.module} p{_reg.slot}, which declares no "
                     f"formatter of its own to wrap")
        wr32(clone_addr[_reg.module] + 0x0ca + _reg.slot * 4, _fa)
        print(f"  {_mk} {_ul}: {_reg.symbol} 0x{_fa:08x} wraps {_reg.module} p{_reg.slot}'s "
              f"formatter {_pr.formatter_word[0]}:{_pr.formatter_word[1]}")


def _fx1_rows(img, rd32, wr32, _lbl_top, _ovf_top, cave_limit, clone_addr):
    """The FX1 chooser, relocated and grown when a module asks for a row on it."""
    # ==== 1d. FX1 ROWS, for modules that asked for one =====================
    # THE OTHER HALF OF "BOTH SLOTS". The DSP dispatch is ONE table indexed by
    # the raw id and shared by the menus, so a module's CODE already runs from
    # FX1 the moment FX1 selects its id -- and a REPLACEMENT already gets the
    # row, because it inherits the stock effect's (above, in place). What was
    # missing is a row for a module on a NEW id, and it was missing for one
    # mechanical reason: FX1's list ends at 0x400d608c and FX2's begins at
    # 0x400d6090, so it cannot grow where it is.
    #
    # So it moves, exactly as the FX2 list does when it outgrows NEW_LIST:
    # rebuilt in the cave, three `lea` references repointed. That relocation
    # is not new -- tools/build/build_fx1.py proved it standalone against the stock
    # image (data only, 74 bytes changed) and it still applies today.
    #
    # It costs NO WORDS. The code is in the image either way; this is four
    # bytes of cave per row plus the relocated list. What it does cost is
    # CYCLES: an FX1 effect runs on a track that is already running an FX2
    # one, so the worst per-core load can gain four more copies of it
    # (tools/build/cycle_count.py, which prices FX1 slots for exactly this reason).
    _fx1 = list(REMIX.fx1)
    if _fx1:
        # WHAT EACH ROW MAY BE. A module of ours needs an FX2 row, because
        # that is where its descriptor CLONE comes from, and must survive on
        # FX1 at all (state.fx1_hazard: not an allocator reader, not fixed
        # FX2 buffers, not a bus server). A stock effect must be one FX1
        # already lists -- DELAY and the three reverbs are FX2-only on a
        # stock unit for exactly the reason our allocator readers are, they
        # do not fit a 3,072-word FX1 allocation.
        _fx1_desc = []
        for _n in _fx1:
            _m = _MODS.get(_n)
            if _m is None:
                sys.exit(f"fx1={_n!r}: no such effect")
            if _m.is_stock:
                _rep = [k for k in CARRIED if _MODS[k].menu is not None
                        and _MODS[k].menu.replaces == _n]
                if _rep:
                    sys.exit(f"fx1={_n!r}: {_rep[0]} replaces it in this "
                             f"remix, so its row would draw the stock name "
                             f"over our code -- list {_rep[0]!r} instead")
                if _m.menu.fx2_id not in stock_mod.fx1_ids():
                    sys.exit(f"fx1={_n!r}: stock does not list it on FX1, "
                             f"and it is FX2-only because it does not fit a "
                             f"3,072-word FX1 allocation")
                _fx1_desc.append(_m.menu.donor_desc + 0x38)
                continue
            if _n not in CARRIED:
                sys.exit(f"fx1={_n!r}: this remix does not carry it, so "
                         f"there is no descriptor clone for FX1 to point at")
            _hz = fx1_hazard(_m)
            if _hz:
                sys.exit(f"fx1={_n!r}: {_hz}")
            _fx1_desc.append(clone_addr[_n])

        # THE FIRMWARE'S OWN NONE IS ALWAYS ROW 0. It is how the slot is
        # turned off, stock has it there, and a remix naming effects must not
        # be able to lose it by omission.
        _new = [FX1_NONE] + _fx1_desc + [0]
        _need = len(_new) * 4
        # A table of absolute pointers: position independent, so it takes
        # the overflow run when the clone window is full, like a formatter.
        _fx1_addr, _fx1_ovf = _lbl_top, False
        if _lbl_top + _need > cave_limit:
            _fx1_addr, _fx1_ovf = _ovf_top, True
            if _fx1_addr + _need > OVERFLOW_RUN_END:
                sys.exit(f"FX1 chooser list of {len(_new) - 1} rows needs "
                         f"{_need} B; the clone window ends at "
                         f"0x{cave_limit:08x} and the overflow run at "
                         f"0x{OVERFLOW_RUN_END:08x}")
        if any(img[_fx1_addr - BASE:_fx1_addr - BASE + _need]):
            sys.exit(f"FX1 chooser list cave at 0x{_fx1_addr:08x} is not free")
        for _i, _v in enumerate(_new):
            wr32(_fx1_addr + _i * 4, _v)
        if _fx1_ovf:
            _ovf_top = (_fx1_addr + _need + 3) & ~3
        else:
            _lbl_top += _need
        # REPOINT, having proved each site is what we think it is. A `lea.l
        # <abs>.l,aN` is 0x4?f9 followed by the address, so the two bytes
        # before the operand pin the instruction as well as the value.
        for _r in FX1_LIST_REFS:
            if rd32(_r) != FX1_LIST:
                sys.exit(f"FX1 list ref at 0x{_r:08x} is 0x{rd32(_r):08x}, "
                         f"not stock FX1_LIST -- refusing")
            if bytes(img[_r - BASE - 2:_r - BASE]) not in (
                    b"\x41\xf9", b"\x47\xf9", b"\x4b\xf9"):
                sys.exit(f"FX1 list ref at 0x{_r:08x} is not preceded by a "
                         f"lea.l opcode -- refusing")
            wr32(_r, _fx1_addr)
        # AND SIZE THE VIEWPORT, which is what makes a list SHORTER than
        # stock's safe: the draw loop iterates this literal independently of
        # the real length, so a short list has it reading past the terminator
        # and rendering raw memory as text (the "bunch of symbols" of
        # hardware test 1, on FX2). Same instruction, same offset from the
        # list reference, same bytes -- FX1's setup function differs from
        # FX2's only in the list address.
        if rd32(FX1_ROWCOUNT_INSN) != 0x48780007:
            sys.exit(f"FX1 row-count site 0x{FX1_ROWCOUNT_INSN:08x} is not "
                     f"`pea (0x7).w` -- refusing")
        _fx1_rows = min(CHOOSER_ROWS, len(_new) - 1)
        img[FX1_ROWCOUNT_AT - BASE:FX1_ROWCOUNT_AT - BASE + 2] = \
            _fx1_rows.to_bytes(2, "big")
        # FX1 RESOLVES ITS OWN DESCRIPTOR AND ITS OWN CURSOR ROW. Writing
        # only the list would draw the row and then open the stock NONE page
        # under it -- "a slot can draw a knob and publish nothing", one table
        # further along.
        #
        # ⚠️ AND EVERY OTHER ID IS CLAMPED TO ROW 0, which the FX2 path does
        # NOT do. FX2 has only ever been able to grow its list from three
        # rows, so a stale position could not point past the end; FX1 can now
        # be made SHORTER than stock's eleven, and an old project holding an
        # id this list dropped would seed the cursor past the last row.
        for _i in range(0x20):
            wr32(FX1_ID2POS + _i * 4, 0)
        for _pos, _n in enumerate(_fx1):
            _m = _MODS[_n]
            _eid = _m.menu.fx2_id
            if not _m.is_stock:
                _slot = FX1_IDS + _eid * 4
                # A replacement's slot already holds its clone: the
                # repoint above wrote it there in place of stock's.
                if rd32(_slot) not in (FX1_NONE, clone_addr[_n]):
                    sys.exit(f"{_n}: FX1_IDS[0x{_eid:02x}] is "
                             f"0x{rd32(_slot):08x}, not NONE -- this id is "
                             f"already on FX1 and the row would be a "
                             f"duplicate")
                wr32(_slot, clone_addr[_n])
            wr32(FX1_ID2POS + _eid * 4, _pos + 1)      # past NONE at row 0
        _ours = [n for n in _fx1 if not _MODS[n].is_stock]
        print(f"  FX1 chooser = {len(_new) - 1} rows at 0x{_fx1_addr:08x} "
              f"(NONE + {', '.join(_fx1)}), {len(FX1_LIST_REFS)} refs "
              f"repointed, viewport {_fx1_rows}, id and cursor tables "
              f"written -- {len(_ours)} of ours, no words: their code is "
              f"already placed")

    print(f"  cave: 0x{_lbl_top:08x}..0x{cave_limit:08x}, "
          f"{cave_limit - _lbl_top} B of cave left")


def _fallback_aliases(rd32, wr32, clone_addr, delayprobe, fb_pos, list_addr, real, rows):
    """Id 0 and the ids of absent modules, aliased to the fallback; then the menu report."""
    # A fresh part's FX2 id is 0. Rather than hunt down the part-init template,
    # alias id 0 to SEND: its descriptor, its cursor position, and (below) its
    # DSP dispatch. Every unassigned track is then a SEND automatically.
    fb_desc = FX1_NONE if NO_FB else clone_addr[REMIX.fallback]
    wr32(FX2_IDS + NONE_ID * 4, fb_desc)
    wr32(ID2POS + NONE_ID * 4, fb_pos)
    # A module this remix leaves out still owns an id, and a saved project can
    # carry it. Alias it to the fallback for exactly the reason id 0 is
    # aliased: the alternative is a chooser entry dispatching into whatever
    # code now occupies that address. Empty whenever the remix carries every
    # module the registry knows.
    # A STOCK effect the remix leaves out is NOT aliased: its descriptor,
    # id entry and dispatch stay stock, so an old project that selects it
    # still runs it -- it simply has no chooser row. That is what every
    # remix did to all fourteen before, and it is what keeps
    # FX1 (which shares the dispatch tables) whole.
    _omitted = [m for m in remix_modules().values()
                if m.menu is not None and m.key not in REMIX.modules
                and not m.is_stock
                and m.menu.fx2_id not in {c.menu.fx2_id for c in _SEL}]   # an id a carried module holds is not aliased
    # ⚠️ A REPLACEMENT THAT IS NOT IN THIS REMIX LEAVES STOCK ALONE. Aliasing
    # its id to the fallback would take the stock effect away from BOTH menus
    # -- which is exactly what happened for four days when Rungs sat on
    # EQUALIZER's 0x0c: the remixes without Rungs aliased 0x0c to SEND, so
    # the shipping image had no EQUALIZER on FX1 either. The id belongs to a
    # stock effect; absent our replacement, it goes back to being one.
    _restored = [m for m in _omitted if m.menu.replaces]
    _omitted = [m for m in _omitted if not m.menu.replaces]
    # With AUX FRAME every track sends from the mixer, whatever its FX2 is, so an
    # effect this remix lacks need not become a SEND: it is dry, its page is NONE
    # and the Part keeps its settings for the remix that has it. As a SEND it fed
    # the buses with its first two knobs.
    _dry = "AUX FRAME" in REMIX.modules and not NO_FB
    for _m in _omitted:
        wr32(FX2_IDS + _m.menu.fx2_id * 4, FX1_NONE if _dry else fb_desc)
        wr32(ID2POS + _m.menu.fx2_id * 4, fb_pos)
    if _restored:
        print(f"  not in this remix, LEFT STOCK: "
              f"{', '.join(sorted(m.key for m in _restored))} -- each replaces "
              f"a stock effect, so its id keeps that effect's descriptor and "
              f"dispatch on both menus")
    if _omitted:
        print(f"  not in this remix: "
              f"{', '.join(sorted(m.key for m in _omitted))} -- their ids "
              f"alias to {'NONE' if _dry else REMIX.fallback}")
    if delayprobe:
        wr32(ID2POS + STOCK_DELAY_ID * 4, len(real) - 1)
        if rd32(FX2_IDS + STOCK_DELAY_ID * 4) != STOCK_DELAY_P:
            sys.exit("DELAY's FX2_IDS entry is not stock -- refusing to probe")
        print(f"  *** DELAY PROBE: stock DELAY restored to the menu at "
              f"position {len(real) - 1} ***")
    _none = "with NONE at row 0" if NO_FB else "no NONE"
    print(f"  chooser list = {len(real)} entries, {_none}, viewport shrunk to "
          f"{len(real)} rows (no padding)" if len(real) <= CHOOSER_ROWS else
          f"  chooser list = {len(real)} entries at 0x{list_addr:08x} (the "
          f"long list cave), {_none}, viewport {rows} rows -- it scrolls")
    if HIDDEN:
        _b = [k for k in HIDDEN if k in BLANKED]
        _f = [k for k in HIDDEN if k not in BLANKED and k in REMIX.fx1]
        _n = [k for k in HIDDEN if k not in BLANKED and k not in REMIX.fx1]
        print(f"  placed but NOT LISTED on FX2: {', '.join(HIDDEN)} -- code, "
              f"id and clone present, no chooser row"
              + (f"; names blanked (page draws nothing): {', '.join(_b)}" if _b
                 else "")
              + (f"; names KEPT (on the FX1 chooser): {', '.join(_f)}" if _f
                 else "")
              + (f"; names KEPT (NAMED: the host page draws all twelve): "
                 f"{', '.join(_n)}" if _n else ""))
    if STOCK_ROWS:
        print(f"  stock rows kept: {', '.join(STOCK_ROWS)} -- descriptors, "
              f"code and dispatch untouched on both cores")
    # ⚠️ WORDING FROZEN for the SEND arm: the build report is API (refhash
    # hashes it verbatim). Only the NONE arm is new.
    print(f"  id 0x00 aliased to NONE: a fresh/unassigned track is off, as "
          f"on a stock unit\n" if NO_FB else
          f"  id 0x00 aliased to SEND: a fresh/unassigned track is a send\n")
    return _dry, _omitted


def _dsp_sources():
    """The bus servers' and SEND's source text, with this build's flags applied."""
    XBUS_BASE = None            # set, and read, under XBUS only
    # ==== 2. DSP code placement + dispatch (task 13) ========================
    print("=== DSP: code placed, dispatch wired, both payloads ===")
    delay_src = (pathlib.Path(ASM_SRC["DELAY SERVER"]).read_text()
                 if "DELAY SERVER" in ASM_SRC else None)
    if delay_src is not None:
        # The line geometry follows the placement: `; @B` lines ship (two
        # 32K lines, LineR in core 1's private FX2 buffer region), `; @DEV`
        # lines are the hatch's (payload A beside the reverb's tank: the two
        # 16K lines in the shared half). tools/remix/geom.py.
        from remix import geom as _geom
        _nb, _nd = _geom.census(delay_src)
        delay_src = _geom.select(delay_src, DEV)
        print(f"  DELAY SERVER: line geometry {'DEV (16K lines, payload A)' if DEV else 'shipping (32K lines, LineR private)'}"
              f" -- {_nd if DEV else _nb} placement lines kept, {_nb if DEV else _nd} dropped")
    if delay_src is None:
        # The overrides below splice into the delay's source. Asking for one
        # in a remix that has no delay is a mistake worth naming, not a
        # traceback.
        _dset = [v for v in ("DMODE", "DINT", "DNOTE")
                 if os.environ.get(v) is not None]
        if _dset:
            sys.exit(f"{'/'.join(_dset)} set, but remix {REMIX.name!r} "
                     f"carries no DELAY SERVER")
    reverb_src = (pathlib.Path(ASM_SRC["REVERB SERVER"]).read_text()
                  if "REVERB SERVER" in ASM_SRC else None)
    if reverb_src is None:
        # Same courtesy as the delay's guard above: every one of these arms
        # splices into or substitutes the reverb's source, so asking for one
        # in a remix that has no reverb is a mistake worth naming.
        _rset = [v for v in ("NOSHIM", "MARKER", "BURN", "MODE", "PROBE",
                             "XPROBE", "TPROBE", "RVSRC")
                 if os.environ.get(v) is not None]
        if _rset:
            sys.exit(f"{'/'.join(_rset)} set, but remix {REMIX.name!r} "
                     f"carries no REVERB SERVER")
    if os.environ.get("PROBE") == "1":
        print("  *** PROBE BUILD: BusVerb replaced by dsp/page2_probe.asm ***")
    send_src = (pathlib.Path(ASM_SRC["SEND"]).read_text()
                if "SEND" in ASM_SRC else None)
    if os.environ.get("NOSHIM") == "1":
        i = reverb_src.index("; SHIMMER_BEGIN")
        j = reverb_src.index("; SHIMMER_END") + len("; SHIMMER_END")
        cut = reverb_src[i:j].count("\n")
        reverb_src = reverb_src[:i] + "; SHIMMER REMOVED (NOSHIM=1)" + reverb_src[j:]
        print(f"  shimmer excised ({cut} lines) -- NOSHIM=1 set")
    elif reverb_src is not None:
        print("  shimmer IN (default) -- NOSHIM=1 to excise")
    # ---- MARKER=1: inject the staged audible execution marks ---------------
    # See the MARKER MODE naming block above. Three marks, three sites in
    # modules/busverb/reverb_server.asm, each a distinct sound so one flash reports how
    # far proc() executes on hardware:
    #   M1 proc entry      -> whole block asr #2   = -12 dB, always
    #   M2 past role lock  -> extra -6 dB on alternating calls = ~1.4 kHz AM
    #   M3 past warm-up    -> first 4 frames zeroed = ~2.8 kHz gap train
    # The block buffer is 16 stereo frames at X:0 (dispatcher ABI, see the
    # proc: header), so the marks use absolute addresses -- no register
    # copies. M1 sits AFTER the incoming-a capture, which it would clobber.
    # CORRECTION 10 Aug: r7+$0a is NOT free -- it is a per-block tap temp for
    # line 6 (the whole r7 block $00..$83 is now full). Harmless here by
    # ordering: the engine rewrites the temp after this point and before it
    # reads it, so the engine is unaffected; the cost is that M2's flutter
    # alternation is erratic (the toggle reads the temp's LSB, not its own
    # last value). Fine for a diagnostic; do NOT copy this slot choice.
    if os.environ.get("MARKER") == "1":
        if os.environ.get("NOSHIM") != "1":
            sys.exit("MARKER=1 needs NOSHIM=1 -- the marks cost ~38 words and "
                     "payload A free words are in the build report; NOSHIM frees ~2k")
        _marks = {
            # The buffer base comes from r0 (dispatcher ABI) so the marks work
            # in BOTH the emulator harness and on hardware, and the loop count
            # from n7 (2*n7 words = this call's frames) so a split call can
            # never write past its sub-buffer.
            "; MARKER_ENTRY": """\
; ---- MARKER M1 (diagnostic): proc ran -> this call's frames -12 dB -------
        move    #>$ffffff,m5
        move    r0,x0
        move    x0,r5
        move    n7,a
        asl     #$1,a,a
        do      a,>mken
        move    x:(r5),a
        asr     #$2,a,a
        move    a,x:(r5)+
mken:""",
            "; MARKER_LOCK": """\
; ---- MARKER M2 (diagnostic): role lock passed -> alternating -6 dB -------
        move    x:(r7+$0a),a
        and     #>$1,a
        move    a1,x0
        move    x0,a
        tst     a
        beq     mkset
        clr     a
        move    a,x:(r7+$0a)
        move    #>$ffffff,m5
        move    r0,x0
        move    x0,r5
        move    n7,a
        asl     #$1,a,a
        do      a,>mkflu
        move    x:(r5),a
        asr     #$1,a,a
        move    a,x:(r5)+
mkflu:
        bra     mkgo
mkset:
        move    #>$1,a
        move    a,x:(r7+$0a)
mkgo:""",
            "; MARKER_WARM": """\
; ---- MARKER M3 (diagnostic): warm-up complete -> loud 2.8 kHz pulse ------
; A +0.5 pulse overwrites this call's first frame: unmissable, and it fires
; even if the wet path is silent -- it is what separates "stuck in warm-up"
; (no pulse) from "engine ran but wet is dead" (pulse, no tail).
        move    #>$ffffff,m5
        move    r0,x0
        move    x0,r5
        move    #>$400000,a
        move    a,x:(r5)+
        move    a,x:(r5)+""",
        }
        for _tag, _code in _marks.items():
            if reverb_src.count(_tag) != 1:
                sys.exit(f"MARKER: expected exactly one '{_tag}' in "
                         f"{ASM_SRC['REVERB SERVER']}")
            reverb_src = reverb_src.replace(_tag, _code)
        print("  *** MARKER BUILD: staged audible marks injected -- "
              "diagnostic, NOT a product build ***")

    # ---- BURN=1: INJECT the cycle burn into the LIVE engine ----------------
    if os.environ.get("BURN") == "1":
        _anchors = [
            # block 1 goes AFTER the call-flag stash at the top of proc: `a` is
            # already saved and nothing else is live, which is what makes the
            # register state trivially known there.
            ("dsp/burn_block1.inc",
             "        move    a,x:(r7+$14)            ; the dispatcher's call flag, stashed\n"
             "                                        ; (0 = the a=0 sub-block, $010000 = a=1)\n"),
            # block 2 goes after the LO filter's own comment, forcing p3's
            # coefficient to its documented exact bypass so sweeping the burn
            # knob cannot change the timbre.
            # ...and block 2 AFTER the engine's own coefficient write, not
            # before it: injected before, the real coefficient overwrites the
            # forced bypass on the next line and the burn knob keeps filtering.
            ("dsp/burn_block2.inc",
             "        move    a,x:(r7+$40)\n"),          # the glided store (20 Sep 2026)
        ]
        for inc, anchor in _anchors:
            if reverb_src.count(anchor) != 1:
                sys.exit(f"BURN: anchor for {inc} appears "
                         f"{reverb_src.count(anchor)} times in "
                         f"{ASM_SRC['REVERB SERVER']}, expected exactly 1. The "
                         f"engine moved under the probe -- re-cut the anchor "
                         f"rather than measuring a stale copy")
            reverb_src = reverb_src.replace(
                anchor, anchor + pathlib.Path(inc).read_text(), 1)
        print("  BURN: cycle burn injected into the LIVE engine "
              "(dsp/burn_block1.inc + burn_block2.inc); p3 is the burn knob, "
              "32 cycles/step, and its filter is forced to exact bypass")

    mode_env = os.environ.get("MODE")
    if mode_env is not None:
        assert reverb_src.count("; MODE_OVERRIDE") == 1
        reverb_src = reverb_src.replace(
            "; MODE_OVERRIDE",
            "        move    #>%d,a" % (int(mode_env) << 16))
        print(f"  *** MODE OVERRIDE: forced to {int(mode_env)} ***")

    if os.environ.get("WIDTH") is not None:
        sys.exit("WIDTH= is retired (v6, 23 Aug 2026): the knob is SHFT, the "
                 "shimmer interval select, and dsp_host drives companion "
                 "fields directly -- use render_reverb -p SHFT=n")

    dmode_env = os.environ.get("DMODE")
    if dmode_env is not None:
        if delay_src.count("; DMODE_OVERRIDE") != 1:
            sys.exit("DMODE=n set but the DELAY source has no single "
                     "; DMODE_OVERRIDE marker -- a v1 delay_server.asm cannot "
                     "take a mode override")
        # DECIMAL immediate, deliberately: mode 3 << 16 is 0x30000, which
        # spelled as $30000 is indistinguishable from the payload-A Y base --
        # the census below would refuse the build, and worse, the blanket
        # $30000 -> $38000 payload substitution would rewrite the mode to
        # 0x38. dsp_asm takes decimal immediates (move #>1407,a is shipped
        # code); the string "196608" collides with nothing.
        delay_src = delay_src.replace(
            "; DMODE_OVERRIDE",
            "        move    #>%d,a" % (int(dmode_env) << 16))
        print(f"  *** DMODE OVERRIDE: BusDelay MODE forced to {int(dmode_env)} ***")

    # DINT=n forces BusDelay's PITCH interval select (0=+12, 1=+7, 2=-12,
    # 3=detune), same mechanism and reason as DMODE: the select is a companion
    # LOW-byte field (r6+$d), which dsp_host's -params cannot drive. Plain
    # small index, decimal for consistency with the DMODE precedent.
    dint_env = os.environ.get("DINT")
    if dint_env is not None:
        if delay_src.count("; DINT_OVERRIDE") != 1:
            sys.exit("DINT=n set but the DELAY source has no single "
                     "; DINT_OVERRIDE marker -- a pre-stage-2 delay_server.asm "
                     "cannot take an interval override")
        delay_src = delay_src.replace(
            "; DINT_OVERRIDE",
            "        move    #>%d,a" % int(dint_env))
        print(f"  *** DINT OVERRIDE: BusDelay PITCH interval forced to {int(dint_env)} ***")

    # DNOTE=n forces the MIDI-note word the ColdFire cave publishes at r6+$9
    # (0 = no note ever; 72..96 = the OT's chromatic range, 84 = unison).
    # dsp_host has no cave, so this is the only local way to hear note ->
    # interval (branch midi). Same immediate-substitution
    # mechanism as DMODE/DINT; the marker follows the asr, so the
    # plain value (DINT's precedent).
    dnote_env = os.environ.get("DNOTE")
    if dnote_env is not None:
        if delay_src.count("; DNOTE_OVERRIDE") != 1:
            sys.exit("DNOTE=n set but the DELAY source has no single "
                     "; DNOTE_OVERRIDE marker")
        delay_src = delay_src.replace(
            "; DNOTE_OVERRIDE", "        move    #>%d,a" % int(dnote_env))
        print(f"  *** DNOTE OVERRIDE: BusDelay MIDI note word forced to {int(dnote_env)} ***")

    # ---- XBUS=1: move the bus scratch into the SHARED window ---------------
    if os.environ.get("XBUS") == "1":
        # Overridable so the next round is a one-liner, not a code edit.
        XBUS_BASE = int(os.environ.get("XBUS_BASE", "36000"), 16)

        def xbus(src, name, label):
            n = len(re.findall(r"\$9[0-9a-f]{2}\b", src))
            if not n:
                sys.exit(f"XBUS: {name} has no bus scratch literals to move")
            n_priv = len(re.findall(r"\$09[0-9a-f]{2}\b", src))
            # RATE increments were 4 refs (0901h/0902h) until the wow went,
            # 15 Sep 2026; a v6+ source has 4 for the freeze-crossfade ramp
            # (satdrv tail load/store, per-block re-arm load/store). Keyed on
            # the words' presence so verify_delay can still build an older
            # REFERENCE source.
            n_want = (4 if "y:>$0901" in src else 0) + (4 if "y:>$0904" in src else 0)
            # + 2 for the TIME slew state (load + store)
            n_want += 2 if "y:>$0907" in src else 0
            # + 4 for the sticky-snap state: last knob + held division,
            # load + store each
            n_want += 4 if "y:>$0908" in src else 0
            n_want += (3 if "note starts at NONE" in src else 2) \
                if "y:>$090a" in src else 0
            # + 5 for the RETD return-liveness state: the grace
            # counter $090b (load + store) and this block's host print gain
            # $090c (store, then one load per channel in the output stage)
            n_want += 5 if "y:>$090b" in src else 0
            # + 3 for the MIDI-clock period derived from stock's tempo24:
            # $090d (store, then the two sticky-snap reads)
            n_want += 3 if "y:>$090d" in src else 0
            if name == "DELAY SERVER" and n_priv != n_want:
                sys.exit(f"XBUS: {name} expected exactly {n_want} core-private "
                         f"$09xx refs (RATE state, freeze ramp, slew, snap, note, RETD, tempo), "
                         f"found {n_priv}")
            src = re.sub(r"\$9([0-9a-f]{2})\b",
                         lambda m: "$%x" % (XBUS_BASE + int(m.group(1), 16)), src)
            if src.count("; XBUS_GATE") != 1:
                sys.exit(f"XBUS: {name} is missing its ; XBUS_GATE marker")
            hkb = os.environ.get("HKB") == "1"
            print(f"  XBUS: {name} -- {n} scratch refs moved to 0x{XBUS_BASE:05x}, "
                  f"housekeeping gated to payload {'B  *** HKB=1 DIAGNOSTIC ***' if hkb else 'A'}")
            return src

        # DELAY SERVER is dropped for this test -- it is an untested first
        # draft and the architecture question needs only a SERVER and a SENDER.
        # Its words are what pays for the gates (historical sizing: 507 words
        # against a region that then had 11 free).
        if send_src is not None:
            send_src = xbus(send_src, "SEND", "notfirst")
        # A PROBE build replaces the reverb's engine with a diagnostic that is
        # not a bus client at all: it has no scratch literals to relocate and
        # no housekeeping to gate, so xbus() would refuse it for lacking the
        # very things it correctly does not have. That refusal is what made
        # PROBE/XPROBE/TPROBE unbuildable in the one layout where they fit --
        # the layout that stubs the delay and leaves room for them.
        #
        # The guard stays exactly as strict for every real engine: this skips
        # the treatment for a substituted probe source, it does not weaken the
        # check for anything that is actually on the bus.
        if reverb_src is None:
            pass                    # this remix carries no reverb at all
        elif not _REVERB_IS_PROBE:
            reverb_src = xbus(reverb_src, "REVERB SERVER", "bus_notfirst")
        else:
            print("  XBUS: REVERB SERVER is a PROBE -- no bus scratch to move, "
                  "no housekeeping to gate")
        # ...except under DEV, where the delay IS present and must reach the
        # same relocated scratch as everyone else -- 14 scratch refs and a
        # ; XBUS_GATE marker are already in modules/busdelay/delay_server.asm, and its
        # housekeeping block exits to bus_notfirst exactly like the reverb's.
        # A delay that still read Y:0x900 would find an empty accumulator and
        # render silence, which is the failure this hatch exists to prevent.
        # ...and under SPEC for the same reason: payload B's BusDelay IS a real
        # server reading the shared accumulator, so it needs the identical
        # relocation. Its housekeeping gate is what keeps payload B from
        # zeroing buffers payload A owns.
        if (DEV or SPEC) and delay_src is not None:
            delay_src = xbus(delay_src, "DELAY SERVER", "bus_notfirst")

    # Every source now carries a $30000 that must be substituted per payload,
    # not just DELAY SERVER's Y base -- the gate above uses the same literal as
    # its payload discriminator, which is why this count is 2 under XBUS.
    # Plain build: 1 (the Y base). XBUS: 0, the source is a stub. XBUS+DEV: 2 --
    # the Y base AND the payload-discriminator literal the gate injection just
    # added, and _sub below is meant to rewrite BOTH (base -> 0x38000 is
    # correct for payload B's delay; discriminator -> 0x38000 is what makes the
    # gate compare equal there).
    # Was 2 under XBUS+DEV/SPEC when the gate injection added a second
    # $30000 as its payload discriminator. The gate is emitted per payload now
    # and carries no literal, so only the Y base remains.
    _want = (1 if DEV or SPEC else 0) if os.environ.get("XBUS") == "1" else 1
    if delay_src is not None and ybase_lit.count(delay_src) != _want:
        sys.exit(f"expected exactly {_want} $30000 literal(s) in the DELAY source")
    _delay_lit_want = _want
    return XBUS_BASE, _delay_lit_want, delay_src, mode_env, reverb_src, send_src


def _demand_guards(rdw_p, _loader_check, guard_records, loader_next, window_records):
    """The demand loader's stub and the reverb guard, placed from `loader_next` on."""
    stub_syms = {}
    if DEMAND:
        # one stub body for every demand effect; INIT[id] is `init`, PROCESS[id] a trampoline that names the entry
        _tr = "".join(f"dls_p{k}:\n        move    #>${DL_ENTRY + DL_STRIDE * k:x},x0\n        move    x0,x:>$3f4c\n        bra     proc\n"
                      for _dk2, k in DEMAND.items() if not remix_modules()[_dk2].dsp.hooks)   # a hooked one has no id
        _sw, stub_syms = assemble_syms(pathlib.Path("modules/dlcopy/dlstub.asm").read_text().replace("; TRAMPOLINES\n", _tr),
                                       loader_next, label="demand stub")
        _loader_check("demand stub", loader_next, len(_sw))
        window_records["demand stub"] = (loader_next, list(_sw))
        print(f"  demand stub   P:0x{loader_next:05x}..0x{loader_next + len(_sw):05x} ({len(_sw)} words)")
        loader_next += len(_sw)
    guard_syms = {}
    if GUARD:
        # One body (modules/dlcopy/dlwrap.asm) for both payloads, behind each payload's trampolines; the
        # trampolines hold the stock entries, which differ between payloads, and point at the body.
        _body_src = pathlib.Path("modules/dlcopy/dlwrap.asm").read_text()
        if _body_src.count("        do      #4,>dw_next\n") != 1:
            sys.exit("modules/dlcopy/dlwrap.asm: dw_over's entry loop (`do #4,>dw_next`) is not where the build expects it")
        _body_src = _body_src.replace("        do      #4,>dw_next\n", f"        do      #{DL_SLOTS},>dw_next\n")

        # Each reverb's record, per payload: its stock init, its stock proc, its extent (one more than the highest word it
        # writes above its base). The trampolines only name a record; two loaders, shared by both payloads, copy it into
        # the cells the body reads (x:$3fd1 the stock entry, x:$3fd2 the extent, x:$3fd3 the stock init) and enter the
        # body. The records follow the code as data, read with `move p:(r5)+` (the window is one memory on the chip, and
        # dsp_host keeps P, where the upload puts them). r5 is free at both entries: the body writes it before any stock code runs.
        _recs = []
        for _tag in ("A", "B"):
            for _n, _gk in enumerate(GUARD):
                _gid = stock_mod.BY_KEY[_gk].menu.fx2_id
                _gi, _gq = rdw_p(PP[_tag]["xtab"] + _gid * 3), rdw_p(PP[_tag]["xtab"] + (PROC_OFF + _gid) * 3)
                _gx = stock_mod.SLOT_EXTENT[_gk] + 1
                guard_records[f"{_gk}:{_tag}"] = {"stock_init": _gi, "stock_proc": _gq, "extent": _gx}
                _recs += [_gi, _gq, _gx]

        def _tramps(rec_at, body_init, body_proc):
            out = []
            for _p, _tag in enumerate(("a", "b")):
                for _n in range(len(GUARD)):
                    _r = rec_at + 3 * (_p * len(GUARD) + _n)
                    out.append(f"dwi{_tag}{_n}:\n        move    #>${_r:x},r5\n        bra     dwlqi\n"
                               f"dwp{_tag}{_n}:\n        move    #>${_r:x},r5\n        bra     dwlqp\n")
            out.append("dwlqi:\n        move    p:(r5)+,x0\n        move    x0,x:>$3fd1\n"
                       "        move    p:(r5)+,x0\n        move    p:(r5)+,x0\n        move    x0,x:>$3fd2\n"
                       f"        move    #>${body_init:x},r2\n        jmp     (r2)\n"
                       "dwlqp:\n        move    p:(r5)+,x0\n        move    x0,x:>$3fd3\n"
                       "        move    p:(r5)+,x0\n        move    x0,x:>$3fd1\n"
                       "        move    p:(r5)+,x0\n        move    x0,x:>$3fd2\n"
                       f"        move    #>${body_proc:x},r2\n        jmp     (r2)\n")
            return "".join(out)

        # the code's length does not depend on the records' or the body's address (all immediates are 24-bit)
        _lt = len(assemble_syms(_tramps(0x30000, 0x30000, 0x30000), loader_next, label="guard trampolines")[0])
        _rat = loader_next + _lt
        _bat = _rat + len(_recs)
        _bw, _bs = assemble_syms(_body_src, _bat, label="reverb guard body")
        _tw, _ts = assemble_syms(_tramps(_rat, _bs["init"], _bs["proc"]), loader_next, label="guard trampolines")
        if len(_tw) != _lt:
            sys.exit("guard trampolines: the code changed length with its addresses")
        _loader_check("reverb guard trampolines", loader_next, len(_tw) + len(_recs))
        window_records["guard trampolines"] = (loader_next, list(_tw) + _recs)
        for _tag in ("A", "B"):
            guard_syms[_tag] = {}
            for _n, _gk in enumerate(GUARD):
                guard_syms[_tag][f"dwi_{_n}"] = _ts[f"dwi{_tag.lower()}{_n}"]
                guard_syms[_tag][f"dwp_{_n}"] = _ts[f"dwp{_tag.lower()}{_n}"]
                guard_records[f"{_gk}:{_tag}"].update(init=guard_syms[_tag][f"dwi_{_n}"], proc=guard_syms[_tag][f"dwp_{_n}"])
        _loader_check("reverb guard body", _bat, len(_bw))
        window_records["guard body"] = (_bat, list(_bw))
        print(f"  reverb guard  trampolines P:0x{loader_next:05x}..0x{_rat:05x} ({_lt} words), records P:0x{_rat:05x}..0x{_bat:05x} "
              f"({len(_recs)} words), body P:0x{_bat:05x}..0x{_bat + len(_bw):05x} ({len(_bw)} words)")
        loader_next = _bat + len(_bw)
    return guard_syms, loader_next, stub_syms


def _write_image(img, _virt, _appends, dev_delay, mode_env, out, probe):
    """The finished image, its .remix note and, under DEV, the memory dump."""
    if ID_SPACE == 64:
        try:
            _id_report = idspace.convert(img, _virt, pathlib.Path("out/idspace"))
        except idspace.Refusal as _e:
            sys.exit(f"remix {REMIX.name!r}: id_space=64 cannot be applied: {_e}")
        for _l in _id_report:
            print(_l)

    # ... and after everything is written but the appends.
    _kept = keep_mod.violations(img, BASE, [remix_modules()[k] for k in REMIX.modules])
    if _kept:
        sys.exit("this build wrote bytes a module keeps stock:\n  " + "\n  ".join(_kept))

    _grown = ""
    for _aname, _append in _appends:
        img.extend(_append)
        _grown += f" (+{len(_append):,} B {_aname} appended)"
    out.write_bytes(bytes(img))
    out.with_suffix(".remix").write_text(
        f"{REMIX.name} {hashlib.sha256(bytes(img)).hexdigest()}\n")
    d = sum(1 for x, y in zip(IMG.read_bytes(), img) if x != y)
    note = _grown
    if mode_env is not None:
        note = "   *** DIAGNOSTIC, MODE FORCED -- DO NOT FLASH ***"
    elif probe == "silence":
        note = ("   *** DIAGNOSTIC DELAY PROBE -- flashable, but stock DELAY "
                "writes SILENCE. Not a product build. ***")
    elif probe == "send":
        note = ("   *** DIAGNOSTIC DELAY PROBE -- flashable; stock DELAY's "
                "slot runs SEND. Not a product build. ***")
    elif probe == "stock":
        note = ("   *** CONTROL BUILD -- DELAY in the menu, dispatch STOCK. "
                "Flash this FIRST. Not a product build. ***")
    elif DEV:
        note = ("   *** DEV BUILD -- local render only, DO NOT FLASH "
                "(CHORUS is overwritten). ***")
    print(f"\n{out}: {len(img):,} bytes, {d} changed" + note)

    if DEV:
        # Dump payload A straight away. The whole point of the hatch is that
        # send_probe.py / render_reverb.py can drive the delay, and both take a
        # .mem -- making the developer remember a separate dsp_modmap
        # incantation after every build is how the hatch stops being used.
        import dsp_modmap
        mem = pathlib.Path("out/dsp/mem_dev_A.mem")
        mem.parent.mkdir(parents=True, exist_ok=True)
        dsp_modmap.dumpmem(bytes(img), ["A", str(mem)])
        if dev_delay is not None:
            # The delay's code is not IN the payload (no record slack; see
            # DEV_DELAY_P) -- append its module record to the dump, the same
            # [u8 space][u32 addr][u32 count][count*u32] format dumpmem
            # writes. Absent under DEV+SPEC, where payload A legitimately
            # carries no delay and dev_delay stays None.
            import struct
            term = struct.pack("<BII", 0xff, 0, 0)
            blob = mem.read_bytes()
            if not blob.endswith(term):
                sys.exit("mem dump does not end with the 0xff terminator "
                         "record -- dumpmem's format changed under us")
            with open(mem, "wb") as fh:
                fh.write(blob[:-len(term)])
                fh.write(struct.pack("<BII", 0, DEV_DELAY_P, len(dev_delay)))
                for w in dev_delay:
                    fh.write(struct.pack("<I", w))
                fh.write(term)
            print(f"  + DELAY SERVER record appended to the dump: "
                  f"P:0x{DEV_DELAY_P:05x} ({len(dev_delay)} words)")
        if "DELAY SERVER" in NEW_IDS:
            print(f"\nDEV hatch ready. All three servers are real in payload A:\n"
                  f"  python3 tools/harness/send_probe.py --mem {mem}\n"
                  f"  python3 tools/harness/render_reverb.py loop.wav --mem {mem}\n"
                  f"DELAY SERVER is id 0x{NEW_IDS['DELAY SERVER']:02x}; "
                  f"send_probe's entry_points() resolves it from the dump.")
        else:
            print(f"\nDEV dump ready ({REMIX.name} carries no DELAY SERVER):\n"
                  f"  drive dsp_host against {mem} directly, or through "
                  f"send_probe for the modules it knows.")


def _patch_payload_boot(tag, rdw_p_at, wrw_p_at):
    """The stock patches, and payload A's boot zero loop cut short of the window code."""
    # Stock's core 1 -> core 0 mailbox is at X:0x37F00 in every image,
    # and payload B's boot zero loop covers it
    # (remix.dsp_ranges.STOCK_PATCHES).
    for _pt, _pa, _stock, _new, _what in dsp_ranges.STOCK_PATCHES:
        if _pt != tag:
            continue
        if rdw_p_at(_pa) != _stock:
            sys.exit(f"payload {tag}: P:0x{_pa:05x} ({_what}) holds "
                     f"{rdw_p_at(_pa):06x}, not stock {_stock:06x}; refusing")
        wrw_p_at(_pa, _new)
    if tag == "A" and WINDOW:
        # ⚠️ PAYLOAD A'S BOOT CODE ZEROES THE WINDOW AFTER THE UPLOAD. P:0x40-0x49 is one
        # `do` over y:(r4)+ (Y:0x4000..0xBFFF) and y:(r5)+ (Y:0x30000..0x37FFF), 0x8000 words each,
        # so a record of the upload placed in the window is wiped before the effect first runs
        # (25 Oct 2026: the port runs zeros there and faults). The count goes down to the
        # lowest window address, which leaves the words above it, and the same number at
        # the end of Y:0x4000..0xBFFF, unzeroed on core 0. Payload B's loop (widened above)
        # clears 0x37F00 up, so the mailbox and the tail of A's half stay zeroed.
        # (a Remix.window_demand effect is not uploaded, so its address does not stop the loop)
        _zn = min(_a for _k, _a in WINDOW.items() if _k.removesuffix(":B") not in DEMAND) - 0x30000
        _zl = 0x30000 + _zn
        from remix import dsp_ranges as _dr2
        for _o in _dr2.owners(remix_registry.selected(REMIX)):
            # the bus scratch is exempt: the servers' position-0 housekeeping clears the rotating
            # buffers every frame (reverb_server.asm, delay_server.asm), and their warm-up zeroes the rest
            if (_o.domain == "shared" and _o.owner not in WINDOW_KEYS and _o.owner != "the bus"
                    and _o.end > _zl and _o.start < 0x37F00):
                sys.exit(f"Remix.window: payload A's boot zero loop would stop at "
                         f"0x{_zl:05x}, and {_o.owner}'s {_o.what} "
                         f"(0x{_o.start:05x}..0x{_o.end:05x}) needs zeroing")
        if rdw_p_at(0x41) != 0x008000:
            sys.exit(f"payload A: P:0x00041 (boot zero count, move #>$8000,b) holds "
                     f"{rdw_p_at(0x41):06x}, not stock 008000; refusing")
        wrw_p_at(0x41, _zn)
        print(f"  WINDOW        payload A's boot zero loop (P:0x00041) counts 0x{_zn:05x}, not "
              f"0x08000: it stops at Y:0x{_zl:05x}, and at Y:0x{0x4000 + _zn:05x} of "
              f"0x4000..0xbfff (the rest is not zeroed on core 0)")


def _harvested_region(tag, mods, _tail, room=0):
    """The P words of the effects on neither chooser: their records, and the runs they form."""
    # ---- the servers pack into the HARVESTED effects' code -----------
    # The donor region is not a place, it is a choice: the thirteen DSP
    # effects are contiguous, so any unbroken run of them is placeable
    # ground (schema.Remix.harvest, stock.p_spans), less the routines a
    # kept effect calls inside it (stock.pinned). `DEFAULT_HARVEST` is the three reverbs, which is
    # what every remix did before -- so a default selection
    # writes the same bytes it always has (refhash).
    #
    # DEV=1 adds CHORUS, which sits immediately BELOW PLATE; the
    # contiguity assert is what proves that rather than assuming it.
    # Dev-only; the flashable build leaves CHORUS alone unless a remix
    # asks for it.
    # ⚠️ DERIVED FROM THE TWO CHOOSERS. An effect on neither is one this
    # remix does not want, and giving up its words is the same decision
    # -- see stock.harvested(). The largest contiguous run of them is the
    # region; the rest are simply unlisted and keep their code.
    _listed = _harvest_listed()
    # ⚠️ IN ADDRESS ORDER. DEV's CHORUS sits BELOW the reverbs, and the
    # report lists the donors in this order -- appending it put CHORUS
    # last and changed every DEV case's report hash (refhash caught it).
    _derived = stock_mod.region_of(stock_mod.harvested(_listed))
    _dev_chorus = DEV and "CHORUS" not in _derived
    _harvest = sorted(
        set(_derived)
        # DEV takes CHORUS whether or not a chooser lists it -- that is
        # the hatch's whole point, and why a DEV build is never flashed
        # ("taking CHORUS costs FX1 its chorus", the module docstring).
        | ({"CHORUS"} if DEV else set()),
        key=lambda k: stock_mod.p_spans(tag)[k][0])
    _tail_here = [] if _harvest else [
        k for k in CARRIED + HOOKED if _MODS[k].dsp is not None
        and _MODS[k].dsp.tail and tag in _MODS[k].dsp.payloads]
    if _tail_here != _tail.get(tag, []):
        sys.exit(f"payload {tag}: the tail plan ({_tail.get(tag)}) and the "
                 f"harvest ({_harvest}) disagree -- _tail_plan and this pass "
                 f"derive the region differently")
    if not _harvest:
        # Nothing harvested is the honest default for a stock chooser --
        # every word belongs to a stock effect that is using it -- but a
        # module of ours has to go somewhere.
        # A FULLY PINNED section needs no region at all: its words come
        # out of stock's dead interrupt vectors (schema.DspSection.pins),
        # which is what lets an image that keeps every stock effect carry
        # REMIX SWITCH. Only sections that still want region words count.
        # A TAIL section (schema.DspSection.tail) goes above the
        # payload's code in a record of its own (_tail_plan).
        _need = [m for m in ([m for m in _SEL if m.dsp is not None]
                             + [_MODS[k] for k in HOOKED])
                 if not m.dsp.pins and not m.dsp.tail and m.key not in WINDOW_KEYS]
        if _need:
            sys.exit(f"payload {tag}: nothing is harvested, so there is "
                     f"nowhere to place "
                     f"{', '.join(sorted(m.key for m in _need))}. Name "
                     f"the stock effects whose words this remix may take "
                     f"Take one off both choosers to give up "
                     f"its words.")
    _sp = stock_mod.p_spans(tag)
    for _k in _harvest:
        if _k not in _sp:
            sys.exit(f"harvest={_k!r}: not a stock effect with DSP code "
                     f"in payload {tag} (have: "
                     f"{', '.join(sorted(_sp))})")
    # ⚠️ EVERY RECORD INSIDE A HARVESTED SPAN, not one per effect. PHASER
    # is FIVE records -- its true extent runs 41 words past the one that
    # bears its name, into four small blocks it enters by falling off its
    # own end (docs/firmware/DSP.md s8) -- so keying the region by effect would
    # have placed 157 of its 207 words and left the rest as a hole in the
    # middle of the stream.
    _want = [_sp[k] for k in _harvest]
    region = sorted((m for m in mods if m[0] == 0
                     and any(a <= m[1] < a + n for a, n in _want)),
                    key=lambda m: m[1])
    _have = sum(m[2] for m in region)
    if _have != sum(n for _a, n in _want):
        sys.exit(f"payload {tag}: the harvested spans cover "
                 f"{sum(n for _a, n in _want)} words but their P records "
                 f"total {_have} -- the module map and stock.p_spans "
                 f"disagree")
    # Words inside the harvest that a kept effect still runs (DARK REV's
    # call into SPRING's span, stock.pinned) are cut out of the records,
    # so the stream is placed around them.
    def _cut_out(region, _pa, _pn):
        _cut = []
        for _sp_, _a, _c, _o in region:
            if _a + _c <= _pa or _pa + _pn <= _a:
                _cut.append((_sp_, _a, _c, _o))
                continue
            if _a < _pa:
                _cut.append((_sp_, _a, _pa - _a, _o))
            if _pa + _pn < _a + _c:
                _e = _pa + _pn
                _cut.append((_sp_, _e, _a + _c - _e, _o + (_e - _a) * 3))
        return _cut

    def _runs_of(region):
        runs = []
        for _rec in region:
            if runs and runs[-1]["base"] + runs[-1]["words"] == _rec[1]:
                runs[-1]["words"] += _rec[2]
            else:
                runs.append({"base": _rec[1], "words": _rec[2]})
        return runs

    # ROOM 2 (_place_payload_room): a pinned routine that stock.relocation
    # can move goes to the top of its run instead, and its kept callers
    # follow it, so the run stays whole. Only a payload that does not
    # place otherwise gets here.
    _hooked = _hook_sites(tag) if room >= 2 else frozenset()
    _movable = []
    for _pa, _pn, _pk, _pc in stock_mod.pinned(tag, _harvest):
        if room >= 2 and not _hooked & set(range(_pa, _pa + _pn)) \
                and not isinstance(stock_mod.relocation(tag, _pa, _pn, _pa + 1, _harvest), str):
            _movable.append((_pa, _pn, _pk, _pc))
            continue
        region = _cut_out(region, _pa, _pn)
        print(f"payload {tag}: P:0x{_pa:05x}+{_pn} kept ({_pk}'s words, "
              f"called by {_pc})")
    moves = []
    for _pa, _pn, _pk, _pc in sorted(_movable, reverse=True):
        _top = next(r["base"] + r["words"] for r in _runs_of(region)
                    if r["base"] <= _pa < r["base"] + r["words"])
        _dest = _top - _pn
        if _dest == _pa:
            # already at the top of its run: it stays where it is
            region = _cut_out(region, _pa, _pn)
            print(f"payload {tag}: P:0x{_pa:05x}+{_pn} kept ({_pk}'s words, "
                  f"called by {_pc})")
            continue
        _plan = stock_mod.relocation(tag, _pa, _pn, _dest, _harvest)
        if isinstance(_plan, str):
            sys.exit(f"payload {tag}: P:0x{_pa:05x}+{_pn} ({_pk}'s words) moves "
                     f"at one address and not at P:0x{_dest:05x}: {_plan}")
        region = _cut_out(region, _dest, _pn)
        moves.append((_pa, _pn, _dest, _pk, _pc, *_plan))
    runs = _runs_of(region)
    for _r in runs:
        _r["cursor"] = _r["base"]
    return _dev_chorus, _harvest, _listed, _sp, region, runs, moves


def _hook_sites(tag):
    """P words a selected module's DspHook or DspOverride rewrites on payload `tag`."""
    out = set()
    _all = remix_modules()
    for _k in sorted(set(REMIX.modules) | set(HOOKED) | set(CARRIED)):
        _m = _all.get(_k)
        if _m is None:
            continue
        for _h in (_m.dsp.hooks if _m.dsp is not None else ()):
            if _h.on(tag):
                out |= {_h.site_on(tag), _h.site_on(tag) + 1}
        for _o in getattr(_m, "dsp_overrides", ()):
            if _o.site_on(tag) is not None:
                out |= {_o.site_on(tag), _o.site_on(tag) + 1}
    return frozenset(out)


def _payload_sources(tag, pp, XBUS_BASE, _delay_lit_want, delay_src, reverb_src, send_src):
    """Every module's DSP source as this payload assembles it, and the order to place them in."""
    # SEND first, DELAY SERVER last so the trailing free words belong to
    # the algorithm still to be designed.
    # Under XBUS every source carries the payload discriminator, so all
    # three get the substitution rather than DELAY SERVER alone.
    # Under XBUS the SENDER and SERVER carry the payload discriminator, so
    # they get the substitution; the delay slot is a bare stub.
    _sub = lambda s: ybase_lit.substitute(s, pp['ybase'])
    _x = os.environ.get("XBUS") == "1"

    # ---- ROTLATCH: resolve this block's write offset, per payload ------
    _rot = XBUS_BASE if os.environ.get("XBUS") == "1" else 0x900

    # ---- the XBUS payload gate, emitted per payload --------------------
    # Exactly ONE payload housekeeps. The other is sent straight to its
    # notfirst label so it still finds this block's buffers but never flips
    # the rotation or clears anything -- both cores number their instances
    # from zero, so without this each core's position 0 would believe it is
    # the housekeeper and they would flip the shared rotation twice a block.
    # HKB=1 swaps which payload is gated (a DIAGNOSTIC, never shipped).
    _GATE_LABEL = {"SEND": "notfirst", "REVERB SERVER": "bus_notfirst",
                   "DELAY SERVER": "bus_notfirst"}
    _hkb = os.environ.get("HKB") == "1"

    def _marker_once(src, name, marker):
        if src.count(marker) != 1:
            sys.exit(f"{name}: the {marker.strip()} marker must appear exactly "
                     f"once (found {src.count(marker)}; a comment that spells "
                     f"it counts)")

    def _gate(src, name):
        if "; XBUS_GATE" not in src:
            return src
        _marker_once(src, name, "; XBUS_GATE")
        # DEV places the delay in payload A but it must behave as payload B
        # -- it is not the housekeeper there either; SEND's self-healing
        # election covers that, exactly as on hardware.
        gated = (tag == ("A" if _hkb else "B")) or (DEV and name == "DELAY SERVER")
        label = _GATE_LABEL[name]
        if not gated:
            return src.replace("; XBUS_GATE",
                               f";  (payload {tag} housekeeps: no gate emitted)", 1)
        # ⚠️ EXCISED, NOT BRANCHED OVER. Until then the
        # gated payload carried the whole housekeeping block behind a
        # 2-word `bra <label>`: 72 dead words in SEND, 70 in the delay,
        # on a payload that was at FREE 5 once and 193 the day this
        # landed. The block runs from the marker to its exit label and
        # nothing outside it reaches in -- checked HERE, not assumed:
        # every label the span defines must be referenced only inside
        # it, and every r7 slot it STORES must be read nowhere outside
        # (SEND's last-seen rotation at r7+$68 and the delay's at
        # r7+$88 are the block's own; the delay's later r7+$68 is its
        # LineR base, a different slot in a different file). The exit
        # label itself is kept: the block below it is the everyone-path.
        # Behaviourally identical to the bra: the branch was
        # unconditional, so no instruction in the span could execute.
        i = src.index("; XBUS_GATE")
        j = src.find(f"\n{label}:", i)
        if j < 0:
            sys.exit(f"XBUS: {name}: no `{label}:` after its ; XBUS_GATE marker")
        j += 1                              # keep the exit label's line
        span, rest = src[i:j], src[:i] + src[j:]
        _code = lambda s: "\n".join(l.split(";", 1)[0] for l in s.splitlines())
        _rest_code = _code(rest)
        for lab in re.findall(r"^([A-Za-z_]\w*):", _code(span), re.M):
            if re.search(rf"\b{re.escape(lab)}\b", _rest_code):
                sys.exit(f"XBUS: {name}: label `{lab}` inside the gated "
                         f"housekeeping block is referenced outside it -- "
                         f"the block cannot be excised")
        for slot in set(re.findall(r",x:\(r7\+\$([0-9a-f]+)\)", _code(span))):
            if re.search(rf"x:\(r7\+\${slot}\)", _rest_code):
                sys.exit(f"XBUS: {name}: r7+${slot} is stored by the gated "
                         f"housekeeping block and read outside it -- "
                         f"the block cannot be excised")
        _n = sum(1 for l in _code(span).splitlines()
                 if l.strip() and not re.match(r"^\w+:\s*$", l.strip()))
        return (src[:i]
                + f";  payload {tag} never housekeeps: the housekeeping "
                  f"block ({_n} instructions, marker -> {label}) is "
                  f"EXCISED by build_bus.py, not branched over\n"
                + src[j:])

    def _rotinit(src, name, slot):
        """Seed the client's block label at init. PAYLOAD B ONLY."""
        if "; ROTINIT" not in src:
            return src
        _marker_once(src, name, "; ROTINIT")
        as_b = (tag == "B") or (DEV and name == "DELAY SERVER")
        if as_b and "AUX FRAME" in REMIX.modules and name in ("SEND", "DELAY SERVER"):
            # aux_label writes the label every frame: nothing to seed.
            return src.replace("; ROTINIT", "", 1)
        if not as_b:
            return src.replace("; ROTINIT",
                               f";  (payload {tag} reads the shared word "
                               f"every block: nothing to seed)", 1)
        body = "\n".join([
            "        move    r7,a                ; ROTINIT (payload B)",
            "        move    #>$6200,x0",
            "        cmp     x0,a",
            "        blt     seedskip            ; an FX1 slot: seed nothing",
            f"        move    y:>${_rot:x},a",
            "        and     #>$70,a",
            f"        move    a,x:(r7+${slot:02x})",
            "seedskip:"])
        return src.replace("; ROTINIT", body, 1)

    def _rotlatch(src, name, slot):
        if "; ROTLATCH" not in src:
            return src
        _marker_once(src, name, "; ROTLATCH")
        # DEV places the delay in payload A but it behaves as payload B in
        # every other respect (its gate compares equal, so it never
        # housekeeps) -- so it takes payload B's body wherever it sits.
        as_b = (tag == "B") or (DEV and name == "DELAY SERVER")
        if as_b and "AUX FRAME" in REMIX.modules:
            # AUX FRAME's aux_label writes this block's label into the
            # delay's own slot at the frame head, before any track runs:
            # the delay already holds it, and a SEND copies it.
            body = "" if name == "DELAY SERVER" else "\n".join([
                "        move    x:>$36620,a",
                f"        move    a,x:(r7+${slot:02x})"])
        elif as_b:
            # Core 1 cannot read the flip's phase, so a client never
            # labels a block from the shared word: it COUNTS its own
            # blocks from a seed read at init (ROTINIT) and only checks
            # the count against the rotation R. A difference of one
            # either way is kept (the seed was read before or after a
            # flip; a block is in flight); two or more means the client
            # lost blocks or holds boot garbage, and it snaps to R. A
            # count cannot flap with the phase, and a label one off in
            # either direction is what the eight buffers absorb
            # (send_client.asm's map). 22 Sep 2026; before it the core
            # tracked R and advanced at position 0, and a lead of one
            # was kept as the pre-flip phase for ever (images 40-47).
            body = "\n".join([
                "        move    x:(r7+$67),a        ; ROTLATCH: payload B, this client's own count",
                "        tst     a",
                "        bne     rotdone             ; not the block's first call",
                f"        move    x:(r7+${slot:02x}),a       ; last block's label",
                "        add     #>$10,a             ; + one block",
                "        and     #>$70,a",
                "        move    a1,x1",
                "        move    x1,a                ; A2-clean: x1 = L",
                f"        move    y:>${_rot:x},b         ; R, the shared rotation, pre- or post-flip",
                "        and     #>$70,b",
                "        move    b1,x0               ; x0 = R",
                "        sub     x0,a",
                "        and     #>$70,a             ; d = L - R mod 8",
                "        move    a1,y0",
                "        move    y0,a",
                "        tst     a",
                "        beq     rotkeep             ; d = 0: aligned",
                "        move    #>$10,y0",
                "        cmp     y0,a",
                "        beq     rotkeep             ; d = +1: R read before its flip, or a lead of one",
                "        move    #>$70,y0",
                "        cmp     y0,a",
                "        beq     rotkeep             ; d = -1: seeded before a flip, or a lag of one",
                "        move    x0,x1               ; anything else: snap to R",
                "rotkeep:",
                "        move    x1,a",
                f"        move    a,x:(r7+${slot:02x})",
                "rotdone:",
                f"        move    x:(r7+${slot:02x}),a"])
        else:
            body = "\n".join([
                f"        move    y:>${_rot:x},a       ; ROTLATCH: payload A is in",
                "        and     #>$70,a             ; lockstep with the flip, so",
                f"        move    a,x:(r7+${slot:02x})       ; the shared word is stable"])
        out = src.replace("; ROTLATCH", body, 1)
        # Guard the trap above: under XBUS no bare $9xx may survive, in the
        # body or anywhere else. A stale one reads core-private memory.
        if os.environ.get("XBUS") == "1" and re.search(r"\$9[0-9a-f]{2}\b", body):
            sys.exit(f"ROTLATCH: {name}'s body still has an unrelocated "
                     f"$9xx literal -- it would read core-private Y")
        return out

    def _sendtap(src, name):
        """With AUX CONTROL, SEND follows the mixer's TAP: its level is scaled
        by what control.asm's ax_gains leaves per track at Y:0x36092 (1/4 less
        the MAIN gain; 0 = PRE). 1/4 is unity, so two of the three bits of bus
        headroom come from the gain."""
        if name != "SEND":
            return src
        for marker in ("; SENDTAP_DEL", "; SENDTAP_REV"):
            _marker_once(src, name, marker)
        if "AUX CONTROL" not in REMIX.modules:
            return src.replace("; SENDTAP_DEL\n", "").replace("; SENDTAP_REV\n", "")
        scale = ["        move    y:(r3)+,x0",
                 "        move    #>$200000,a",
                 "        sub     x0,a",
                 "        move    a,x0",
                 "        mpy     x0,y1,a",
                 "        move    a,y1"]
        # r7 = 0x6200 + 0x300 x position; payload A holds T5-T8
        cells = 0x36092 + (12 if tag == "A" else 0) - 0x62
        point = ["        move    r7,a",
                 "        asr     #$8,a,a",
                 "        move    a1,x0",
                 "        move    x0,a",
                 f"        add     #>${cells:x},a",
                 "        move    a,r3",
                 "        move    #>$ffffff,m3",
                 "        nop"]
        shift = "        asr     #$3,a,a"
        if src.count(shift) != 2:
            sys.exit(f"{name}: expected two headroom shifts, found {src.count(shift)}")
        return (src.replace("; SENDTAP_DEL", "\n".join(point + scale))
                   .replace("; SENDTAP_REV", "\n".join(scale))
                   .replace(shift, "        asr     #$1,a,a"))

    # ⚠️ NOT assigned back to send_src/delay_src: this loop runs once per
    # payload, and mutating the module-level source would make payload B
    # substitute into payload A's already-substituted text. The result is
    # threaded through `plan` below as a local instead.
    # ⚠️ Substituted unconditionally, not only under XBUS: the sites that
    # read the resolved slot exist in every build, so leaving the marker
    # as a bare comment would have them reading an uninitialised r7 word.

    def _prep(src, name, slot):
        if _x:
            src = _gate(src, name)
        if slot is not None:
            src = _rotinit(src, name, slot)
            src = _rotlatch(src, name, slot)
        return _sendtap(src, name)

    # The placement plan, built from the manifests rather than spelled
    # out. Order is DspSection.priority and it is BYTE-LOAD-BEARING: the
    # region is packed in this order, so SEND first (the fallback alias
    # needs its entry points to exist) and the delay last, so the region's
    # trailing free words belong to the algorithm still being designed.
    _texts = {}
    if send_src is not None:
        _texts["SEND"] = send_src
    if reverb_src is not None:
        _texts["REVERB SERVER"] = reverb_src
    if delay_src is not None:
        _texts["DELAY SERVER"] = delay_src
    # Any other selected module with DSP code loads straight from its
    # manifest's source. A module that is a BUS CLIENT without being one
    # of the three (a BamSep26 station: Harness.bus_client on an insert)
    # gets the one bus treatment it needs -- its `$9xx` scratch literals
    # relocated to the shared window under XBUS, exactly SEND's regex --
    # and NOT the housekeeping gate, because a station never elects (its
    # source has no XBUS_GATE marker and reads the rotation only). Its
    # ROTINIT / ROTLATCH markers are substituted by _prep like SEND's.
    # It MAY also declare its own DEV repro hooks below -- the generic version of the arms the three
    # core sources have at the top of main().
    for _k in CARRIED + [k for k in HOOKED if tag in _MODS[k].dsp.payloads]:
        if _k in STOCK_DSP and tag not in _MODS[_k].dsp.payloads:
            continue
        if _k not in _texts and _k in ASM_SRC:
            _src_k = pathlib.Path(ASM_SRC[_k]).read_text()
            _mk = remix_modules().get(_k)
            if (_mk is not None and _mk.dsp is not None and _mk.dsp.subst
                    and ASM_SRC[_k] == _mk.dsp.asm):
                try:
                    _src_k = _mk.dsp.source_for(tag, _src_k)
                except ValueError as _e:
                    sys.exit(f"payload {tag}: {_k}: {_e}")
                print(f"  SUBST: {_k} payload {tag} -- "
                      + ", ".join(f"{a} -> {b}" for a, b
                                  in sorted(_mk.dsp.subst[tag].items())))
            if _mk is not None and _mk.harness is not None and _mk.harness.key_tap:
                for _mark in ("; KEYTAP_PRE\n", "; KEYTAP_BEGIN\n", "; KEYTAP_END\n"):
                    if _src_k.count(_mark) != 1:
                        sys.exit(f"{_k}: a keybus reader carries exactly one {_mark.strip()!r} line")
                if _mk.harness.key_tap in REMIX.modules:
                    _src_k = _src_k.replace(
                        "; KEYTAP_PRE\n",
                        "        tst     a\n"
                        "        beq     ch_kself                ; SELF\n"
                        "        move    x:(r7+$25),b\n"
                        "        tst     b\n"
                        "        bne     ch_kself                ; the master keys on its own input\n"
                        "        bra     ch_kbus                 ; the keybus\n")
                else:
                    _src_k = re.sub(r"; KEYTAP_BEGIN\n.*?; KEYTAP_END\n", "", _src_k,
                                    flags=re.S).replace("; KEYTAP_PRE\n", "")
            if (_mk is not None and _mk.harness is not None
                    and _mk.harness.bus_reader and _src_k.count("; NOBUS_KEY\n") != 1):
                sys.exit(f"{_k}: a bus reader carries exactly one '; NOBUS_KEY' line")
            if (_mk is not None and _mk.harness is not None and _mk.harness.bus_reader):
                # No server in the remix means no delay host to publish the
                # level: KEY = T1 keys on the track's own input. Without this
                # the literals below would read whatever a stock effect's
                # buffer holds at that address.
                _has_server = any(getattr(_MODS.get(_m), "harness", None) is not None
                                  and _MODS[_m].harness.is_server for _m in REMIX.modules)
                _src_k = _src_k.replace(
                    "; NOBUS_KEY\n",
                    "" if _has_server else
                    "        bra     ch_kself                ; no bus server in this remix: KEY T1 is SELF\n")
            if (_x and _mk is not None and _mk.harness is not None
                    and (_mk.harness.bus_client or _mk.harness.bus_reader)):
                _n9 = len(re.findall(r"\$9[0-9a-f]{2}\b", _src_k))
                if not _n9:
                    sys.exit(f"XBUS: {_k} is a bus client with no bus scratch "
                             f"literals to move")
                _src_k = re.sub(r"\$9([0-9a-f]{2})\b",
                                lambda m: "$%x" % (XBUS_BASE + int(m.group(1), 16)),
                                _src_k)
                print(f"  XBUS: {_k} -- {_n9} scratch refs moved to 0x{XBUS_BASE:x}, "
                      f"a client that never housekeeps")
            _texts[_k] = _src_k

    def _ybase_check(m, src):
        if any(os.environ.get(k) for k in _VARIANT_FLAGS):
            return None
        return ybase_lit.check(m.key, src, _delay_lit_want if m.key == "DELAY SERVER" else None)

    def _ybase(m, src):
        if DEV and m.dsp.dev_pin_ybase is not None:
            _err = _ybase_check(m, src)
            if _err:
                sys.exit(_err)
            return ybase_lit.substitute(src, m.dsp.dev_pin_ybase)
        if m.dsp.ybase is YBase.ALWAYS or (m.dsp.ybase is YBase.XBUS and _x):
            _err = _ybase_check(m, src)
            if _err:
                sys.exit(_err)
            return _sub(src)
        return src

    # ---- GRAINS: BusDelay's GRAIN reader, four per line or two -------
    # A CYCLE LEVER (schema.Remix.grains). The substitution itself lives
    # in tools/remix/grains.py, imported by the PRICER too -- they
    # disagreed the first time this was written, and an image rolled to
    # two grains that `make cycles` still prices at four hides the exact
    # saving the lever exists for.
    if REMIX.grains != 4 and "DELAY SERVER" in _texts:
        from remix import grains as _grains
        try:
            _texts["DELAY SERVER"] = _grains.roll(_texts["DELAY SERVER"],
                                                  REMIX.grains)
        except ValueError as _e:
            sys.exit(f"grains={REMIX.grains}: {_e} -- the GRAIN reader "
                     f"moved under the lever")
        print(f"  GRAINS: BusDelay's GRAIN reader rolled to "
              f"{REMIX.grains} per line (offset G/2, makeup doubled)")

    if "AUX RETURNS" in REMIX.modules:
        if not _x or XBUS_BASE != 0x36000:
            sys.exit("AUX RETURNS requires XBUS at 0x36000")
        from remix.geom import aux_returns
        for key in ("DELAY SERVER", "REVERB SERVER"):
            _texts[key] = aux_returns(_texts[key])
    if "AUX FRAME" in REMIX.modules:
        from remix.geom import frame_engine
        for key in ("DELAY SERVER", "REVERB SERVER"):
            _texts[key] = frame_engine(_texts[key])

    # ---- HOSTGUARD: a HIDDEN engine runs on its host slot only --------
    # A hidden engine (schema.Remix.hidden) is hosted by the project's
    # stamp, not by the chooser. Dispatch is per id and shared by every
    # track, so an old part naming that id on another track would get a
    # SECOND instance sharing this one's hardcoded Y base -- two reverbs
    # writing one tank. The gate is r7 == 0x6200, the bank's first FX2
    # state block (docs/firmware/DSP.md "The allocator's instance model"), which
    # is exactly the condition the engines' position-0 housekeeping
    # election already uses, so the two can never disagree.
    #
    # ⚠️ SUBSTITUTED, NOT SHIPPED IN THE SOURCE, and the local render
    # harness is why: render_reverb.py runs the reverb at -r7 4, the
    # bank's SECOND slot, so a guard compiled in unconditionally would
    # render every voicing pass and every verify_roll comparison DRY.
    # It goes in only for a remix that asks, and `hidden` is the ask.
    # A module OPTS IN by carrying the marker. Hiding alone must not
    # gate anything: SEND is hidden in a remix whose FX2 pages are all
    # blank, and it still has to run on every track -- a fresh track IS
    # a send, and it does the bus housekeeping.
    # A LOCKED module (schema.Remix.locked, 22 Sep 2026) takes the same
    # body while staying in the chooser: it runs on its host slot and
    # is a dry pass elsewhere.
    for _k in list(HIDDEN) + [k for k in REMIX.locked if k not in HIDDEN]:
        if "AUX FRAME" in REMIX.modules and _k in ("DELAY SERVER", "REVERB SERVER"):
            continue
        if _k not in _texts or "; HOSTGUARD\n" not in _texts[_k]:
            continue
        if _texts[_k].count("; HOSTGUARD\n") != 1:
            sys.exit(f"{_k}: more than one ; HOSTGUARD marker")
        _texts[_k] = _texts[_k].replace("; HOSTGUARD\n", """
        move    r7,a
        move    #>$6200,x0
        cmp     x0,a
        bne     hostquit                ; not the host slot: exact dry pass
""", 1) + """
hostquit:
        rts
"""
        print(f"  HOSTGUARD: {_k} runs on r7=0x6200 only, dry elsewhere"
              + (" (locked)" if _k in REMIX.locked else ""))

    plan = tuple(
        (m.key, _prep(_ybase(m, _texts[m.key]), m.key, m.dsp.r7_latch_slot))
        for m in sorted((remix_modules()[k] for k in CARRIED + HOOKED
                         if k in _texts), key=lambda m: m.dsp.priority))
    if _x:
        _g = [n for n, t in plan if "never housekeeps" in t]
        print(f"  payload {tag}: housekeeping "
              f"{'GATED OUT of ' + ', '.join(_g) if _g else 'ENABLED (this payload housekeeps)'}")
    return _texts, plan


def _alias_unplaced_ids(pp, rdw_p, wrw_p, _dry, _omitted, absent, fb_init, fb_proc):
    """The dispatch entries of ids with no code of their own on this payload."""
    for _m in _omitted:
        # Same fail-safe on the DSP side: the id resolves to the fallback's
        # entry points rather than to whatever occupies its dispatch slot.
        wrw_p(pp["xtab"] + _m.menu.fx2_id * 3, pp["nul_i"] if _dry else fb_init)
        wrw_p(pp["xtab"] + (PROC_OFF + _m.menu.fx2_id) * 3, pp["nul_p"] if _dry else fb_proc)

    for _abs in absent:
        # The absent engine's id must still dispatch to something on this
        # core -- the chooser list is shared across all eight tracks and
        # nothing stops it being selected here. Point it at the SEND client
        # already placed above: same fail-safe id 0 uses, and a track that
        # selects the "wrong" server becomes a send to the right one.
        if _dry:
            wrw_p(pp["xtab"] + NEW_IDS[_abs] * 3, pp["nul_i"])
            wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[_abs]) * 3, pp["nul_p"])
            print(f"  {_abs:13} NOT PLACED on this core -- id 0x{NEW_IDS[_abs]:02x} -> null stub "
                  f"P:0x{pp['nul_i']:05x} (a track holding it is dry)")
            continue
        wrw_p(pp["xtab"] + NEW_IDS[_abs] * 3, fb_init)
        wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[_abs]) * 3, fb_proc)
        print(f"  {_abs:13} NOT PLACED on this core -- id "
              f"0x{NEW_IDS[_abs]:02x} aliased to SEND P:0x{fb_init:05x} "
              f"(selecting it here makes the track a send, not silence)")

    # MenuEntry.dsp_of: a row with no DSP of its own runs another module's code, so its id takes that
    # module's entry points as placed on this payload (after every other write to the table above).
    for _k in CARRIED:
        _of = _MODS[_k].menu.dsp_of
        if not _of:
            continue
        if _of not in NEW_IDS or _MODS[_of].dsp is None or _of in HOOKED or _of in STOCK_DSP:
            sys.exit(f"{_k}: dsp_of={_of!r} is not a module this remix carries with dispatched code of its own")
        _i = rdw_p(pp["xtab"] + NEW_IDS[_of] * 3)
        _p = rdw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[_of]) * 3)
        wrw_p(pp["xtab"] + NEW_IDS[_k] * 3, _i)
        wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[_k]) * 3, _p)
        print(f"  {_k:13} id 0x{NEW_IDS[_k]:02x} -> {_of}'s code P:0x{_i:05x}/0x{_p:05x} (MenuEntry.dsp_of)")


def _place_delay_probe(pp, wrw_p, _end_of_run, cursor, fb_init, fb_proc, place, probe):
    """DELAYPROBE's stand-in for stock DELAY. Returns the placement cursor."""
    if probe == "silence":
        words, init_a, proc_a = assemble(
            pathlib.Path("dsp/silence_stub.asm").read_text(), cursor,
            label="SILENCE STUB")
        if cursor + len(words) > _end_of_run(cursor):
            sys.exit("silence stub does not fit the region's free tail")
        place(words, cursor)
        wrw_p(pp["xtab"] + STOCK_DELAY_ID * 3, init_a)
        wrw_p(pp["xtab"] + (PROC_OFF + STOCK_DELAY_ID) * 3, proc_a)
        print(f"  {'SILENCE STUB':13} P:0x{cursor:05x}..0x{cursor + len(words):05x} "
              f"({len(words):4} words)  id 0x{STOCK_DELAY_ID:02x} "
              f"*** DELAY now writes silence, NOT passthrough ***")
        cursor += len(words)
    elif probe == "stock":
        # THE CONTROL. DELAY is back in the menu but its dispatch is left
        # exactly as stock -- the passthrough at P:0x007c8. This is the
        # build that had to come FIRST and did not: without it, "the delay
        # went silent" cannot be told apart from "the delay never worked
        # under our firmware in the first place" (its VOL/SEND could simply
        # be 0, or selecting it from our replaced chooser could skip setup).
        print(f"  {'DELAY':13} dispatch left STOCK (passthrough) "
              f"id 0x{STOCK_DELAY_ID:02x}  *** CONTROL BUILD ***")
    elif probe == "send":
        # No new code: point id 0x08 at the SEND client already placed
        # above. It passes the audio through and only taps it, so a track
        # with FX2 = DELAY stays audible.
        #
        # CAVEAT for reading the result: SEND reads its two send levels
        # from p0/p1, and on this id those are DELAY's OWN knobs (TIME and
        # its neighbour), not send levels. So the send AMOUNT is whatever
        # those happen to be -- uncontrolled. The question this build
        # answers is only "does the delay survive our code in its slot",
        # not "is the send level right".
        wrw_p(pp["xtab"] + STOCK_DELAY_ID * 3, fb_init)
        wrw_p(pp["xtab"] + (PROC_OFF + STOCK_DELAY_ID) * 3, fb_proc)
        print(f"  {'SEND @ 0x08':13} P:0x{fb_init:05x} "
              f"(reuses the SEND client)  id 0x{STOCK_DELAY_ID:02x} "
              f"*** DELAY's slot now runs SEND; audio passes through ***")
    return cursor


def _report_region(runs, _harvest, _sp, base_a, budget, cursor):
    """What the placement used of the harvested region."""
    if len(runs) < 2:
        # ⚠️ WORDING FROZEN for a single run: the build report is API
        # (refhash hashes it verbatim, verify_* parse it).
        print(f"  region P:0x{base_a:05x}..0x{base_a + budget:05x} "
              f"({budget} words)  used {cursor - base_a}  "
              f"FREE {base_a + budget - cursor}")
    else:
        # ⚠️ THE SUMMARY KEEPS THE SINGLE-RUN SHAPE `(N words) used U
        # FREE F` -- state.measure() reads the budget off it, and there
        # must be exactly ONE such line per payload. The per-run lines
        # below are deliberately spelled so they do NOT match it.
        _used = sum(r["cursor"] - r["base"] for r in runs)
        print(f"  region {len(runs)} runs ({budget} words)  "
              f"used {_used}  FREE {budget - _used}")
        for _i, _r in enumerate(runs, 1):
            _e = _r["base"] + _r["words"]
            _in = "/".join(k for k in _harvest
                           if _r["base"] <= _sp[k][0] < _e)
            print(f"    run {_i} P:0x{_r['base']:05x}..0x{_e:05x} "
                  f"{_r['words']:5d} w  used "
                  f"{_r['cursor'] - _r['base']:5d}  spare "
                  f"{_e - _r['cursor']:5d}  {_in}")


def _null_donor_ids(tag, pp, rd32, wr32, wrw_p, runs, _dev_chorus, _dry, _harvest, _sp, _written, _xt_base,
                    _xt_layout, _xt_readers, base_a, cursor, fb_pos):
    """The harvested effects whose code was overwritten, off the dispatch and the choosers."""
    # ---- donor ids -> the null stub, BUT ONLY WHERE OUR CODE LANDED --
    _hv = {k: _sp[k] for k in _harvest}
    # ⚠️ THE REPORT NAMES ARE ONE WORD, and that is load-bearing rather
    # than cosmetic: state.measure() reads `KEPT STOCK: (\S+)` and splits
    # on "/", so a name with a space in it truncates the whole list at
    # the first one. The old code took the lowercase donor keys and
    # upper-cased them ("plate" -> "PLATE"); the module keys are "PLATE
    # REV", so the first word is what keeps every existing report line
    # byte-identical (refhash) and every existing parser working.
    _short = {k: k.split()[0].upper() for k in _hv}
    # ⚠️ PER RUN. One global cursor was right only while the region was
    # one run; with two, an effect in a run we never opened is untouched
    # however far the other run was packed.
    _replaced = {_MODS[n].menu.replaces: n for n in CLONED_ORDER
                 if _MODS[n].menu.replaces}
    # (kept = harvested, unreached, and NOT replaced: a replaced effect's
    # code may be untouched but its dispatch is ours, so it is not
    # stock any more and must not be reported as kept.)
    # Every word, not the first: a span that starts with a pinned run
    # (stock.pinned) is written above it.
    kept = [d for d, (a, _n) in _hv.items()
            if not any(_written(w) for w in range(a, a + _n))
            and d not in _replaced]
    # With AUX FRAME an effect the remix lacks is dry on every track. Whether
    # our code reached its words in this payload must not decide that:
    # COMB FILTER played on tracks 1-4 (payload B) and was dry on 5-8.
    if _dry:
        kept = [d for d in kept if d in STOCK_ROWS]
    # A harvested reader of the curve bank whose code the stream never
    # reached would keep its stock dispatch and read our tables as its
    # curves. Its code is untouched, its data is not: null it, and say so.
    for d in [d for d in kept if _xt_layout and d in _xt_readers.get(tag, ())]:
        kept.remove(d)
        print(f"  {d}: code untouched, but the stock curve bank "
              f"X:0x{_xt_base:05x} it reads now carries our tables -- "
              f"dispatch nulled")
    for donor, (a, _n) in _hv.items():
        if donor in kept or donor in _replaced:
            continue
        eid = _MODS[donor].menu.fx2_id
        wrw_p(pp["xtab"] + eid * 3, pp["nul_i"])
        wrw_p(pp["xtab"] + (PROC_OFF + eid) * 3, pp["nul_p"])
        # FX1 DRAWS NONE FOR IT TOO. A part still holding the id (stock
        # FX1's default is FILTER) puts the chooser's cursor on NONE,
        # and FX1_IDS is what the setup window opens under that cursor:
        # left stock, it drew the given-up effect's knobs over the null
        # stub, knobs that do nothing (#1478). FX2 has no NONE page, so
        # its table stays stock. A DEV image (CHORUS taken, dsp_host
        # only, never flashed) has no panel to draw, so it keeps its bytes.
        _f1 = FX1_IDS + eid * 4
        if not DEV and rd32(_f1) == _MODS[donor].menu.donor_desc + 0x38:
            wr32(_f1, FX1_NONE)
        # With AUX FRAME the same on FX2, the chooser's cursor on a row that
        # exists. The Part validator clamps a page to its descriptor's ranges,
        # so stock's own page would change the settings of a module that uses
        # the id in another remix (SIDECHAIN_COMPRESSOR is COMPRESSOR's).
        if _dry and eid not in {NEW_IDS[n] for n in CARRIED if n in NEW_IDS}:
            wr32(FX2_IDS + eid * 4, FX1_NONE)
            wr32(ID2POS + eid * 4, fb_pos)
    if not kept:
        # ⚠️ WORDING FROZEN for the default harvest: the build report is
        # API (refhash hashes it, and verify_* parse it). Every shipping
        # layout packs past all three, so this is the line every existing
        # case still prints.
        # ⚠️ WORDING FROZEN for the default: the report is API (refhash
        # hashes it verbatim). DEV's CHORUS is named by the prefix, so it
        # must not also appear in the list behind it.
        _rest = [k for k in _harvest if not (_dev_chorus and k == "CHORUS")]
        _dflt = list(_rest) == list(DEFAULT_HARVEST)
        _all = ("CHORUS/" if _dev_chorus else "") + (
            "PLATE/SPRING/DARK REV" if _dflt
            else "/".join(_short[k] for k in _rest))
        print(f"  donor ids ({_all}) "
              f"-> null stub P:0x{pp['nul_i']:05x}/0x{pp['nul_p']:05x} -- any "
              f"path resolving a donor id gets silence, not our code "
              f"(defensive: the FX1 menu never listed the reverbs)")
    else:
        _gone = [_short[d] for d in _hv if d not in kept]
        print(f"  donor ids taken ({'/'.join(_gone) or 'none'}) "
              f"-> null stub P:0x{pp['nul_i']:05x}/0x{pp['nul_p']:05x}; "
              f"KEPT STOCK: {'/'.join(_short[k] for k in kept)} -- this selection "
              + (f"stops at P:0x{cursor:05x} and never touched their code"
                 if len(runs) < 2 else
                 f"never reached into their runs"))
    if any(d in _replaced for d in _hv):
        # Its own clause, emitted only when a replacement is selected,
        # so every existing report line stays byte-identical.
        print("  REPLACED: " + ", ".join(
            f"{_short[d]}->{_replaced[d]}" for d in _hv if d in _replaced)
            + " -- dispatch is the replacement's, not the null stub")
    # A chooser row for a reverb whose words we just overwrote would
    # point at a live descriptor over dead code: the panel would draw
    # PLATE REV and the DSP would run ours. Refuse, loudly.
    # ⚠️ NAME EVERY OFFENDER, NOT THE FIRST. Exiting on the first one
    # made the operator iterate: remove PLATE, rebuild, fail on SPRING,
    # remove that, rebuild, fail on DARK. The build knows all three the
    # moment it knows the cursor, and the remixer's one-key fix can
    # only remove what the build named.
    _over = [(_name, _hv[_name][0] - base_a) for _name in STOCK_ROWS
             if _name in _hv and _name not in kept]
    if _over:
        _list = ", ".join(f"{n} (starts at {a})" for n, a in _over)
        sys.exit(f"payload {tag}: {_list} "
                 f"{'are' if len(_over) > 1 else 'is'} listed in the "
                 f"chooser but this selection places code over "
                 f"{'them' if len(_over) > 1 else 'it'} (region used "
                 f"{cursor - base_a} words) -- remove the row"
                 f"{'s' if len(_over) > 1 else ''} or free the words")
    if DEV:
        print(f"  *** CHORUS (id 0x12) TAKEN as a fourth donor -- FX1 loses "
              f"its chorus. DEV builds are never flashed. ***")
    else:
        print(f"  CHORUS (id 0x12) UNTOUCHED -- code and dispatch are stock, "
              f"FX1 gets the real chorus back")


class _NoRoom(SystemExit):
    """The placer's refusal of a module that fits no harvested run: the
    one refusal _place_payload_room answers by placing the payload again."""


ROOM_STEPS = {
    1: "every module table in given-up X data first",
    2: "every module table in given-up X data first, and a pinned routine "
       "moved to the top of its run",
}


def _place_payload_room(img, virt, args, kw):
    """_place_payload, and when it refuses for room alone, again with
    ROOM_STEPS in order. A payload that places today never reaches a
    retry, so its bytes and report are what they were; one that no step
    places prints today's report and refusal, the retries unseen."""
    import contextlib, copy, io
    snap = (bytes(img), bytes(virt) if virt is not None else None,
            {k: copy.deepcopy(v) for k, v in kw.items() if isinstance(v, dict)})

    def restore():
        img[:] = snap[0]
        if virt is not None:
            virt[:] = snap[1]
        for k, v in snap[2].items():
            kw[k].clear()
            kw[k].update(copy.deepcopy(v))

    try:
        return _place_payload(*args, **kw)
    except _NoRoom as first:
        refusal = first
    for step, what in ROOM_STEPS.items():
        restore()
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                out = _place_payload(*args, **kw, room=step)
        except SystemExit:
            continue
        print(f"  ROOM {step}: {refusal.code}")
        print(f"  ROOM {step}: payload {args[0]} placed again with {what}")
        sys.stdout.write(buf.getvalue())
        return out
    restore()
    raise refusal


def _place_payload(tag, va, ln, img, rd32, wr32, rdw_p, wrw_p, DSP_OVR, XBUS_BASE, _delay_lit_want, _dry, _omitted,
                   _tail, delay_src, demand_homes, demand_syms, dev_delay, fb_pos, guard_syms, hook_bodies,
                   hook_chain, hook_stub_at, probe, reverb_src, send_src, stub_syms, tail_records, window_records,
                   room=0):
    """One payload: its region, its modules' code and its dispatch table.
    `room` is a ROOM_STEPS key, 0 for the placement every image had before."""
    pp = PP[tag]
    mods, _ = modules(bytes(img), va, ln)

    def _p_off(addr):
        """Image address of P word `addr`, through the record holding it."""
        for sp, a, cnt, off in mods:
            if sp == 0 and a <= addr < a + cnt:
                return va + off + (addr - a) * 3
        sys.exit(f"payload {tag}: no P record holds P:0x{addr:05x}")

    def rdw_p_at(addr):
        i = _p_off(addr) - BASE
        return img[i] | (img[i + 1] << 8) | (img[i + 2] << 16)

    def wrw_p_at(addr, v):
        wrw_p(_p_off(addr), v)

    def record(addr):
        rec = [m for m in mods if m[0] == 0 and m[1] == addr]
        if len(rec) != 1:
            sys.exit(f"payload {tag}: expected one P module at 0x{addr:05x}")
        return rec[0]

    print(f"-- payload {tag} --")

    _patch_payload_boot(tag, rdw_p_at, wrw_p_at)
    _dev_chorus, _harvest, _listed, _sp, region, runs, moves = _harvested_region(tag, mods, _tail, room)
    _pristine_p = IMG.read_bytes() if moves else b""
    _pmods = modules(_pristine_p, va, ln)[0] if moves else []
    for _pa, _pn, _dest, _pk, _pc, _mw, _patches in moves:
        # the copy goes over harvested stock words, the callers' targets are
        # rewritten in kept stock code: both must still be stock here

        def _stock_at(a):
            for sp, ra, rc, ro in _pmods:
                if sp == 0 and ra <= a < ra + rc:
                    o = va + ro + (a - ra) * 3 - BASE
                    return _pristine_p[o] | _pristine_p[o + 1] << 8 | _pristine_p[o + 2] << 16
            return None
        for _i, _w in enumerate(_mw):
            if rdw_p_at(_dest + _i) != _stock_at(_dest + _i):
                sys.exit(f"payload {tag}: P:0x{_dest + _i:05x}, where {_pk}'s routine "
                         f"P:0x{_pa:05x}+{_pn} goes, is no longer stock")
            wrw_p_at(_dest + _i, _w)
        for _ca, _old, _new in _patches:
            if rdw_p_at(_ca) != _old:
                sys.exit(f"payload {tag}: P:0x{_ca:05x} holds 0x{rdw_p_at(_ca):06x}, "
                         f"not the stock call target 0x{_old:06x}; refusing to retarget it")
            wrw_p_at(_ca, _new)
        print(f"payload {tag}: P:0x{_pa:05x}+{_pn} moved to P:0x{_dest:05x} ({_pk}'s words, "
              f"called by {_pc}); {len(_patches)} call target(s) in {_pc}'s code retargeted: "
              + ", ".join(f"P:0x{_ca - 1:05x}" for _ca, _o, _n in _patches))
    # With nothing harvested there is no region at all -- legal, and
    # what a pure stock chooser is. `_need` above has already refused it
    # if anything wanted placing, so the rest of this runs over an empty
    # stream and writes nothing.
    base_a = region[0][1] if region else 0
    budget = sum(m[2] for m in region)

    def _end_of_run(a):
        """End address of the run containing `a` (its own value if none)."""
        for r in runs:
            if r["base"] <= a < r["base"] + r["words"]:
                return r["base"] + r["words"]
        return a

    def _written(a):
        """Did the placed code actually reach address `a`?"""
        for r in runs:
            if r["base"] <= a < r["base"] + r["words"]:
                return a < r["cursor"]
        return False

    def place(words, start):
        """Write a contiguous word stream at P address `start`.

        The records load back-to-back but are separated by headers in the
        file, so the stream is cut at each record boundary.
        """
        i = 0
        for _, a, cnt, off in region:
            if i >= len(words):
                break
            pos = start + i
            if not (a <= pos < a + cnt):
                continue
            n = min(len(words) - i, a + cnt - pos)
            for k in range(n):
                wrw_p(va + off + (pos - a + k) * 3, words[i + k])
            i += n
        if i != len(words):
            sys.exit(f"payload {tag}: placement ran past the region")

    _texts, plan = _payload_sources(tag, pp, XBUS_BASE, _delay_lit_want, delay_src, reverb_src, send_src)
    # SPEC: each core carries only the engine it actually runs. Payload A
    # keeps the reverb, payload B the delay; the other is not placed at all
    # and its id is aliased to the fallback after placement (it needs its
    # which only exists once SEND has been assembled at this cursor).
    absent = []
    if SPEC:
        # A chooser module is placed on the payloads its DspSection
        # declares (BusVerb A, BusDelay B). Its id on the other payload
        # is aliased after placement.
        for _k in CARRIED:
            _d = _MODS[_k].dsp
            _pl = _d.payloads if _d is not None else frozenset({"A", "B"})
            if not _pl & {"A", "B"}:
                sys.exit(f"{_k}: DspSection.payloads {sorted(_pl)} names "
                         f"neither payload A nor B")
            if tag not in _pl and _k in NEW_IDS:
                absent.append(_k)
        plan = tuple(p for p in plan if p[0] not in absent)
    if NO_FB:
        # The DSP half of the NONE fallback, and it needs no new code:
        # the per-payload null stub is already in the image and is what
        # the build points a silenced donor id at, described there as
        # proven. Set before placement because nothing below assigns
        # fb_init/fb_proc when the fallback is not a module.
        fb_init, fb_proc = pp["nul_i"], pp["nul_p"]
        wrw_p(pp["xtab"] + NONE_ID * 3, fb_init)
        wrw_p(pp["xtab"] + (PROC_OFF + NONE_ID) * 3, fb_proc)
    cursor = base_a
    # LFO roll table: reverb_server.asm's rolled lines 2-7
    # read per-line [rate const, phase slot, int slot, frac slot] from a
    # 24-word P table via p:(r5)+. Placed immediately BEFORE the module so
    # the address is known pre-assembly; the source's $facade literal is
    # rewritten to it. dsp_asm has no dc directive, hence raw words here.
    #: lines 0 and 1 joined the roll, in their own two-trip
    # loop. They carry SIX-word records -- they drive the in-loop ALLPASS
    # modulator as well as the tank one, which is why the 10 Aug pass left
    # them out. Their records come FIRST so one r5 walks straight from
    # record 1 into record 2 and the two loops share their whole setup.
    # [rate const, phase slot, AP int, AP frac, MOD int, MOD frac]
    LFO01 = [0x7f0000, 0x81, 0x31, 0x33, 0x21, 0x22,   # line 0  1.000x
             0x6cc000, 0x4f, 0x34, 0x35, 0x23, 0x24]   # line 1  1.168x
    LFOTAB = [0x5b0000, 0x50, 0x56, 0x57,   # line 2  0.711x
              0x4a0000, 0x51, 0x58, 0x59,   # line 3  0.578x
              0x760000, 0x47, 0x74, 0x75,   # line 4  0.922x
              0x610000, 0x48, 0x76, 0x77,   # line 5  0.758x
              0x4d0000, 0x49, 0x7a, 0x7e,   # line 6  0.602x
              0x370000, 0x4a, 0x7f, 0x80]   # line 7  0.430x
    # ⚠️ THE TABLE MUST FOLLOW THE SOURCE. An engine that has not been
    # through the 17 Aug 0-1 roll reads record 2 FIRST, so prefixing the
    # 0/1 records unconditionally would feed line 0's data to line 2 --
    # silently, and in a build that still assembles. Keyed off a marker
    # the rolled source carries, so verify_roll can hold BOTH engines at
    # once and compare them.
    LFO01_MARK = "LFO lines 0-1: ROLLED TOO"
    PTABLE_MARK = "$fab1e0"          # schema.DspSection.ptable's literal
    PTABLE2_MARK = "$fab2e0"         # schema.DspSection.ptable2's literal
    HOOK_CHAIN_MARK = "$fab3e0"      # schema.DspOverride's harvested chain target literal

    # ---- XTABLE: the P tables go to the stock curve bank ------------
    _xt_base, _xt_words = stock_mod.CURVE_BANK
    _xt_readers = stock_mod.curve_bank_readers()
    _xt_kept = sorted({k for ks in _xt_readers.values() for k in ks
                       if k == "OUTSIDE-DONOR" or k in _listed})
    # Every placed section with a table: chooser rows and hook-only
    # sections alike (_texts holds a HOOKED one on its own payloads only).
    _xt_tables = [k for k in sorted((k for k in CARRIED + HOOKED if k in _texts),
                                    key=lambda k: _MODS[k].dsp.priority)
                  if "$facade" in _texts[k] or PTABLE_MARK in _texts[k]]
    _pristine = IMG.read_bytes()
    _xt_rec = {t: stock_mod.curve_bank_record(_pristine, t) for t in "AB"}
    _xt_same = (all(_xt_rec.values()) and
                _pristine[_xt_rec["A"][0]:_xt_rec["A"][0] + _xt_words * 3]
                == _pristine[_xt_rec["B"][0]:_xt_rec["B"][0] + _xt_words * 3])
    _xt_layout, _xt_sites = {}, {}
    if _xt_tables and _xt_kept:
        print(f"  XTABLE: P tables stay in P -- "
              f"{', '.join(_xt_kept)} reads the stock curve bank "
              f"X:0x{_xt_base:05x} and is kept in the image")
    elif _xt_tables and not _xt_same:
        print(f"  XTABLE: P tables stay in P -- the stock curve bank "
              f"X:0x{_xt_base:05x} is not one identical 4,096-word "
              f"record in both payloads of this image")
    elif _xt_tables:
        _xa = _xt_base
        for _k in _xt_tables:
            _t = _texts[_k]
            # A module may carry BOTH the LFO table and its own ptable
            # (the reverb): they go in one slot, LFOTAB
            # first, and each literal is rewritten to its own start.
            _n = ((len(LFO01 + LFOTAB) if LFO01_MARK in _t else len(LFOTAB))
                  if "$facade" in _t else 0) \
                + (len(_MODS[_k].dsp.ptable) if PTABLE_MARK in _t else 0) \
                + (len(_MODS[_k].dsp.ptable2) if PTABLE2_MARK in _t else 0)
            _xt_layout[_k] = (_xa, _n)
            _xa += _n
        if _xa > _xt_base + _xt_words:
            sys.exit(f"payload {tag}: the P tables ({_xa - _xt_base} words) "
                     f"overrun the stock curve bank ({_xt_words} words)")
        print(f"  XTABLE: P tables parked in the stock curve bank "
              f"X:0x{_xt_base:05x}..0x{_xa:05x} ({_xa - _xt_base} words) -- "
              f"every stock reader of it "
              f"({'/'.join(sorted({k for ks in _xt_readers.values() for k in ks}))}) "
              f"is harvested (static scan, not a read-watch)")

    def place_x(words, start):
        """Write table words into this payload's copy of the curve bank."""
        off, cnt = _xt_rec[tag]
        if not (_xt_base <= start and start + len(words) <= _xt_base + cnt):
            sys.exit(f"payload {tag}: X table at 0x{start:05x} runs past "
                     f"the curve bank record")
        for k, w in enumerate(words):
            wrw_p(BASE + off + (start - _xt_base + k) * 3, w)

    # ---- XHARVEST: a given-up effect's own X data ----------------------
    # The third place for a table, used only when a module's table and
    # code fit neither the curve bank nor one P run: the X records only
    # an effect on neither chooser addresses (stock.x_exclusive_runs),
    # less any record a kept effect's pinned words read. Each table
    # block goes whole into the first run it fits; adjacent records of
    # one owner form one run. Every image that places without it is
    # unchanged.
    _xh_recs = stock_mod.x_records(_pristine, tag)
    _xh_gone = stock_mod.harvested(_listed)
    _xh_pin = frozenset(w for _a, _n, _k, _c in stock_mod.pinned(tag, _xh_gone)
                        for w in range(_a, _a + _n))
    _xh_runs = [{"base": a, "words": n, "owner": o, "cursor": a}
                for a, n, o in stock_mod.x_exclusive_runs(tag, _xh_gone, _xh_pin)]

    def place_xh(words, start):
        """Write table words into this payload's X records at `start`."""
        for k, w in enumerate(words):
            a = start + k
            r = next((r for r in _xh_recs if r[0] <= a < r[0] + r[1]), None)
            if r is None:
                sys.exit(f"payload {tag}: X:0x{a:05x} is in no X record")
            wrw_p(BASE + r[2] + (a - r[0]) * 3, w)

    def _xh_fit(blocks):
        """First-fit X start per block over the XHARVEST runs, or None.
        Does not move the cursors."""
        cur = {id(r): r["cursor"] for r in _xh_runs}
        out = []
        for b in blocks:
            r = next((r for r in _xh_runs
                      if cur[id(r)] + len(b) <= r["base"] + r["words"]), None)
            if r is None:
                return None
            out.append((cur[id(r)], r))
            cur[id(r)] += len(b)
        return out

    def _p2x(src, name):
        """Every `p:(` table read in the CODE becomes `x:(`; comments
        are left alone. Returns (source, sites)."""
        out, n = [], 0
        for l in src.split("\n"):
            code, sep, cmt = l.partition(";")
            if re.search(r"\bp:", code) and "p:(" not in code:
                sys.exit(f"XTABLE: {name} reads P memory other than "
                         f"through p:(rN) -- {l.strip()!r}; a module "
                         f"with a table may read P for nothing else")
            n += code.count("p:(")
            out.append(code.replace("p:(", "x:(") + sep + cmt)
        if not n:
            sys.exit(f"XTABLE: {name} has a table but no p:( read of it")
        return "\n".join(out), n

    for _n, _gk in enumerate(GUARD):
        # the stock reverbs kept off loaded code: their ids' entries point at this payload's trampolines
        _gid = stock_mod.BY_KEY[_gk].menu.fx2_id
        wrw_p(pp["xtab"] + _gid * 3, guard_syms[tag][f"dwi_{_n}"])
        wrw_p(pp["xtab"] + (PROC_OFF + _gid) * 3, guard_syms[tag][f"dwp_{_n}"])
    frame_engine = None
    if "AUX FRAME" in REMIX.modules:
        if not SPEC or REMIX.fallback != "SEND" or DEV:
            sys.exit("AUX FRAME requires SPEC, SEND fallback and shipping geometry")
        frame_engine = "REVERB SERVER" if tag == "A" else "DELAY SERVER"
    frame_entries = None
    for name, src in plan:
        if name == "AUX RETURNS" and frame_engine:
            # A mixes before the tracks. Leave two full slots between
            # the reader and even a one-block-late writer.
            if src.count("; AUX_LAG") != 1:
                sys.exit("AUX FRAME: missing mixer read offset")
            src = re.sub(r"add +#>\$70,a +; AUX_LAG", "add     #>$50,a", src)
        if name == "REVERB SERVER" and frame_engine:
            # The delay is permanent. Its ring is cleared at boot.
            # Sampling the transient live flag can spuriously gate the
            # chain when a stamp lands between its read and clear.
            src, nchain = re.subn(r"; FRAME_CHAIN_BEGIN.*?; FRAME_CHAIN_END",
                                  "        move    #>$100000,a", src, flags=re.S)
            if nchain != 1:
                sys.exit("AUX FRAME: missing chain gain site")
        if name == "AUX FRAME":
            from remix.aux_frame import bind
            if frame_entries is None:
                sys.exit(f"AUX FRAME: {frame_engine} must be resident before the frame hook")
            src = bind(src, tag, _MODS[frame_engine], frame_entries)
        if name in WINDOW_KEYS and (name in WINDOW or tag == "B"):
            # ---- IN THE SHARED WINDOW (schema.Remix.window): assembled once at its
            # address, table behind the code, a record of payload A's upload; this
            # payload's dispatch entries point at it. Takes no harvested words.
            _wm = remix_modules()[name]
            _wd = _wm.dsp
            # a module whose two payloads assemble to different words (a hooked one: the stock
            # addresses it replays into differ; a server: per-core code) has "KEY:B" for payload B's copy
            _wk = name + ":B" if (tag == "B" and name + ":B" in WINDOW) else name
            _wa = WINDOW[_wk]
            if _wd.tail or _wd.pins:
                sys.exit(f"{name}: placed in the shared window, so it has no tail or pins")
            if _wd.window_x_tables:
                src, _ = _p2x(src, name)
            _wt = list(_wd.ptable)
            if _wt and (PTABLE_MARK not in src or src.count(PTABLE_MARK) != 1):
                sys.exit(f"payload {tag}: {name}: a DspSection.ptable and exactly one "
                         f"{PTABLE_MARK} literal in the source go together")
            # the second table follows the first (SIDECHAIN_COMPRESSOR's key filters), as on the harvested path
            _wt2 = list(_wd.ptable2)
            if bool(_wt2) != (PTABLE2_MARK in src) or src.count(PTABLE2_MARK) > 1 or (_wt2 and not _wt):
                sys.exit(f"payload {tag}: {name}: a DspSection.ptable2, a ptable, and exactly one "
                         f"{PTABLE2_MARK} literal in the source go together")
            # the LFO roll table (the source's $facade literal) goes behind the code, before the ptable
            _wl = ((LFO01 + LFOTAB) if LFO01_MARK in src else LFOTAB) if "$facade" in src else []
            if _wl and src.count("$facade") != 1:
                sys.exit(f"payload {tag}: {name} has multiple $facade LFOTAB literals -- expected exactly one")
            def _asm_at(_addr, src=src, _wt=_wt, _wt2=_wt2, _wl=_wl, name=name):
                """The module assembled at a window address: its code, then the LFO table, the ptable, the ptable2."""
                _ws = src
                if _wt or _wl:
                    _w0, _ = assemble_syms(src.replace(PTABLE_MARK, "$0").replace(PTABLE2_MARK, "$0")
                                           .replace("$facade", "$0"), _addr, label=name)
                    _tb = _addr + len(_w0)
                    _ws = src.replace("$facade", f"${_tb:x}").replace(PTABLE_MARK, f"${_tb + len(_wl):x}")
                    if _wt2:
                        _ws = _ws.replace(PTABLE2_MARK, f"${_tb + len(_wl) + len(_wt):x}")
                _aw, _asyms = assemble_syms(_ws, _addr, label=name)
                if (_wt or _wl) and len(_aw) != len(_w0):
                    sys.exit(f"{name}: the code changed length with its table's address")
                return list(_aw) + _wl + _wt + _wt2, _asyms
            _ww, _wsyms = _asm_at(_wa)
            if _wk in window_records and window_records[_wk][1] != _ww:
                sys.exit(f"{name}: placed in the shared window as one copy, but its payload "
                         f"A and payload B sources assemble to different words")
            if _wk not in window_records:
                from remix import dsp_ranges as _dr
                for _o in _dr.owners(remix_registry.selected(REMIX)):
                    if (_o.domain == "shared" and _o.start < _wa + len(_ww)
                            and _wa < _o.end):
                        sys.exit(f"{name}: P:0x{_wa:05x}..0x{_wa + len(_ww):05x} overlaps "
                                 f"{_o.owner}'s {_o.what} "
                                 f"(0x{_o.start:05x}..0x{_o.end:05x})")
                for _on, (_oa, _ow) in window_records.items():
                    if name in DEMAND and _on.removesuffix(":B") in DEMAND:
                        continue     # two demand effects' blocks: never uploaded, and DLPUMP loads one a block
                    if _oa < _wa + len(_ww) and _wa < _oa + len(_ow):
                        sys.exit(f"{name} and {_on} overlap in the shared window")
                window_records[_wk] = (_wa, _ww)
                # a hooked module has no init/proc: its entry's two words then name the block's first word
                demand_syms[_wk] = (_wsyms.get("init", _wa), _wsyms.get("proc", _wa))
            if name in DEMAND and _wk == name:
                # the effect's other homes (Remix.window_homes): assembled at each address by each payload, which must agree
                from remix import dsp_ranges as _dr
                for _ha in HOMES.get(name, ()):
                    _hw, _hs = _asm_at(_ha)
                    if (_ha - 0x30000) >> 14 != (_ha + len(_hw) - 1 - 0x30000) >> 14:
                        sys.exit(f"{name}: its home at P:0x{_ha:05x}..0x{_ha + len(_hw):05x} crosses the end of its FX2 block")
                    _prev = demand_homes.get((name, _ha))
                    if _prev is not None:
                        if _prev[0] != _hw:
                            sys.exit(f"{name}: its home at P:0x{_ha:05x}: payload A and payload B sources assemble to different words")
                        continue
                    for _o in _dr.owners(remix_registry.selected(REMIX)):
                        if _o.domain == "shared" and _o.start < _ha + len(_hw) and _ha < _o.end:
                            sys.exit(f"{name}: its home at P:0x{_ha:05x}..0x{_ha + len(_hw):05x} overlaps "
                                     f"{_o.owner}'s {_o.what} (0x{_o.start:05x}..0x{_o.end:05x})")
                    for _on, (_oa, _ow) in window_records.items():
                        if _on.removesuffix(":B") not in DEMAND and _oa < _ha + len(_hw) and _ha < _oa + len(_ow):
                            sys.exit(f"{name}: its home at P:0x{_ha:05x} overlaps {_on} in the shared window")
                    demand_homes[(name, _ha)] = (_hw, (_hs.get("init"), _hs.get("proc")))
            for _h in _wd.hooks:
                # the two stock words become `jsr >label`, a 24-bit address (schema.DspHook)
                if not _h.on(tag):
                    continue
                _hs = _h.site_on(tag)
                _got = (rdw_p_at(_hs), rdw_p_at(_hs + 1))
                _want = _h.stock_on(tag)
                if _got != _want:
                    sys.exit(f"payload {tag}: {name}'s hook site P:0x{_hs:05x} holds "
                             f"{_got[0]:06x} {_got[1]:06x}, not stock "
                             f"{_want[0]:06x} {_want[1]:06x}; refusing")
                if DSP_OVR.get((tag, _hs)) == name:
                    # a bridge stands in for this hook: the jsr here is the bridged demand module's stub,
                    # which jumps to this entry after its own body
                    hook_chain[(tag, _hs)] = _wsyms[_h.label]
                    print(f"  {'HOOK':13} P:0x{_hs:05x}    {name} {_h.label} P:0x{_wsyms[_h.label]:05x} "
                          f"BRIDGED: the jsr here is a demand module's stub, which jumps to this entry")
                    continue
                _to = _wsyms[_h.label]
                if name in DEMAND:
                    hook_bodies[(name, _h.label)] = _to
                    _to = hook_stub_at[(name, _h.label, tag)]
                wrw_p_at(_hs, 0x0BF080)
                wrw_p_at(_hs + 1, _to)
                print(f"  {'HOOK':13} P:0x{_hs:05x} -> {name} {_h.label} "
                      f"P:0x{_to:05x}  {_h.note}{' (its resident stub; the body is loaded on demand)' if name in DEMAND else ''}")
            if _wd.hooks:
                print(f"  {name:13} P:0x{_wa:05x}..0x{_wa + len(_ww):05x} ({len(_ww):4} words)  "
                      f"no dispatch entry: reached by its hook(s)  IN THE SHARED WINDOW")
                continue
            init_a, proc_a = _wsyms.get("init"), _wsyms.get("proc")
            if init_a is None or proc_a is None:
                sys.exit(f"payload {tag}: {name} has no init/proc labels")
            if name in DEMAND:
                # the id's dispatch entries point at the stub; the real code is loaded on demand
                init_a, proc_a = stub_syms["init"], stub_syms[f"dls_p{DEMAND[name]}"]
            wrw_p(pp["xtab"] + NEW_IDS[name] * 3, init_a)
            wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[name]) * 3, proc_a)
            if name == REMIX.fallback:
                wrw_p(pp["xtab"] + NONE_ID * 3, init_a)
                wrw_p(pp["xtab"] + (PROC_OFF + NONE_ID) * 3, proc_a)
                fb_init, fb_proc = init_a, proc_a
            print(f"  {name:13} P:0x{_wa:05x}..0x{_wa + len(_ww):05x} ({len(_ww):4} words)  "
                  f"id 0x{NEW_IDS[name]:02x}  IN THE SHARED WINDOW (one copy, both cores, "
                  f"a record of payload A's upload)")
            continue
        if "$facade" in src and src.count("$facade") != 1:
            sys.exit(f"payload {tag}: {name} has multiple $facade "
                     f"LFOTAB literals -- expected exactly one")
        _ptab = list(remix_modules()[name].dsp.ptable) if name in remix_modules() else []
        _ptab2 = list(remix_modules()[name].dsp.ptable2) if name in remix_modules() else []
        if PTABLE_MARK in src and (not _ptab or src.count(PTABLE_MARK) > 1):
            sys.exit(f"payload {tag}: {name}: a DspSection.ptable and exactly one "
                     f"{PTABLE_MARK} literal in the source go together "
                     f"(table {len(_ptab)} words, literal x{src.count(PTABLE_MARK)})")
        if (bool(_ptab2) != (PTABLE2_MARK in src) and PTABLE_MARK in src) \
                or src.count(PTABLE2_MARK) > 1:
            sys.exit(f"payload {tag}: {name}: a DspSection.ptable2 and exactly one "
                     f"{PTABLE2_MARK} literal in the source go together "
                     f"(table {len(_ptab2)} words, literal x{src.count(PTABLE2_MARK)})")
        if _ptab and PTABLE_MARK not in src:
            # The manifest declares a table this SOURCE never reads: an
            # alternate engine (RVSRC= / DLSRC=, the reference side of
            # verify_roll / verify_delay) from before the module owned
            # one. Keyed on the source, like the LFO table, so the two
            # engines build through one manifest.
            print(f"  {name}: declares a {len(_ptab)}-word ptable the "
                  f"source does not read -- not placed")
            _ptab, _ptab2 = [], []
        if DEV and name == "DELAY SERVER":
            # DEV: the delay does NOT go in the donor region. It is
            # assembled at DEV_DELAY_P (see that constant) and its module
            # record is appended to the .mem dump after the image is
            # written -- the payload has no slack for a new record, and
            # dsp_host boots the dump, not the image. The dispatch
            # entries in THIS image do point at DEV_DELAY_P, so the DEV
            # .bin carries a dangling dispatch: one more reason it is
            # never flashed. The region below now carries only SEND +
            # LFOTAB + reverb, so the delay's growth budget is payload
            # B's, not the hatch's.
            # Its table:
            # parked in the stock curve bank like everyone else's when
            # the bank is free, else it LEADS the out-of-region record
            # at DEV_DELAY_P and the code follows it -- the dump's one
            # P record carries both, at the origin the code was
            # assembled against.
            _xa, _at, _lead = _xt_layout.get(name), DEV_DELAY_P, []
            if _ptab and _xa is not None:
                src, _xt_sites[name] = _p2x(
                    src.replace(PTABLE_MARK, f"${_xa[0]:x}"), name)
                if len(_ptab) != _xa[1]:
                    sys.exit(f"payload {tag}: {name}'s table is "
                             f"{len(_ptab)} words, its X slot {_xa[1]}")
                place_x(_ptab, _xa[0])
                print(f"  {'PTABLE':13} X:0x{_xa[0]:05x}..0x{_xa[0] + len(_ptab):05x} "
                      f"({len(_ptab):4d} words)  {name}'s table  in the stock "
                      f"curve bank, {_xt_sites[name]} p:( reads -> x:(")
            elif _ptab:
                src = src.replace(PTABLE_MARK, f"${DEV_DELAY_P:x}")
                _at, _lead = DEV_DELAY_P + len(_ptab), list(_ptab)
                print(f"  {'PTABLE':13} P:0x{DEV_DELAY_P:05x}..0x{_at:05x} "
                      f"({len(_ptab):4d} words)  {name}'s table  (DEV: leads "
                      f"the out-of-region record)")
            words, init_a, proc_a = assemble(src, _at, label=name)
            if _at + len(words) >= 0x20000:
                sys.exit(f"payload {tag}: DEV delay overruns the "
                         f"entry-point plausibility bound "
                         f"(0x{_at + len(words):05x} >= 0x20000)")
            wrw_p(pp["xtab"] + NEW_IDS[name] * 3, init_a)
            wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[name]) * 3, proc_a)
            if tag == "A":
                dev_delay = _lead + list(words)
            print(f"  {name:13} P:0x{_at:05x}..0x"
                  f"{_at + len(words):05x} ({len(words):4} words)"
                  f"  id 0x{NEW_IDS[name]:02x}  Y base 0x38000  "
                  f"(DEV: OUT OF REGION, code lives in the .mem dump)")
            continue
        # ---- THE TAIL: above the payload's code, a record of its own ----
        # (schema.DspSection.tail) Only where nothing is harvested
        # (_tail_plan). P from the first word past the payload's highest
        # load record in internal P, which no record covers, to the
        # default map's 8K
        # (CHIP.md section 3). The words go in tail_records and reach the
        # chip in a pre-boot copy of the payload (after this pass); the
        # hooks are stock words and are patched in place.
        if name in _tail.get(tag, ()):
            # internal P only: payload A's boot loader and the shared
            # window's code sit at P:$30000 and above (CHIP.md section 3)
            _top = max(_a + _c for _sp_, _a, _c, _o in mods
                       if _sp_ == 0 and _a < TAIL_CEILING)
            _rec = tail_records.setdefault(tag, [_top, []])
            _at = _rec[0] + len(_rec[1])
            _w, _syms = assemble_syms(src, _at, label=name)
            if _at + len(_w) > TAIL_CEILING:
                sys.exit(f"payload {tag}: {name} ({len(_w)} words at P:0x{_at:05x}) "
                         f"passes P:0x{TAIL_CEILING:05x}, the default map's 8K of P")
            for _sp_, _a, _c, _o in mods:
                if _sp_ == 0 and _a < _at + len(_w) and _at < _a + _c:
                    sys.exit(f"payload {tag}: P:0x{_at:05x}+{len(_w)} overlaps the "
                             f"record at P:0x{_a:05x}+{_c}; the tail is not free")
            _rec[1].extend(_w)
            print(f"  {'TAIL':13} P:0x{_at:05x}..0x{_at + len(_w) - 1:05x} "
                  f"({len(_w):4d} words)  {name}, a load record of its own "
                  f"(pre-boot upload; nothing harvested)")
            for _h in remix_modules()[name].dsp.hooks:
                if not _h.on(tag):
                    continue
                _hs = _h.site_on(tag)
                _got = (rdw_p_at(_hs), rdw_p_at(_hs + 1))
                if _got != tuple(_h.stock):
                    sys.exit(f"payload {tag}: {name}'s hook site P:0x{_hs:05x} holds "
                             f"{_got[0]:06x} {_got[1]:06x}, not stock "
                             f"{_h.stock[0]:06x} {_h.stock[1]:06x}; refusing")
                wrw_p_at(_hs, 0x0BF080)
                wrw_p_at(_hs + 1, _syms[_h.label])
                print(f"  {'HOOK':13} P:0x{_hs:05x} -> {name} {_h.label} "
                      f"P:0x{_syms[_h.label]:05x}  {_h.note}")
            continue
        # ---- FULLY PINNED: the dead interrupt vectors ----------------
        # A section whose pieces are all pinned (schema.DspSection.pins)
        # takes no words from the harvested region at all -- which is
        # what lets a remix that harvests NOTHING carry one. Stock leaves
        # runs of vector slots as `jmp *`, a self-jump that would freeze
        # the core if that interrupt ever fired, so they are dead words;
        # tools/verify/verify_dsp_vectors.py proves nothing arms one, on
        # every build, and is the licence for this.
        #
        # The runs are not long enough for a section whole, so the source
        # carries ONE cut (`pin_split_label`) with a one-word short jump
        # in front of it that the build points at the second piece. Each
        # piece is ASSEMBLED at its own address and never moved: a `do`
        # loop's end address is absolute.
        _sec = remix_modules()[name].dsp
        _pins = _sec.pins if _sec is not None else ()
        if _pins:
            _w0, _s0 = assemble_syms(src, _pins[0], label=name)
            _split = len(_w0)
            if len(_pins) > 1:
                if _sec.pin_split_label not in _s0:
                    sys.exit(f"payload {tag}: {name} is pinned in {len(_pins)} pieces "
                             f"but its source defines no label "
                             f"{_sec.pin_split_label!r} to cut at")
                _split = _s0[_sec.pin_split_label] - _pins[0]
            _cuts = [(_pins[0], 0, _split)] + \
                    ([(_pins[1], _split, len(_w0))] if len(_pins) > 1 else [])
            # every word this would take must still be the stock self-jump
            # pattern it was audited as (an even word is `jmp *`, the odd
            # one zero) -- the same assertion DspHook makes at its site
            for _at, _lo, _hi in _cuts:
                for _k in range(_hi - _lo):
                    _a, _got = _at + _k, rdw_p_at(_at + _k)
                    if _got != ((0x0C0000 | _a) if _a % 2 == 0 else 0):
                        sys.exit(f"payload {tag}: {name} would write P:0x{_a:05x}, which "
                                 f"holds {_got:06x}, not the stock self-jump it was "
                                 f"audited as; refusing")
            _pinsym = {}
            for _n, (_at, _lo, _hi) in enumerate(_cuts):
                # assembled so that THIS piece lands where it is pinned;
                # the bridge's placeholder becomes the next piece's address
                _s2 = src.replace(PIN_BRIDGE, f"${_pins[1]:x}") if len(_pins) > 1 else src
                if len(_pins) > 1 and src.count(PIN_BRIDGE) != 1:
                    sys.exit(f"payload {tag}: {name} is cut in two, so its source must "
                             f"carry the bridge `jmp {PIN_BRIDGE}` exactly once; "
                             f"found {src.count(PIN_BRIDGE)}")
                _w, _syms = assemble_syms(_s2, _at - _lo, label=name)
                if len(_w) != len(_w0):
                    sys.exit(f"payload {tag}: {name} assembles to {len(_w)} words at "
                             f"P:0x{_at - _lo:05x} and {len(_w0)} at P:0x{_pins[0]:05x} "
                             f"-- the encoding is not origin-invariant, so it cannot "
                             f"be pinned")
                for _k in range(_hi - _lo):
                    wrw_p_at(_at + _k, _w[_lo + _k])
                if _n == 0:
                    _pinsym = _syms
                print(f"  {'PINNED':13} P:0x{_at:05x}..0x{_at + _hi - _lo:05x} "
                      f"({_hi - _lo:4d} words)  {name}"
                      f"{', piece ' + str(_n + 1) if len(_cuts) > 1 else ''}"
                      f", in stock's dead vectors (verify_dsp_vectors)")
            for _h in (_sec.hooks or ()):
                if not _h.on(tag):
                    continue
                _hs = _h.site_on(tag)
                _got = (rdw_p_at(_hs), rdw_p_at(_hs + 1))
                if _got != tuple(_h.stock):
                    sys.exit(f"payload {tag}: {name}'s hook site P:0x{_hs:05x} holds "
                             f"{_got[0]:06x} {_got[1]:06x}, not stock "
                             f"{_h.stock[0]:06x} {_h.stock[1]:06x}; refusing")
                wrw_p_at(_hs, 0x0BF080)
                wrw_p_at(_hs + 1, _pinsym[_h.label])
                print(f"  {'HOOK':13} P:0x{_hs:05x} -> {name} {_h.label} "
                      f"P:0x{_pinsym[_h.label]:05x}  {_h.note}")
            continue


        # ---- pick a RUN that fits, lowest address first --------------
        # A module is one code stream, so it goes wholly inside one run.
        # First-fit in address order: with a single run this is exactly
        # the old bump cursor, byte for byte (refhash). The LFO table
        # rides with its module so the address the module was assembled
        # against is always in the same run.
        # ⚠️ THE MODULE IS ASSEMBLED ONCE PER CANDIDATE, because its
        # origin is an argument -- cheap (the whole build is ~0.3 s) and
        # it keeps the length honest instead of assuming origin-invariant
        # encoding, which is exactly the kind of assumption this codebase
        # has been burned by.
        _xa = _xt_layout.get(name)          # (X address, words) or None
        _lfo = "$facade" in src
        # LFOTAB, the module's ptable, or BOTH in one slot (LFOTAB
        # first; each literal rewritten to its own start), then ptable2.
        _ltab = ((LFO01 + LFOTAB) if LFO01_MARK in src else LFOTAB) \
            if _lfo else []
        _chain_to = None
        if HOOK_CHAIN_MARK in src:
            if src.count(HOOK_CHAIN_MARK) != 1:
                sys.exit(f"payload {tag}: {name}: expected one {HOOK_CHAIN_MARK} chain literal")
            _ovrs = [o for o in getattr(remix_modules()[name], "dsp_overrides", ())
                     if o.site_on(tag) is not None]
            if len(_ovrs) != 1 or (tag, _ovrs[0].site_on(tag)) not in hook_chain:
                sys.exit(f"payload {tag}: {name} carries {HOOK_CHAIN_MARK}, "
                         f"and its overridden hook was not placed before it")
            _chain_to = hook_chain[(tag, _ovrs[0].site_on(tag))] + 2

        def _try_runs(xh):
            """First run the module fits, as (run, table, source, origin,
            words, syms), and the last (origin, length) tried. `xh` is
            the XHARVEST start of each table block, or None."""
            fit, last = None, None
            for _r in runs:
                _c, _end = _r["cursor"], _r["base"] + _r["words"]
                _tab, _s2 = None, src
                if _lfo or _ptab:
                    _tab = _ltab + _ptab + _ptab2
                    if xh is not None:
                        _at, _at2 = xh[0], (xh[1] if _ptab2 else None)
                    else:
                        _at = _xa[0] if _xa is not None else _c
                        _at2 = _at + len(_ltab) + len(_ptab)
                    if xh is None and _xa is None and _c + len(_tab) > _end:
                        continue
                    if _lfo:
                        _s2 = _s2.replace("$facade", f"${_at:x}")
                    if _ptab:
                        _s2 = _s2.replace(PTABLE_MARK, f"${_at + len(_ltab):x}")
                    if _ptab2:
                        _s2 = _s2.replace(PTABLE2_MARK, f"${_at2:x}")
                    if xh is not None or _xa is not None:
                        _s2, _xt_sites[name] = _p2x(_s2, name)
                    else:
                        _c += len(_tab)
                if _chain_to is not None:
                    _wa, _ = assemble_syms(_s2.replace(HOOK_CHAIN_MARK, "$100"), _c, label=name)
                    _wb, _ = assemble_syms(_s2.replace(HOOK_CHAIN_MARK, "$200"), _c, label=name)
                    _diffs = [i for i, (x, y) in enumerate(zip(_wa, _wb)) if x != y]
                    if len(_diffs) != 1 or _diffs[0] == 0:
                        sys.exit(f"payload {tag}: {name}: {HOOK_CHAIN_MARK} did not assemble to one extension word")
                    _bra_pc = _c + _diffs[0] - 1
                    _s2 = _s2.replace(HOOK_CHAIN_MARK, f"${(_chain_to - _bra_pc) & 0xFFFFFF:x}")
                _w, _syms = assemble_syms(_s2, _c, label=name)
                if _chain_to is not None and len(_w) != len(_wa):
                    sys.exit(f"payload {tag}: {name}: chain displacement changed code length")
                last = (_c, len(_w))
                if _c + len(_w) <= _end:
                    fit = (_r, _tab, _s2, _c, _w, _syms)
                    break
            return fit, last

        _fit, _last, _xh = None, None, None
        if room >= 1 and _xa is None and _ptab and _xh_runs:
            # ROOM: the table goes to given-up X data first, so its words
            # stay free for the next module's code
            _xh = _xh_fit([_ltab + _ptab] + ([_ptab2] if _ptab2 else []))
            if _xh is not None:
                _fit, _last = _try_runs([a for a, _r in _xh])
                if _fit is None:
                    _xh = None
        if _fit is None:
            _fit, _last = _try_runs(None)
        if _fit is None and _xa is None and _ptab and _xh_runs:
            _blocks = [_ltab + _ptab] + ([_ptab2] if _ptab2 else [])
            _xh = _xh_fit(_blocks)
            if _xh is not None:
                _fit, _xlast = _try_runs([a for a, _r in _xh])
                if _fit is None:
                    _xh = None
        if _fit is None:
            if len(runs) < 2 and _last is not None:
                # ⚠️ WORDING FROZEN: the build report is API (refhash
                # hashes the failure text of the overrun cases too).
                raise _NoRoom(f"payload {tag}: {name} overruns the region "
                              f"({_last[0] + _last[1] - base_a} > {budget} "
                              f"words)")
            _big = max((r["base"] + r["words"] - r["cursor"]
                        for r in runs), default=0)
            _tot = sum(r["base"] + r["words"] - r["cursor"] for r in runs)
            raise _NoRoom(f"payload {tag}: {name} does not fit any harvested "
                     f"run -- {_tot} words are free across {len(runs)} "
                     f"separate runs but the largest single opening has "
                     f"only {_big}; harvest an effect BETWEEN two runs to "
                     f"join them into one")
        _r, tab, src, cursor, words, _syms = _fit
        _hooks = remix_modules()[name].dsp.hooks if name in remix_modules() else ()
        init_a, proc_a = _syms.get("init"), _syms.get("proc")
        if (name not in HOOKED and name not in STOCK_DSP
                and (init_a is None or proc_a is None)):
            sys.exit(f"payload {tag}: {name} has no init/proc labels")
        for _h in _hooks:
            if not _h.on(tag):
                continue
            if _h.label not in _syms:
                sys.exit(f"payload {tag}: {name}'s hook at P:0x{_h.site_on(tag):05x} names "
                         f"label {_h.label!r}, which the source does not define")
        if tab is not None and _xh is not None:
            _bl = [_ltab + _ptab] + ([_ptab2] if _ptab2 else [])
            for _i, (_b, (_a, _xr)) in enumerate(zip(_bl, _xh)):
                # a module that addresses these words itself would read
                # or write under the table (ledger.curve_bank_claims'
                # rule, for this ground)
                for _on, _osrc in plan:
                    for _g in ledger._X_ADDR.findall("\n".join(
                            l.split(";", 1)[0] for l in _osrc.splitlines())):
                        _v = int(next(h for h in _g if h), 16)
                        if _a <= _v < _a + len(_b):
                            sys.exit(f"payload {tag}: {_on} addresses "
                                     f"X:0x{_v:05x}, where {name}'s table "
                                     f"goes in {_xr['owner']}'s X data")
                for _on, _osrc in plan:
                    _om = remix_modules().get(_on)
                    for _dr in (_om.claims.dsp_ranges
                                if _om is not None and _om.claims is not None else ()):
                        if (_dr.space == "x" and not _dr.half_relative
                                and _dr.start < _a + len(_b) and _a < _dr.start + _dr.length):
                            sys.exit(f"payload {tag}: {_on} claims X:0x{_dr.start:05x}"
                                     f"+{_dr.length} ({_dr.what}), where {name}'s "
                                     f"table goes in {_xr['owner']}'s X data")
                place_xh(_b, _a)
                _xr["cursor"] = _a + len(_b)
                print(f"  {'PTABLE' if _i == 0 else 'PTABLE2':13} "
                      f"X:0x{_a:05x}..0x{_a + len(_b):05x} "
                      f"({len(_b):4d} words)  {name}'s table"
                      + (" block 1" if len(_bl) > 1 and _i == 0 else
                         " block 2" if _i else "")
                      + f"  in {_xr['owner']}'s X data (given up)")
            print(f"  {'':13} {name}: {_xt_sites[name]} p:( reads -> x:(")
        elif tab is not None and _xa is not None:
            if len(tab) != _xa[1]:
                sys.exit(f"payload {tag}: {name}'s table is {len(tab)} "
                         f"words, its X slot {_xa[1]}")
            place_x(tab, _xa[0])
            _both = _lfo and bool(_ptab)
            print(f"  {'LFOTAB+PTABLE' if _both else 'LFOTAB' if _lfo else 'PTABLE':13} "
                  f"X:0x{_xa[0]:05x}..0x{_xa[0] + len(tab):05x} "
                  f"({len(tab):4d} words)  "
                  + (f"rolled LFO lines {'0-7' if LFO01_MARK in src else '2-7'}"
                     if _lfo else "")
                  + (" + " if _both else "")
                  + (f"{name}'s table" if _ptab else "")
                  + f"  in the stock curve bank, {_xt_sites[name]} p:( "
                    f"reads -> x:(")
        elif tab is not None:
            place(tab, _r["cursor"])
            _both = _lfo and bool(_ptab)
            if _lfo:
                print(f"  {'LFOTAB+PTABLE' if _both else 'LFOTAB':13} "
                      f"P:0x{_r['cursor']:05x}.."
                      f"0x{_r['cursor'] + len(tab):05x} "
                      f"({len(tab):4d} words)  rolled LFO lines "
                      f"{'0-7' if LFO01_MARK in src else '2-7'}"
                      + (f" + {name}'s table" if _both else ""))
            else:
                print(f"  PTABLE        P:0x{_r['cursor']:05x}.."
                      f"0x{_r['cursor'] + len(tab):05x} "
                      f"({len(tab):4d} words)  {name}'s table")
        place(words, cursor)
        _r["cursor"] = cursor + len(words)
        for _h in _hooks:
            # the two stock words become `jsr >label`; the section
            # replays the displaced instruction (schema.DspHook)
            if not _h.on(tag):
                continue
            _hs = _h.site_on(tag)
            _got = (rdw_p_at(_hs), rdw_p_at(_hs + 1))
            _want = _h.stock_on(tag)
            if _got != _want:
                sys.exit(f"payload {tag}: {name}'s hook site P:0x{_hs:05x} holds "
                         f"{_got[0]:06x} {_got[1]:06x}, not stock "
                         f"{_want[0]:06x} {_want[1]:06x}; refusing")
            if DSP_OVR.get((tag, _hs)) == name:
                _eoff = _syms[_h.label] - cursor
                if tuple(words[_eoff:_eoff + 2]) != _want:
                    sys.exit(f"payload {tag}: {name} {_h.label} does not start with the displaced "
                             f"stock instruction {_want[0]:06x} {_want[1]:06x}; refusing to chain")
                hook_chain[(tag, _hs)] = _syms[_h.label]
                print(f"  {'HOOK':13} P:0x{_hs:05x}    {name} {_h.label} P:0x{_syms[_h.label]:05x} "
                      f"BRIDGED: another section's hook chains past its replay")
                continue
            wrw_p_at(_hs, 0x0BF080)
            wrw_p_at(_hs + 1, _syms[_h.label])
            print(f"  {'HOOK':13} P:0x{_hs:05x} -> {name} {_h.label} "
                  f"P:0x{_syms[_h.label]:05x}  {_h.note}")
        if name in HOOKED or name in STOCK_DSP:
            print(f"  {name:13} P:0x{cursor:05x}..0x{cursor + len(words):05x} "
                  f"({len(words):4} words)  no dispatch entry: reached by its hook(s)"
                  + (f"; id 0x{NEW_IDS[name]:02x} dispatches stock "
                     f"{_MODS[name].menu.replaces}" if name in STOCK_DSP else ""))
            cursor += len(words)
            continue
        if name == frame_engine:
            frame_entries = init_a, proc_a
            # the engine runs off the tracks: a track holding its id is dry
            init_a, proc_a = (pp["nul_i"], pp["nul_p"]) if _dry else (fb_init, fb_proc)
        wrw_p(pp["xtab"] + NEW_IDS[name] * 3, init_a)
        wrw_p(pp["xtab"] + (PROC_OFF + NEW_IDS[name]) * 3, proc_a)
        if name == REMIX.fallback:
            wrw_p(pp["xtab"] + NONE_ID * 3, init_a)          # id 0 alias,
            wrw_p(pp["xtab"] + (PROC_OFF + NONE_ID) * 3, proc_a)   # fresh = send
            fb_init, fb_proc = init_a, proc_a
        extra = (f"  Y base 0x{0x38000 if DEV else pp['ybase']:x}"
                 + ("  (shipping payload-B address, see plan above)"
                    if DEV and pp['ybase'] != 0x38000 else "")
                 if name == "DELAY SERVER" else "")
        print(f"  {name:13} P:0x{cursor:05x}..0x{cursor + len(words):05x} "
              f"({len(words):4} words)  id 0x{NEW_IDS[name]:02x}{extra}")
        cursor += len(words)

    _alias_unplaced_ids(pp, rdw_p, wrw_p, _dry, _omitted, absent, fb_init, fb_proc)
    cursor = _place_delay_probe(pp, wrw_p, _end_of_run, cursor, fb_init, fb_proc, place, probe)
    _report_region(runs, _harvest, _sp, base_a, budget, cursor)
    _null_donor_ids(tag, pp, rd32, wr32, wrw_p, runs, _dev_chorus, _dry, _harvest, _sp, _written, _xt_base,
                    _xt_layout, _xt_readers, base_a, cursor, fb_pos)
    return dev_delay


def _place_units(img, _cave_top, _exports, _last_placed, _link, _ovf_top, _resident_links, _sym, _units, cave_limit):
    """The linked units that live in ROM, assembled and linked at the addresses they get here."""
    for _m, _u in _units:
        _work = pathlib.Path("out/linked") / _m.name / _u.label
        _work.mkdir(parents=True, exist_ok=True)
        _src = pathlib.Path(_u.source)
        # Linked.defsyms: a bridge's target, else an earlier global, else
        # the declared value; the oracle links the declared values.
        _decl = dict(_u.defsyms)
        _mine = tuple((n, _exports.get(n, v)) for n, v in _u.defsyms)
        _rest = tuple((n, v) for n, v in _exports.items() if n not in _decl)
        for _n, _v in _mine:
            if _v != _decl[_n]:
                print(f"  {_u.label}: {_n} -> 0x{_v:08x} (declared 0x{_decl[_n]:x})")
        _sel = {_k: remix_modules()[_k] for _k in REMIX.modules}
        _inc = None
        if _u.include is not None:
            _inc = _work
            (_work / "remix.inc").write_text(_u.include(_sel, REMIX))
        _uref = _u.reference_for(_sel)
        if _uref is not None:
            _ra, _rsha = _uref
            (_work / "ref").mkdir(exist_ok=True)
            _rb, _, _ = _link(_src, _ra, _u.cpu, _work / "ref", defsyms=tuple(_u.defsyms) + _rest,
                              incdir=_inc, asdefs=tuple(_u.defsyms))
            _got = hashlib.sha256(_rb).hexdigest()
            if _got != _rsha:
                sys.exit(f"{_m.key} {_u.label}: linked at the author's address "
                         f"0x{_ra:08x} it is {len(_rb)} B sha256 {_got}, not the "
                         f"author's {_rsha} -- source or toolchain drift; refusing")
        _at = _u.cave_addr if _u.cave_addr is not None else (_cave_top + 0x7f) & ~0x7f
        _b, _syms, _glob = _link(_src, _at, _u.cpu, _work, defsyms=_mine + _rest, incdir=_inc,
                                 asdefs=_mine)
        if _u.runtime_refs:
            # Author-reference values are temporary imports, not exports other
            # units may resolve. Only the final runtime supplies these names.
            _late_names = {ref[0] for ref in _u.runtime_refs}
            _glob = {n: v for n, v in _glob.items() if n not in _late_names}
            _resident_links.append((_u, _at, _b, _glob, _mine, _rest, _inc, _work))
        _exports.update(_glob)
        if _at >= SAFE_CAVE_CEIL:
            sys.exit(f"{_u.label}: linked at 0x{_at:08x}, above the safe ceiling")
        if any(img[_at - BASE:_at - BASE + len(_b)]):
            sys.exit(f"{_m.key} {_u.label} at 0x{_at:08x} not free")
        _in = CLONE_BASE <= _at < cave_limit
        if _in and _at + len(_b) > cave_limit:
            sys.exit(f"{_u.label}: past the stock zero run")
        img[_at - BASE:_at - BASE + len(_b)] = _b
        _sym[_u.label] = _syms
        _matches = " -- matches the author's build at 0x%08x" % _uref[0] if _uref else ""
        print(f"  {_m.key}: {_u.label} {len(_b)} B linked at 0x{_at:08x}"
              f"{' (pinned)' if _u.cave_addr is not None else ''}"
              f"{_matches}")
        if _in:
            if _at + len(_b) > _cave_top:
                _cave_top, _last_placed = _at + len(_b), f"{_m.key}'s {_u.label}"
        elif OVERFLOW_RUN <= _at < OVERFLOW_RUN_END:
            _ovf_top = max(_ovf_top, (_at + len(_b) + 3) & ~3)
    return _cave_top, _last_placed, _ovf_top


def _place_caves(img, wr32, _cave_top, _exports, _last_placed, _link, _ovf_top, _plan, _sym, _toolchain, cave_limit,
                 clone_addr):
    """The ColdFire caves (schema.CavePatch) and the hooks that reach them."""
    _pool_caves = []          # (label, addr, length, declared base literals)
    for _c, _b in _plan:
        _floating = _c.cave_addr is None
        if _floating:
            _c = dataclasses.replace(_c, cave_addr=(_cave_top + 0x7f) & ~0x7f)
        # ⚠️ A CAVE MAY LIVE OUTSIDE THE CLONE WINDOW. The region from
        # CLONE_BASE to the chooser list is crowded -- six descriptor clones
        # and fifteen label formatters left 84 bytes on the rig -- and
        # docs/firmware/MAINMENU.md names two other unclaimed runs. A cave pinned into
        # one of those is checked for being FREE (below) and for not
        # overlapping another module's cave (the ledger), but it neither
        # follows nor advances this region's cursor.
        if _c.cave_addr >= SAFE_CAVE_CEIL:
            sys.exit(
                f"{_c.label}: cave pinned at 0x{_c.cave_addr:08x}, at or above "
                f"the safe ceiling 0x{SAFE_CAVE_CEIL:08x}. That is OS image "
                f"data (bss), not free space -- it reads zero at rest and the "
                f"PROJECT subsystem clobbers it at runtime (tag 91 crashed on "
                f"[PROJ]). Place the cave in the decoded 0x400d2000..0x400d8000 "
                f"free region.")
        _inside = CLONE_BASE <= _c.cave_addr < cave_limit
        if _floating and _c.cave_addr + len(_b) > cave_limit \
                and ((_ovf_top + 3) & ~3) + len(_b) <= OVERFLOW_RUN_END:
            # A floating cave past the clone window goes to the second zero
            # run, as a linked source cave that outgrows it does below. Test
            # its end, not _inside: the 128-byte rounding can put its start
            # past cave_limit already, on the chooser list.
            _c = dataclasses.replace(_c, cave_addr=(_ovf_top + 3) & ~3)
            _inside = False
            print(f"  {_c.label}: past the clone window, placed in the overflow run")
        elif _floating and not _inside:
            # past the window, and the overflow run is too full for it
            sys.exit(f"{_c.label}: {len(_b)} B fits neither the clone window "
                     f"(full to 0x{cave_limit:08x}) nor the overflow run (next free "
                     f"0x{(_ovf_top + 3) & ~3:08x}, ends 0x{OVERFLOW_RUN_END:08x})")
        if _inside:
            if _c.cave_addr < _cave_top:
                sys.exit(f"{_c.label} at 0x{_c.cave_addr:08x} overlaps what precedes it "
                         f"in the clone window ({_last_placed}, which ends at 0x{_cave_top:08x})")
            if _c.cave_addr + len(_b) > cave_limit:
                sys.exit(f"{_c.label}: {len(_b)} B at 0x{_c.cave_addr:08x} runs past the stock "
                         f"zero run's limit 0x{cave_limit:08x} by "
                         f"{_c.cave_addr + len(_b) - cave_limit} B (the long chooser list follows)")
        if _c.hook_addr is not None:
            got = bytes(img[_c.hook_addr - BASE:
                            _c.hook_addr - BASE + len(_c.hook_stock)])
            if got != _c.hook_stock:
                sys.exit(f"{_c.label} hook site 0x{_c.hook_addr:08x} is not "
                         f"stock ({got.hex()}) -- refusing")
        _pokes = ()
        if _c.emit is not None:
            # A cave that points at itself: its bytes are a function of the
            # address the line above just resolved (schema.CavePatch.emit).
            _b, _pokes = _c.emit(_c.cave_addr)
        if any(img[_c.cave_addr - BASE:_c.cave_addr - BASE + len(_b)]):
            sys.exit(f"{_c.label} not free")
        if OVERFLOW_RUN <= _c.cave_addr < OVERFLOW_RUN_END:
            _ovf_top = max(_ovf_top, (_c.cave_addr + len(_b) + 3) & ~3)
        # SOURCE IS THE TRUTH when a toolchain is present (schema.CavePatch):
        # the cave is assembled and LINKED at the address just resolved and
        # those bytes are written; the reference -- `pinned`, or the bytes an
        # emit() returned -- must match or the build refuses. An emit() that
        # returns b"" hands the bytes to the source entirely (its pokes still
        # apply). An emit() that returns bytes is the legacy hand-assembled
        # path and is left exactly alone. Without a toolchain the reference
        # is written, as it always was.
        _legacy_emit = _c.emit is not None and len(_b) > 0
        if _c.source and _toolchain and not _legacy_emit:
            # A bridge may redefine one of this cave's defsyms (CC_NEXT):
            # the linked bytes then differ from the ratified form by exactly
            # that address, so the oracle is set aside for it and said so.
            _bridged = [n for n, _v in _c.defsyms if n in _exports]
            _cdefs = tuple((n, _exports.get(n, v)) for n, v in _c.defsyms)
            _lb, _lsyms, _lglob = _link(
                _c.source, _c.cave_addr, _c.cpu,
                pathlib.Path("out/linked/caves") / re.sub(r"\W+", "_", _c.label),
                sections=(".text",), defsyms=_cdefs + tuple(_exports.items()), asdefs=_cdefs)
            _exports.update(_lglob)
            _ref = (_c.reference(_c.cave_addr) if _c.reference is not None
                    else _c.pinned if _c.emit is None else _b)
            if _bridged:
                print(f"  {_c.label}: {', '.join(f'{n} -> 0x{_exports.get(n, 0):08x}' for n in _bridged)}"
                      f" (bridged; the ratified-bytes oracle is set aside for this cave)")
                _ref = b""
            if _ref and _lb != _ref:
                sys.exit(f"{_c.source} linked at 0x{_c.cave_addr:08x} no longer "
                         f"matches the bytes the manifest ratifies ({len(_lb)} vs "
                         f"{len(_ref)} B) -- re-pin them in the manifest deliberately")
            if not _ref and not _lb:
                sys.exit(f"{_c.label}: source produced no bytes")
            if _c.reserve and len(_lb) > _c.reserve:
                sys.exit(f"{_c.label}: linked {len(_lb)} B exceeds its declared "
                         f"reserve of {_c.reserve} B")
            if _floating and _inside and _c.cave_addr + len(_lb) > cave_limit:
                # A floating source cave that no longer fits the clone window
                # (the ROM units come first since 15 Sep 2026) goes to the
                # second zero run, as the label formatters do; re-linked
                # there, since its absolute references follow the address.
                _at2 = (_ovf_top + 3) & ~3
                if _at2 + len(_lb) > OVERFLOW_RUN_END:
                    sys.exit(f"{_c.label}: {len(_lb)} B fits neither the clone "
                             f"window (from 0x{_c.cave_addr:08x}) nor the overflow run")
                _c = dataclasses.replace(_c, cave_addr=_at2)
                _inside = False
                _lb, _lsyms, _lglob = _link(
                    _c.source, _c.cave_addr, _c.cpu,
                    pathlib.Path("out/linked/caves") / re.sub(r"\W+", "_", _c.label),
                    sections=(".text",), defsyms=_cdefs + tuple(_exports.items()), asdefs=_cdefs)
                _exports.update(_lglob)
                if _ref and _c.reference is not None:
                    _ref = _c.reference(_c.cave_addr)
                    if _lb != _ref:
                        sys.exit(f"{_c.source} linked at 0x{_c.cave_addr:08x} no longer "
                                 f"matches the bytes the manifest ratifies")
                _ovf_top = (_c.cave_addr + len(_lb) + 3) & ~3
                if _c.emit is not None:
                    _, _pokes = _c.emit(_c.cave_addr)     # the dispatch repoint follows the cave
                print(f"  {_c.label}: past the clone window, placed in the overflow run")
            if any(img[_c.cave_addr - BASE:_c.cave_addr - BASE + len(_lb)]):
                sys.exit(f"{_c.label} not free")
            _b = _lb
            _sym[_c.label] = _lsyms
        elif _c.source and not _legacy_emit and not _b:
            sys.exit(f"{_c.label}: its source is the only truth and there is no "
                     f"m68k-elf toolchain -- run `make setup`")
        img[_c.cave_addr - BASE:_c.cave_addr - BASE + len(_b)] = _b
        if OVERFLOW_RUN <= _c.cave_addr < OVERFLOW_RUN_END:
            _ovf_top = max(_ovf_top, (_c.cave_addr + len(_b) + 3) & ~3)
        if _c.pool_base_literals:
            _pool_caves.append((_c.label, _c.cave_addr, len(_b), _c.pool_base_literals))
        for _pa, _expect, _write in _pokes:
            _got = bytes(img[_pa - BASE:_pa - BASE + len(_expect)])
            if _got != _expect:
                sys.exit(f"{_c.label}: 0x{_pa:08x} holds {_got.hex()}, not "
                         f"stock {_expect.hex()} -- refusing to write over a "
                         f"table that is not where we think it is")
            img[_pa - BASE:_pa - BASE + len(_write)] = _write
            print(f"    poke 0x{_pa:08x}: {_expect.hex()} -> {_write.hex()}")
        if _c.hook_addr is not None:
            # The jsr is six bytes; the rest of the displaced span is nops.
            # hook_stock is whole instructions, so its length is the span:
            # ten for both tempo-sync caves, eight for cfprobe (a jsr plus
            # a move-to-SR). Anything shorter than the jsr, or odd, is a
            # manifest error.
            _n = len(_c.hook_stock)
            assert _n >= 6 and _n % 2 == 0, \
                f"{_c.label}: hook_stock must be >= 6 even bytes, got {_n}"
            img[_c.hook_addr - BASE:_c.hook_addr - BASE + _n] = \
                b"\x4e\xb9" + _c.cave_addr.to_bytes(4, "big") \
                + b"\x4e\x71" * ((_n - 6) // 2)
        _reg = _c.registers_formatter
        if _reg is not None and _reg.wraps:
            sys.exit(f"{_c.label}: a wrapping formatter (FormatterReg.wraps) is a DRAM unit's")
        if _reg is not None and _reg.module in clone_addr:
            wr32(clone_addr[_reg.module] + 0x0ca + _reg.slot * 4,
                 _c.cave_addr + _reg.offset)
            wr32(clone_addr[_reg.module] + 0x0fa + _reg.slot * 4, 0)
        _hook = (f", hook at 0x{_c.hook_addr:08x}"
                 if _c.hook_addr is not None else "")
        print(f"  {_c.label}: {len(_b)} bytes at 0x{_c.cave_addr:08x}"
              f"{_hook}{_c.report_note}")
        if _inside:
            _cave_top, _last_placed = _c.cave_addr + len(_b), _c.label
    return _cave_top, _ovf_top, _pool_caves


def _plan_labels(_dram, _dram_clones, clone_addr):
    """The label formatters to build; in a remix with DRAM units, theirs and the clones' units,
    added to `_dram`."""
    # ---- the label formatters' plan (placed below, after the links) -----
    # One entry per select that prints its words: (module, slot, param,
    # renames, names table). The table is the clone's own (P + NAMES_AT) or,
    # for a host_slots module, the screen's NAMES_xx, by symbol: in a remix
    # with DRAM units the formatters are DRAM units themselves (8 Oct 2026;
    # the clone window and the overflow run until then), linked with the
    # rest of the runtime, so the table may be another unit's.
    _lplan = []
    for name in CLONED_ORDER:
        # A BLANKED module's page draws no knobs, so nothing ever calls its
        # label formatters: skip them. On the rig that is the
        # two hosts' six select labels, ~500 B the bus screen needs. The
        # screen prints its own words (busscreen VERB_SELECTS / DLY_SELECTS).
        if name in BLANKED:
            continue
        for _i, _p in enumerate(_MODS[name].params):
            if not _p.prints_labels:
                continue
            # A MODE select with views gets the BIGGER cave: it renames the
            # knobs around it before printing its own word, so the panel
            # stops calling BusDelay's grain scatter "MDEP" (tools/
            # mode_names.py). Everything else keeps the plain label cave.
            _mod = _MODS[name]
            _views = _mod.name_views_for(_i)
            _ren = (mode_names.complete(_mod, _i, _views) if _views else {})
            # Only the MODE select names itself (15 Sep 2026, image 26): a
            # select whose word is not self-explaining (SIZE, SHFT,
            # RATE) keeps its name, the tick widget flashing the word.
            if _i == _mod.mode_slot:
                _ren = mode_names.with_selfname(_ren, _i, _p.labels)
            _desc = None
            if _ren:
                _desc = (f"{_clone_sym(name)}+0x{mode_names.NAMES_AT:x}" if _dram_clones
                         else clone_addr[name] + mode_names.NAMES_AT)
            if _ren and name in HOST_SLOTS:
                # the renames go to the screen's own table: the shared
                # descriptor keeps the host page's one name
                _desc = f"NAMES_{NEW_IDS[name]:02x}"
            _lplan.append((name, _i, _p, _ren, _desc))
    _ldram = {}                     # (module, slot) -> its DRAM unit's label
    if _dram_clones:
        # The clones' home in the runtime: zeros the link places, filled
        # from the staging bytes when every pass has written them.
        _csrc = pathlib.Path("out/generated/clones.s")
        _csrc.parent.mkdir(parents=True, exist_ok=True)
        _csrc.write_text("        .text\n" + "".join(
            f"        .balign 4\n        .globl  {_clone_sym(n)}\n{_clone_sym(n)}:\n"
            f"        .space  {DESC_LEN}\n" for n in CLONED_ORDER))
        _dram.append((_MODS[CLONED_ORDER[0]], Linked("clones", str(_csrc.resolve()), dram=True)))
    if _dram:
        _lsrc = pathlib.Path("out/generated/labels")
        _lsrc.mkdir(parents=True, exist_ok=True)
        for name, _i, _p, _ren, _desc in _lplan:
            _ul = f"lfmt_{NEW_IDS[name]:02x}_{_i}"
            _body = (mode_names.source(_p.labels, _desc, _ren) if _ren
                     else label_fmt.source(_p.labels))
            assert _body.startswith("        .text\n")
            _f = _lsrc / f"{_ul}.s"
            _f.write_text(f"        .text\n        .globl  {_ul}\n{_ul}:\n"
                          + _body[len("        .text\n"):])
            _dram.append((_MODS[name], Linked(_ul, str(_f.resolve()), dram=True)))
            _ldram[(name, _i)] = _ul
    return _ldram, _lplan


def _reserve_arena(img, _FIT, _defs_for, _dram, _fixed, _platform, _regions):
    """The platform's arena reserve, sized by a first link of the DRAM runtime."""
    _plinked = None                 # stays None in a remix with no DRAM unit
    _reservations = []
    _reserve = None
    _pbase = arena.BASE
    if _dram:
        _platform((arena.BASE, arena.MAX_RESERVE), arena.BASE + arena.MAX_RESERVE)
        _ptop = json.loads(pathlib.Path("out/platform", platform_build.LAYOUT).read_text())["top"]
        _ppages = platform_build.pages_needed(arena.BASE, _ptop, _regions, _fixed)
        # pages a run of this build asked for when the clones' bytes packed past the
        # ceiling (_relink below); 0 for every build that fits the first time
        _ppages += int(os.environ.get("OCTABAM_RESERVE_EXTRA", "0"))
        for _try in range(4):
            _reserve = (arena.BASE, _ppages * arena.PAGE)
            _pbase = arena.BASE + _ppages * arena.PAGE
            try:
                _plinked = _platform(_reserve, _pbase)
                break
            except SystemExit as _e:
                if not any(_f in str(_e) for _f in _FIT):
                    raise
                _ppages += 1
        else:
            sys.exit("MEMORY: the platform runtime did not fit four pages past its sized reserve")
        _reservations.append(("octabam platform", "bottom", _ppages))
    _pdefs, _unit_defs = _defs_for(_pbase)
    if _reservations:
        _placed, _abase, _acount = arena.layout(_reservations)
        for _pa, _pexp, _pw, _pnote in arena.pokes(_reservations):
            _got = bytes(img[_pa - BASE:_pa - BASE + len(_pexp)])
            if _got != _pexp:
                sys.exit(f"arena: 0x{_pa:08x} ({_pnote}) holds {_got.hex()}, not stock "
                         f"{_pexp.hex()} -- another module got there first; refusing")
            img[_pa - BASE:_pa - BASE + len(_pw)] = _pw
        _lay = json.loads(pathlib.Path("out/platform", platform_build.LAYOUT).read_text())
        print("\n=== MEMORY: the platform's arena reserve ===")
        _rows = {}
        for _k, _l, _td, _bss in _lay["units"]:
            # the build's own units: the descriptor clones, the label formatters
            _k = ("(descriptor clones)" if _l == "clones" else
                  "(label formatters)" if _l.startswith("lfmt_") else _k)
            _r = _rows.setdefault(_k, [0, 0, 0])
            _r[0] += 1
            _r[1] += _td
            _r[2] += _bss
        for _k, (_nu, _td, _bss) in _rows.items():
            print(f"  {_k:24s} {_nu:2d} unit(s)  {_td:>10,} B code+data  {_bss:>10,} B .bss")
        print(f"  {'(link alignment)':24s}            "
              f"{_lay['runtime_end'] - _lay['base'] - sum(r[1] for r in _rows.values()):>10,} B")
        print(f"  {'loader stage':24s}            {_lay['stage_end'] - _lay['stage']:>10,} B  "
              f"packed runtime, dead after the boot depack")
        for _rs, (_ra, _rn) in _lay.get("regions", {}).items():
            _ro = next((_k for _k in REMIX.modules
                        for _r in getattr(remix_modules()[_k], "dram_regions", ()) if _r.symbol == _rs),
                       "(DSP tail)")    # the tail's pre-boot copy (TAIL_REGION)
            print(f"  {_ro + ' ' + _rs:24s}            {_rn:>10,} B  DramRegion at 0x{_ra:08x}")
        for _fl, _flo, _fhi in _fixed:
            print(f"  {_fl:24s}            {_fhi - _flo:>10,} B  ArenaReserve at 0x{_flo:08x}")
        for _p in _placed:
            print(f"  arena: {_p.owner} takes {_p.pages} pages at the {_p.where}, "
                  f"0x{_p.start:08x}..0x{_p.end:08x} ({_p.pages * arena.PAGE:,} B)")
        print(f"  arena: base 0x{_abase:08x}, {_acount:,} pages "
              f"({_acount * arena.PAGE // 1048576} MB) left for samples and recorders "
              f"(stock {arena.PAGES:,}); {len(arena.pokes(_reservations))} words rewritten")
    return _pbase, _pdefs, _plinked, _reserve, _unit_defs


def _link_runtime(img, wr32, _appends, _dram, _early, _exports, _link, _platform_at, _plinked, _regions, _reserve,
                  _resident_links, _sel, _sym, _wrapping, clone_addr):
    """The DRAM runtime's symbols, checks and boot detour; the loader and payloads go in `_appends`."""
    _pgsyms = _psyms = _punits = None       # stay None in a remix with no DRAM unit
    if _dram:
        _pappend, _psyms, _pgsyms, _punits, _ploader, _boot, _pnames = _plinked
        for _m, _u in _early:
            _sym[_u.label] = _ploader
            print(f"  {_m.key}: {_u.label} in the loader at 0x{_ploader.get(_u.label, 0):08x}")
        for _m, _u in _dram:
            # refs name units; each unit's table holds its own symbols, so a
            # same-named label in another unit cannot shadow a detour's target
            _sym[_u.label] = _punits[_u.label]
            _uref = _u.reference_for(_sel)
            if _uref is not None:
                # The author's oracle for a DRAM unit: linked alone at the
                # author's own address, for the chip (the platform's ISA),
                # with the declared defsyms and this remix's remix.inc.
                _ra, _rsha = _uref
                _rw = pathlib.Path("out/platform/ref") / _u.label
                _rw.mkdir(parents=True, exist_ok=True)
                _rinc = None
                if _u.include is not None:
                    _rinc = _rw
                    (_rw / "remix.inc").write_text(_u.include(_sel, REMIX))
                _rb, _, _ = _link(pathlib.Path(_u.source), _ra, "54455", _rw,
                                  defsyms=tuple(_u.defsyms), incdir=_rinc, asdefs=tuple(_u.defsyms))
                _got = hashlib.sha256(_rb).hexdigest()
                if _got != _rsha:
                    sys.exit(f"{_m.key} {_u.label}: linked at the author's address "
                             f"0x{_ra:08x} it is {len(_rb)} B sha256 {_got}, not the "
                             f"author's {_rsha} -- source or toolchain drift; refusing")
                print(f"  {_m.key} {_u.label}: matches the author's build at 0x{_ra:08x} ({len(_rb):,} B)")
        _exports.update(_pgsyms)
        # Entry addresses were needed to link the runtime; now complete the
        # reverse references using that runtime's per-unit symbol tables.
        from remix import resident_link
        for _u, _at, _before, _oldglob, _mine, _rest, _inc, _work in _resident_links:
            try:
                _resolved = resident_link.resolve(_u, _punits)
                _defs = tuple((n, _resolved.get(n, v)) for n, v in _mine)
                _after, _syms, _glob = _link(pathlib.Path(_u.source), _at, _u.cpu, _work,
                                            defsyms=_defs + _rest, incdir=_inc, asdefs=_defs)
                _glob = {n: v for n, v in _glob.items() if n not in _resolved}
                resident_link.check_layout(_u.label, _before, _oldglob, _after, _glob)
            except ValueError as _error:
                sys.exit(str(_error))
            if bytes(img[_at - BASE:_at - BASE + len(_before)]) != _before:
                sys.exit(f"{_u.label}: resident bytes changed before runtime reference link")
            img[_at - BASE:_at - BASE + len(_after)] = _after
            _sym[_u.label] = _syms
            # --defsym imports also appear in nm's global table. They may
            # contain staging addresses (notably CLONE_*); retain the final
            # provider exports installed above, publishing only this unit's own.
            _imports = dict(_rest)
            _exports.update({n: v for n, v in _glob.items() if n not in _imports})
            print(f"  {_u.label}: {len(_resolved)} runtime references resolved; resident layout unchanged")
        # DRAM label formatters (Linked.registers_formatter), as the cave
        # registration above: skipped for a module not cloned or BLANKED,
        # (CAVE OFF drops TEMPO SYNC's unit itself).
        for _m, _u in _dram:
            _reg = _u.registers_formatter
            if _reg is None or _reg.module not in clone_addr or _reg.module in BLANKED:
                continue
            _fa = _psyms[_reg.symbol] + _reg.offset
            if _reg.wraps:
                # written after the raw descriptor words (1c), over A only
                _wrapping.append((_m.key, _u.label, _reg, _fa))
                continue
            wr32(clone_addr[_reg.module] + 0x0ca + _reg.slot * 4, _fa)
            wr32(clone_addr[_reg.module] + 0x0fa + _reg.slot * 4, 0)
            print(f"  {_m.key} {_u.label}: {_reg.symbol} 0x{_fa:08x} registered as "
                  f"{_reg.module} p{_reg.slot}'s formatter")
        _platform_at = len(_appends)
        _appends.append(("octabam loader + payloads (" + ", ".join(_pnames) + ")", _pappend))
        _ba, _bexp, _bw, _bnote = _boot
        _got = bytes(img[_ba - BASE:_ba - BASE + len(_bexp)])
        if _got != _bexp:
            sys.exit(f"boot site 0x{_ba:08x} holds {_got.hex()}, not stock "
                     f"{_bexp.hex()} -- refusing to redirect boot")
        img[_ba - BASE:_ba - BASE + len(_bw)] = _bw
        print(f"    poke 0x{_ba:08x}: {_bexp.hex()} -> {_bw.hex()}  {_bnote}")
        _dsize = sum(1 for _ in _dram)
        print(f"  platform runtime: {_dsize} DRAM unit(s) linked at "
              f"0x{_reserve[0]:08x}, payloads {', '.join(_pnames)}, "
              f"append {len(_pappend):,} B at 0x{platform_build.LOADER_AT:08x}"
              if _reserve else
              f"  platform loader: payloads {', '.join(_pnames)}, "
              f"append {len(_pappend):,} B at 0x{platform_build.LOADER_AT:08x}")
        for _s, _n, _al in _regions:
            print(f"  dram region: {_s} {_n:,} B at 0x{_psyms[_s]:08x}")
    return _pgsyms, _platform_at, _psyms, _punits


def _write_tables(img, rd32, wr32, _cave_top, _ovf_top, _ovr_detours, _sym, cave_limit):
    """The grown tables, detours, symbol refs and pokes of the linked units."""
    for _m, _t in [(remix_modules()[_k], _t) for _k in REMIX.modules
                   for _t in getattr(remix_modules()[_k], "tables", ())]:
        if _t.refs and all((_ra, _m.key) in _ovr_detours for _ra, _old in _t.refs):
            print(f"  {_m.key}: table {_t.label} bridged -- another module stands in for "
                  f"every ref; not placed")
            continue
        _ents = _t.entries([rd32(_t.old + i * 4) for i in range(_t.count)],
                           [_sym[u][s] for u, s in _t.symbols])
        _blob = b"".join(v.to_bytes(4, "big") for v in _ents)
        # An array of pointers needs its own 4 bytes and no more; 128 is every other remix's
        # placement, kept so their images do not move (Remix.pack_tables).
        _pad = 3 if REMIX.pack_tables else 0x7f
        _at = (_cave_top + _pad) & ~_pad
        _in = _at + len(_blob) <= cave_limit
        if not _in:
            # past the clone window: the overflow run, as a floating cave
            _at = (_ovf_top + 3) & ~3
            if _at + len(_blob) > OVERFLOW_RUN_END:
                sys.exit(f"{_m.key} table {_t.label} ({len(_blob)} B) fits neither the "
                         f"clone window nor the overflow run")
        if any(img[_at - BASE:_at - BASE + len(_blob)]):
            sys.exit(f"{_m.key} table {_t.label} at 0x{_at:08x} not free")
        img[_at - BASE:_at - BASE + len(_blob)] = _blob
        if _in:
            _cave_top = _at + len(_blob)
        else:
            _ovf_top = (_at + len(_blob) + 3) & ~3
        for _ra, _old in _t.refs:
            if (_ra, _m.key) in _ovr_detours:
                print(f"    ref 0x{_ra:08x}: bridged -- another module stands in for it")
                continue
            if rd32(_ra) != _old:
                sys.exit(f"{_m.key} table {_t.label}: ref 0x{_ra:08x} holds "
                         f"0x{rd32(_ra):08x}, not 0x{_old:08x}; refusing")
            wr32(_ra, _at)
        print(f"  {_m.key}: table {_t.label} {_t.count}+{len(_t.symbols)} entries at "
              f"0x{_at:08x}, {len(_t.refs)} refs repointed"
              + (f", inserted at {_t.insert_at}" if _t.insert_at is not None else ""))

    for _m, _d in [(remix_modules()[_k], _d) for _k in REMIX.modules
                   for _d in getattr(remix_modules()[_k], "detours", ())]:
        if (_d.site, _m.key) in _ovr_detours:
            print(f"  {_m.key}: detour at 0x{_d.site:08x} bridged -- another module's stub "
                  f"stands in for it")
            continue
        _n = _d.pad_to or 6
        assert _n >= 6 and _n % 2 == 0, \
            f"{_m.key} detour at 0x{_d.site:08x}: pad_to {_n} must be an even count >= 6"
        assert len(_d.expect) >= _n, \
            f"{_m.key} detour at 0x{_d.site:08x}: expect covers {len(_d.expect)} of the {_n} bytes written"
        _got = bytes(img[_d.site - BASE:_d.site - BASE + len(_d.expect)])
        if _got != _d.expect:
            sys.exit(f"{_m.key} detour {_d.note or _d.symbol} at 0x{_d.site:08x} finds "
                     f"{_got.hex()}, not {_d.expect.hex()}; refusing")
        if _d.target is None and _d.symbol not in _sym.get(_d.unit, {}):
            sys.exit(f"{_m.key} detour {_d.symbol} at 0x{_d.site:08x}: {_d.unit} does "
                     f"not define it; refusing")
        _target = _d.target if _d.target is not None else _sym[_d.unit][_d.symbol]
        _op = {"jmp": b"\x4e\xf9", "jsr": b"\x4e\xb9", "lea": _d.expect[:2]}[_d.kind]
        _w = _op + _target.to_bytes(4, "big")
        img[_d.site - BASE:_d.site - BASE + _n] = _w + b"\x4e\x71" * ((_n - 6) // 2)
        _what = f"{_d.unit}:{_d.symbol}" if _d.target is None else "stock"
        print(f"  {_m.key}: {_d.kind} 0x{_d.site:08x} -> {_what} 0x{_target:08x}  {_d.note}")

    for _m, _r in [(remix_modules()[_k], _r) for _k in REMIX.modules
                   for _r in getattr(remix_modules()[_k], "symbol_refs", ())]:
        if (_r.addr, _m.key) in _ovr_detours:
            print(f"    ref 0x{_r.addr:08x}: {_m.key}:{_r.symbol} bridged -- another "
                  f"module stands in for it")
            continue
        _got = rd32(_r.addr)
        if _got != _r.expect:
            sys.exit(f"{_m.key} symbol ref {_r.note or _r.symbol} at "
                     f"0x{_r.addr:08x} finds 0x{_got:08x}, not "
                     f"0x{_r.expect:08x}; refusing")
        if _r.symbol not in _sym.get(_r.unit, {}):
            sys.exit(f"{_m.key} symbol ref {_r.symbol} at 0x{_r.addr:08x}: {_r.unit} does "
                     f"not define it; refusing")
        _target = _sym[_r.unit][_r.symbol] + _r.addend
        wr32(_r.addr, _target)
        print(f"    ref 0x{_r.addr:08x}: 0x{_r.expect:08x} -> "
              f"{_r.unit}:{_r.symbol} 0x{_target:08x}  {_r.note}")

    for _m, _p in [(remix_modules()[_k], _p) for _k in REMIX.modules
                   for _p in getattr(remix_modules()[_k], "pokes", ())]:
        if (_p.addr, _m.key) in _ovr_detours:
            print(f"    poke 0x{_p.addr:08x}: {_m.key} bridged -- another module stands "
                  f"in for it")
            continue
        _got = bytes(img[_p.addr - BASE:_p.addr - BASE + len(_p.expect)])
        if _got != _p.expect:
            sys.exit(f"{_m.key} poke {_p.note} at 0x{_p.addr:08x} finds {_got.hex()}, "
                     f"not {_p.expect.hex()}; refusing")
        img[_p.addr - BASE:_p.addr - BASE + len(_p.write)] = _p.write
        print(f"    poke 0x{_p.addr:08x}: {_p.expect.hex()} -> {_p.write.hex()}  {_p.note}")
    return _cave_top, _ovf_top


def _label_formatters(img, wr32, _cave_top, _dram_clones, _exports, _ldram, _lplan, _ovf_top, _psyms, _reserve, _sym,
                      cave_end, cave_limit, clone_addr):
    """The words a labelled select prints in place of its number."""
    # ---- the mode selects print their WORDS ------------------------------
    # Every stepped select drew as a bare number -- a MODE select as `1 2 3`
    # where the manifest has said FOLD RING BOTH all along -- because
    # Param.labels was authored, schema-checked against count, and then never
    # read. This is the pass that makes it load-bearing.
    #
    # Only the "A" array (P+0x0ca) moves. B stays 0x40047254, the CHORUS.TAPS
    # tick widget the clone loop already chose: the ticks are the right
    # picture for an enumerated control, and B=0 would drop back to a plain
    # dial. So this replaces WHAT IS PRINTED, not how it is drawn.
    #
    # The bytes come from tools/build/label_fmt.py rather than a pinned CavePatch:
    # twelve caves whose contents vary with the labels cannot be hand-pinned,
    # and emit() is re-derived through m68k-elf-as whenever one is on PATH.
    _lbl_top = max(_cave_top, cave_end)
    _lbl = []
    _rt = (pathlib.Path("out/platform/runtime/runtime.bin").read_bytes()
           if _ldram else b"")
    for name, _i, _p, _ren, _desc in _lplan:
        if _ren and isinstance(_desc, str):
            _dsym, _, _doff = _desc.partition("+")
            if _dsym not in _exports:
                sys.exit(f"{name}: no linked unit exports {_dsym} for its MODE renames")
            # A DRAM clone's CLONE_<key> in _exports is its staging address,
            # repointed only at the end; the runtime's formatter was linked
            # against the clone's final address, which is in _psyms.
            _dv = (_psyms[_dsym] if _dram_clones and _dsym == _clone_sym(name)
                   else _exports[_dsym])
            print(f"  {name} MODE renames -> {_desc} 0x{_dv + int(_doff or '0', 0):08x}")
            _desc = _dv + int(_doff or "0", 0)
        if _ren:
            _bytes = mode_names.emit(_p.labels, _desc, _ren)
            mode_names.verify(_p.labels, _desc, _ren)
        else:
            _bytes = label_fmt.emit(_p.labels)
            label_fmt.verify(_p.labels)
        _ovf = False
        if (name, _i) in _ldram:
            # A DRAM unit: the bytes the link made must be emit()'s.
            _at = _sym[_ldram[(name, _i)]][_ldram[(name, _i)]]
            _o = _at - _reserve[0]
            if _rt[_o:_o + len(_bytes)] != _bytes:
                sys.exit(f"{name} slot {_i}: the linked label formatter at 0x{_at:08x} "
                         f"differs from label_fmt/mode_names.emit -- refusing")
        else:
            # Past the clone window? Into the second zero run, above the
            # caves pinned there. Either region is checked free; a formatter
            # is position independent (pc-relative tables, absolute OS
            # targets), so it neither knows nor cares which run it is in.
            _at = _lbl_top
            _ovf = _lbl_top + len(_bytes) > cave_limit
            if _ovf:
                _at = _ovf_top
                if _at + len(_bytes) > OVERFLOW_RUN_END:
                    sys.exit(f"label formatters do not fit: {name} slot {_i} "
                             f"needs {len(_bytes)} B; the clone window ends at "
                             f"0x{cave_limit:08x} and the overflow run at "
                             f"0x{OVERFLOW_RUN_END:08x} (next free "
                             f"0x{_at:08x})")
            if any(img[_at - BASE:_at - BASE + len(_bytes)]):
                sys.exit(f"label cave at 0x{_at:08x} is not free")
            img[_at - BASE:_at - BASE + len(_bytes)] = _bytes
        wr32(clone_addr[name] + 0x0ca + _i * 4, _at)
        _lbl.append((name, _i, _p.name.decode("latin1"), _at,
                     len(_bytes), _p.labels, bool(_ren)))
        if (name, _i) in _ldram:
            pass
        elif _ovf:
            _ovf_top = (_at + len(_bytes) + 3) & ~3
        else:
            _lbl_top += len(_bytes)
    for _n, _i, _nm, _a, _sz, _labels, _rn in _lbl:
        print(f"  {_n:13s} slot {_i:<2} {_nm:<5} prints "
              f"{'|'.join(_labels)}  ({_sz} B at 0x{_a:08x})"
              + (" + RENAMES its neighbours per mode" if _rn else ""))
    if _ldram:
        print(f"  {len(_ldram)} label formatters in the DRAM runtime, each == its emit()")
    elif _lbl:
        print(f"  {len(_lbl)} label formatters, "
              f"0x{max(_cave_top, cave_end):08x}..0x{_lbl_top:08x} "
              f"({_lbl_top - max(_cave_top, cave_end)} B)"
              + (f"; {sum(1 for x in _lbl if x[3] >= OVERFLOW_RUN and x[3] < OVERFLOW_RUN_END)} "
                 f"overflowed into 0x{OVERFLOW_RUN:08x}.. (next free 0x{_ovf_top:08x})"
                  if _ovf_top > OVERFLOW_RUN else ""))
    return _lbl, _lbl_top, _ovf_top


def _wide_dials(img, _lbl, _lbl_top, _link, _ovf_top, cave_limit):
    """One shared dial for the labelled selects with more than five values."""
    # A labelled select wider than CHORUS.TAPS' five-position widget falls
    # back to the plain dial, whose raw 0..127 indexing otherwise uses only
    # part of the arc. Install ONE schema-driven hook for every such slot in
    # the remix. The generated table keys on formatter addresses, so another
    # module opts in with Formatter.WIDE_STEPPED rather than claiming this
    # shared stock detour or coupling itself to an existing module.
    _wide = []
    for _n, _i, _nm, _a, _sz, _labels, _rn in _lbl:
        _p = _MODS[_n].params[_i]
        if _i in _MODS[_n].wide_stepped_slots:
            _wide.append((_a, _p.count - 1, _n, _i, _nm))
    if _wide:
        _owners = [(m.key, d.symbol) for m in _SEL for d in m.detours
                   if d.site == wide_dial.SITE]
        if _owners:
            sys.exit(f"wide stepped formatter needs shared dial site "
                     f"0x{wide_dial.SITE:08x}, already claimed by {_owners}")
        _src = pathlib.Path("out/generated/wide_dial.s")
        _src.parent.mkdir(parents=True, exist_ok=True)
        _src.write_text(wide_dial.source([(a, maximum) for a, maximum, *_ in _wide]))
        _at = (_lbl_top + 3) & ~3
        _wb, _wsyms, _ = _link(_src, _at, "5475", "out/linked/wide_dial")
        _in = _at + len(_wb) <= cave_limit
        if not _in:
            _at = (_ovf_top + 3) & ~3
            _wb, _wsyms, _ = _link(_src, _at, "5475", "out/linked/wide_dial")
        if _at + len(_wb) > (cave_limit if _in else OVERFLOW_RUN_END):
            sys.exit(f"wide dial hook ({len(_wb)} B) does not fit")
        if any(img[_at - BASE:_at - BASE + len(_wb)]):
            sys.exit(f"wide dial hook at 0x{_at:08x} is not free")
        _got = bytes(img[wide_dial.SITE - BASE:
                         wide_dial.SITE - BASE + len(wide_dial.STOCK)])
        if _got != wide_dial.STOCK:
            sys.exit(f"wide dial site 0x{wide_dial.SITE:08x} is not stock "
                     f"({_got.hex()})")
        img[_at - BASE:_at - BASE + len(_wb)] = _wb
        img[wide_dial.SITE - BASE:wide_dial.SITE - BASE + 6] = \
            b"\x4e\xf9" + _wsyms["wide_dial_hook"].to_bytes(4, "big")
        if _in:
            _lbl_top = _at + len(_wb)
        else:
            _ovf_top = (_at + len(_wb) + 3) & ~3
        print(f"  shared wide dial: {len(_wb)} B at 0x{_at:08x}, "
              + ", ".join(f"{n} p{i} {nm}" for _, _, n, i, nm in _wide))
    return _lbl_top, _ovf_top


def _reserve_hook_stubs(_loader_check, loader_next, window_records):
    """The resident stubs of the demand modules reached by hooks, reserved from `loader_next` on."""
    # ---- HOOKED DEMAND MODULES (docs/contributing/DEMAND_LOADER.md) --------------------------------------
    # A Remix.window_demand module reached by DspHooks, not by an id (SIDECHAIN_COMPRESSOR): its hooks
    # run whether or not its code is loaded, so each jsr goes to a resident stub, reserved here and
    # assembled once the body's and any bridged hook's addresses are known (_hook_stub_words). The stub
    # tests the module's BOUND word (x:$33da3 + 8 k) and enters the body when it is loaded; otherwise
    # it replays the displaced instruction and returns. At a site a bridge overrides
    # (schema.DspOverride) it calls the body when loaded and then jumps to the overridden hook's entry,
    # which replays the instruction itself. A stub serves every payload whose site holds the same stock
    # words, except a bridged one, whose chain target is that payload's.
    DSP_OVR = {}                # (payload, site) -> the module key whose hook a bridge stands in for
    for _k in REMIX.modules:
        for _o in getattr(remix_modules()[_k], "dsp_overrides", ()):
            for _t in ("A", "B"):
                if _o.site_on(_t) is not None:
                    DSP_OVR[(_t, _o.site_on(_t))] = _o.module
    hook_stub_at = {}           # (module key, hook label, payload) -> the stub's P address
    hook_stub_plan = []         # (record key, P address, words, module key, hook, payloads, bridged)
    hook_bodies = {}            # (module key, hook label) -> the body's P address (one copy, both payloads)
    hook_chain = {}             # (payload, site) -> the overridden hook's entry, the bridge's jump target
    STUB_WORDS, BRIDGE_WORDS = 9, 10
    for _k in DEMAND:
        _m = remix_modules()[_k]
        if not _m.dsp.hooks:
            continue
        if HOMES.get(_k):
            sys.exit(f"{_k}: a hooked demand module has one home (its stubs jump to fixed addresses); "
                     f"Remix.window_homes names others")
        for _h in _m.dsp.hooks:
            _tags = [t for t in ("A", "B") if _h.on(t) and t in _m.dsp.payloads]
            _groups = {}
            for _t in _tags:
                _br = (_t, _h.site_on(_t)) in DSP_OVR
                # A bridge to a module with ONE window copy (no "KEY:B" entry, e.g. KEYBUS) jumps to the
                # same entry from both payloads, so one stub serves both; one with a copy per payload
                # (LOAD METER, LOAD METER:B) gets a stub per payload.
                _ovr = DSP_OVR.get((_t, _h.site_on(_t)))
                _one = _br and _ovr in WINDOW_KEYS and f"{_ovr}:B" not in WINDOW
                # ... unless its hook at this site names a different entry on each payload (LOAD
                # METER's per-core entries): then each payload's stub jumps to its own entry
                _oe = _br and next((_oh.label for _oh in _MODS[_ovr].dsp.hooks
                                    if _oh.on(_t) and _oh.site_on(_t) == _h.site_on(_t)), None)
                _groups.setdefault(("bridge", (_ovr, _oe) if _one else _t) if _br
                                   else ("plain", tuple(_h.stock_on(_t))), []).append(_t)
            for (_kind, _), _ts in _groups.items():
                _n = BRIDGE_WORDS if _kind == "bridge" else STUB_WORDS
                _rk = f"hook stub {_k} {_h.label} {''.join(_ts)}"
                _loader_check(_rk, loader_next, _n)
                window_records[_rk] = (loader_next, [0] * _n)
                hook_stub_plan.append((_rk, loader_next, _n, _k, _h, tuple(_ts), _kind == "bridge"))
                for _t in _ts:
                    hook_stub_at[(_k, _h.label, _t)] = loader_next
                print(f"  hook stub     P:0x{loader_next:05x}..0x{loader_next + _n:05x} ({_n} words)  {_k} {_h.label}, "
                      f"payload {'/'.join(_ts)}{', bridging ' + DSP_OVR[(_ts[0], _h.site_on(_ts[0]))] if _kind == 'bridge' else ''}")
                loader_next += _n
    return DSP_OVR, hook_bodies, hook_chain, hook_stub_at, hook_stub_plan


def _move_clones(img, _virt, _appends, _dram, _dram_clones, _early, _fixed, _img_len, _pdefs, _pgsyms, _platform_at,
                 _psyms, _punits, _regions, _relink, _reserve, _sel, _stage_base, _tail, _unit_defs):
    """The descriptor clones, from staging into the DRAM runtime. Returns the runtime's patch."""
    # The descriptor clones into the DRAM runtime: every pass has written
    # them at staging; each staging pointer in the image (the id tables, the
    # chooser lists, any cave that named CLONE_*) and inside the clones
    # becomes the clone's address in the runtime, which is linked again with
    # the clone bytes in place of its zeros.
    _rt_patch = {}
    if _dram_clones:
        _lo = _stage_base
        _hi = _stage_base + CLONE_STRIDE * len(CLONED_ORDER)
        _dmap = [_psyms[_clone_sym(n)] for n in CLONED_ORDER]

        def _to_dram(v):
            _ci, _co = divmod(v - _lo, CLONE_STRIDE)
            return _dmap[_ci] + _co

        def _repoint(buf, start, stop):
            _hits = []
            for _o in range(start, stop - 3, 2):
                _v = int.from_bytes(buf[_o:_o + 4], "big")
                if _lo <= _v < _hi:
                    if (_v - _lo) % CLONE_STRIDE >= DESC_LEN:
                        sys.exit(f"0x{_o + BASE:08x} points into the gap between two "
                                 f"staged clones (0x{_v:08x})")
                    buf[_o:_o + 4] = _to_dram(_v).to_bytes(4, "big")
                    _hits.append(_v)
            return _hits

        for _ci, _n in enumerate(CLONED_ORDER):
            _cb = bytearray(img[_lo + _ci * CLONE_STRIDE - BASE:
                                _lo + _ci * CLONE_STRIDE - BASE + DESC_LEN])
            _repoint(_cb, 0, len(_cb))
            _rt_patch[_dmap[_ci]] = bytes(_cb)
        del img[_img_len:]
        # the scan skips the DSP payloads (payload A's start to the stock image's end): their 3-byte
        # words can spell a staged address (P:0x1140 then 0x00 reads 0x401100xx)
        _dsp_lo, _dsp_hi = 0x400e2324 - BASE, _img_len
        _refs = _repoint(img, 0, _dsp_lo) + _repoint(img, _dsp_hi, len(img))
        if _virt is not None:
            # a 64-id build keeps FX2_IDS in the virtual window until idspace.convert runs
            _refs += _repoint(_virt, idspace.V_FX2_IDS - idspace.VIRT, idspace.V_FX2_IDS - idspace.VIRT + 4 * 64)
        print("\n=== ColdFire: the descriptor clones in the DRAM runtime ===")
        for _ci, _n in enumerate(CLONED_ORDER):
            _nref = sum(1 for _v in _refs if (_v - _lo) // CLONE_STRIDE == _ci)
            if not _nref:
                sys.exit(f"{_n}: no reference to its clone was repointed")
            print(f"  {_n:14s} P=0x{_dmap[_ci]:08x}  {_nref} reference(s) repointed")
        _pappend, _psyms2, _pgsyms2, _punits2, _ploader2, _boot, _pnames = _relink(
            [(_m.key, _u) for _m, _u in _dram], [], pathlib.Path("out/platform"),
            reserve=_reserve, defsyms=_pdefs, unit_defs=_unit_defs,
            includes={_u.label: _u.include(_sel, REMIX) for _m, _u in _dram + _early if _u.include is not None},
            regions=_regions, patch=_rt_patch, early=[_u for _m, _u in _early], fixed=_fixed,
            **({"preboot_slots": 1} if (_tail or WINDOW) else {}))
        if (_psyms2, _pgsyms2, _punits2) != (_psyms, _pgsyms, _punits):
            # the loader is not compared: its tail (_end & co) moves with
            # the packed payload the patch changes, by design
            sys.exit("descriptor clones: the platform runtime linked differently the second time")
        _appends[_platform_at] = (
            "octabam loader + payloads (" + ", ".join(_pnames) + ")", _pappend)
        _raw = pathlib.Path("out/platform/runtime.raw").read_bytes()
        _held = [_o for _o in range(0, len(_raw) - 3, 2)
                 if _lo <= int.from_bytes(_raw[_o:_o + 4], "big") < _hi]
        _rbase = json.loads(pathlib.Path("out/platform", platform_build.LAYOUT).read_text())["base"]
        # A stale staging pointer comes from the link (a CLONE_* staging
        # export) and moves with the staging range; a coincidence is the
        # runtime's own bytes spelling the range (OCTA303's o3_over:
        # o3_names's low half 0x4011 then .short 0x05f read 0x4011005f
        # against staging 0x40110000; BLACKPYRAMIDS_303's packed tanh table
        # spells three ranges in a row) and does not. So on a hit the build
        # runs once more with staging elsewhere and compares the two
        # runtimes: a word whose bytes are the same in both did not move, and
        # is the runtime's own. The image does not depend on where staging
        # was (it is cut off before the write).
        _prev = os.environ.get("OCTABAM_STAGE_PREV")
        if _held and _prev:
            _ppath, _plo, _prbase = _prev.split(",")
            _old = pathlib.Path(_ppath).read_bytes()
            pathlib.Path(_ppath).unlink()
            if len(_old) != len(_raw) or int(_prbase, 16) != _rbase or int(_plo, 16) == _lo:
                sys.exit("descriptor clones: the run with staging moved linked the runtime "
                         "differently, so a staging word cannot be told from a coincidence")
            _same = [_o for _o in _held if _old[_o:_o + 4] == _raw[_o:_o + 4]]
            if _same:
                print(f"\nSTAGING: {len(_same)} runtime word(s) in the staging range "
                      f"0x{_lo:08x}..0x{_hi:08x} are the same with staging at "
                      f"0x{int(_plo, 16):08x}: the runtime's own bytes, kept")
            _held = [_o for _o in _held if _o not in _same]
        if _held:
            if not _prev:
                _keep = pathlib.Path("out/platform/runtime.raw.staged")
                _keep.write_bytes(_raw)
                print(f"\nSTAGING: {len(_held)} runtime word(s) in the staging range "
                      f"0x{_lo:08x}..0x{_hi:08x}: building again with staging moved, "
                      f"to tell a stale pointer from a coincidence", flush=True)
                _shift = int(os.environ.get("OCTABAM_STAGE_SHIFT", "0"))
                os.execve(sys.executable, [sys.executable] + sys.argv,
                          {**os.environ, "OCTABAM_STAGE_SHIFT": str(_shift + 1),
                           "OCTABAM_STAGE_PREV": f"{_keep},{_lo:x},{_rbase:x}"})
            # name each word: its runtime address and the symbol at or below it
            _by = sorted((_v, _n) for _n, _v in _psyms2.items() if _rbase <= _v < _rbase + len(_raw))
            for _o in _held[:8]:
                _a = _rbase + _o
                _sym = max(((_v, _n) for _v, _n in _by if _v <= _a), default=(_rbase, "?"))
                print(f"  0x{_a:08x} ({_sym[1]}+0x{_a - _sym[0]:x}): "
                      f"0x{int.from_bytes(_raw[_o:_o + 4], 'big'):08x}, staging is "
                      f"0x{_lo:08x}..0x{_hi:08x}")
            sys.exit(f"descriptor clones: the DRAM runtime still holds a staging address "
                     f"({len(_held)} word(s), above)")
    return _rt_patch


def _write_window_records(demand_homes, demand_syms, guard_records, hook_bodies, hook_chain, hook_stub_plan,
                          window_records):
    """The hook stubs' code, then the shared window's records, checked and written to out/dsp."""
    # The window's records are not in the OS image's payload: tools/build/dsp_modmap.py's memory
    # dumps (every gate that runs an effect in dsp_host) read them from here and append them.
    # Remix.window_demand records are loaded at run time by the ColdFire, not uploaded at boot.
    def _displaced_text(words):
        """The stock instruction(s) in two words, as source text: disassembled, then checked by the stub's
        own assembly (the stub refuses unless they reassemble to the same words)."""
        import tempfile
        with tempfile.TemporaryDirectory() as _td:
            _f = pathlib.Path(_td) / "d.txt"
            _f.write_text(" ".join(f"{w:06x}" for w in words))
            _out = subprocess.run([str(DISASM), "-in", str(_f), "-pc", "0"], capture_output=True, text=True).stdout
        _lines = [re.sub(r"\s+", " ", l.split(":", 1)[1].split(";", 1)[0]).strip()
                  for l in _out.splitlines() if re.match(r"^[0-9a-f]{6}: ", l)]
        if not _lines or any(_l.startswith(("dc", "nop")) for _l in _lines):
            sys.exit(f"hook stub: the displaced words {words[0]:06x} {words[1]:06x} do not disassemble to instructions")
        return "".join(f"        {_l}\n" for _l in _lines)

    def _hook_stub_words(at, key, hook, tags, bridged):
        """One hooked demand module's stub for `hook`, at `at`, serving `tags`. dsp_asm writes a long
        branch's operand as the displacement itself (AGENTS.md, the brclr trap), so each one is spelled
        as target - the branch's own address."""
        bound = DL_ENTRY + DL_STRIDE * DEMAND[key]
        body = hook_bodies[(key, hook.label)]
        head = (f"zqhs:\n        move    x:>${bound:x},a\n        cmp     #>${DL_BOUND:x},a\n")
        if bridged:
            t = tags[0]
            chain = hook_chain.get((t, hook.site_on(t)))
            if any(hook_chain.get((_u, hook.site_on(_u))) != chain for _u in tags):
                sys.exit(f"hook stub {key} {hook.label}: one stub serves payloads {'/'.join(tags)}, but the "
                         f"bridged hook's entries differ between them")
            if chain is None:
                sys.exit(f"hook stub {key} {hook.label}: the bridged hook at P:0x{hook.site_on(t):05x} on payload "
                         f"{t} was not placed in the window, so the stub has no entry to jump to")
            src = head + (f"        bne     >$4\n"
                          f"        bsr     >${(body - (at + 6)) & 0xFFFFFF:x}\n"
                          f"        bra     >${(chain - (at + 8)) & 0xFFFFFF:x}\n")
        else:
            stock = tuple(hook.stock_on(tags[0]))
            src = head + f"        beq     >${(body - (at + 4)) & 0xFFFFFF:x}\n" + _displaced_text(stock) + "        rts\n"
        words, _ = assemble_syms(src, at, label=f"hook stub {key} {hook.label}")
        if not bridged and tuple(words[6:8]) != stock:
            sys.exit(f"hook stub {key} {hook.label}: the replayed instruction assembled to "
                     f"{words[6]:06x} {words[7]:06x}, not the stock {stock[0]:06x} {stock[1]:06x}")
        return list(words)

    for _rk, _at, _n, _k, _h, _ts, _br in hook_stub_plan:
        _w = _hook_stub_words(_at, _k, _h, _ts, _br)
        if len(_w) != _n:
            sys.exit(f"{_rk}: assembled {len(_w)} words, {_n} reserved")
        window_records[_rk] = (_at, _w)
    demand_records = {k: window_records.pop(k) for k in list(window_records) if k in DEMAND}
    _df = pathlib.Path("out/dsp/demand_records.json")
    if demand_records:
        _df.parent.mkdir(parents=True, exist_ok=True)
        _df.write_text(json.dumps({k: {"addr": a, "words": list(w), "init": demand_syms[k][0],
                                       "proc": demand_syms[k][1], "id": NEW_IDS[k],
                                       "homes": [{"addr": a, "words": list(w), "init": demand_syms[k][0], "proc": demand_syms[k][1]}]
                                                + [{"addr": _ha, "words": list(demand_homes[(k, _ha)][0]),
                                                    "init": demand_homes[(k, _ha)][1][0], "proc": demand_homes[(k, _ha)][1][1]}
                                                   for _hk, _ha in REMIX.window_homes if _hk == k]}
                                   for k, (a, w) in demand_records.items()}))
    else:
        _df.unlink(missing_ok=True)
    _gf = pathlib.Path("out/dsp/guard_records.json")
    if guard_records:
        _gf.parent.mkdir(parents=True, exist_ok=True)
        _gf.write_text(json.dumps(guard_records))
    else:
        _gf.unlink(missing_ok=True)
    for _wk, (_wa, _ww) in window_records.items():
        if _wa + len(_ww) > 0x37F00:
            sys.exit(f"{_wk}: P:0x{_wa:05x}..0x{_wa + len(_ww):05x} is uploaded above 0x37f00, where payload B's boot "
                     f"zero loop clears the window after the upload (docs/contributing/TRAPS.md, trap-window-zero)")
    # A guarded stock reverb writes [base, base + extent) of its slot: base + 0x3da3 for DARK REV, from each of the four FX2 slots.
    # An uploaded record inside that range is overwritten once a reverb runs there (trap-window-zero: the two clear gaps are
    # 0x33da3..0x33fff and 0x37da3..0x37eff). 22 Nov 2026: 22 unreachable words in the guard body moved SIDECHAIN_COMPRESSOR's
    # hook stubs to 0x34000..0x34012 and the DSP did not run after the boot (2 of 2 boots on a unit).
    _gext = max((_gr["extent"] for _gr in guard_records.values()), default=0)
    if _gext:
        for _wk, (_wa, _ww) in window_records.items():
            for _slot in (0x30000, 0x34000, 0x38000, 0x3C000):
                if _wa < _slot + _gext and _wa + len(_ww) > _slot:
                    sys.exit(f"{_wk}: P:0x{_wa:05x}..0x{_wa + len(_ww) - 1:05x} is inside the slot at 0x{_slot:05x}, which a stock reverb "
                             f"writes up to 0x{_slot + _gext - 1:05x}; resident window code goes in 0x33da3..0x33fff or "
                             f"0x37da3..0x37eff (docs/contributing/TRAPS.md, trap-window-zero)")
    _wf = pathlib.Path("out/dsp/window_records.json")
    if window_records:
        _wf.parent.mkdir(parents=True, exist_ok=True)
        _wf.write_text(json.dumps({k: [a, list(w)] for k, (a, w) in window_records.items()}))
    else:
        _wf.unlink(missing_ok=True)


def _preboot_payloads(img, _srcm, tail_records, window_records):
    """The DSP payloads that boot from DRAM: the tail's copy or a source machine's uploads."""
    _pres, _pwho = [], None
    if tail_records or window_records:
        # THE TAIL's upload (schema.DspSection.tail): a copy of the payload
        # with one more P record before its terminator, shipped as a
        # PRE-BOOT payload of octabam's loader into its DRAM region
        # (TAIL_REGION, unpacked in the first half, packed in the second),
        # and the DSP boot's upload pointer poked at it -- ANALOG BD's route
        # (tools/build/ab_image.py), with the payload's own records.
        # Stock bytes do not move and payload B does not move.
        import ab_records
        from remix import pack
        _lay = json.loads(pathlib.Path("out/platform", platform_build.LAYOUT).read_text())
        _ptr = {"A": 0x40001E8E, "B": ab_records.B_POINTER}
        print(f"\n=== DSP tail: a load record above the payload's code ===")
        _tpokes = []
        for _tag, _va, _ln in PAYLOADS:
            if _tag not in tail_records and not (window_records and _tag == "A"):
                continue
            if (_va, _ln) != {"A": ab_records.PAYLOAD_A, "B": ab_records.PAYLOAD_B}[_tag]:
                sys.exit(f"payload {_tag} at 0x{_va:08x}+{_ln} is not where ab_records "
                         f"has it; the upload pointer's stock value would not match")
            _xr = [tuple(tail_records[_tag])] if _tag in tail_records else []
            if _tag == "A":
                _xr += [tuple(_v) for _v in window_records.values()]
            _recs, _term = ab_records.records(img, _va, _ln)
            _p0 = _va - BASE
            _raw = bytes(img[_p0:_term]) + \
                b"".join(ab_records.ot_record(0, _s, _w) for _s, _w in _xr) + \
                bytes(img[_term:_p0 + _ln])
            _packed = pack.PACKED_MAGIC + len(_raw).to_bytes(4, "big") + \
                pack.pack(_raw, platform_build.MAX_CANDIDATES)
            _blob = platform_build.SIGNATURE + _packed
            _reg = TAIL_REGION % _tag
            _ra, _rn = _lay["regions"][_reg]
            _half = _rn // 2
            if len(_raw) > _half or len(_blob) > _half:
                sys.exit(f"payload {_tag}'s tail upload ({len(_raw):,} B, packed "
                         f"{len(_blob):,}) outgrows its region's halves ({_half:,} B)")
            _pres.append(dict(name=f"dsp tail payload {_tag}", blob=_blob,
                              stage=_ra + _half + ab_records.UNCACHED, dst=_ra + ab_records.UNCACHED,
                              rawlen=len(_raw), rhash=platform_build.roll(_raw),
                              region=_reg))
            _tpokes.append((_ptr[_tag], _va.to_bytes(4, "big"),
                            (_ra + ab_records.UNCACHED).to_bytes(4, "big"),
                            f"DSP boot: payload {_tag}'s upload reads the tail copy"))
            if len(_xr) == 1 and _tag in tail_records:
                # ⚠️ WORDING FROZEN: the build report is API (refhash hashes it verbatim)
                _start, _words = _xr[0]
                print(f"  payload {_tag}: P:0x{_start:05x}..0x{_start + len(_words) - 1:05x} "
                      f"({len(_words)} words) as a record of its own; upload {len(_raw):,} B, "
                      f"packed {len(_blob):,}, into {_reg} 0x{_ra:08x} ({_rn:,} B)")
            else:
                for _s, _w in _xr:
                    print(f"  payload {_tag}: P:0x{_s:05x}..0x{_s + len(_w) - 1:05x} "
                          f"({len(_w)} words) as a record of its own")
                print(f"  payload {_tag}: upload {len(_raw):,} B, packed {len(_blob):,}, "
                      f"into {_reg} 0x{_ra:08x} ({_rn:,} B)")
        for _aa, _aexp, _aw, _anote in _tpokes:
            _got = bytes(img[_aa - BASE:_aa - BASE + len(_aexp)])
            if _got != _aexp:
                sys.exit(f"DSP tail: 0x{_aa:08x} holds {_got.hex()}, not stock {_aexp.hex()}")
            img[_aa - BASE:_aa - BASE + len(_aw)] = _aw
            print(f"    poke 0x{_aa:08x}: {_aexp.hex()} -> {_aw.hex()}  {_anote}")
        _pwho = "DSP tail"
    if _srcm:
        import importlib.util
        _sm = _srcm[0]
        if "SPRING REV" in REMIX.modules or "MACHINEDRUM" in REMIX.modules:
            sys.exit(f"{_sm.key} owns SPRING REV's code and both DSP uploads; "
                     "remove SPRING REV / MACHINEDRUM from this remix")
        # Private X and source-stage placement are qualified with stock FX.
        if any(_m.dsp is not None for _m in remix_modules().values()
               if _m.key in REMIX.modules):
            sys.exit(f"{_sm.key}'s DSP source currently composes with stock effects only")
        _spec = importlib.util.spec_from_file_location(
            f"dsp_source_{_sm.name.replace('-', '_')}", pathlib.Path(_sm.dsp_source))
        _integ = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_integ)
        _pres, _apokes, _alog = _integ.integrate(img, IMG.read_bytes())
        _pwho = _sm.key
        print(f"\n=== {_sm.key}: DSP source machine, both payloads ===")
        for _l in _alog:
            print(_l)
        for _aa, _aexp, _aw, _anote in _apokes:
            _got = bytes(img[_aa - BASE:_aa - BASE + len(_aexp)])
            if _got != _aexp:
                sys.exit(f"{_sm.key}: 0x{_aa:08x} holds {_got.hex()}, not stock {_aexp.hex()}")
            img[_aa - BASE:_aa - BASE + len(_aw)] = _aw
            print(f"    poke 0x{_aa:08x}: {_aexp.hex()} -> {_aw.hex()}  {_anote}")
    return _pres, _pwho


def main():
    _lock = _tree_lock()  # noqa: F841 (held for the process's life)
    _p = os.environ.get("DELAYPROBE", "")
    probe = {"1": "silence", "silence": "silence", "send": "send",
             "stock": "stock"}.get(_p)
    if _p and not probe:
        sys.exit("DELAYPROBE must be 'stock', 'silence' or 'send'")
    delayprobe = probe is not None
    if delayprobe:
        # Make it unmistakable ON THE UNIT which firmware is running. Three
        # debugging rounds were lost to exactly this ambiguity, and a probe
        # build that reads "BusVerb22" like the product build is that hazard
        # in its worst form -- this one deliberately silences a stock effect.
        FULLNAME["REVERB SERVER"] = (b"BusVerb" + BUILD_TAG +
                                     {"silence": b"P", "send": b"S",
                                      "stock": b"C"}[probe])
    if not DIS.exists():
        sys.exit(f"missing {DIS} -- run 'make setup'")
    # Resource collisions between the selected modules, BEFORE a byte is
    # written. Silent when clean: the build report is parsed by other tools,
    # so a check that passes says nothing.
    _clashes = ledger.check([remix_modules()[k] for k in REMIX.modules])
    if _clashes:
        sys.exit("remix %r has colliding modules:\n  %s"
                 % (REMIX.name, "\n  ".join(_clashes)))
    img = bytearray(IMG.read_bytes())
    # Kept bytes (schema.Keep) must hold stock before anything is written ...
    _kept = keep_mod.violations(img, BASE, [remix_modules()[k] for k in REMIX.modules])
    if _kept:
        sys.exit("not 1.40C where a module keeps stock bytes:\n  " + "\n  ".join(_kept))

    _virt = idspace.new_virt(img) if ID_SPACE == 64 else None

    def rd32(a):
        if _virt is not None and a >= idspace.VIRT:
            return int.from_bytes(_virt[a - idspace.VIRT:a - idspace.VIRT + 4], "big")
        return int.from_bytes(img[a - BASE:a - BASE + 4], "big")

    def wr32(a, v):
        if _virt is not None and a >= idspace.VIRT:
            _virt[a - idspace.VIRT:a - idspace.VIRT + 4] = v.to_bytes(4, "big")
            return
        img[a - BASE:a - BASE + 4] = v.to_bytes(4, "big")

    def rdw_p(a):
        if _virt is not None and a >= idspace.VIRT:
            i = a - idspace.VIRT
            return _virt[i] | _virt[i + 1] << 8 | _virt[i + 2] << 16
        i = a - BASE
        return img[i] | img[i + 1] << 8 | img[i + 2] << 16

    def wrw_p(a, v):
        if _virt is not None and a >= idspace.VIRT:
            i = a - idspace.VIRT
            _virt[i], _virt[i + 1], _virt[i + 2] = v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff
            return
        i = a - BASE
        img[i], img[i + 1], img[i + 2] = v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff

    # ==== 1. ColdFire menu tables (task 11) =================================
    if TEMPO_CAVE_MODE == "REPLAY":
        FULLNAME["DELAY SERVER"] = b"BusDlyRPL" + BUILD_TAG
    elif TEMPO_CAVE_MODE == "OFF":
        FULLNAME["DELAY SERVER"] = b"BusDlyNOC" + BUILD_TAG
    # ---- the descriptor clones: ROM, or DRAM in a remix with DRAM units --
    # With a DRAM runtime the clones are built at a STAGING address past the
    # image (every pass below writes them there), linked into the runtime as
    # CLONE_<key> (a generated unit, 1e), filled from the staging bytes and
    # every reference repointed before the image is written (8 Oct 2026;
    # the clone window until then). The staging range is one no word of the
    # stock image holds, so the repoint scan finds only what this build wrote.
    _dram_clones = bool(CLONED_ORDER) and any(
        _u.dram for _k in REMIX.modules for _u in getattr(remix_modules()[_k], "linked", ()))
    _img_len = len(img)
    _stage_base = None
    if _dram_clones:
        _span = CLONE_STRIDE * len(CLONED_ORDER)
        _stage_base = (BASE + _img_len + 0xffff) & ~0xffff
        # a run of this build that found a staging-range word in the linked
        # runtime asks for staging this many 64 KiB steps higher (the check
        # after the clones' repoint, below); 0 for every build that passes
        _stage_base += 0x10000 * int(os.environ.get("OCTABAM_STAGE_SHIFT", "0"))
        # the earlier run's staging (OCTABAM_STAGE_PREV, set by that check): this
        # run's range must not overlap it, or nothing in the runtime could move
        _prev_lo = (int(os.environ["OCTABAM_STAGE_PREV"].split(",")[1], 16)
                    if os.environ.get("OCTABAM_STAGE_PREV") else None)
        _pristine = IMG.read_bytes()
        while (any(_stage_base <= int.from_bytes(_pristine[o:o + 4], "big") < _stage_base + _span
                   for o in range(0, len(_pristine) - 3, 2))
               or (_prev_lo is not None and _prev_lo < _stage_base + _span
                   and _stage_base < _prev_lo + _span)):
            _stage_base += 0x10000
        img.extend(bytes(_stage_base + _span - BASE - len(img)))
    cave_end = CLONE_BASE if _dram_clones else CLONE_BASE + CLONE_STRIDE * len(CLONED_ORDER)
    if any(img[NEW_LIST - BASE:cave_end - BASE]):
        sys.exit("menu cave not free")

    clone_addr = _clone_descriptors(img, rd32, wr32, _dram_clones, _stage_base)
    cave_limit, fb_pos, list_addr, real, rows = _fx2_chooser(img, rd32, wr32, cave_end, clone_addr, delayprobe)
    # ==== 1b. ColdFire caves, from whichever modules carry them =============
    # A cave is how a module changes the firmware's BEHAVIOUR rather than
    # adding an effect: assert the hook site still holds the stock bytes,
    # plant a jsr to the cave, and let the cave replay what it displaced
    # before doing its own work. The addresses, the pinned machine code, the
    # .s sources and the reasoning all live in the owning module's manifest.
    # This is only the installer, and it is generic: a module contributing
    # caves needs no change here.
    #
    # No cave is installed if the remix carries no module that has any.
    # TEMPO SYNC's CAVE setting chooses its own (its manifest's variant).
    import shutil
    _sym = {}                       # cave/unit label -> {symbol: address}
    _wrapping = []                  # (module, unit, FormatterReg, address): wrapping formatters, written after 1c
    _exports = {}                   # GLOBAL symbols of every unit linked so
                                    # far -> the --defsym set later units
                                    # resolve their cross-unit references from
    # Every clone's descriptor address, for a cave that writes into its own
    # module's descriptor (Character's ret_fmt.s did, 20 Sep 2026; no user now).
    _exports.update({"CLONE_" + re.sub(r"\W", "_", _k): _a for _k, _a in clone_addr.items()})

    def _link(src, at, cpu, work, sections=(), defsyms=(), incdir=None, asdefs=()):
        """Assemble `src` and link it at `at`; return (bytes, symbols,
        globals). `sections` = objcopy -j selection (empty = every alloc
        section). `defsyms` = (name, value) pairs for symbols defined by
        units already placed. `incdir` = an `.include` search directory
        (a per-remix generated include, schema.Linked.include). `asdefs`
        = the source's own declared defsyms, resolved: given to the
        assembler too (`.ifdef` sees them), and refused if the source
        defines one itself."""
        work = pathlib.Path(work)
        work.mkdir(parents=True, exist_ok=True)
        o, e, b = work / "u.o", work / "u.elf", work / "u.bin"
        _ld = ["m68k-elf-ld", f"-Ttext=0x{at:x}"] + \
              [f"--defsym={n}=0x{v:x}" for n, v in defsyms] + ["-o", e, o]
        _oc = ["m68k-elf-objcopy", "-O", "binary"] + \
              [x for s in sections for x in ("-j", s)] + [e, b]
        _as = ["m68k-elf-as", f"-mcpu={cpu}"] + (["-I", incdir] if incdir else []) + \
              platform_build.as_defsyms(asdefs) + ["-o", o, src]
        for _args in (_as, _ld, _oc):
            _r = subprocess.run([str(a) for a in _args], capture_output=True, text=True)
            if _r.returncode:
                sys.exit(f"{src}: {_args[0]} failed\n{_r.stderr[-2000:]}")
            if _args is _as and asdefs:
                _own = platform_build.redefined(o, asdefs)
                if _own:
                    sys.exit(f"{src}: defines {', '.join(_own)}, which its defsyms also "
                             f"declare; refusing")
        _nm = subprocess.run(["m68k-elf-nm", str(e)], capture_output=True, text=True).stdout
        _rows = [f for f in (l.split() for l in _nm.splitlines()) if len(f) == 3]
        return (pathlib.Path(b).read_bytes(),
                {f[2]: int(f[0], 16) for f in _rows},
                {f[2]: int(f[0], 16) for f in _rows if f[1].isupper() and f[1] != "U"})

    _toolchain = all(shutil.which(t) for t in
                     ("m68k-elf-as", "m68k-elf-ld", "m68k-elf-objcopy", "m68k-elf-nm"))
    _caves = [c for k in REMIX.modules for c in remix_modules()[k].cf_patches]
    # A cave that exists only to draw a BLANKED module's slot (a formatter
    # registration naming a module whose page draws no knobs) is dead
    # weight: drop it before it is placed (5 Sep 2026 -- BusDelay's TIME
    # formatter, 288 B the bus screen needs on the rig).
    _caves = [c for c in _caves
              if not (c.registers_formatter is not None
                      and c.registers_formatter.module in BLANKED)]
    _plan = [(_c, _c.pinned) for _c in _caves]
    # ---- overrides (schema.Override): a bridge stands in at a shared site --
    # Collected before anything is written: which detours, symbol refs, pokes
    # and table refs to skip.
    _ovr_detours: set[tuple[int, str]] = set()          # (site, module key)
    for _k in REMIX.modules:
        for _o in getattr(remix_modules()[_k], "overrides", ()):
            if _o.module not in REMIX.modules:
                sys.exit(f"{_k} overrides {_o.module} at 0x{_o.site:08x}, which this "
                         f"remix does not carry -- nothing to bridge; drop {_k}")
            _ovr_detours.add((_o.site, _o.module))

    _cave_top = cave_end            # caves start past the descriptor clones
    _last_placed = "the descriptor clones"      # what ends at _cave_top
    _ovf_top = OVERFLOW_RUN
    # A cave pinned in the overflow run (SYNTH's page at its start) is
    # placed in plan order; what floats into the run goes above it.
    for _c, _b in _plan:
        if _c.cave_addr is not None and OVERFLOW_RUN <= _c.cave_addr < OVERFLOW_RUN_END:
            _ovf_top = max(_ovf_top, (_c.cave_addr + len(_b) + 3) & ~3)
    # Floating code starts past any bytes a module keeps stock here (DELAY
    # reads the whole run as entries 508..1023 of its table, stock.DELAY_TABLE_END;
    # issue #1007; it keeps all but SCALE QUANTIZER's pinned tail), so in a remix
    # that lists DELAY nothing floats into it.
    for _k in REMIX.modules:
        for _kp in getattr(remix_modules()[_k], "keeps", ()):
            if OVERFLOW_RUN <= _kp.addr < OVERFLOW_RUN_END:
                _ovf_top = max(_ovf_top, (_kp.addr + len(_kp.expect) + 3) & ~3)
    # ROM-placed linked units go FIRST, so a cave may name a unit's global
    # (cc-map's CC_MODEDEF*, resolved to mode-defaults' cc_fx2 / cc_fx1 when
    # the module is in the image, its stub `rts` otherwise). Floating caves
    # take the run after them. 15 Sep 2026; until then units floated after
    # the caves, which is why no cave could reach one.
    _all_units = [(remix_modules()[_k], _u) for _k in REMIX.modules
                  for _u in getattr(remix_modules()[_k], "linked", ())]
    _units = [(m, u) for m, u in _all_units if not u.dram and not u.loader]  # ROM-placed
    _dram = [(m, u) for m, u in _all_units if u.dram]           # platform runtime (1e)
    _early = [(m, u) for m, u in _all_units if u.loader]        # in the loader itself (1e)
    _resident_links = []
    for _m, _u in _units:
        for _name, _provider, _symbol in _u.runtime_refs:
            if sum(u.label == _provider for _, u in _dram) != 1:
                sys.exit(f"{_u.label}: runtime reference {_name} needs exactly one "
                         f"DRAM unit {_provider}")
    if _early and not _dram:
        sys.exit(f"{', '.join(m.key for m, _ in _early)}: a loader unit needs the platform "
                 f"(a DRAM unit in the remix); there is none")
    if _all_units and not _toolchain:
        sys.exit("linked units need m68k-elf-as/ld/objcopy/nm -- run `make setup` "
                 "(make setup-mac or make setup-linux installs it)")
    _cave_top, _last_placed, _ovf_top = _place_units(img, _cave_top, _exports, _last_placed, _link, _ovf_top,
                                                     _resident_links, _sym, _units, cave_limit)
    _cave_top, _ovf_top, _pool_caves = _place_caves(img, wr32, _cave_top, _exports, _last_placed, _link, _ovf_top,
                                                    _plan, _sym, _toolchain, cave_limit, clone_addr)
    _appends = []
    _platform_at = None

    # ==== 1d. linker-backed units (schema.Linked/Detour/TableGrow/Poke) =====
    # Placement by the BUILD: each unit is assembled and linked at the
    # address it is given here -- floating ones after whatever precedes them
    # in the clone window, exactly like a floating cave -- and everything
    # that points into it (detours, grown tables) resolves through the
    # linker's symbol table, never through an address the author wrote
    # down. A unit that declares a `reference` (address, sha256) is ALSO
    # linked at that address, in a scratch file, and compared: that is the
    # author's own build output, so a source or toolchain drift from the
    # bytes they ratified fails here even though the image carries the unit
    # elsewhere. Nothing runs for a remix without linked units.
    # ==== 1e. the platform runtime: DRAM units + other payloads, one loader ==
    # Every `dram=True` unit in the remix is linked as ONE image at the
    # base of the platform's arena reserve, packed and carried behind
    # octabam's loader, one boot detour. The loader itself is the append;
    # nothing here touches the OS zero runs.
    _ldram, _lplan = _plan_labels(_dram, _dram_clones, clone_addr)
    # ---- MEMORY: the platform's arena reserve, sized from its claims -----
    # Every `dram=True` unit is linked as ONE image at the base of the
    # platform's reserve at the bottom of the audio page arena, packed and
    # carried behind octabam's loader. The reserve holds the runtime, its
    # loader stage and its .bss, every DramRegion, and reaches past every
    # ArenaReserve (modules/memory). A sizing link at the largest reserve
    # the arena allows finds the runtime's top; platform_build.pages_needed
    # adds the regions and the fixed claims; the real link runs at that
    # size, a page more when the packed stage moved past it.
    # tools/remix/arena.py yields the writes: the base literal at its 24
    # sites and the four geometry words.
    _sel = {_k: remix_modules()[_k] for _k in REMIX.modules}
    _regions = [(_r.symbol, _r.size, _r.align) for _k in REMIX.modules
                for _r in getattr(remix_modules()[_k], "dram_regions", ())]
    # The tail's pre-boot copy of each payload it grows: the unpacked upload
    # and its packed stage, one region per payload, last in the stack.
    _tail = _tail_plan()
    for _tag, _va, _ln in PAYLOADS:
        if _tag in _tail or (WINDOW and _tag == "A"):
            _regions.append((TAIL_REGION % _tag,
                             2 * (_ln + (WINDOW_SLACK if WINDOW and _tag == "A" else TAIL_SLACK)), 16))
    if (_tail or WINDOW) and not _dram:
        sys.exit(f"{', '.join(sorted({k for v in _tail.values() for k in v} | set(WINDOW)))}: "
                 f"placed at the payload's tail or in the shared window, which rides octabam's "
                 f"loader, and this remix links no DRAM platform")
    _fixed = [(f"{_k} {_r.label}", _r.at, _r.end) for _k in REMIX.modules
              for _r in getattr(remix_modules()[_k], "arena_reserves", ())]
    _incs = {_u.label: _u.include(_sel, REMIX) for _m, _u in _dram + _early if _u.include is not None}

    def _defs_for(pbase):
        """The DRAM units' Linked.defsyms, resolved as a ROM unit's; one
        link, so one value per name. ARENA_BASE is the remix's audio arena
        base (the stock literal moved by the reservation), as the build
        rewrites a ROM cave's base literals. CS1_EARLY_BASE is the CS1
        early-settings block's base (remix.brain.early_layout), for the
        brain's writer."""
        _dram_defs: dict[str, int] = {}
        _unit_defs: dict[str, tuple] = {}
        _build_defs = {"ARENA_BASE": pbase}
        if brain_mod.has_brain(REMIX):
            _build_defs["CS1_EARLY_BASE"] = brain_mod.early_layout(REMIX, _sel)[0]
        for _m, _u in _dram:
            _mine = tuple((n, _build_defs.get(n, _exports.get(n, v))) for n, v in _u.defsyms)
            for _n, _v in _mine:
                if _dram_defs.get(_n, _v) != _v:
                    sys.exit(f"{_m.key} {_u.label}: defsym {_n} = 0x{_v:x}, but another DRAM unit "
                             f"has 0x{_dram_defs[_n]:x} -- the platform runtime is one link")
                _dram_defs[_n] = _v
            _unit_defs[_u.label] = _mine
        return _dram_defs, _unit_defs

    def _platform(reserve, pbase, **kw):
        _d, _ud = _defs_for(pbase)
        return platform_build.build(
            [(_m.key, _u) for _m, _u in _dram], [], pathlib.Path("out/platform"),
            reserve=reserve, defsyms=_d, unit_defs=_ud, includes=_incs,
            regions=_regions, early=[_u for _m, _u in _early], fixed=_fixed,
            preboot_slots=1 if (_tail or WINDOW) else 0, **kw)

    _FIT = ("does not fit its arena reserve", "past the reserve's ceiling", "above DRAM region")

    def _relink(*args, **kw):
        """The runtime linked again at the sized reserve, now with the descriptor
        clones' bytes (or the pre-boot payloads) in it. The reserve was sized with
        zeros where the clones go; their real bytes pack larger, and when that
        crosses the ceiling (21 Oct 2026: 74 B over, OCTA303 + DEVILISH) this build
        runs again with a page more. The arena pokes are already in `img`, so a
        page cannot be added in place. A remix that fits never takes this path,
        and its image is unchanged."""
        try:
            return platform_build.build(*args, **kw)
        except SystemExit as _e:
            _extra = int(os.environ.get("OCTABAM_RESERVE_EXTRA", "0")) + 1
            if not any(_f in str(_e) for _f in _FIT) or _extra > 4:
                raise
            print(f"\nMEMORY: {_e}\n  the clones' bytes packed past the sized reserve: "
                  f"building again with {_extra} page(s) more", flush=True)
            os.execve(sys.executable, [sys.executable] + sys.argv,
                      {**os.environ, "OCTABAM_RESERVE_EXTRA": str(_extra)})
    _pbase, _pdefs, _plinked, _reserve, _unit_defs = _reserve_arena(img, _FIT, _defs_for, _dram, _fixed, _platform,
                                                                    _regions)
    # A cave that compares against the arena base (RECORDER LOOP FIX's hold caves: the fetch
    # returns the base for an unmapped page) carries the stock literal; it
    # follows the base like the firmware's own sites. The declared count is
    # checked in every build, moved or not.
    for _lbl, _ca, _cl, _want in _pool_caves:
        _stock = arena.BASE.to_bytes(4, "big")
        _hits = [_o for _o in range(0, _cl - 3, 2)
                 if bytes(img[_ca - BASE + _o:_ca - BASE + _o + 4]) == _stock]
        if len(_hits) != _want:
            sys.exit(f"{_lbl}: {len(_hits)} arena-base literal(s) in the cave, "
                     f"the manifest declares {_want}; refusing")
        if _pbase != arena.BASE:
            for _o in _hits:
                img[_ca - BASE + _o:_ca - BASE + _o + 4] = _pbase.to_bytes(4, "big")
            print(f"  arena: {_lbl}: {_want} arena-base literal(s) -> 0x{_pbase:08x}")

    _pgsyms, _platform_at, _psyms, _punits = _link_runtime(img, wr32, _appends, _dram, _early, _exports, _link,
                                                           _platform_at, _plinked, _regions, _reserve,
                                                           _resident_links, _sel, _sym, _wrapping, clone_addr)
    _cave_top, _ovf_top = _write_tables(img, rd32, wr32, _cave_top, _ovf_top, _ovr_detours, _sym, cave_limit)
    _lbl, _lbl_top, _ovf_top = _label_formatters(img, wr32, _cave_top, _dram_clones, _exports, _ldram, _lplan,
                                                 _ovf_top, _psyms, _reserve, _sym, cave_end, cave_limit, clone_addr)
    # A host_slots module's page draws its first n slots only: every later
    # slot's widget (B, P+0x0fa) is a bare `rts`, so the page draws no dial
    # there, and 0x12a is 0. A (P+0x0ca), the value text the TEMPO window
    # prints, stays. The slots stay enabled, so they still reach the DSP.
    for name, _n in HOST_SLOTS.items():
        for _i in range(_n, 12):
            wr32(clone_addr[name] + 0x0fa + _i * 4, NO_WIDGET)
            wr32(clone_addr[name] + 0x12a + _i * 4, 0)
        print(f"  {name}: page draws slots 0-{_n - 1}; slots {_n}-11 widget -> "
              f"0x{NO_WIDGET:08x} (rts)")
    _lbl_top, _ovf_top = _wide_dials(img, _lbl, _lbl_top, _link, _ovf_top, cave_limit)
    _raw_descriptor_words(wr32, _sym, _wrapping, clone_addr)
    _fx1_rows(img, rd32, wr32, _lbl_top, _ovf_top, cave_limit, clone_addr)
    _dry, _omitted = _fallback_aliases(rd32, wr32, clone_addr, delayprobe, fb_pos, list_addr, real, rows)
    XBUS_BASE, _delay_lit_want, delay_src, mode_env, reverb_src, send_src = _dsp_sources()
    dev_delay = None            # (words) for the .mem dump append, DEV only
    tail_records = {}           # {payload: [P start, words]}: the tail's record
    window_records = {}         # {module key: (P start, words)}: Remix.window's records, payload A's upload
    demand_homes = {}           # {(module key, P start): (words, (init, proc))}: a demand effect's other homes
    demand_syms = {}            # {module key: (init, proc)}: entries of the Remix.window_demand records
    guard_records = {}          # {"KEY:payload": addresses}: the wrappers of Remix.window_guard
    loader_next = REMIX.window_loader    # where the next loader piece goes

    def _loader_check(label, at, n):
        """A loader piece must stay in the window, clear of every other owner and of the records so far."""
        if at + n > 0x40000:
            sys.exit(f"{label}: P:0x{at:05x}..0x{at + n:05x} runs past the shared window")
        for _o in dsp_ranges.owners(remix_registry.selected(REMIX)):
            if _o.domain == "shared" and _o.start < at + n and at < _o.end:
                sys.exit(f"{label}: P:0x{at:05x}..0x{at + n:05x} overlaps {_o.owner}'s {_o.what}")
        for _on, (_oa, _ow) in window_records.items():
            if _oa < at + n and at < _oa + len(_ow):
                sys.exit(f"{label} and {_on} overlap in the shared window")
        if at < 0x30000 + min((_a for _k, _a in WINDOW.items() if _k.removesuffix(":B") not in DEMAND), default=0x40000) - 0x30000:
            sys.exit(f"{label}: P:0x{at:05x} is below the lowest uploaded window word; payload A's boot zero loop "
                     f"would wipe it")
    guard_syms, loader_next, stub_syms = _demand_guards(rdw_p, _loader_check, guard_records, loader_next,
                                                        window_records)
    DSP_OVR, hook_bodies, hook_chain, hook_stub_at, hook_stub_plan = _reserve_hook_stubs(_loader_check, loader_next,
                                                                                         window_records)
    pathlib.Path("out/dsp/demand_records.json").unlink(missing_ok=True)   # DLPUMP's table reads it after this stage
    for tag, va, ln in PAYLOADS:
        dev_delay = _place_payload_room(img, _virt, (tag, va, ln, img, rd32, wr32, rdw_p, wrw_p), dict(
            DSP_OVR=DSP_OVR, XBUS_BASE=XBUS_BASE, _delay_lit_want=_delay_lit_want, _dry=_dry, _omitted=_omitted,
            _tail=_tail, delay_src=delay_src, demand_homes=demand_homes, demand_syms=demand_syms,
            dev_delay=dev_delay, fb_pos=fb_pos, guard_syms=guard_syms, hook_bodies=hook_bodies,
            hook_chain=hook_chain, hook_stub_at=hook_stub_at, probe=probe, reverb_src=reverb_src,
            send_src=send_src, stub_syms=stub_syms, tail_records=tail_records, window_records=window_records))

    # A MODE-forced build ignores the real page-2 slot, so it must never end up
    # wrapped and flashed -- it would look like a MODE knob that does nothing.
    # Give it its own path rather than overwriting the flashable image.
    out = OUT
    if mode_env is not None:
        out = pathlib.Path("out/mainos_bus_mode%d.bin" % int(mode_env))
    if delayprobe:
        out = pathlib.Path(f"out/mainos_bus_delayprobe_{probe}.bin")
    if DEV:
        # Never OUT. A DEV image has CHORUS overwritten and is for dsp_host
        # only; letting it land on the flashable path is the one way this
        # hatch could do harm.
        out = pathlib.Path("out/mainos_bus_dev.bin")
    _rt_patch = _move_clones(img, _virt, _appends, _dram, _dram_clones, _early, _fixed, _img_len, _pdefs, _pgsyms,
                             _platform_at, _psyms, _punits, _regions, _relink, _reserve, _sel, _stage_base, _tail,
                             _unit_defs)
    # A DSP source machine (Module.dsp_source: ANALOG BD, BLACKPYRAMIDS_303)
    # replaces the source renderer on both cores. Its integrate step must see
    # the final DSP payloads, before they are packed for boot.
    _srcm = [remix_modules()[_k] for _k in REMIX.modules if remix_modules()[_k].dsp_source]
    if len(_srcm) > 1:
        sys.exit(f"{' and '.join(_m.key for _m in _srcm)} are DSP source machines: each owns "
                 "the source seam and SPRING REV's code -- take one")
    if _srcm and (tail_records or window_records):
        sys.exit(f"{_srcm[0].key} replaces both DSP uploads, and "
                 f"{', '.join(sorted({k for v in _tail.values() for k in v} | set(window_records)))} grows "
                 f"payload {', '.join(sorted(set(tail_records) | ({'A'} if window_records else set())))}'s -- take one")
    _write_window_records(demand_homes, demand_syms, guard_records, hook_bodies, hook_chain, hook_stub_plan,
                          window_records)
    _pres, _pwho = _preboot_payloads(img, _srcm, tail_records, window_records)
    if _pres:
        # pre-boot payloads (ANALOG BD's grown uploads, the DSP tail's copy)
        # ride the platform loader
        _pappend, _psyms2, _pgsyms2, _punits2, _ploader2, _boot, _pnames = _relink(
            [(_m.key, _u) for _m, _u in _dram], [], pathlib.Path("out/platform"),
            reserve=_reserve, defsyms=_pdefs, preboot=_pres, unit_defs=_unit_defs,
            includes={_u.label: _u.include(_sel, REMIX) for _m, _u in _dram + _early if _u.include is not None},
            regions=_regions,       # the same regions as the first link, or its symbols differ
            patch=_rt_patch, early=[_u for _m, _u in _early], fixed=_fixed)
        if (_psyms2, _pgsyms2, _punits2) != (_psyms, _pgsyms, _punits) \
                or _platform_at is None:
            sys.exit(f"{_pwho}: the platform runtime linked differently the second time")
        _appends[_platform_at] = (
            "octabam loader + payloads (" + ", ".join(_pnames) + ")", _pappend)

    _write_image(img, _virt, _appends, dev_delay, mode_env, out, probe)


if __name__ == "__main__":
    main()
