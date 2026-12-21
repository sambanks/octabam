import pickle,statistics as st,collections,sys
S=__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/'; sys.path.insert(0,S); import seg
D=pickle.load(open(S+'seg_k1.pkl','rb')); sl=D['slots']; n0=D['marks'][0][2]; c=st.median(d['t'][32][0] for d in sl.values())
B={18:15,19:15.5,20:22,21:2.8,22:7,23:4,24:18}   # each segment without the nested interrupt (max of the per-step medians without it)
R=[]
for n,d in sorted(sl.items()):
    if n<=n0+4500: continue
    t={k:(v[0]-v[1]*c)/132 for k,v in d['t'].items() if k!=32}; tr=d['t'][14][1]; w=None; at=t[1]
    for k in range(2,25):
        if k in B and t[k]-B[k]>30: w=k; break
    R.append([n,(d['step']&0xffff)+1 if tr else 0,tr,t,w])
# 25 and 26: bimodal per trig count
for r in R:
    if r[4] is None:
        for k in (25,26):
            lo=sorted(q[3][k] for q in R if q[2]==r[2])[0 if r[2]==1 else len([1 for q in R if q[2]==r[2]])//4]
            if r[3][k]-lo>30: r[4]=k; break
N=49.0
print('nested interrupt found in segment:',{s:collections.Counter(r[4] or 27 for r in R if r[1]==s).most_common(4) for s in range(17)})
def adj(r):
    t=dict(r[3]); t[r[4] or 27]-=N; return t
G=collections.defaultdict(list)
for r in R: G[r[1]].append(adj(r))
A={s:{k:st.mean(t[k] for t in G[s]) for k in range(1,32)} for s in G}
Z=A[0]; oth={k:st.mean(A[s][k] for s in range(2,17)) for k in range(1,32)}
print('%-50s %7s %7s %7s %7s'%('us, nested interrupt taken out','step 1','2-16','no trig','1-calm'))
for k in sorted(range(1,32),key=lambda k:-(A[1][k]-Z[k])): print('%2d %-47s %7.1f %7.1f %7.1f %7.1f'%(k,seg.NAMES[k],A[1][k],oth[k],Z[k],A[1][k]-Z[k]))
print('sum',*[round(sum(v[k] for k in range(2,32)),1) for v in (A[1],oth,Z)],'+ 49 nested')
print('render 27 (nested out) by step',{s:round(A[s][27]) for s in range(17)})
