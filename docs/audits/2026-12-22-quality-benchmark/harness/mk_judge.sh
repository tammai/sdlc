#!/bin/bash
# usage: mk_judge.sh <task> <label>=<run> ...   builds judge/<task>/{base,ref,<label>...}
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench; t=$1; shift
J=$B/judge/${JT:-$t}; mkdir -p $J
P=$(cat $B/tasks/$t/P); C=$(cat $B/tasks/$t/C)
exp() { rm -rf $J/$2; mkdir -p $J/$2; git -C $B/src archive $1 | tar -x -C $J/$2; }
[ -d $J/base ] || exp $P base
[ -d $J/ref ] || { exp $C ref; git -C $B/src diff $P $C -- . ':!.sdlc' ':!CHANGELOG.md' > $J/ref.diff; }
cp $B/tasks/$t/request.txt $J/request.txt
for kv in "$@"; do l=${kv%%=*}; r=${kv#*=}; D=$B/runs/$r
  rm -rf $J/$l; mkdir -p $J/$l
  ( cd $D && git add -A -N . >/dev/null 2>&1; git ls-files -co --exclude-standard | grep -v '^\.sdlc/' | tar -cf - -T - 2>/dev/null ) | tar -x -C $J/$l
  ( cd $D && git diff $(cat $D.base) -- . ':!.sdlc' ) > $J/$l.diff
  echo "$l=$r" >> $J/.key
done
