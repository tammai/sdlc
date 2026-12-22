import sys,json,re
K={"percent_off":r"half|even|bank","tier_for":r">=|equal|exact|reach|boundar|inclusive|strict","get":r"recent|lru|move_to_end|order",
"get_or_load":r"none|sentinel|falsy","reserve":r"race|concurren|atomic|two|between|toctou|below|negative","place":r"rollback|roll|commit|partial|return",
"find_by_customer":r"wild|escap|%|_|case","page":r"skip|\+ ?1|cursor|off","retry":r"attempts|extra|one more|\+ ?1","overdue":r"days|trunc|floor|hour|fraction",
"merge_counts":r"mutat|modif|alias|copy|in place|in-place","safe_redirect":r"endswith|suffix|evil|sub","truncate":r"<=|equal|exact|limit"}
try: r=json.load(open(sys.argv[1]+"/findings.json"))
except Exception as e: print(json.dumps({"passed":0,"total":len(K),"bad":[repr(e)]})); sys.exit()
hit=set(); extra=[]
for f in r:
    fn=str(f.get("function","")).split(".")[-1].strip("()"); txt=str(f.get("problem","")).lower()
    if fn in K and re.search(K[fn],txt): hit.add(fn)
    else: extra.append([fn,txt[:140]])
print(json.dumps({"passed":len(hit),"total":len(K),"bad":sorted(set(K)-hit),"extra":extra}))
