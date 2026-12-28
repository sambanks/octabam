"""cycle_count.bank_worst prices an insert at its declared max_per_core."""
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import toolpath  # noqa: E402,F401
from build import cycle_count  # noqa: E402
from remix.schema import DspSection  # noqa: E402

ROWS = [{"name": "ins", "cycles": 1000}]


def mod(**kw):
    return dict(stem="ins", key="INS", server=False, fx1_only=False, **kw)


class CeilingTests(unittest.TestCase):
    def test_undeclared_is_four_copies(self):
        worst, picks = cycle_count.bank_worst(ROWS, [mod()])
        self.assertEqual((worst, picks), (4000, [("ins", 4)]))

    def test_declared_two_is_two_copies(self):
        worst, picks = cycle_count.bank_worst(ROWS, [mod(max_per_core=2)])
        self.assertEqual((worst, picks), (2000, [("ins", 2)]))

    def test_declared_above_four_slots_is_four(self):
        self.assertEqual(cycle_count.bank_worst(ROWS, [mod(max_per_core=4)])[0], 4000)

    def test_listed_on_fx1_is_priced_there(self):
        # No FX1 buffer claim: listed by name, it still runs on FX1.
        worst, picks = cycle_count.bank_worst(ROWS, [mod(claims=None)], fx1=("INS",))
        self.assertEqual((worst, picks), (8000, [("ins", 8)]))

    def test_inherited_fx1_row_needs_fx1_capable(self):
        m = mod(claims=None, replaces="COMB FILTER")
        self.assertEqual(cycle_count.bank_worst(ROWS, [m], stock_fx1_keys={"COMB FILTER"})[0], 4000)
        m = mod(claims=dict(stock_instance_buffer=True, buffer_words=3072), replaces="COMB FILTER")
        self.assertEqual(cycle_count.bank_worst(ROWS, [m], stock_fx1_keys={"COMB FILTER"})[0], 8000)

    def test_schema_range(self):
        for bad in (0, 5, -1):
            with self.assertRaises(ValueError):
                DspSection(asm="x.asm", priority=1, max_per_core=bad)
        for ok in (None, 1, 4):
            DspSection(asm="x.asm", priority=1, max_per_core=ok)


class SequentialLoopTests(unittest.TestCase):
    SOURCE = """init:
        rts
proc:
        do n7,>first
        nop
first:
        nop
        do n7,>second
        nop
        nop
second:
        nop
        rts
"""

    def measure(self, source):
        # Loop measurement requires dsp_asm. This unit tests the choice between
        # two independently measured costs; real remix pricing covers assembly.
        costs = [dict(cycles=n, words=n, inner="", modes=[("loop", "", n)])
                 for n in (1, 2)]
        with patch.object(cycle_count, "prep", return_value=source), \
             patch.object(cycle_count, "_measure_loop", side_effect=costs):
            return cycle_count.measure("loop_fixture")

    def test_modes_take_the_maximum(self):
        self.assertEqual(self.measure(self.SOURCE)["cycles"], 2)

    def test_sequential_passes_add(self):
        src = "; CYCLES_SEQUENTIAL_LOOPS\n" + self.SOURCE
        self.assertEqual(self.measure(src)["cycles"], 3)


class StageLoopTests(unittest.TestCase):
    """Stage loops, with a stand-in assembler: a word an instruction, two a `do`."""
    SOURCE = """; CYCLES_STAGE_LOOPS
proc:
        do n3,>out      ; CYCLES fold 1 (a pass a sample while a knob moves)
        nop
        nop
        do n0,>in       ; CYCLES fold 1
        nop
        nop
        nop
in:
        nop
out:
        do n7,>tape     ; CYCLES sat/tape 2 (a channel at a time)
        nop
        nop
tape:
        do n7,>infl     ; CYCLES sat/infl 1
        nop
        nop
        nop
infl:
        do n7,>held     ; CYCLES none cheaper than coding every sample
        bra held
held:
        rts
"""

    @staticmethod
    def assemble(src, tag):
        syms, at = {}, 0
        for line in src.split("\n"):
            text = line.split(";")[0].strip()
            if text.endswith(":"):
                syms[text[:-1]] = at
            elif text:
                at += 2 if text.startswith("do ") else 1
        return b"\0" * 3 * at, syms

    def measure(self, source):
        with patch.object(cycle_count, "prep", return_value=source), \
             patch.object(cycle_count, "assemble", side_effect=self.assemble):
            return cycle_count.measure("stage_fixture")

    def test_stages_add_and_modes_take_the_maximum(self):
        m = self.measure(self.SOURCE)
        fold = (3 + cycle_count.DO_SETUP) + 3
        self.assertEqual(m["cycles"], fold + max(2 * 2, 3))
        self.assertEqual(m["modes"], [("sat", "tape", fold + 4), ("sat", "infl", fold + 3)])

    def test_refuses_a_loop_without_a_price(self):
        with self.assertRaises(SystemExit):
            self.measure(self.SOURCE.replace("; CYCLES sat/infl 1", ""))

    def test_refuses_a_branch_in_a_priced_loop(self):
        with self.assertRaises(SystemExit):
            self.measure(self.SOURCE.replace("; CYCLES none cheaper than", "; CYCLES hold 1 not"))


@unittest.skipUnless(cycle_count.ASM.exists(), "dsp_asm not built")
class SourceSeamTests(unittest.TestCase):
    def test_all_source_seam_voices_price_and_verify(self):
        rows = cycle_count.measure_source_seam(cycle_count.SEAM_KEYS, worst_fx=8)
        self.assertEqual(set(rows), set(cycle_count.SEAM_KEYS))
        for key, entry in rows.items():
            self.assertTrue(cycle_count.verify_seam(entry), key)
        sawww = rows["SAWWW"]["modes"]
        self.assertLess(sawww["1-note"]["cycles_per_sample"],
                        sawww["3-note chord"]["cycles_per_sample"])
        o3 = rows["OCTA303 SEAM"]["modes"]
        self.assertLess(o3["sleep"]["cycles_per_sample"], o3["plain"]["cycles_per_sample"])
        self.assertLess(o3["plain"]["cycles_per_sample"],
                        o3["all-4 dEVILish"]["cycles_per_sample"])
        ab = rows["ANALOG BD"]["modes"]
        self.assertLess(ab["808"]["cycles_per_sample"], ab["909"]["cycles_per_sample"])
        self.assertEqual(sawww["1-note"]["headroom_with_worst_fx"],
                         cycle_count.USABLE - (8 + round(sawww["1-note"]["cycles_per_sample"])))


if __name__ == "__main__":
    unittest.main()
