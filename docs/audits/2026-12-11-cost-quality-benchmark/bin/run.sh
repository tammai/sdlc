#!/bin/bash
# usage: run.sh <version> <repo dir> <label> <prompt>
S=/private/tmp/claude-501/s/886923923248/scratchpad/bench
v=$1; repo=$2; label=$3; prompt=$4
cd "$repo" || exit 1
start=$(date +%s)
PD=(); [ "$v" != vanilla ] && PD=(--plugin-dir "$S/sdlc-$v")
claude -p "$prompt" "${PD[@]}" --model sonnet \
  --permission-mode bypassPermissions --output-format json \
  --append-system-prompt "Unattended benchmark run: no human will answer. Wherever you would ask the user a question or open a dialog, choose the recommended option yourself and keep going until the flow is finished. Do not push or create remotes." \
  > "$S/out/$label.json" 2> "$S/out/$label.err"
echo "exit=$? wall=$(( $(date +%s)-start ))s" > "$S/out/$label.meta"
