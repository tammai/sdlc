"""Shared fixtures for the bench tests: toy features, a fake `claude`, a git repo holding two plugin versions."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import PLUGIN_ROOT, rmtree

if PLUGIN_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ROOT)

BENCH = os.path.join(PLUGIN_ROOT, "bench", "bench.py")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}

# A stand-in for `claude -p`: logs its argv and cwd, writes a transcript like Claude Code's, edits and commits a file.
# FAKE_MODE: ok (default), error, hang (every call), hang-runs (only the work, not /sdlc:setup), question.
# FAKE_READY: a named pipe to tell "I am hanging" through: this process's pid and its grandchild's.
# FAKE_RELEASE: a named pipe a hanging call blocks on (instead of sleeping) until something opens it for writing; it
# then goes on and writes its transcript row, as an orphaned claude would.
# The prompt is read from stdin when argv has none (logged as "stdin"). FAKE_NO_SDLC: a setup that leaves no .sdlc/.
FAKE_CLAUDE = r'''
import json, os, re, subprocess, sys, time, uuid
from datetime import datetime, timezone
args = sys.argv[1:]
CWD = os.path.realpath(os.getcwd())
i = args.index("-p") if "-p" in args else -1
stdin_text = ""
if i >= 0 and i + 1 < len(args) and not args[i + 1].startswith("--"):
    prompt = args[i + 1]
else:
    stdin_text = prompt = sys.stdin.buffer.read().decode("utf-8")
log = os.environ["FAKE_LOG"]
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": args, "cwd": CWD, "prompt": prompt, "stdin": stdin_text}) + "\n")
mode = os.environ.get("FAKE_MODE", "ok")
is_setup = prompt.startswith("/sdlc:setup")
if is_setup and not os.environ.get("FAKE_NO_SDLC"):
    os.makedirs(".sdlc", exist_ok=True)  # what a real setup leaves; FAKE_NO_SDLC: a setup that did nothing
if mode == "hang" or (mode == "hang-runs" and not is_setup):
    ready = os.environ.get("FAKE_READY")
    if ready:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        with open(ready, "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()} {child.pid}\n")
    release = os.environ.get("FAKE_RELEASE")
    if release:
        with open(release, "rb") as f:
            f.read()
    else:
        time.sleep(60)
sid = str(uuid.uuid4())
root = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", re.sub(r"[^A-Za-z0-9]", "-", CWD))
os.makedirs(root, exist_ok=True)
msg = {"type": "assistant", "sessionId": sid, "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
       "message": {"id": "m-" + sid, "model": "claude-sonnet-5-5",
                   "usage": {"input_tokens": 1000, "output_tokens": 1000, "cache_read_input_tokens": 0,
                             "cache_creation_input_tokens": 0}}}
with open(os.path.join(root, sid + ".jsonl"), "w", encoding="utf-8") as f:
    f.write(json.dumps(msg) + "\n")
if not is_setup and mode == "ok":
    with open("feature.txt", "w", encoding="utf-8") as f:
        f.write(prompt)
    subprocess.run(["git", "add", "-A"], check=True)
    subprocess.run(["git", "commit", "-qm", "feature"], check=True)
text = {"ok": "Done.", "error": "boom", "question": "Which option do you want?"}.get(mode, "Done.")
print(json.dumps({"type": "result", "subtype": "error_during_execution" if mode == "error" else "success",
                  "is_error": mode == "error", "result": text, "session_id": sid, "total_cost_usd": 0.5,
                  "num_turns": 3, "duration_ms": 1000}))
'''


_SHIPPED_PROBLEM = []  # memo: the answer for this process


def _install_here(argv, cwd):
    p = subprocess.run([shutil.which(argv[0]) or argv[0], *argv[1:]], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    return p.returncode, (p.stdout + p.stderr).strip()[-200:]


def shipped_features_problem(install=None):
    """None when every shipped feature's `install` works on this machine; else a sentence saying why not.

    node and pnpm on PATH are not enough: a cold pnpm store with no network can't install vitest. The test of the
    shipped features skips on that (the suite runs without network) instead of failing."""
    if install is None and _SHIPPED_PROBLEM:
        return _SHIPPED_PROBLEM[0]
    from bench import features as features_mod
    runner, problem, seen = install or _install_here, None, set()
    for feature in features_mod.load():
        argv = feature.get("install")
        if not argv or (feature["repo_dir"], tuple(argv)) in seen:
            continue
        seen.add((feature["repo_dir"], tuple(argv)))
        scratch = tempfile.mkdtemp(prefix="sdlc-bench-probe-")
        try:
            repo = os.path.join(scratch, "repo")
            shutil.copytree(feature["repo_dir"], repo, symlinks=True, ignore=shutil.ignore_patterns("node_modules"))
            try:
                code, tail = runner(argv, repo)
            except (OSError, subprocess.SubprocessError) as e:
                code, tail = 127, str(e)
            if code != 0:
                problem = f"{' '.join(argv)} fails here for {feature['name']} (no network or a cold pnpm store?): {tail}"
                break
        finally:
            rmtree(scratch)
    if install is None:
        _SHIPPED_PROBLEM.append(problem)
    return problem


def git(cwd, *args):
    env = dict(os.environ, **GIT_ENV)
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


class BenchCase(unittest.TestCase):
    """A temp area with toy features, a fake claude, a plugin repo tagged v1 and v2, and a CLAUDE_CONFIG_DIR."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-"))
        self.addCleanup(rmtree, self.tmp)
        from bench import procs
        procs.reset()  # CANCEL is process-global: an in-process test that cancelled must not leak into the next
        self.addCleanup(procs.reset)
        self.features = os.path.join(self.tmp, "features")
        for name, (van, sd) in {"alpha": (0.1, 1.0), "beta": (0.2, 2.0), "gamma": (0.1, 1.0),
                                "delta": (0.1, 1.0)}.items():
            self.make_feature(name, van, sd)
        self.fake = os.path.join(self.tmp, "fake_claude.py")
        with open(self.fake, "w", encoding="utf-8") as f:
            f.write(FAKE_CLAUDE)
        self.log = os.path.join(self.tmp, "calls.jsonl")
        self.config_dir = os.path.join(self.tmp, "claude-config")
        os.makedirs(self.config_dir)
        self.plugin_repo = os.path.join(self.tmp, "plugin")
        os.makedirs(os.path.join(self.plugin_repo, ".claude-plugin"))
        git(self.plugin_repo, "init", "-q")
        for tag in ("v1", "v2"):
            with open(os.path.join(self.plugin_repo, ".claude-plugin", "plugin.json"), "w", encoding="utf-8") as f:
                json.dump({"name": "sdlc", "version": tag}, f)
            git(self.plugin_repo, "add", "-A")
            git(self.plugin_repo, "commit", "-qm", tag)
            git(self.plugin_repo, "tag", tag)
        self.out = os.path.join(self.tmp, "out")

    def make_feature(self, name, vanilla_usd, sdlc_usd):
        d = os.path.join(self.features, name)
        os.makedirs(os.path.join(d, "repo"))
        with open(os.path.join(d, "repo", "README.md"), "w", encoding="utf-8") as f:
            f.write(f"# {name}\n")
        with open(os.path.join(d, "feature.json"), "w", encoding="utf-8") as f:
            json.dump({"request": f"Add {name}.", "repo": "repo",
                       "estimate_usd": {"vanilla": vanilla_usd, "sdlc": sdlc_usd}}, f)
        return d

    def bench_env(self, mode="ok", **extra):
        """The environment for a bench.py child. No PYTHONUTF8: the CLI must cope with a cp1252 pipe by itself
        (knowledge/gotchas/windows-stdout-encoding.md), so the suite runs it that way."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "FAKE_", "PYTHONUTF8"))}
        env.update(CLAUDE_CONFIG_DIR=self.config_dir, FAKE_LOG=self.log, FAKE_MODE=mode,
                   PYTHONIOENCODING="cp1252", **GIT_ENV)
        env.update(extra)
        return env

    def bench(self, *args, mode="ok", timeout=120, **extra):
        if args[:1] == ("check-features",) and "--features-dir" not in args:  # the shipped features: node and pnpm
            problem = shipped_features_problem()
            if problem:
                self.skipTest(problem)
        return subprocess.run([sys.executable, BENCH, *args], capture_output=True, text=True, encoding="utf-8",
                              env=self.bench_env(mode, **extra), timeout=timeout, cwd=self.tmp)

    def bench_popen(self, *args, mode="ok", **extra):
        """bench.py started and left running; the caller waits for it."""
        return subprocess.Popen([sys.executable, BENCH, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", env=self.bench_env(mode, **extra), cwd=self.tmp)

    def common(self):
        return ["--previous", "v1", "--candidate", "v2", "--features-dir", self.features,
                "--plugin-repo", self.plugin_repo]

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def records(self):
        p = os.path.join(self.out, "runs.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
