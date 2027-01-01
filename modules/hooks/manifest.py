"""HOOKS -- the one owner of a stock site that two selected modules both claim.

The ledger allows one claim on a stock site, so two modules that hook one
instruction or repoint one word could not share an image. A BRIDGE here
joins them: when a remix carries two or more of a bridge's participants,
HOOKS takes the site (schema.Override of each participant's claim there)
and calls each participant's own routine, in an order that respects each
one's protocol. A remix carrying one participant, or none, gets nothing
from HOOKS: that module's own claim stands and its bytes do not move, so a
module proven alone on a unit stays exactly what was proven.

The registry appends HOOKS to a remix whenever a bridge has two
participants in it (registry.remix), as it appends MEMORY; no remix lists
it. The participants' sources are not edited: a submodule's stays its
author's (REC_TRIG_MUTE), an in-tree module's keeps its proven bytes.

docs/specs/SHARED_SITES.md says how HOOKS relates to STORE, EVENTS and Override. Bridges:

  * track_key -- the [TRACK]-held key layer 0x400d164a. Its keys field
    0x400d164e points at stock's six records at 0x400d1594 (0x1a bytes
    each: code, 0, press, release, 16 zero bytes; then 0xff, 0). MORPH
    repoints the field at its own copy with UP and DOWN added. A second
    participant that repoints records inside stock's table would have its
    handlers dropped by MORPH's copy. Bridged: HOOKS's table is stock's six
    records with each participant's replacements, then each participant's
    added keys, and the field points at it. The participants are MORPH
    (adds UP and DOWN) and CLYPS (replaces YES and NO: its temp save and
    put-back); REC_TRIG_MUTE was one until its pin 553d8d2 moved its mute to
    the base keymaps' [REC] records. The bridge is on when both are in a
    remix.
  * status_icon -- the track status icon renderer's state-cache load
    0x4004bee2 (`lea 0x400c0cb8,%a0`), d3 the track, a4 the state about to be
    compared and drawn. REC THRESHOLD (blink_gate) ORs 0x10 into a4 on an
    armed track's off phase; FREE LOOP (fl_glyph) folds its ring / dot in
    as 10..13 | playing on a track it manages. Both are `jsr` detours that
    redo the lea and may clobber d0/d1/a0/a1, which the renderer reloads
    before reading. Bridged: one jsr calls blink_gate, then fl_glyph, so
    FREE LOOP's mark is drawn over the blink on a track it manages.
    REC_TRIG_MUTE left this site at its pin after 553d8d2: its mute dots are
    drawn beside the tab's machine letter (0x40040146), a site of its own.
  * ui_tick -- the UI task's 1/60 s tick 0x40056c28, the toast countdown's
    `move.l 0x460d1e6c,%d0` (the routine's first instruction: a leaf called
    through a register from the task loop, d0 its only register). FREE LOOP
    (fl_ui_stub: its pattern entry modes, clears, loop ends, toasts) and
    RELOAD_FROM_PROJECT (rl_uitick: a landing while stopped, the landed
    reload's toast and redraw, a deferred Part apply) are both jmp detours that
    replay the read and go on at 0x40056c2e. RELOAD_FROM_PROJECT is a
    submodule, so it goes last: FREE LOOP's detour stays and, built with
    HK_UI_TICK, jumps to rl_uitick where it replayed stock. A tick on which
    FREE LOOP shows a toast returns before stock's countdown, as alone; RELOAD's
    UI half then runs on the next tick, 1/60 s later.
  * frame_tail -- the frame interrupt's epilogue 0x4000d9a6 (`movem.l
    (%sp),%d0-%d7/%a0-%a6 ; lea 252(%sp),%sp ; rte`, every exit path).
    LOAD METER (lm_out), CF METER (m_tail) and BOOT TRACE (tr_frame_end)
    each replay it themselves, so none returns. Bridged, each is built with
    HK_FRAME_TAIL set and ends in `rts` instead (its remix.inc, flags_inc);
    HOOKS jmps here, calls each, then replays the epilogue once. None of the
    three touches the stack frame before its replay, and every register is
    restored by the replay, so each may clobber all of them.
  * frame_entry -- the frame interrupt's entry 0x4000aad0 (`lea
    -252(%sp),%sp ; movem.l %d0-%d7/%a0-%a6,(%sp)`). BOOT TRACE (tr_frame)
    and LOAD METER (lm_in) each replay the prologue and jmp to 0x4000aad8.
    Bridged (HK_FRAME_ENTRY), each enters after its replay and ends in
    `rts`; HOOKS replays the prologue once, calls BOOT TRACE's note,
    FRAME GUARD's wait, LOAD METER's stamp, then REMOTE's watch, so LOAD
    METER's duration includes the watch.
  * boot -- 0x40000512, the boot's `jsr 0x4000f938` after the DSP upload.
    BOOT TRACE (tr_dsp_done, a jmp) sends note 3 and replays the call; STORE
    (store_part_resident_activate, a jsr, selected only with a native Part
    client) sets its copy targets and tail-jumps to 0x4000f938. Bridged
    (HK_BOOT), BOOT TRACE's routine sends the note and returns; HOOKS calls
    it, then jmps to store_part_resident_activate, which returns to the boot.
  * chrom_pitch -- the CHROMATIC key handler's key -> pitch at 0x4004fc58
    (`lea (4,%a2,%a2.l*4),%a2 ; mvz.b 0x100b14cf,%d0`): OCTA303 (o3_chrom: on
    a 303 track the key is semitones) and SCALE QUANTIZER (qz_chrom: a synth
    track's key, every other track snapped to the scale). Both are jsr
    replacements of the same 10 bytes with scratch d0, d1, a0, a1. Bridged,
    OCTA303's detour stays and its every-other-track path is built
    (HK_CHROM_PITCH) to tail-jump into qz_chrom instead of the stock lea;
    SCALE QUANTIZER's detour is overridden. HOOKS has no code here.
  * stop_kill -- the stop kill's mask test 0x40004d04 in the frame's DSP-record
    pass (`move.l 50(%sp),%d2 ; btst %d4,%d2 ; beq.s 0x40004d2e`). ATOMIZER
    (atm_stop: on its id, FREZ 0 while stopped, MIX 0 too on STOP + STOP) and
    MODULATION (mo_kill: MODE 127 on its ids in the mask) are both jmp detours
    of the same 8 bytes, each replaying the test. Bridged, ATOMIZER's detour
    stays and, built with HK_STOP_KILL (its remix.inc, id_inc), hands every
    track on to mo_kill where it went to stock; MODULATION's detour is
    overridden and its bytes do not move. mo_kill replays the test and goes on
    to 0x40004d0c, so BBD's or VERBERATION's kill.s still follows. HOOKS has no
    code here.
  * chromatic -- the CHROMATIC octave keys 0x40045918, key index 0x40050254
    and keyboard picture 0x40044968: BLACKPYRAMIDS_303 (Zac Kyoti's submodule,
    not edited: four octaves on its track, and on any other track an octave
    above 1 reset to 0, ot_chrom_sanitize) and SCALE QUANTIZER (a synth
    track's octave -4..+4; every other track stock). Bridged, HOOKS asks
    ot_track_is(the UI track): a BLACKPYRAMIDS track takes its handler (or,
    for the picture, its full-keyboard branch); any other track gets
    ot_chrom_sanitize and then SCALE QUANTIZER's handler. One difference from
    BLACKPYRAMIDS alone: FUNC + LEFT/RIGHT on another track, with an octave
    of 2 or 3 left by a BLACKPYRAMIDS track, lands on 1 (sanitized to 0, then
    stock's toggle) where BLACKPYRAMIDS alone lands on 0. The picture's
    detour spans SCALE QUANTIZER's 8 bytes, so stock's `bne` at 0x40044970,
    which SCALE QUANTIZER's handler returns to, stays in place.
  * machine_rows -- the track's machine list, SRC SETUP and the machine
    hooks behind them, for OCTA303, WAVE CF, SAWWW and CX OSC (in that row order):
    each is a sixth row (row 5) alone, signing a FLEX track in the same three
    Part bytes. Bridged, the first present (the head) keeps every shared
    site; built with HK_MACHINE_ROWS, each machine's not-ours paths hand the
    hook to the next machine's routine (MC_NEXT_*), and the last replays
    stock. HOOKS pokes the lists' counts and bounds and takes the drawer's
    row tests, so the list scrolls. ANALOG BD and DRUMMER are MACHINES
    clients (modules/machines), which owns these sites once for any number
    of machines; MACHINES conflicts with this chain until each of its
    machines is a client.
  * paste_guard -- copy / paste and undo of the SRC page, the whole track
    and the Part (0x40027e98, 0x4002b99e, 0x4002b962, 0x40029b8a,
    0x40029b54), for OCTA303, WAVE CF and CX OSC. On with OCTA303 or WAVE
    CF, even one alone (their limit has no other guard there): HOOKS asks
    each machine's admit routine for every signed FLEX track the store
    would put into the Part, and refuses the store with the machine's
    message when one says no. A copied SRC page carries its machine: the
    copy (0x400263cc) keeps a FLEX track's signature beside the page's
    values, and a paste onto another machine's track makes that change as
    the machine list does, AMP and LFO reset included (PG_SWITCH). A
    refused undo ends CLEAR / PASTE PAGE's key (0x4005cc08, 0x4005df68),
    which would clear or paste instead. CX OSC's own five guards are
    overridden; CX OSC alone keeps them.
  * machine_ui -- the side columns' tab letter (0x4004012c) and the machine
    window's focus on a [TRACK] double-tap (0x400788c4), for OCTA303, WAVE CF
    and CX OSC, on with any one of them: a machine track is stored as FLEX,
    so stock drew F and opened the FLEX slot list. The letter is the
    machine's own (O, W, C: MACHINE_GLYPHS), found by the track's signature;
    the double-tap asks the head's type routine, so it opens the machine list.
    Beside them, a BLACKPYRAMIDS_303 track gets its 3 and its row the same way
    (its own two detours at these sites are overridden).
  * setup_edit -- SRC SETUP's editor (0x4003a52e), for OCTA303, WAVE CF,
    SAWWW and CX OSC, on with any one of them that is not a MACHINES client.
    A machine's row edits FLEX's bytes and the editor writes the track's live
    lane, so a knob turned on a row the track does not use changed its sound.
    HOOKS lets an added machine's row edit only that machine's track, and a
    machine's track be edited only from its own row, then goes on to the
    head machine's routine. MACHINES' editor keeps the same rule.
"""

