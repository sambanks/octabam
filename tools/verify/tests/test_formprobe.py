"""modules/formprobe: the model's rules, and what decode.py says of captures dsp_host cannot make."""
import pathlib
import sys
import tempfile
import unittest
import wave

try:
    import numpy as np
except ImportError:                     # pragma: no cover
    np = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "modules/formprobe"))
if np is not None:                      # decode.py needs numpy too
    import decode
import gen_formprobe as gen  # noqa: E402
import model  # noqa: E402
from forms import RUNGS, VECTORS  # noqa: E402

R7, TABLE, LINE = 0x6100, 0x1000, 0x1000
M24 = 0xFFFFFF


def announce(k, v, n, image=gen.IMAGE):
    return [1 << 30 | k << 20 | v << 16 | image & 0xFF] * n


def result(k, v, spoil=None):
    """The frames a chip that follows the manual sends; `spoil` changes one word."""
    want, memory = decode.expected(k, v, R7, TABLE, LINE)
    if RUNGS[k].wrong:
        want["a1"] ^= 1
    data = [want[n] for n in decode.NAMES] + [R7, TABLE, LINE] + memory
    if spoil:
        data[decode.NAMES.index(spoil)] ^= 0x10
    data.append(sum(data) & M24)
    return [2 << 30 | i << 24 | w for i, w in enumerate(data)]


def one_pass(stop=None, spoil=None, stand=0):
    out = []
    for k in range(len(RUNGS)):
        for v in range(len(VECTORS)):
            hold = gen.BETWEEN if v else gen.ANNOUNCE
            if stop == (k, v):
                return out + announce(k, v, hold - 5 + stand)      # the last frames never leave the unit
            out += announce(k, v, hold) + result(k, v, spoil[1] if spoil and spoil[0] == (k, v) else None)
    return out + [0x15 << 24 | gen.IMAGE] * gen.DONE


def audio(frames, lead=0, tail=0):
    w = np.array(frames, dtype=np.int64)
    bits = (w[:, None] >> np.arange(32) & 1).astype(float) - 0.5
    x = np.stack([bits[:, :16].reshape(-1), bits[:, 16:].reshape(-1)], axis=1)
    return np.concatenate([np.zeros((lead, 2)), x, np.zeros((tail, 2))])


def judge(x):
    L, R, pair, inv, _ = decode.find(x)
    results, marks = decode.read(L, R, inv)
    rows, stop = decode.report(results, marks, len(L))
    return rows, stop, pair, inv


def verdicts(rows):
    return {r["verdict"] for r in rows}


@unittest.skipIf(np is None, "numpy is not installed")
class Decode(unittest.TestCase):
    def test_a_unit_that_follows_the_manual_passes(self):
        rows, stop, _, _ = judge(audio(one_pass(), lead=5))
        self.assertEqual(verdicts(rows), {"PASS", "CAUGHT"})
        self.assertIsNone(stop)
        self.assertEqual([r["rung"] for r in rows if r["verdict"] == "CAUGHT"], [1])

    def test_a_file_of_many_channels_quiet_and_inverted(self):
        x = audio(one_pass(), lead=11)
        many = np.random.default_rng(1).normal(0, 0.1, (len(x), 6))
        many[:, 2:4] = -0.01 * x
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "c.wav"
            with wave.open(str(p), "wb") as w:
                w.setnchannels(6); w.setsampwidth(2); w.setframerate(44100)
                w.writeframes((many * 32767).astype("<i2").tobytes())
            rows, _, pair, inv = judge(decode.load(p))
        self.assertEqual((pair, bool(inv)), ((2, 3), True))
        self.assertEqual(verdicts(rows), {"PASS", "CAUGHT"})

    def test_dropped_samples_cost_a_test_not_the_capture(self):
        x = audio(one_pass() * 2)
        x = np.delete(x, np.arange(50_000, 50_007), axis=0)
        self.assertEqual(verdicts(judge(x)[0]), {"PASS", "CAUGHT"})        # the other pass has it

    def test_one_wrong_register_names_the_form(self):
        rows, _, _, _ = judge(audio(one_pass(spoil=((9, 2), "x1"))))
        bad = [r for r in rows if r["verdict"] == "FAIL"]
        self.assertEqual([r["rung"] for r in bad], [9])
        self.assertIn("x1", bad[0]["detail"][0])

    def test_condition_codes_alone_are_flags(self):
        rows, _, _, _ = judge(audio(one_pass(spoil=((9, 2), "ccr"))))
        self.assertEqual([r["verdict"] for r in rows if r["rung"] == 9], ["FLAGS"])

    def test_two_answers_to_one_test_are_unstable(self):
        rows, _, _, _ = judge(audio(one_pass() + one_pass(spoil=((9, 2), "x1"))))
        self.assertEqual([r["verdict"] for r in rows if r["rung"] == 9], ["UNSTABLE"])

    def test_a_stopped_core(self):
        for at in ((20, 0), (20, 3)):
            for label, x, sure in (("silence after it", audio(one_pass(stop=at), tail=22050), True),
                                   ("the last block repeating", audio(one_pass(stop=at, stand=400)), True),
                                   ("the stream ends with it", audio(one_pass(stop=at)), False)):
                with self.subTest(at=at, capture=label):
                    rows, stop, _, _ = judge(x)
                    self.assertEqual(stop, (*at, sure))
                    self.assertEqual(rows[at[0]]["verdict"], "STOPPED" if sure else "STOPPED?")

    def test_a_recording_cut_off_between_announcements_is_not_a_stop(self):
        x = audio(one_pass())
        rows, stop, _, _ = judge(x[: 16 * (gen.ANNOUNCE + 20)])
        self.assertIsNone(stop)
        self.assertEqual(verdicts(rows), {"MISSING"})

    def test_a_second_pass_cut_off_in_an_announcement_is_not_a_stop(self):
        rows, stop, _, _ = judge(audio(one_pass() + announce(0, 0, 90)))
        self.assertIsNone(stop)
        self.assertEqual(verdicts(rows), {"PASS", "CAUGHT"})

    def test_another_image_and_other_audio_are_refused(self):
        self.assertIsNone(decode.find(np.random.default_rng(2).normal(0, 1, (40_000, 2))))


