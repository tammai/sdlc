import json,subprocess,shutil,time,os,sys
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__))
def one(i):
    d=f"{B}/runs/qa-{i}"; shutil.rmtree(d,ignore_errors=True); shutil.copytree(f"{B}/fix/qa",d); os.makedirs(d+"/work"); os.makedirs(f"{B}/out",exist_ok=True)
    for a in (["init","-q"],["add","-A"],["-c","user.name=b","-c","user.email=b@example.invalid","commit","-qm","x"]): subprocess.run(["git",*a],cwd=d)
    p=subprocess.Popen(["claude","-p",f"QA round 1. <change> is change.md, <work> is work/. Commands: none beyond README.md. No browser tool. Use port {8110+i}.","--agent","sdlc:qa-tester","--model","opus","--plugin-dir",os.path.abspath(f"{B}/../../.."),"--setting-sources","project","--strict-mcp-config","--no-session-persistence","--permission-mode","acceptEdits","--allowedTools","Bash","--max-budget-usd","4","--output-format","stream-json","--verbose"],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,text=True)
    t0=time.time(); op={}; cmds=[]; res={}
    for l in p.stdout:
        try: e=json.loads(l)
        except ValueError: continue
        if e.get("type")=="result": res=e
        c=(e.get("message") or {}).get("content")
        for x in c if isinstance(c,list) else []:
            if x.get("type")=="tool_use" and x["name"]=="Bash": op[x["id"]]=(time.time(),x["input"].get("command","")[:100])
            if x.get("type")=="tool_result" and x.get("tool_use_id") in op: s,k=op.pop(x["tool_use_id"]); cmds.append((round(time.time()-s,1),k,str(x.get("content"))[:60] if x.get("is_error") else ""))
    json.dump(dict(wall=round(time.time()-t0),cost=res.get("total_cost_usd"),n=len(cmds),total=round(sum(c[0] for c in cmds)),longest=sorted(cmds)[-4:],errors=[c for c in cmds if c[2]],result=res.get("result")),open(f"{B}/out/qa{i}.txt","w"),indent=1)
with ThreadPoolExecutor(2) as x: list(x.map(one,range(2)))
