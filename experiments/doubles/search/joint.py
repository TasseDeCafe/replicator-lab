"""window 1 replayed with gun stream, pulses and near site together. joint.py s1.pkl ... : first recipe after which the near site deviates"""
from local import *
from pairs import events
N=(35,-2);K=-151141
O=pickle.load(open('n1m_states.pkl','rb'))[0]
def world(ev,m,par=0,e=None,extra=1200):
    """run the first m events; returns (cells near the site in near coordinates, leftover elsewhere)"""
    P=[x+K for q in ev[:m] for x in q[1]];last=P[-1] if P else 0
    t0=-1200+par;cost=ev[m-1][2]+(ev[m-1][3]['cost'] if ev[m-1][3] else 0)
    c={(N[0]-x,N[1]-y) for x,y in O[0]}
    for d in P: c|=pulse(d,t0)
    T=last+extra;ng=(T+400)//120+2
    for n in range(0,ng): c|=gun(n,t0)
    run=T-t0;run+=run%2
    a=e.run(c,run);t=t0+run
    for n in range(cost-3,ng):
        z=gun(n,t)
        if z<=a: a=a-z
    gl=[c for c in components(a) if len(c)==5]
    near={(N[0]-x,N[1]-y) for x,y in a};return {p for p in near if -260<=p[0]<=330 and -330<=p[1]<=330 and p[0]-p[1]<60},t
if __name__=='__main__':
    e=Engine()
    for f in sys.argv[1:]:
        ev=events(f)
        for par in (0,1):
            a,t=world(ev,len(ev),par,e);w=set(O[-1]);print(f,'parity',par,'near cells',len(a),'expected',len(w),'missing',len(w-a),'extra',len(a-w),flush=True)
