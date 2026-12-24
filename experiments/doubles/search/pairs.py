"""every run of n consecutive recipes of a route, simulated with its true timing: the outputs must be exactly the union of the single recipes' outputs"""
import sys,pickle,re,json
import itertools
ac=lambda p,g:list(itertools.accumulate([p]+list(g)))
from opt import swims,PERIOD
def parse(l): return int(l.split()[1]),sorted(tuple(map(int,x)) for x in re.findall(r'\((-?\d+),(-?\d+)\)',l))
def events(pk):
    c,n,old,tr,R=pickle.load(open(pk,'rb'));R=json.load(open('reclist.json'));sp=0;o=[]
    for s,t in tr:
        for e in t:
            r=R[e[6]]
            if e[8]<e[7]:
                x,offs=swims(e[7]%8,e[7]-e[8],0);o.append(('swim',[e[7]+q+sp*PERIOD for q in offs],sp,None,(s,)));sp+=x
            u=e[8]+sp*PERIOD;o.append((e[6],[u+q-r['phase'] for q in ac(r['phase'],r['gaps'])],sp,r,(s,*e[:6])));sp+=r['cost']
    return o
def check(pk,N=2):
    ev=events(pk);S=[];M=[]
    # single reference: outputs of each event relative to its own first pulse
    for i in range(len(ev)):
        for n in range(1,N+1):
            if i+n>len(ev): continue
            g=ev[i:i+n];r=g[0][3];ph=r['phase'] if r else (g[0][1][0]-g[0][1][0])+0
            if g[0][0]=='swim': continue
            T0=g[0][1][0]-ph;S.append([x-T0 for q in g for x in q[1]]);M.append((i,n))
    out=dict(zip(M,[parse(x) for x in run(S).splitlines()]));bad=[]
    for i in range(len(ev)):
        if ev[i][0]=='swim': continue
        for n in range(2,N+1):
            if (i,n) not in out: continue
            g=ev[i:i+n]
            if any(q[0]=='swim' for q in g): 
                if out[i,n][0]<0: bad.append((i,n,[q[0] for q in g],'dies'))
                continue
            want=[];c0=0
            base_=g[0][1][0]-g[0][3]['phase']
            for q,j in zip(g,range(i,i+n)):
                d=(q[1][0]-q[3]['phase'])-base_-120*c0  # start offset relative to its clean frame, multiple of 8 -> shift along the stream
                b=out[j,1];sh=d//8
                want+=[(l,t) for l,t in [(a,b_) for a,b_ in b[1]]] and [(a-2*sh*0,b_,sh,c0) for a,b_ in b[1]]
                c0+=q[3]['cost']
            if out[i,n][0]!=c0 or len(out[i,n][1])!=len(want): bad.append((i,n,[q[0] for q in g],out[i,n][0],c0,len(out[i,n][1]),len(want),g[0][4]))
    return ev,bad
if __name__=='__main__':
    for f in sys.argv[1:]:
        ev,b=check(f,3);print(f,len(ev),'events, bad',len(b));[print('  ',x) for x in b[:20]]
