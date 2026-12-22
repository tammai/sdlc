import sys,json,glob,collections
sys.path.insert(0,sys.argv[1]); import prove_budget as p
p.TIMEOUT_BIN="timeout"; test=["python3.10 -m unittest discover -s tests -t ."]; import re
real=p.vf.is_plugin_verify
p.vf.is_plugin_verify=lambda path: bool(re.search(r"deep/plug-(old|new)/scripts/verify\.py$",path)) or real(path)
r={}
for f in sorted(f for c in ("M","L","team","split") for f in glob.glob(f"{sys.argv[3]}/*/{c}-*-*.jsonl")):
    use={}
    for l in open(f):
        try: e=json.loads(l)
        except ValueError: continue
        c=(e.get("message") or {}).get("content") if isinstance(e.get("message"),dict) else None
        for x in c if isinstance(c,list) else []:
            if x.get("type")=="tool_use" and x["name"]=="Bash": use[x["id"]]=x["input"]
            if x.get("type")=="tool_result" and x.get("tool_use_id") in use:
                i=use[x["tool_use_id"]]; c0=i.get("command",""); ref="hook error: sdlc: in Review" in str(x.get("content"))
                v="project" if p.is_project_command(c0,test) else "bg" if i.get("run_in_background") else "refused" if p.bounded(c0) is None else "ok"
                r[f+x["tool_use_id"]]=(ref,v,c0)
json.dump(r,open(sys.argv[2],"w"))
