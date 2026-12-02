"""LFO PHASE SMOOTH in integers: what unit.s computes, for its gates to compare against."""

CYCLE = 0x800000        # the phase's cycle; an LFO at rest sits on CYCLE (ONE) or CYCLE / 2 (HALF)
LFOS = 24               # the audio tracks' LFOs, and the MIDI tracks', indexed 3 x track + LFO
AUDIO_PASSES = 44100 / 16   # the audio engine's passes a second
MIDI_PASSES = 96            # the MIDI engine's passes a quarter note
COME_ROUND = (0, 1, 2, 5)   # the MIDI TRIG modes whose phase comes round: FREE, TRIG, HOLD, SYNC TRIG


def seen(phase, phs):
    """The phase a waveform handler is shown for the engine's `phase` and a PHS of 0..127."""
    return phase if not phs else (phase + (phs << 16)) & (CYCLE - 1)


def restart(phase, phs, step, stock, byte14, byte15):
    """The handler's restart flag. `stock` is what stock's own two instructions leave (PHS 0)."""
    if not phs:
        return stock
    return ((0xffffffff if seen(phase, phs) < step else 0) | byte14) & byte15


def smooth(held, value, smt):
    """(the value the engine scales by DEP, the held value afterwards) for an SMT of 0..127."""
    if not smt:
        return value, held
    shift, part = (smt >> 3) + 6, 128 - 8 * (smt & 7)
    move = ((value - held) >> 1) * part
    if move > 0:
        move += (1 << shift) - 1
    held += move >> shift
    return held, held


def passes(smt):
    """How many passes the held value needs to cover 63 % of a step: the smoothing's time constant."""
    return 1 / ((128 - 8 * (smt & 7)) / 128 / (1 << (smt >> 3))) if smt else 0


def midi_restart(phase, phs, step, stock, mode):
    """The MIDI engine's handler's restart flag in TRIG mode `mode`. `stock` is the engine's own: 1 on the
    pass its phase came round, the Part's trig bits (8, 16) when a trig restarted the LFO."""
    if not phs:
        return stock
    return (stock & 0xfffffffe) | int(seen(phase, phs) < step and mode in COME_ROUND)


def midi_shift(tempo24):
    """What the MIDI engine's n is under SMT at a tempo (BPM x 24), in page.c's integers: the eighths of a
    doubling between the two engines' pass rates, to the nearest."""
    if not 720 <= tempo24 <= 7200:
        tempo24 = 2880
    n, x = 0, tempo24 << 4
    while x < 633456 and n < 64:
        x = x * 4467 >> 12
        n += 1
    return n


def midi_n(smt, tempo24):
    """The n the MIDI engine smooths by for an SMT: the same time as the audio engine's, 0 under a pass."""
    return max(0, smt - midi_shift(tempo24))