import os
import runpy
from pathlib import Path

from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Override, Poke, Evidence, Level, SymbolRef, machine_signature_error

H = bytes.fromhex
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))

# ---- track_key -----------------------------------------------------------
KEYS_FIELD = 0x400D164E                 # the [TRACK]-held layer's keys pointer
KEYS_STOCK = 0x400D1594                 # stock's six records + the 0xff terminator
# Stock's records, in stock's order (code, press, release): STOP, PLAY, BANK,
# YES (ARM REC TRK), NO (DISARM REC TRK), 0x18. tools/verify/verify_hooks.py
# compares them with the user's 1.40C.
STOCK_KEYS = (
    (0x27, 0x40083A7C, 0),
    (0x28, 0x40083A30, 0),
    (0x2F, 0x40083CE0, 0),
    (0x31, 0x400834D8, 0x400834D8),
    (0x32, 0x40083488, 0x40083488),
    (0x18, 0x400839DC, 0),
)
# (module key, records it replaces, records it adds, its claim on KEYS_FIELD).
# A record is (code, press symbol, release symbol or None). Table order is
# participant order; a code may be replaced or added by one participant only.
TRACK_KEY = (
    ("MORPH", (), ((0x33, "morph_up", None), (0x20, "morph_down", None)), True),
    # CLYPS: [TRACK]+[YES] temp-saves a track, [TRACK]+[NO] puts it back (each calls stock's ARM /
    # DISARM REC TRK while the Recording Setup menu is open). Alone it writes the two records in stock's
    # table (its SymbolRefs); beside MORPH this table carries them.
    ("CLYPS", ((0x31, "cl_tsy", "cl_tsy"), (0x32, "cl_tsn", "cl_tsn")), (), False),
)

# ---- status_icon ---------------------------------------------------------
ICON_SITE = 0x4004BEE2
ICON_STOCK = H("41f9400c0cb8")          # lea 0x400c0cb8,%a0
# (module key, its jsr routine at ICON_SITE), in call order.
STATUS_ICON = (
    ("REC THRESHOLD", "blink_gate"),
    # last: on a track it manages, its ring (armed) or dot (overdubbing) is drawn over
    # REC THRESHOLD's blink; elsewhere it folds nothing
    ("FREE LOOP", "fl_glyph"),
)

# ---- rec_gate (codeless) ----------------------------------------------------
# The step handler's recorder-trig test 0x4009d9a4, which FREE LOOP and
# REC_TRIG_MUTE both detour (jmp, each replaying stock and jumping back).
# REC_TRIG_MUTE is pinned to its author's bytes, so it goes last: FREE LOOP's
# detour stays and, built with HK_REC_GATE (its own defsym, FREE LOOP's
# select), hands on to rtm_gate where it replayed stock. The gate is an AND:
# a FREE / GRID track's recorder trig fires only when FREE LOOP arms it and
# REC_TRIG_MUTE has not muted it. (The status icon drawer 0x4004c00c was a
# second codeless bridge, icon_draw, until REC_TRIG_MUTE's mute dots moved to
# the tab's letter: FREE LOOP is now its only claimant.)
REC_GATE_SITE = 0x4009D9A4
REC_GATE = (("FREE LOOP", "fl_gate_stub"), ("REC_TRIG_MUTE", "rtm_gate"))

# ---- ui_tick (codeless) -----------------------------------------------------
# The UI task's tick 0x40056c28 (`move.l 0x460d1e6c,%d0`, the toast countdown),
# which FREE LOOP and RELOAD_FROM_PROJECT both detour (jmp, each replaying the
# read and going on at 0x40056c2e). RELOAD_FROM_PROJECT is pinned to its
# author's bytes, so it goes last: FREE LOOP's detour stays and, built with
# HK_UI_TICK (its own defsym, FREE LOOP's select), jumps to rl_uitick where it
# replayed stock.
UI_TICK_SITE = 0x40056C28
UI_TICK = (("FREE LOOP", "fl_ui_stub"), ("RELOAD_FROM_PROJECT", "rl_uitick"))

# ---- stop_kill (codeless) ---------------------------------------------------
# The stop kill's mask test 0x40004d04, which ATOMIZER and MODULATION both detour
# (jmp, 8 bytes, each replaying the test). MODULATION's bytes are the proven ones,
# so it goes last: ATOMIZER's detour stays and, built with HK_STOP_KILL, jumps to
# mo_kill where it went to stock (0x40004d0c or 0x40004d2e).
STOP_KILL_SITE = 0x40004D04
STOP_KILL = (("ATOMIZER", "atm_stop"), ("MODULATION", "mo_kill"))


