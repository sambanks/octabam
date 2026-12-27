"""MICROTUNING -- microtonal and psychoacoustic pitch tables for audio tracks, chosen live in BRAIN > SETTINGS.

Stock OS 1.40C converts each audio track's 16-bit PTCH parameter word
(0x0400..0x7c00 for -12.0..+12.0 semitones, 0x4000 neutral, 5 raw steps per
semitone plus 8-bit LFO and scene-morph fractions) into a Q26 playback
increment (0x04000000 = 1.0x, stored at state +36) inside the sample voice
builder 0x40004008 (0x4000409e..0x40004104, table 0x400aa294), and converts
the rounded raw PTCH byte into a Q14 reciprocal (0x4000 = 1.0, table
0x400aad08) inside the granular timestretcher 0x40007960 (forward 0x400081de,
reverse 0x400089b6).

Because SYNTH MACHINE and CX OSC also read 0x400aa294 directly with their own
2:1 octave-folding helper, MICROTUNING leaves both stock ROM tables untouched
and detours the three 6-byte table-address loads in the sample renderer:
  * 0x400040b2 `lea 0x400aa294,%a1` (43f9 400a a294) -> mt_pitch_hook (jmp)
  * 0x400081de `lea 0x400aad08,%a5` (4bf9 400a ad08) -> mt_tstr_fwd   (jsr)
  * 0x400089b6 `lea 0x400aad08,%a0` (41f9 400a ad08) -> mt_tstr_rev   (jsr)

It also exports the C-ABI DRAM runtime service `uint32_t mt_lookup_q26(uint32_t ptch_u16)`
(0x4000 -> 0x04000000 = 1.0x, preserving %d2-%d7/%a2-%a6 and %macsr/%acc0/%accext01),
folding stock 0x400aa294 bit-for-bit when TUNE == 0 and interpolating the active
(TUNE, ROOT) Q26 table when TUNE in 1..7 so other ColdFire engines can query the
live tuning directly.

When TUNE is 12-TET (default 0), all three hooks take the stock table path
bit-for-bit. When an active tuning is chosen in PROJ > BRAIN > SETTINGS,
mt_pitch_hook interpolates the precomputed (TUNE, ROOT) Q26 table across the
full -12..+12 semitone span (no 2:1 octave-split assumption, so non-octave
scales such as Bohlen-Pierce and Carlos Alpha play continuously across 0 st)
and hands %acc0 (with %d6 = 0) back to 0x400040d6 so stock RATE scaling and
VARISPEED's 0x40004100 hook compose on top without collision. Increments are
clamped to the hardware 2.0x ceiling (0x08000000, 336-byte per-track DSP eDMA
voice slot). Because the frame loop passes the recompute flag 0x10 every frame
(0x4000d518), TUNE and ROOT changes in BRAIN > SETTINGS retune sustaining audio
voices immediately on the next audio frame.
"""

import math
import os
import pathlib
import sys

from remix.schema import (Apply, Category, Detour, Evidence, Gate, Kind, Level, Linked, Module,
                          Option, Scope, Setting, Store)

H = bytes.fromhex
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))

STORE_ID = "octabam.microtuning"

PITCH_SITE = 0x400040B2
LEA_PITCH_TAB = H("43f9400aa294")        # lea 0x400aa294,%a1

TSTR_FWD_SITE = 0x400081DE
LEA_RECIP_A5 = H("4bf9400aad08")         # lea 0x400aad08,%a5

TSTR_REV_SITE = 0x400089B6
LEA_RECIP_A0 = H("41f9400aad08")         # lea 0x400aad08,%a0

Q26_ONE = 0x04000000
Q26_MAX = 0x08000000                     # 2.0x hardware per-track voice eDMA ceiling
Q14_ONE = 0x4000
RAW_ENTRIES = 130                        # raw indices 0..129 (clamped outside 4..124 as stock)

