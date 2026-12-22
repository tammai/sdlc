import io,json,os,random,shutil,subprocess,sys,tokenize,ast
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__)); S=B+"/plug-old"; random.seed(56)
F={"hooks/review_rounds.py":"test_review_rounds","hooks/verify_freshness.py":"test_verify_freshness","hooks/prove_budget.py":"test_prove_budget","scripts/diff_stats.py":"test_diff_stats","hooks/role_guard.py":"test_role_guard","hooks/plan_approval.py":"test_plan_approval","scripts/backlog.py":"test_backlog"}
SW={"<":"<=","<=":"<",">":">=",">=":">","and":"or","or":"and","any":"all","all":"any","min":"max","max":"min","startswith":"endswith","continue":"break"}
def cands(f):
    src=open(f"{S}/{f}",encoding="utf-8").read(); tree=ast.parse(src); fn=[(n.lineno,n.end_lineno,n.name) for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,))]
    T=list(tokenize.generate_tokens(io.StringIO(src).readline)); out=[]
    for i,t in enumerate(T):
        new=SW.get(t.string) if t.type in(tokenize.NAME,tokenize.OP) else None
        if t.type==tokenize.NUMBER and t.string=="0" and T[i-1].string=="[" and T[i+1].string=="]": new="-1"
        if t.type==tokenize.NUMBER and t.string=="1" and T[i-1].string in "+-" and T[i-2].type in(tokenize.NAME,tokenize.OP) and T[i-2].string not in "[(,:=": new="2"
        own=[x for x in fn if x[0]<=t.start[0]<=x[1]]
        if new and own: out.append((f,t.start[0],t.start[1],t.string,new,max(own)[2]))
    return out
def test(m):
    f,l,c,a,b,n=m; d=f"{B}/mut/{os.path.basename(f)}-{l}-{c}"; shutil.rmtree(d,ignore_errors=True); shutil.copytree(S,d)
    L=open(f"{d}/{f}",encoding="utf-8").read().split("\n"); L[l-1]=L[l-1][:c]+b+L[l-1][c+len(a):]; open(f"{d}/{f}","w",encoding="utf-8").write("\n".join(L))
    try: r=subprocess.run(["python3.10","tests/run_parallel.py","-j","2",F[f]],cwd=d,capture_output=True,text=True,timeout=100); k=r.returncode!=0; why=(r.stdout+r.stderr)[-150:]
    except subprocess.TimeoutExpired: k=True; why="timeout"
    shutil.rmtree(d); return m,k,why
P=[]
for f in F:
    seen=set(); x=cands(f); random.shuffle(x); n=0; print(f,len(x),"places")
    for m in x:
        if m[5] in seen or m[5]=="main": continue
        seen.add(m[5]); P.append(m); n+=1
        if n==(7 if "role" in f or "fresh" in f or "stats" in f else 5): break
with ThreadPoolExecutor(5) as x: R=list(x.map(test,P))
json.dump([list(m) for m,k,_ in R if k],open(B+"/killed.json","w"))
for m,k,w in R: print("KILLED" if k else "lives ",*m[:2],m[5],m[3],"->",m[4], "" if k else "")
