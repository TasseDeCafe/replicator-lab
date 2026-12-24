import ctypes,numpy as np,os
_L=ctypes.CDLL(os.path.dirname(os.path.abspath(__file__))+'/multi.so')
I=ctypes.POINTER(ctypes.c_int);_L.hash_cells.restype=ctypes.c_uint64
def arr(s): return (ctypes.c_int*(2*len(s)))(*(v for p in sorted(s) for v in p))
def hcells(s): return _L.hash_cells(arr(s),len(s))
_out=(ctypes.c_int*20000)()
def one(s,lanes,ahead,ticks=1200):
    n=_L.one(arr(s),len(s),(ctypes.c_int*4)(*lanes),(ctypes.c_int*4)(*ahead),len(lanes),ticks,_out,10000)
    return frozenset(zip(_out[:2*n:2],_out[1:2*n:2])) if n>0 else None
def batch(states,jobs,k,ticks=1200,threads=6):
    off=np.zeros(len(states)+1,np.int64)
    c=[]
    for i,s in enumerate(states):
        c.append(np.array(sorted(s),np.int32).reshape(-1,2));off[i+1]=off[i]+len(s)
    c=np.concatenate(c).astype(np.int32);jobs=np.ascontiguousarray(np.array(jobs,np.int32));out=np.zeros(len(jobs),np.uint64)
    P=lambda a:a.ctypes.data_as(ctypes.c_void_p)
    _L.batch(P(c),P(off),P(jobs),ctypes.c_int64(len(jobs)),k,ticks,threads,P(out));return out

_o2=(ctypes.c_int*200000)()
def region(s,lanes,ahead,X,ticks=1200):
    n=_L.region(arr(s),len(s),(ctypes.c_int*4)(*lanes),(ctypes.c_int*4)(*ahead),len(lanes),ticks,X,_o2,100000)
    assert n>0,n
    return frozenset(zip(_o2[:2*n:2],_o2[1:2*n:2]))
