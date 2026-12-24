"""validate every recipe on the large board: alone, and followed by standard recipes at every legal time from its stated wait on. bad ones get a longer wait or are disabled"""
import json,collections,random
from bigt import *
R=json.load(open('reclist_before_wait.json'));P=lambda r,s=0:[x+s for x in ac(r['phase'],r['gaps'])]
OLD=json.load(open('tbl/waitfix_v5.json'));N0=1143
base=big([P(r) for r in R]);good=[i for i,r in enumerate(R) if base[i][0]==tuple(range(r['cost'])) and base[i][2]==0 and len(base[i][1])==len(r['rel'])]
gs=set(good);F=[i for i in good if len(R[i]['rel'])==1]
seen={}
for i in good: seen.setdefault((R[i]['phase'],*R[i]['gaps'][:1]),i)
random.seed(4);x=[i for i in seen.values() if i not in F];F=random.sample(F,10)+random.sample(x,min(6,len(x)));J=[];M=[];ref={}
for i in good:
    if i<N0: continue
    r=R[i];a=P(r)
    for f in F:
        X=a[-1]+r['wait'];X+=(R[f]['phase']-X)%8
        for z in range(0,6):
            u=X+8*z;L=u-120*r['cost'];ref[f,L]=None;J.append(a+P(R[f],u-R[f]['phase']));M.append((i,f,u-a[-1],L))
k=list(ref);o=big([P(R[f],L-R[f]['phase']) for f,L in k]);ref=dict(zip(k,o));out=big(J);bad=collections.defaultdict(set);ok=collections.defaultdict(set)
for (i,f,w,L),(g,o_,x) in zip(M,out):
    rg,ro,rx=ref[f,L];c=R[i]['cost']
    if rx or len(ro)!=len(R[f]['rel']) or rg!=tuple(range(R[f]['cost'])): continue
    want=sorted([*base[i][1],*[(a,b+120*c) for a,b in ro]]);(ok if x==0 and g==tuple(range(c+R[f]['cost'])) and sorted(o_)==want else bad)[i].add(w)
print('tests',len(J),'alone bad',len(R)-len(good),'follow bad',len(bad),{i:(R[i]['wait'],sorted(b)[-3:],max(ok[i],default=0)) for i,b in list(bad.items())[:12]})
dis=sorted(set(OLD['dis'])|{i for i in range(len(R)) if i not in gs});ch=[]
for i,w0,W in OLD['ch']: R[i]['fr']+=W-R[i]['wait'];R[i]['wait']=W
for i,b in bad.items():
    W=max(b)+1
    if W>max(ok[i],default=0): dis.append(i);continue
    ch.append((i,R[i]['wait'],W));R[i]['fr']+=W-R[i]['wait'];R[i]['wait']=W
json.dump(R,open('reclist.json','w'));L=open('recipes_v4_before_wait.txt').read().split('\n');n=int(L[0])
for i in range(n):
    q=L[1+i].split();q[2]=str(R[i]['fr']);q[0]='99' if i in dis else q[0];L[1+i]=' '.join(q)
open('recipes_v4.txt','w').write('\n'.join(L));o=[]
for l in open('multi_before_wait.txt').read().split('\n')[1:]:
    if l:
        q=l.split();i=int(q[6]);q[2]=str(R[i]['fr'])
        if i not in dis: o.append(' '.join(q))
open('multi.txt','w').write(f'{len(o)}\n'+'\n'.join(o)+'\n');json.dump(dict(dis=dis,ch=ch),open('waitfix.json','w'));print('changed',len(ch),ch[:10],'disabled',len(dis),'multi kept',len(o))
