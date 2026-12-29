#!/usr/bin/env python3
"""TEMPORARY, removed before the PR: turn MACHINE ARP on in this tree for a timing image, `arp_timing.py on|off`.

Every machine track arps (UP, 1/16, two octaves, a major chord) from its first trig until STOP, whatever its AMP HOLD.
"""
import pathlib
import subprocess
import sys

unit = pathlib.Path(__file__).resolve().parents[2] / 'modules/machine-arp/arp_unit.s'
subprocess.run(['git', 'checkout', '--', str(unit)], check=True, cwd=unit.parent)
if sys.argv[1] == 'on':
    text = unit.read_text()
    for old, new in (('ar_any:\n\t.zero\t1\n', 'ar_any:\n\t.byte\t1\n'),
                     ('ar_set:\n\t.zero\t4096\n', 'ar_set:\n\t.rept\t512\n\t.byte\t1,2,2,8,3,0,0,0\n\t.endr\n'),
                     ('mvz.b 32(%a0),%d0', 'moveq #127,%d0')):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    unit.write_text(text)
print('arps', sys.argv[1])
