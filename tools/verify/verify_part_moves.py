#!/usr/bin/env python3
"""A Part saved under one shipped remix opens under another with its settings: the built image's Part validator, on
every effect, machine and MIDI route the other shipped remixes can save.

    .venv/bin/python3 tools/verify/verify_part_moves.py [REMIX]      (default octabam)

The stock validator 0x40002318 runs over every Part of a bank as it is loaded (and KITS runs it over kits.work), and
clamps every page byte into the descriptor's range: what it changes is lost at the next save. The gate builds REMIX,
runs that routine from the image in Unicorn, and checks:

  effects    every effect of octabam, octabam-bus and octabam-verbs, on FX1 and FX2, at its defaults and at its top
             values: the Part is unchanged, whether REMIX carries the effect or not
  reverbs    PLATE, SPRING and DARK REV against VERBERATION: random pages convert as modules/verb-parts/convert.py
             says, a mode's defaults come back exactly, and TIME comes back within a step or two where the other
             side can hold it
  hosts      an older bus project's engine on T1's or T5's FX2 is SEND at the same levels (octabam-bus)
  machines   the three remixes carry the same track machines, and a WAVE, OCTA303 and CX OSC track keeps its SETUP page
  routes     a MIDI track's flags byte (MIDI FOLLOW's bits, and bits an older project saved) is kept

It cannot see what the DSP plays for an effect the remix lacks: the build's own table says NONE or SEND.
"""
import argparse, os, pathlib, random, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
from unicorn import UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, Uc                              # noqa: E402
from unicorn.m68k_const import UC_CPU_M68K_CFV4E, UC_M68K_REG_A7, UC_M68K_REG_PC       # noqa: E402
from remix import booted, registry, stock                                             # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
SHIPPED = ("octabam", "octabam-bus", "octabam-verbs")
MACHINES = {"OCTA303": b"TB\x01", "WAVE CF": b"WV\x01", "CX OSC": b"CX\x01"}
BASE, SIZE, VALIDATE = 0x40000400, 0x18B2, 0x40002318
PART, STACK, RET = 0x50000000, 0x60010000, 0x401FFFF0
FX_IDS = (0x400D5F58, 0x400D5FDC)                      # FX1's and FX2's descriptor tables, stock's
FAILS = []


