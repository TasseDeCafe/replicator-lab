"""exact check of a combined route: all slow gliders with their real arrival times at the near and at the far site"""
import sys,json,pickle,time
sys.dont_write_bytecode=True
sys.path.insert(0,__import__('os').environ['LAB'])
from life import Engine
from gaps import *
T4=[[(0,0),(1,0),(1,1),(2,-1),(2,1)],[(0,0),(0,1),(1,-1),(1,1),(2,1)],[(0,0),(0,1),(1,1),(1,2),(2,0)],[(0,0),(0,1),(0,2),(1,2),(2,1)]]
def glider(l,ah,R0):
    for j in range(4):
        num=j-ah
        if num&1: continue
        D=R0+num//2;s=D+l
        if s&1: continue
        x=s>>1;y=l-x;return {(x+a,y+b) for a,b in T4[j]}
    raise ValueError
def times(f,R):
    j=json.load(open(f))[0];o=timeline(f,R);k=[i for i,x in enumerate(o) if x[0]=='M'][0];pre,post=o[:k],o[k+1:]
    fr=[tuple(map(int,l.split())) for l in open('frf1m.txt').read().split('\n')[1:] if l.strip()][j['root']]
    # spent before the marker, counted from the start of window 0
    t=j['trail'][::-1];sp=fr[1]
    from opt import swims
    for e in t:
        if e[0]==-9: break
        if e[8]<e[7]: sp+=swims(e[7]%8,e[7]-e[8],0)[0]
        sp+=R[e[6]]['cost']
    c0=sp
    A=[(*x[:3],x[3]+120*fr[1],*x[4:]) for x in pre];B=[(*x[:3],x[3]+120*(c0+7),*x[4:]) for x in post];return A,B
def groups(f):
    g=[]
    for x in f:
        if x[5]==0 or not g: g.append([])
        g[-1].append(x)
    return g
def emit(f): # sorted times; recipes (rel offsets) kept whole
    return f
def runset(e,start,G,T):
    c=set(start)
    for g in G: c|=g
    T+=T%2;K=0;r=e.run({(a+K,b+K) for a,b in c},T);return frozenset((a-K,b-K) for a,b in r if -900<a-K<900 and -900<b-K<900)
def check(e,start,seq,own,alone=False):
    """compact timing against the same own recipes spaced 4800 ticks further apart"""
    recs=[];cur={}
    # group by recipe instance: consecutive entries with the same emission id
    for x in seq:
        if x[5]==0: recs.append([])
        recs[-1].append(x)
    # a helper glider (op -1) builds the same site as the numbered steps of its recipe
    fixed=[]
    for r in recs:
        real=[x for x in r if x[0]>=0];last=real[0][0];o=[]
        for x in r:
            if x[0]>=0: last=x[0];o.append(x)
            else: o.append((last,*x[1:],'helper'))
        fixed.append(o)
    if alone: fixed=[[x for x in r if own(x)] for r in fixed]
    recs=[r for r in fixed if r];pure=[r for r in recs if any(own(x) for x in r)]
    t0=min(x[3] for r in pure for x in r);p0=[x for r in pure for x in r if x[3]==t0][0][2];l0=0
    def g(x,add): return glider(x[1],p0-(x[3]+add-t0),400)
    mine=[[x for x in r if own(x)] for r in pure]
    allx=[x for r in recs for x in r]
    par=[x for x in allx if (p0-(x[3]-t0)-x[2])%2]
    if par: print('  parity mismatch',len(par),par[:3])
    def compact(m):
        tm=max(x[3] for r in mine[:m] for x in r);keep=set(map(id,(x for r in mine[:m] for x in r)))
        return runset(e,start,[g(x,0) for x in allx if id(x) in keep or (not own(x) and x[3]<=tm+800)],tm-t0+7000)
    W=[frozenset(start)]
    for r in mine:
        a=min(x[3] for x in r);a-=(a-t0)%2;b=max(x[3] for x in r)
        W.append(runset(e,W[-1],[glider(x[1],p0-(x[3]-a),400) for x in r],b-a+5000))
    wide=lambda m:W[m]
    def good(m): return compact(m)==wide(m)
    n=len(mine);print('  recipes',n,'final cells',len(wide(n)),end=' ')
    if good(n): return -1,mine
    lo,hi=0,n
    while hi-lo>1:
        mid=(lo+hi)//2
        if good(mid): lo=mid
        else: hi=mid
    return hi-1,mine
if __name__=='__main__':
    R=json.load(open('reclist.json'));e=Engine();O=pickle.load(open('n1m_states.pkl','rb'))[0]
    F=frozenset((a-17,b-17) for a,b in pickle.load(open('opsf1m.pkl','rb'))['ref'][0])
    for fn in sys.argv[1:]:
        A,B=times(fn,R)
        for name,start,seq,own in (('near',O[0],B,lambda x:x[0]>=215),('far',F,A+B,lambda x:x[0]<215)):
            t=time.time();print(fn,name)
            i,f=check(e,start,seq,own,name=='far');print('OK' if i<0 else ('FAILS at',i,f[max(0,i-1):i+1]),round(time.time()-t,1),'s',flush=True)
