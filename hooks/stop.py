#!/usr/bin/env python3
"""Stop hook executor for hookify: evaluates the stop rules (.claude/hookify.*.local.md) through hookify_run."""
import sys

try:
    import hookify_run
except Exception:
    sys.exit(0)  # never blocks or speaks on its own error (.claude/rules/hooks.md)

if __name__ == '__main__':
    hookify_run.main('stop')
