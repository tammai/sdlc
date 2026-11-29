"""One way to run git for every hook and script: `run(root, *args)` -> (code, stdout, stderr).

Each caller used to wrap subprocess.run itself (about 25 wrappers), each with its own flags, decoding and error
handling. Here git always runs with `core.fsmonitor=false`, so a repo's own .git/config can't start a command;
output is decoded as UTF-8 with replacement (a cp1252 console never crashes on a path); and a git that can't run
or times out is code -1 with the reason in stderr, never an exception. Callers keep their own contract (raise,
None, "") on top. Stdlib only, Python 3.9+.
"""
import subprocess

BASE = ("git", "-c", "core.fsmonitor=false")


def run(root, *args, timeout=None, env=None, input=None, text=True, prefix=None):
    """(returncode, stdout, stderr) of `git -C root <args>`; -1 and the reason when git can't run. `prefix`
    replaces the git command and its -c flags (the security hooks' GIT_CMD); `root` None runs in the current
    folder. `text=False` keeps stdout and stderr as bytes."""
    if root == "":  # `-C ""` would run git in the hook's own folder; an empty folder name is no repo
        return -1, ("" if text else b""), "no folder given"
    cmd = list(prefix or BASE)
    if root is not None:
        cmd += ["-C", str(root)]
    cmd += [str(a) for a in args]
    if isinstance(input, str):
        input = input.encode("utf-8")
    try:
        p = subprocess.run(cmd, input=input, capture_output=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return -1, ("" if text else b""), str(e) or type(e).__name__
    if not text:
        return p.returncode, p.stdout or b"", p.stderr or b""
    return (p.returncode, (p.stdout or b"").decode("utf-8", errors="replace"),
            (p.stderr or b"").decode("utf-8", errors="replace"))


def text(root, *args, **kw):
    """Stripped stdout when git succeeds, else None."""
    code, out, _ = run(root, *args, **kw)
    return out.strip() if code == 0 else None
