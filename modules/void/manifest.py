"""VOID -- scrape: noise or input × audio-rate LFO, then body + drive.

MODE=SCRAPE (Idea A) with one-sample FDBK through DRV (FEED start). Stages:
noise → HPF/COLR → FDBK+DRV → AM → WID → BAL vs dry. r7 $40..$4f stays
reserved for a longer FEED delay / MODE=VOID later.
"""
import math as _m

from remix.schema import (BusRole, Category, Claims, Detour, DspHook, DspRange, DspSection, Formatter, Gate, Harness, ModeView, NameSelect,
                          Kind, Linked, MenuEntry, Module, Param, Evidence, Level, YBase)

_FS = 44100.0
_P = Formatter.PLAIN
_S = Formatter.STEPPED
_BLANK = Param(b"", 0)
_UI = "void_ui"
_ICON = lambda symbol: dict(formatter_word=0, widget_word=(_UI, symbol), word_12a=0)


def _q(v: float) -> int:
    return round(v * (1 << 23)) & 0xFFFFFF


def _rate_inc(k: int) -> int:
    """Phase step for RATE k: 2 Hz .. 200 Hz exponential.

    The first taper (20 Hz .. 8 kHz) packed the useful scrape into ~0..22;
    this puts that region across most of the travel. WarpFold / LOFI2:
    one cycle is 2.0 in Q23, so step = 2·f/fs.
    """
    f = 2.0 * (100.0) ** (k / 127.0)
    return _q(2.0 * f / _FS)


def _onepole(f: float) -> int:
    return _q(1.0 - _m.exp(-2.0 * _m.pi * f / _FS))


# P table, 387 words, read through the ptable literal:
#   +0    RATE   phase step for RATE = 0..128 (entry 128 = neighbour of 127)
#   +129  HPF    one-pole coef; knob 0 forced to 0 (bypass) in the block decode
#   +258  COLOR  one-pole LP coef; knob 127 forced to ~1 (open) in the block decode
RATE = tuple(_rate_inc(min(k, 127)) for k in range(129))
HPF = tuple(_onepole(20.0 * (400.0) ** (k / 127.0)) for k in range(129))  # 20 Hz .. 8 kHz
COLOR = tuple(_onepole(30.0 * (16000.0 / 30.0) ** (k / 127.0)) for k in range(129))  # 30 Hz .. 16 kHz
ATTACK = tuple(0x7fffff if k == 0 else _q(1.0 - _m.exp(-1.0 / (_FS * .0001 * 1000.0 ** (k / 127.0)))) for k in range(129))
RELEASE = tuple(0x7fffff if k == 0 else _q(1.0 - _m.exp(-1.0 / (_FS * .001 * 1000.0 ** (k / 127.0)))) for k in range(129))

FX2_ID = 0x0f


def id_inc(modules, remix):
    """VOID's assigned id in this remix (`registry.assign_ids`), for void_mute.s."""
    i = modules["VOID"].menu.fx2_id
    return f"        .equ    VOID_ID, 0x{i:02x}\n"


