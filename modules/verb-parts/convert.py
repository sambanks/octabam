"""The stock reverbs' knobs as VERBERATION's and back: the tables VERB PARTS and STOCK VERB PARTS carry.

PLATE REV pairs with PLATE, SPRING REV with ROOM, DARK REV with HALL; 80S opens as PLATE REV with its gate on.
A knob goes to the value that does the same thing on the other side:

  TIME   the same decay time (RT60). A decay shorter than VERBERATION's TIME reaches takes a smaller SIZE.
  MIX    as it is: both sides have one law (the wet rises to full at 64, then the dry falls). With a stock
         reverb's MIXF on the dry stays up and the wet rises half as fast, which is VERBERATION's MIX / 2.
  HP LP  the same corner frequency. A stock filter left open is the mode's own value, and the other way round.
  DAMP   PLATE REV's damping in the tank is VERBERATION's LP.
  GATE   PLATE REV's hold time, 8 GATE^2 samples (127: no gate), against 2048 + 256 GATE (0: no gate).
  PRE    DARK REV's 32 samples a step against VERBERATION's 24.

Every other knob takes its default. RT60s in seconds from the DSP code: noise bursts through each reverb, and
PLATE REV's from its tank's gains and lengths. Python's round trip is `verify_verb_parts --tables`.
"""
import functools
import json
import math

SR = 44100
KINDS = ("PLATE", "SPRING", "DARK")                     # stock ids 0x14, 0x15, 0x16
MODE_OF = (1, 0, 2)                                     # each kind's VERBERATION TYPE: PLATE, ROOM, HALL
KIND_OF = (1, 0, 2, 0)                                  # each TYPE's stock kind (80S: PLATE REV)
_T = (0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120, 127)
STOCK_RT = (
    dict(zip(_T, (.44, .51, .59, .69, .79, .92, 1.06, 1.23, 1.43, 1.65, 1.91, 2.21, 2.56, 2.96, 3.43, 3.97, 4.45))),
    dict(zip(_T, (.15, .73, 1.27, 1.76, 2.21, 2.66, 2.97, 3.33, 3.65, 3.91, 4.19, 4.37, 4.6, 4.82, 5.02, 5.2, 5.42))),
    dict(zip(_T, (.58, .69, .82, .99, 1.19, 1.45, 1.75, 2.14, 2.62, 3.22, 3.95, 4.9, 5.92, 7.18, 8.8, 16.9, 60.))))
VERB_RT = (                                             # by TYPE, at the mode's other knobs
    dict(zip(_T, (.48, .52, .57, .62, .69, .76, .85, .95, 1.07, 1.23, 1.43, 1.69, 2.05, 2.6, 3.5, 5.22, 9.99))),
    dict(zip(_T, (1.13, 1.22, 1.32, 1.46, 1.64, 1.8, 2.03, 2.25, 2.51, 2.81, 3.24, 3.75, 4.46, 5.66, 7.67, 11.5, 18.8))),
    dict(zip(_T, (1.19, 1.28, 1.37, 1.47, 1.58, 1.76, 1.93, 2.11, 2.39, 2.7, 3.05, 3.63, 4.31, 5.27, 7.51, 11., 16.2))))
SIZE_RT = {0: .55, 16: .76, 35: 1.05, 64: 1.45, 90: 1.88, 110: 2.16, 127: 2.37}   # PLATE at TIME 60, by SIZE
SMALL_TIME = 32                                         # a shorter decay than TIME gives here shrinks SIZE instead
SLOTS = ("TIME", "DIFF", "GATE", "HP", "LP", "MIX", "TYPE", "SIZE", "PRE", "MOD", "RATE", "GAIN")


def _log(points):
    """128 log2 RT60s in 1/1024 octave, linear in the log between the points, each above the last."""
    xs, out = sorted(points), []
    for v in range(128):
        i = max(k for k in range(len(xs) - 1) if xs[k] <= v)
        a, b = xs[i], xs[i + 1]
        y = math.log2(points[a]) + (math.log2(points[b]) - math.log2(points[a])) * (v - a) / (b - a)
        out.append(round(1024 * (y + 4)))
    return [max(y, out[0] + i) for i, y in enumerate(out)]


STOCK_L = [_log(p) for p in STOCK_RT]
VERB_L = [_log(p) for p in VERB_RT]
SIZE_L = _log(SIZE_RT)


def nearest(table, x):
    return min(range(len(table)), key=lambda i: (abs(table[i] - x), i))


# The filters' corners in Hz. Stock HP and LP: one pole a side, the pole read from the stock curves at every
# 16th value (0 is open for HP, 127 for LP). VERBERATION's: HP c = 0.1447 (HP/128)^2, LP c = 0.05 + 0.95 LP/128.
_HP_HZ = (3, 8.4, 25, 71, 203, 579, 1650, 4700, 13000)
_LP_HZ = (5, 14, 41, 116, 332, 947, 2700, 7700, 21000)