class Model(unittest.TestCase):
    def state(self, regs=VECTORS[0][1], m=M24, r=0x40):
        mem = {i: i * 0x111 for i in range(0x80)}
        return model.State(regs, mem, mem, mem, [r] * 7, [1, 2, 3, 1, 2, 3, 1], [m] * 7)

    def test_a_register_is_read_before_the_same_word_overwrites_it(self):
        s = self.state((0, 0x300000, 0, 0, 0, 0, 0x100000, 0, 0, 0))
        model.execute(s, "sub x0,a x:(r1)+,x0")
        self.assertEqual((model.split(s.a)[1], s.x0, s.r[1]), (0x200000, 0x40 * 0x111, 0x41))

    def test_a_whole_accumulator_limits_and_a_part_does_not(self):
        s = self.state((1, 0x234567, 0, 0, 0, 0, 0, 0, 0, 0))
        model.execute(s, "move a,x0")
        self.assertEqual((s.x0, s.ccr["L"]), (0x7FFFFF, 1))
        s = self.state((1, 0x234567, 0, 0, 0, 0, 0, 0, 0, 0))
        model.execute(s, "move a1,x0")
        self.assertEqual((s.x0, s.ccr["L"]), (0x234567, 0))

    def test_minus_one_squared_needs_the_guard_bits(self):
        s = self.state((0, 0, 0, 0, 0, 0, 0x800000, 0, 0x800000, 0))
        model.execute(s, "mpy y0,x0,a")
        self.assertEqual((model.split(s.a), s.ccr["E"], s.ccr["V"]), ((0, 0x800000, 0), 1, 0))

    def test_rings_wrap_at_both_ends(self):
        s = self.state(m=7, r=0x40)
        model.execute(s, "move x:-(r2),x0")
        self.assertEqual((s.r[2], s.x0), (0x47, 0x47 * 0x111))
        s = self.state(m=39, r=0x67)
        model.execute(s, "move x:(r1)+,x0")
        self.assertEqual((s.r[1], s.x0), (0x40, 0x67 * 0x111))

    def test_shift_carry_and_overflow(self):
        s = self.state((0, 0x400000, 0, 0, 0, 0, 0, 0, 9, 0))
        model.execute(s, "asl y0,a,a")
        self.assertEqual((s.ccr["V"], s.ccr["C"]), (1, 0))
        s = self.state((0, 0, 1, 0, 0, 0, 0, 0, 1, 0))
        model.execute(s, "asr y0,a,a")
        self.assertEqual((s.a, s.ccr["C"], s.ccr["Z"]), (0, 1, 1))

    def test_what_it_does_not_know_it_refuses(self):
        with self.assertRaises(model.Unknown):
            model.execute(self.state(), "macr x0,y0,a")


if __name__ == "__main__":
    unittest.main()