# ---- frame_tail, frame_entry, boot -----------------------------------------
TAIL_SITE = 0x4000D9A6
TAIL_STOCK = H("4cd77fff4fef00fc4e73")  # movem.l (%sp),%d0-%d7/%a0-%a6 ; lea 252(%sp),%sp ; rte
ENTRY_SITE = 0x4000AAD0
ENTRY_STOCK = H("4fefff0448d77fff")     # lea -252(%sp),%sp ; movem.l %d0-%d7/%a0-%a6,(%sp)
BOOT_SITE = 0x40000512
BOOT_STOCK = H("4eb94000f938")          # jsr 0x4000f938
# (module key, its routine), in call order. A routine built with its flag
# set (flags_inc) returns instead of replaying the stock instructions.
FRAME_TAIL = (
    ("LOAD METER", "lm_out"),
    ("CF METER", "m_tail"),
    ("BOOT TRACE", "tr_frame_end"),
)
FRAME_ENTRY = (
    ("BOOT TRACE", "tr_frame"),
    ("FRAME GUARD", "fg_in"),                    # before LOAD METER: the demand loader's pump runs after the wait
    ("LOAD METER", "lm_in"),
    ("REMOTE", "rmt_in"),                           # last: LOAD METER's duration includes the watch
)
BOOT = (
    ("BOOT TRACE", "tr_dsp_done"),
    ("STORE", "store_part_resident_activate"),   # last: it tail-jumps to the stock call
)

# ---- chrom_pitch, chromatic -------------------------------------------------
PITCH_SITE = 0x4004FC58
CHROM_PITCH = (
    ("OCTA303", "o3_chrom"),            # first: a 303 track's own; every other track ->
    ("WAVE CF", "wc_chrom"),            # a WAVE track's own; every other track ->
    ("SAWWW", "sw_chrom"),              # a SAWWW track's own; every other track ->
    ("SCALE QUANTIZER", "qz_chrom"),
)
CHROMATIC_SITES = (                     # (site, stock bytes, HOOKS's routine)
    (0x40045918, H("7401b5b9460d16fc"), "hk_octkey"),   # moveq #1,%d2 ; eor.l %d2,0x460d16fc
    (0x40050254, H("2039460d16fc2200"), "hk_keyidx"),   # move.l 0x460d16fc,%d0 ; move.l %d0,%d1
    (0x40044968, H("7201b2b9460d16fc"), "hk_octdraw"),  # moveq #1,%d1 ; cmp.l 0x460d16fc,%d1
)
CHROMATIC = (
    ("BLACKPYRAMIDS_303", "ot_track_is"),
    ("SCALE QUANTIZER", "qz_octkey"),
)

# ---- machine_rows -----------------------------------------------------------
# The machines on the track's list after the stock five, in row order: each
# present one takes the next row (5, 6, 7). The first present is the HEAD: its
# hooks keep every shared site and hand each row but its own on through the
# chain; each machine's not-mine path jumps to the next one's routine for the
# same hook, entered as at the site (MC_NEXT_*, flags_inc), and the last one's
# replays stock. (module key, its row-type routine.)
MACHINE_ROWS = (
    ("OCTA303", "o3_type"),
    ("WAVE CF", "wc_type"),
    ("SAWWW", "sw_type"),
    ("CX OSC", "fm_type"),          # last: its routines hand on only the render chain
)
# Dual-mode machines: beside MACHINES (modules/machines) they are its clients and drop their machine-list
# detours/pokes, keeping only their engine hooks.
CLIENT_MACHINES = ("OCTA303", "WAVE CF", "SAWWW")

# ---- flex_render, retrig, pb_page (codeless) --------------------------------
# When MACHINES owns the machine list (or USB MIDI TRACKS, GRANULAR or ANALOG BD shares the FLEX kind
# entry 0x400d6438 with a machine), machine_rows does not cover every claimant of 0x400d6438, 0x4000c634
# or 0x40031ece. These three codeless bridges chain them in order without extra runtime stubs:
#   * flex_render (0x400d6438, and 0x400d6434 when USB MIDI TRACKS meets CX OSC): USB MIDI TRACKS queues
#     USB MIDI first (carrying CX OSC's eight-long accessor header before utm_render when CX OSC is
#     present), then CX OSC, OCTA303, WAVE CF, SAWWW, GRANULAR, ANALOG BD, BLACKPYRAMIDS_303 and stock
#     0x40004008. BLACKPYRAMIDS_303 is last because its renderer, pinned to its author's bytes, hands
#     every other track to stock itself (ANALOG BD, last before it, never shares a remix with it);
#   * retrig (0x4000c634): OCTA303 -> WAVE CF -> SAWWW -> CX OSC when machine_rows is off;
#   * pb_page (0x40031ece): OCTA303 -> WAVE CF -> SAWWW -> GRANULAR -> CX OSC across the modules that
#     still claim 0x40031ece (MACHINES clients drop 0x40031ece because MACHINES calls <prefix>_mc_page at
#     0x40031e74 before jumping to 0x40031ece).
KIND_STATIC_SITE = 0x400D6434
FLEX_RENDER = (
    ("USB MIDI TRACKS", "utm_render"),
    ("CX OSC", "sy_render"),
    ("OCTA303", "o3_render"),
    ("WAVE CF", "wc_render"),
    ("SAWWW", "sw_render"),
    ("GRANULAR", "gr_render"),
    ("ANALOG BD", "ab_render"),
    ("BLACKPYRAMIDS_303", "ot_render"),
)
FLEX_RENDER_EXTRA = ("USB MIDI TRACKS", "GRANULAR", "ANALOG BD")
RETRIG_CHAIN = (
    ("OCTA303", "o3_retrig"),
    ("WAVE CF", "wc_retrig"),
    ("SAWWW", "sw_retrig"),
    ("CX OSC", "po_retrig"),
)
PB_PAGE = (
    ("OCTA303", "o3_page"),
    ("WAVE CF", "wc_page"),
    ("SAWWW", "sw_page"),
    ("GRANULAR", "gr_page"),
    ("CX OSC", "pg_resolve"),
)
# PB_TABLE (0x400d5f38) has slots 0..6 and a spare zero word at 0x400d5f54 that
# no code reads; the FX1 table starts at 0x400d5f58: three rows at most.
MC_MAX = 3
# The machines a Part may hold at once, all kinds together. Each present machine is built with it
# (`MC_LIMIT`) and counts every machine's signature (`mc_sig_table`), not only its own. One MKII, meter
# only, fresh start, 2 Nov 2026: ColdFire frame-interrupt share 25.3 % idle, 65.5 % with 2 OCTA-303
# machines, 83.2 % with 4; near 98 % the panel stops answering. MACHINES keeps the same number for its
# clients (modules/machines PART_LIMIT; its gate checks the two agree).
MC_LIMIT = 2
# What each machine signs a FLEX track with: Part' + 0x3c + 30 * track, three bytes
# (OCTA303 'T' 'B' 1; ANALOG BD 'A' 'B' 1; CX OSC 'C' 'X' 1, page.s SIG_OFF 0x8edbc = PART_OFF + 0x3c).
MACHINE_SIGS = {"OCTA303": b"TB\x01", "CX OSC": b"CX\x01", "WAVE CF": b"WV\x01", "SAWWW": b"SW\x01"}
for _k, _sig in MACHINE_SIGS.items():
    if machine_signature_error(_sig):
        raise ValueError(f"HOOKS MACHINE_SIGS {_k!r}: {machine_signature_error(_sig)}")
