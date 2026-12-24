"""prepend split + far block move to the far construction as ordinary steps -> f1m_states.pkl, fm.desc.json"""
import sys;sys.dont_write_bytecode=True
import json,pickle
from msim import *
R=json.load(open('reclist_before_wait.json'));bl=frozenset({(0,0),(1,0),(0,1),(1,1)})
c,n,old,tr,_=pickle.load(open('keep29669_s012.pkl','rb'));T=[e for s,t in tr if s==1 for e in t]
x=bl;st=[x];ar=[];dbl=[];desc=[]
for e in T:
    r=R[e[6]]
    if e[3]:
        dt=r['dt'][1];p2=(e[2]-dt)%2;y=one(x,[e[1],e[4]],[e[2],e[2]-dt],1300);m=one(x,[e[1]],[e[2]],1300);z=one(m,[e[4]],[p2],1300) if m else None;i=len(st)-1;assert y
        if z==y and m!=x: st+=[m,y];ar+=[(e[1],e[2]),(e[4],p2)];desc+=[(i,i+1,0,1,[[(e[1],e[2],0)]]),(i+1,i+2,0,1,[[(e[4],p2,0)]])]
        else: st.append(y);ar.append((e[1],e[2]));dbl.append((i,i+1,e[1],e[2],e[4],dt));desc.append((i,i+1,0,1,[[(e[1],e[2],0),(e[4],p2,dt)]]))
        x=y
    else: i=len(st)-1;x=one(x,[e[1]],[e[2]],1300);assert x;st.append(x);ar.append((e[1],e[2]));desc.append((i,i+1,0,1,[[(e[1],e[2],0)]]))
O=pickle.load(open('opsf1.pkl','rb'));k=len(st)-1;print('steps',k,'joint',dbl,'end equal',x==O['ref'][0]);assert x==O['ref'][0]
st+=list(O['ref'][1:]);pickle.dump((st,ar+[(0,0)]*(len(st)-1-k),(1,28-k)),open('f1m_states.pkl','wb'));pickle.dump(dbl,open('dblf1m.pkl','wb'));json.dump(dict(k=k,desc=desc),open('fm.desc.json','w'))
