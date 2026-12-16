"""Linked-CF press/release ownership and stock transport dispatch."""
from pathlib import Path
exec((Path(__file__).with_name('verify_locks_link_record.py')).read_text())
put(0x460d172a,0)
for selected in (0,1):
 u.mem_write(0x100b14cc,bytes([selected]))
 for assigned in (0,1):
  put(sy['PAD_HELD'],0);put(sy['PREVIEW_ACTIVE'],0);put(sy['EDIT_HELD'],0)
  u.mem_write(sy['lk_bank'],b'\xff'*4096)
  if assigned:u.mem_write(sy['lk_bank']+256+1,b'\x17')
  assert call('bl_pad',1,1)==1 and get(sy['PAD_HELD'])==2
  assert call('bl_pad',1,0)==1 and get(sy['PAD_HELD'])==0
 # Releasing an older held pad retains the newer pad/voice.
 u.mem_write(sy['lk_bank']+256+1,b'\x17')
 u.mem_write(sy['lk_bank']+512+1,b'\x30')
 call('bl_pad',1,1);call('bl_pad',2,1);call('bl_pad',1,0)
 assert get(sy['PAD_HELD'])==4
 assert get(sy['VOICE_PAD'])==2 and get(sy['VOICE_PAD']+4)==2
 call('bl_pad',2,0);assert get(sy['PAD_HELD'])==0
 # No pad held: transport keys must take the original stock dispatcher.
 put(0x460d1736,0);put(0x460d1aec,0)
 for key in (0x27,0x28,0x29):
  stops.clear();stops.add(0x4003173c);sp=0x47008000
  put(sp,done);put(sp+4,key);put(sp+8,1)
  u.reg_write(UC_M68K_REG_A7,sp)
  u.emu_start(sy['lk_locked_keys'],0,count=100000)
  assert u.reg_read(UC_M68K_REG_PC)==0x4003173c
  assert u.reg_read(UC_M68K_REG_A7)==sp-16
print('PASS linked source/neighbor: empty/assigned releases clear held bits; older release preserves newer voice; REC/PLAY/STOP use stock transport with no held pad')
