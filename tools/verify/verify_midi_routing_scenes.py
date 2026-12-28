#!/usr/bin/env python3
"""Pinned MIDI Scenes producers: a T1..T8 track's scene CCs reach its audio track only; every
other track's go out of the ports. Neither Scenes nor USB changes."""
import hashlib
import json
import subprocess
from verify_midi_routing import ROOT, MSG, REGS
from verify_midi_routing_producers import prepare, outputs
from unicorn.m68k_const import UC_M68K_REG_D7


def main():
    raw=subprocess.check_output(['m68k-elf-nm',str(ROOT/'out/platform/runtime/runtime.elf')],text=True)
    syms={f[2]:int(f[0],16) for line in raw.splitlines() if len(f:=line.split())==3}
    m=prepare(0,0)
    def caller(first,last,target):
        lo,hi=syms[first],syms[last]
        code=bytes(m.u.mem_read(lo,hi-lo));pattern=b'\x4e\xb9'+target.to_bytes(4,'big')
        sites=[lo+i+6 for i in range(len(code)-5) if code[i:i+6]==pattern]
        assert len(sites)==1,(first,sites)
        return sites[0]
    cc_pc=caller('scn_ccnote','scn_clear',0x40010bc8)
    mix_pc=caller('scn_morph','scn_invalidate',0x4009eec8)
    # A track with a saved DEST (any) goes out of the ports; a T1..T8 track's
    # scene CCs reach its audio track only (its channel is a stand-in).
    for track in range(8):
        for case in ('dest-0','dest-1','dest-2','target'):
            for kind in ('sequence','mix-cached','mix-tail'):
                m=prepare(track,int(case[-1]) if case!='target' else 0)
                if case=='target':
                    m.put(0x40171442+36*track,0,1)
                    m.put(0x40171442+36*track+12,(track+1)<<4,1)
                    m.call('lb_part_sync')
                    assert m.get(0x46c76de0+68*track,1)==track+1, 'no stand-in channel'
                if kind=='sequence':
                    msg=(0xb0|(track if case=='target' else 0),34,70);m.u.mem_write(MSG,bytes(msg))
                    before={reg:0x10203040+i for i,reg in enumerate(REGS)}
                    before[UC_M68K_REG_D7]=track
                    m.call(0x40010bc8,(3,MSG),regs=before,stop=cc_pc,return_pc=cc_pc)
                    assert all(m.u.reg_read(reg)==value for reg,value in before.items())
                else:
                    msg=(0xb0|(track if case=='target' else 0),34,80)
                    for t in range(8):
                        m.put(0x40171360+32*t,4,1)
                        m.put(0x46c76dc0+68*t+30,4,1)
                        m.put(0x46c76dc0+68*t+52,34,1)
                    active=(track+1)%8 if kind=='mix-tail' else track
                    m.put(0x8000000c,(255 ^ (1 << active)) << 8)
                    m.call(0x4009eec8,(track,20,80,0),stop=mix_pc,return_pc=mix_pc)
                if case=='target' and kind!='sequence':
                    # Stock's control emitter reads the Part's CHAN, OFF on a
                    # target track: the mixer sends nothing for it.
                    outputs(m,[],1)
                else:
                    outputs(m,[msg],1 if case=='target' else 0)
    # Ordinary global senders bypass the bridge, even on a target track's channel.
    m=prepare(0,0)
    m.put(0x40171442,0,1);m.put(0x40171442+12,1<<4,1);m.call('lb_part_sync')
    m.u.mem_write(MSG,bytes((0xb0,34,70)))
    m.call(0x40010bc8,(3,MSG),regs={UC_M68K_REG_D7:0},stop=0x40012340,return_pc=0x40012340)
    outputs(m,[(0xb0,34,70)],0)
    out=ROOT/'out/midi-routing-scenes';out.mkdir(exist_ok=True)
    (out/'result.json').write_text(json.dumps(dict(
        image_sha256=hashlib.sha256((ROOT/'out/mainos_bus.bin').read_bytes()).hexdigest(),
        tracks=8, cases=['saved DEST EXT/INT/BOTH','T1..T8 target'], producers=['sequence','mix-cached','mix-tail'],
        ordinary_sender_bypass=True,
        scope='Installed machine-code producer checks; RTOS project routing is tested separately.'),indent=2)+'\n')
    print('[ok] Scenes sequence and mixer: eight tracks; a saved DEST goes out, a T1..T8 target keeps its CCs inside; registers and ordinary sender bypass')


if __name__=='__main__':main()
