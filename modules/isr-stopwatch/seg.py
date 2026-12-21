# decode ISR STOPWATCH slots: seg.py parse(bytes from is_n) -> (n, kept, [slot dicts])
import struct
NAMES={1:'entry: guard, load meter, REMOTE',2:'0x4001c9b0 + entry checks',3:'to the step sequencer call',4:'step sequencer 0x4009c550',5:'after the sequencer',6:'light Part apply 0x40009e00',7:'to 0x4000b2c8',8:'0x4000b2c8..b472 (MIDI/pending)',9:'voice loop: between tracks',10:'voice loop: trig pickup b550-b770',11:'voice loop: pending copy b776-bafe',12:'voice loop: lock restore branch',13:'voice loop: Part values + lock restore bb04-c59e',14:'voice loop: lock apply c59e-c634',15:'voice loop: end',16:'track loop c87c-cae2',17:'0x400208d4',18:'level ramps cae8-cc62',19:'scene morph cc62-cf40',20:'LFOs cf40-d0de',21:'0x40004db8',22:'0x40004bd4 + module hooks',23:'record builder d0ea-d310',24:'recorders d310-d3f6',25:'render: voice engine per track (d43e)',26:'render: d440-d514',27:'render: start/second call (d52c)',28:'render: loop end',29:'d562-d94e mix + housekeeping',30:'d94e-d99a',31:'frame tail hooks (SCOPE/TUNER...)',32:'stub cost'}
def parse(b,slots=192,longs=36):
    n,kept,cur,last=struct.unpack('>4I',b[:16]); out=[]
    for i in range(slots):
        s=struct.unpack(f'>{longs}I',b[16+i*longs*4:16+(i+1)*longs*4])
        if s[0]: out.append({'n':s[0],'step':s[1],'t':{k:(s[1+k]>>8,s[1+k]&255) for k in range(1,33)}})
    return n,kept,sorted(out,key=lambda d:d['n'])