# Each machine's routine for each chained hook. A routine is entered as at its
# hook's site; None: the machine has no such hook. `publish` (its PLAYBACK
# record into PB_TABLE[its row], called from the head's tick) and `title` (its
# name, a word of the head's SRC SETUP name table) are needed of a non-head only.
MACHINES = {
    "OCTA303": dict(TYPE="o3_type", NAME="o3_machine_name", MAIN_COMMIT="o3_main_commit",
                    SRC_COMMIT="o3_src_commit", SRC_COMMIT2="o3_src_commit2",
                    VALIDATE="o3_validate", RENDER="o3_render", PAGE="o3_page", RETRIG="o3_retrig",
                    LFO_NAME="o3_lfo_name", publish="o3_publish", title="o3_title"),
    # CX OSC's commit is at 0x40079816, before the others' 0x4007981c: fm_main_commit_hk
    # undoes the stock `adda` the chain's head site follows (modules/cxosc/machine.s)
    "CX OSC": dict(TYPE="fm_type", NAME="fm_machine_name", MAIN_COMMIT="fm_main_commit_hk",
                   SRC_COMMIT="fm_src_commit", SRC_COMMIT2="fm_src_commit2",
                   VALIDATE="fm_validate", RENDER="sy_render", PAGE="pg_resolve", RETRIG="po_retrig",
                   LFO_NAME="po_lfdname", publish="fm_publish", title="fm_name"),
    "WAVE CF": dict(TYPE="wc_type", NAME="wc_machine_name", MAIN_COMMIT="wc_main_commit",
                    SRC_COMMIT="wc_src_commit", SRC_COMMIT2="wc_src_commit2",
                    VALIDATE="wc_validate", RENDER="wc_render", PAGE="wc_page", RETRIG="wc_retrig",
                    LFO_NAME=None, publish="wc_publish", title="wc_title"),
    # SAWWW's machine-list code is WAVE CF's, copied (modules/sawww)
    "SAWWW": dict(TYPE="sw_type", NAME="sw_machine_name", MAIN_COMMIT="sw_main_commit",
                  SRC_COMMIT="sw_src_commit", SRC_COMMIT2="sw_src_commit2",
                  VALIDATE="sw_validate", RENDER="sw_render", PAGE="sw_page", RETRIG="sw_retrig",
                  LFO_NAME="sw_lfo_name", publish="sw_publish", title="sw_title"),
}
# The hooks whose chain is not the row order. CX OSC heads the render chain:
# its page code and SCALE QUANTIZER find its records in the words before the
# renderer the FLEX kind entry names (`movea.l 0x400d6438,%a0 ; movea.l
# -4(%a0),%a0`), so the entry must be its sy_render. ANALOG BD's renderer (C)
# calls stock's 0x40004008 itself, so it is the last. CX OSC's STATIC entry
# chains the same way: OCTA303 claims a voice only by a FLEX signature or a
# TB303* sample's settings record (o3_marker), and stock renders the rest.
# LFO_NAME: OCTA303 then CX OSC at 0x4003bff0 — each names its own track's
# PMTRs and hands every other track on (Sam #1068).
MC_ORDER = {"RENDER": ("CX OSC", "OCTA303", "WAVE CF", "SAWWW"),
            "PAGE": ("OCTA303", "WAVE CF", "SAWWW", "CX OSC"), "RETRIG": ("OCTA303", "WAVE CF", "SAWWW", "CX OSC"),
            "LFO_NAME": ("OCTA303", "CX OSC", "SAWWW")}
MC_CHAINED = ("TYPE", "NAME", "MAIN_COMMIT", "SRC_COMMIT", "SRC_COMMIT2", "VALIDATE",
              "RENDER", "PAGE", "RETRIG", "LFO_NAME")
# The row chain's head-owned sites, and the machines that claim each (CX OSC
# has no second name lookup and commits at 0x40079816).
_ALL3, _AO = ("OCTA303", "CX OSC", "WAVE CF", "SAWWW"), ("OCTA303", "WAVE CF", "SAWWW")
MC_HEAD_SITES = {
    0x400334D8: _ALL3, 0x4003C928: _ALL3, 0x4003D718: _ALL3, 0x4004C36A: _AO,
    0x4003C980: _ALL3, 0x400585DC: _ALL3, 0x4005221E: _ALL3, 0x40078886: _ALL3,
    0x4007981C: _AO, 0x4005A616: _ALL3, 0x4005A850: _ALL3,
    0x4003CD98: _ALL3, 0x40002318: _ALL3,
}
# Their own chains' heads keep these; the rest are overridden.
MC_KIND_FLEX = 0x400D6438               # the FLEX kind entry: the render chain's head
MC_PAGE_SITE = 0x40031ECE               # the PLAYBACK page resolver (CX OSC: PLACE=DRAM's)
MC_RETRIG_SITE = 0x4000C634
MC_LFO_NAME_SITE = 0x4003BFF0           # LFO SETUP PMTR PLAYBACK names (OCTA303 / CX OSC)
MC_CX_COMMIT = 0x40079816               # CX OSC's machine-window commit, never a head
# The list's count and bound sites, HOOKS's for any number of rows: each
# machine's own six-row pokes (CX OSC: detours, and five cursor clamps).
MC_POKE_SITES = (0x40079248, 0x400585FA, 0x4003C950, 0x40078678, 0x400786CE, 0x40079904)
MC_CLAMPS = (0x40078C22, 0x40078CB0, 0x40078D2E, 0x40078DEE, 0x40078E7C)
MC_DRAW = (                             # (site, stock bytes, HOOKS's routine, pad)
    (0x40078678, H("7004b0826d24"), "hk_mc_name", 6),               # moveq #4,%d0 ; cmp.l %d2,%d0 ; blt.s
    (0x400786C8, H("7110b480662e7004b0826d28"), "hk_mc_box", 12),   # the stored machine's box test
)
MC_BOX = 0x400786C8                     # each machine's own row-box detour, HOOKS's


def mc_pokes(n):
    """HOOKS's pokes for 5 + n rows."""
    rows, last = 5 + n, 4 + n
    return (
        Poke(0x40079248, H("48780005"), H(f"487800{rows:02x}"), f"the machine list has {rows} rows"),
        Poke(0x400585FA, H("48780005"), H(f"487800{rows:02x}"), f"SRC SETUP's selector has {rows} rows"),
        Poke(0x4003C950, H("7204"), H(f"72{last:02x}"), f"SRC SETUP's name lookup admits rows 5..{last}"),
        Poke(0x40079904, H("7604"), H(f"76{last:02x}"), f"the machine list's commit persists rows 5..{last}"),
    ) + tuple(
        # the list's five key handlers (UP, DOWN, their FUNC pages, the encoder) clamp the cursor
        # to 0..5 after moving (`moveq #5,%d1 ; cmp.l %d0,%d1 ; bge.s ; moveq #5,%d0`): one past
        # stock's last row, which is why one added machine fitted without them
        Poke(at + off, H(f"{op}05"), H(f"{op}{last:02x}"), f"the machine list's cursor reaches row {last}")
        for at in MC_CLAMPS for off, op in ((0, "72"), (6, "70")))


# ---- paste_guard ------------------------------------------------------------
# Stock's copy and paste, and its undo, write a track's machine byte and its
# PLAYBACK bytes (the signature) without asking a machine: the SRC page, the
# whole track and the Part. HOOKS guards each store where it starts and asks
# every machine's ADMIT routine (a0 = Part', d0 = the track, a1 = the
# signature's place -> d0 = 0 or the message that refuses it) for each signed
# FLEX track the store would put into the Part; a refusal stores nothing,
# keeps the clipboard, takes stock's own "nothing stored" exit and shows the
# message (MACHINE LIMIT). On with OCTA303 or WAVE CF, even one alone, and
# with a MACHINES client that has a limit or names an `admit` hook
# (machine_admits: MACHINES' mc_part_admit keeps the Part's limit); CX OSC
# alone keeps its own guards at the same sites (modules/cxosc machine.s).
PASTE_GUARD = (
    ("OCTA303", "o3_admit"),
    ("WAVE CF", "wc_admit"),
    ("SAWWW", "sw_admit"),
    ("CX OSC", "fm_admit"),
)
PASTE_GUARD_ON = ("OCTA303", "WAVE CF", "SAWWW")     # the machines whose limit only this guard keeps
# A copied SRC page carries its machine, as a stock machine's does: the copy keeps a FLEX track's signature
# beside its twelve values (hk_pg_copy), and a paste that would change the track to or from one of these
# machines makes the change as the machine list does (the new-track AMP and LFO, the machine's own seeds),
# after the admit routines: MACHINES' mc_page_change beside MACHINES (every client), else the machine's
# sigwrite (a0 = Part', d0 = track, d1 = 1 sign / 0 unsign, in the Part and its battery copy; every register
# kept). CX OSC is not one: its paste is no machine change (modules/cxosc machine.s). An undo the guard refuses would let the
# key paste or clear instead (it tries the undo first), so hk_pg_undo_clear / hk_pg_undo_paste end the key.
PG_SWITCH = (
    ("OCTA303", "o3_sigwrite"),
    ("WAVE CF", "wc_sigwrite"),
    ("SAWWW", "sw_sigwrite"),
)


