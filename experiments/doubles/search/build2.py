"""usage: build2.py new0.pkl new1.pkl [--verify]"""
import sys,pickle,json,time,pathlib
sys.dont_write_bytecode=True
R_=__import__('os').environ['LAB'];sys.path.insert(0,R_)
import opt
from opt import swims,PERIOD,WINDOWS
from compiler import Plan
from life import Engine,bounds,digest,require
from loop import Loop
from research.opening import GAPS,OPENING,ORIGINAL
from experiments.redesign.rebuild import shorten_tail
def pulses(tr,R):
    P=[];sp=0
    for s,t in tr:
        for e in t:
            r=R[e[6]];ready,start=e[7],e[8]
            if start<ready:
                x,offs=swims(ready%8,ready-start,0);P+=[ready+o+sp*PERIOD for o in offs];sp+=x
            u=start+sp*PERIOD;P.append(u)
            for g in r['gaps']: u+=g;P.append(u)
            sp+=r['cost']
    return P,sp
def plan(times,routes):
    start=len(ORIGINAL);saved=(sum(ORIGINAL)-sum(GAPS))//8*8;P=OPENING.copy();ch=[dict(opening=len(OPENING),saved_ticks=saved)]
    for (begin,end),(c,n,old,tr,R) in zip(WINDOWS,routes):
        pl,sp=pulses(tr,R);assert sp==c and len(pl)==n,(sp,c,len(pl),n)
        P.extend(t-saved for t in times[start:begin]+pl);gain=PERIOD*(old-c);ch.append(dict(window=[begin,end],saved_ticks=gain,intervals=c));saved+=gain;start=end
    P.extend(t-saved for t in times[start:]);g=[b-a for a,b in zip(P,P[1:])];assert min(g)>=90,min(g)
    return Plan(P,saved//8,ch)
if __name__=='__main__':
    e=Engine();loop=Loop.load(e);routes=[pickle.load(open(f,'rb')) for f in sys.argv[1:3]]
    p=shorten_tail(plan(loop.times,routes),loop.times);seed=loop.assemble(p.times,p.trim)
    print('seed',bounds(seed),len(seed),'cells, cycle',p.cycle,'lap',p.lap,flush=True);pickle.dump((p,seed),open('cand.pkl','wb'))
    if '--verify' in sys.argv:
        from experiments.phases.search import check
        t=time.time();print(check(pathlib.Path(opt.__file__).parent/'verified',e,p,seed,dict(redesign='doubles')),round(time.time()-t))
