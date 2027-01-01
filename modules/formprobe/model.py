"""What the DSP56300 manual says one instruction does: FORM PROBE's expected answers.

Written from the DSP56300 Family Manual (DSP56300FM Rev. 5: 3.1 the data ALU
and its limiter, 4 the address unit, 12.4.2 and chapter 13 the condition codes
and the instructions), not from the emulator, so that the two can disagree.
It covers the forms of forms.py; an instruction it does not know is refused.

State: a, b as 56-bit ints; x0 x1 y0 y1, r0..r6, n0..n6, m0..m6 as 24-bit ints;
X, Y, P as {address: word}; ccr as {letter: 0/1}.
"""
import re

M24, M56 = (1 << 24) - 1, (1 << 56) - 1
ACC = {"a", "b"}


def signed(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def split(acc):
    """56 bits -> (a2 as read on a 24-bit bus, a1, a0)"""
    return signed(acc >> 48, 8) & M24, acc >> 24 & M24, acc & M24


def join(a2, a1, a0):
    return ((a2 & 0xFF) << 48) | (a1 & M24) << 24 | (a0 & M24)


class Unknown(Exception):
    pass


class State:
    def __init__(self, regs, X, Y, P, r, n, m):
        self.a, self.b = join(*regs[0:3]), join(*regs[3:6])
        self.x0, self.x1, self.y0, self.y1 = regs[6:10]
        self.X, self.Y, self.P = dict(X), dict(Y), dict(P)
        self.r, self.n, self.m = list(r), list(n), list(m)
        self.ccr = dict.fromkeys("SLEUNZVC", 0)

    # ---- registers on the bus -------------------------------------------------
    def read(self, reg):
        """A register as a move source. Only a whole accumulator goes through
        the limiter (3.1.6); reading it also updates S, and L when it limits."""
        if reg in ACC:
            v = getattr(self, reg)
            self.ccr["S"] |= (v >> 46 ^ v >> 45) & 1
            s = signed(v, 56)
            if s >= 1 << 47:
                self.ccr["L"] = 1
                return 0x7FFFFF
            if s < -(1 << 47):
                self.ccr["L"] = 1
                return 0x800000
            return v >> 24 & M24
        if reg[0] in ACC and reg[1:] in "012":
            return split(getattr(self, reg[0]))[2 - int(reg[1])]
        if reg[0] in "rnm" and reg[1:].isdigit():
            return getattr(self, reg[0])[int(reg[1])]
        if reg in ("x0", "x1", "y0", "y1"):
            return getattr(self, reg)
        raise Unknown(reg)

    def write(self, reg, w):
        """A word into a whole accumulator lands in its middle, sign-extended
        above and zero below; into a part, that part alone."""
        w &= M24
        if reg in ACC:
            setattr(self, reg, (signed(w, 24) << 24) & M56)
        elif reg[0] in ACC and reg[1:] in "012":
            parts = list(split(getattr(self, reg[0])))
            parts[2 - int(reg[1])] = w
            setattr(self, reg[0], join(*parts))
        elif reg[0] in "rnm" and reg[1:].isdigit():
            getattr(self, reg[0])[int(reg[1])] = w
        elif reg in ("x0", "x1", "y0", "y1"):
            setattr(self, reg, w)
        else:
            raise Unknown(reg)

    # ---- the address unit ------------------------------------------------------
    def step(self, i, d):
        """Rn + d under Mn: linear, or a ring of Mn + 1 words whose base is Rn
        with its low bits clear (4.5: 2^k >= the modulus)."""
        r, m = self.r[i], self.m[i]
        if m == M24:
            return r + d & M24
        if not 1 <= m <= 0x7FFF:
            raise Unknown(f"m{i} = {m:#x}")
        size, k = m + 1, 1
        while 1 << k < size:
            k += 1
        base = r & ~((1 << k) - 1)
        if not 0 <= r - base < size or abs(d) > size:
            raise Unknown("a pointer outside its ring")
        return base + (r - base + d) % size

    def ea(self, text):
        """-> (address, [(register, new value)])"""
        for pat, f in (
            (r"\(r(\d)\)\+n(\d)", lambda i, j: (self.r[i], self.step(i, signed(self.n[j], 24)))),
            (r"\(r(\d)\)-n(\d)", lambda i, j: (self.r[i], self.step(i, -signed(self.n[j], 24)))),
            (r"\(r(\d)\+n(\d)\)", lambda i, j: (self.step(i, signed(self.n[j], 24)), None)),
        ):
            m = re.fullmatch(pat, text)
            if m:
                i, j = int(m[1]), int(m[2])
                if i != j:
                    raise Unknown(text)
                at, new = f(i, j)
                return at, [] if new is None else [(i, new)]
        m = re.fullmatch(r"\(r(\d)([+-])\$([0-9a-f]+)\)", text)
        if m:
            return self.step(int(m[1]), int(m[2] + m[3], 16)), []
        m = re.fullmatch(r"(-?)\(r(\d)\)([+-]?)", text)
        if not m:
            raise Unknown(text)
        i = int(m[2])
        if m[1]:
            at = self.step(i, -1)
            return at, [(i, at)]
        return self.r[i], [(i, self.step(i, 1 if m[3] == "+" else -1))] if m[3] else []

    # ---- condition codes -------------------------------------------------------
    def flags(self, res, v=None, c=None, logic=None):
        if logic is not None:
            self.ccr.update(N=logic >> 23, Z=int(logic == 0), V=0)
            return
        self.ccr["E"] = int((res >> 47 & 0x1FF) not in (0, 0x1FF))
        self.ccr["U"] = int(not (res >> 47 ^ res >> 46) & 1)
        self.ccr["N"] = res >> 55 & 1
        self.ccr["Z"] = int(res == 0)
        if v is not None:
            self.ccr["V"] = int(v)
            self.ccr["L"] |= int(v)
        if c is not None:
            self.ccr["C"] = int(c)


def _alu(st, op, args):
    """-> (destination, 56-bit result, flag arguments) from the state BEFORE the instruction."""
    val = lambda r: getattr(st, r) if r in ACC else (signed(getattr(st, r), 24) << 24) & M56  # noqa: E731
    if op in ("add", "sub", "cmp"):
        s, d = args
        S, D = val(s), getattr(st, d)
        full = D + S if op == "add" else D - S
        true = signed(D, 56) + (signed(S, 56) if op == "add" else -signed(S, 56))
        return (d if op != "cmp" else None), full & M56, dict(v=not -(1 << 55) <= true < 1 << 55, c=(full >> 56) & 1)
    if op in ("mpy", "mac", "mpyi", "maci"):
        neg = args[0].startswith("-")
        s1, s2, d = args[0].lstrip("-"), args[1], args[2]
        one = int(s1[3:], 16) if s1.startswith("#>$") else getattr(st, s1)
        p = signed(one, 24) * signed(getattr(st, s2), 24) * 2
        true = (-p if neg else p) + (signed(getattr(st, d), 56) if op in ("mac", "maci") else 0)
        return d, true & M56, dict(v=not -(1 << 55) <= true < 1 << 55)
    if op == "tfr":
        return args[1], val(args[0]), None                       # E U N Z V C as they were
    if op == "tst":
        return None, val(args[0]), dict(v=0)
    if op == "and":                                             # A1 alone: E U C as they were
        a2, a1, a0 = split(getattr(st, args[1]))
        a1 &= getattr(st, args[0])
        return args[1], join(a2, a1, a0), dict(logic=a1)
    if op in ("neg", "abs"):
        D = signed(val(args[0]), 56)
        return args[0], (-D if op == "neg" else abs(D)) & M56, dict(v=D == -(1 << 55))
    if op == "rnd":                                             # convergent (3.1.5), no scaling, SR's RM clear
        D = signed(val(args[0]), 56) + (1 << 23)
        if D & M24 == 0:
            D &= ~(1 << 24)                                     # half way: to the even one
        return args[0], D & M56 & ~M24, dict(v=not -(1 << 55) <= D < 1 << 55)
    if op == "clr":
        return args[0], 0, dict(v=0)
    if op in ("asl", "asr"):
        if len(args) == 1:
            n, s, d = 1, args[0], args[0]
        else:
            n = int(args[0].strip("#<>$"), 16) if args[0][0] == "#" else getattr(st, args[0]) & 0x3F
            s, d = args[1], args[2]
        if n > 55:
            raise Unknown("a shift past 55")
        S = getattr(st, s)
        if op == "asr":
            return d, (signed(S, 56) >> n) & M56, dict(v=0, c=S >> (n - 1) & 1 if n else 0)
        top = S >> (55 - n)                                     # bit 55 and the n bits that pass through it
        return d, S << n & M56, dict(v=top not in (0, (1 << n + 1) - 1), c=S >> (56 - n) & 1 if n else 0)
    raise Unknown(op)


def execute(st, text):
    """Run one instruction. The moves and the arithmetic of one word all read
    the state before it (13, "Parallel Move Descriptions")."""
    parts = text.split()
    op, args, moves = parts[0], parts[1].split(","), parts[2:]
    if op == "move":
        moves, alu = parts[1:], None
    elif op == "tge":                                           # N xor V = 0; an address register pair, no parallel move
        if st.ccr["N"] == st.ccr["V"]:
            st.write(args[1], st.read(args[0]))
        return st
    else:
        alu = _alu(st, op, args)
    writes = []
    for mv in moves:
        if "," not in mv:                                       # a pointer update alone
            writes += [("ptr", i, new) for i, new in st.ea(mv)[1]]
            continue
        src, dst = mv.split(",")
        updates = []
        if src[1:2] == ":":
            at, updates = st.ea(src[2:])
            w = {"x": st.X, "y": st.Y, "p": st.P}[src[0]][at]
        else:
            w = st.read(src)
        if dst[1:2] == ":":
            at, updates = st.ea(dst[2:])
            writes.append((dst[0], at, w))
        else:
            writes.append(("reg", dst, w))
        writes += [("ptr", i, new) for i, new in updates]
    if alu:
        d, res, fl = alu
        if d is not None:
            setattr(st, d, res)
        if fl is not None:
            st.flags(res, **fl)
    for kind, at, w in writes:
        if kind == "reg":
            st.write(at, w)
        elif kind == "ptr":
            st.r[at] = w
        else:
            mem = {"x": st.X, "y": st.Y}[kind]
            if at not in mem:
                raise Unknown(f"a store outside the scratch: {kind}:{at:#x}")
            mem[at] = w
    return st