def page_switch(modules, present=None):
    """The machines whose SRC page carries them, as (signature, sigwrite or None beside MACHINES)."""
    if "MACHINES" in modules:
        present = present or runpy.run_path(str(_MACHINES_MANIFEST))["present"]
        return tuple((c[2], None) for c in present(modules))
    return tuple((MACHINE_SIGS[k], sym) for k, sym in _present(PG_SWITCH, modules))


def machine_admits(modules, present=None):
    """MACHINES' admit routines: its own `mc_part_admit` first when a client
    present counts toward the Part's limit (a `limit`: modules/machines
    PART_LIMIT, the same number as MC_LIMIT), then those of its clients present
    that name an `admit` hook (modules/machines CLIENTS), as (key,
    `<prefix>_mc_admit`), in row order: MACHINES asks the same routines at its
    commits. `present` is MACHINES' present() (its gate passes its test
    clients')."""
    if "MACHINES" not in modules:
        return ()
    present = present or runpy.run_path(str(_MACHINES_MANIFEST))["present"]
    on = present(modules)
    own = (("MACHINES", "mc_part_admit"),) if any(c[7] for c in on) else ()
    return own + tuple((c[0], f"{c[1]}_mc_admit") for c in on if "admit" in c[6])


def admits(modules, present=None):
    """Every admit routine HOOKS asks: its own machines', then MACHINES' clients'."""
    return _present(PASTE_GUARD, modules) + machine_admits(modules, present)


def admit_part(modules) -> bool:
    """mc_admit_part (bridge.s): HOOKS' whole-Part admit check, exported whenever
    a machine with an admit routine is present, alone too (CX OSC alone keeps
    its own paste guards but its admit routine still answers). a0 = a whole
    Part' -> d0 = 0 when every present machine admits each of its signed FLEX
    tracks beside the other seven, else the first refusing message; tst.l done;
    every other register kept. paste_guard asks the same routines at its stores;
    a module (CLYPS) asks it of a Part' it has built, through a weak symbol."""
    return bool(admits(modules))


PG_SITES = (                                # (site, stock bytes, HOOKS's routine)
    (0x400263CC, H("203c00008ed8721a"), "hk_pg_copy"),             # the SRC page's copy: its signature kept
    (0x40027E98, H("162a00137d031e2a0012"), "hk_pg_page"),         # the SRC page's store
    (0x4002B99E, H("4879460c81224ebafcae"), "hk_pg_track_paste"),  # the whole track's paste
    (0x4002B962, H("4879460bf2184ebafcea"), "hk_pg_track_undo"),   # ... its undo
    (0x40029B8A, H("4879460c81224ebafeba"), "hk_pg_part_paste"),   # the Part's paste
    (0x40029B54, H("4879460bf2184ebafef0"), "hk_pg_part_undo"),    # ... its undo
    (0x4005CC08, H("4fef00144a80"), "hk_pg_undo_clear"),           # CLEAR PAGE's key, after the undo it tries first
    (0x4005DF68, H("4fef00144a80"), "hk_pg_undo_paste"),           # PASTE PAGE's key, the same
)


# ---- machine_ui -------------------------------------------------------------
# A machine track is stored as FLEX, so two stock screens treat it as one: the
# side columns' tab letter (a glyph per stored type: F) and the machine
# window's focus on a [TRACK] double-tap (type < 2: the FLEX slot list).
# HOOKS takes both sites whenever OCTA303, WAVE CF or CX OSC is present, even
# one alone: the letter is the machine's own (by the track's signature), and
# the double-tap opens the machine list (the head's type routine, hk_mc_type).
MACHINE_UI = tuple((k, MACHINES[k]["TYPE"]) for k, _t in MACHINE_ROWS)
# Each machine's tab letter: three columns of four pixels, a nibble each,
# bit 31 the bottom row and bit 28 the top (stock's F is f,5,1 and M f,2,f).
# When machine_ui is on beside MACHINES, DRUMMER and ANALOG BD tracks get their
# own tab letters too while keeping their slot / engine-pool double-tap.
# BLACKPYRAMIDS_303 (a MACHINES client) keeps its own two detours there unless machine_ui is on; then HOOKS draws
# its letter and asks its type routine (ot_row_type) at the double-tap.
ALL_GLYPH_SIGS = {**MACHINE_SIGS, "DRUMMER": b"DR\x01", "ANALOG BD": b"AB\x01", "BLACKPYRAMIDS_303": b"OT\x01"}
MU_CLIENT_TYPES = {"BLACKPYRAMIDS_303": "ot_row_type"}
MACHINE_GLYPHS = {"DRUMMER": (0xF, 0x9, 0x6),    # D
                  "ANALOG BD": (0xE, 0x5, 0xE),  # A
                  "OCTA303": (0xF, 0x9, 0xF),    # O
                  "WAVE CF": (0xF, 0xC, 0xF),    # W
                  "SAWWW": (0xB, 0xF, 0xD),      # S
                  "CX OSC": (0xF, 0x9, 0x9),     # C
                  "BLACKPYRAMIDS_303": (0x9, 0xB, 0xF)}  # 3 (its author's letter)
MU_GLYPH = (0x4004012C, H("486a00012f034879400bf10a2f36cce8"))   # pea 1(a2); move.l d3,-(sp); pea; the glyph
MU_LEVEL = (0x400788C4, H("71907401b480"))                        # mvs.b (a0),d0; moveq #1,d2; cmp.l d0,d2


# ---- setup_edit -------------------------------------------------------------
# SRC SETUP's editor writes the highlighted row's bytes and the track's live
# lane. An added machine's row is FLEX's bytes, so a knob turned while browsing
# the list changed the sound of a FLEX or machine track. HOOKS takes the site
# with any one machine: a row of another machine than the track's edits nothing
# when either is an added machine; the rest goes to the head machine's routine.
SETUP_EDIT = (("OCTA303", "o3_setup_edit6"), ("WAVE CF", "wc_setup_edit6"), ("SAWWW", "sw_setup_edit6"),
              ("CX OSC", "fm_setup_edit6"))
SE_SITE = (0x4003A52E, H("2002e788d4829082"))   # move.l d2,d0; lsl.l #3,d0; add.l d2,d2; sub.l d2,d0


def machines(modules):
    """The machines on HOOKS's machine_rows list for a selection, in row order (none of CLIENT_MACHINES
    when MACHINES is present and owns their rows)."""
    skip = CLIENT_MACHINES if "MACHINES" in modules else ()
    return tuple(k for k, _t in _present(MACHINE_ROWS, modules) if k not in skip)


def _chain(hook, modules):
    """The present machines that have `hook`, in its chain's order."""
    order = MC_ORDER.get(hook, tuple(k for k, _t in MACHINE_ROWS))
    on = machines(modules)
    return tuple(k for k in order if k in on and MACHINES[k][hook])


