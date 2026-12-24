"""Turn a checked search result into a route file for rebuild.py.
usage: export.py window0.pkl window1.pkl route.json"""
import json
import pickle
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, __import__('os').environ['LAB'])
from experiments.doubles.rebuild import HERE

base = json.loads((HERE / "route.json").read_text())["route"]  # opening, tail and closing stay as they are
library = json.load(open("reclist.json"))
windows, used = [], set()
for name in sys.argv[1:3]:
    steps = [[e[6], e[1], e[2], e[7], e[8]] for _, trail in pickle.load(open(name, "rb"))[3] for e in trail]
    used |= {s[0] for s in steps}
    windows.append(steps)
keys = "rel", "dt", "dpar", "cost", "phase", "gaps", "wait"
data = dict(name=None, route=dict(base, windows=windows),
            recipes={str(i): {k: library[i][k] for k in keys} for i in sorted(used)})
json.dump(data, open(sys.argv[3], "w"), separators=(",", ":"))
