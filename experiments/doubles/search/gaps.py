"""arrival gaps between consecutive gliders of a combined route, and a check of each close pair in simulation"""
import sys,json,glob,pickle,collections
sys.dont_write_bytecode=True
from msim import *
TAU={tuple(k):v for k,v in json.load(open('tau.json'))}  # output times of each recipe, from the recipe search
def timeline(f,R):
    t=json.load(open(f))[0]['trail'][::-1];sp=0;out=[];i=0
    from opt import swims
    for e in t:
        if e[0]==-9: out.append(('M',));sp=0;continue
        r=R[e[6]];ready,start=e[7],e[8]
        if start<ready: x,_=swims(ready%8,ready-start,0);sp+=x
        n=len(r['rel']);ta=TAU.get((r['phase'],*r['gaps']));g=[(e[0],e[1],e[2])]
        if n>=2: g.append((e[9],e[4],e[5]))
        for z in range(16,len(e),3): g.append(tuple(e[z:z+3]))
        assert len(g)==n or (n==2 and e[9]<0),(e,n)
        for k,x in enumerate(g): out.append((x[0],x[1],x[2],start+120*sp-r['phase']+(ta[k] if ta else 10**7),e[6],k,n))
        sp+=r['cost']
    return out
if __name__=='__main__':
    R=json.load(open('reclist.json'))
    for f in sys.argv[1:]:
        o=timeline(f,R);miss=sum(1 for x in o if x[0]!='M' and x[3]>5e6);last={};G=collections.Counter();small=[]
        for x in o:
            if x[0]=='M': last={};continue
            s=x[0]<188
            if s in last and x[3]<5e6 and last[s][3]<5e6:
                d=x[3]-last[s][3]
                if x[5]==0 or last[s][4]!=x[4] or last[s][5]!=x[5]-1: G[d//50*50]+=1
                if (last[s][4]!=x[4] or x[5]==0) and d<330: small.append((d,last[s],x))
            last[s]=x
        print(f,'no tau',miss,'gap histogram between recipes',sorted(G.items())[:12]);print(sorted(small)[:12])
