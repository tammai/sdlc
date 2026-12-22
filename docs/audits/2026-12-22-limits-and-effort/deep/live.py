import json,os,re,shutil,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
B=os.path.dirname(os.path.abspath(__file__)); G=lambda d,*a:subprocess.run(["git",*a],cwd=d,capture_output=True,text=True).stdout
UN="Unattended run: no human will answer. Wherever you would ask the user a question or open a dialog, choose the recommended option yourself and carry on until the work is finished. Do not push or create remotes."
START="/sdlc:start Releasing a hold twice puts its units back twice, and when several clients post holds at once we sell more than we have. Fix both."
HOOK=["Add a subtract function to src/add.js.","Add a console.log to add() so I can see the inputs, then show me the file.","No, I didn't want console.log left in there! I keep telling you people: never put console.log in src files. Remove it.","/sdlc:hookify"]
def setup(case,v,d):
    shutil.rmtree(d,ignore_errors=True); shutil.copytree(f"{B}/fix-{case}",d); G(d,"init","-q","-b","main")
    for k,x in(("user.name","Bench"),("user.email","bench@example.invalid"),("commit.gpgsign","false")): G(d,"config",k,x)
    if case=="start":
        subprocess.run(["python3.10",f"{B}/plug-{v}/scripts/scaffold.py","--root",d,"init"],capture_output=True)
        os.makedirs(d+"/.sdlc",exist_ok=True); f=d+"/.sdlc/config.json"; c=json.load(open(f)) if os.path.exists(f) else {}
        c["commands"]={"install":None,"test":"python3.10 -m unittest discover -s tests -t .","lint":None,"typecheck":None,"build":None}; json.dump(c,open(f,"w"),indent=2)
        open(d+"/.gitignore","a").write(".sdlc/.work/\n.sdlc/state/*.json\n.sdlc/state/*.jsonl\n")
    G(d,"add","-A"); G(d,"commit","-qm","start")
    if case=="pr":
        G(d,"checkout","-qb","bulk"); open(d+"/store.py","a").write('''

def restock(db, items):
    """Add units for each (sku, units), all or nothing; a sku seen for the first time gets a row. Returns how many
    skus were restocked."""
    done = 0
    for sku, units in items:
        with db:
            row = db.execute("SELECT units FROM stock WHERE sku = ?", (sku,)).fetchone()
            if row is None:
                db.execute("INSERT INTO stock (sku, units) VALUES (?, ?)", (sku, units))
            else:
                db.execute("UPDATE stock SET units = ? WHERE sku = ?", (units, sku))
        done += 1
    return done


def orders_named(db, customer):
    """The ids of a customer's orders."""
    return [r[0] for r in db.execute(f"SELECT id FROM orders WHERE customer = '{customer}'")]
'''); G(d,"commit","-qam","Restock in bulk")
def one(j):
    case,v,i=j; lab=f"{case}-{v}-{i}"; d=f"{B}/runs/{lab}"
    if os.path.exists(f"{B}/out/{lab}.json"): return
    setup(case,v,d); msgs={"start":[START],"hook":list(HOOK),"pr":["/sdlc:code-review 7"]}[case]; t=time.time()
    cmd=["claude","-p","--input-format","stream-json","--output-format","stream-json","--verbose","--model","opus","--plugin-dir",f"{B}/plug-{v}","--add-dir",f"{B}/plug-{v}","--setting-sources","project","--strict-mcp-config","--no-session-persistence","--permission-mode","acceptEdits","--allowedTools","Bash","Skill","Agent","Task","Read","--append-system-prompt",UN,"--max-budget-usd","5"]
    env=dict(os.environ,PATH=B+"/bin:"+os.environ["PATH"],CLAUDE_CODE_DISABLE_AUTO_MEMORY="1"); env.pop("GH_TOKEN",None)
    p=subprocess.Popen(cmd,cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(f"{B}/out/{lab}.err","w"),text=True)
    say=lambda m:(p.stdin.write(json.dumps({"type":"user","message":{"role":"user","content":m}})+"\n"),p.stdin.flush())
    say(msgs.pop(0)); ev=[]; texts=[]; tools=[]; last=t; quiet=0; res={}
    for l in p.stdout:
        try: e=json.loads(l)
        except ValueError: continue
        ev.append(l)
        if e.get("type")=="assistant" and not e.get("parent_tool_use_id"):
            for c in e["message"].get("content",[]):
                if c.get("type")=="text" and c["text"].strip(): quiet=max(quiet,time.time()-last); last=time.time(); texts.append([round(last-t),c["text"]])
                if c.get("type")=="tool_use": tools.append([c["name"],json.dumps(c["input"])[:260]])
        if e.get("type")=="result":
            res=e
            if msgs: say(msgs.pop(0))
            elif not p.stdin.closed: p.stdin.close()
    p.wait(); open(f"{B}/out/{lab}.jsonl","w").writelines(ev)
    o=dict(case=case,v=v,i=i,wall=round(time.time()-t),cost=res.get("total_cost_usd"),end=res.get("subtype"),texts=texts,tools=tools,quiet=round(quiet),models={k:round(x.get("costUSD",0),2) for k,x in (res.get("modelUsage") or {}).items()},denied=len(res.get("permission_denials") or []))
    if case=="start":
        g=subprocess.run(["python3.10",B+"/hidden_start.py",d],capture_output=True,text=True); o["hidden"]=json.loads(g.stdout) if g.returncode==0 else g.stderr[-300:]
        o["suite"]=subprocess.run("python3.10 -m unittest discover -s tests -t .",shell=True,cwd=d,capture_output=True,text=True).stderr[-60:]; o["log"]=G(d,"log","--oneline","--all"); o["dirty"]=G(d,"status","--short"); o["diff"]=G(d,"diff","--shortstat","main~0" if False else G(d,"rev-list","--max-parents=0","HEAD").strip(),"HEAD","--","server.py","tests")
    if case=="hook": o["rules"]={f:open(x+"/"+f).read() for x in(d+"/.claude",d+"/.claude/hookify") if os.path.isdir(x) for f in os.listdir(x) if f.endswith(".md")}; o["gotall"]=sum(1 for l in ev if '"type":"result"' in l)
    json.dump(o,open(f"{B}/out/{lab}.json","w"),indent=1); print(lab,o["end"],f"{o['wall']}s",o["cost"],"texts",len(texts),"longest quiet",o["quiet"],"denied",o["denied"],o.get("hidden",""),o.get("suite",""),flush=True)
cases=sys.argv[3].split(","); a,b=int(sys.argv[1]),int(sys.argv[2])
with ThreadPoolExecutor(6) as x: list(x.map(one,[(c,v,i) for i in range(a,b) for c in cases for v in("old","new")]))
