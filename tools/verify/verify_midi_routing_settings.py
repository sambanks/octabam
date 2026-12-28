#!/usr/bin/env python3
"""Linked native Part routes: a saved DEST is ignored, a T1..T8 target is
applied, Part switches release held notes, and the CHAN formatter."""
import re
import subprocess
import verify_midi_routing as lb

B, BS, PS = 0x400e21e0, 0x9b340, 0x18b2


def setup(bank, part, track):
    return B + bank*BS + 0x8ed80 + part*PS + 0x4e2 + track*36


def routes(m):
    return [m.get(m.sym['lb_routes'] + t, 1) for t in range(8)]


def main():
    m=lb.Machine()
    raw=subprocess.check_output(['m68k-elf-nm', str(lb.ROOT/'out/platform/runtime/runtime.elf')],text=True)
    m.sym.update({n:int(a,16) for a,n in re.findall(r'^([0-9a-f]+) [TtBb] (\w+)$',raw,re.M)})
    m.put(0x46c82456,B)
    m.call('lb_part_sync')
    # MIDI LOOPBACK kept DEST in flags bits 2..3. Every saved value goes out of
    # the ports: on every track of the playing Part, with any channel, any
    # Follow bits and no target.
    for channel in (0,1,16):
        for flags in range(16):
            for t in range(8):
                m.put(setup(0,0,t),channel,1)
                m.put(setup(0,0,t)+12,flags,1)
            m.call('lb_part_sync')
            assert routes(m)==[0]*8, (channel,flags,routes(m))
            assert [m.get(m.sym['lb_targets']+t,1) for t in range(8)]==[0]*8
    print('[ok] saved DEST EXT/INT/BOTH and invalid values: every track goes out of the ports')
    # A target (CHAN OFF, bits 4..7) is the only internal route, whatever DEST.
    for t in range(8):
        m.put(setup(0,0,t),0,1);m.put(setup(0,0,t)+12,0,1)
    for dest in range(4):
        m.put(setup(0,0,2)+12,(3<<4)|(dest<<2),1)
        m.call('lb_part_sync')
        assert routes(m)==[0,0,1,0,0,0,0,0], (dest,routes(m))
        assert m.get(m.sym['lb_targets']+2,1)==3
    m.put(setup(0,0,2),5,1)          # a live channel overrides the target bits
    m.call('lb_part_sync')
    assert routes(m)==[0]*8 and m.get(m.sym['lb_targets']+2,1)==0
    m.put(setup(0,0,2),0,1);m.put(setup(0,0,2)+12,0,1);m.call('lb_part_sync')
    print('[ok] a T1..T8 target is the only internal route; a live channel or no target is EXT')
    # The sounding Part is independent of the UI; a target change releases.
    m.put(0x80006676,1,1)
    m.put(setup(0,1,0)+12,1<<4,1)
    m.call('lb_part_sync')
    assert routes(m)[0]==1
    m.capture((0x90,84,100));assert m.next()[:2]==bytes((0x90,84))
    m.put(0x80006676,0,1);m.call('lb_part_sync')
    assert m.next()[:2]==bytes((0x80,84))
    assert m.get('lb_internal_held')==0 and routes(m)[0]==0
    assert m.capture((0x80,84,0),0x4009f8c2)==0
    # Same-slot native recall changes the epoch and must also release notes.
    m.put(setup(0,0,0)+12,1<<4,1);m.call('lb_part_sync')
    m.capture((0x90,85,100));assert m.next()[:2]==bytes((0x90,85))
    work=B+0x8ed80
    m.u.mem_write(0x47004000,bytes(m.u.mem_read(work,PS)))
    m.call('store_part_native_copy',(work,0x47004000,PS));m.call('lb_part_sync')
    assert m.next()[:2]==bytes((0x80,85))
    assert m.get('lb_internal_held')==0
    print('[ok] playing context separation, Part switch and same-slot recall release held target notes without duplicate offs')
    # Exact formatter output and bounded strings: OFF, 1..16, T1..T8.
    m.put(0x100b14cc,0,1)
    for dest in range(3):
        m.put(setup(0,0,0)+12,dest<<2,1)
        for channel,expected in ((0,'OFF'),(1,'1'),(16,'16'),(17,'T1'),(24,'T8')):
            m.u.mem_write(lb.MSG,b'?'*16)
            m.call('lb_channel_format',(lb.MSG,channel))
            assert bytes(m.u.mem_read(lb.MSG,len(expected)+2))==expected.encode()+b'\0?', (dest,channel)
    print('[ok] CHAN formatter OFF/1/16/T1/T8, no DEST marker, within its output buffer')


if __name__=='__main__':main()