MODULE = Module(
    name="void",
    key="VOID",
    kind=Kind.HYBRID,
    category=Category.TRACK,
    author="ilia-murzinov",
    author_url="https://github.com/ilia-murzinov",
    evidence=(
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", date="2026-11-20",
                 note="Earlier VOID version: SRC=TRCK with KEYBUS track selection; MKII tip 2026-11-20"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 87.RMX",
                 date="2026-11-30", commit="df97c340",
                 note="Earlier VOID version: LFO/TRCK, ATK/REL/MODE labels, and OTFX mute cut on MKII"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="VOID 90.RMX",
                 date="2026-12-01", commit="65e23638",
                 note="Earlier VOID version: id 0x0f, COMB on menu, LFO/TRCK and OTFX mute on MKII"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM85.bin",
                 date="2026-12-01",
                 note="VOID from PR 1324 tip 311edb97 plus AB/CD, EXT, and no KEYBUS; Ilia reported all works"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM87.bin",
                 date="2026-12-01",
                 note="Ilia confirmed BUILD 87 with SRC=LFO/TRCK/AB/CD, EXT, and MODE label on MKII; all works"),
        Evidence(Level.UNIT, unit="MKII", who="ilia-murzinov", image="OCTATRACK_OCTABAM12.bin",
                 date="2026-12-01", commit="1ffa36dd",
                 note="Tip isolate-EXT + BAL0 noise bypass with octabam CORE; Ilia: fixed and tested on MKII"),
    ),
    doc="Noise texture: blends track or AB/CD input with noise shaped by an LFO or input level, with drive, feedback and stereo width.",
    menu=MenuEntry(
        # 0x0f: non-stock pool slot (SPECTRUM is the only other claimant). Not 0x1f
        # (LOFI2). COMB FILTER may stay on the menu.
        fx2_id=FX2_ID,
        donor_desc=0x400d58b8,  # DARK REV page layout (12 knobs)
        abbr=b"VOID",
        fullname=b"VOID",
        build_tag=False,
    ),
    params=(
        # ---- page 1 --------------------------------------------------------
        Param(b"BAL", 0, 128, active=True, formatter=_P,
              doc="dry to noise: 0 is exact dry, 127 pure noise; AM, DRV and FDBK act on the noise only"),
        Param(b"REL", 72, 128, active=True, formatter=_P,
              doc="LFO rate; release time when SRC is TRCK (0 follows each sample)"),
        Param(b"COLR", 64, 128, active=True, formatter=_P,
              doc="low-pass on the noise, after the HPF; 127 is open; the dry is untouched"),
        Param(b"HPF", 0, 128, active=True, **_ICON("wid_void_hpf"),
              doc="high-pass on the noise, before COLR; 0 bypasses; the dry is untouched"),
        Param(b"DRV", 0, 128, active=True, formatter=_P,
              doc="soft-clip on the noise only (before BAL); 0 bypasses"),
        Param(b"FDBK", 0, 128, active=True, **_ICON("wid_void_fdbk"),
              doc="one-sample AC feedback on the noise only; 0 is off"),
        # ---- page 2 --------------------------------------------------------
        # Top: MODE · WID ; bottom: SRC EXT · . (AM depth is always full)
        # MODE=$c; WID=$d + SRC companion; EXT=$e.
        Param(b"MODE", 0, 3, active=True, formatter=_S,
              labels=("1", "2", "3"),
              doc="LFO wave shape or track-envelope curve"),
        Param(b"ATK", 0, 128, active=True, formatter=_P,
              doc="attack time on the input envelope when SRC is TRCK, AB or CD; 0 is instant"),
        Param(b"WID", 0, 128, active=True, formatter=_P,
              doc="noise stereo width; 0 is mono; the side shares HPF, COLR and DRV"),
        Param(b"SRC", 0, 4, active=True, formatter=_S,
              labels=("LFO", "TRCK", "AB", "CD"),
              doc="AM source: LFO, this track (TRCK), or external AB/CD level"),
        Param(b"EXT", 0, 128, active=True, formatter=_P,
              doc="blend track audio with selected AB/CD input before BAL; 0 track, 127 external"),
        _BLANK,
    ),
    claims=Claims(dsp_ranges=(DspRange("x", 0x37f70, 3, "physical input AB/CD levels and bank for VOID"),
                                     DspRange("x", 0x37e80, 128, "physical input CDAB stereo blocks for VOID"))),
    dsp=DspSection(
        asm="modules/void/void.asm",
        hooks=(DspHook({"A": 0x2d5}, (0x60f000, 0x000206), "vdi_tap",
                       "core A input ring: publish AB/CD block peaks for VOID"),),
        ptable=RATE + HPF + COLOR + ATTACK + RELEASE,
        # After RESONATOR (17), before LOAD METER (21) on personal cx stacks.
        priority=19,
        bus_role=BusRole.NONE,
        ybase=YBase.NEVER,
    ),
    linked=(Linked("void_mute", "modules/void/void_mute.s", cpu="5475", dram=True, include=id_inc),
            Linked(_UI, "modules/void/ui.s", cpu="5475", dram=True)),
    detours=(Detour(0x40004DCC, bytes.fromhex("4a3980000037"), "void_mute", "void_mute_back",
                    "restore stock post-FX mute cut for tracks carrying VOID"),),
    harness=Harness(layout_char="M", is_server=False),  # B = MULTIBCOMP; W = RESONATOR; V = DARK
    name_selects=(NameSelect(9, (
        ModeView(0, names={1: b"RATE", 6: b"MODE"}),
        ModeView(1, names={1: b"REL", 6: b"MODE"}),
    )),),
    gates=(Gate("tools/verify/verify_void.py", remix_arg=False),
           Gate("tools/verify/verify_void_stockcut.py", remix_arg=False,
                venv=True, stage="image"),
           Gate("tools/verify/verify_void_stockcut_playback.py", remix_arg=False,
                venv=True, stage="image"),
           Gate("tools/verify/verify_void_reson_stack.py", remix_arg=True)),
    dear={"BAL": 127, "REL": 127, "MODE": 2, "DRV": 127,
          "FDBK": 100, "COLR": 0, "HPF": 127, "WID": 64},
)
