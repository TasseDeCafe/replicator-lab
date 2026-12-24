"""split a combined far+near route (sam) into the two window routes. sam2pkl.py sam.json out0.pkl out1.pkl [nearfront]"""
import sys,json,pickle
sys.dont_write_bytecode=True
import drive;from build2 import pulses
from opt import PERIOD,WINDOWS,BOOK,decode
f,o0,o1=sys.argv[1:4];nf=sys.argv[4] if len(sys.argv)>4 else 'fritAn1.txt';R=json.load(open('reclist.json'));j=json.load(open(f))[0];t=j['trail'][::-1];SH=126000
rd=lambda fn:[tuple(map(int,l.split())) for l in open(fn).read().split('\n')[1:] if l.strip()]
k=[i for i,e in enumerate(t) if e[0]==-9][0];pre,post,ni=t[:k],t[k+1:],t[k][1]
old=[sum(r.consumed for _,r in decode(drive.times,BOOK,b,e)) for b,e in WINDOWS]
# window 0: hand-block move, then split, far block move and the first part of the far end as one sequence
a0=json.load(open('mv4/o12.json'))[j['root']]
bk=lambda e:e[:7]+[e[7]-SH,e[8]-SH]+e[9:10]
tr0=[(0,a0['trail'][::-1]),('f1',[bk(e) for e in pre])];P,c0=pulses(tr0,R);pickle.dump((c0,len(P),old[0],tr0,R),open(o0,'wb'))
nr=rd(nf)[ni]
if nf=='fritAn1.txt':
    m=[a for a in json.load(open('m2.json')) if a['ready']==nr[0] and a['spent']==nr[1]];m=min(m,key=lambda a:a['size']);mv=[(2,m['trail'][::-1])]
else: mv=[]
tr1=mv+[('mix',[e[:10] for e in post])];P1,c1=pulses(tr1,R);pickle.dump((c1,len(P1),old[1],tr1,R),open(o1,'wb'))
r0,s0=tr0[-1][1][-1][6],tr0[-1][1][-1][8];end0=s0-R[r0]['st']+R[r0]['fr']
print('window 0',c0,'ready',end0,'window 1',c1,'total',c0+c1,'expected',j['spent'],'pulses',len(P)+len(P1),'min gaps',min(b-a for a,b in zip(P,P[1:])),min(b-a for a,b in zip(P1,P1[1:])))
