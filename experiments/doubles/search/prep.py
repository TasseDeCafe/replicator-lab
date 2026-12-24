"""Write sec{s}.txt: construction steps as local pattern -> change rules, plus detour macros."""
import sys;sys.dont_write_bytecode=True
import pickle,json,collections
sys.path.insert(0,__import__('os').environ['LAB'])
from msim import *
from life import tick
from experiments.phases.search import CATALOG
import experiments.redesign.search as RS
def dil(s,r=2): return {(x+a,y+b) for x,y in s for a in range(-r,r+1) for b in range(-r,r+1)}
def main(s,extra=()):
    O=pickle.load(open(f'ops{s}.pkl','rb'));ref,odd=O['ref'],O['odd'];n=len(ref)-1;X=O['X']
    sig=lambda c:(c|frozenset(tick(c)),c&frozenset(tick(c)))
    sigs=[(a|b,a&b) for a,b in zip(ref,odd)]
    macros=[] # (first,last+1,[steps]) step=(gliders[(l,ph)],R,(e,o)before,(e,o)after)
    def step(e,o,gl,res,D): 
        ro=frozenset(tick(res));return (gl,D,(e,o),(res,ro))
    for i in range(n):
        for l,p,res,D in O['alts'][i]: macros.append((i,i+1,[step(ref[i],odd[i],[(l,p,0)],res,D)]))
    rows=json.loads(CATALOG.read_text())["matches"]+json.loads((RS.HERE/"triples.json").read_text())
    ok=0;base,off=O.get('base',(s,0))
    for r in [[r[1]-off,r[2]-off]+r[3:] for r in rows if r[0]==base]:
        if r[0]<0 or r[1]>n: continue
        a,b,*g=r
        for f in (0,1):
            c=ref[a];o=odd[a];st=[]
            for l,p in zip(g[::2],g[1::2]):
                res=one(c,[l],[p^f])
                if not res: break
                res=frozenset(res)
                try: D=region(c,[l],[p^f],X,1650)
                except AssertionError: break
                st.append(step(c,o,[(l,p^f,0)],res,D));c=res;o=frozenset(tick(res))
            else:
                if (c|o,c&o)==sigs[b]: macros.append((a,b,st));ok+=1
    print('detours',ok)
    try: dbl=pickle.load(open(f'dbl{s}.pkl','rb'))
    except FileNotFoundError: dbl=[]
    for a,b,l1,p1,l2,dt in dbl:
        c=ref[a];o=odd[a];res=one(c,[l1,l2],[p1,p1-dt])
        D=region(c,[l1,l2],[p1,p1-dt],X);macros.append((a,b,[step(c,o,[(l1,p1,0),(l2,(p1-dt)%2,dt)],frozenset(res),D)]))
    print('double macros',len(dbl))
    # local searched routes
    import os
    dt={'f1':(os.environ.get('DT1','dt1.json'),28),'n1':(os.environ.get('DT2','dt2.json'),37),'f1m':(os.environ.get('DT1','dt1.json'),28-int(os.environ.get('NMK','0'))),'n1m':(os.environ.get('DT2','dt2.json'),37-int(os.environ.get('NMK','0')))}.get(s)
    if dt and os.path.exists(dt[0]) and '--nodt' not in sys.argv:
        R=json.load(open('reclist.json'));seen=set();good=bad=0;stat=collections.Counter()
        J=[json.loads(l) for l in open(dt[0])];J.sort(key=lambda j:j['spent'])
        for j in J:
            a,b=j['a']-dt[1],j['b']-dt[1];tr=j['trail'][::-1]
            if a<0 or b>n or len(tr)>4 or b-a<len(tr): stat['shape']+=1;continue
            gs=[[(e[1],e[2]%2,0)]+([(e[4],(e[2]-R[e[6]]['dt'][1])%2,R[e[6]]['dt'][1])] if e[3] else []) for e in tr]
            done=False
            for f in (0,1):
                key=(a,b,str([[(l,p^f,t) for l,p,t in g] for g in gs]))
                if key in seen: done=True;break
                c=ref[a];o=odd[a];st=[]
                for g in gs:
                    g=[(l,p^f,t) for l,p,t in g];L=[x[0] for x in g];P=[g[0][1]-x[2] for x in g];res=one(c,L,P)
                    if not res: break
                    res=frozenset(res)
                    try: D=region(c,L,P,X,1650)
                    except AssertionError: break
                    st.append(step(c,o,g,res,D));c=res;o=frozenset(tick(res))
                else:
                    if (c|o,c&o)==sigs[b]: macros.append((a,b,st));seen.add(key);done=True;good+=1;stat[b-a,j['spent']]+=1
            if not done: bad+=1
        print('searched routes',good,'unusable',bad,sorted(stat.items(),key=str))
    # bounding box over everything
    allc=set().union(*ref,*odd)
    for _,_,st in macros:
        for g,D,(e,o),(e2,o2) in st: allc|=e2|o2
    x0=min(x for x,y in allc);x1=max(x for x,y in allc);y0=min(y for x,y in allc);y1=max(y for x,y in allc)
    W=(x1-x0)//64+1;H=y1-y0+1
    def words(cells):
        d=collections.defaultdict(int)
        for x,y in cells:
            if x0<=x<=x1 and y0<=y<=y1: d[(y-y0)*W+(x-x0)//64]|=1<<((x-x0)%64)
        return d
    def plane(c): d=words(c);return [d.get(i,0) for i in range(W*H)]
    L=[f'{n} {W} {H} {x0} {y0} {X} {O["origin"]} {len(macros)}']
    ex=O['exclude'];L.append(' '.join(map(str,ex)) if ex else '-1 0 0')
    for c in (ref[0],odd[0],ref[n],odd[n]): L.append(' '.join('%x'%v for v in plane(c)))
    for a,b,st in macros:
        L.append(f'{a} {b} {len(st)}')
        for g,D,(e,o),(e2,o2) in st:
            R=words(dil(D));we,wo,de,do=words(e),words(o),words(e^e2),words(o^o2)
            L.append(f'{len(g)} '+' '.join(f'{l} {p} {t}' for l,p,t in g)+f' {len(R)} {len(set(de)|set(do))}')
            L.append(' '.join(f'{i} {m:x} {we.get(i,0)&m:x} {wo.get(i,0)&m:x}' for i,m in sorted(R.items())))
            L.append(' '.join(f'{i} {de.get(i,0):x} {do.get(i,0):x}' for i in sorted(set(de)|set(do))))
    open(f'sec{s}.txt','w').write('\n'.join(L)+'\n');print('section',s,'n',n,'macros',len(macros),'W',W,'H',H)
if __name__=='__main__': main(int(sys.argv[1]) if sys.argv[1].isdigit() else sys.argv[1])
