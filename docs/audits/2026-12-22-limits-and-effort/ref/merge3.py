from copy import deepcopy as dc
A=object()
def eq(a,b):
    if a is A or b is A: return a is b
    if isinstance(a,bool) or isinstance(b,bool): return a is b
    if isinstance(a,dict) and isinstance(b,dict): return a.keys()==b.keys() and all(eq(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list): return len(a)==len(b) and all(map(eq,a,b))
    return type(a)==type(b) and a==b or isinstance(a,(int,float)) and isinstance(b,(int,float)) and a==b
def keyed(l): return isinstance(l,list) and all(isinstance(e,dict) and isinstance(e.get("id"),str) for e in l) and len({e["id"] for e in l})==len(l)
def merge3(base,ours,theirs):
    C=[]
    def go(b,o,t,p):
        if eq(o,t): return o
        if isinstance(o,dict) and isinstance(t,dict):
            if eq(b,o): return t
            if eq(b,t): return o
            b=b if isinstance(b,dict) else {}; r={}
            for k in list(o)+[k for k in t if k not in o]:
                v=go(b.get(k,A),o.get(k,A),t.get(k,A),p+"/"+k.replace("~","~0").replace("/","~1"))
                if v is not A: r[k]=v
            return r
        if keyed(o) and keyed(t):
            if eq(b,o): return t
            if eq(b,t): return o
            B={e["id"]:e for e in b} if keyed(b) else {}; O={e["id"]:e for e in o}; T={e["id"]:e for e in t}
            v={k:go(B.get(k,A),O.get(k,A),T.get(k,A),p+"/"+k.replace("~","~0").replace("/","~1")) for k in list(O)+[k for k in T if k not in O]}
            r=[k for k in O if v[k] is not A]; tl=list(T)
            for i,k in enumerate(tl):
                if k in O or v[k] is A: continue
                for q in reversed(tl[:i]):
                    if q in r: r.insert(r.index(q)+1,k); break
                else: r.insert(0,k)
            return [v[k] for k in r]
        if eq(b,o): return t
        if eq(b,t): return o
        C.append({"path":p,**{n:x for n,x in (("base",b),("ours",o),("theirs",t)) if x is not A}})
        return t if o is A else o
    m=go(base,ours,theirs,"")
    return dc(m),[dc(c) for c in sorted(C,key=lambda c:c["path"])]
