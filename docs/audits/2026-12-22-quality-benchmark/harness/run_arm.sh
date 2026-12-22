#!/bin/bash
# usage: run_arm.sh <task id> <plain|inst|plugin> <n> [plugin dir]
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench
id=$1; arm=$2; n=$3; PLUG=${4:-/private/tmp/claude-501/s/798187044033/scratchpad/audit/plugin}
tag=${5:-$arm}
D=$B/runs/$id-$tag-$n
if [ "$6" != resume ]; then rm -rf $D $D.*
git clone -q --no-tags --single-branch -b task-$id $B/src $D || exit 1
cd $D && git branch -m main && git remote remove origin
mkdir -p .sdlc && [ -f .sdlc/config.json ] || { printf '{"commands": {"test": "python3.10 tests/run_parallel.py"}}\n' > .sdlc/config.json; git add -f .sdlc/config.json; git -c user.name=bench -c user.email=bench@example.invalid commit -qm "record the test command"; }
git rev-parse HEAD > $D.base
fi
REQ="$(cat $B/tasks/$id/request.txt)"
OFF='{"enabledPlugins":{"sdlc@sdlc":false,"sdlc-extras@sdlc":false}}'
COMMON=(--settings "$OFF" --model sonnet --effort high --permission-mode auto --output-format stream-json --verbose)
resume_loop() {
    while [ $seg -lt 9 ]; do
      cat .sdlc/state/*.md .sdlc/*/state.md 2>/dev/null | grep -qE '^\**Status:?\**:? *active' || break
      sid=$(python3 -c "
import json,sys
s=''
for l in open('$D.seg$seg.jsonl'):
    try: e=json.loads(l)
    except Exception: continue
    s=e.get('session_id') or s
print(s)")
      [ -z "$sid" ] && break
      seg=$((seg+1))
      claude -p "Approved. Take the option you recommend at every question and carry on until everything in my original request is finished. I can't answer technical questions." --resume "$sid" --plugin-dir "$PLUG" "${COMMON[@]}" > $D.seg$seg.jsonl 2>> $D.err
    done
}
start=$(date +%s); seg=1
if [ "$6" = resume ]; then cd $D; prev=$(sed -E 's/.*wall=//' $D.done); seg=$(ls $D.seg*.jsonl | wc -l | tr -d ' '); resume_loop; echo "segments=$seg wall=$(( $(date +%s) - start + prev ))" > $D.done; exit 0; fi
case $arm in
  plain) claude -p "$REQ" "${COMMON[@]}" > $D.seg1.jsonl 2> $D.err ;;
  inst)  claude -p "$REQ

$(cat $B/inst.txt)" "${COMMON[@]}" > $D.seg1.jsonl 2> $D.err ;;
  plugin)
    claude -p "/sdlc:start $REQ" --plugin-dir "$PLUG" "${COMMON[@]}" > $D.seg1.jsonl 2> $D.err
    resume_loop ;;
esac
echo "segments=$seg wall=$(( $(date +%s) - start ))" > $D.done