ROOT_LABELS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# 12-degree octave-repeating rational scales (R[0] = 1/1 .. R[12] = 2/1).
RATIONAL_OCTAVE_SCALES = {
    "5-LIM JI": (
        1 / 1, 16 / 15, 9 / 8, 6 / 5, 5 / 4, 4 / 3,
        45 / 32, 3 / 2, 8 / 5, 5 / 3, 9 / 5, 15 / 8, 2 / 1,
    ),
    "7-LIM HARM": (
        1 / 1, 15 / 14, 9 / 8, 7 / 6, 5 / 4, 4 / 3,
        7 / 5, 3 / 2, 8 / 5, 5 / 3, 7 / 4, 15 / 8, 2 / 1,
    ),
    "PYTHAG": (
        1 / 1, 256 / 243, 9 / 8, 32 / 27, 81 / 64, 4 / 3,
        729 / 512, 3 / 2, 128 / 81, 27 / 16, 16 / 9, 243 / 128, 2 / 1,
    ),
    # Al-Farabi / Zalzal rational Maqam Rast: neutral third 11/9 (~347.4c) and
    # neutral seventh 11/6 (~1049.4c = 3/2 * 11/9) on Ionian degrees 4 and 11.
    "MAQAM RAST": (
        1 / 1, 16 / 15, 9 / 8, 6 / 5, 11 / 9, 4 / 3,
        45 / 32, 3 / 2, 8 / 5, 27 / 16, 16 / 9, 11 / 6, 2 / 1,
    ),
    # Al-Farabi / Zalzal rational Maqam Bayati: three-quarter-tone second 12/11
    # (~150.6c, 12/11 * 11/9 = 4/3) on degree 2 and Huseyni neutral sixth 18/11
    # (~852.6c = 3/2 * 12/11) on degree 9.
    "MAQAM BAYT": (
        1 / 1, 16 / 15, 12 / 11, 6 / 5, 5 / 4, 4 / 3,
        45 / 32, 3 / 2, 8 / 5, 18 / 11, 16 / 9, 15 / 8, 2 / 1,
    ),
}

TUNE_LABELS = (
    "12-TET",
    "5-LIM JI",
    "7-LIM HARM",
    "PYTHAG",
    "MAQAM RAST",
    "MAQAM BAYT",
    "BOHLEN-PRC",
    "CARLOS ALP",
)

ACTIVE_TUNES = TUNE_LABELS[1:]


def tuning_ratio(tune_name: str, semitones: float, root: int = 0) -> float:
    """Unclamped playback frequency ratio at `semitones` (-12.0..+12.0, 0.0 =
    raw 64) for `tune_name` and `root` (0..11 = C..B).

    At root r, the root pitch s = r is anchored to its 12-TET reference
    2^(r/12), and intervals u = s - r around it follow the chosen tuning law.
    """
    if tune_name == "12-TET":
        return 2.0 ** (semitones / 12.0)
    u = semitones - root
    if tune_name in RATIONAL_OCTAVE_SCALES:
        ratios = RATIONAL_OCTAVE_SCALES[tune_name]
        k0 = math.floor(u)
        frac = u - k0
        q0, m0 = divmod(k0, 12)
        r0 = (2.0 ** q0) * ratios[m0]
        if abs(frac) < 1e-12:
            f0 = r0
        else:
            q1, m1 = divmod(k0 + 1, 12)
            r1 = (2.0 ** q1) * ratios[m1]
            f0 = (r0 ** (1.0 - frac)) * (r1 ** frac)
    elif tune_name == "BOHLEN-PRC":
        # 3:1 tritave divided into 13 equal steps (~146.304 cents/step).
        if abs(u) < 1e-12:
            f0 = 1.0
        elif abs(u - 13.0) < 1e-12:
            f0 = 3.0
        elif abs(u + 13.0) < 1e-12:
            f0 = 1.0 / 3.0
        else:
            f0 = 3.0 ** (u / 13.0)
    elif tune_name == "CARLOS ALP":
        # Wendy Carlos Alpha: 9 equal steps per pure 3:2 fifth (~77.995 cents/step).
        if abs(u) < 1e-12:
            f0 = 1.0
        elif abs(u - 9.0) < 1e-12:
            f0 = 1.5
        elif abs(u + 9.0) < 1e-12:
            f0 = 2.0 / 3.0
        else:
            f0 = 1.5 ** (u / 9.0)
    else:
        raise KeyError(f"unknown tuning {tune_name!r}")
    return f0 if root == 0 else f0 * (2.0 ** (root / 12.0))


def pitch_table(tune_name: str, root: int = 0) -> list[int]:
    """130 Q26 playback increments for raw PTCH steps 0..129, clamped outside
    4..124 (-12.0..+12.0 st) and capped at the 2.0x hardware ceiling 0x08000000."""
    out = []
    for raw in range(RAW_ENTRIES):
        clamped = min(124, max(4, raw))
        st = (clamped - 64) / 5.0
        r = tuning_ratio(tune_name, st, root)
        q26 = min(Q26_MAX, max(1, round(r * Q26_ONE)))
        out.append(q26)
    return out


def recip_table(tune_name: str, root: int = 0) -> list[int]:
    """130 Q14 reciprocal shorts (round(0x4000 / effective_ratio)) for the
    granular timestretcher's rate blocks at 0x400081de and 0x400089b6."""
    pt = pitch_table(tune_name, root)
    return [min(0xFFFF, max(1, round(Q14_ONE * Q26_ONE / q26))) for q26 in pt]


