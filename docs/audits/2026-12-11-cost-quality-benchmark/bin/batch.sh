#!/bin/bash
# usage: batch.sh <batch file>; each line: label|version|prompt. Runs them one after another, once each.
S=/private/tmp/claude-501/s/886923923248/scratchpad/bench
while IFS='|' read -r label v prompt srcname; do
  [ -z "$label" ] && continue
  if [ -n "$srcname" ]; then src=$S/$srcname; elif [ "$v" = vanilla ]; then src=$S/repo-vanilla; else src=$S/repo-$v; fi
  dst=$S/run-$label
  if [ -e "$dst" ]; then echo "$label: target exists, skipped"; continue; fi
  cp -R "$src" "$dst"
  "$S/bin/run.sh" "$v" "$dst" "$label" "$prompt" < /dev/null
  echo "$label: $(cat "$S/out/$label.meta")"
done < "$1"
