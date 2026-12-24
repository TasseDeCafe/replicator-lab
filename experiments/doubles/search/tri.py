import json
C=json.load(open('multi.json'));R=json.load(open('reclist.json'));K=lambda r:json.dumps([r['rel'],r['dt'],r['phase'],list(r['gaps']),r['wait']]);have={K(r):i for i,r in enumerate(R)};L=[]
for r in C:
    if K(r) not in have: have[K(r)]=len(R);R.append(r)
    a=r['rel'];L.append(f"{r['cost']} {r['st']} {r['fr']} {r['n']} {r['dpar']} {len(a)} {have[K(r)]} "+' '.join(f"{x} {1-p} {t}" for (x,p),t in zip(a,r['dt'])))
json.dump(R,open('reclist.json','w'));open('multi.txt','w').write(f'{len(L)}\n'+'\n'.join(L)+'\n');print(len(L),'multi recipes',len(R))
