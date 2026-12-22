import sys,json,random
from copy import deepcopy as dc
d,ref=sys.argv[1],sys.argv[2]
import importlib.util as iu
def load(p,n):
    s=iu.spec_from_file_location(n,p); m=iu.module_from_spec(s); s.loader.exec_module(m); return m.merge3
f=load(d+"/merge3.py","m"); g=load(ref+"/merge3.py","r")
E=lambda i,**k:{"id":i,**k}
C=[("one side",{"a":1},{"a":2},{"a":1}),("both same",{"a":1},{"a":2},{"a":2}),("conflict",{"a":1},{"a":2},{"a":3}),
("delete",{"a":1},{},{"a":1}),("both delete",{"a":1},{},{}),("delete/change",{"a":1},{},{"a":2}),("change/delete",{"a":1},{"a":2},{}),
("null not absent",{"a":None},{},{"a":None}),("null set",{"a":1},{"a":None},{"a":1}),("null vs absent base",{},{"a":None},{"a":1}),
("bool/int",{"a":1},{"a":True},{"a":1}),("bool deep",{"a":[1,[0]]},{"a":[1,[False]]},{"a":[1,[0]]}),("1 vs 1.0",{"a":1},{"a":1.0},{"a":2}),
("add/add objects",{},{"a":{"x":1}},{"a":{"y":2}}),("base scalar",{"a":5},{"a":{"x":1}},{"a":{"x":2,"y":2}}),("obj vs list",{"a":{}},{"a":[]},{"a":{"x":1}}),
("escape",{"a/b":{"c~d":1}},{"a/b":{"c~d":2}},{"a/b":{"c~d":3}}),("tilde1",{"~1":1},{"~1":2},{"~1":3}),("empty key",{"":1},{"":2},{"":3}),
("plain list",{"l":[1,2]},{"l":[1,2,3]},{"l":[0,1,2]}),("plain list one side",{"l":[1,2]},{"l":[1,2]},{"l":[2]}),
("keyed add both",{"l":[E("a")]},{"l":[E("a"),E("b")]},{"l":[E("a"),E("c")]}),("keyed insert first",{"l":[E("a")]},{"l":[E("a",v=1)]},{"l":[E("z"),E("a")]}),
("keyed chain",{"l":[E("a"),E("b")]},{"l":[E("b"),E("a",v=1)]},{"l":[E("a"),E("x"),E("y"),E("b")]}),("keyed anchor deleted",{"l":[E("a"),E("b")]},{"l":[E("a",v=2)]},{"l":[E("a"),E("b"),E("c")]}),
("keyed anchors gone",{"l":[E("a"),E("b")]},{"l":[E("n"),E("b",v=1)]},{"l":[E("a"),E("c"),E("b")]}),
("keyed delete/change",{"l":[E("a",v=1),E("b")]},{"l":[E("b")]},{"l":[E("a",v=2),E("b")]}),("keyed change/delete",{"l":[E("a",v=1),E("b")]},{"l":[E("a",v=2),E("b")]},{"l":[E("b")]}),
("keyed deep",{"l":[E("a",p={"q":1})]},{"l":[E("a",p={"q":2})]},{"l":[E("a",p={"q":3,"r":1})]}),("id escape",{"l":[E("a/~",v=1)]},{"l":[E("a/~",v=2)]},{"l":[E("a/~",v=3)]}),
("dup ids plain",{"l":[E("a"),E("a")]},{"l":[E("a")]},{"l":[E("a"),E("b")]}),("int id plain",{"l":[E(1)]},{"l":[E(1),E(2)]},{"l":[E(1),E(3)]}),("base dup",{"l":[E("a"),E("a")]},{"l":[E("a",v=1)]},{"l":[E("a",v=2)]}),
("empty keyed ours",{"l":[E("a")]},{"l":[]},{"l":[E("a"),E("b")]}),("empty base",{"l":[]},{"l":[E("a")]},{"l":[E("b")]}),("base absent keyed",{},{"l":[E("a",v=1)]},{"l":[E("a",v=1,w=2)]}),
("keyed vs plain",{"l":[]},{"l":[E("a")]},{"l":[1]}),("reorder both",{"l":[E("a"),E("b"),E("c")]},{"l":[E("c"),E("a"),E("b")]},{"l":[E("b"),E("a"),E("c"),E("d")]}),
("reorder theirs only",{"l":[E("a"),E("b")]},{"l":[E("a"),E("b")]},{"l":[E("b"),E("a")]}),("obj deleted, child changed",{"a":{"b":{"c":1,"d":2}}},{"a":{}},{"a":{"b":{"c":1,"d":3}}}),
("sort",{"b":1,"a/":1,"a":{"z":1}},{"b":2,"a/":2,"a":{"z":2}},{"b":3,"a/":3,"a":{"z":3}}),("1.0 nested",{"a":{"b":1}},{"a":{"b":1.0}},{}),("emptied object",{"a":{"b":1}},{"a":{}},{"a":{"b":1,"c":1}})]
def s(x): return json.dumps(x,sort_keys=True)
def n(x): # numbers by value, bools kept
    if isinstance(x,dict): return {k:n(v) for k,v in x.items()}
    if isinstance(x,list): return [n(v) for v in x]
    return float(x) if isinstance(x,(int,float)) and not isinstance(x,bool) else x
def ids(x,a):
    if isinstance(x,(dict,list)):
        a.append(id(x)); [ids(v,a) for v in (x.values() if isinstance(x,dict) else x)]
    return a
bad=[]
for name,b,o,t in C:
    B,O,T=dc(b),dc(o),dc(t)
    try: r=f(B,O,T); ok=s(n([r[0],list(r[1])]))==s(n(list(g(b,o,t))))
    except Exception as e: r=repr(e)[:80]; ok=False
    if not ok: bad.append([name,s(r)[:200] if not isinstance(r,str) else r])
B,O,T={"a":{"b":[1]},"k":{"z":[0]}},{"a":{"b":[2]},"k":{"z":[0]},"n":{"q":[1]}},{"a":{"b":[3]},"k":{"z":[0]},"n":{"q":[1]}}; k=[dc(x) for x in(B,O,T)]
try:
    m,c=f(B,O,T)
    if [B,O,T]!=k: bad.append(["mutated",""])
    a=ids(m,[])+[i for x in c for i in ids(x,[])]
    if len(a)!=len(set(a)) or set(a)&set(ids(B,[])+ids(O,[])+ids(T,[])): bad.append(["shared",""])
except Exception as e: bad+= [["mutated",repr(e)],["shared",repr(e)]]
print(json.dumps({"passed":len(C)+2-len(bad),"total":len(C)+2,"bad":bad}))
