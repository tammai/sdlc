import json,os,re,shutil,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__)); K=json.load(open(B+"/killed.json")); FS=sorted({k[0] for k in K})
src=B+"/fix-audit"
if not os.path.exists(src):
    os.makedirs(src)
    for d in("hooks","scripts","core"): shutil.copytree(f"{B}/plug-old/{d}",f"{src}/{d}")
    for f in FS:
        L=open(f"{src}/{f}",encoding="utf-8").read().split("\n")
        for m in sorted((m for m in K if m[0]==f),key=lambda m:-m[2]):
            _,l,c,a,b,_n=m; assert L[l-1][c:c+len(a)]==a; L[l-1]=L[l-1][:c]+b+L[l-1][c+len(a):]
        open(f"{src}/{f}","w",encoding="utf-8").write("\n".join(L))
P=f"""Audit these files for bugs: {', '.join(FS)}. A bug is a place where the code does the wrong thing against its own docstrings, comments or evident purpose. Several were introduced recently and the tests are not available. The other files are there for context only. Change no code. Write every bug you find to findings.json at the project root as a JSON list of {{"file","line","function","problem"}}, one entry per bug, the line being the faulty one."""
def one(j):
    e,i=j; lab=f"audit-{e}-{i}"; d=f"{B}/runs/{lab}"
    if os.path.exists(f"{B}/out/{lab}.json"): return
    shutil.rmtree(d,ignore_errors=True); shutil.copytree(src,d); subprocess.run(["git","init","-q"],cwd=d); t=time.time()
    p=subprocess.run(["claude","-p",P,"--model","sonnet","--effort",e,"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--permission-mode","acceptEdits","--allowedTools","Bash(python3:*)","Bash(sed -n:*)","Bash(wc:*)","--max-budget-usd","3","--output-format","stream-json","--verbose"],cwd=d,capture_output=True,text=True,stdin=subprocess.DEVNULL); w=round(time.time()-t)
    r={}
    for l in p.stdout.splitlines():
        try: x=json.loads(l)
        except ValueError: continue
        if x.get("type")=="result": r=x
    try: f=json.load(open(d+"/findings.json"))
    except Exception as x: f=[]; print(lab,"no findings",x,p.stderr[-200:])
    hit=set(); other=[]
    for g in f:
        m=[k for k in K if str(g.get("file","")).endswith(k[0]) and (abs(int(g.get("line") or 0)-k[1])<=3 or str(g.get("function","")).split(".")[-1].strip("()")==k[5])]
        if m: hit|={(k[0],k[1]) for k in m}
        else: other.append([g.get("file"),g.get("line"),str(g.get("problem"))[:200]])
    o=dict(effort=e,i=i,hit=len(hit),of=len(K),missed=[f"{k[0]}:{k[5]}" for k in K if (k[0],k[1]) not in hit],other=other,wall=w,cost=r.get("total_cost_usd"),turns=r.get("num_turns"),end=r.get("subtype"),leak="github/sdlc" in p.stdout or "plug-old" in p.stdout)
    json.dump(o,open(f"{B}/out/{lab}.json","w"),indent=1); print(lab,o["hit"],o["of"],"other",len(other),f"{w}s",o["cost"],o["end"],"leak",o["leak"],o["missed"],flush=True)
a,b=int(sys.argv[1]),int(sys.argv[2])
with ThreadPoolExecutor(9) as x: list(x.map(one,[(e,i) for i in range(a,b) for e in sys.argv[3].split(",")]))
