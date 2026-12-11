"""Shared fixtures for the bench tests: toy features, a fake `claude`, a git repo holding two plugin versions."""
import json
import os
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
# FAKE_MODE: ok (default), error, hang, question.
FAKE_CLAUDE = r'''
import json, os, re, subprocess, sys, time, uuid
args = sys.argv[1:]
log = os.environ["FAKE_LOG"]
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": args, "cwd": os.getcwd()}) + "\n")
mode = os.environ.get("FAKE_MODE", "ok")
if mode == "hang":
    time.sleep(30)
sid = str(uuid.uuid4())
root = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(os.getcwd())))
os.makedirs(root, exist_ok=True)
msg = {"type": "assistant", "sessionId": sid, "timestamp": "2026-12-11T10:00:00Z",
       "message": {"id": "m-" + sid, "model": "claude-sonnet-5-5",
                   "usage": {"input_tokens": 1000, "output_tokens": 1000, "cache_read_input_tokens": 0,
                             "cache_creation_input_tokens": 0}}}
with open(os.path.join(root, sid + ".jsonl"), "w", encoding="utf-8") as f:
    f.write(json.dumps(msg) + "\n")
prompt = args[args.index("-p") + 1]
if not prompt.startswith("/sdlc:setup") and mode in ("ok",):
    with open("feature.txt", "w", encoding="utf-8") as f:
        f.write(prompt)
    subprocess.run(["git", "add", "-A"], check=True)
    subprocess.run(["git", "commit", "-qm", "feature"], check=True)
text = {"ok": "Done.", "error": "boom", "question": "Which option do you want?"}.get(mode, "Done.")
print(json.dumps({"type": "result", "subtype": "error_during_execution" if mode == "error" else "success",
                  "is_error": mode == "error", "result": text, "session_id": sid, "total_cost_usd": 0.5,
                  "num_turns": 3, "duration_ms": 1000}))
'''


def git(cwd, *args):
    env = dict(os.environ, **GIT_ENV)
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


class BenchCase(unittest.TestCase):
    """A temp area with toy features, a fake claude, a plugin repo tagged v1 and v2, and a CLAUDE_CONFIG_DIR."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-"))
        self.addCleanup(rmtree, self.tmp)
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

    def bench(self, *args, mode="ok", timeout=120):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "FAKE_"))}
        env.update(CLAUDE_CONFIG_DIR=self.config_dir, FAKE_LOG=self.log, FAKE_MODE=mode, PYTHONUTF8="1", **GIT_ENV)
        return subprocess.run([sys.executable, BENCH, *args], capture_output=True, text=True, encoding="utf-8",
                              env=env, timeout=timeout, cwd=self.tmp)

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