def _curve(hz):
    return [math.exp(math.log(hz[v // 16]) + (math.log(hz[v // 16 + 1]) - math.log(hz[v // 16])) * (v % 16) / 16)
            for v in range(128)]


STOCK_HP, STOCK_LP = _curve(_HP_HZ), _curve(_LP_HZ)
VERB_K = [.05 + .95 * v / 128 for v in range(128)]
VERB_HP = [max(1., -math.log(1 - .1447 * (v / 128) ** 2) * SR / (2 * math.pi)) for v in range(128)]
VERB_LP = [-math.log(1 - k) * SR / (2 * math.pi) for k in VERB_K]
_DAMP_K = (1., .957, .8, .63, .47, .36, .285, .2, .14, .11)         # the tank's low-pass by DAMP (mean of its lines)
_DAMP_X = (0, 2, 12, 24, 40, 52, 64, 84, 108, 127)
DAMP_K = [next(_DAMP_K[i] + (_DAMP_K[i + 1] - _DAMP_K[i]) * (v - _DAMP_X[i]) / (_DAMP_X[i + 1] - _DAMP_X[i])
               for i in range(9) if _DAMP_X[i] <= v <= _DAMP_X[i + 1]) for v in range(128)]


def _near_log(table, x):
    return nearest([math.log(y) for y in table], math.log(x))


def forward_tables(modes):
    """modes: VERBERATION's twelve default bytes per stock kind. -> {name: 128 bytes a kind, or one row}."""
    t = {n: [] for n in ("time", "size", "hp", "lp")}
    for k in range(3):
        d, m = modes[k], MODE_OF[k]
        for v in range(128):
            want = STOCK_L[k][v]
            time, size = nearest(VERB_L[m], want), d[7]
            if want < VERB_L[m][SMALL_TIME]:
                time = SMALL_TIME
                size = min(d[7], nearest(SIZE_L, SIZE_L[d[7]] + want - VERB_L[m][SMALL_TIME]))
            t["time"].append(time)
            t["size"].append(size)
            t["hp"].append(max(d[3], _near_log(VERB_HP, STOCK_HP[v])))
            t["lp"].append(min(d[4], _near_log(VERB_LP, STOCK_LP[v])))
    t["damp"] = [min(127, nearest(VERB_K, DAMP_K[v])) for v in range(128)]
    t["gate"] = [0 if v > 90 else min(127, max(1, round((8 * v * v - 2048) / 256))) for v in range(128)]
    t["pre"] = [min(127, round(v * 32 / 24)) for v in range(128)]
    return t


def back_tables(modes, stock):
    """modes: VERBERATION's twelve default bytes per TYPE; stock: each stock reverb's. -> (words, bytes) tables for
    the way back."""
    w = {"stock": sum(STOCK_L, []), "verb": sum((VERB_L[m] for m in (0, 1, 2, 1)), []),
         "size": sum(([y - SIZE_L[modes[m][7]] for y in SIZE_L] for m in range(4)), [])}
    b = {"hp": [], "lp": [], "damp": []}
    for m in range(4):
        d = modes[m]
        for v in range(128):
            b["hp"].append(stock[KIND_OF[m]][3] if v <= d[3] else _near_log(STOCK_HP, VERB_HP[v]))
            b["lp"].append(127 if v >= d[4] else _near_log(STOCK_LP, VERB_LP[v]))
            b["damp"].append(0 if v >= d[4] else nearest(DAMP_K, VERB_K[v]))
    b["gate"] = [127 if v == 0 else min(90, round(math.sqrt((2048 + 256 * v) / 8))) for v in range(128)]
    b["pre"] = [round(v * 24 / 32) for v in range(128)]
    return w, b


@functools.lru_cache
def _tables(way, *defaults):
    return (forward_tables if way == "forward" else back_tables)(*map(json.loads, defaults))


def forward(k, knobs, modes):
    """A stock reverb's twelve knob bytes (kind k) -> VERBERATION's, as verbparts.s writes them."""
    t, out = _tables("forward", json.dumps(modes)), list(modes[k])
    out[0], out[7] = t["time"][128 * k + knobs[0]], t["size"][128 * k + knobs[0]]
    out[3], out[4] = t["hp"][128 * k + knobs[3]], t["lp"][128 * k + knobs[4]]
    out[5] = knobs[5] >> 1 if k != 1 and knobs[11] else knobs[5]
    if k == 0:
        out[4] = min(out[4], t["damp"][knobs[1]])
        out[2] = t["gate"][knobs[2]]
    if k == 2:
        out[8] = t["pre"][knobs[6]]
    return out


def back(knobs, modes, stock):
    """VERBERATION's twelve knob bytes -> (kind, the stock reverb's), as verbparts.s writes them."""
    m = min(knobs[6], 3)
    k, (w, b) = KIND_OF[m], _tables("back", json.dumps(modes), json.dumps(stock))
    want = w["verb"][128 * m + knobs[0]] + w["size"][128 * m + knobs[7]]
    row = w["stock"][128 * k:128 * k + 128]
    out = list(stock[k])
    out[0] = nearest(row, want)
    out[3], out[5] = b["hp"][128 * m + knobs[3]], knobs[5]
    if k == 0:
        out[1], out[2] = b["damp"][128 * m + knobs[4]], b["gate"][knobs[2]]
    else:
        out[4] = b["lp"][128 * m + knobs[4]]
    if k == 2:
        out[6] = b["pre"][knobs[8]]
    return k, out


def rows(name, vals, size=".byte"):
    """An assembler table, sixteen values a line."""
    return [f"{name}:"] + [f"        {size}   {', '.join(map(str, vals[i:i + 16]))}" for i in range(0, len(vals), 16)]
