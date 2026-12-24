#!/usr/bin/env python3
"""MIDI FOLLOW with octabam's HARM (modules/midi-follow/pitch_bridge.s).

A HARM ON source gives its followers the pitch its NOTE plays (the degree on
its scale), not the C-major key stored in the lane. A HARM ON follower keeps
its own notes: FOLLOW leaves a track HARM plays. HARM OFF tracks follow as
without HARM. Runs on the linked runtime of the remix in out/; a remix
without HARM (no hmf_owned) is skipped.
"""
import argparse
import re
import subprocess

from midi_machine import Machine, ROOT
from unicorn.m68k_const import UC_M68K_REG_A2, UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_D4, UC_M68K_REG_D7

CAPTURE, CAPTURE_END = 0x4009FB00, 0x4009FB08
NOTE_CONTINUE, NOTE_SKIP = 0x4009FB86, 0x4009FD2A
LIVE_HARM = 0x46c76de0 + 5          # + 68 * t
D_DORIAN = 25 + 5 * 2 + 0           # SCALES' KEY value (MIDI SCALES' encoding): D, Dorian


def runtime_symbols():
    raw = subprocess.check_output(['m68k-elf-nm', str(ROOT / 'out/platform/runtime/runtime.elf')], text=True)
    return {name: int(address, 16) for address, name in re.findall(r'^([0-9a-f]+) [TtDdBb] (\w+)$', raw, re.M)}


def main():
    sym = runtime_symbols()
    if 'hmf_owned' not in sym:
        print('[SKIP] no HARM in this remix: FOLLOW binds no pitch provider')
        return
    m = Machine(profile='follow')
    m.sym.update(sym)
    m.sym['capture_site'] = CAPTURE
    frame, lane = 0x47004000, 0x47003000

    def harm(track, on):
        m.uc.mem_write(LIVE_HARM + 68 * track, bytes((1 if on else 0,)))

    def capture(track, note):
        m.uc.mem_write(lane + 0x220, bytes((note,)))
        m.uc.mem_write(lane + 0x22c, b'\x40')                  # TRAN 0
        m.uc.mem_write(0x46c7a124 + track, b'\0')
        m.uc.mem_write(frame - 64, bytes(4))                     # stock's rotation: none
        m.call('capture_site', stop=CAPTURE_END, regs={UC_M68K_REG_D7: track, UC_M68K_REG_A5: lane,
                                                       UC_M68K_REG_A6: frame})
        return m.uc.mem_read(m.sym['bf_pitches'] + track, 1)[0]

    for track in range(8):
        harm(track, False)
        assert m.call('hmf_owned', track) == 0
        harm(track, True)
        assert m.call('hmf_owned', track) == 1
        harm(track, False)
    assert m.call('hmf_owned', 8) == 0

    m.set_key(0, D_DORIAN)
    harm(0, True)
    # C4 is degree 1 (D4), E4 degree 3 (F4), B4 degree 7 (C5), C5 degree 1 an octave up (D5).
    for note, plays in ((60, 62), (64, 65), (71, 72), (72, 74), (61, 62)):
        got = capture(0, note)
        assert got == plays, (note, got, plays)
    harm(0, False)
    for note in (60, 62, 65):                                   # HARM OFF: the stored note, in scale already
        assert capture(0, note) == note, note
    print('[ok] HARM ON source: followers take the pitch its NOTE plays on its scale; HARM OFF unchanged')

    # A HARM ON follower keeps its own notes; HARM OFF follows its source.
    m.follow_write('source', bytes((0, 1)), 0)                  # T2 follows T1
    harm(0, True)
    capture(0, 64)                                              # T1 plays F4
    for on, followed in ((True, False), (False, True)):
        harm(1, on)
        m.uc.mem_write(m.scratch, b'\x3c')
        m.uc.mem_write(lane + 0x22c, b'\x40')
        m.call('bf_note', stop=NOTE_CONTINUE, regs={UC_M68K_REG_D7: 1, UC_M68K_REG_D4: 0,
                                                    UC_M68K_REG_A2: m.scratch, UC_M68K_REG_A5: lane,
                                                    UC_M68K_REG_A6: frame})
        out = m.uc.mem_read(m.scratch, 1)[0]
        assert (out != 0x3c) == followed, (on, out)
        if followed:
            assert out % 12 == 65 % 12, out                     # F, in the follower's register
    print('[ok] a HARM ON follower keeps its own notes; HARM OFF follows the HARM source\'s F')

    # hmf_quant snaps to the track's scale under HARM and leaves other tracks' pitches.
    harm(0, True)
    for pitch in range(128):
        assert m.call('hmf_quant', pitch, 0) == m.call('sc_snap', pitch, (1 + 1) << 4 | 2)
    harm(0, False)
    for pitch in range(128):
        assert m.call('hmf_quant', pitch, 0) == pitch
    print('[ok] HARM quantizes to D Dorian; HARM OFF leaves the pitch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('remix', nargs='?')
    parser.parse_args()
    main()
