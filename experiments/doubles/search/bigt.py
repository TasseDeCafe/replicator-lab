import json,subprocess,itertools
ac=lambda p,g:list(itertools.accumulate([p]+list(g)))
def big(L,th=9,tail=1000):
    o=[]
    for l in subprocess.run(['./big',str(th),str(tail)],input='\n'.join(' '.join(map(str,x)) for x in L)+'\n',capture_output=True,text=True,check=True).stdout.splitlines():
        a,b,c=l.split(' ; ');o.append((tuple(map(int,a.split()[1:])),tuple(tuple(map(int,x.split(','))) for x in b.split()[1:]),int(c.split()[1])))
    return o
