"""Every child process and every worker pool of the benchmark goes through here.

One place for what each spawn needs (BENCH-07 review r1, M3 and H2):
- `resolve`: the program looked up with `shutil.which` first, so a Windows `pnpm.cmd` shim starts like `pnpm`;
- one process group per child (a new session on POSIX, `CREATE_NEW_PROCESS_GROUP` on Windows so the console's Ctrl-C
  reaches only us), killed whole on a timeout, on Ctrl-C or on SIGTERM/SIGHUP/SIGQUIT, so the `claude` a run started
  and the `vitest` and `node` under a test command all stop together;
- a pid file (`popen(pidfile=...)`): a death no handler can catch (SIGKILL, a crash) leaves the child running, so the
  run or setup folder it works for records its group, and on POSIX `reap` kills it before that folder is removed on a
  resume (Windows never kills a recorded pid: an orphan there finishes on its own);
- a registry of the live children and a cancel flag: after `cancel_all` no new child starts, a child that was
  killed raises `Cancelled` rather than reporting a result (a killed run must leave no record, so a rerun redoes it);
- `pool_results`: the one worker pool, which on Ctrl-C (or any way out but completion) drops the queued items and
  kills the running children.
"""
import concurrent.futures as futures
import json
import os
import shutil
import signal
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

PIDFILE = "child.pid"
POLL = 0.5  # seconds any wait blocks at a time: a Windows lock wait ends for Ctrl-C (or sees a cancel) only when it times out
PLAUSIBLE = 10  # seconds a recorded start and the process's own start may differ before a pid counts as reused

CANCEL = threading.Event()
_lock = threading.Lock()
_live = set()


class Cancelled(Exception):
    """The batch was interrupted (Ctrl-C, SIGTERM): this item was stopped or never started."""


def resolve(argv):
    """argv with its program resolved through PATH (and PATHEXT on Windows); unchanged when it isn't found."""
    argv = list(argv)
    if argv:
        argv[0] = shutil.which(argv[0]) or argv[0]
    return argv


def reset():
    """Clear the cancel flag (a new command line starts)."""
    CANCEL.clear()


def check_cancelled():
    if CANCEL.is_set():
        raise Cancelled("interrupted")


def _kill_group(pid):
    """SIGKILL the process group `pid` (POSIX), or `taskkill /T` the tree rooted at it (Windows). True when sent."""
    if os.name == "posix":
        try:
            os.killpg(pid, signal.SIGKILL)
            return True
        except OSError:
            return False
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=30)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def kill_tree(proc):
    """Kill the child's whole process group (POSIX) or process tree (Windows); the child alone if that fails."""
    if _kill_group(proc.pid):
        return
    try:
        proc.kill()
    except OSError:
        pass


def _group_kwargs():
    """The Popen arguments that give a child its own group: a new session, or on Windows a new process group (which
    also keeps the console's Ctrl-C away from it: only we see it, and we kill each tree)."""
    if os.name == "posix":
        return {"start_new_session": True}
    return {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)}


def popen(argv, pidfile=None, **kw):
    """subprocess.Popen on the resolved argv, in its own process group, registered for `cancel_all`.

    `pidfile`: where to write the child's group (`{"pid", "started"}` as JSON), for `reap`; the caller removes it
    once the child is done."""
    for k, v in _group_kwargs().items():
        kw.setdefault(k, v)
    with _lock:
        check_cancelled()
        proc = subprocess.Popen(resolve(argv), **kw)
        _live.add(proc)
    if pidfile:
        tmp = pidfile + ".tmp"  # written whole under another name, then moved: a reader never sees half a record
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"pid": proc.pid, "started": time.time()}, f)
            os.replace(tmp, pidfile)
        except OSError:  # only the orphan guard is lost; the run itself goes on
            try:
                os.remove(tmp)
            except OSError:
                pass
    return proc


def _elapsed(pid):
    """Seconds the process `pid` has existed (`ps -o etime=`), or None when it can't be read."""
    try:
        p = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           stdin=subprocess.DEVNULL, timeout=10, text=True)
        days, _, clock = p.stdout.strip().rpartition("-")
        parts = [int(x) for x in clock.split(":")]
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not 2 <= len(parts) <= 3:
        return None
    secs = 0
    for x in parts:
        secs = secs * 60 + x
    return secs + (int(days) * 86400 if days else 0)


