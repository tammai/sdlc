---
type: gotcha
title: Stopping child processes cleanly takes more than a SIGINT handler
description: Why a tool that starts long, costly child processes (claude -p, vitest) keeps them running after Ctrl-C, a closed terminal or a kill, and the traps in the obvious fixes.
tags: [subprocess, signals, windows, bench]
updated: 2026-12-12
---

# Stopping child processes cleanly takes more than a SIGINT handler

## Symptom
In BENCH-07 (`bench/`) five review rounds each found another way for a `claude -p` child to keep running and spending after the user stopped the batch, and two rounds' fixes added a new high of their own.

## Cause
- A child in its own process group (`start_new_session=True`, needed to kill its whole tree on a timeout) gets no terminal signal. Only the parent can stop it, and the parent can die where no handler runs (SIGKILL, a crash), or by a signal with no handler (SIGHUP when the terminal closes).
- A thread pool's `shutdown(wait=True)` waits for running items, and `as_completed` or a bare `Popen.wait` in the main thread isn't interrupted by Ctrl-C on Windows.
- `Popen.communicate(input=…, timeout=…)` hands over `input` on its first call only. Call it again after `TimeoutExpired` (to poll in slices) and, on POSIX, the rest of a large input is never written, so a child that reads late hangs until the real timeout.
- Windows reuses pids quickly, so killing a recorded pid after a reboot or a closed console can kill an unrelated program (`taskkill /F /T` takes its whole tree).

## Fix
- One module starts every child and owns every pool (`bench/procs.py`; a test fails on a spawn elsewhere). It tracks live children, and a cancel event kills them all on any non-normal exit.
- Handle SIGINT, SIGTERM, SIGHUP and SIGQUIT alike, and set the cancel flag before raising so a second signal can't cut the cleanup short.
- For deaths no handler sees, record each child's group in its working folder (written atomically) and kill it before a resume reuses the folder. On POSIX, first check that the group exists, isn't ours and started when recorded. On Windows, kill nothing without the process's creation time.
- Poll in slices only where no input is fed (`Popen.wait`). Feed input from a temporary file if a fed command must be sliced too.

## How to detect early
For each child a tool starts, ask what stops it if the parent gets SIGHUP, is SIGKILLed, or is on Windows, and test the SIGKILL case with a rerun.
