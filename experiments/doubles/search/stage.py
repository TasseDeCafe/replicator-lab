"""Common helpers: replay a mover/beam trail in simulation."""
import sys;sys.dont_write_bytecode=True
import json,pickle
from msim import *
import drive,opt
def replay(x,trail,R,verbose=True):
    """trail entries [op,l1,p1,two,l2,p2,rec,ready,start,...]; returns final cells or (index,None)"""
    for i,e in enumerate(trail):
        r=R[e[6]];y=one(x,[e[1]]+([e[4]] if e[3] else []),[e[2]]+([e[2]-r['dt'][1]] if e[3] else []),1300)
        if y is None:
            if verbose: print('replay fails at',i,e)
            return None
        x=y
    return x
