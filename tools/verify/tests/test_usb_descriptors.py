"""USB configuration descriptors: every generated table's counts agree with
what follows them (descriptors.check_config, #1039)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "modules" / "usb"))
import descriptors  # noqa: E402


def interfaces(cfg):
    """(interface, alt, bNumEndpoints, endpoint addresses that follow) per interface descriptor."""
    out, i = [], 9
    while i < len(cfg):
        if cfg[i + 1] == 4:
            out.append([cfg[i + 2], cfg[i + 3], cfg[i + 4], []])
        elif cfg[i + 1] == 5:
            out[-1][3].append(cfg[i + 2])
        i += cfg[i]
    return out


class Descriptors(unittest.TestCase):
    def test_every_set_passes_the_check(self):
        descriptors._blob()                     # raises naming the set on any mismatch

    def test_msc_declares_its_two_endpoints_with_midi_off(self):
        for hs in (False, True):
            for cfg in (descriptors.msc_only_config(hs),
                        descriptors.audio_config(hs, nch=20, midi=False),
                        descriptors.audio_config(hs, nch=20, midi=True)):
                num, alt, n, eps = interfaces(cfg)[0]
                self.assertEqual((num, alt, n, eps), (0, 0, 2, [0x81, 0x01]))

    def test_the_check_refuses_the_old_count(self):
        old = bytearray(descriptors.msc_only_config(True))
        old[9 + 4] = 1                          # bNumEndpoints as before #1039
        with self.assertRaisesRegex(ValueError, "declares 1 endpoint"):
            descriptors.check_config(bytes(old))

    def test_the_check_refuses_a_wrong_total_and_interface_count(self):
        cfg = bytearray(descriptors.midi_config(True))
        cfg[2] += 1
        with self.assertRaisesRegex(ValueError, "wTotalLength"):
            descriptors.check_config(bytes(cfg))
        cfg = bytearray(descriptors.midi_config(True))
        cfg[4] += 1
        with self.assertRaisesRegex(ValueError, "bNumInterfaces"):
            descriptors.check_config(bytes(cfg))

    def test_linux_finds_every_terminal_in_the_first_audiocontrol(self):
        """snd-usb-audio before 6.12 resolves an AudioStreaming interface's
        bTerminalLink, and the clock behind it, in the FIRST AudioControl
        interface only ("bogus bTerminalLink" otherwise): every audio set's
        first AC must hold the UAC2 clock and every linked terminal."""
        length, tables, ptrs = descriptors._blob()
        for blob in tables:
            cfg = blob[:blob[2] | blob[3] << 8]
            i, cur, first_ac, links = 9, None, None, []
            while i < len(cfg):
                n, t = cfg[i], cfg[i + 1]
                if t == 4:
                    cur = (cfg[i + 5], cfg[i + 6])
                    if cur == (1, 1) and first_ac is None:
                        first_ac = {"iface": cfg[i + 2], "ids": set()}
                elif t == 0x24 and cur == (1, 1) and first_ac is not None \
                        and first_ac.get("closed") is None and cfg[i + 2] in (2, 3, 0x0A):
                    first_ac["ids"].add(cfg[i + 3])
                elif t == 0x24 and cur == (1, 2) and cfg[i + 2] == 1:
                    links.append(cfg[i + 3])
                if t == 4 and first_ac is not None and cur != (1, 1):
                    first_ac["closed"] = True
                i += n
            if not links:
                continue
            self.assertEqual(first_ac["iface"], 1)
            for link in links:
                self.assertIn(link, first_ac["ids"], f"terminal {link} not in the first AudioControl")
            self.assertIn(descriptors.UAC2_CLOCK_ID, first_ac["ids"])

    def test_midi_header_points_at_its_streaming_interface(self):
        for in_ch in (0, 2, 4):
            cfg = descriptors.audio_config(True, nch=2, chcfg=3, in_ch=in_ch, midi=True)
            ifs = interfaces(cfg)
            ms = [num for num, alt, n, eps in ifs if n == 2 and eps == [0x02, 0x82]]
            self.assertEqual(len(ms), 1)
            i = cfg.index(bytes([9, 0x24, 1, 0, 1, 9, 0, 1]))
            self.assertEqual(cfg[i + 8], ms[0])


if __name__ == "__main__":
    unittest.main()