def tuning_inc(modules, remix):
    """remix.inc: get_tune, get_root, and the precomputed Q26 + Q14 tables."""
    from remix import schema
    sys.path.insert(0, str(pathlib.Path(schema.__file__).resolve().parents[1]))
    from remix import brain
    mods = modules if isinstance(modules, dict) else {}
    out = [
        "| remix.inc -- MICROTUNING (modules/microtuning/manifest.py)",
        brain.read_macro(remix, mods, STORE_ID, "TUNE", "get_tune").rstrip("\n"),
        brain.read_macro(remix, mods, STORE_ID, "ROOT", "get_root").rstrip("\n"),
        f"        .set    mt_tune_n, {len(ACTIVE_TUNES)}",
        f"        .set    mt_pitch_stride, {RAW_ENTRIES * 4}",
        f"        .set    mt_recip_stride, {RAW_ENTRIES * 2}",
        "        .section .rodata",
        "        .balign 4",
        "mt_pitch_tables:",
    ]
    for tune in ACTIVE_TUNES:
        for r_idx, r_name in enumerate(ROOT_LABELS):
            pt = pitch_table(tune, r_idx)
            out.append(f"| {tune} @ {r_name}")
            for i in range(0, RAW_ENTRIES, 10):
                out.append("        .long   " + ", ".join(f"0x{v:08x}" for v in pt[i:i + 10]))
    out.append("        .balign 4")
    out.append("mt_recip_tables:")
    for tune in ACTIVE_TUNES:
        for r_idx, r_name in enumerate(ROOT_LABELS):
            rt = recip_table(tune, r_idx)
            out.append(f"| recip {tune} @ {r_name}")
            for i in range(0, RAW_ENTRIES, 13):
                out.append("        .short  " + ", ".join(f"0x{v:04x}" for v in rt[i:i + 13]))
    out.append("        .text")
    return "\n".join(out) + "\n"


MODULE = Module(
    name="microtuning",
    key="MICROTUNING",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    doc=("Microtonal and psychoacoustic pitch tables for audio tracks (STATIC, FLEX, PICKUP), "
         "chosen live in BRAIN > SETTINGS: 12-TET (stock), 5-LIM JI, 7-LIM HARM, PYTHAG, "
         "MAQAM RAST, MAQAM BAYT, BOHLEN-PRC (13-step 3:1 tritave) and CARLOS ALP (~78c non-octave), "
         "with ROOT C..B."),
    evidence=(Evidence(
        Level.EMULATOR,
        ref="verify_microtuning",
        note="tools/verify/verify_microtuning.py: Unicorn 12-TET bit-identity + 84 (TUNE, ROOT) Q26/Q14 "
             "contracts, BRAIN > SETTINGS menu persistence, and ot_emu rendered WAV sub-cent pitch ratios",
    ),),
    linked=(
        Linked("microtuning", os.path.join(_HERE, "microtuning.s"), dram=True, include=tuning_inc),
    ),
    detours=(
        Detour(PITCH_SITE, LEA_PITCH_TAB, "microtuning", "mt_pitch_hook",
               "sample playback increment builder: microtonal Q26 pitch table lookup",
               kind="jmp"),
        Detour(TSTR_FWD_SITE, LEA_RECIP_A5, "microtuning", "mt_tstr_fwd",
               "timestretch forward rate block: microtonal Q14 reciprocal table",
               kind="jsr"),
        Detour(TSTR_REV_SITE, LEA_RECIP_A0, "microtuning", "mt_tstr_rev",
               "timestretch reverse rate block: microtonal Q14 reciprocal table",
               kind="jsr"),
    ),
    gates=(Gate("tools/verify/verify_microtuning.py", stage="image", venv=True),),
    store=Store(STORE_ID),
    settings=(
        Setting(
            1, "TUNE", Option(*TUNE_LABELS), default="12-TET",
            scope=Scope.CARD, apply=Apply.LIVE,
            doc="audio-track pitch tuning: 12-TET is stock; 5-LIM JI is 5-limit Just Intonation; "
                "7-LIM HARM is strict 7-limit harmonic ratios (15/14, 7/6, 7/5, 7/4); "
                "PYTHAG is a 3:2 pure-fifths chain; MAQAM RAST and MAQAM BAYT provide Zalzalian "
                "neutral intervals (~350c and ~150c); BOHLEN-PRC divides the 3:1 tritave into "
                "13 equal steps; CARLOS ALP steps ~78.0 cents (9 steps per 3:2 fifth)",
        ),
        Setting(
            2, "ROOT", Option(*ROOT_LABELS), default="C",
            scope=Scope.CARD, apply=Apply.LIVE,
            doc="reference root pitch class (C..B) around which active microtonal intervals are anchored",
        ),
    ),
)