def machine_inc(key, modules):
    """The machine_rows lines of a machine's remix.inc: its row, the list's end,
    and per chained hook whether a next machine has it (MC_HAS_*) and its
    routine (MC_NEXT_*); the head's names-table tail and tick publishes."""
    on = machines(modules)
    if "machine_rows" not in bridged(modules) or key not in on:
        return ""
    if len(on) > MC_MAX:
        raise ValueError(f"HOOKS machine_rows: {', '.join(on)} need {len(on)} rows "
                         f"after the stock five; PB_TABLE has room for {MC_MAX}")
    out = [f".set MC_ROW, {5 + on.index(key)}", f".set MC_ROWS_END, {5 + len(on)}",
           f".set MC_LIMIT, {MC_LIMIT}", ".macro mc_sig_table"]
    out += [f"    .long 0x{int.from_bytes(MACHINE_SIGS[k], 'big'):08x}" for k in on]
    out += ["    .long 0", ".endm"]
    for hook in MC_CHAINED:
        chain = _chain(hook, modules)
        nxt = chain[chain.index(key) + 1:] if key in chain else ()
        out.append(f".set MC_HAS_{hook}, {int(bool(nxt))}")
        if nxt:
            out.append(f".set MC_NEXT_{hook}, {MACHINES[nxt[0]][hook]}")
    head = on[0] == key
    out.append(".macro mc_names_tail")
    out += [f"    .long {MACHINES[k]['title']}" for k in on[1:]] if head else []
    out += [".endm", ".macro mc_publish"]
    out += [f"    jsr {MACHINES[k]['publish']}" for k in on[1:]] if head else []
    out.append(".endm")
    return "\n".join(out) + "\n"


def _mc_overrides(modules, on_bridges=()):
    """Every machine's claim the chain or HOOKS stands in for."""
    on = machines(modules)
    head, out = on[0], []
    for site, owners in MC_HEAD_SITES.items():
        out += [Override(site, k) for k in on if k != head and k in owners]
    for site in MC_POKE_SITES + (MC_BOX,):
        out += [Override(site, k) for k in on]
    if "CX OSC" in on:
        out += [Override(site, "CX OSC") for site in MC_CLAMPS + (MC_CX_COMMIT,)]
    for hook, site in (("RENDER", MC_KIND_FLEX), ("PAGE", MC_PAGE_SITE),
                       ("RETRIG", MC_RETRIG_SITE), ("LFO_NAME", MC_LFO_NAME_SITE)):
        if (hook == "RENDER" and "flex_render" in on_bridges) or (hook == "PAGE" and "pb_page" in on_bridges):
            continue
        out += [Override(site, k) for k in _chain(hook, modules)[1:]]
    return out


BRIDGES = {"track_key": TRACK_KEY, "status_icon": STATUS_ICON, "frame_tail": FRAME_TAIL,
           "frame_entry": FRAME_ENTRY, "boot": BOOT, "chrom_pitch": CHROM_PITCH,
           "chromatic": CHROMATIC, "machine_rows": MACHINE_ROWS,
           "rec_gate": REC_GATE, "ui_tick": UI_TICK, "paste_guard": PASTE_GUARD,
           "machine_ui": MACHINE_UI, "stop_kill": STOP_KILL,
           "flex_render": FLEX_RENDER, "retrig": RETRIG_CHAIN, "pb_page": PB_PAGE,
           "setup_edit": SETUP_EDIT}
# SCOPE and TUNER have independent implementations but share TEMPO, frame
# tail, and UI loop sites. HOOKS owns those sites only when both are present.
SCOPE_TUNER = ("SCOPE", "TUNER")
BRIDGES["scope_tuner"] = tuple((key, sym) for key, sym in (
    ("SCOPE", "sc_tempo"), ("TUNER", "tu_tempo"),
    ("SCOPE", "sc_frame"), ("TUNER", "tu_frame"),
    ("SCOPE", "sc_tick"), ("TUNER", "tu_tick")))
# The flag each bridge sets in its participants' remix.inc (flags_inc).
FLAGS = {"frame_tail": "HK_FRAME_TAIL", "frame_entry": "HK_FRAME_ENTRY", "boot": "HK_BOOT",
         "chrom_pitch": "HK_CHROM_PITCH", "machine_rows": "HK_MACHINE_ROWS",
         "flex_render": "HK_FLEX_RENDER", "retrig": "HK_RETRIG", "pb_page": "HK_PB_PAGE"}
# Bridges that need no code of HOOKS's own: a participant's flagged build does it.
CODELESS = {"chrom_pitch", "rec_gate", "ui_tick", "stop_kill", "flex_render", "retrig", "pb_page"}


_STORE_PARTS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "store" / "parts.py"))


def _present(participants, modules):
    # STORE owns the boot site only when a registered native Part client is selected.
    return tuple(p for p in participants if p[0] in modules
                 and (p[0] != "STORE" or _STORE_PARTS["layout"](modules)[0]))


def _pb_page_present(modules):
    skip = CLIENT_MACHINES if "MACHINES" in modules else ()
    return tuple(p for p in _present(PB_PAGE, modules) if p[0] not in skip)


def bridged(modules) -> tuple[str, ...]:
    """The bridges a selection of module keys needs: those with two or more
    participants in it (paste_guard: OCTA303, WAVE CF or SAWWW, even alone,
    or a MACHINES client with a limit or an `admit` hook; machine_ui: any one machine;
    setup_edit: any one machine that is not a MACHINES client)."""
    mc_rows = len(machines(modules)) >= 2
    out = []
    for b, parts in BRIDGES.items():
        if b == "scope_tuner":
            ok = set(SCOPE_TUNER) <= set(modules)
        elif b == "paste_guard":
            ok = any(k in modules for k in PASTE_GUARD_ON) or bool(machine_admits(modules))
        elif b == "machine_ui":
            ok = len(_present(parts, modules)) >= 1
        elif b == "machine_rows":
            ok = mc_rows
        elif b == "setup_edit":
            ok = bool(machines(modules))        # beside MACHINES, its own editor does the same
        elif b == "flex_render":
            ok = len(_present(parts, modules)) >= 2 and (not mc_rows or any(k in modules for k in FLEX_RENDER_EXTRA))
        elif b == "retrig":
            ok = not mc_rows and len(_present(parts, modules)) >= 2
        elif b == "pb_page":
            ok = len(_pb_page_present(modules)) >= 2 and (not mc_rows or "GRANULAR" in modules)
        else:
            ok = len(_present(parts, modules)) >= 2
        if ok:
            out.append(b)
    return tuple(out)


def _chain_inc(key, modules, bridge, parts, has_sym, next_sym):
    if bridge not in bridged(modules):
        return ""
    keys = [k for k, _s in parts]
    syms = [s for _k, s in parts]
    if key not in keys:
        return ""
    idx = keys.index(key)
    has_next = idx + 1 < len(keys)
    lines = [f".set {has_sym}, {int(has_next)}"]
    if has_next:
        lines.append(f".set {next_sym}, {syms[idx + 1]}")
    if bridge == "flex_render" and key == "USB MIDI TRACKS":
        lines.append(f".set UTM_CX_HEAD, {int('CX OSC' in modules)}")
    return "\n".join(lines) + "\n"


def flags_inc(key, modules) -> str:
    """The lines a participant's remix.inc carries: each flag 1 when that
    bridge is on and `key` is in it, else 0 (its own bytes, unchanged); a
    machine on a shared list also gets its place in the chain (machine_inc)."""
    on = bridged(modules)
    active = lambda b: (b in on and any(p[0] == key for p in (                    # noqa: E731
        _pb_page_present(modules) if b == "pb_page" else BRIDGES[b])))
    return ("".join(f".set {flag}, {int(active(b))}\n" for b, flag in FLAGS.items())
            + machine_inc(key, modules)
            + _chrom_inc(key, modules)
            + _chain_inc(key, modules, "flex_render", _present(FLEX_RENDER, modules),
                         "HK_HAS_NEXT_FLEX", "HK_NEXT_FLEX_RENDER")
            + _chain_inc(key, modules, "retrig", _present(RETRIG_CHAIN, modules),
                         "HK_HAS_NEXT_RETRIG", "HK_NEXT_RETRIG")
            + _chain_inc(key, modules, "pb_page", _pb_page_present(modules),
                         "HK_HAS_NEXT_PAGE", "HK_NEXT_PAGE"))


