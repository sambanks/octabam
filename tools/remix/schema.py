"""What a remix module declares about itself.

A module is one contribution to the firmware: an FX2 engine, a bus client, a
ColdFire behaviour patch, or a combination. A remix is a named selection of
modules composed into one image. This file is the vocabulary both sides
speak: a manifest is the one place a module's facts are written, and the
build, the checks and the harness all read the same statement.

The schema declares what the build reads. A declared-but-unchecked claim is
worse than none, so a field exists only where a check consumes it.
"""

from __future__ import annotations

from collections.abc import Mapping
import re
import dataclasses
from dataclasses import dataclass, field
from types import MappingProxyType
from enum import Enum


class Kind(Enum):
    """What sort of contribution this is."""

    DSP_EFFECT = "dsp_effect"   # an FX2 engine: menu entry + DSP code
    DSP_CLIENT = "dsp_client"   # DSP code + menu entry, but serves no bus
    CF_PATCH = "cf_patch"       # ColdFire behaviour only, no DSP code
    HYBRID = "hybrid"           # both, e.g. an engine plus a display cave
    STOCK = "stock"             # a STOCK FX2 effect kept in the chooser: no
                                # code, no clone, no words -- its descriptor
                                # and dispatch are already in the image; its
                                # params are read FROM that descriptor for the
                                # remixer and harness, never written back
                                # (tools/remix/stock.py is the whole list)


class Category(Enum):
    """Where a module sits in the module table, the index and the remixer's
    AVAILABLE pane. A display grouping, not a placement class: rig.category()
    derives the placement role (server / insert / mod / system) from the
    declaration and decides track ranges; this says what the module is FOR."""

    BUS = "bus"                 # the aux bus and its plumbing
    TRACK = "track"             # an effect on a track: stations, inserts, replacements
    MACHINES = "machines"       # machines and the sequencer
    PARTS = "parts"             # Parts, Kits and scenes, and the bridges between them
    MIDI_USB = "midi-usb"       # MIDI and USB
    FIXES = "fixes"             # a fix to stock behaviour
    SETTINGS = "settings"       # the settings store and what it carries
    UTILITIES = "utilities"     # project, recording and naming conveniences
    REFERENCE = "reference"     # the canaries
    STOCK = "stock"             # a stock effect kept in the chooser


CATEGORY_TITLE = {
    Category.BUS: "Effects: the bus",
    Category.TRACK: "Effects: on a track",
    Category.MACHINES: "Machines and the sequencer",
    Category.PARTS: "Parts, Kits and scenes",
    Category.MIDI_USB: "MIDI and USB",
    Category.FIXES: "Fixes",
    Category.SETTINGS: "Settings",
    Category.UTILITIES: "Utilities",
    Category.REFERENCE: "Reference",
    Category.STOCK: "Stock effects",
}


class Level(Enum):
    """How far a module or a remix has been proven, lowest first. A later
    member is stronger evidence: `Level.UNIT.rank > Level.RENDER.rank`."""

    BUILD = "build"                     # assembles and links
    EMULATOR = "emulator"               # boots, or a gate passes, under the port or dsp_host; `ref` names the gate
    RENDER = "render"                   # audio heard or measured in a local render, never flashed
    UNIT = "unit"                       # ran on a unit
    UNIT_MEASURED = "unit-measured"     # a number was read off a unit

    @property
    def rank(self) -> int:
        return list(type(self)).index(self)


LEVEL_TEXT = {Level.BUILD: "builds", Level.EMULATOR: "emulator", Level.RENDER: "local render",
              Level.UNIT: "on a unit", Level.UNIT_MEASURED: "measured on a unit"}


@dataclass(frozen=True)
class Evidence:
    """One proof of a module or a remix. The module table, the remix index
    and the DSP form gate read these; nothing else records a proof level.

    `unit` is "MKI" or "MKII"; `who` a GitHub handle or a name; `image` the
    image or BUILD tag that ran; `date` ISO (YYYY-MM-DD); `ref` a gate, a PR
    or an issue; `commit` the tree that was proven. tools/build/evidence.py
    reports a module whose sources changed after `commit` (or after `date`
    when no commit is recorded). `note` holds what the fields cannot."""

    level: Level
    unit: str = ""
    who: str = ""
    image: str = ""
    date: str = ""
    ref: str = ""
    commit: str = ""
    note: str = ""

    def __post_init__(self):
        if self.unit not in ("", "MKI", "MKII"):
            raise ValueError(f"Evidence.unit {self.unit!r}: MKI or MKII")
        if self.date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.date):
            raise ValueError(f"Evidence.date {self.date!r}: YYYY-MM-DD")
        if self.unit and self.level.rank < Level.UNIT.rank:
            raise ValueError(f"Evidence names a unit at level {self.level.name}")

    def text(self) -> str:
        """`on a unit (MKII, sambanks, OCTABAM88, 2026-09-27, #1080): note`."""
        f = ", ".join(x for x in (self.unit, self.who, self.image, self.date, self.ref) if x)
        return LEVEL_TEXT[self.level] + (f" ({f})" if f else "") + (f": {self.note}" if self.note else "")


class Proof(Enum):
    """The old vocabulary, kept so a submodule's manifest that still declares
    `proof=Proof.X, proof_note="..."` loads: Module and Remix turn the pair
    into one Evidence (from_proof). In-tree manifests declare `evidence`."""

    CHECK = "check"
    RENDER = "render"
    PORT = "port"
    HARDWARE = "hardware"


_PROOF_LEVEL = {Proof.CHECK: Level.EMULATOR, Proof.PORT: Level.EMULATOR,
                Proof.RENDER: Level.RENDER, Proof.HARDWARE: Level.UNIT}
_MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def from_proof(proof, note: str, author: str = "") -> Evidence:
    """One Evidence from an old (Proof, proof_note) pair: the unit, the image
    tag, the date and the gate are read out of the note where it names them;
    the note is kept whole."""
    level, f = _PROOF_LEVEL[proof], {}
    if level is Level.UNIT:
        m = re.search(r"\bMK(II|I)\b", note)
        if m:
            f["unit"] = "MK" + m.group(1)
        m = re.search(r"\b([A-Z][\w.]*(?: [A-Z]\w*)?)'s MKI", note)
        if m:
            f["who"] = m.group(1)
        elif re.search(r"\b(author|owner)'s MKI", note) and author:
            f["who"] = author
        m = re.search(r"\b(OCTABAM\w+)\b", note)
        if m:
            f["image"] = m.group(1)
        m = re.search(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (20\d\d)\b", note)
        if m:
            f["date"] = f"{m.group(3)}-{_MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    else:
        m = re.search(r"\b(verify_\w+)\b", note)
        if m and level is Level.EMULATOR:
            f["ref"] = m.group(1)
    return Evidence(level, note=note, **f)


def best(evidence):
    """The strongest Evidence of a tuple (the latest-declared among equals), or None."""
    out = None
    for e in evidence:
        if out is None or e.level.rank >= out.level.rank:
            out = e
    return out


STOCK_FX2_IDS = frozenset({0x04, 0x05, 0x08, 0x0c, 0x0d, 0x10, 0x11, 0x12,
                           0x13, 0x14, 0x15, 0x16, 0x18, 0x19, 0x1c})


# The id space an image is built with: 32 is stock's (the DSP dispatch tables
# and the ColdFire id tables hold 32 entries); 64 grows both (tools/build/idspace.py).
ID_SPACES = (32, 64)
FREE_FX2_IDS = tuple(i for i in range(0x04, 0x20) if i not in STOCK_FX2_IDS)
FREE_FX2_IDS_64 = tuple(i for i in range(0x04, 0x40) if i not in STOCK_FX2_IDS)


STEPPED_ONLY = (6, 7, 8, 9, 10, 11)


def machine_signature_error(sig):
    """Why `sig` cannot sign a machine's FLEX track (Part' + 0x3c + 30 * track), or "" when it can.
    Two capital letters, the first not 'P', then version 1: the shape VARISPEED's rp_bpt reads as a
    machine's track. A track BLACKPYRAMIDS_303 left holds its mark 'P' (0x50) and parked knobs there."""
    if len(sig) != 3 or not all(0x41 <= b <= 0x5A for b in sig[:2]) or sig[0] == 0x50 or sig[2] != 1:
        return f"signature {sig!r} -- two capital letters, the first not 'P', then version 1 (VARISPEED's rp_bpt)"
    return ""


class YBase(Enum):
    """When a module's `$30000` literal is rewritten to the payload's own base.

    Payload A owns 0x30000-0x37FFF of the shared window and payload B owns
    0x38000-0x3FFFF, so a module holding buffers there needs its base rewritten
    per payload. The rule is NOT the same for every module and the difference
    is load-bearing: the delay is substituted in every build, while the reverb
    is substituted only once the bus has been relocated into the shared window.

    ⚠️ The rewrite is a BLANKET string replace over the whole source, comments
    included. A module wanting a shared-window address that must NOT move to
    the other half cannot spell it `$30000`.
    """

    NEVER = "never"      # carries no such literal
    XBUS = "xbus"        # substituted only when the bus is relocated
    ALWAYS = "always"    # substituted in every build


class BusRole(Enum):
    """How the module relates to the cross-core send bus."""

    NONE = "none"
    CLIENT = "client"   # writes an accumulator (SEND)
    SERVER = "server"   # owns an accumulator and consumes it


class Formatter(Enum):
    """How the panel DRAWS a parameter -- which outranks its value count.

    A cloned descriptor inherits the donor's formatter for every slot, and
    the formatter decides how the value is rendered regardless of the count
    written beside it. That is not a subtlety: it shipped on the
    flash, where BusDelay cloned SPRING REV and three of six page-2 slots
    drew wrong -- WOW drew no knob at all (an enumerated renderer with three
    labels asked to draw 0..127), MODE drew as a bipolar balance dial reading
    -64..-60. Every field those checks knew about was correct.

    So a module states the renderer per slot rather than inheriting one by
    accident.
    """

    INHERIT = "inherit"   # leave the donor's formatter untouched
    PLAIN = "plain"       # stock numeric knob: both formatter words zero
    STEPPED = "stepped"   # enumerated selector (the CHORUS.TAPS renderer)
    WIDE_STEPPED = "wide-stepped"  # labelled select whose >5 values fill the plain dial arc
    BIPOLAR = "bipolar"   # a 0..127 knob DRAWN -64..+63 (SPRING BAL's dial: A = 0x4003c7a0, 0x12a = the signed number; 14 Sep 2026)


# Firmware-measured stack buffer ceilings (ASCII characters before the NUL
# terminator) passed as `buf` to `void fmt(char *buf, int value)` by each stock
# widget B routine (docs/firmware/PARAM_PAGES.md section 7):
#   * 7 chars (8 B buf):  0x400468e4 (20-pos icon), 0x40046ab4..0x40046f10
#                         (PLAYBACK 5..2-pos selects), 0x400477d4 (boolean)
#   * 8 chars (9 B buf):  0x40047084 / 0x40047254 (Formatter.STEPPED) /
#                         0x40047424 / 0x400475f8 (tick selects)
#   * 9 chars (10 B buf): 0x4004661c (two-line numeric bar)
#   * 15 chars (16 B buf): 0x400467a4 (numeric bar), 0x400479b4 / B=0
#                          (Formatter.WIDE_STEPPED, plain dial)
STEPPED_LABEL_MAX = 8
WIDE_STEPPED_LABEL_MAX = 15
WIDGET_LABEL_MAX = {
    0x4004661C: 9,
    0x400467A4: 15,
    0x400468E4: 7,
    0x40046AB4: 7,
    0x40046C28: 7,
    0x40046D9C: 7,
    0x40046F10: 7,
    0x40047084: 8,
    0x40047254: 8,
    0x40047424: 8,
    0x400475F8: 8,
    0x400477D4: 7,
    0x400479B4: 15,
    0: 15,
}


@dataclass(frozen=True)
class Param:
    """One of the twelve parameter slots on an effect's two pages.

    `None` means "do not write this field", which leaves the donor's value in
    place. That is a real and different thing from writing a zero. The
    exception is `active`: None keeps the donor's enable nibble only on a
    `MenuEntry(stock_dsp=True)` clone, and is written as not drawn on every
    other clone.

    Page 1 is slots 0-5 (r6+0..5). Page 2 is slots 6-11: even slots are
    delivered in the KNOB field (bits 16-23) of r6+$c/$d/$e, odd slots in the
    COMPANION field (bits 8-15) of the same word. Any slot may carry any
    count -- stock puts 5-way selects on slot 6 and 128-value knobs on 9 --
    and a MODE goes on an EVEN slot -- the proven place for the panel's own
    page-2 knob editor to reach it. Whether that editor also reaches the odd slots is unresolved
    (docs/firmware/MAINMENU.md 9e); an even slot does not depend on the answer.
    """

    name: bytes | None = None          # <=5 chars in a 6-byte NUL-terminated field; b"" blanks it
    default: int | None = None         # u8 written at P+0x5e+idx
    count: int | None = None           # value count; None leaves the donor's
    # Drawn at all (the slot's nibble in the enable bitmap). None on a
    # MenuEntry(stock_dsp=True) clone keeps the donor's nibble, link bit
    # included; everywhere else None is written as not drawn, as False is.
    active: bool | None = None
    formatter: Formatter = Formatter.INHERIT
    # Display-only, consumed by the remixer and never by the build (the
    # refhash gate proves it): one line saying what the knob DOES, and for a
    # select, what each value means. The unit's panel cannot show either, so
    # this is where a contributor answers "what is this?" once instead of in
    # a comment only readers of the manifest ever see.
    doc: str | None = None             # one line, ~70 chars, for the help row
    labels: tuple[str, ...] | None = None   # one short label per select value
    # The panel's link element: bit 1 of this slot's enable nibble draws the
    # bracket tying this knob to the one on its LEFT (stock: STRT/LEN,
    # BASE/WDTH, RATE/TSTR, SHVG/SHVF; PARAM_PAGES.md 3b). Display only --
    # the two knobs stay independent. The pair must sit in one row of three
    # (slots 0-1, 1-2, 3-4, 4-5 and the page-2 equivalents); stock never
    # links across 2-3.
    link: bool = False
    # The slot's three descriptor words written as declared, for a drawing
    # no Formatter names: P+0x0ca formatter A, P+0x0fa widget B, P+0x12a
    # (docs/firmware/PARAM_PAGES.md section 7). Each is None (the donor's
    # word), an int (a stock address or a literal; 0 included), or a
    # (unit, symbol) pair resolved like a Detour's: a Linked or CavePatch
    # label in this remix and a symbol it exports. A slot with any of the
    # three set takes no `formatter` and is checked by verify_menu against
    # these words instead of the count rule.
    formatter_word: int | tuple[str, str] | None = None
    widget_word: int | tuple[str, str] | None = None
    word_12a: int | tuple[str, str] | None = None
    # The knob's stable identity in a stored default or template
    # (docs/specs/BRAIN.md section 4.1): 1..65535, never reused, so a
    # renamed or moved knob keeps its stored value. A module that keys one
    # drawn slot keys every drawn slot; brain.lock holds the released keys.
    key: int | None = None

    @property
    def raw_words(self) -> tuple:
        """(formatter_word, widget_word, word_12a)."""
        return (self.formatter_word, self.widget_word, self.word_12a)

    @property
    def has_raw_words(self) -> bool:
        return any(w is not None for w in self.raw_words)

    @property
    def prints_labels(self) -> bool:
        """The build emits a label formatter for this slot. A slot with raw
        descriptor words is drawn by those words, which take P+0x0ca: its
        labels are display-only (the remixer's help row, the BCR map)."""
        return bool(self.active and self.labels) and not self.has_raw_words

    def __post_init__(self):
        for _f, _w in zip(("formatter_word", "widget_word", "word_12a"), self.raw_words):
            if _w is None or (isinstance(_w, int) and not isinstance(_w, bool)
                              and 0 <= _w <= 0xFFFFFFFF):
                continue
            if (isinstance(_w, tuple) and len(_w) == 2
                    and all(isinstance(x, str) and x for x in _w)):
                continue
            raise ValueError(f"param {self.name!r}: {_f} is {_w!r} -- an int "
                             f"(u32) or a (unit, symbol) pair")
        if self.has_raw_words and self.formatter is not Formatter.INHERIT:
            raise ValueError(
                f"param {self.name!r}: formatter={self.formatter.value} and raw "
                f"descriptor words together -- the raw words are the drawing")
        if self.link and not self.active:
            raise ValueError(f"param {self.name!r}: link on a slot that is not drawn")
        if self.key is not None and (isinstance(self.key, bool) or not 1 <= self.key <= 0xFFFF):
            raise ValueError(f"param {self.name!r}: key {self.key!r} is not 1..65535")
        if self.name is not None and len(self.name) > 5:
            raise ValueError(
                f"param name {self.name!r} exceeds 5 characters; the panel "
                f"field is 6 bytes including its NUL terminator")
        if self.labels is not None:
            if self.count is None or len(self.labels) != self.count:
                raise ValueError(
                    f"param {self.name!r}: {len(self.labels)} labels for a "
                    f"count of {self.count} -- one label per value, and only "
                    f"where a count is declared")
        if self.formatter is Formatter.WIDE_STEPPED:
            if self.count is None or self.count <= 5 or self.labels is None:
                raise ValueError(
                    f"param {self.name!r}: WIDE_STEPPED needs labels and at "
                    f"least six values")
        if self.prints_labels:
            lim = (STEPPED_LABEL_MAX if self.formatter is Formatter.STEPPED
                   else WIDE_STEPPED_LABEL_MAX)
            for s in self.labels:
                if len(s) > lim:
                    raise ValueError(
                        f"param {self.name!r}: label {s!r} is {len(s)} "
                        f"characters; {self.formatter.value} widget buffer "
                        f"holds at most {lim} characters plus NUL "
                        f"(PARAM_PAGES.md section 7)")
        elif (self.active and self.labels and isinstance(self.widget_word, int)
              and self.widget_word in WIDGET_LABEL_MAX):
            lim = WIDGET_LABEL_MAX[self.widget_word]
            for s in self.labels:
                if len(s) > lim:
                    raise ValueError(
                        f"param {self.name!r}: label {s!r} is {len(s)} "
                        f"characters; stock widget 0x{self.widget_word:08x} "
                        f"stack buffer holds at most {lim} characters plus NUL")
        # A default outside its own count is used as an INDEX. That shipped
        # once -- slot 7 defaulted to 64 with a count of 5 -- and stalled the
        # sequencer on hardware after two steps.
        if self.count is not None and self.default is not None:
            if not 0 <= self.default < self.count:
                raise ValueError(
                    f"default {self.default} is outside its value count "
                    f"{self.count} -- the panel uses it as an index")


def enable_words(active, linked=(), inherited=(), donor=(0, 0)):
    """A descriptor's two enable words (P+0x18e slots 0-7, P+0x18a slots
    8-11, one nibble each): bit 0 draws the slot, bit 1 draws the link
    element to its left neighbour (PARAM_PAGES.md 3b). A slot in `inherited`
    takes its whole nibble from `donor`, the donor's (lo, hi)."""
    lo = hi = 0
    for i in active:
        bits = 3 if i in linked else 1
        if i < 8:
            lo |= bits << (4 * i)
        else:
            hi |= bits << (4 * (i - 8))
    for i in inherited:
        sh = 4 * (i if i < 8 else i - 8)
        m = 0xf << sh
        if i < 8:
            lo = (lo & ~m) | (donor[0] & m)
        else:
            hi = (hi & ~m) | (donor[1] & m)
    return lo, hi


# ---- settings (docs/specs/BRAIN.md section 4) -------------------------
# A module's settings, resolved through four layers: the manifest's default,
# the remix's (`Remix.settings`, a value or a Pin), the card's and the
# project's. Without the BRAIN module in the remix only the first two exist
# and every value is a build-time constant (tools/remix/brain.py).

BRAIN_KEY = "BRAIN"                # the module that carries the run-time layers
STORE_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789.-_")


class Scope(Enum):
    CARD = "card"                # layers 1, 2, 3: shared by every project on the card
    PROJECT = "project"          # layers 1, 2, 4: stored with the project


class Apply(Enum):
    LIVE = "live"                # the module reads the value table
    CALLBACK = "callback"        # its routine runs after a load and after an edit
    NEXT_BOOT = "next_boot"      # read once at boot
    BUILD = "build"              # selects code: layers 1 and 2 only


@dataclass(frozen=True)
class Binary:
    """0 or 1, stored as one byte (brain file type 1)."""

    def check(self, v) -> str | None:
        return None if v in (0, 1) and not isinstance(v, float) else f"{v!r} is not 0 or 1"

    def zero(self):
        return 0


@dataclass(frozen=True, init=False)
class Option:
    """An index into append-only labels, stored as one byte (brain file type 2).
    A label is never removed, renamed or moved: brain.lock refuses it."""
    labels: tuple[str, ...]

    def __init__(self, *labels: str):
        if not 1 <= len(labels) <= 256:
            raise ValueError(f"Option takes 1..256 labels, got {len(labels)}")
        if any(not isinstance(x, str) or not x for x in labels):
            raise ValueError(f"Option labels are non-empty strings: {labels!r}")
        if len(set(labels)) != len(labels):
            raise ValueError(f"Option labels repeat: {labels!r}")
        object.__setattr__(self, "labels", tuple(labels))

    def index(self, v) -> int | None:
        """A label or an index -> the index, or None when it names nothing."""
        if isinstance(v, str):
            return self.labels.index(v) if v in self.labels else None
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(self.labels):
            return v
        return None

    def check(self, v) -> str | None:
        return None if self.index(v) is not None else \
            f"{v!r} is not one of {len(self.labels)} labels {self.labels!r}"

    def zero(self):
        return 0


@dataclass(frozen=True)
class Number:
    """A signed 16-bit integer, stored as two bytes (brain file type 3)."""
    min: int
    max: int
    step: int = 1
    unit: str = ""

    def __post_init__(self):
        if not -0x8000 <= self.min <= self.max <= 0x7FFF:
            raise ValueError(f"Number bounds {self.min}..{self.max} are not "
                             f"ordered inside -32768..32767")
        if self.step < 1:
            raise ValueError(f"Number step {self.step} is not positive")

    def check(self, v) -> str | None:
        if isinstance(v, bool) or not isinstance(v, int):
            return f"{v!r} is not an integer"
        if not self.min <= v <= self.max:
            return f"{v} is outside {self.min}..{self.max}"
        if (v - self.min) % self.step:
            return f"{v} is not on a step of {self.step} from {self.min}"
        return None

    def zero(self):
        return self.min if self.min > 0 else self.max if self.max < 0 else 0


@dataclass(frozen=True)
class Trigger:
    """An action; never stored and never defaulted."""

    def check(self, v) -> str | None:
        return None if v is None else "a Trigger holds no value"

    def zero(self):
        return None


@dataclass(frozen=True)
class Blob:
    """Bytes the module packs and unpacks, at most `max_bytes` (brain file type 4)."""
    max_bytes: int

    def __post_init__(self):
        if not 1 <= self.max_bytes <= 0xFFFF:
            raise ValueError(f"Blob max_bytes {self.max_bytes} is not 1..65535")

    def check(self, v) -> str | None:
        if not isinstance(v, (bytes, bytearray)):
            return f"{v!r} is not bytes"
        return None if len(v) <= self.max_bytes else \
            f"{len(v)} bytes exceed the declared {self.max_bytes}"

    def zero(self):
        return b""


KINDS = (Binary, Option, Number, Trigger, Blob)


@dataclass(frozen=True)
class Store:
    """The id a module's settings and stored defaults are filed under.
    ASCII, 1..63 bytes; the build refuses two modules with one id."""
    id: str
    major: int = 1
    minor: int = 0

    def __post_init__(self):
        if not 1 <= len(self.id) <= 63 or not set(self.id) <= STORE_ID_CHARS \
                or self.id[0] in ".-_":
            raise ValueError(f"store id {self.id!r}: 1..63 of [a-z0-9.-_], "
                             f"starting with a letter or digit")
        if not 1 <= self.major <= 0xFFFF or not 0 <= self.minor <= 0xFFFF:
            raise ValueError(f"store {self.id}: schema {self.major}.{self.minor} "
                             f"is not u16.u16 with a major of at least 1")


@dataclass(frozen=True)
class Setting:
    """One setting of a module (docs/specs/BRAIN.md section 4.1).

    `default` None takes the kind's zero (0, the first label, b"" or, for a
    Number whose range excludes 0, its nearer bound). An Option takes a
    label or an index; it is kept as the index. `early` copies a CARD
    setting into the CS1 block, read before the card mounts."""

    key: int
    name: str
    kind: object                 # Binary() | Option(...) | Number(...) | Trigger() | Blob(n)
    default: object = None
    scope: Scope = Scope.CARD
    apply: Apply = Apply.LIVE
    early: bool = False
    doc: str | None = None

    def __post_init__(self):
        where = f"setting {self.key} {self.name!r}"
        if isinstance(self.key, bool) or not isinstance(self.key, int) \
                or not 1 <= self.key <= 0xFFFF:
            raise ValueError(f"{where}: key is not 1..65535")
        if not self.name or not self.name.isascii() or not self.name.isprintable():
            raise ValueError(f"{where}: the name is printable ASCII")
        if not isinstance(self.kind, KINDS):
            raise ValueError(f"{where}: kind {self.kind!r} is not one of "
                             f"{', '.join(k.__name__ for k in KINDS)}")
        if self.default is None:
            object.__setattr__(self, "default", self.kind.zero())
        why = self.kind.check(self.default)
        if why:
            raise ValueError(f"{where}: default {why}")
        if isinstance(self.kind, Option):
            object.__setattr__(self, "default", self.kind.index(self.default))
        if self.early:
            if self.scope is not Scope.CARD:
                raise ValueError(f"{where}: early is for a CARD setting; a "
                                 f"PROJECT value has no meaning before a project loads")
            if isinstance(self.kind, (Blob, Trigger)):
                raise ValueError(f"{where}: early takes a fixed-size value, "
                                 f"not a {type(self.kind).__name__}")
        if self.apply is Apply.BUILD and isinstance(self.kind, (Blob, Trigger)):
            raise ValueError(f"{where}: Apply.BUILD selects code from a "
                             f"Binary, Option or Number, not a {type(self.kind).__name__}")

    @property
    def size(self) -> int:
        """Bytes of the value: the value table's slot and the CS1 block's."""
        k = self.kind
        return k.max_bytes if isinstance(k, Blob) else \
            {Binary: 1, Option: 1, Number: 2, Trigger: 0}[type(k)]


@dataclass(frozen=True)
class Pin:
    """A remix's fixed value for a setting: no menu row, nothing stored,
    a stored value on the card preserved and not applied."""
    value: object


@dataclass(frozen=True)
class MenuEntry:
    """The module's presence in the FX2 chooser.

    Every field here is written into a descriptor CLONED from a stock donor,
    and anything not written stays the donor's. That inheritance is the whole
    hazard: see Formatter.
    """

    fx2_id: int
    donor_desc: int                    # E address of the stock donor
    # BOTH NAME FIELDS ARE NUL-TERMINATED, so their usable length is one less
    # than the field: abbr is 5 bytes = FOUR characters, fullname 13 bytes =
    # TWELVE (docs/firmware/PARAM_PAGES.md section 2). Filling a field exactly leaves
    # no terminator and the firmware's string read runs off the end of it --
    # see __post_init__.
    abbr: bytes                        # <=4 chars, in a 5-byte field
    fullname: bytes                    # <=12 chars, in a 13-byte field
    build_tag: bool = False            # append the image's build tag
    # ---- taking a STOCK effect's id, on purpose -------------------------
    # The key of the stock effect this module REPLACES, e.g. "LO-FI". Set it
    # and the module may carry that effect's fx2 id; leave it None and a
    # stock id is refused, which is the default and the safe one.
    #
    # WHAT YOU ARE ASKING FOR. The DSP dispatch tables are indexed by the raw
    # id and shared by both menus, so your code runs wherever that id is
    # selected -- FX2 and FX1 alike, and in every saved project that already
    # chose it. That is the POINT of an upgraded stock effect and it is also
    # the whole hazard: Rungs sat on EQUALIZER's 0x0c and Nimbus on DJ EQ's
    # 0x0d from 29 Aug to, in every local image, and the remixes
    # WITHOUT them aliased those ids to SEND, taking FX1's EQUALIZER away
    # too. The difference now is that it is declared and checked rather than
    # accidental: a remix that omits a replacement leaves the stock effect
    # exactly as it found it (build_bus.py), and verify_replaces.py proves
    # both halves.
    #
    # ⚠️ IF YOUR REPLACEMENT ALLOCATES A BUFFER, SIZE IT FOR FX1. The host's
    # allocator keeps SEPARATE tables and they are not the same size
    # (measured, X:0x255 in both payloads): an FX2 slot is 16,384 words,
    # an FX1 slot is 3,072. Your code runs from BOTH menus the moment it
    # takes a stock id, so an effect that asks for a buffer and assumes the
    # FX2 size will overrun its allocation by 13,312 words the first time
    # somebody selects it on FX1. That is the same class as the stock
    # reverbs being FX2-only: they do not fit an FX1 allocation either.
    #
    # ✅ CHECKED SINCE 3 SEP 2026, where it can be. "Nothing checks this"
    # stood while a buffer size was invisible to the schema -- but the three
    # ways a module cannot survive on FX1 are declarable, and `Claims` and
    # `DspSection` already declare them, so `state.fx1_hazard()` decides and
    # build_bus.py refuses a replacement that inherits an FX1 row it cannot
    # take. What is still on you is the SIZE ITSELF: a module that declares
    # `stock_instance_buffer` is refused outright, so if you want the row you
    # must not use the allocator at all.
    #
    # FX1's DESCRIPTOR IS REPOINTED TOO. FX1_IDS (0x400d5f58) and FX2_IDS
    # (0x400d5fdc) are separate tables -- the DSP dispatch is shared, the
    # descriptors are not -- so a replacement that only took FX2 would RUN
    # from FX1 under the stock effect's knob names, which is "a slot can draw
    # a knob and publish nothing" in reverse. The build repoints both of
    # FX1's tables (its id lookup and the row the encoder scrolls), in place,
    # and verify_replaces.py checks both menus in both directions.
    replaces: str | None = None
    # The replaced effect's own DSP stays its dispatch entry: init/proc are
    # stock's, and the module's DspSection is code reached from its
    # DspHooks only (SIDECHAIN_COMPRESSOR: stock COMPRESSOR plus a detector
    # tap). Requires `replaces`; the build leaves both dispatch words of
    # the id as the pristine image has them and verify_replaces checks it.
    stock_dsp: bool = False
    # RUNS ANOTHER MODULE'S CODE (6 Nov 2026): the key of a module the remix carries whose DSP this row runs. The
    # module declares no DspSection; its id dispatches to that module's init and proc as placed on each payload.
    # A chooser row with its own name, defaults and id over one copy of code: octabam-verbs' Verb Plate, Room
    # and Hall on the stock reverbs' ids, each VERBERATION with its MODE preset. The build refuses a key the remix
    # does not carry or that has no dispatched code of its own.
    dsp_of: str | None = None

    def __post_init__(self):
        if self.dsp_of and self.stock_dsp:
            raise ValueError("dsp_of runs another module's code and stock_dsp keeps the stock effect's: one or the other")
        if self.stock_dsp and not self.replaces:
            raise ValueError(f"stock_dsp keeps the donor's dispatch entry, so "
                             f"it needs replaces=<the stock effect's key>")
        # 0x00-0x03 are the ids stock treats as bare synonyms for "no effect";
        # the first hardware test used them and got correct names with dead
        # knobs and garbage audio.
        if not 0x04 <= self.fx2_id <= FREE_FX2_IDS_64[-1]:
            raise ValueError(f"fx2 id 0x{self.fx2_id:02x} is out of range "
                             f"(0x00-0x03 are stock's 'no effect' synonyms; "
                             f"0x{FREE_FX2_IDS_64[-1]:02x} is the top of the 64-id space)")
        if len(self.abbr) > 4:
            raise ValueError(
                f"abbr {self.abbr!r} is {len(self.abbr)} characters -- the "
                f"field is 5 bytes NUL-TERMINATED, so 4 is the maximum. A "
                f"5th character leaves no terminator and the panel's string "
                f"read runs into fullname (crashes on LFO modulation).")
        # Same field shape, same reasoning: 13 bytes NUL-terminated. The
        # build tag is appended LATER, in build_bus.py, which is where the
        # tagged length is checked -- this cannot see it.
        if len(self.fullname) > 12:
            raise ValueError(
                f"fullname {self.fullname!r} is {len(self.fullname)} "
                f"characters -- the field is 13 bytes NUL-TERMINATED, so 12 "
                f"is the maximum.")


@dataclass(frozen=True)
class DspHook:
    """A `jsr` planted in STOCK DSP code, into a placed section.

    The two stock words at `site` (one two-word instruction) become
    `jsr >label`; the section replays the displaced instruction itself. The
    build asserts `stock` before it writes, on every payload the section is
    placed on, and the ledger refuses two modules hooking one site. This is
    how DSP code with no chooser row is reached at all: USB's audio-in RX
    inject at the frame head, P:0x88.
    """

    # P address of the displaced instruction: one int for every payload,
    # or {"A": addr, "B": addr} when the stock code sits at a different
    # address on each (the two payloads are linked separately; AGENTS.md
    # "payload-relative addresses"). A dict naming only some of the
    # section's payloads hooks only those (LOAD METER's publish, which
    # follows code payload A alone has).
    site: int | Mapping[str, int]
    # its two words, as the image has them: one pair for every payload, or
    # {"A": (w0, w1), "B": (w0, w1)} when they differ (a branch or loop
    # target inside the instruction: each payload's own address)
    stock: tuple[int, int] | Mapping[str, tuple[int, int]]
    label: str                                 # the section's entry for this site
    note: str = ""

    def __post_init__(self):
        if isinstance(self.site, Mapping):
            object.__setattr__(self, "site", MappingProxyType(dict(self.site)))
            if not self.site or set(self.site) - {"A", "B"}:
                raise ValueError(f"DspHook {self.label!r}: site keys are payload "
                                 f"tags A/B, got {sorted(self.site)}")
        if isinstance(self.stock, Mapping):
            object.__setattr__(self, "stock", MappingProxyType(
                {k: tuple(v) for k, v in self.stock.items()}))
            if not isinstance(self.site, Mapping) or set(self.stock) != set(self.site):
                raise ValueError(f"DspHook {self.label!r}: per-payload stock words "
                                 f"need a per-payload site naming the same payloads")

    def on(self, payload: str) -> bool:
        """Whether the hook is planted on that payload."""
        return not isinstance(self.site, Mapping) or payload in self.site

    def site_on(self, payload: str) -> int:
        """The hook's P address on one payload."""
        return self.site[payload] if isinstance(self.site, Mapping) else self.site

    def stock_on(self, payload: str) -> tuple[int, int]:
        """The two stock words at the hook's site on one payload."""
        return tuple(self.stock[payload] if isinstance(self.stock, Mapping) else self.stock)


@dataclass(frozen=True)
class DspSection:
    """The module's DSP56300 code.

    `priority` is the placement order within the donor region and it is
    BYTE-LOAD-BEARING: the region is packed in this order, so changing it
    moves every module after it and changes the image. Lowest goes first;
    the highest number gets the region's trailing free words.
    """

    asm: str                                   # default source, repo-relative
    priority: int
    payloads: frozenset[str] = frozenset({"A", "B"})
    bus_role: BusRole = BusRole.NONE
    ybase: YBase = YBase.NEVER                 # see YBase
    # DEV places this module outside its normal payload but it must keep its
    # SHIPPING shared-window base, or its buffers sweep the other payload's.
    dev_pin_ybase: int | None = None
    r7_latch_slot: int | None = None           # rotation-latch state word
    gate_label: str | None = None              # where the housekeeping gate jumps
    override_markers: tuple[str, ...] = ()     # ";_OVERRIDE" hooks it honours
    # The `mpy` sites dsp_asm encodes as `mpysu`, as (operands, count) pairs, once each second operand is
    # shown non-negative. The build refuses a count that differs (build_bus.MPYSU_AUDITED holds the other modules').
    mpysu_audited: tuple[tuple[str, int], ...] = ()
    # A TABLE the module reads with p:(rN) -- the source's one `$fab1e0`
    # literal is rewritten by the build to wherever it put the words, the
    # reverb's LFOTAB mechanism made declarative (12 Sep 2026: Spectrum's
    # exponential FREQ taper is the first). dsp_asm has no dc directive,
    # hence words here. Where it goes: in the stock curve
    # bank X:0x4840 -- a 4,096-word data record at the same address in
    # both payloads whose only stock reader is DJ EQ -- with the module's
    # `p:(` table reads rewritten to `x:(`, costing the module's run
    # nothing; or, when a reader of that record survives in the image, in
    # P immediately BEFORE the module's code, out of its own budget, as it
    # always was (build_bus.py XTABLE; stock.CURVE_BANK for the scan and
    # its limits); or, when neither fits, in the exclusive X data of a
    # stock effect on neither chooser (stock.x_exclusive_runs), read through
    # `x:(` the same way. ⚠️ So a module with a table may read P for NOTHING
    # ELSE: every `p:(` in its code is the table.
    ptable: tuple[int, ...] = ()
    # A SECOND table block with its own `$fab2e0` base literal. In P and in
    # the curve bank it follows `ptable` directly; in a given-up effect's
    # X data each block goes into the first run it fits, so a table larger
    # than any one run is declared as two blocks. Requires `ptable`.
    ptable2: tuple[int, ...] = ()
    # In the shared window, read the tables from X instead of P: the window is
    # one memory, and an X read is 2 cycles where a P read is 6. The build
    # rewrites the `p:(` reads as it does for the curve bank. Off, a window
    # copy reads P as its source says.
    window_x_tables: bool = False
    # Entries into this section from STOCK code (schema.DspHook). A section
    # with hooks and no MenuEntry is placed on `payloads` only and takes no
    # dispatch entry; one with a menu may carry hooks as well.
    hooks: tuple[DspHook, ...] = ()
    # PINNED PLACEMENT -- put the section's code at a FIXED P address instead
    # of packing it into the harvested region, and take the words from what
    # is already there. The one place that has words to give is the interrupt
    # vector table: stock leaves whole runs of slots as `jmp *` (a self-jump
    # plus a zero word), which would freeze the core if that interrupt ever
    # fired, so they are dead -- `tools/verify/verify_dsp_vectors.py` proves
    # nothing arms one, on every build, and that gate is the licence for this
    # field. The build walks forward from `pin` while the stock pattern
    # holds, refuses if what it finds is not that pattern, and claims every
    # word it takes so a second module is refused by name.
    #
    # `pins` is one address per PIECE, and a section that is fully pinned
    # takes nothing from the harvested region at all -- which is what lets a
    # remix that harvests nothing (every stock effect kept) carry one. The
    # runs are rarely long enough for a section whole, so `pin_split_label`
    # names the ONE label where it may be cut, and the source carries a
    # one-word short jump (`jmp $fab`, build_bus.PIN_BRIDGE) immediately
    # before that label which the build points at the second piece. Each
    # piece is assembled at its own address and never moved after assembly:
    # a `do` loop's end address is absolute, so a memcpy would be wrong in a
    # way no local gate would catch. The cut may not fall inside a DO loop --
    # the chip cannot enter or leave one by a jump.
    pins: tuple[int, ...] = ()
    pin_split_label: str | None = None
    # THE TAIL -- where a payload harvests NOTHING (every stock effect kept,
    # so there is no donor region), place the section above the payload's
    # code instead: from the first P word past its highest load record
    # (payload A P:$1fdf, 33 words below the default map's 8K; payload B
    # P:$1da0) in a load record of its OWN. No stock record covers that
    # space, and growing the payload in place would move payload B
    # (docs/contributing/PLACEMENT.md), so the build ships a copy of the
    # payload with the record spliced in before its terminator as a
    # PRE-BOOT payload of octabam's loader and pokes the DSP boot's upload
    # pointer at it, the route tools/build/ab_image.py takes: stock bytes
    # and payload B do not move. The copy costs a DRAM region in the
    # platform arena (unpacked + packed) in the remixes that use it, and
    # nothing in any other: a remix with a donor region places the section
    # there, as before. Hooks (DspHook) are patched in place as for any
    # section.
    tail: bool = False
    # Per-payload text substitutions applied to the source before anything
    # else the build does to it: {"A": {"@SBASE@": "$33e00"}, "B":
    # {"@SBASE@": "$3be00"}}. dsp_asm has no equ and no expressions, so a
    # value that differs per core is written per core. Both payloads name
    # the same keys; every key occurs in the source (refused at build); no
    # key may overlap a marker the build substitutes itself (SUBST_RESERVED).
    subst: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    # Declared ceiling on instances of this module per core, 1..4 (a core has
    # four FX2 slots). None = unlimited: the cycle counter prices four copies.
    # With a value, `tools/build/cycle_count.py` prices that many copies. The
    # unit does not enforce it: nothing stops a fifth..third selection, so the
    # remix README must state the ceiling.
    max_per_core: int | None = None
    # A branch to a label (bra, bsr, bcc) whose displacement fits -256..255
    # takes the chip's one-word form instead of the two-word one
    # (`dsp_asm -short`). Every tool that assembles the section passes it, so
    # the words placed, priced and audited are the same. Off, every branch
    # is two words, as before.
    short_branches: bool = False

    def __post_init__(self):
        if self.max_per_core is not None and not 1 <= self.max_per_core <= 4:
            raise ValueError(f"{self.asm}: max_per_core {self.max_per_core} "
                             f"outside 1..4 (a core has four FX2 slots)")
        if self.tail and (self.pins or self.ptable or self.ptable2):
            raise ValueError(f"{self.asm}: tail places the section whole in a "
                             f"record of its own; it takes no pins and no ptable")
        if self.window_x_tables and not self.ptable:
            raise ValueError(f"{self.asm}: window_x_tables without ptable -- "
                             f"there is no table to read")
        if self.ptable2 and not self.ptable:
            raise ValueError(f"{self.asm}: ptable2 without ptable -- the "
                             f"second block follows the first")
        object.__setattr__(self, "subst", MappingProxyType(
            {pl: MappingProxyType(dict(kv)) for pl, kv in self.subst.items()}))
        for h in self.hooks:
            if isinstance(h.site, Mapping) and not set(h.site) <= set(self.payloads):
                raise ValueError(
                    f"DspHook {h.label!r}: site names payloads {sorted(h.site)}, "
                    f"the section is placed on {sorted(self.payloads)}")
        if self.subst:
            if set(self.subst) != set(self.payloads):
                raise ValueError(f"subst names payloads {sorted(self.subst)}, "
                                 f"the section is placed on {sorted(self.payloads)}")
            keys = [frozenset(kv) for kv in self.subst.values()]
            if len(set(keys)) != 1:
                raise ValueError("subst: every payload names the same keys "
                                 + "; ".join(f"{pl}: {sorted(kv)}" for pl, kv
                                             in sorted(self.subst.items())))
            for k in keys[0]:
                if not k.strip():
                    raise ValueError(f"subst: empty key {k!r}")
                hit = [r for r in SUBST_RESERVED if r in k or k in r]
                if hit:
                    raise ValueError(f"subst key {k!r} overlaps the build's own "
                                     f"marker {hit[0]!r}")
            for pl, kv in self.subst.items():
                for k, v in kv.items():
                    if any(r in v for r in SUBST_RESERVED):
                        raise ValueError(f"subst {pl} {k!r}: value {v!r} carries "
                                         f"a marker the build substitutes")

    def source_for(self, payload: str, src: str) -> str:
        """`src` with this payload's subst applied (refuses a key the source
        does not carry)."""
        for k, v in self.subst.get(payload, {}).items():
            if k not in src:
                raise ValueError(f"{self.asm}: subst key {k!r} does not occur "
                                 f"in the source")
            src = src.replace(k, v)
        return src


# Text the build substitutes in DSP sources itself (build_bus.py), which a
# DspSection.subst key or value may not overlap. AGENTS.md "build-time
# markers and base literals count when they appear in COMMENTS".
SUBST_RESERVED = ("$30000", "$facade", "$fab1e0", "$fab2e0", "$fab3e0", "; ROTLATCH", "; ROTINIT",
                  "_OVERRIDE", "XBUS_GATE", "; HOSTGUARD",
                  "LFO lines 0-1: ROLLED TOO")


@dataclass(frozen=True)
class FormatterReg:
    """A cave installing itself as some module's per-parameter display formatter.

    Cross-module by nature: the cave belongs to one module and the slot it
    draws belongs to another. Naming the target here is what lets a remix
    that omits the target skip the registration instead of writing a pointer
    into a descriptor that was never cloned.
    """

    module: str        # target module KEY, e.g. "DELAY SERVER"
    slot: int          # which of its twelve parameters this formatter draws
    # Byte offset of the formatter's entry INSIDE the cave. 0 (the default)
    # is a cave that is nothing but a formatter, the tempo-sync shape. A
    # cave that is also a HOOK target keeps its hook entry at +0 (the
    # installer's jsr lands there) and puts the formatter further in --
    # modules/cfprobe puts it at +0x100 with an `.org`, so one cave, one
    # address and one pc-relative state block serve both callers.
    offset: int = 0
    # On a Linked unit (Linked.registers_formatter): the formatter's entry
    # symbol in that unit; `offset` is added to it.
    symbol: str = ""
    # A formatter that WRAPS the slot's declared one (Param.formatter_word):
    # the build writes it over the A word after the raw descriptor words, and
    # keeps the slot's widget (B) and 0x12a. The wrapper tail-jumps to the
    # declared formatter, which it names as a Linked.defsym. DRAM units only.
    # DLPUMP's dl_keyfmt over SIDECHAIN_COMPRESSOR's KEY (issue #934).
    wraps: bool = False


@dataclass(frozen=True)
class CavePatch:
    """ColdFire machine code planted in free space, optionally hooked.

    This is how a module changes the firmware's BEHAVIOUR rather than adding
    an effect -- how parts, kits, menus or formatters get new logic. The
    pattern is always the same: assert the hook site still holds the stock
    bytes, plant a `jsr` to the cave, and have the cave replay what it
    displaced before doing its own work.

    `pinned` is the hardware-ratified machine code and is what actually gets
    written. `source` is re-assembled and compared against it when an m68k
    toolchain is present, so the build needs no toolchain but a source that
    has drifted from the bytes we ship cannot pass unnoticed.

    ⚠️ A cave that filters on effect ids has those ids compiled INTO `pinned`.
    Changing a module's fx2 id therefore does not change the cave, and the
    two fall out of agreement silently. The tempo cave is the live example.
    """

    label: str                          # name used in the build report
    cave_addr: int | None                # None = floating; pass it explicitly
    pinned: bytes
    source: str | None = None           # .s re-assembled and compared
    hook_addr: int | None = None        # where the jsr is planted
    hook_stock: bytes = b""             # bytes that MUST be there first
    registers_formatter: FormatterReg | None = None
    # ---- a cave whose CONTENT depends on where it lands -------------------
    emit: object | None = None
    # Trailing prose for this cave's line in the build report, separator
    # included. The installer is generic; what a given cave actually DOES is
    # not, and the build report is the only place a human sees it.
    report_note: str = ""
    # 32-bit words in the cave equal to the stock audio-arena base
    # (0x40a955e0, tools/remix/arena.py). The build checks the count and,
    # when a remix moves the base (any DRAM runtime, octamax), rewrites them
    # to the moved base like the firmware's own base sites.
    pool_base_literals: int = 0
    # ---- SOURCE IS THE TRUTH ---------------------------------
    # With the m68k-elf toolchain now a standard dependency (`make setup`),
    # a cave with a `source` is assembled and LINKED by the build at the
    # address it lands on, and THOSE bytes are what is written; `pinned` is
    # the ratified reference and must match, or the build refuses. A source
    # may therefore hold absolute references to itself, and symbols it needs
    # from the build (the address of a data field, a clone's slot) arrive as
    # `defsyms` -- `--defsym NAME=value` to both the assembler (so `.ifdef`
    # sees it) and the linker -- instead of placeholder words patched into
    # hand-assembled hex (busscreen's MARKS, cc-map's VCOUNT). A name the
    # source itself defines is refused.
    # An emit() that returns b"" for its bytes says "the source is the only
    # truth"; an emit() that still returns bytes takes the legacy path,
    # unlinked and unchecked, exactly as before. Without a toolchain the
    # reference bytes are written, as before.
    defsyms: tuple[tuple[str, int], ...] = ()
    cpu: str = "5475"                   # m68k-elf-as -mcpu=; 5407 and 5475
                                        # encode this ISA subset identically
    # A FLOATING source-linked cave has no fixed `pinned` to be held against
    # (its bytes depend on where it lands), so it may supply the oracle as a
    # callable instead: reference(addr) -> the ratified bytes AT that
    # address -- cc-map keeps its hand-patched legacy form for exactly this.
    # Checked on every build; a drift refuses.
    reference: object | None = None
    # Bytes the cave may occupy when `pinned` is empty (its bytes come from
    # the link at build time). The ledger sizes the claim by the larger of
    # this and len(pinned); the build refuses a linked cave past it.
    reserve: int = 0

    @property
    def claim_len(self) -> int:
        return max(len(self.pinned), self.reserve)


SHARED_WINDOW = (0x30000, 0x40000)      # Y:0x30000-0x3FFFF, both cores; X, Y and P alias
HALF_BASE = {"A": 0x30000, "B": 0x38000}  # each payload's half of the shared window


@dataclass(frozen=True)
class DspRange:
    """DSP data words a module writes, on every payload its section runs on.

    `space` is "x" or "y". `start` is an absolute address, or with
    `half_relative` an offset from the payload's own half of the shared
    window (`HALF_BASE`: 0x30000 on A, 0x38000 on B -- the per-payload
    `$30000` rewrite, schema.YBase). A range lies wholly inside the shared
    window or wholly below it. Inside it, X, Y and P are one memory shared
    by both cores, so the ledger compares the range against every module's
    on either payload; below it, only against the same space on the same
    payload (each core has its own).
    """

    space: str
    start: int
    length: int
    what: str
    half_relative: bool = False

    def __post_init__(self):
        if self.space not in ("x", "y"):
            raise ValueError(f"DspRange({self.what!r}): space must be 'x' or 'y', not {self.space!r}")
        if self.length <= 0:
            raise ValueError(f"DspRange({self.what!r}): length must be positive")
        if self.half_relative:
            if not (0 <= self.start and self.start + self.length <= 0x8000):
                raise ValueError(f"DspRange({self.what!r}): a half-relative range lies "
                                 f"inside one half, 0x0000-0x7FFF")
            return
        lo, hi = SHARED_WINDOW
        end = self.start + self.length
        if self.start < 0 or end > hi or (self.start < lo < end):
            raise ValueError(f"DspRange({self.what!r}): 0x{self.start:05x}..0x{end - 1:05x} "
                             f"must lie wholly below 0x{lo:05x} or wholly in the shared window")

    def resolve(self, payload: str) -> tuple[str, int, int]:
        """(domain, start, end) on `payload`: domain "shared" in the window,
        else "<payload>:<space>"."""
        start = self.start + (HALF_BASE[payload] if self.half_relative else 0)
        end = start + self.length
        if start >= SHARED_WINDOW[0]:
            return "shared", start, end
        return f"{payload}:{self.space}", start, end


@dataclass(frozen=True)
class Claims:
    """Resources a module reserves that the ledger cannot see for itself.

    Deliberately tiny. Anything derivable from the module's own source is
    derived rather than declared, because a scan cannot go stale and a
    hand-written claim can. This is only for what a module means to own but
    does not yet reference.
    """

    reserved_private_y: tuple[int, ...] = ()
    owns_fx2_buffers: bool = False
    # A STOCK effect that allocates an FX2 instance buffer through the host's
    # bump allocator (it reads X:0x213 at init -- docs/firmware/DSP.md section 10).
    # The allocator hands the buffer out PER TRACK SLOT: on core 0 the four
    # slots are Y:0x4000, 0x8000, 0x30000 and 0x34000, on core 1 0x4000,
    # 0x8000, 0x38000 and 0x3c000 -- and those are exactly the addresses
    # BusVerb's tank and BusDelay's line hardcode. So a
    # buffered stock effect on the wrong track silently corrupts a server
    # on the same core, and the chooser is one list for all eight tracks,
    # so the build cannot tell which track it will land on. The ledger
    # refuses the pair. Measured by scanning the payload
    # disassembly for `x:>$213` reads: SPATIALIZER, FLANGER, CHORUS and
    # COMB read it; FILTER, EQ, DJ EQ, PHASER, COMPRESSOR and LO-FI do not.
    # (Falsifier: an effect reaching its base another way -- dsp_host's
    # -guard would show a stray write.)
    stock_instance_buffer: bool = False
    # HOW MUCH of the allocator's buffer the module touches, from its base.
    # None = "sized for an FX2 slot" (16,384 words), the stock reverbs'
    # shape and the reason they are FX2-only. A module that declares
    # buffer_words <= 3072 fits an FX1 slot and may take an FX1 row.
    buffer_words: int | None = None
    # FX1-ONLY BY DESIGN: the module reads its allocator base at init and,
    # when the base is an FX2 slot (>= 0x4000), runs as a dry pass and
    # WRITES NOTHING. Two reasons a module says so, one claim:
    #   * an allocator reader (stock_instance_buffer): the FX2 slots it
    #     would be handed are BusVerb's tank and BusDelay's line, and the
    #     ledger refuses every other allocator reader beside them;
    #   * a buffer-free station: the
    #     rig's cycle envelope only closes with the stations on FX1 -- a
    #     station on both slots of four tracks priced a core at 4,830
    #     against 3,120 usable (tools/harness/pressure.py) -- so an FX2
    #     instance costs nothing and the FX2 chooser hides the row.
    # Either way the claim is a promise the module's render gate must
    # prove (an FX2-slot instance renders bit-exact dry and dsp_host's
    # guard sees no write above 0x3fff), and the pricer takes it at its
    # word: an fx1_only module is priced on FX1 slots only.
    fx1_only: bool = False
    # BYTES OF THE PART WINDOW a module stores its own data in: (offset from
    # the window's base 0x8ed80, length, what). The window (0x18b2 bytes a
    # part) is dense and has no run known free: 0x90492..0x905b2, which
    # MIDI SCENES claims (freeze twin, then sparse blob), is the LFO designer
    # records of audio and MIDI tracks 2-8 (docs/firmware/PARTS.md section
    # 9). SCENES P2 claims bytes 30 and 31 of each scene block, which the
    # frame builder skips. The ledger refuses an overlap between two modules.
    part_window: tuple[tuple[int, int, str], ...] = ()
    # ON-CHIP SRAM a module's DMA engine reads or writes: (address, length,
    # what). 32 KB at 0x80000000; stock's highest static use ends at
    # 0x80007874 (a 768-byte buffer at 0x80007574). USB (INPUTS on) keeps its
    # dTDs and packet buffers in the top 1 KB. The ledger refuses an overlap
    # between two modules; the stock extent is the author's census. The
    # check is on address overlap, so a range in CS1 (battery SRAM at
    # 0x10000000) is declared here too: PLOCKS P2 keeps the current bank's
    # page 2 in 0x100f8600..0x100fbdf0.
    sram: tuple[tuple[int, int, str], ...] = ()
    # DSP DATA a module writes outside its r7 block and the regions the
    # fields above cover (schema.DspRange): shared-window buffers, fixed X
    # or Y tables. The ledger compares them with every other module's
    # ranges, FX2 buffer region and core-private Y words, the bus scratch
    # and stock's per-frame staging; with a project, verify_set holds every
    # shared-window write the port measures against them
    # (tools/remix/dsp_ranges.py).
    dsp_ranges: tuple[DspRange, ...] = ()

    def __post_init__(self):
        if self.buffer_words is not None and not self.stock_instance_buffer:
            raise ValueError("buffer_words without stock_instance_buffer: "
                             "only an allocator reader has a sized buffer")
        if self.fx1_only and self.stock_instance_buffer:
            if self.buffer_words is None or self.buffer_words > 3072:
                raise ValueError("fx1_only needs buffer_words <= 3072: an "
                                 "FX1 slot is 3,072 words (docs/firmware/DSP.md 10)")


@dataclass(frozen=True)
class Harness:
    """Metadata the local test tools need, so they stop keeping their own copy.

    The knob-name to slot map is NOT here: it is derived from `Module.params`,
    because that map existing in more than one place is precisely the defect
    this is meant to end.
    """

    layout_char: str | None = None    # its letter in send_probe layout strings
    is_server: bool = False
    # Does this module take part in the cross-core bus as a CLIENT -- write
    # the shared accumulators and carry the housekeeping block? Declared, not
    # inferred: `is_server` is the other half and neither is derivable from
    # the kind (SEND is a DSP_CLIENT, but so would a non-bus utility be).
    #
    # It exists for ONE decision, and it is a safety one: an image with no
    # bus participant at all has no rotation to flip and no accumulator to
    # clear, which is the only condition under which unimplemented ids may
    # fall back to the firmware's own NONE rather than to SEND. See
    # NO_FALLBACK below.
    bus_client: bool = False
    # Reads the bus scratch without writing it or registering (CHARACTER's
    # KEY = T1 reads the delay host's level): the build relocates its `$9xx`
    # literals as for a client, but `on_the_bus` does not count it, so a
    # remix of readers alone may use fallback NONE.
    bus_reader: bool = False
    # Key of the module whose published keybus this module reads (CHARACTER's
    # KEY = T1..T8 reads KEYBUS's words, modules/keybus). The source carries the read
    # between `; KEYTAP_BEGIN` and `; KEYTAP_END` and the entry at
    # `; KEYTAP_PRE`; the build keeps them when that module is in the remix
    # and removes them otherwise. The module claims nothing of the tap's.
    key_tap: str | None = None
    # THE STATE BLOCK A LOCAL RENDER RUNS THE MODULE AT: dsp_host's -r7
    # index n (X:0x6000 + 0x100 n; R7_ALLOC gives its allocator entry).
    # None = the default, FX2 position 0 (n = 2), or FX1 (n = 1) for an
    # fx1_only module. A module that runs at some positions only and is a
    # dry pass elsewhere names one it runs at, or `send_probe --direct`,
    # the audition and verify_dirty_state measure its dry pass (VOCODER:
    # 5, 0x6500, a core's second FX2 slot).
    render_r7: int | None = None


# dsp_host's -r7 index (X:0x6000 + 0x100 n) -> the allocator's base-table
# entry for that slot: FX1 at 1, 4, 7, 10; FX2 at 2, 5, 8, 11.
R7_ALLOC = {1: 0, 2: 1, 4: 2, 5: 3, 7: 4, 8: 5, 10: 6, 11: 7}


def render_slot(mod) -> tuple[int, int]:
    """(dsp_host -r7 index, -alloc entry) a local render of `mod` uses."""
    h = getattr(mod, "harness", None)
    if h is not None and h.render_r7 is not None:
        return h.render_r7, R7_ALLOC[h.render_r7]
    c = getattr(mod, "claims", None)
    return (1, 0) if (c is not None and c.fx1_only) else (2, 1)


@dataclass(frozen=True)
class Gate:
    """One check `make check` runs because this module is in the remix.

    `make verify` used to list every module's verifier by hand, each one
    written to SKIP when the remix lacked its module; a new module meant a
    Makefile edit and every remix ran all of them. The module names its
    own now (tools/verify/module_gates.py collects the selection's, runs
    each once, and refuses a script that does not exist).

    `stage` says what the script expects on disk: "isolated" gates build
    their own scratch image (or none) and run before the selected image is
    restored; "image" gates read out/mainos_bus.bin and run after
    `make bus REMIX=<name>` and the shared set gates (a gate that needs
    verify_set's staged card is an image gate). The runner exports REMIX
    and BUILD to every gate.

    `once` is for a gate whose subject is the module's own code, the same
    in every carrier (a ColdFire module's panel scenarios under the port):
    it takes a remix name but runs once per run, in the shared half, on
    octabam when it carries the module, else on the named remix with the
    fewest modules that does, instead of once per carrying remix (KITS: 29 port scenarios, 371 s
    emulated, on bottleservice AND ok-ms, 6 Oct 2026).
    """

    script: str                      # repo-relative
    remix_arg: bool = True           # pass the remix name as argv[1]
    venv: bool = False               # prefer .venv/bin/python3 (the port's python) when present
    stage: str = "isolated"          # "isolated" | "image"
    once: bool = False               # once per run, on one carrying remix of the selection (the shared half)
    project: bool = False            # SKIPs without OT_PROJECT: its unit gets a project made by
                                     # tools/hw/ot_fresh.py (sambanks/octabam#1051): `check-remix <r> (<job>)` for a
                                     # per-remix gate, `check-shared (<gate>)` for a once or remix_arg=False one
                                     # (reach.remix_units, reach.shared_units)

    def __post_init__(self):
        if self.stage not in ("isolated", "image"):
            raise ValueError(f"Gate({self.script!r}): stage must be 'isolated' or 'image', not {self.stage!r}")
        if self.once and (not self.remix_arg or self.stage != "isolated"):
            raise ValueError(f"Gate({self.script!r}): once=True needs remix_arg=True and the isolated stage "
                             "(it runs in the shared half, which has no image)")
        if not self.script.startswith("tools/") and not self.script.startswith("modules/"):
            raise ValueError(f"Gate({self.script!r}): a repo-relative path under tools/ or modules/")


@dataclass(frozen=True)
class ModeView:
    """Names and defaults for one position of a module's MODE select.

    Multi-mode effects can reuse a knob slot for different controls. `names`
    and `defaults` provide the label and default value for that mode.

    `names` renames slots for this mode -- up to 5 characters plus the field's
    terminator. `defaults` is what the OTHER knobs should
    be when the operator lands on this mode; the remixer applies them the
    moment MODE changes, and on the unit the same table drives the cave.

    Both are SPARSE: a slot absent from `names` keeps the name its Param
    declares, and a slot absent from `defaults` keeps whatever the operator
    had. Only name a slot whose meaning actually changes.
    """

    mode: int                                   # the select value
    names: dict[int, bytes] = field(default_factory=dict)
    defaults: dict[int, int] = field(default_factory=dict)

    def __post_init__(self):
        for slot, nm in self.names.items():
            if not 0 <= slot <= 11:
                raise ValueError(f"mode {self.mode}: slot {slot} is not 0..11")
            if len(nm) > 5:
                raise ValueError(
                    f"mode {self.mode}: name {nm!r} is {len(nm)} characters; "
                    f"the field holds FIVE plus a terminator")
        for slot, val in self.defaults.items():
            if not 0 <= slot <= 11:
                raise ValueError(f"mode {self.mode}: slot {slot} is not 0..11")
            if not 0 <= val <= 127:
                raise ValueError(f"mode {self.mode}: default {val} for slot "
                                 f"{slot} is outside 0..127")


@dataclass(frozen=True)
class NameSelect:
    """An additional stepped select that only renames parameter fields.

    `Module.mode_slot` remains the selector that can also apply defaults.
    NameSelect covers independent display relationships, such as Euclid TYPE
    changing FREQ to LEVEL while OUTPUT continues to rename DECAY/ATTACK.
    """

    slot: int
    views: tuple[ModeView, ...]


@dataclass(frozen=True)
class Linked:
    """One GNU-as source unit, assembled and LINKED BY THE BUILD at whatever
    address it lands -- placement by the build, not by the author's memory
    map, so two authors who picked the same free run stop colliding.

    `cave_addr=None` floats it exactly like a floating CavePatch (first free
    address after what precedes it, rounded to 0x80); a unit that other
    code names by ABSOLUTE address (mxldyn/octamax's `patch.s`, which
    `patch_scene2.s` reaches through `.equ SAVE_STUB, 0x400d64e0`) is
    pinned instead, and stays pinned until that upstream constant becomes
    a linker symbol. Detours, table entries and pokes name the unit's
    symbols (`m68k-elf-nm` after the link), never its addresses.

    `reference` = (address, sha256) of the unit as the AUTHOR'S OWN build
    linked it: the build links a second copy at that address every time
    and compares, so a source or toolchain drift from the bytes the author
    ratified fails loudly, even though the unit the image carries is
    linked somewhere else. The oracle links with the declared `defsyms`
    and this remix's `remix.inc`. A unit whose bytes depend on the remix
    (its `include`) gives a callable instead: reference(modules) ->
    (address, sha256), given the same modules `include` gets, naming the
    variant the author ratified for that selection.
    """

    label: str
    source: str                          # .s, repo-relative
    cave_addr: int | None = None         # None = floating
    cpu: str = "5407"                    # m68k-elf-as -mcpu= for the ROM-cave form; a DRAM unit is assembled for the chip (54455)
    reference: object | None = None      # (address, sha256), or a callable (see above)
    # DRAM: the unit is linked into octabam's PLATFORM RUNTIME -- one image
    # of every such unit in the remix, linked together (cross-unit symbols
    # resolve in the one link), packed, appended after the OS with the
    # loader (tools/remix/loader.S) and depacked at boot into the
    # platform's reserve at the bottom of the audio page arena (sized by
    # MEMORY, modules/memory; tools/remix/arena.py; docs/remixer/PLACEMENT). `cave_addr` is
    # ignored. This is where anything bigger than a few hundred bytes
    # belongs; the ~8 KB of zero runs inside the OS image are for what
    # must be ROM.
    dram: bool = False
    # LOADER: the unit is assembled INTO octabam's loader (tools/remix/
    # loader.S), which the build appends after the OS image unpacked, so it
    # runs from its link address from the first instruction of the OS on --
    # before the runtime is depacked, and without taking a byte of the ROM
    # caves full remixes run out of. For code the OS entry must reach before
    # anything else runs (REMIX SWITCH's chainloader gate). It links in the
    # loader's one link (its globals are the platform's symbols, as a DRAM
    # unit's), under the loader's labels: prefix every label. Needs the
    # platform (a remix with at least one DRAM unit).
    loader: bool = False
    # Assembler text generated PER REMIX -- include(modules, remix) -> str,
    # given the remix's modules by key and the remix -- written beside the
    # unit as `remix.inc` and reachable by `.include "remix.inc"`. A unit
    # whose data depends on which modules are in the image (mode-defaults'
    # view table) is otherwise unlinkable: the source cannot know the
    # remix. The remix is what the layers below it resolve to (brain.py).
    include: object | None = None
    # (name, value) pairs passed to both `m68k-elf-as --defsym` (so
    # `.ifdef NAME` sees them) and `m68k-elf-ld --defsym`, as
    # CavePatch.defsyms. Each value resolves to a global of a unit or cave
    # linked before this one, else the declared value; the `reference`
    # oracle uses the declared values. A name the source itself defines is
    # refused. DRAM units share one link, so two declaring one name must
    # resolve it to one value.
    # ARENA_BASE, declared, resolves to the remix's audio arena base (stock
    # 0x40a955e0, moved up by the platform reserve).
    defsyms: tuple[tuple[str, int], ...] = ()
    # A DRAM unit that is some module's label formatter, as
    # CavePatch.registers_formatter: the build writes the unit's
    # `registers_formatter.symbol` into that module's descriptor clone.
    registers_formatter: FormatterReg | None = None
    # Resident-only references resolved AFTER the platform runtime link.
    # (local defsym name, DRAM unit label, symbol defined by that unit).
    # Each local name must have a defsyms value for the author reference and
    # first placement link. That value is never a fallback in a final image:
    # the provider must exist, and relinking must preserve size and exports.
    runtime_refs: tuple[tuple[str, str, str], ...] = ()
    # Zero-initialized data allowed to change before the boot-check handoff.
    # (symbol defined in this DRAM unit, byte length). The verifier resolves
    # ownership and section bounds from the linked object/map, rejects overlap
    # and nonzero initial bytes. Module gates must check the resulting values.
    boot_mutable: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        if self.registers_formatter is not None and not (
                self.dram and self.registers_formatter.symbol):
            raise ValueError(f"Linked({self.label!r}): registers_formatter needs "
                             f"dram=True and a FormatterReg.symbol")
        if self.boot_mutable:
            if not self.dram or self.loader:
                raise ValueError(f"Linked({self.label!r}): boot_mutable requires a DRAM unit")
            seen = set()
            for item in self.boot_mutable:
                if (not isinstance(item, tuple) or len(item) != 2
                        or not isinstance(item[0], str) or not item[0]
                        or type(item[1]) is not int or item[1] <= 0):
                    raise ValueError(f"Linked({self.label!r}): boot_mutable needs (symbol, positive size)")
                if item[0] in seen:
                    raise ValueError(f"Linked({self.label!r}): duplicate boot_mutable symbol")
                seen.add(item[0])
        names = [n for n, _v in self.defsyms]
        if len(names) != len(set(names)):
            raise ValueError(f"Linked({self.label!r}): a defsym name declared twice")
        if self.runtime_refs:
            if self.dram or self.loader:
                raise ValueError(f"Linked({self.label!r}): runtime_refs require a resident unit")
            refs = [ref[0] for ref in self.runtime_refs if len(ref) == 3]
            if len(refs) != len(self.runtime_refs) or any(
                    not all(isinstance(v, str) and v for v in ref) for ref in self.runtime_refs):
                raise ValueError(f"Linked({self.label!r}): runtime_refs need three nonempty names")
            if len(refs) != len(set(refs)) or not set(refs) <= set(names):
                raise ValueError(f"Linked({self.label!r}): runtime_refs need distinct declared defsyms")
        if self.reference is not None and not callable(self.reference):
            reference_shape(self.label, self.reference)

    def reference_for(self, modules) -> tuple[int, str] | None:
        """(address, sha256) of the author's build, if this selection has one."""
        if self.reference is None:
            return None
        ref = self.reference(modules) if callable(self.reference) else self.reference
        if ref is None:
            return None
        return reference_shape(self.label, ref)


def reference_shape(label: str, ref) -> tuple[int, str]:
    """`ref` as (address, sha256), or ValueError naming the unit."""
    if not (isinstance(ref, tuple) and len(ref) == 2 and isinstance(ref[0], int)
            and isinstance(ref[1], str) and len(ref[1]) == 64
            and all(c in "0123456789abcdef" for c in ref[1])):
        raise ValueError(f"Linked({label!r}): reference must be (address, sha256 hex), "
                         f"got {ref!r}")
    return ref


@dataclass(frozen=True)
class Detour:
    """A stock instruction rewritten to reach a linked unit's symbol.

    `kind`: "jmp" (the stub replays what it displaced and jumps back or on;
    the common case), "jsr" (the stub returns), or "lea" (the six-byte
    `lea abs.l,An` at `site` keeps its opcode and gets the symbol as its
    operand -- midisc's SAVE_ALL). `expect` is stock bytes at `site`, whole
    instructions. `pad_to` = total bytes to overwrite: the six-byte
    instruction then `nop`s, so a displaced span longer than six is not
    left half-rewritten (midisc's 8/10-byte sites); None writes six.
    `target` names a STOCK address instead of a symbol (midisc's
    TRACK_GATE/PAGE_GATE jump straight to stock code)."""

    site: int
    expect: bytes
    unit: str = ""                       # Linked.label ("" with `target`)
    symbol: str = ""
    note: str = ""
    kind: str = "jmp"
    target: int | None = None
    pad_to: int | None = None

    def __post_init__(self):
        written = self.pad_to or 6
        if len(self.expect) < written:
            raise ValueError(
                f"Detour at 0x{self.site:08x} ({self.note or self.symbol}): "
                f"expect is {len(self.expect)} bytes, the detour writes "
                f"{written}; the build asserts only `expect`, so the other "
                f"{written - len(self.expect)} would be overwritten unchecked")


@dataclass(frozen=True)
class TableGrow:
    """A stock pointer array relocated into free space with entries added,
    and every reference to the old array repointed -- busscreen's
    menu-state-table move, generalised. `old` is the stock array (`count`
    u32 entries), `symbols` the (unit, symbol) pairs to add, `refs` the
    (address, expected old-array u32) sites rewritten to the new address.
    The new array floats.

    `insert_at` places the symbols, as one block in declared order, before
    stock entry `insert_at`; None (or `count`) appends them. An insert
    renumbers every stock entry from `insert_at` up: stock code that
    indexes the array by a constant, and an index stored in a Part or a
    project, then names a different entry. The ledger refuses two modules
    growing one stock array."""

    label: str
    old: int
    count: int
    symbols: tuple[tuple[str, str], ...]
    refs: tuple[tuple[int, int], ...]
    insert_at: int | None = None

    def __post_init__(self):
        if self.insert_at is not None and not 0 <= self.insert_at <= self.count:
            raise ValueError(f"TableGrow({self.label!r}): insert_at {self.insert_at} is "
                             f"outside 0..{self.count}")

    def entries(self, stock: list[int], added: list[int]) -> list[int]:
        """The grown array: `stock` (the `count` entries read from the
        image) with `added` (the resolved symbols) placed at `insert_at`."""
        at = self.count if self.insert_at is None else self.insert_at
        return list(stock[:at]) + list(added) + list(stock[at:])


@dataclass(frozen=True)
class Poke:
    """A fixed-address rewrite of existing bytes, asserted first."""

    addr: int
    expect: bytes
    write: bytes
    note: str = ""


@dataclass(frozen=True)
class Keep:
    """Bytes this module relies on staying stock, claimed without writing.

    The ledger refuses any other module's write that overlaps them (a
    poke, detour, hook, cave, table or symbol ref, emit poke or runtime
    write); two modules keeping overlapping bytes compose when their
    `expect` agrees. The build asserts `expect` against the stock image and
    again against the finished image, so a write the ledger cannot see --
    a floating cave or grown table landing here, a menu clone, an arena
    literal -- is refused too. Writes made at run time by DRAM code are
    not in the image and are not checked."""

    addr: int
    expect: bytes
    note: str = ""


@dataclass(frozen=True)
class SymbolRef:
    """Rewrite one stock u32 data pointer to a linked symbol.

    Unlike a Detour this emits no opcode: descriptor tables and callback
    slots contain the address itself. The stock value is asserted before
    the symbol (plus an optional byte addend) is written.
    """

    addr: int
    expect: int
    unit: str
    symbol: str
    note: str = ""
    addend: int = 0


@dataclass(frozen=True)
class ArenaReserve:
    """Arena bytes a module uses at a fixed address without a link symbol:
    REMIX SWITCH's image stage, Analog BD's pre-boot upload scratch. `at`
    and `size` are on the cached alias, inside stock's audio page arena.
    MEMORY sizes the platform's reserve to reach past every one, and the
    build refuses one that overlaps the runtime, its stage, its .bss or a
    DramRegion."""

    label: str
    at: int
    size: int

    def __post_init__(self):
        from remix import arena
        if self.size <= 0:
            raise ValueError(f"ArenaReserve {self.label}: size must be positive")
        if not arena.BASE <= self.at < self.at + self.size <= arena.END:
            raise ValueError(f"ArenaReserve {self.label}: 0x{self.at:08x}+{self.size:#x} is not "
                             f"inside the audio page arena 0x{arena.BASE:08x}..0x{arena.END:08x}")

    @property
    def end(self) -> int:
        return self.at + self.size


@dataclass(frozen=True)
class DramRegion:
    """Uninitialised DRAM a module's DRAM units name by `symbol`.

    Placed by the platform build at the TOP of the platform's arena reserve
    (sized per remix by MEMORY, modules/memory), stacked downward in
    declaration order below any ArenaReserve, and handed to the link as
    `--defsym symbol=address`. The build refuses when the runtime, its
    loader stage or its .bss reach the lowest region. The loader never
    writes these bytes and nothing clears them: a region must not need
    initial contents. STEM REC's ring (8 MiB since piece 5) and its task's
    stack are the first users (git show 4d2d6456:docs/superpowers/specs/
    2026-09-10-stem-rec-poc-design.md, section 5)."""

    symbol: str
    size: int
    align: int = 16

    def __post_init__(self):
        if self.size <= 0:
            raise ValueError(f"DramRegion {self.symbol}: size must be positive")
        if self.align <= 0 or self.align & (self.align - 1):
            raise ValueError(f"DramRegion {self.symbol}: align must be a power of two")


@dataclass(frozen=True)
class Override:
    """This module's own claim at `site` stands in for another module's
    Detour, SymbolRef, Poke or TableGrow ref there -- the way two mods that
    hook one stock instruction, or repoint one stock word, get to share it.
    A BRIDGE module carries a stub (or a table) that does what both did, in
    an order that respects each one's protocol, and declares an Override per
    write it replaces: `module` is the other module's key. The build skips
    the overridden write; the ledger treats the site as the bridge's; the
    overridden module must be in the remix and must claim `site`, or the
    override is refused.
    """

    site: int
    module: str


SELECTABLE = frozenset({"dsp", "dsp_overrides", "linked", "dram_regions", "detours", "symbol_refs", "overrides", "pokes", "tables", "claims",
                        "gates"})


def apply_select(m, keys):
    """`m` with its Module.select applied for a selection of module `keys`.
    The same keys give the same module, so applying it twice is harmless."""
    if m.select is None:
        return m
    over = m.select(frozenset(keys))
    if set(over) - SELECTABLE:
        raise ValueError(f"{m.name}: select may only set {', '.join(sorted(SELECTABLE))}")
    return dataclasses.replace(m, **over)


@dataclass(frozen=True)
class DspOverride:
    """This bridge stands in for another module's DspHook at `site`: the DSP form of Override.
    The build does not plant the overridden module's jsr there. A Remix.window_demand hook at the
    site gets a resident stub that runs its own body when loaded and then jumps to the overridden
    hook's entry (docs/contributing/DEMAND_LOADER.md); a resident harvested section carrying the
    `$fab3e0` chain literal jumps past the overridden hook's two-word displaced instruction replay
    on its own non-matching path (SAWWW chaining into OCTA303 SEAM at P:0x39c / 0x1a2). `site` is
    one int for every payload or {"A": addr, "B": addr}, as DspHook.site."""

    site: int | Mapping[str, int]
    module: str

    def __post_init__(self):
        if isinstance(self.site, Mapping):
            object.__setattr__(self, "site", MappingProxyType(dict(self.site)))
            if not self.site or set(self.site) - {"A", "B"}:
                raise ValueError(f"DspOverride of {self.module!r}: site keys are payload tags A/B")

    def site_on(self, payload: str):
        """The site on that payload, or None where the override does not apply."""
        return self.site.get(payload) if isinstance(self.site, Mapping) else self.site


@dataclass(frozen=True)
class Module:
    """One contribution, as declared by modules/<name>/manifest.py."""

    name: str                    # directory slug, e.g. "busverb"
    key: str                     # build/report identifier, e.g. "REVERB SERVER"
                                 # -- REPORT-VISIBLE: verify_delay and
                                 # verify_roll parse it out of build stdout,
                                 # so it is API, not a label
    kind: Kind
    doc: str                     # one line for the module index
    menu: MenuEntry | None = None
    params: tuple[Param, ...] = ()
    dsp: DspSection | None = None
    cf_patches: tuple[CavePatch, ...] = ()
    claims: Claims | None = None
    harness: Harness | None = None
    # Linker-backed ColdFire code (schema.Linked): units the build assembles
    # and links where it places them, wired in by symbol (Detour), plus
    # relocated-and-grown stock tables and plain asserted pokes.
    linked: tuple[Linked, ...] = ()
    # Uninitialised DRAM this module's linked units name by symbol
    # (schema.DramRegion) -- requires at least one dram=True Linked unit,
    # since a region with no unit to name it can never be referenced.
    dram_regions: tuple[DramRegion, ...] = ()
    # Fixed-address arena bytes (schema.ArenaReserve); MEMORY's reserve
    # reaches past them.
    arena_reserves: tuple[ArenaReserve, ...] = ()
    detours: tuple[Detour, ...] = ()
    tables: tuple[TableGrow, ...] = ()
    symbol_refs: tuple[SymbolRef, ...] = ()
    pokes: tuple[Poke, ...] = ()
    # Stock bytes this module relies on and does not write (schema.Keep).
    keeps: tuple[Keep, ...] = ()
    # Claims of OTHER modules this module's own stand in for
    # (schema.Override) -- a bridge chaining two mods' hooks at one site.
    overrides: tuple[Override, ...] = ()
    # DspHooks of OTHER modules this one stands in for (schema.DspOverride) -- the DSP bridge.
    dsp_overrides: tuple[DspOverride, ...] = ()
    # Module KEYS this one is meaningless without -- a bridge whose overrides
    # skip another module's writes on the promise that a third module's
    # stubs stand at those sites (scenes-p2-kits). The ledger refuses a
    # remix that selects it without them.
    requires: tuple[str, ...] = ()
    # (module KEY, why) for modules this one must never share an image with
    # although no byte overlaps -- two designs of one behaviour. The ledger
    # refuses the pair by name with the reason; the registry refuses a key
    # no module has.
    conflicts: tuple[tuple[str, str], ...] = ()
    # Module KEYS that must not share an image WITHOUT this one: a bridge for
    # two modules whose claims never overlap but whose behaviours do. The
    # ledger refuses a selection holding every key here and not this module;
    # registry.remix appends it to such a selection. Each key is also in
    # `requires`.
    joins: tuple[str, ...] = ()
    # Which slot carries the MODE select, and what each of its positions
    # renames and re-defaults. Empty for a single-engine module.
    mode_slot: int | None = None
    mode_views: tuple[ModeView, ...] = ()
    name_selects: tuple[NameSelect, ...] = ()
    # ---- the module index (modules/README.md, `make docs`) ----------------
    # The selftest requires category, author and author_url on every non-stock
    # module; the index is rendered from them (tools/remix/index.py --write)
    # and verify_docs refuses a stale copy. evidence is optional: the form
    # gates (dsp_forms, cf_forms) read its level.
    category: Category | None = None
    author: str = ""             # a GitHub handle or a name, as the table credits it
    author_url: str = ""         # the author's repository or profile
    coauthors: tuple[tuple[str, str], ...] = ()   # (name, profile URL) of each further credited person
    evidence: tuple[Evidence, ...] = ()   # schema.Evidence, optional; the form gates read the strongest level
    proof: Proof | None = None            # old form, submodule manifests only: becomes `evidence` (from_proof)
    proof_note: str = ""
    # Not for a release image: a probe, or an effect that has not run on a
    # unit. In a remix under remixes/test, verify_dsp_forms reports this
    # module's forms that have no stock site, register row or unit run
    # instead of refusing them; in any other remix it refuses them.
    bench_only: bool = False
    # ---- the checks (make check, make accept) ------------------------------
    # The verifiers `make check` runs when a remix carries this module
    # (schema.Gate). Shared gates -- the ledger selftest, the menu, the
    # dirty-state render, the set under the port -- stay in the Makefile.
    gates: tuple[Gate, ...] = ()
    # Every knob at its DEAREST setting, by the Param's own name: the modes
    # the pricer calls the worst loop, and the knobs that gate work (a send
    # at 0 registers nothing, MIX 0 short-circuits a stage) at their
    # maximum. The pressure render (tools/harness/pressure.py) and the
    # stress fixture (tools/harness/stress_project.py) read it; a DSP
    # module without one BLOCKS `make accept` for every remix that carries
    # it, by name, rather than being rendered at defaults. Validated
    # against `params` at load, so a knob rename refuses the build instead
    # of failing a fixture after the merge (PR #396 on #415).
    dear: dict[str, int] = field(default_factory=dict)
    # DSP work outside the FX pricer (for example a CF-registered source).
    # An explicit gap must block pressure qualification, never report N/A.
    pressure_blocker: str = ""
    # A DSP SOURCE MACHINE: repo-relative path of a script whose
    # integrate(img, stock) -> (pre-boot payloads, pokes, log) writes the
    # machine's DSP code into both payloads, last, after every DSP pass
    # (build_bus.py; ANALOG BD's tools/build/ab_image.py is the first).
    # Such a machine owns the source seam and SPRING REV's words: the build
    # refuses a remix with two, with SPRING REV, or with any DspSection.
    dsp_source: str = ""
    # ---- settings (docs/specs/BRAIN.md section 4.1) --------------------
    # The id the module's settings and stored defaults are filed under, and
    # the settings themselves. tools/remix/brain.py resolves them for a
    # remix; modules/<name>/brain.lock holds the released keys.
    store: Store | None = None
    settings: tuple[Setting, ...] = ()
    # The module's function is stored state: the build refuses it in a
    # remix without the BRAIN module, by name.
    requires_brain: bool = False
    # CODE CHOSEN BY A SETTING: variant(values) -> {field: value}, given the
    # module's Apply.BUILD settings resolved for the remix ({name: value},
    # an Option as its label). registry.bound() applies it once per remix,
    # so every reader of `linked`, `dsp`, `detours` or `gates` sees the
    # chosen code without asking (modules/usb is the first).
    variant: object | None = None
    # Optional build-time subscription selection: select(frozenset(module keys))
    # returns linked, detours, symbol_refs, overrides, pokes, tables, claims and gates (SELECTABLE).
    # registry.bound applies it after settings, and ledger.check applies it to
    # any selection it is given, so claims, linking, installation, image gates,
    # the matrix and the remixer all see the same subset. It must be
    # deterministic, depend only on the keys, and must not modify the registry
    # or filesystem.
    select: object | None = None
    # CODE THAT THE BUILD DROPS WHEN IT CANNOT BE NEEDED: dsp_if(fixed) ->
    # bool, given {setting name: value} of the module's settings that are
    # fixed in the image (Apply.BUILD, pinned, or any setting of a remix
    # without BRAIN; an Option as its label). False drops the module's DSP
    # section (registry.bound()). modules/usb places its inject only when IN
    # could be on.
    dsp_if: object | None = None
    # The values a bound module was built with ({name: value}); empty on an
    # unbound one. An `include` callable reads them from the selection.
    build_values: Mapping = field(default_factory=dict, hash=False, compare=False)

    def bind(self, values: Mapping) -> "Module":
        """This module with its Apply.BUILD settings fixed to `values`."""
        over = self.variant(dict(values)) if self.variant is not None else {}
        bad = set(over) - {f.name for f in dataclasses.fields(self)} | ({"key", "name", "store", "settings"} & set(over))
        if bad:
            raise ValueError(f"{self.name}: variant returns {sorted(bad)}, which a variant may not set")
        return dataclasses.replace(self, build_values=MappingProxyType(dict(values)), **over)

    def write_spans(self):
        """Every fixed-address write this module declares, as (kind, start,
        length, label): pinned caves (`len(pinned)`), cave hooks
        (`len(hook_stock)`, at least the six-byte jsr), detours (the
        larger of `expect` and `pad_to` or six), table refs and symbol refs
        (four bytes), plain pokes. Floating caves and emit() pokes depend on
        placement and are the ledger's to evaluate."""
        for c in self.cf_patches:
            if c.cave_addr is not None:
                yield "cave", c.cave_addr, c.claim_len, c.label
            if c.hook_addr is not None:
                yield "hook", c.hook_addr, max(len(c.hook_stock), 6), c.label
        for d in self.detours:
            yield "detour", d.site, max(len(d.expect), d.pad_to or 6), d.note or d.symbol
        for t in self.tables:
            for addr, _old in t.refs:
                yield "table ref", addr, 4, t.label
        for r in self.symbol_refs:
            yield "symbol ref", r.addr, 4, f"{r.unit}:{r.symbol} ({r.note or hex(r.addr)})"
        for p in self.pokes:
            yield "poke", p.addr, len(p.expect), p.note or hex(p.addr)

    def __post_init__(self):
        if self.proof is not None and not self.evidence:
            object.__setattr__(self, "evidence", (from_proof(self.proof, self.proof_note, getattr(self, "author", "")),))
        for need in self.requires:
            if need in {k for k, _why in self.conflicts}:
                raise ValueError(f"{self.name}: {need!r} is in both requires and conflicts")
        for other, _why in self.conflicts:
            if other == self.key:
                raise ValueError(f"{self.name}: declares a conflict with itself")
        if self.joins and (len(self.joins) < 2 or set(self.joins) - set(self.requires)):
            raise ValueError(f"{self.name}: joins names at least two modules, each also in requires")
        for k in self.keeps:
            for kind, start, length, label in self.write_spans():
                if start < k.addr + len(k.expect) and k.addr < start + length:
                    raise ValueError(
                        f"{self.name}: keeps 0x{k.addr:08x} ({k.note or 'kept bytes'}) "
                        f"and writes it ({kind} {label} at 0x{start:08x})")
        if self.params and len(self.params) != 12:
            raise ValueError(f"{self.name}: expected 12 param slots, "
                             f"got {len(self.params)}")
        if self.settings and self.store is None:
            raise ValueError(f"{self.name}: settings without a Store to file them under")
        if self.variant is not None and not any(s.apply is Apply.BUILD for s in self.settings):
            raise ValueError(f"{self.name}: a variant with no Apply.BUILD setting to choose it")
        for attr in ("key", "name"):
            seen = [getattr(s, attr) for s in self.settings]
            dup = sorted({v for v in seen if seen.count(v) > 1}, key=str)
            if dup:
                raise ValueError(f"{self.name}: two settings with {attr} {dup[0]!r}")
        pkeys = [p.key for p in self.params if p.key is not None]
        dup = sorted({k for k in pkeys if pkeys.count(k) > 1})
        if dup:
            raise ValueError(f"{self.name}: two params with key {dup[0]}")
        if pkeys:
            bare = [i for i, p in enumerate(self.params) if p.active and p.key is None]
            if bare:
                raise ValueError(f"{self.name}: drawn slot{'s' if len(bare) > 1 else ''} "
                                 f"{', '.join(map(str, bare))} carr{'y' if len(bare) > 1 else 'ies'} "
                                 f"no key while others do: key every drawn slot")
        if self.mode_views and self.mode_slot is None:
            raise ValueError(f"{self.name}: mode_views without a mode_slot")
        if self.mode_slot is not None:
            if self.mode_slot not in STEPPED_ONLY:
                raise ValueError(
                    f"{self.name}: mode_slot {self.mode_slot} -- a select can "
                    f"only sit on slot {', '.join(map(str, STEPPED_ONLY))}")
            _cnt = self.params[self.mode_slot].count if self.params else None
            _seen = set()
            for v in self.mode_views:
                if v.mode in _seen:
                    raise ValueError(f"{self.name}: two views for mode {v.mode}")
                _seen.add(v.mode)
                if _cnt is not None and v.mode >= _cnt:
                    raise ValueError(
                        f"{self.name}: a view for mode {v.mode}, but the "
                        f"select has {_cnt} positions")
                for slot, val in v.defaults.items():
                    _c = self.params[slot].count if self.params else None
                    if _c is not None and val >= _c:
                        raise ValueError(
                            f"{self.name}: mode {v.mode} defaults slot {slot} "
                        f"to {val}, past its {_c} positions")
        _name_slots = set()
        for select in self.name_selects:
            if select.slot in _name_slots or select.slot == self.mode_slot:
                raise ValueError(f"{self.name}: duplicate name selector on slot "
                                 f"{select.slot}")
            _name_slots.add(select.slot)
            if select.slot not in STEPPED_ONLY:
                raise ValueError(
                    f"{self.name}: name selector {select.slot} -- a select can "
                    f"only sit on slot {', '.join(map(str, STEPPED_ONLY))}")
            _cnt = self.params[select.slot].count if self.params else None
            _seen = set()
            for v in select.views:
                if v.defaults:
                    raise ValueError(
                        f"{self.name}: name selector {select.slot} view {v.mode} "
                        f"has defaults; only mode_slot may apply defaults")
                if v.mode in _seen:
                    raise ValueError(
                        f"{self.name}: name selector {select.slot} has two views "
                        f"for value {v.mode}")
                _seen.add(v.mode)
                if _cnt is not None and v.mode >= _cnt:
                    raise ValueError(
                        f"{self.name}: name selector {select.slot} has a view "
                        f"for value {v.mode}, but the select has {_cnt} positions")
        if (self.menu is not None and self.kind is not Kind.STOCK
                and self.menu.fx2_id in STOCK_FX2_IDS
                and not self.menu.replaces):
            raise ValueError(
                f"{self.name}: fx2 id 0x{self.menu.fx2_id:02x} belongs to a "
                f"STOCK effect -- the dispatch tables are shared with FX1, so "
                f"this id would hijack that effect on both menus (see "
                f"STOCK_FX2_IDS). Declare MenuEntry(replaces=\"<KEY>\") if "
                f"that is what you mean. Free ids: "
                f"{', '.join(f'0x{i:02x}' for i in FREE_FX2_IDS)}")
        if self.menu is not None and self.menu.replaces:
            if self.kind is Kind.STOCK:
                raise ValueError(f"{self.name}: a STOCK entry cannot replace "
                                 f"anything -- it IS the stock effect")
            if self.menu.fx2_id not in STOCK_FX2_IDS:
                raise ValueError(
                    f"{self.name}: replaces={self.menu.replaces!r} but fx2 id "
                    f"0x{self.menu.fx2_id:02x} is not a stock effect's -- a "
                    f"replacement must carry the id it replaces, or the stock "
                    f"effect stays and yours is a separate row")
        if self.menu is not None and self.menu.stock_dsp and (
                self.dsp is None or not self.dsp.hooks):
            raise ValueError(f"{self.name}: stock_dsp keeps {self.menu.replaces}'s "
                             f"dispatch entry, so its DspSection is reached only "
                             f"through DspHooks and must declare at least one")
        if self.menu is not None and self.menu.dsp_of and self.dsp is not None:
            raise ValueError(f"{self.name}: dsp_of={self.menu.dsp_of!r} runs that module's code, so it "
                             f"declares no DspSection of its own")
        if self.dsp is not None and self.menu is None and not self.dsp.hooks:
            raise ValueError(f"{self.name}: DSP code with no menu entry and no "
                             f"DspHook is unreachable -- nothing dispatches it")
        if self.kind is Kind.STOCK and (self.dsp is not None or self.cf_patches):
            raise ValueError(f"{self.name}: a STOCK entry carries no code or "
                             f"caves -- they are already in the image (its "
                             f"params are READ from the stock descriptor, "
                             f"never written)")
        if self.dram_regions and not any(u.dram for u in self.linked):
            raise ValueError(f"{self.name}: declares DRAM regions but has no "
                             f"DRAM unit to name them")
        # A stepped select on page 1 was refused until 16 Sep 2026 (no module
        # had drawn one there; stock's selects are all on page 2). BusVerb's
        # SHFT is the first (page-1 slot 4, linked to SHMR); image 29 drew it
        # with its words on the unit.
        if self.dear:
            if self.dsp is None:
                raise ValueError(f"{self.name}: dear settings on a module with no DSP code")
            km = self.knob_map()
            for nm, val in self.dear.items():
                if nm not in km:
                    raise ValueError(f"{self.name}: dear names knob {nm!r}; its knobs are "
                                     f"{', '.join(km) or 'none'}")
                cnt = self.params[km[nm]].count or 128
                if not isinstance(val, int) or not 0 <= val < cnt:
                    raise ValueError(f"{self.name}: dear {nm}={val!r} is outside 0..{cnt - 1}")
        seen_scripts = set()
        for g in self.gates:
            if not isinstance(g, Gate):
                raise ValueError(f"{self.name}: gates holds {g!r}, not a schema.Gate")
            if g.script in seen_scripts:
                raise ValueError(f"{self.name}: gate {g.script} listed twice")
            seen_scripts.add(g.script)

    def view_for(self, mode: int):
        """The ModeView for a MODE value, or None. Unknown values fall back
        to the declared names, the same way every mode decode on the DSP side
        treats an unexpected select as its default engine."""
        for v in self.mode_views:
            if v.mode == mode:
                return v
        return None

    def name_views_for(self, slot: int) -> tuple[ModeView, ...]:
        """Rename views driven by `slot`, including the primary MODE slot."""
        if slot == self.mode_slot:
            return self.mode_views
        for select in self.name_selects:
            if select.slot == slot:
                return select.views
        return ()

    def knob_map_in(self, mode: int | None = None) -> dict[str, int]:
        """knob_map(), but with this MODE's renames applied. The remixer draws
        from here and the ColdFire cave is emitted from the same table, so the
        panel and the bench cannot drift apart."""
        base = self.knob_map()
        v = self.view_for(mode) if mode is not None else None
        if v is None:
            return base
        by_slot = {sl: nm for nm, sl in base.items()}
        by_slot.update({sl: nm.decode("latin1") for sl, nm in v.names.items()})
        return {nm: sl for sl, nm in by_slot.items()}

    def knob_map_all(self) -> dict[str, int]:
        """Every name a slot answers to: its own, plus each MODE view's alias.
        The test harness resolves `--set SCTR=40` through this, so a name the
        panel prints is a name the bench accepts."""
        out = dict(self.knob_map())
        for v in self.mode_views:
            for slot, nm in v.names.items():
                out.setdefault(nm.decode("latin1"), slot)
        return out

    def canon_name(self, slot: int) -> str:
        """The Param's OWN name for a slot -- what knob values are stored
        under, whatever the current mode calls it."""
        for nm, sl in self.knob_map().items():
            if sl == slot:
                return nm
        return ""

    @property
    def active_params(self) -> list[int]:
        """Slots the manifest declares drawn (active=True), in index order.
        A slot in inherited_enable is drawn or not as its donor's is."""
        return [i for i, p in enumerate(self.params) if p.active]

    @property
    def inherited_enable(self) -> tuple[int, ...]:
        """Slots whose enable nibble (draw and link bits) is the donor's:
        active=None on a MenuEntry(stock_dsp=True) clone. Empty params are
        twelve Param()s."""
        if self.menu is None or not self.menu.stock_dsp:
            return ()
        if not self.params:
            return tuple(range(12))
        return tuple(i for i, p in enumerate(self.params) if p.active is None)

    @property
    def linked_params(self) -> list[int]:
        """Slots whose enable nibble carries the link element (bit 1): the
        knob is bracketed to the one on its left."""
        out = []
        for i, p in enumerate(self.params):
            if not p.link:
                continue
            if i % 6 in (0, 3) or not self.params[i - 1].active:
                raise ValueError(f"{self.key}: slot {i} ({p.name!r}) links to "
                                 f"the left but has no drawn knob there in its row")
            out.append(i)
        return out

    @property
    def stepped_slots(self) -> tuple[int, ...]:
        return tuple(i for i, p in enumerate(self.params)
                     if p.formatter in (Formatter.STEPPED, Formatter.WIDE_STEPPED))

    @property
    def plain_slots(self) -> tuple[int, ...]:
        """Knobs drawn as the stock numeric dial: the build zeroes both
        formatter words whatever the donor's slot drew. Until 5 Oct 2026 the
        zeroing ran only for a module with a stepped slot; CF METER's SRC on
        FILTER's bipolar slot 3 drew as a balance dial."""
        return tuple(i for i, p in enumerate(self.params)
                     if p.formatter is Formatter.PLAIN)

    @property
    def wide_stepped_slots(self) -> tuple[int, ...]:
        """Labelled selects whose values use the full 128-position dial arc.

        The build installs one shared renderer hook for every such slot in a
        remix; modules do not own or duplicate the stock dial detour.
        """
        return tuple(i for i, p in enumerate(self.params)
                     if p.formatter is Formatter.WIDE_STEPPED)

    @property
    def bipolar_slots(self) -> tuple[int, ...]:
        """Knobs drawn as a balance dial, -64..+63 around 64 (the DSP still
        reads 0..127): SPRING BAL's renderer triple, verified only as
        build-time bytes until the first flash shows it."""
        return tuple(i for i, p in enumerate(self.params)
                     if p.formatter is Formatter.BIPOLAR)

    @property
    def is_cf_patch(self) -> bool:
        return bool(self.cf_patches)

    @property
    def is_stock(self) -> bool:
        """A stock FX2 effect kept in the chooser: nothing is cloned, placed
        or measured for it; the build only writes its list row and cursor
        position."""
        return self.kind is Kind.STOCK

    def knob_map(self) -> dict[str, int]:
        """Return the declared panel label-to-slot mapping."""
        return {p.name.decode(): i for i, p in enumerate(self.params)
                if p.name}


# ---- fallback to the firmware's NONE ---------------------------------------
# NO_FALLBACK maps unimplemented ids to the firmware's NONE descriptor and
# the payload's null DSP stub. This uses no DSP words and one chooser row.
# It is valid only when the selection has no bus participant. Bus rotation
# and accumulator clearing run on the first core-0 participant each block;
# without one, a server could read stale accumulators. registry.remix()
# enforces this restriction.
#
# ⚠️ AND IT CANNOT BE SETTLED LOCALLY EITHER WAY: dsp_host is single-core, so
# no local test can reproduce a bus timing defect (AGENTS.md). The refusal is
# what keeps the question off the table rather than answered by inference.
NO_FALLBACK = "NONE"


def on_the_bus(mod) -> bool:
    """Does this module take part in the cross-core bus, either end?"""
    h = getattr(mod, "harness", None)
    return h is not None and (h.is_server or h.bus_client)


# The three the project has always harvested, and what `x` offers when a
# selection has nowhere to place: the biggest stock effects, and FX2-only, so
# taking them costs FX1 nothing.
#
# ⚠️ THIS IS NOT A FIELD ANY MORE. Which effects a remix gives up is DERIVED
# from its two choosers -- an effect on neither is one it does not want, and
# "remove from the chooser" and "harvest" were the same act described twice
# (stock.harvested). It reproduces every shipped remix exactly, because FX1
# lists ten of the thirteen and the reverbs are FX2-only.
DEFAULT_HARVEST = ("PLATE REV", "SPRING REV", "DARK REV")


@dataclass(frozen=True)
class Remix:
    """A named selection of modules, composed into one firmware image.

    `modules` is ordered, and for modules that appear in the FX2 chooser that
    order IS their row on the panel. Modules with no menu entry (a ColdFire
    patch, say) may sit anywhere in the list; they are filtered out where a
    chooser order is wanted.

    STOCK effects are listed by the same keys ("FILTER", "CHORUS", ...):
    tools/remix/stock.py. A stock effect NOT listed is not removed from the
    image -- its code, descriptor and dispatch stay stock, so an old project
    that selects it still runs it -- it just has no chooser row, which is
    what every remix did to all fourteen of them before. An effect on
    neither chooser gives up its words (stock.harvested); the three reverbs
    are the default room, and a listed effect the placer reaches is refused
    by the build.

    THE FALLBACK IS NOT OPTIONAL, and it is the question a selective build
    forces. The FX2 chooser is one list shared by all eight tracks, and a
    saved project can carry an id this image does not implement -- because
    the remix left that module out, or because specialization put its engine
    on the other core. That id must still dispatch to SOMETHING; left alone
    it runs whatever code now occupies the address. Pointing it at a module
    that passes audio degrades in the useful direction, which is why the
    default is the send client: a track that selects a missing effect becomes
    a send rather than silence or noise.
    """

    name: str
    doc: str
    modules: tuple[str, ...]
    fallback: str                # module KEY that unimplemented ids alias to,
                                 # or NO_FALLBACK for the firmware's own NONE
    # ---- the remix index (remixes/README.md, `make docs`) -----------
    family: str = ""             # "rig", "effects", "mods", "reference"
    evidence: tuple[Evidence, ...] = ()   # schema.Evidence; as a module's
    proof: Proof | None = None            # old form: becomes `evidence` (from_proof)
    proof_note: str = ""
    # The name REMIX SWITCH shows for the image and its .RMX file is
    # `<image_name or name> <BUILD>`, upper case, at most 15 characters
    # (tools/remix/brain.py image_name). Left empty, the remix's own name is
    # cut to fit and the tail is lost: remixes that share their first 12
    # characters then share a file name and overwrite each other on the card.
    # Set it (at most 12 characters, A-Z 0-9 space . _ -) where they do;
    # selftest refuses two remixes with the same final name.
    image_name: str = ""
    # ---- which of them ALSO get a row on FX1 ------------------------------
    # THE OTHER HALF OF "BOTH SLOTS", and it belongs to the REMIX rather than
    # to the module: which menu an effect appears on is a composition choice,
    # like the chooser order beside it, not a property of the code. The DSP
    # dispatch is ONE table indexed by the raw id and shared by both menus,
    # so a listed module's code ALREADY runs from FX1 -- what this adds is
    # the panel side, which stock keeps in FX1's own tables.
    #
    # IT COSTS NO WORDS. Four bytes of cave per row, plus FX1's chooser list
    # relocated into the cave (it ends at 0x400d608c with FX2's beginning at
    # 0x400d6090, so it cannot grow in place -- tools/build/build_fx1.py proved the
    # move standalone against the stock image). What it does cost is CYCLES:
    # an FX1 effect runs on a track that is already running an FX2 one, so
    # the worst per-core load can gain four more copies of it. cycle_count.py
    # prices that, and the remixer's Budget row is where to look first.
    #
    # ⚠️ A `replaces` MODULE IS ALREADY ON FX1 and must not be listed here:
    # it inherits the stock effect's row and has both of FX1's tables
    # repointed in place, so a second row would list it twice.
    #
    # ⚠️ ONLY A BUFFER-FREE INSERT MAY TAKE ONE. `state.fx1_hazard()` is the
    # single statement of why, read by both the remixer and build_bus.py, and
    # it refuses three classes:
    #
    #   * A module that reads the host's allocator (`x:>$213`). FX1 and FX2
    #     keep SEPARATE allocator tables at different sizes (measured, X:0x255
    #     in both payloads): an FX2 slot is 16,384 words, an FX1 slot 3,072.
    #     ⚠️ This is not theoretical and it is not new -- docs/firmware/DSP.md's "wrong
    #     claim 1" is this exact failure, bisected on hardware: a 16K layout
    #     at an FX1 base "runs to 0x53ff, through the other FX1 buffers and
    #     into FX2 slot 0".
    #   * A module with FIXED buffers in the FX2 region (BusVerb,
    #     BusDelay). An FX1 instance still writes to Y:0x4000 and up, i.e.
    #     into some other track's FX2 buffer. The hazard exists on FX2 too --
    #     it is why such a module is one per core -- but an FX1 row
    #     doubles the slots it can be reached from, a second instance on the
    #     SAME track included.
    #   * A bus SERVER, which is one per core by design (SPEC places one
    #     engine per payload). A second instance on a core is the open
    #     "duplicate instances corrupt audio after ~5.45 s" item.
    #
    # What is left is exactly the INSERT class (Spectrum, Character) -- and
    # SEND, which is buffer-free (untested there, but nothing measured
    # argues against it).
    # PLACED BUT NOT LISTED. Each key here is carried by the image -- code,
    # id, descriptor clone -- and takes NO CHOOSER ROW, with its twelve
    # parameter names blanked so the track page it lands on draws no knobs.
    #
    # This is how an effect stops being a per-track choice and becomes part
    # of the instrument: the two bus engines are hosted by the project stamp,
    # not by turning a chooser, and their controls live on a main-menu screen
    # instead of a track page (docs/firmware/MAINMENU.md section 6). Blanking the
    # NAMES is what empties the page: the parameter COUNTS and enable bits
    # stay, so the stock parameter writer still clamps and commits every slot
    # and the frame builder still carries it to the DSP -- measured in the
    # emulator, both halves (the page drew nothing; the writer
    # landed a value in the Part).
    #
    # ⚠️ IT BELONGS TO THE REMIX, NOT THE MODULE, and the bit-identity gate
    # is what said so: declared on the module, hiding the engines emptied
    # the plain `bus` image's chooser too, from three rows to one. A remix
    # hides an engine only when it also carries the screen that edits it.
    #
    # ⚠️ IT DOES NOT MAKE THE ID PRIVATE. Dispatch is per id and shared by
    # every track and both menus, so a saved part that names this id ANYWHERE
    # runs this code. A module that must run on one track only has to detect
    # that itself, the way modules/modulation does with its allocator slot.
    hidden: tuple[str, ...] = ()
    named: tuple[str, ...] = ()
    # EFFECT CODE IN THE SHARED WINDOW (25 Oct 2026): (module key, P address) pairs. The
    # module is assembled ONCE at that address in `P:0x30000..0x3ffff`, its P table (if any)
    # behind it, written into the window as a load record of payload A's upload (the same
    # pre-boot copy a DspSection.tail uses), and both payloads' dispatch entries for its id
    # point there: one copy, run by both cores. It takes no words from the harvested region.
    # Core 1 running code that sits in payload A's half is measured on the unit
    # (modules/pextprobe). The build refuses an address inside another owner's range
    # (tools/remix/dsp_ranges.py) or a module whose two payload sources assemble differently.
    # A module with DspHooks and no init/proc is reached by its hooks alone; its LFO table, ptable and ptable2 follow
    # the code in that order. It has no tail and no pins.
    window: tuple[tuple[str, int], ...] = ()
    # DEMAND-LOADED WINDOW EFFECTS (docs/contributing/DEMAND_LOADER.md): module keys, each also in `window`
    # (at the address its code runs from). The module is assembled and placed as above but left out of
    # payload A's upload: its words, address, entry points and id go to out/dsp/demand_records.json for
    # the ColdFire loader (modules/dlpump). Its id's dispatch entries point at a trampoline of the stub
    # (modules/dlcopy/dlstub.asm) that passes the audio through until DLCOPY has published the code. The
    # position in this tuple is the effect's index k (the entry at x:$33da3 + 8 k; a fifth or later moves DLCOPY up 8 words each).
    window_demand: tuple[str, ...] = ()
    # OTHER HOMES OF A DEMAND EFFECT: (key, P address) pairs, any number per key. The effect's address in `window` is its
    # first home; each pair here is another, in a different FX2 block of the window. The build assembles the effect once per
    # home (the code is position-dependent) and DLPUMP stages every copy; at load time it sends the first whose block holds no
    # other demand effect and whose track's FX2 is not a stock reverb that reaches the code, and moves a loaded effect to
    # another home when such a reverb arrives on its block.
    window_homes: tuple[tuple[str, int], ...] = ()
    # STOCK REVERBS KEPT OFF LOADED CODE: stock keys. The build assembles modules/dlcopy/dlwrap.asm once
    # per payload (the stock entries differ), with a pair of trampolines per reverb, and points each
    # reverb's id at them: the reverb then runs only while its buffer range misses every loaded
    # `window_demand` effect.
    window_guard: tuple[str, ...] = ()
    # Where the stub and then the two wrapper copies are laid out, one after the other (P address, in a
    # run of window words no stock effect writes: docs/contributing/DEMAND_LOADER.md).
    window_loader: int = 0
    # GROWN TABLES AT 4-BYTE ALIGNMENT. A TableGrow array is placed on a 128-byte boundary in the clone window, which a
    # pointer array does not need; True packs them end to end, which leaves about 1 KB more there for the FX1 list,
    # the label formatters and the wide dial. False keeps the placement every other remix was built with.
    pack_tables: bool = False
    # THE HOST PAGE DRAWS ITS FIRST SLOTS ONLY (26 Sep 2026, Sam: "want
    # all the tracks to look the same"): (key, n) pairs. The hidden
    # module's page draws slots 0..n-1 under their manifest names (the rig:
    # DEL and REV, SEND's two knobs); the rest are blank-named. Unlike a
    # blanked module it keeps its label formatters, and its MODE rename
    # cave writes into the names table a linked unit exports as
    # `NAMES_<fx2 id, 2 hex digits>` (TEMPO BUS), never into the shared
    # descriptor, so a MODE turn puts no name back on the host page.
    host_slots: tuple[tuple[str, int], ...] = ()
    # LOCKED TO THE HOST SLOT (22 Sep 2026): a listed module runs only at
    # r7 == 0x6200, its core's position 0 (T1 on core 1, T5 on core 0), and
    # is an exact dry pass anywhere else -- the HOSTGUARD body hidden
    # engines already take, applied to a module that stays in the chooser.
    # Sam, 22 Sep 2026: the bus hosts on T1 and T5 as planned, every other
    # FX2 a SEND; a known working combination over a free one.
    locked: tuple[str, ...] = ()

    @property
    def blanked(self) -> tuple[str, ...]:
        """The hidden modules drawn EMPTY: hidden, nowhere on FX1 (one
        descriptor serves both menus) and not `named`. The ONE definition
        the build and every verifier share."""
        return tuple(k for k in self.hidden
                     if k not in self.fx1 and k not in self.named
                     and k not in dict(self.host_slots))
    # GRAINS PER LINE in BusDelay's GRAIN mode: 4 (the source's own) or 2.
    #
    # A CYCLE LEVER, not a voicing choice. The delay's core cannot carry four
    # active stations beside a four-grain GRAIN -- 3,294 of 3,120 usable by
    # the pricer -- and at two grains it fits with room. The cost is half the
    # simultaneous grain voices.
    #
    # build_bus.py substitutes at three markers in the engine: the two rolled
    # loops count 2, the grain-to-grain phase offset doubles (G/4 -> G/2, so
    # two grains still tile the cycle), and the makeup doubles, because four
    # triangle windows at quarter offsets sum to exactly 2 while two at half
    # offsets sum to exactly 1.
    #
    # ⚠️ The two-grain build is the BETTER-CHECKED one: two triangle windows
    # a half period apart sum to exactly 1, so DC in must come back flat --
    # the gate that caught a double-rate window (AGENTS.md, the a0 trap).
    # Four at quarter
    # offsets have no such exact identity.
    grains: int = 4
    fx1: tuple[str, ...] = ()
    # THE FX2 CHOOSER, in its own row order. Empty: the order of `modules`
    # (its menu modules, the hidden ones left out). Set, it lists every
    # visible FX2 row exactly once (registry.fx2_order refuses anything else)
    # and moves only the rows: `modules` still decides where code is placed,
    # so a remix can reorder its chooser without moving a byte of code.
    fx2: tuple[str, ...] = ()
    # THE BUILD NUMBER ON NAMES. True appends BUILD to every name whose
    # MenuEntry asks for it (`build_tag`), so the unit shows which build is
    # running; False leaves the names as the manifests spell them. NAMETAG=1
    # in the environment puts the number back on any build (registry.name_tag).
    name_tag: bool = True
    # The FX id space: 32 is stock's. 64 grows the DSP dispatch tables and
    # the FX2 id tables (tools/build/idspace.py); a module in `fx1` keeps an
    # id below 32 because FX1's own tables stay at 32 entries.
    id_space: int = 32
    # Module key -> FX2 id this remix puts it on, instead of the allocator's
    # choice: a project saved on this remix keeps meaning the same module
    # whatever else the registry gains. A pinned id above 0x1f needs
    # id_space=64, and a module in `fx1` stays below 0x20.
    ids: Mapping = field(default_factory=dict, hash=False)
    # LAYER 2 OF EACH SETTING (docs/specs/BRAIN.md section 4.2):
    # (store id, setting name) -> a value (a new default the card and the
    # project may still change) or Pin(value) (fixed: no row, nothing stored).
    # An Option takes a label or an index. tools/remix/brain.py checks every
    # entry against the selected modules.
    settings: Mapping = field(default_factory=dict, hash=False)
    # LAYER 2 OF EACH KNOB DEFAULT (docs/specs/BRAIN.md section 4.2):
    # (module key, mode, knob) -> byte. `mode` is the MODE select's label or
    # value, or None for the knob's own default (Param.default); `knob` is the
    # Param's name, or the name the mode's view gives it. It replaces that
    # default in this image's descriptor or MODE DEFAULTS table.
    defaults: Mapping = field(default_factory=dict, hash=False)

    def __post_init__(self):
        if self.proof is not None and not self.evidence:
            object.__setattr__(self, "evidence", (from_proof(self.proof, self.proof_note, getattr(self, "author", "")),))
        if self.image_name and not re.fullmatch(r"[A-Z0-9 ._-]{1,12}", self.image_name):
            raise ValueError(f"remix {self.name!r}: image_name={self.image_name!r}; it is 1-12 characters of "
                             f"A-Z 0-9 space . _ - (the BUILD tag and a space follow, 15 in all)")
        if self.id_space not in ID_SPACES:
            raise ValueError(f"remix {self.name!r}: id_space={self.id_space}; "
                             f"it is one of {ID_SPACES}")
        _top = 0x3f if self.id_space == 64 else 0x1f
        for _k, _i in self.ids.items():
            if _k not in self.modules:
                raise ValueError(f"remix {self.name!r}: ids pins {_k!r}, which is not in the remix")
            if not 0x04 <= _i <= _top or _i in STOCK_FX2_IDS:
                raise ValueError(f"remix {self.name!r}: ids pins {_k!r} to 0x{_i:02x}; "
                                 f"free ids are 0x04..0x{_top:02x} but stock's")
            if _k in self.fx1 and _i > 0x1f:
                raise ValueError(f"remix {self.name!r}: {_k!r} is in fx1, so its id stays below 0x20")
        if len(set(self.ids.values())) != len(self.ids):
            raise ValueError(f"remix {self.name!r}: ids pins two modules to one id")
        _first = dict(self.window)
        for _k, _a in self.window_homes:
            if _k not in self.window_demand:
                raise ValueError(f"remix {self.name!r}: window_homes names {_k!r}, which is not in window_demand")
            if not 0x30000 <= _a < 0x40000:
                raise ValueError(f"remix {self.name!r}: window_homes {_k!r} at P:0x{_a:05x} is outside the shared window")
            if (_a - 0x30000) >> 14 == (_first.get(_k, 0) - 0x30000) >> 14:
                raise ValueError(f"remix {self.name!r}: window_homes {_k!r} at P:0x{_a:05x} is in the block of its first home; "
                                 f"a home is a different FX2 block")
        _blk = [(_k, (_a - 0x30000) >> 14) for _k, _a in self.window_homes]
        if len(set(_blk)) != len(_blk):
            raise ValueError(f"remix {self.name!r}: window_homes gives a demand effect two homes in one block")
        if self.grains not in (2, 4):
            raise ValueError(f"grains={self.grains}: BusDelay's GRAIN reader "
                             f"is built for 4 or 2 per line, nothing else")
        if self.fallback != NO_FALLBACK and self.fallback not in self.modules:
            raise ValueError(
                f"remix {self.name!r}: fallback {self.fallback!r} is not in "
                f"the remix, so ids aliased to it would dispatch nowhere")
        bad = [k for k in self.locked if k not in self.modules]
        if bad:
            raise ValueError(f"remix {self.name!r}: locked={bad} are not in the remix")
        bad = [k for k in self.hidden if k not in self.modules]
        if bad:
            raise ValueError(f"remix {self.name!r}: hidden={bad} are not in the remix")
        bad = [k for k in self.named if k not in self.hidden]
        if bad:
            raise ValueError(
                f"remix {self.name!r}: named={bad} are not in hidden -- "
                f"`named` only says which HIDDEN modules keep their names")
        bad = [k for k, _ in self.host_slots if k not in self.hidden or k in self.named]
        if bad:
            raise ValueError(
                f"remix {self.name!r}: host_slots={bad} must be hidden and not named")
        bad = [n for _, n in self.host_slots if not 0 < n < 12]
        if bad:
            raise ValueError(f"remix {self.name!r}: host_slots counts {bad}: 1..11")
        if len(set(self.modules)) != len(self.modules):
            raise ValueError(f"remix {self.name!r}: duplicate module keys")
        # ⚠️ NO PER-KEY CHECK HERE. An fx1 key may be a STOCK effect,
        # which need not be in `modules` at all -- FX1's list and FX2's
        # are independent. What each key may be is decided where the
        # registry is in scope: build_bus.py refuses, selftest pins it.
        if len(set(self.fx1)) != len(self.fx1):
            raise ValueError(f"remix {self.name!r}: duplicate fx1 keys")
        # Unlike fx1, every fx2 key is a module of this remix: FX2's rows are
        # the remix's own menu modules. Whether the list holds each row is
        # registry.fx2_order's question, which needs the modules' menus.
        if len(set(self.fx2)) != len(self.fx2):
            raise ValueError(f"remix {self.name!r}: duplicate fx2 keys")
        bad = [k for k in self.fx2 if k not in self.modules]
        if bad:
            raise ValueError(f"remix {self.name!r}: fx2={bad} are not in the remix")
        bad = [k for k in self.fx2 if k in self.hidden]
        if bad:
            raise ValueError(f"remix {self.name!r}: fx2={bad} are hidden, and a "
                             f"hidden module has no chooser row")
