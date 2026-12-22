#!/bin/bash
# continue a plain/inst run that the usage limit cut off: cont.sh <task> <arm> <n>
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench; D=$B/runs/$1-$2-$3; cd $D || exit 1
n=$(ls $D.seg*.jsonl | wc -l | tr -d ' ')
sid=$(python3 -c "
import json
s=''
for l in open('$D.seg$n.jsonl'):
    try: e=json.loads(l)
    except Exception: continue
    s=e.get('session_id') or s
print(s)")
start=$(date +%s); prev=$(sed -E 's/.*wall=//' $D.done)
claude -p "The session was cut off by a usage limit. Continue from where you stopped and finish the task." --resume "$sid" --settings '{"enabledPlugins":{"sdlc@sdlc":false,"sdlc-extras@sdlc":false}}' --model sonnet --effort high --permission-mode auto --output-format stream-json --verbose > $D.seg$((n+1)).jsonl 2>> $D.err
echo "segments=$((n+1)) wall=$(( $(date +%s) - start + prev ))" > $D.done