def _chrom_inc(key, modules):
    """chrom_pitch: the macro a participant ends its not-mine path with, a jump to the next participant's routine."""
    if "chrom_pitch" not in bridged(modules):
        return ""
    syms = [s for _k, s in _present(CHROM_PITCH, modules)]
    keys = [k for k, _s in _present(CHROM_PITCH, modules)]
    if key not in keys:
        return ""
    if keys.index(key) + 1 >= len(keys):      # the last participant: the stock lea, as plain arithmetic
        return (".macro hk_chrom_next\n    move.l %a2,%d0\n    lsl.l #2,%d0\n    add.l %a2,%d0\n"
                "    addq.l #4,%d0\n    move.l %d0,%a2\n.endm\n")
    return f".macro hk_chrom_next\n    jmp {syms[keys.index(key) + 1]}\n.endm\n"


def track_key_records(modules):
    """HOOKS's [TRACK]-layer table for a selection: [(code, press, release)],
    each handler a stock address or a participant's symbol."""
    recs = [list(r) for r in STOCK_KEYS]
    codes = {r[0] for r in STOCK_KEYS}
    owner = {}
    for key, replaces, adds, _field in _present(TRACK_KEY, modules):
        for code, press, release in replaces:
            if code not in codes:
                raise ValueError(f"HOOKS track_key: {key} replaces key 0x{code:02x}, "
                                 f"which stock's layer does not have")
            if code in owner:
                raise ValueError(f"HOOKS track_key: {key} and {owner[code]} both "
                                 f"replace key 0x{code:02x}")
            owner[code] = key
            r = next(r for r in recs if r[0] == code)
            r[1], r[2] = press, release or 0
        for code, press, release in adds:
            if code in codes or code in owner:
                raise ValueError(f"HOOKS track_key: {key} adds key 0x{code:02x}, "
                                 f"which the layer already has")
            owner[code] = key
            recs.append([code, press, release or 0])
    return [tuple(r) for r in recs]


def _handler(v):
    return f"0x{v:08x}" if isinstance(v, int) else v


_MACHINES_MANIFEST = Path(__file__).resolve().parents[1] / "machines" / "manifest.py"


def all_machine_sigs(modules):
    """Every machine signature a selection signs a track with: HOOKS' machines in row order, then
    MACHINES' clients (modules/machines CLIENTS). bridge.s exports them as mc_all_count / mc_all_sigs."""
    sigs = [MACHINE_SIGS[k] for k in machines(modules)]
    if "MACHINES" in modules:
        sigs += [c[2] for c in runpy.run_path(str(_MACHINES_MANIFEST))["present"](modules)]
    return sigs


def hooks_inc(modules, remix=None):
    """remix.inc for bridge.s: which bridges are on and their tables."""
    on = bridged(modules)
    out = [f".set hk_{b}, {int(b in on)}"
           for b in BRIDGES if b not in CODELESS]
    out.append(f".set hk_tuner_scope, {int('TUNER' in modules and 'SCOPE' in modules)}")
    out.append(f".set hk_admit_part, {int(admit_part(modules))}")
    out += [".macro hk_track_key_records"]
    if "track_key" in on:
        out += [f"    HKREC 0x{c:02x}, {_handler(p)}, {_handler(r)}"
                for c, p, r in track_key_records(modules)]
    out += [".endm", ".macro hk_status_icon_chain"]
    if "status_icon" in on:
        out += [f"    jsr {sym}" for _key, sym in _present(STATUS_ICON, modules)]
    out += [".endm"]
    for b in ("frame_tail", "frame_entry", "boot"):
        out += [f".macro hk_{b}_chain"]
        if b in on:
            parts = _present(BRIDGES[b], modules)
            out += [f"    jsr {sym}" for _key, sym in parts[:-1]]
            last = parts[-1][1]
            # boot's last participant tail-jumps to the stock call and returns
            # to the boot itself; the others' last is called like the rest
            out += [f"    jmp {last}" if b == "boot" else f"    jsr {last}"]
        out += [".endm"]
    # every machine signature in the remix, HOOKS' machines and MACHINES' clients (VARISPEED's VARI gate)
    sigs = all_machine_sigs(modules)
    out += [f".set HK_ALL_N, {len(sigs)}", ".macro hk_all_sigs"]
    out += [f"    .long 0x{int.from_bytes(sig + bytes(1), 'big'):08x}" for sig in sigs]
    out += [".endm"]
    # the admit check (paste_guard, mc_admit_part): every present machine's admit routine, then 0
    out += [".macro hk_admit_table"]
    if admit_part(modules):
        out += [f"    .long {sym}" for _key, sym in admits(modules)]
    out += [".endm"]
    # the SRC page's paste (paste_guard): the machines a page carries, and who makes the change
    out.append(f".set hk_pg_mc, {int('MACHINES' in modules)}")
    out += [".macro hk_pg_switch"]
    if "paste_guard" in on:
        out += [f"    .long 0x{int.from_bytes(sig + bytes(1), 'big'):08x}, {sym or 0}"
                for sig, sym in page_switch(modules)]
    out += [".endm"]
    # the head's type routine answers every machine's row (machine_rows' box, machine_ui's double-tap);
    # beside MACHINES, each client without a pool of its own asks its own type routine for <prefix>_mc_row
    out += [".macro hk_mc_type"]
    if "machine_rows" in on:
        out += [f"    jsr {MACHINES[machines(modules)[0]]['TYPE']}"]
    elif "machine_ui" in on:
        out += [f"    jsr {sym}" for _k, sym in _present(MACHINE_UI, modules)]
        out += [f"    jsr {sym}" for k, sym in MU_CLIENT_TYPES.items() if k in modules]
    out += [".endm"]
    if "setup_edit" in on:
        out += [f".set hk_se_head, {dict(SETUP_EDIT)[machines(modules)[0]]}"]
    # machine_ui's tab letters: each present machine's signature (three bytes, then 0), its glyph's columns
    out += [".macro hk_mu_glyphs"]
    if "machine_ui" in on:
        glyph_keys = list(machines(modules))
        if "MACHINES" in modules:
            glyph_keys += [k for k in ("DRUMMER", "ANALOG BD", "OCTA303", "WAVE CF", "SAWWW", "BLACKPYRAMIDS_303")
                           if k in modules and k not in glyph_keys]
        for k in glyph_keys:
            c = MACHINE_GLYPHS[k]
            out += [f"    HKGLYPH 0x{int.from_bytes(ALL_GLYPH_SIGS[k] + bytes(1), 'big'):08x}, "
                    f"0x{c[0]:x}0000000, 0x{c[1]:x}0000000, 0x{c[2]:x}0000000"]
    out += [".endm"]
    return "\n".join(out) + "\n"


UNIT = Linked("hooks", os.path.join(_HERE, "bridge.s"), dram=True, include=hooks_inc)

# Participants' routines placed in ROM caves, not the platform runtime: the
# runtime's link reaches them through the unit's defsyms, which the build
# resolves from the ROM units' exports (build_bus._defs_for). verify_hooks
# checks this list against each participant's Linked.dram.
ROM_ROUTINES = {"tr_frame", "tr_frame_end", "tr_dsp_done", "store_part_resident_activate"}


