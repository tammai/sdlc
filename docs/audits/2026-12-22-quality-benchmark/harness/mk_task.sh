#!/bin/bash
# usage: mk_task.sh <id> <commit>   -> tasks/<id>/{hidden.json,testfiles.txt,P,C}
set -e
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench; id=$1; C=$2; T=$B/tasks/$id; mkdir -p $T
cd $B/src; P=$(git rev-parse $C^); C=$(git rev-parse $C); echo $P > $T/P; echo $C > $T/C
git diff --name-only $P $C -- tests/ > $T/testfiles.txt
mods=$(sed -n 's#^tests/\(test_[a-z0-9_]*\)\.py$#\1#p' $T/testfiles.txt | tr '\n' ' ')
rm -rf $T/wp $T/wc; git worktree prune
git worktree add -q --detach $T/wp $P; git worktree add -q --detach $T/wc $C
(cd $T/wp && git checkout -q $C -- $(cat $T/testfiles.txt))
python3.10 $B/runids.py $T/wp $T/resP.json --modules $mods > $T/p.log 2>&1 || true
python3.10 $B/runids.py $T/wc $T/resC.json --modules $mods > $T/c.log 2>&1 || true
python3 - $T <<'PY'
import json,sys
T=sys.argv[1]; p=json.load(open(T+'/resP.json')); c=json.load(open(T+'/resC.json'))
hidden=sorted(k for k,v in c.items() if v=='pass' and p.get(k)!='pass')
json.dump(hidden,open(T+'/hidden.json','w'),indent=0)
bad=[k for k,v in c.items() if v not in('pass','skip')]
print(T.split('/')[-1], 'tests at fix:',len(c),'hidden:',len(hidden),'not passing at fix:',len(bad))
for h in hidden: print('   ',h)
PY
git -C $B/src worktree remove --force $T/wp; 
