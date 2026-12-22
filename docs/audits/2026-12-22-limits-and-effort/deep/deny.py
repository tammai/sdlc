import json,sys,glob,os,collections,re
tot=collections.Counter()
for f in sorted(glob.glob("out/[MLt]*-*-*.jsonl")):
    use={}; den=[]; n=0; order=[]
    for l in open(f):
        try: e=json.loads(l)
        except ValueError: continue
        c=(e.get("message") or {}).get("content") if isinstance(e.get("message"),dict) else None
        for x in c if isinstance(c,list) else []:
            if x.get("type")=="tool_use" and x["name"]=="Bash": use[x["id"]]=(x["input"].get("command",""),"agent" if e.get("parent_tool_use_id") else "main",x["input"].get("run_in_background")); n+=1
            if x.get("type")=="tool_result" and "hook error" in str(x.get("content")): den.append((use.get(x.get("tool_use_id"),("?","?",0)),str(x["content"])))
    print("\n==",os.path.basename(f),"bash",n,"denied",len(den))
    for (c,w,b),r in den:
        why=re.sub(r"\s+"," ",r)[:40]; k=("loop" if re.search(r"\b(for|while|until)\b",c) else "subst" if "$(" in c or "`" in c else "bg" if b or re.search(r"(?<![&>\d])&(?![&>\d])",c) else "heredoc" if "<<" in c else "chain"); tot[(w,k)]+=1
        print("  ",w,k,repr(c[:210]))
print(tot)