def check(what, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(what)


class Validator:
    def __init__(self, image):
        u = self.u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        for at, size in ((0x40000000, 0x3000000), (0x46000000, 0x1000000), (PART, 0x10000), (0x60000000, 0x20000),
                         (0x80000000, 0x10000), (0x10000000, 0x200000)):
            u.mem_map(at, size)
        u.mem_write(BASE, image)

    def __call__(self, part):
        u = self.u
        u.mem_write(PART, bytes(part))
        u.mem_write(STACK, RET.to_bytes(4, "big") + PART.to_bytes(4, "big"))
        u.reg_write(UC_M68K_REG_A7, STACK)
        u.emu_start(VALIDATE, RET, count=3_000_000)
        if u.reg_read(UC_M68K_REG_PC) != RET:
            sys.exit(f"verify_part_moves: the validator stopped at {u.reg_read(UC_M68K_REG_PC):#x}")
        return bytearray(u.mem_read(PART, SIZE))


def pages(slot, t):
    """(id offset, page 1, page 2) of a track's FX slot (0 FX1, 1 FX2)."""
    return 8 * slot + t, (0x126, 0x12C)[slot] + 24 * t, (0x2FE, 0x304)[slot] + 30 * t


def put(part, slot, t, fx, knobs):
    i, a, b = pages(slot, t)
    part[i], part[a:a + 6], part[b:b + 6] = fx, bytes(knobs[:6]), bytes(knobs[6:])


def get(part, slot, t):
    i, a, b = pages(slot, t)
    return part[i], list(part[a:a + 6] + part[b:b + 6])


def values(mod, slot, image):
    """An effect's twelve bytes at its defaults and at the top of every knob."""
    if not mod.is_stock:
        named = [p.name not in (None, b"") for p in mod.params]
        return ([(p.default or 0) if n else 0 for p, n in zip(mod.params, named)],
                [(p.count or 128) - 1 if n else 0 for p, n in zip(mod.params, named)])
    at = lambda a: int.from_bytes(image[a - BASE:a - BASE + 4], "big")
    d = at(FX_IDS[slot] + 4 * mod.menu.fx2_id)
    low, count = [at(d + 0x6A + 4 * k) for k in range(12)], [at(d + 0x9A + 4 * k) for k in range(12)]
    return [image[d - BASE + 0x5E + k] for k in range(12)], [min(127, a + c - 1) for a, c in zip(low, count)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("remix", nargs="?", default="octabam")
    a = ap.parse_args()
    if a.remix not in SHIPPED:
        print(f"  [ -- ] verify_part_moves: {a.remix} is not one of {', '.join(SHIPPED)}"); return 0
    env = dict(os.environ, REMIX=a.remix, XBUS="1", SPEC="1"); env.setdefault("BUILD", "0")
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_part_moves: building {a.remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    run = Validator(booted.image((ROOT / "out/mainos_bus.bin").read_bytes(), ROOT / "out/platform"))
    pristine = pathlib.Path(stock.STOCK_IMAGE).read_bytes()
    remixes = {n: registry.remix(n) for n in SHIPPED}
    bound = {n: registry.bound(remixes[n]) for n in SHIPPED}
    here = remixes[a.remix]
    clean = run(bytearray(SIZE))
    check("a blank Part is stable: the validator changes nothing the second time", run(clean) == clean)

    reverbs = {"PLATE REV", "SPRING REV", "DARK REV", "VERB PLATE", "VERB ROOM", "VERB HALL"} if "VERB PARTS" in here.modules \
        else {"VERBERATION", "VERB PLATE", "VERB ROOM", "VERB HALL"} if "STOCK VERB PARTS" in here.modules else set()
    print("effects:")
    for src in SHIPPED:
        lost = []
        for key in remixes[src].modules:
            m = bound[src][key]
            if m.menu is None or key in reverbs or key in ("DELAY SERVER", "REVERB SERVER"):
                continue                                   # the engines' hosts are checked below
            for slot in (0, 1):
                if slot == 0 and m.is_stock and key == "DELAY":
                    continue                               # FX2 only
                for name, knobs in zip(("defaults", "top"), values(m, slot, pristine)):
                    part = bytearray(clean)
                    put(part, slot, 2, m.menu.fx2_id, knobs)
                    if run(part) != part:
                        lost.append(f"{key} FX{slot + 1} {name} {knobs} -> {get(run(part), slot, 2)}")
        check(f"every effect of {src} keeps its id and its knobs", not lost, "; ".join(lost))

    if "VERB PARTS" in here.modules or "STOCK VERB PARTS" in here.modules:
        print("reverbs:")
        back = "STOCK VERB PARTS" in here.modules
        man = registry._exec(ROOT / "modules/verb-parts-back/manifest.py", "verb_parts_back_gate")
        conv, by_type = man.convert, man.modes()
        kinds = [[p.default or 0 for p in registry.modules()[k].params][:12] for k in man.STOCK]
        by_kind = [by_type[m] for m in conv.MODE_OF]
        vb = registry.modules()["VERBERATION"].menu.fx2_id
        rng, wrong = random.Random(1), []
        for _ in range(150):
            part, want = bytearray(clean), []
            for t in range(8):
                knobs = [rng.randrange(128) for _ in range(12)]
                if back:
                    knobs[6] = rng.randrange(4)
                    k, out = conv.back(knobs, by_type, kinds)
                    put(part, 1, t, vb, knobs); want.append((0x14 + k, out))
                else:
                    k = rng.randrange(3)
                    knobs[11] = rng.randrange(2)
                    put(part, 1, t, 0x14 + k, knobs); want.append((vb, conv.forward(k, knobs, by_kind)))
            got = run(part)
            wrong += [(get(part, 1, t), get(got, 1, t), want[t]) for t in range(8) if get(got, 1, t) != want[t]]
        check(f"1,200 random {'VERBERATION' if back else 'stock reverb'} pages convert as convert.py says", not wrong, str(wrong[:2]))
        same = all(conv.forward(*conv.back(m, by_type, kinds), by_kind) == m for m in by_type[:3])
        check("ROOM, PLATE and HALL at their defaults come back exactly", same)
        off = {}
        for k in range(3):
            for time in range(8 if k == 1 else 0, 113):    # SPRING REV below 8 is shorter than ROOM's SIZE reaches
                knobs = list(kinds[k]); knobs[0], knobs[5] = time, 40
                kk, out = conv.back(conv.forward(k, knobs, by_kind), by_type, kinds)
                step = abs(out[0] - time)
                if kk != k or out[1:] != knobs[1:] or step > (6 if k == 1 else 2):
                    off[(conv.KINDS[k], time)] = out
        check("a stock reverb with TIME and MIX set comes back: MIX and the rest exactly, TIME nearly", not off, str(list(off.items())[:3]))

    if "BUS PARTS" in here.modules:
        print("hosts:")
        send = bound[a.remix]["SEND"].menu.fx2_id
        for t, key in ((0, "DELAY SERVER"), (4, "REVERB SERVER")):
            m, part = bound[a.remix][key], bytearray(clean)
            knobs = [p.default or 0 for p in m.params][:12]; knobs[0], knobs[1] = 31, 77
            put(part, 1, t, m.menu.fx2_id, knobs)
            fx, out = get(run(part), 1, t)
            check(f"T{t + 1} hosting {key} opens as SEND, DEL 31 and REV 77", (fx, out[:2]) == (send, [31, 77]), f"{fx:#x} {out}")

    print("machines:")
    check("octabam, octabam-bus and octabam-verbs carry the same track machines",
          all(k in remixes[n].modules for n in SHIPPED for k in MACHINES))
    for key, sign in MACHINES.items():
        part, t = bytearray(clean), 2
        part[0x22 + t], part[0x3C + 30 * t:0x3F + 30 * t] = 1, sign
        p1, p2 = 0x30 + 30 * t, 0x1E0 + 30 * t
        part[p1:p1 + 6] = bytes(p.default or 0 for p in registry.modules()[key].params[:6]) if registry.modules()[key].params \
            else bytes((64, 50, 3, 3, 20, 10))
        part[p2:p2 + 6] = bytes((60, 40, 1, 70, 90, 1)) if key == "WAVE CF" else part[p2:p2 + 6]
        once = run(part)
        check(f"{key}: a track keeps its signature and its SETUP page",
              once[p2:p2 + 6] == part[p2:p2 + 6] and once[0x3C + 30 * t:0x3F + 30 * t] == sign,
              f"{list(part[p2:p2 + 6])} -> {list(once[p2:p2 + 6])}")

    print("routes:")
    part = bytearray(clean)
    for t in range(8):
        part[0x4E2 + 36 * t + 12] = (4, 8)[t & 1]
    check("a MIDI track's flags byte is kept", run(part) == part)
    print("PASS" if not FAILS else "FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
