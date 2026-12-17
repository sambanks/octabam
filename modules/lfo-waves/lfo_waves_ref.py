"""LFO WAVES in integers: what unit.s computes, for its gates to compare against.

A waveform is a function of the LFO's phase (0..FULL-1 over a cycle, at rest
on FULL or HALF) and, for the three random ones, of stock RND's generator.
`State` is the part of an LFO's 28-byte state record the handlers use.
"""
from dataclasses import dataclass

FULL, HALF, WORD = 0x800000, 0x400000, 0xffffff
FIRST = 19                                              # the first WAVE value that is the module's
# WAVE 19..30, in order: a + shape runs 0..FULL, its - twin 0..-FULL
WAVES = ("SIN", "SRND", "+TRI", "-TRI", "+SIN", "-SIN", "+SAW", "-SAW", "+SQR", "-SQR", "+RND", "-RND")
SYMBOLS = {name: "lw_" + name.lower().replace("+", "u").replace("-", "n") for name in WAVES}
RANDOM = ("SRND", "+RND", "-RND")


def side(name):
    """+1 for a + waveform, -1 for a - one, 0 for one that runs both sides."""
    return {"+": 1, "-": -1}.get(name[0], 0)


def half_sine(u):
    """lw_half: half a sine, 0..FULL, from its place u (0..HALF-1) in the half cycle."""
    y = ((u >> 7) * ((HALF - u) >> 7)) >> 5
    d = y - (((y >> 8) ** 2) >> 7)
    return y - ((d >> 2) - (d >> 5) + (d >> 7))


def sine(p):
    p &= FULL - 1
    return half_sine(p) if p < HALF else -half_sine(p - HALF)


def stock_tri(p):
    """Stock's TRI handler (0x4000385c)."""
    return p << 2 if p <= 0x1fffff else (HALF - p) << 2 if p <= 0x5fffff else (p << 2) - 0x2000000


def one_sided(base, p):
    """A one-sided shape's + value, 0..FULL."""
    if base == "TRI":
        return 2 * p if p <= HALF else 2 * (FULL - p)
    if base == "SIN":
        return (sine(p - HALF // 2) + FULL) >> 1
    if base == "SAW":
        return p
    if base == "SQR":
        return FULL if p < HALF else 0
    raise KeyError(base)


def shape(name, p):
    """The output of a waveform that is a function of the phase alone ("TRI" is stock's)."""
    if name == "SIN":
        return sine(p)
    if name == "TRI":
        return stock_tri(p)
    return side(name) * one_sided(name[1:], p)


def random_step(name, last):
    """+RND's or -RND's output from the generator's last word."""
    return side(name) * ((last & WORD) >> 1)


def smooth_random(p, last, before):
    """SRND's output: the line from the word before to the last one, at the phase's place in its step."""
    a, b = before & WORD, last & WORD
    return a + ((((b - a) >> 9) * ((p & 0x7ffff) >> 4)) >> 6) - FULL


def owed(name, p, last, before):
    """The output a waveform owes for phase p once the generator holds `last` and `before`."""
    if name == "SRND":
        return smooth_random(p, last, before)
    if name in RANDOM:
        return random_step(name, last)
    return shape(name, p)


@dataclass
class State:
    phase: int = 0
    out: int = 0
    step: int = 0           # the step (phase >> 19) the generator last drew on
    last: int = 0           # the generator's last word
    before: int = 0         # and the one before

    def draw(self, restart):
        """lw_draw: on a new step or a restart the generator moves on one word. True when it did."""
        step = self.phase >> 19
        if not restart and step == self.step:
            return False
        self.step = step
        self.last, self.before = (self.last + self.before) & 0xffffffff, self.last
        return True

    def run(self, name, restart=False):
        """One pass of waveform `name` over this state, as its handler leaves it."""
        if name == "SRND":
            self.draw(restart)
            self.out = smooth_random(self.phase, self.last, self.before)
        elif name in RANDOM:
            if self.draw(restart):
                self.out = random_step(name, self.last)
            elif self.phase in (FULL, HALF):
                self.out = 0
        else:
            self.out = shape(name, self.phase)
        return self.out
