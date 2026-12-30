"""dsp_asm's relative branches: a backward label branch, and the one-word form under -short."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
ASM = ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_asm"


def words(src, *flags):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "s.asm").write_text(src)
        r = subprocess.run([str(ASM), "-in", str(d / "s.asm"), "-org", "1000", "-out", str(d / "s.bin"), *flags],
                           capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr or r.stdout)
        b = (d / "s.bin").read_bytes()
    return [b[i] | b[i + 1] << 8 | b[i + 2] << 16 for i in range(0, len(b), 3)]


SRC = """top:
        nop
        bra     fwd
        beq     top
        bsr     top
mid:
        move    #0,a
        bge     mid
        bne     fwd
fwd:
        nop
        bra     top
        rts
"""


@unittest.skipUnless(ASM.exists(), "needs dsp_asm (make setup)")
class Branches(unittest.TestCase):
    def test_backward_is_the_long_form_with_a_negative_displacement(self):
        w = words(SRC)
        self.assertEqual(len(w), 16)                              # every branch two words
        self.assertEqual(w[3:5], [0x0d104a, 0xfffffd])            # beq top, at P:$1003
        self.assertEqual(w[5:7], [0x0d1080, 0xfffffb])            # bsr top, at P:$1005
        self.assertEqual(w[8:10], [0x0d1041, 0xffffff])           # bge mid, at P:$1008
        self.assertEqual(w[13:15], [0x0d10c0, 0xfffff3])          # bra top, at P:$100d

    def test_short_is_one_word(self):
        w = words(SRC, "-short")
        self.assertEqual(w, [0x000000, 0x050c06, 0x05a7de, 0x050bdd, 0x2e0000, 0x0517df, 0x052401,
                             0x000000, 0x050fd8, 0x00000c])

    def test_short_keeps_the_long_form_past_its_reach(self):
        far = "top:\n" + "        nop\n" * 300 + "        bra     top\n        bra     near\nnear:\n        rts\n"
        w = words(far, "-short")
        self.assertEqual(w[300:302], [0x0d10c0, (-300) & 0xffffff])  # -300 does not fit -256..255
        self.assertEqual(w[302], 0x050c01)                            # +1 does

    def test_short_leaves_a_number_alone(self):
        self.assertEqual(words("        bra     $5\n", "-short"), [0x0d10c0, 0x000005])


if __name__ == "__main__":
    unittest.main()
