"""DP over construction graph with single and two-glider recipes. Composition edges only (to be verified in Life)."""
import sys,json,pickle,collections,time
sys.dont_write_bytecode=True
R=__import__('os').environ['LAB'];sys.path.insert(0,R)
from functools import lru_cache
from compiler import *
from experiments.phases.schedule import swims
from experiments.redesign.search import trim
CAT=json.load(open('cat.json'));BOOK=library()
singles=collections.defaultdict(list) # (lane parity handled by start mod) (phaseflag even=1, dpar)
S1=[r for r in CAT if len(r['rel'])==1]
for k,v in BOOK.items():
    if not k.startswith('NE'):continue
    for r in v:
        if r.consumed>5: continue
        S1.append(dict(rel=[[0,1 if k.endswith('odd') else 0]],dt=[0],dpar=r.offset%2,cost=r.consumed,st=r.phase-4*r.offset,fr=r.phase-4*r.offset+sum(r.gaps)+r.wait-120*r.consumed,n=len(r.gaps)+1,phase=r.phase,gaps=list(r.gaps),wait=r.wait,d=r.offset))
def prune(L):
    L=sorted(L,key=lambda r:(r['cost'],-r['st'],r['fr'],r['n']));K=[]
    for r in L:
        if not any(q['cost']<=r['cost'] and q['st']>=r['st'] and q['fr']<=r['fr'] and q['n']<=r['n'] for q in K): K.append(r)
    return K
S1=prune([r for r in S1 if r['rel'][0][1]==0 and r['dpar']==0])+prune([r for r in S1 if r['rel'][0][1]==0 and r['dpar']==1])+prune([r for r in S1 if r['rel'][0][1]==1 and r['dpar']==0])+prune([r for r in S1 if r['rel'][0][1]==1 and r['dpar']==1])
D2=[r for r in CAT if len(r['rel'])==2]
def optimize(graph,levels,frontier,origin,exclude,doubles=True,pairs=None):
    """pairs: optional dict (u,w)->list of (lane1,recipe index) verified edges; else composition"""
    finish=len(levels)-1,levels[-1][0]
    order=sorted(graph,key=lambda u:(u[0],sorted(u[1])))
    @lru_cache(None)
    def opts(lane,ph): # ph 1=even
        out=[]
        for r in S1:
            if r['rel'][0][1]==1-ph and (origin-lane-r['d'])%2==0:
                b=5+4*(origin-lane);out.append((b+r['st'],b+r['fr'],r['cost'],r['n'],r))
        return out
    bykey=collections.defaultdict(list)
    for i,r in enumerate(D2): bykey[1-r['rel'][0][1]].append((i,r))
    pending={(0,levels[0][0]):frontier}
    for u in order:
        if u not in pending: continue
        paths=pending.pop(u);best=(1e9,0)
        two=[]
        if doubles:
            for v,arr in graph[u].items():
                for w,arr2 in graph.get(v,{}).items():
                    s2=set(map(tuple,arr2))
                    for l,ph in arr:
                        if (u[0],l,ph)==exclude: continue
                        for i,r in bykey[ph]:
                            if (origin-l-r['d'])%2: continue
                            l2=l+r['rel'][1][0];p2=1-r['rel'][1][1]
                            if (l2,p2) in s2 and (v[0],l2,p2)!=exclude:
                                b=5+4*(origin-l);two.append((w,b+r['st'],b+r['fr'],r['cost'],r['n'],(l,i)))
        for ready in sorted(paths):
            spent,size,trail=paths[ready]
            if (spent,size)>=best: continue
            best=spent,size
            def put(v,start,free,cost,count,tag):
                extra,offs=((0,()) if start>=ready else swims(ready%8,ready-start,0))
                sc=spent+cost+extra,size+count+len(offs)
                new=pending.setdefault(v,{})
                if free not in new or sc<new[free][:2]: new[free]=(*sc,(trail,tag))
            for v,arr in graph[u].items():
                for l,ph in arr:
                    if (u[0],l,ph)==exclude: continue
                    for start,free,cost,count,r in opts(l,ph): put(v,start,free,cost,count,('1',u,v,l,ph))
            for w,start,free,cost,count,tag in two: put(w,start,free,cost,count,('2',u,w)+tag)
    return pending[finish]
if __name__=='__main__':
    import glob
    print('singles',len(S1),collections.Counter((r['cost'],r['rel'][0][1],r['dpar']) for r in S1),'doubles',len(D2))
    from loop import Loop
    from life import Engine
    e=Engine();loop=Loop.load(e);times=loop.times
    for dbl in (False,True):
        for win,secs in ((0,(0,1)),(1,(2,))):
            begin,end=WINDOWS[win];f={times[begin-1]+MIN_GAP:(0,0,None)}
            for s in secs:
                try: G=pickle.load(open({0:'g0-8.pkl',1:'g1-11.pkl',2:'g2-15.pkl'}[s],'rb'))
                except FileNotFoundError: print('missing',s);f=None;break
                t=time.time();f=optimize(G['graph'],G['levels'],f,G['origin'],G['exclude'],dbl)
                print('section',s,'dbl',dbl,min(v[:2] for v in f.values()),round(time.time()-t,1),flush=True)
            if not f: continue
            old=sum(r.consumed for _,r in decode(times,BOOK,begin,end));limit=times[end]-old*PERIOD
            c,n,h=min((v for a,v in f.items() if a<=limit),key=lambda v:v[:2])
            tr=[]
            while h: h,x=h;tr.append(x)
            tr.reverse();print('window',win,'cost',c,'pulses',n,'doubles',sum(x[0]=='2' for x in tr),'outputs',sum(int(x[0]) for x in tr),flush=True)
            pickle.dump(tr,open(f'tr{win}-{int(dbl)}.pkl','wb'))
