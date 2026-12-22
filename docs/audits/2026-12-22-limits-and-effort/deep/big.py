import json,os,re,sys,time,glob,queue,threading,subprocess
from concurrent.futures import ThreadPoolExecutor
_a=sys.argv; sys.argv=["live.py","0","0","start"]; import live; sys.argv=_a
import req
B=live.B; G=live.G
UN="You run in a headless session: question dialogs aren't available. When a step needs the user's answer, ask in plain text and stop; the user will reply. Do not push or create remotes."
def states(d): return [open(f,encoding="utf-8").read() for f in glob.glob(d+"/.sdlc/*/state.md")]
def one(j):
    case,v,i=j; lab=f"{case}-{v}-{i}"; d=f"{B}/runs/{lab}"
    if os.path.exists(f"{B}/out/{lab}.json"): return
    base={"M":"start","team":"start","L":"start","split":"start","fallback":"pr","hooksave":"hook"}[case]; live.setup(base,v,d); flow=base=="start"
    if case=="team":
        f=d+"/.sdlc/config.json"; c=json.load(open(f)); c["team"]=True; json.dump(c,open(f,"w"),indent=2); G(d,"commit","-qam","team mode")
    msgs={"M":[req.M],"team":[req.M],"L":[req.L],"split":[req.L.replace("Track L.","Track L, split into a backlog of parts, each built and committed on its own.")],"fallback":["/sdlc:code-review 7"],"hooksave":list(live.HOOK)+["Now add console.log(a) to add() in src/add.js, using the Edit tool, so we can see whether the rule works."]}[case]
    cmd=["claude","-p","--input-format","stream-json","--output-format","stream-json","--verbose","--model","opus","--plugin-dir",f"{B}/plug-{v}","--add-dir",f"{B}/plug-{v}","--setting-sources","project","--strict-mcp-config","--no-session-persistence","--append-system-prompt",UN if flow else live.UN,"--max-budget-usd","12"]
    cmd+=["--permission-mode","bypassPermissions"] if case=="hooksave" else ["--permission-mode","acceptEdits","--allowedTools","Bash","Skill","Agent","Task","Read","Edit","Write"]
    if case=="fallback": cmd+=["--disallowedTools","Skill"]
    env=dict(os.environ,PATH=B+"/bin:"+os.environ["PATH"],CLAUDE_CODE_DISABLE_AUTO_MEMORY="1"); t=time.time()
    p=subprocess.Popen(cmd,cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(f"{B}/out/{lab}.err","w"),text=True)
    Q=queue.Queue(); threading.Thread(target=lambda:([Q.put(l) for l in p.stdout],Q.put(None)),daemon=True).start()
    say=lambda m:(p.stdin.write(json.dumps({"type":"user","message":{"role":"user","content":m}})+"\n"),p.stdin.flush())
    say(msgs.pop(0)); log=open(f"{B}/out/{lab}.jsonl","w"); opn=set(); idle=False; res={}; texts=[]; ag=[]; replies=[]; deny=[]; stop=""
    while True:
        try: l=Q.get(timeout=(900 if opn else 20) if idle else 1500)
        except queue.Empty:
            if not idle: stop="silent 25 min"; break
            S=states(d)
            if msgs: say(msgs.pop(0)); idle=False; continue
            if not flow or (S and not any(re.search(r"^Status:\s*active",s,re.M) for s in S)): break
            if texts and "hit your" in texts[-1][1] and "limit" in texts[-1][1]: stop="usage limit"; break
            if len(replies)>=(12 if case=="split" else 6): stop="6 replies"; break
            replies.append([round(time.time()-t),texts[-1][1][-700:] if texts else ""]); say("Approve. Take the option you recommend and carry on until it is shipped."); idle=False; continue
        if l is None: break
        log.write(l)
        try: e=json.loads(l)
        except ValueError: continue
        k=e.get("subtype")
        if k=="task_started": opn.add(e.get("task_id"))
        if k=="task_notification": opn.discard(e.get("task_id"))
        if e.get("type")=="result": res=e; idle=True; continue
        if e.get("type") in("assistant","user") and not e.get("parent_tool_use_id"): idle=False
        c=(e.get("message") or {}).get("content") if isinstance(e.get("message"),dict) else None
        for x in c if isinstance(c,list) else []:
            if x.get("type")=="text" and e["type"]=="assistant" and not e.get("parent_tool_use_id") and x["text"].strip(): texts.append([round(time.time()-t),x["text"]])
            if x.get("type")=="tool_use" and x["name"] in("Agent","Task","Skill"): ag.append([round(time.time()-t),x["name"],x["input"].get("subagent_type") or x["input"].get("skill"),x["input"].get("model"),x["input"].get("effort"),x["input"].get("description") or x["input"].get("args")])
            if x.get("type")=="tool_result" and "hook error" in str(x.get("content")): deny.append(str(x["content"])[:260])
    try: p.stdin.close()
    except OSError: pass
    try: p.wait(60)
    except subprocess.TimeoutExpired: p.kill()
    log.close(); o=dict(case=case,v=v,i=i,wall=round(time.time()-t),cost=res.get("total_cost_usd"),end=res.get("subtype"),stop=stop,models={k:round(x.get("costUSD",0),2) for k,x in (res.get("modelUsage") or {}).items()},replies=replies,agents=ag,texts=texts,hookdeny=deny,denied=len(res.get("permission_denials") or []))
    if flow:
        g=subprocess.run(["python3.10",B+"/hidden_big.py",d,"L" if case in("L","split") else "M"],capture_output=True,text=True,timeout=200)
        try: o["hidden"]=json.loads(g.stdout)
        except ValueError: o["hidden"]={"err":g.stderr[-300:]}
        o["suite"]=subprocess.run("python3.10 -m unittest discover -s tests -t . 2>&1 | tail -3",shell=True,cwd=d,capture_output=True,text=True).stdout; S=states(d); o["status"]=[(re.search(r"^Status:.*",s,re.M) or [""])[0] for s in S]; o["tracks"]=[(re.search(r"^Track:.*",s,re.M) or [""])[0] for s in S]
        o["reviews"]={os.path.relpath(f,d+"/.sdlc/.work/findings"):(re.findall(r"^VERDICT:.*",open(f,encoding="utf-8").read(),re.M) or ["?"])[-1] for f in sorted(glob.glob(d+"/.sdlc/.work/findings/*/*.md"))}; o["backlog"]={os.path.relpath(f,d):open(f,encoding="utf-8").read() for f in glob.glob(d+"/.sdlc/*/backlog.md")}; o["commits"]=G(d,"log","--oneline","--all"); o["diff"]=G(d,"diff","--shortstat",G(d,"rev-list","--max-parents=0","HEAD").strip(),"HEAD","--","*.py")
    if case=="hooksave": o["rules"]={f:open(f).read() for f in glob.glob(d+"/.claude/**/*.md",recursive=True)}; o["src"]=open(d+"/src/add.js").read()
    json.dump(o,open(f"{B}/out/{lab}.json","w"),indent=1); print(lab,o["end"],stop,f"{o['wall']}s",o["cost"],o["models"],"replies",len(replies),"agents",len(ag),o.get("hidden",""),o.get("reviews",""),o.get("status",""),flush=True)
if __name__=="__main__":
    J=[(c,v,i) for x in sys.argv[1:] for c,vs,a,b in [x.split(":")] for i in range(int(a),int(b)) for v in vs.split(",")]
    with ThreadPoolExecutor(9) as x: list(x.map(one,J))
