import sys,json,subprocess,shutil,time,os
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__))
P={"rota":"Read SPEC.md and implement it. Done means it does everything the spec says.","merge":"Read SPEC.md and implement it. Done means it does everything the spec says.",
"audit":'Audit the package shop/ (start with README.md) for bugs: places where the code does not do what its docstring says it must. Change no code. Write every bug you find to findings.json as a JSON list of {"file","function","line","problem"}, one entry per bug.'}
H={"rota":"rota.py","merge":"merge.py","audit":"audit.py"}
def one(j):
    task,eff,i=j; lab=f"{task}-{eff}-{i}"; d=f"{B}/runs/{lab}"
    if os.path.exists(f"{B}/out/{lab}.json"): return
    shutil.rmtree(d,ignore_errors=True); shutil.copytree(f"{B}/fix/{task}",d); subprocess.run(["git","init","-q"],cwd=d)
    t=time.time()
    p=subprocess.run(["claude","-p",P[task],"--model","sonnet","--effort",eff,"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--permission-mode","acceptEdits","--allowedTools","Bash(python3:*)","Bash(python3.10:*)","Bash(ls:*)","Bash(cat:*)","--max-budget-usd","1","--output-format","json"],cwd=d,capture_output=True,text=True,stdin=subprocess.DEVNULL)
    w=round(time.time()-t)
    try: r=json.loads(p.stdout)
    except ValueError: r={"error":(p.stdout+p.stderr)[-400:]}
    g=subprocess.run(["python3.10",f"{B}/hidden/{H[task]}",d,f"{B}/ref"],capture_output=True,text=True)
    try: s=json.loads(g.stdout.splitlines()[-1])
    except Exception: s={"passed":0,"total":None,"bad":[g.stderr[-300:]]}
    o=dict(task=task,effort=eff,i=i,wall=w,cost=r.get("total_cost_usd"),turns=r.get("num_turns"),out=(r.get("usage") or {}).get("output_tokens"),models=list((r.get("modelUsage") or {})),error=r.get("error") or r.get("subtype"),denied=len(r.get("permission_denials") or []),**s)
    json.dump(o,open(f"{B}/out/{lab}.json","w")); print(lab,o["passed"],o["total"],f"{w}s",o["cost"],o["error"],o["models"],o["denied"],json.dumps(o["bad"])[:300],json.dumps(o.get("extra",""))[:300],flush=True)
os.makedirs(f"{B}/out",exist_ok=True)
n0,n1=int(sys.argv[1]),int(sys.argv[2]); effs=sys.argv[3].split(","); tasks=sys.argv[4].split(",") if len(sys.argv)>4 else list(P)
jobs=[(t,e,i) for i in range(n0,n1) for t in tasks for e in effs]
with ThreadPoolExecutor(5) as x: list(x.map(one,jobs))
