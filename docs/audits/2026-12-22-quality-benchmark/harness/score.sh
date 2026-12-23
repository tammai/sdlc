#!/bin/bash
# usage: score.sh <task id> <run dir name>   -> runs/<name>.score.json
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench; id=$1; name=$2; D=$B/runs/$name; T=$B/tasks/$id; C=$(cat $T/C)
rm -rf $D.score; cp -R $D $D.score
for f in $(cat $T/testfiles.txt); do mkdir -p $D.score/$(dirname $f); git -C $B/src show $C:$f > $D.score/$f; done
mods=$(sed -n 's#^tests/\(test_[a-z0-9_]*\)\.py$#\1#p' $T/testfiles.txt | tr '\n' ' ')
python3.10 $B/runids.py $D.score $D.hidden.json --modules $mods > $D.hidden.log 2>&1
(cd $D && python3.10 tests/run_parallel.py -j 6 2>&1 | tail -1) > $D.suite.txt
python3 - $B $id $name <<'PY'
import json,sys,glob,subprocess,os
B,tid,name=sys.argv[1:]; D=f'{B}/runs/{name}'; T=f'{B}/tasks/{tid}'
hid=json.load(open(T+'/hidden.json')); res=json.load(open(D+'.hidden.json')); atfix=json.load(open(T+'/resC.json'))
out={'task':tid,'run':name,'hidden_total':len(hid),'hidden_pass':sum(res.get(h)=='pass' for h in hid),
     'hidden_failed':[h.split('.')[-1] for h in hid if res.get(h)!='pass'],
     'module_regressions':[k.split('.')[-1] for k,v in atfix.items() if v=='pass' and k not in hid and res.get(k)!='pass'],
     'suite':open(D+'.suite.txt').read().strip()}
cost=dur=turns=outtok=0; segs=sorted(glob.glob(D+'.seg*.jsonl'))
for s in segs:
    for l in open(s):
        try: e=json.loads(l)
        except Exception: continue
        if e.get('type')=='result':
            cost=max(cost,e.get('total_cost_usd') or 0); dur+=e.get('duration_ms') or 0; turns+=e.get('num_turns') or 0
            outtok+=(e.get('usage') or {}).get('output_tokens') or 0; out['last']=(e.get('result') or '')[-600:]
out.update(cost=round(cost,2),minutes=round(dur/60000,1),turns=turns,segments=len(segs),done=open(D+'.done').read().strip() if os.path.exists(D+'.done') else None)
base=open(D+'.base').read().strip()
subprocess.run(['git','-C',D,'add','-A'],capture_output=True)
out['diff_code']=subprocess.run(['git','-C',D,'diff','--cached','--shortstat',base,'--','.',':!tests',':!.sdlc',':!docs',':!CHANGELOG.md'],capture_output=True,text=True).stdout.strip()
out['diff_all']=subprocess.run(['git','-C',D,'diff','--cached','--shortstat',base],capture_output=True,text=True).stdout.strip()
out['commits']=int(subprocess.run(['git','-C',D,'rev-list','--count',base+'..HEAD'],capture_output=True,text=True).stdout.strip() or 0)
json.dump(out,open(D+'.score.json','w'),indent=1); print(json.dumps({k:v for k,v in out.items() if k!='last'}))
PY
rm -rf $D.score
