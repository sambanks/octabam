"""DELAY PINGPONG's X layout and blend curve: the one definition hook.s's table and the gate are checked against.

X is one stored byte, 0..127, shown as a signed knob -64..+63 (bytes 64..127 are -64..-1):

    shown 0      stored 0     stock OFF
    shown 1      stored 1     stock ON (full cross)
    shown 2..63  stored 2..63 full cross, the input slid toward one side: s = (stored - 1) / 62
    shown -k     stored 128-k the cross blend b(k), k = 1..64

b is the share of each side's repeats taken from the other side (0.5 is mono), and x = 64 b the cross on
a 0..64 scale. The swapped-against-straight balance is c(x) = 20 log10(x / (64 - x)) dB. The curve is one
smooth function of u, the steps from mono (u = 32 - k on the straight side, k 1..32; on the swapped side
the 32 steps k 33..64 span the same u 0..-31, so -64 is the mirror of -1):

    balance(u) = SLOPE_DB u + D tanh(u / WIDTH),  D so that balance(31) = -c(1), x = 1 at -1

A straight part that moves slowly near the ends, and a tanh that crosses mono quickly: the steps grow from
SLOPE_DB at -1 and -64 to the largest either side of -32.

FUNC held while X turns walks STOPS (shown values), one stop a detent.

    python3 modules/delay-pingpong/x_curve.py          # print the table
    python3 modules/delay-pingpong/x_curve.py --write  # rewrite hook.s's table block
"""
import math
import pathlib
import sys

SLOPE_DB = 0.542       # dB a step near the ends
WIDTH = 3.30           # steps: the width of the fast crossing through mono
STOPS = (-64, -42, -36, -32, -28, -22, 0, 1, 16, 32, 48, 63)   # FUNC + turn, shown values, ascending
Q31 = 1 << 31


def c(x):
    return 20 * math.log10(x / (64 - x))


def balance(u):
    """Straight over swapped, in dB, u steps from mono (negative u: the swapped side)."""
    end = -c(1)
    d = (end - SLOPE_DB * 31) / math.tanh(31 / WIDTH)
    return SLOPE_DB * u + d * math.tanh(u / WIDTH)


def steps_from_mono(k):
    return 32 - k if k <= 32 else -(k - 32) * 31 / 32


def blend(k):
    """b for shown -k, k = 1..64."""
    if not 1 <= k <= 64:
        raise ValueError(k)
    return 1 / (1 + 10 ** (balance(steps_from_mono(k)) / 20))


def coefficient(k):
    """The Q31 gain hook.s multiplies the other side by (the table entry for shown -k)."""
    return round(blend(k) * Q31)


def table():
    """The 64 entries in table order: index i = 127 - stored = k - 1."""
    return [coefficient(k) for k in range(1, 65)]


def func_turn(shown_value, detents):
    """FUNC + turn: one stop a detent, strictly past the value; past the last stop the value stays."""
    v = shown_value
    for _ in range(abs(detents)):
        nxt = [s for s in STOPS if s > v] if detents > 0 else [s for s in STOPS if s < v]
        if nxt:
            v = nxt[0] if detents > 0 else nxt[-1]
    return v


def shown(stored):
    return stored - 128 if stored >= 64 else stored


def slide(stored):
    """s for stored 2..63, as hook.s computes it: (stored - 1) * floor(2^31 / 62)."""
    return (stored - 1) * (Q31 // 62)


HOOK = pathlib.Path(__file__).with_name("hook.s")
BEGIN, END = "/* x_curve table begin */", "/* x_curve table end */"


def table_block():
    lines = [BEGIN, "/* generated: python3 modules/delay-pingpong/x_curve.py --write */"]
    for k, v in enumerate(table(), start=1):
        lines.append(f"        .long   0x{v:08x}              /* shown {-k:3d}: b {v / Q31:.6f} */")
    lines.append(END)
    return "\n".join(lines)


def hook_table(text=None):
    """The table hook.s carries, as ints."""
    text = text if text is not None else HOOK.read_text()
    body = text[text.index(BEGIN):text.index(END)]
    return [int(l.split()[1], 16) for l in body.splitlines() if l.strip().startswith(".long")]


if __name__ == "__main__":
    if "--write" in sys.argv:
        t = HOOK.read_text()
        a, b = t.index(BEGIN), t.index(END) + len(END)
        HOOK.write_text(t[:a] + table_block() + t[b:])
        print(f"{HOOK}: table written")
    else:
        for k in range(1, 65):
            b = blend(k)
            print(f"shown {-k:4d} stored {128 - k:3d}  b {b:.5f}  old x {64 * b:6.2f}  {c(64 * b):+6.1f} dB")
