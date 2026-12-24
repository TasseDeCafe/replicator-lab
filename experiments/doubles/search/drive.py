"""Run beam on a window. usage: drive.py window beam threads win alpha [tag]"""
import sys;sys.dont_write_bytecode=True
import json,pickle,subprocess,collections,os,time
import opt
from opt import swims,PERIOD,MIN_GAP,WINDOWS,BOOK,decode
times=pickle.load(open('loop.pkl','rb'))[1]
def recipes(path='recipes.txt',cat='cat.json',maxc=6):
    C=json.load(open(cat));S=opt.S1
    cl=collections.defaultdict(list)
    for r in C:
        if len(r['rel'])==2 and r['cost']<=maxc: cl[r['dpar'],r['rel'][0][1],r['rel'][1][0],r['rel'][1][1]].append(r)
    D=[]
    for k,v in cl.items():
        v.sort(key=lambda r:(r['cost'],-r['st'],r['fr'],r['n']));K=[]
        for r in v:
            c=sum(q['cost']<=r['cost'] and q['st']>=r['st'] and q['fr']<=r['fr'] for q in K)
            if c<2 or os.environ.get('ALLDT'): K.append(r)
        D+=K
    R=S+D
    if os.path.exists('reclist.json'): # keep indices stable: only ever append
        old=json.load(open('reclist.json'));K=lambda r:json.dumps([r['rel'],r['dt'],r['phase'],list(r['gaps']),r['wait']]);have={K(r) for r in old};R=old+[r for r in R if K(r) not in have]
    json.dump(R,open('reclist.json','w'));L=[str(len(R))]
    for r in R:
        two=len(r['rel'])==2
        L.append(f"{r['cost']} {r['st']} {r['fr']} {r['n']} {r['dpar']} {1-r['rel'][0][1]} {r['rel'][1][0] if two else 9999} {1-r['rel'][1][1] if two else 0} {r['dt'][1] if two else 0}")
    if not os.path.exists('swim.txt'):
        o=[]
        for a in range(8):
            for m in range(1000):
                e,off=swims(a,m,0) if m else (0,());o.append(f'{e} {len(off)}')
        open('swim.txt','w').write('\n'.join(o))
    open(path,'w').write('\n'.join(L)+'\n'+open('swim.txt').read()+'\n');return R
def run(s,front,N,th,win,alpha,tag,prices=None,bans=None,rec='recipes.txt'):
    fr=sorted(front);open(f'fr{tag}{s}.txt','w').write(f'{len(fr)}\n'+'\n'.join(f'{r} {front[r][0]} {front[r][1]}' for r in fr)+'\n')
    a=[os.environ.get('BEAM','./beam'),f'sec{s}.txt',rec,f'fr{tag}{s}.txt',str(N),str(th),str(win),str(alpha),f'out{tag}{s}.json',prices or '/dev/null'];a+= [bans] if bans else []
    subprocess.run(a,check=True)
    J=json.load(open(f'out{tag}{s}.json'));F={}
    for j in J:
        k=j['ready'];sc=(j['spent'],j['size'])
        if k not in F or sc<F[k][:2]: F[k]=(*sc,(front[fr[j['root']]][2],s,j['trail']))
    return F
def window(w,N,th,win,alpha,tag,prices=None,secs=None,**k):
    begin,end=WINDOWS[w];f={times[begin-1]+MIN_GAP:(0,0,None)}
    for s in (secs or ((0,1),(2,))[w]): f=run(s,f,N if s else 3000,th,win,alpha,tag,(prices or {}).get(s),**k)
    old=sum(r.consumed for _,r in decode(times,BOOK,begin,end));limit=times[end]-old*PERIOD
    c,n,h=min((v for a,v in f.items() if a<=limit),key=lambda v:v[:2]);tr=[]
    while h: h,s,t=h;tr.append((s,t[::-1]))
    return c,n,old,tr[::-1]
if __name__=='__main__':
    w,N,th,win=map(int,sys.argv[1:5]);alpha=float(sys.argv[5]);tag=sys.argv[6] if len(sys.argv)>6 else 'a'
    R=recipes();pr={s:f'price{s}.txt' for s in (0,1,2) if os.path.exists(f'price{s}.txt')} if '--prices' in sys.argv else None
    secs=[int(x) if x.isdigit() else x for x in sys.argv[7].split(',')] if len(sys.argv)>7 and sys.argv[7][0]!='-' else None
    t=time.time();c,n,old,tr=window(w,N,th,win,alpha,tag,pr,secs)
    ops=sum(len(x[1]) for x in tr);d=sum(e[3] for x in tr for e in x[1]);print(f'window {w}: {c} intervals, {n} pulses, {ops} ops, {d} doubles, {time.time()-t:.0f}s')
    pickle.dump((c,n,old,tr,R),open(f'beam{tag}{w}.pkl','wb'))