def _unit(modules):
    """HOOKS's unit for a selection, naming each ROM-placed routine it calls."""
    used = {sym for b in bridged(modules) if b in FLAGS and b not in CODELESS
            for _k, sym in _present(BRIDGES[b], modules)}
    defs = tuple((s, 0) for s in sorted(used & ROM_ROUTINES))
    return Linked("hooks", UNIT.source, dram=True, include=hooks_inc, defsyms=defs)


def select(modules):
    """Only the bridges this selection needs enter the bound module: its
    unit, its claims and its overrides of the participants' claims."""
    on = bridged(modules)
    detours, refs, overrides, pokes = [], [], [], []
    if "track_key" in on:
        refs.append(SymbolRef(KEYS_FIELD, KEYS_STOCK, "hooks", "hk_track_keys",
                              "[TRACK]-held key layer: stock's records with each "
                              "participant's replacements and added keys"))
        overrides += [Override(KEYS_FIELD, key)
                      for key, _r, _a, field in _present(TRACK_KEY, modules) if field]
    if "status_icon" in on:
        detours.append(Detour(ICON_SITE, ICON_STOCK, "hooks", "hk_status_icon",
                              "track status icons: each participant's state fold, in order",
                              kind="jsr"))
        overrides += [Override(ICON_SITE, key) for key, _sym in _present(STATUS_ICON, modules)]
    if "scope_tuner" in on:
        has_tuner = "TUNER" in modules
        detours.extend((
            Detour(0x40059EF0, H("4ab9460d16a0"), "hooks", "hk_scope_tuner_tempo",
                   "TEMPO: DOWN opens SCOPE, UP opens TUNER" if has_tuner else
                   "TEMPO: DOWN opens SCOPE, else stock"),
            Detour(0x4000D99A, H("23c180004800"), "hooks", "hk_scope_tuner_frame",
                   "frame tail: SCOPE capture, then TUNER capture" if has_tuner else
                   "frame tail: SCOPE capture"),
            Detour(0x40056C72, H("4879460d1664"), "hooks", "hk_scope_tuner_tick",
                   "UI loop: SCOPE draw, then TUNER analyse and draw" if has_tuner else
                   "UI loop: SCOPE draw"),
        ))
        overrides.extend(Override(site, key) for site in
                         (0x40059EF0, 0x4000D99A, 0x40056C72)
                         for key in SCOPE_TUNER)
    for b, site, stock, sym, kind, pad, note in (
            ("frame_tail", TAIL_SITE, TAIL_STOCK, "hk_frame_tail", "jmp", 10,
             "the frame interrupt's epilogue: each participant, then the epilogue once"),
            ("frame_entry", ENTRY_SITE, ENTRY_STOCK, "hk_frame_entry", "jmp", 8,
             "the frame interrupt's entry: the prologue once, then each participant"),
            ("boot", BOOT_SITE, BOOT_STOCK, "hk_boot", "jsr", None,
             "the boot after the DSP upload: each participant, the last into the stock call")):
        if b in on:
            detours.append(Detour(site, stock, "hooks", sym, note, kind=kind, pad_to=pad))
            overrides += [Override(site, key) for key, _sym in _present(BRIDGES[b], modules)]
    if "chrom_pitch" in on:
        # the first participant's detour stays (OCTA303's, else WAVE CF's) and hands on down the list
        overrides += [Override(PITCH_SITE, key) for key, _sym in _present(CHROM_PITCH, modules)[1:]]
    if "rec_gate" in on:
        overrides.append(Override(REC_GATE_SITE, "REC_TRIG_MUTE"))  # FREE LOOP's detour stays
    if "ui_tick" in on:
        overrides.append(Override(UI_TICK_SITE, "RELOAD_FROM_PROJECT"))  # FREE LOOP's detour stays
    if "stop_kill" in on:
        overrides.append(Override(STOP_KILL_SITE, "MODULATION"))  # ATOMIZER's detour stays
    if "flex_render" in on:
        overrides += [Override(MC_KIND_FLEX, key) for key, _sym in _present(FLEX_RENDER, modules)[1:]]
        if "USB MIDI TRACKS" in modules and "CX OSC" in modules:
            overrides.append(Override(KIND_STATIC_SITE, "CX OSC"))
    if "retrig" in on:
        overrides += [Override(MC_RETRIG_SITE, key) for key, _sym in _present(RETRIG_CHAIN, modules)[1:]]
    if "pb_page" in on:
        overrides += [Override(MC_PAGE_SITE, key) for key, _sym in _pb_page_present(modules)[1:]]
    if "chromatic" in on:
        for site, stock, sym in CHROMATIC_SITES:
            detours.append(Detour(site, stock, "hooks", sym,
                                  "CHROMATIC: a BLACKPYRAMIDS track its own, another SCALE QUANTIZER's",
                                  kind="jmp", pad_to=8))
            overrides += [Override(site, key) for key, _s in _present(CHROMATIC, modules)]
    if "machine_rows" in on:
        for site, stock, sym, pad in MC_DRAW:
            detours.append(Detour(site, stock, "hooks", sym,
                                  "the machine list scrolls: row top + d2 on screen row d2",
                                  kind="jmp", pad_to=pad))
        pokes += mc_pokes(len(machines(modules)))
        overrides += _mc_overrides(modules, on)
    if "paste_guard" in on:
        for site, stock, sym in PG_SITES:
            detours.append(Detour(site, stock, "hooks", sym,
                                  "copy / paste and undo: every machine admits each signed track stored",
                                  kind="jmp", pad_to=len(stock)))
        if "CX OSC" in modules:
            overrides += [Override(site, "CX OSC") for site, _s, y in PG_SITES
                          if y not in ("hk_pg_copy", "hk_pg_undo_clear", "hk_pg_undo_paste")]
    if "machine_ui" in on:
        detours += [Detour(*MU_GLYPH, "hooks", "hk_mu_glyph",
                           "the tab letter: a machine track its machine's, not FLEX's F", kind="jmp", pad_to=16),
                    Detour(*MU_LEVEL, "hooks", "hk_mu_level",
                           "[TRACK] double-tap: a machine track opens the machine list", kind="jmp", pad_to=6)]
        overrides += [Override(site, k) for k in MU_CLIENT_TYPES if k in modules for site in (MU_GLYPH[0], MU_LEVEL[0])]
    if "setup_edit" in on:
        detours.append(Detour(*SE_SITE, "hooks", "hk_setup_edit6",
                              "SRC SETUP's knobs edit an added machine only on its own track", kind="jmp", pad_to=8))
        overrides += [Override(SE_SITE[0], k) for k in machines(modules)]
    coded = [b for b in on if b not in CODELESS]
    return {"linked": (_unit(modules),) if coded else (), "detours": tuple(detours),
            "symbol_refs": tuple(refs), "overrides": tuple(overrides), "pokes": tuple(pokes)}


# The unbound declaration carries every bridge, so the matrix and the
# remixer see HOOKS as the bridge that joins each pair (index.py, app.py);
# ledger.check and registry.bound apply select() to any real selection.
_ALL = select({p[0] for parts in BRIDGES.values() for p in parts} | set(_STORE_PARTS["PART_CLIENTS"]))

MODULE = Module(
    name="hooks",
    key="HOOKS",
    kind=Kind.CF_PATCH,
    category=Category.SETTINGS, author="Sam Banks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="verify_hooks",
        note="verify_hooks: the bridged tables and chains under Unicorn, and each bridged image's sites"),),
    doc="Platform: owns a stock site two selected modules both claim, and calls each one's routine there.",
    linked=_ALL["linked"], detours=_ALL["detours"], symbol_refs=_ALL["symbol_refs"],
    overrides=_ALL["overrides"], pokes=_ALL["pokes"],
    select=select,
    gates=(Gate("tools/verify/verify_hooks.py", once=True, venv=True),),
)
