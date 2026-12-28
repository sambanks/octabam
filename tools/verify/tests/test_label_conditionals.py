"""No GNU as conditional shares a line with a label: as does not count it while it skips a false block (TRAPS.md
trap-as-label-if)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
LABEL_IF = re.compile(r"^[ \t]*[\w.$]+:[ \t]*\.(if\w*|else\w*|endif)\b", re.M)


class LabelConditionals(unittest.TestCase):
    def test_pattern(self):
        self.assertTrue(LABEL_IF.search("2:      .if     AXKIT\n"))
        self.assertFalse(LABEL_IF.search("2:\n        .if     AXKIT\n"))

    def test_modules(self):
        found = []
        for path in sorted((ROOT / "modules").glob("*/*.s")):
            text = path.read_text()
            found += [f"{path.relative_to(ROOT)}:{text[:m.start()].count(chr(10)) + 1}" for m in LABEL_IF.finditer(text)]
        self.assertEqual(found, [], "put the label on a line of its own")


if __name__ == "__main__":
    unittest.main()