def reap(pidfile):
    """Kill the child an earlier bench.py recorded in `pidfile` if its group is still alive; delete the record.

    True when a kill was sent. A pid can be reused once its group is gone, so on POSIX the group must still exist, must
    not be ours, and its leader (when it still runs) must have started when the record says: a reused pid is left
    alone. Windows never kills a recorded pid (it can't tell the recorded process from a new one without its creation
    time): the record is removed, and an orphan there may finish on its own."""
    try:
        with open(pidfile, encoding="utf-8") as f:
            rec = json.load(f)
        pid, started = rec["pid"], float(rec["started"])
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 1:
            return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    finally:
        try:
            os.remove(pidfile)
        except OSError:
            pass
    if os.name != "posix":
        return False
    if pid in (os.getpgrp(), os.getpid()):
        return False
    try:
        os.killpg(pid, 0)  # the group exists (a pid is never reused while its group has a member)
    except OSError:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        pass  # the leader is gone, other members keep the group: it can only be the recorded one
    except OSError:
        return False
    else:  # the leader runs (or is a zombie): is it the process the record names?
        elapsed = _elapsed(pid)
        if elapsed is None or abs((time.time() - elapsed) - started) > PLAUSIBLE:
            return False
    return _kill_group(pid)


def _release(proc):
    with _lock:
        _live.discard(proc)


def cancel_all():
    """Stop starting children and kill every live one."""
    with _lock:
        CANCEL.set()
        live = list(_live)
    for proc in live:
        kill_tree(proc)


def _slice(deadline):
    """Seconds the next blocking wait may last: POLL, or less when the deadline is nearer (never below 0)."""
    return POLL if deadline is None else max(0.0, min(POLL, deadline - time.monotonic()))


def wait(proc, timeout=None):
    """(exit code, timed_out) of a `popen` child; on a timeout, or any interruption, its process group is killed.

    The wait is made of slices of at most POLL seconds, so Ctrl-C reaches the main thread and a set CANCEL flag is seen
    (the child is killed and `Cancelled` raised) on every platform, whichever thread waits."""
    deadline = None if timeout is None else time.monotonic() + timeout
    try:
        while True:
            try:
                code, timed_out = proc.wait(timeout=_slice(deadline)), False
                break
            except subprocess.TimeoutExpired:
                if deadline is not None and time.monotonic() >= deadline:
                    kill_tree(proc)
                    code, timed_out = proc.wait(), True
                    break
                if CANCEL.is_set():
                    kill_tree(proc)
                    code, timed_out = proc.wait(), False
                    break
    except BaseException:
        kill_tree(proc)
        raise
    finally:
        _release(proc)
    check_cancelled()
    return code, timed_out


def run(argv, cwd=None, input=None, timeout=None, env=None, text=False):
    """subprocess.run for the benchmark: output captured, stdin closed unless `input` (bytes) is given.

    `text` decodes the output as UTF-8 with replacement (never the locale's code page). A timeout kills the group
    and raises subprocess.TimeoutExpired (the real `timeout`, the output read so far); an OSError (program not found)
    propagates. It is one `communicate` call, not sliced like `wait`: `communicate` hands `input` over only in its
    first call, so a child that starts reading late would lose the rest. Ctrl-C therefore takes effect when the
    command ends or times out (the group is then killed); a child killed by `cancel_all` ends the call at once and
    raises `Cancelled`."""
    proc = popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                 stdin=subprocess.DEVNULL if input is None else subprocess.PIPE)
    try:
        try:
            out, err = proc.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_tree(proc)
            out, err = proc.communicate()
            raise subprocess.TimeoutExpired(proc.args, timeout, out, err) from None
        except BaseException:
            kill_tree(proc)
            proc.wait()
            raise
    finally:
        _release(proc)
    check_cancelled()
    if text:
        out, err = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


def pool_results(fn, items, jobs):
    """Run fn(item) for each item on `jobs` threads; yield (item, value, error) as they finish.

    Any way out but running to the end (Ctrl-C or another signal's KeyboardInterrupt, the consumer leaving its loop or
    re-raising an item's error, which closes this generator) cancels everything: queued items are dropped, running
    children killed, workers waited for, then the exit goes on. An item stopped that way is not yielded."""
    items = list(items)

    def guarded(item):
        check_cancelled()
        return fn(item)

    ex = ThreadPoolExecutor(max(1, jobs))
    completed = False
    try:
        futs = {ex.submit(guarded, item): item for item in items}
        pending = set(futs)
        while pending:  # a wait that times out is one the main thread can be interrupted in (Windows)
            done, pending = futures.wait(pending, timeout=POLL, return_when=futures.FIRST_COMPLETED)
            for fut in done:
                try:
                    value, error = fut.result(), None
                except Cancelled:
                    continue
                except Exception as e:  # the caller decides what an item's failure means
                    value, error = None, e
                yield futs[fut], value, error
        completed = True
    finally:
        if not completed:
            cancel_all()
        ex.shutdown(wait=True, cancel_futures=True)
