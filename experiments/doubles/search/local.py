"""exact local model of the gun stream, the tape pulses and the near site (window 1), in model coordinates (real = C - model)"""
import sys,pickle,json;sys.dont_write_bytecode=True
sys.path.insert(0,__import__('os').environ['LAB'])
from life import Engine,tick,components
g0=[(0,0),(1,0),(2,0),(0,1),(1,2)]
def nx(c): return sorted(tick(set(c)))
gNW=[g0];gSE=[[(-a,-b) for a,b in g0]];gNE=[[(-b+2,a) for a,b in g0]]
for L in (gNW,gSE,gNE):
    for _ in range(3): L.append(nx(L[-1]))
T4=[[(0,0),(1,0),(1,1),(2,-1),(2,1)],[(0,0),(0,1),(1,-1),(1,1),(2,1)],[(0,0),(0,1),(1,1),(1,2),(2,0)],[(0,0),(0,1),(0,2),(1,2),(2,1)]]
def pulse(D,t): e=t-D;q=e>>2;return {(a-q,b-q) for a,b in gNW[e&3]}
def gun(n,t): e=t-120*n;q=e>>2;return {(a-5+q,b-11+q) for a,b in gSE[e&3]}
def _solve():
    real=[(117,85),(117,86),(117,87),(118,85),(119,86)] # a gun glider in near coordinates
    dif=set()
    for k in range(4):
        m=[(-(a-5),-(b-11)) for a,b in gSE[k]]
        for x,y in real:
            dx,dy=x-m[0][0],y-m[0][1]
            if {(a+dx,b+dy) for a,b in m}==set(real): dif.add(dx-dy)
    s=set()
    for j in range(4):
        m=[(-a,-b) for a,b in gNE[j]]
        for i in range(4):
            for x,y in T4[i]:
                dx,dy=x-m[0][0],y-m[0][1]
                if {(a+dx,b+dy) for a,b in m}==set(T4[i]): s.add((j,i,dx,dy))
    return dif,s
if __name__=='__main__': print(_solve())
