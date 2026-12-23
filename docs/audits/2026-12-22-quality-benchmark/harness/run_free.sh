#!/bin/bash
# usage: run_free.sh <task id> <n>   plain request, the plugin loaded, the repo in advisory (free-drive) mode
B=/private/tmp/claude-501/s/798187044033/scratchpad/bench
PLUG=/private/tmp/claude-501/s/798187044033/scratchpad/audit/plugin-fd
id=$1; n=$2; D=$B/runs/$id-free-$n
rm -rf $D $D.*
git clone -q --no-tags --single-branch -b task-$id $B/src $D || exit 1
cd $D && git branch -m main && git remote remove origin
mkdir -p .sdlc && printf '{"mode": "advisory", "commands": {"test": "python3.10 tests/run_parallel.py"}}\n' > .sdlc/config.json
git add -f .sdlc/config.json; git -c user.name=bench -c user.email=bench@example.invalid commit -qm "record the mode and the test command"
git rev-parse HEAD > $D.base
REQ="$(cat $B/tasks/$id/request.txt)"
OFF='{"enabledPlugins":{"sdlc@sdlc":false,"sdlc-extras@sdlc":false}}'
start=$(date +%s)
claude -p "$REQ" --plugin-dir "$PLUG" --settings "$OFF" --model sonnet --effort high --permission-mode auto --output-format stream-json --verbose > $D.seg1.jsonl 2> $D.err
echo "segments=1 wall=$(( $(date +%s) - start ))" > $D.done
cd $B && ./score.sh $id $id-free-$n >> $B/scores.log 2>&1
