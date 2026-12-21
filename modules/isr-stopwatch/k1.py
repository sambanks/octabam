# k1.py LABEL BARS IS_N: A09 by MIDI clock + START; the stopwatch's ring read once a bar, mid-bar. Reads and MIDI only, no USB audio.
import mido,time,sys,threading,pickle,struct
S=__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/'; sys.path[:0]=['tools/hw',S]; import ot_events as ev, load_meter as lm, seg
lab,N,A=sys.argv[1],int(sys.argv[2]),int(sys.argv[3],16); BPM=147.0417; BAR=240/BPM
d=lm.libusb_device(); pk=lambda a,n: bytes(d.ctrl_transfer(0xc0,0x58,a>>16,a&0xffff,n,timeout=1000)); st=lambda: list(ev.peek(pk,0x800065b8,9))
name=ev.peek(pk,0x100f8378,24).split(b'\0')[0]
if name!=b'FORSAM1' or st()[3]==1 or st()[5:7]!=[0,8]: sys.exit(f'not ready {name} {st()}')
LEN=16+192*144; got={}
def ring():
    b=b''; 
    while len(b)<LEN: m=min(248,LEN-len(b)); b+=pk(A+len(b),m)
    n,k,s=seg.parse(b); lo=max(x['n'] for x in s)
    for x in s:
        if x['n']<n-1 and x['t'][31][1]: got[x['n']]=x        # a finished slot; the one being written is skipped
    return n,k
t=time.time(); print('idle',ring(),'read takes %.0f ms'%((time.time()-t)*1e3)); got.clear()
o=mido.open_output('Elektron Octatrack DPS-1'); halt=threading.Event()
def clk():
    t=time.perf_counter(); dt=60/BPM/24
    while not halt.is_set(): o.send(mido.Message('clock')); t+=dt; time.sleep(max(0,t-time.perf_counter()))
marks=[]
try:
    threading.Thread(target=clk,daemon=True).start(); time.sleep(.5); T0=time.perf_counter(); n0=ring()[0]; T0=time.perf_counter(); o.send(mido.Message('start')); time.sleep(.3); print('state',st()); last=None
    for b in range(N):
        time.sleep(max(0,T0+(b+.655)*BAR-time.perf_counter())); n,k=ring(); marks.append((b,time.perf_counter()-T0,n,k))
        if n==last: print('FRAMES STOPPED'); break
        last=n
finally: o.send(mido.Message('stop')); time.sleep(.4); halt.set(); print('stopped',st())
pickle.dump({'slots':got,'marks':marks,'BAR':BAR},open(S+f'seg_{lab}.pkl','wb')); print(lab,'slots',len(got),'kept',marks[-1][3]-marks[0][3],'bars',len(marks))
