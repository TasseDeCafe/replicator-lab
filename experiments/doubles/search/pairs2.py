"""every pair and triple of consecutive recipes of a route with true timing on a large board: consumed guns and outputs must be the union of the single ones"""
import sys,pickle,json
from bigt import *
from pairs import events
def check(pk,N=3):
    E_=events(pk);ch=[[]]
    for e in E_:
        if ch[-1] and abs((e[1][0]-120*e[2])-(ch[-1][-1][1][0]-120*ch[-1][-1][2]))>900: ch.append([])
        ch[-1].append(e)
    B=[];k=0
    for c in ch:
        _,b,rg=chunk(c,N);B+=[(x[0]+k,*x[1:]) for x in b];k+=len(c)
    return E_,B,[len(c) for c in ch]
def chunk(ev,N):
    st=[e[1][0]-120*e[2] for e in ev];mid=(min(st)+max(st))//2;K=-mid;K+=(3-5-K)%8 if False else 0
    # shift so that pulse phase matches the model (offsets are 5 mod 8)
    while (K+5)%8: K+=1
    S=[];M=[]
    for i in range(len(ev)):
        T0=120*ev[i][2]
        for n in range(1,N+1):
            if i+n<=len(ev): S.append([x-T0+K for q in ev[i:i+n] for x in q[1]]);M.append((i,n,T0))
    o=big(S);d={(i,n):(T0,r) for (i,n,T0),r in zip(M,o)};bad=[]
    ab=lambda T0,r:({g+T0//120 for g in r[0]},{(a,b+T0) for a,b in r[1]},r[2])
    for (i,n),(T0,r) in d.items():
        if n==1:
            w=ev[i][3]['cost'] if ev[i][3] else len(r[0])
            if r[2] or len(r[1])!=(len(ev[i][3]['rel']) if ev[i][3] else 0) or list(r[0])!=list(range(w)): bad.append((i,1,ev[i][0],r))
            continue
        G,O,X=ab(T0,r);wg=set();wo=set()
        for j in range(i,i+n): g,o_,x=ab(*d[j,1]);wg|=g;wo|=o_
        if X or G!=wg or O!=wo: bad.append((i,n,[ev[j][0] for j in range(i,i+n)],'gap',[ev[j+1][1][0]-ev[j][1][-1] for j in range(i,i+n-1)],'cells',X,'lost',sorted(wo-O),'extra',sorted(O-wo)))
    return ev,sorted(bad,key=lambda b:(b[1],b[0])),(min(st)+K,max(st)+K)
if __name__=='__main__':
    for f in sys.argv[1:]:
        ev,b,rg=check(f);print(f,len(ev),'events, bad',len(b),'chunks',rg);[print('  ',x) for x in b[:10]]
