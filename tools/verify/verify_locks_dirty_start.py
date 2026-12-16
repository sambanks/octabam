"""Hardware-like startup: the runtime .bss contains old sample data."""
from pathlib import Path
exec((Path(__file__).resolve().parents[2]/'tools/verify/locks_harness.py').read_text().replace("sy['lk_ensure']","-1"))
lo,hi=sy['__bss_start'],sy['_end']
u.mem_write(lo,b'\x5a'*(hi-lo))
u.mem_write(0x80000002,b'\0');u.mem_write(0x80000003,b'\0')
u.mem_write(0x100b14cc,b'\0');put(0x80000012,0);put(0x460d16f0,6)
call('lk_ensure')
bank=bytes(u.mem_read(sy['lk_bank'],4096))
print('Dirty-start assigned bytes:',sum(x!=255 for x in bank),'of',len(bank),'values',sorted(set(bank)))
assert bank==b'\xff'*4096,'uninitialised RAM was treated as saved pad locks'
assert get(sy['PAD_HELD'])==0 and get(sy['PREVIEW_ACTIVE'])==0
print('PASS dirty-RAM startup: all 16 pads / all 8 tracks empty; no active pad or preview')
# Capture the same paired stock red/green LED calls the panel receives.
led={}
def leds(uc,a,z,d):
 if a not in (0x400135b0,0x40013784):return
 sp=uc.reg_read(UC_M68K_REG_A7);index=get(sp+4)
 uc.reg_write(UC_M68K_REG_PC,get(sp));uc.reg_write(UC_M68K_REG_A7,sp+4)
u.hook_add(UC_HOOK_CODE,leds)
def paint():
 led.clear();u.mem_write(0x460ba98c,b"\0"*64);stops.clear();stops.add(0x400444f2)
 sp=0x47008000;put(sp,done);u.reg_write(UC_M68K_REG_A7,sp)
 u.emu_start(sy['lk_leds'],0,count=1000000)
 assert u.reg_read(UC_M68K_REG_PC)==0x400444f2
 assert u.reg_read(UC_M68K_REG_A7)==sp
 for k in range(32):led[k]=bool(u.mem_read(0x460ba98c+k//8,1)[0]&(1<<(k%8)))
paint()
assert all(led[2*k] is False and led[2*k+1] is True for k in range(16)),led
u.mem_write(sy['lk_bank']+256*4+3,b'\x25')
paint()
assert led[8] and not led[9] # assigned: red in the native bitmap.
put(sy['LAST_PAD'],4);paint();assert led[8] and not led[9] # selected: red.
# Saving/reloading a real lock still restores it; other pads remain empty.
call('lks_edit');call('lks_part_save',0,0);call('lks_part_clear',0,0);call('lks_part_reload',0,0)
expected=bytearray(b'\xff'*4096);expected[256*4+3]=37
assert bytes(u.mem_read(sy['lk_bank'],4096))==expected
print('PASS native stock LED bitmap: 16 empty green; assigned red; selected red; saved locks survive clear/reload')

put(sy['LAST_PLAYED'],4);paint();assert led[8] and led[9]
assert all(not led[2*k] and led[2*k+1] for k in range(16) if k!=4)
print('PASS last played pad yellow; other empty pads stay green; selection alone does not change played-pad colour')
