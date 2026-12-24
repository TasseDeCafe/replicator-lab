"""recipes with three or more gliders from the pruned searches -> multi.json (merged, waits computed, dominated ones dropped)"""
import subprocess,json,collections,sys,glob
seen=set();L=[]
for f in ['d3.txt','d4.txt','d5.txt','d6a.txt','e5c6.txt','e6c5.txt','e6c6b.txt','e7c5b.txt','e7c5c.txt','e8c5.txt','e6c6c.txt']+sorted(glob.glob('t?c*.txt')):
    try: F=open(f)
    except FileNotFoundError: continue
    for l in F:
        l=l.strip()
        if l.count('|')!=2: continue
        a,b,c=l.split('|')
        if a in seen or len(c.split())<6 or len(c.split())%2: continue
        seen.add(a);L.append(l)
w=subprocess.run(['./wait','8'],input='\n'.join(L)+'\n',capture_output=True,text=True).stdout.splitlines();assert len(w)==len(L),(len(w),len(L))
R=collections.defaultdict(list)
for l in w:
    a,b,c,d=l.split('|');p=list(map(int,a.split()));b=list(map(int,b.split()));c=list(map(int,c.split()));W=int(d.split(';')[0])
    if W>300: continue
    o=list(zip(c[::2],c[1::2]));gaps=p[1:];phase=p[0]
    key=(tuple((o[0][0]-x,t%2) for x,t in o),tuple(t-o[0][1] for x,t in o),o[0][0]%2)
    st=phase-4*o[0][0];fr=st+sum(gaps)+W-120*b[0];R[key].append((b[0],-st,fr,len(p),phase,tuple(gaps),W,o[0][0],o))
out=[]
for k,v in R.items():
    v.sort();keep=[]
    for r in v:
        if any(q[0]<=r[0] and q[1]<=r[1] and q[2]<=r[2] for q in keep): continue
        keep.append(r)
    for r in keep: out.append(dict(rel=[list(x) for x in k[0]],dt=list(k[1]),dpar=k[2],cost=r[0],st=-r[1],fr=r[2],n=r[3],phase=r[4],gaps=r[5],wait=r[6],d=r[7]))
json.dump(out,open('multi.json','w'));cl=collections.defaultdict(lambda:99)
for r in out: k=(r['dpar'],str(r['rel']));cl[len(r['rel']),k]=min(cl[len(r['rel']),k],r['cost'])
print(len(w),'recipes kept',len(out),collections.Counter((len(r['rel']),r['cost']) for r in out),'classes',collections.Counter((k[0],c) for k,c in cl.items()))
